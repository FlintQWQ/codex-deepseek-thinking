# DeepSeek Thinking — Windows 安装入口
# 用法:  powershell -ExecutionPolicy Bypass -File .\install.ps1
#        powershell -ExecutionPolicy Bypass -File .\install.ps1 -Patch
param(
    [switch]$Patch
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

$python = $null
foreach ($cand in @("python", "python3", "py")) {
    $cmd = Get-Command $cand -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source; break }
}
if (-not $python) {
    Write-Host "[x] 需要 Python 3.10+。安装后重试： https://www.python.org/downloads/windows/"
    exit 1
}

$plug = Join-Path $env:USERPROFILE ".codex\local-marketplace\plugins\deepseek-thinking\skills\deepseek-thinking\scripts\patch_engine.py"

if (-not $Patch) {
    & $python (Join-Path $here "scripts\bootstrap.py")
    exit $LASTEXITCODE
}

# -Patch: 需要管理员权限，且 Codex 必须已完全退出
$isAdmin = ([Security.Principal.WindowsPrincipal] `
    [Security.Principal.WindowsIdentity]::GetCurrent()
).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "[!] 打补丁需要管理员权限，请右键 PowerShell -> 以管理员身份运行"
    exit 1
}
if (Get-Process -Name "ChatGPT", "Codex" -ErrorAction SilentlyContinue) {
    Write-Host "[!] 检测到 Codex 仍在运行，请完全退出后再试（Windows 会锁住 asar）"
    exit 1
}

& $python $plug summary
exit $LASTEXITCODE
