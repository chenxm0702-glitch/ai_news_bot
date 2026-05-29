# AI 产品新闻机器人

这个机器人每天抓取 AI 圈精选资讯，重点关注 AI 产品、模型能力和行业动态，按重要性选出 5 条，整理成中文新闻稿，并推送到微信。

## 1. 配置微信推送

复制配置文件：

```powershell
Copy-Item .env.example .env
```

推荐使用 Server 酱 Turbo，它能把消息推到个人微信：

1. 打开 https://sct.ftqq.com/
2. 登录并绑定微信
3. 获取 `SendKey`
4. 在 `.env` 里填写：

```env
WECHAT_PUSH_PROVIDER=serverchan
SERVERCHAN_SENDKEY=你的SendKey
```

也支持 PushPlus 和企业微信群机器人，对应字段已经写在 `.env.example` 里。

## 2. 本地试运行

只生成新闻稿，不推送：

```powershell
.\scripts\run_daily.ps1 -DryRun
```

正式推送：

```powershell
.\scripts\run_daily.ps1
```

## 3. 设置每天自动运行

### Windows 本地运行

默认每天北京时间 08:30 运行：

```powershell
.\scripts\register_windows_task.ps1
```

指定时间，例如每天 09:00：

```powershell
.\scripts\register_windows_task.ps1 -Time "09:00"
```

### GitHub Actions 云端运行

如果希望电脑不开机也能每天推送，可以把仓库上传到 GitHub，并在仓库里添加 Secret：

1. 打开 GitHub 仓库的 `Settings` -> `Secrets and variables` -> `Actions`
2. 新增 repository secret：`SERVERCHAN_SENDKEY`
3. 值填写你的 Server 酱 SendKey
4. 打开 `Actions` 页，启用 workflow

工作流文件在 `.github/workflows/daily-ai-news.yml`，默认每天北京时间 08:30 运行，也可以在 GitHub Actions 页面手动触发。

## 4. 排序逻辑

机器人会优先选择 AI 产品类新闻，同时把模型发布、平台能力、API、智能体、工具、应用上线等信号纳入打分。OpenAI、Anthropic、Google、Microsoft、Meta 等大厂相关发布会获得额外权重。

你可以在 `.env` 调整抓取窗口和条数：

```env
NEWS_WINDOW_HOURS=24
NEWS_FETCH_TAKE=50
NEWS_LIMIT=5
```
