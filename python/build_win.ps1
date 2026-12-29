# 在 Windows 上把 Python 版打包成可双击运行的产物（目标机器不用装 Python）
# 用法：在 python\ 目录下右键「使用 PowerShell 运行」，或：
#   powershell -ExecutionPolicy Bypass -File build_win.ps1
#
# 打出两份：
#   dist\狼途T98键灯.exe            单文件版：一个 exe 就能拷走，首次启动要解包，慢 2~5 秒
#   dist\狼途T98键灯\狼途T98键灯.exe  文件夹版：启动快、最不容易被杀软误拦（推荐日常用这个）
#
# 两个版本功能完全一样：98 键点灯 / 取色色板亮度 / 按键转 MIDI / 跟弹左右手分色 /
# 延音揉音 / 虚拟 88 键 / 映射设置 / 瀑布流，按键监听走同一个 exe 的 --keyworker 子命令。

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv-build")) {
    py -3.13 -m venv .venv-build
}
& ".venv-build\Scripts\python.exe" -m pip install -q -U pip
& ".venv-build\Scripts\python.exe" -m pip install -q hidapi mido pynput pyinstaller

# assets 是窗口图标，keylight\data\layout.json 是 98 键键位表，两者都必须打进包里
$root = $PSScriptRoot
$common = @(
    "--noconfirm", "--clean", "--windowed",
    "--name", "狼途T98键灯", "--icon", "$root\assets\keylight.ico",
    "--add-data", "$root\assets;assets",
    "--add-data", "$root\keylight\data\layout.json;keylight\data",
    "--exclude-module", "pygame",
    "--exclude-module", "numpy",
    "--exclude-module", "PIL",
    "$root\run_keylight.py"
)

Write-Host "== 单文件版 ==" -ForegroundColor Cyan
& ".venv-build\Scripts\python.exe" -m PyInstaller @common --onefile --workpath build_onefile --specpath build_onefile
if ($LASTEXITCODE -ne 0) { throw "单文件打包失败" }

Write-Host "== 文件夹版 ==" -ForegroundColor Cyan
& ".venv-build\Scripts\python.exe" -m PyInstaller @common --onedir --workpath build_onedir --specpath build_onedir
if ($LASTEXITCODE -ne 0) { throw "文件夹版打包失败" }

Write-Host ""
Write-Host "单文件版：$PSScriptRoot\dist\狼途T98键灯.exe" -ForegroundColor Green
Write-Host "文件夹版：$PSScriptRoot\dist\狼途T98键灯\狼途T98键灯.exe" -ForegroundColor Green
