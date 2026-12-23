# 在 Windows 上直接打出 macOS 可用的 .app 包（Avalonia 跨平台工程）
# 用法：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File tools\build_mac.ps1              # arm64 + x64 都打
#   pwsh -NoProfile -ExecutionPolicy Bypass -File tools\build_mac.ps1 -Arch arm64   # 只打 Apple 芯片
#
# 产物：out\mac\T98KeyLight-arm64.app.zip / T98KeyLight-x64.app.zip
# 拷到 Mac 后解压 -> 右键“打开”放行一次（未签名），或用终端：
#   xattr -dr com.apple.quarantine T98KeyLight.app
#   chmod +x T98KeyLight.app/Contents/MacOS/T98KeyLightAvalonia

param(
    [ValidateSet('arm64', 'x64', 'both')]
    [string]$Arch = 'both'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dotnet = 'C:\Program Files\dotnet\dotnet.exe'
$proj = Join-Path $root 'cross\KeyLightAvalonia\KeyLightAvalonia.csproj'
$outRoot = Join-Path $root 'out\mac'
$exeName = 'T98KeyLightAvalonia'
$appName = 'T98KeyLight'

New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

$targets = if ($Arch -eq 'both') { @('arm64', 'x64') } else { @($Arch) }

foreach ($a in $targets) {
    $rid = "osx-$a"
    $pub = Join-Path $outRoot "publish-$rid"
    if (Test-Path $pub) { Remove-Item $pub -Recurse -Force }

    Write-Host "[$rid] dotnet publish ..."
    & $dotnet publish $proj -c Release -r $rid --self-contained true -o $pub | Out-Null
    if (-not (Test-Path (Join-Path $pub $exeName))) { throw "发布失败：没有生成 $exeName" }

    # ── 组装 .app ──
    $app = Join-Path $outRoot "$appName-$a.app"
    if (Test-Path $app) { Remove-Item $app -Recurse -Force }
    $macos = Join-Path $app 'Contents\MacOS'
    New-Item -ItemType Directory -Force -Path $macos | Out-Null

    Copy-Item (Join-Path $pub '*') $macos -Recurse -Force

    $plist = @"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>$appName</string>
    <key>CFBundleDisplayName</key><string>狼途 T98 RGB 单键点灯</string>
    <key>CFBundleExecutable</key><string>$exeName</string>
    <key>CFBundleIdentifier</key><string>com.xiuxianezu.t98keylight</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>1.0.0</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>LSMinimumSystemVersion</key><string>11.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
    <key>NSHumanReadableCopyright</key><string>HID reverse engineering demo, no warranty</string>
</dict>
</plist>
"@
    $plist | Set-Content -Path (Join-Path $app 'Contents\Info.plist') -Encoding UTF8

    # Mac 上需要可执行位；zip 里保留不了 POSIX 权限，用“解压后 chmod”兜底（见 README）
    Write-Host "[$app] 打 zip ..."
    $zip = Join-Path $outRoot "$appName-$a.app.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path $app -DestinationPath $zip -CompressionLevel Optimal

    Write-Host ("完成：{0}  ({1:N1} MB)" -f $zip, ((Get-Item $zip).Length / 1MB))
}

Write-Host ""
Write-Host "拷到 Mac 后："
Write-Host "  1) 双击 zip 解压"
Write-Host "  2) 终端执行: xattr -dr com.apple.quarantine $appName.app"
Write-Host "  3) chmod +x $appName.app/Contents/MacOS/$exeName"
Write-Host "  4) 右键 -> 打开（首次放行）"
