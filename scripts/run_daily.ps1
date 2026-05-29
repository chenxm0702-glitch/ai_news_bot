param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$BotArgs = @(".\src\ai_news_bot.py", "--env-file", ".\.env")
if ($DryRun) {
    $BotArgs += "--dry-run"
}

$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if (Test-Path $BundledPython) {
    & $BundledPython @BotArgs
    exit $LASTEXITCODE
}

$Python = Get-Command python -ErrorAction SilentlyContinue
if ($Python -and (Test-Path $Python.Source)) {
    & $Python.Source @BotArgs
    exit $LASTEXITCODE
}

$PyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($PyLauncher -and (Test-Path $PyLauncher.Source)) {
    & $PyLauncher.Source -3 @BotArgs
    exit $LASTEXITCODE
}

throw "Python was not found. Install Python 3 and make sure 'python' or 'py' is available in PATH."
