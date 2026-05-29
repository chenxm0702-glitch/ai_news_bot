#!/usr/bin/env python3
"""
Daily AI product news bot.

Fetches recent AI HOT selected items, ranks product-focused news, renders a
Chinese news brief, and pushes it to WeChat through a configured provider.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any


BASE_URL = "https://aihot.virxact.com"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

CATEGORY_LABELS = {
    "ai-products": "AI 产品",
    "ai-models": "模型能力",
    "industry": "行业动态",
    "paper": "论文研究",
    "tip": "技巧观点",
    None: "未分类",
}

PRODUCT_KEYWORDS = {
    "product": 9,
    "app": 6,
    "agent": 6,
    "assistant": 5,
    "tool": 5,
    "api": 5,
    "platform": 5,
    "plugin": 4,
    "launch": 4,
    "发布": 8,
    "上线": 7,
    "产品": 7,
    "应用": 6,
    "工具": 6,
    "助手": 5,
    "智能体": 5,
    "平台": 5,
    "功能": 4,
    "开放": 4,
    "接入": 3,
}

IMPORTANCE_KEYWORDS = {
    "OpenAI": 8,
    "Anthropic": 8,
    "Google": 7,
    "DeepMind": 7,
    "Microsoft": 6,
    "Meta": 6,
    "Amazon": 5,
    "Apple": 5,
    "NVIDIA": 5,
    "xAI": 5,
    "GPT": 5,
    "Claude": 5,
    "Gemini": 5,
    "Sora": 5,
    "重大": 5,
    "首个": 4,
    "全新": 4,
    "融资": 3,
    "开源": 3,
}


@dataclass(frozen=True)
class NewsItem:
    title: str
    source: str
    url: str
    summary: str
    category: str | None
    published_at: str | None
    score: int


def load_env_file(path: str) -> None:
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


def request_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc

    return json.loads(data)


def fetch_items(hours: int, take: int) -> list[dict[str, Any]]:
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    categories = ["ai-products", "ai-models", "industry"]
    items: list[dict[str, Any]] = []
    seen: set[str] = set()

    for category in categories:
        query = urllib.parse.urlencode(
            {
                "mode": "selected",
                "category": category,
                "since": since,
                "take": str(take),
            }
        )
        payload = request_json(f"{BASE_URL}/api/public/items?{query}")
        for item in payload.get("items", []):
            key = item.get("id") or item.get("url")
            if key and key not in seen:
                seen.add(key)
                items.append(item)

    return items


def score_item(item: dict[str, Any]) -> int:
    title = item.get("title") or ""
    summary = item.get("summary") or ""
    source = item.get("source") or ""
    haystack = f"{title}\n{summary}\n{source}"
    score = 0

    if item.get("category") == "ai-products":
        score += 30
    elif item.get("category") == "ai-models":
        score += 12
    elif item.get("category") == "industry":
        score += 5

    for keyword, weight in PRODUCT_KEYWORDS.items():
        if keyword.lower() in haystack.lower():
            score += weight

    for keyword, weight in IMPORTANCE_KEYWORDS.items():
        if keyword.lower() in haystack.lower():
            score += weight

    published_at = parse_datetime(item.get("publishedAt"))
    if published_at:
        age_hours = (datetime.now(timezone.utc) - published_at).total_seconds() / 3600
        score += max(0, int(12 - age_hours / 8))

    if item.get("summary"):
        score += 2

    return score


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def to_beijing_time(value: str | None) -> str:
    dt = parse_datetime(value)
    if not dt:
        return "时间未知"

    bj = dt.astimezone(timezone(timedelta(hours=8)))
    now = datetime.now(timezone(timedelta(hours=8)))
    if bj.date() == now.date():
        return f"今天 {bj:%H:%M}"
    if bj.date() == (now.date() - timedelta(days=1)):
        return f"昨天 {bj:%H:%M}"
    return f"{bj.month}/{bj.day} {bj:%H:%M}"


def normalize_item(item: dict[str, Any]) -> NewsItem:
    return NewsItem(
        title=item.get("title") or item.get("title_en") or "未命名新闻",
        source=item.get("source") or "未知来源",
        url=item.get("url") or "",
        summary=item.get("summary") or "暂无摘要。",
        category=item.get("category"),
        published_at=item.get("publishedAt"),
        score=score_item(item),
    )


def pick_top_items(items: list[dict[str, Any]], limit: int) -> list[NewsItem]:
    normalized = [normalize_item(item) for item in items]
    normalized.sort(key=lambda item: item.score, reverse=True)
    return normalized[:limit]


def render_brief(items: list[NewsItem], hours: int) -> str:
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    lines = [
        f"# AI 产品新闻稿 | {today}",
        "",
        f"过去 {hours} 小时内，筛选出 5 条最值得关注的 AI 产品相关新闻，按重要性排序。",
        "",
    ]

    if not items:
        lines.extend(
            [
                "今天暂未抓到足够重要的 AI 产品相关新闻。",
                "",
                "建议稍后再运行一次，或把抓取窗口调大到 48 小时。",
            ]
        )
        return "\n".join(lines)

    for index, item in enumerate(items, start=1):
        summary = " ".join(item.summary.split())
        category = CATEGORY_LABELS.get(item.category, item.category or "未分类")
        lines.extend(
            [
                f"## {index}. {item.title}",
                f"- 来源：{item.source} | {category} | {to_beijing_time(item.published_at)}",
                f"- 要点：{summary}",
                f"- 链接：{item.url}",
                "",
            ]
        )

    lines.extend(
        [
            "## 编辑提示",
            "今天的主线是 AI 产品化进展：优先关注能直接改变用户工作流、开发者生态或商业化路径的发布。",
        ]
    )
    return "\n".join(lines)


def push_wechat(title: str, content: str) -> None:
    provider = os.getenv("WECHAT_PUSH_PROVIDER", "serverchan").lower()
    if provider == "serverchan":
        sendkey = os.getenv("SERVERCHAN_SENDKEY")
        if not sendkey:
            raise RuntimeError("Missing SERVERCHAN_SENDKEY in environment.")
        url = f"https://sctapi.ftqq.com/{sendkey}.send"
        post_form(url, {"title": title, "desp": content})
        return

    if provider == "pushplus":
        token = os.getenv("PUSHPLUS_TOKEN")
        if not token:
            raise RuntimeError("Missing PUSHPLUS_TOKEN in environment.")
        post_json(
            "https://www.pushplus.plus/send",
            {
                "token": token,
                "title": title,
                "content": content,
                "template": "markdown",
            },
        )
        return

    if provider == "work_wechat":
        webhook = os.getenv("WORK_WECHAT_WEBHOOK")
        if not webhook:
            raise RuntimeError("Missing WORK_WECHAT_WEBHOOK in environment.")
        post_json(webhook, {"msgtype": "markdown", "markdown": {"content": content}})
        return

    raise RuntimeError(f"Unsupported WECHAT_PUSH_PROVIDER: {provider}")


def post_form(url: str, data: dict[str, str]) -> None:
    encoded = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=encoded,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        response = resp.read().decode("utf-8", errors="replace")
    ensure_push_success(response)


def post_json(url: str, data: dict[str, Any]) -> None:
    encoded = json.dumps(data, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=encoded,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        response = resp.read().decode("utf-8", errors="replace")
    ensure_push_success(response)


def ensure_push_success(response: str) -> None:
    try:
        payload = json.loads(response)
    except json.JSONDecodeError:
        return

    code = payload.get("code")
    errcode = payload.get("errcode")
    if code not in (None, 0, 200) or errcode not in (None, 0):
        raise RuntimeError(f"WeChat push failed: {response}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Daily AI product news bot")
    parser.add_argument("--hours", type=int, default=int(os.getenv("NEWS_WINDOW_HOURS", "24")))
    parser.add_argument("--take", type=int, default=int(os.getenv("NEWS_FETCH_TAKE", "50")))
    parser.add_argument("--limit", type=int, default=int(os.getenv("NEWS_LIMIT", "5")))
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--dry-run", action="store_true", help="Print the brief without pushing")
    args = parser.parse_args()

    load_env_file(args.env_file)
    raw_items = fetch_items(hours=args.hours, take=args.take)
    top_items = pick_top_items(raw_items, limit=args.limit)
    brief = render_brief(top_items, hours=args.hours)

    if args.dry_run:
        print(brief)
        return 0

    title = f"AI 产品新闻稿 | {datetime.now(timezone(timedelta(hours=8))):%Y-%m-%d}"
    push_wechat(title, brief)
    print(f"Pushed {len(top_items)} AI news items to WeChat.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
