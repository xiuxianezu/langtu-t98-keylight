# 在 Windows 上把 Python 版打包成一个 exe（双击即用，目标机器不用装 Python）
# 用法：在 python\ 目录下右键「使用 PowerShell 运行」，或：
#   powershell -ExecutionPolicy Bypass -File build_win.ps1
# 产物：dist\狼途T98键灯.exe

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv-build")) {
    py -3.13 -m venv .venv-build
}
& ".venv-build\Scripts\python.exe" -m pip install -q -U pip
& ".venv-build\Scripts\python.exe" -m pip install -q hidapi mido pynput pyinstaller

# assets 是窗口图标，keylight\data\layout.json 是 98 键键位表，两者都必须打进包里
& ".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "狼途T98键灯" --icon "assets\keylight.ico" `
    --add-data "assets;assets" --add-data "keylight\data\layout.json;keylight\data" `
    --exclude-module pygame --exclude-module numpy --exclude-module PIL `
    run_keylight.py

Write-Host ""
Write-Host "打包完成：$PSScriptRoot\dist\狼途T98键灯.exe" -ForegroundColor Green
