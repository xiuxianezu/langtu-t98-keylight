# 在桌面创建「狼途 T98 键灯」快捷方式（Windows）
# 用法：powershell -ExecutionPolicy Bypass -File tools\install_shortcut.ps1
#      可选参数：-Python "C:\...\pythonw.exe"  -Name "狼途 T98 键灯"
param(
    [string]$Python = "",
    [string]$Name   = "狼途 T98 键灯"
)

$root = Split-Path -Parent $PSScriptRoot          # 指向 python\ 目录
$ico  = Join-Path $root 'assets\keylight.ico'

# ---- 找解释器：显式参数 > py 启动器 > 常见安装目录 > PATH ----
# 统一优先用同目录的 pythonw.exe：双击图标时不会弹黑窗口
function NoSandbox([string]$p) { return $p -and ($p -notlike '*sandbox*') }

if (-not $Python) {
    # 1) py 启动器（Windows 官方安装器通常会装）
    $pyExe = $null
    try { $pyExe = (& py -3 -c "import sys;print(sys.executable)" 2>$null) } catch { $pyExe = $null }
    if (NoSandbox $pyExe) {
        $sib = Join-Path (Split-Path -Parent $pyExe) 'pythonw.exe'
        if (Test-Path $sib) { $Python = $sib } else { $Python = $pyExe }
    }
}

if (-not $Python) {
    # 2) 常见安装目录里挑最新的一个
    $cand = @()
    foreach ($pat in @("$env:LOCALAPPDATA\Python\pythoncore-*\python.exe",
                       "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe",
                       "$env:ProgramFiles\Python*\python.exe",
                       "C:\Python*\python.exe")) {
        $cand += Get-ChildItem $pat -ErrorAction SilentlyContinue
    }
    $cand = $cand | Where-Object { NoSandbox $_.FullName } | Sort-Object FullName -Descending
    foreach ($c in $cand) {
        $sib = Join-Path $c.DirectoryName 'pythonw.exe'
        if (Test-Path $sib) { $Python = $sib; break }
    }
}

if (-not $Python) {
    # 3) PATH 上的 pythonw / python
    $cmd = Get-Command pythonw.exe, python.exe -ErrorAction SilentlyContinue |
           Where-Object { NoSandbox $_.Source } | Select-Object -First 1
    if ($cmd) { $Python = $cmd.Source }
}

if (-not $Python -or -not (Test-Path $Python)) {
    throw "找不到可用的 python/pythonw，请用 -Python 指定完整路径（例如 -Python 'C:\Python313\pythonw.exe'）"
}

$desktop = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desktop "$Name.lnk"

$sh = New-Object -ComObject WScript.Shell
$s  = $sh.CreateShortcut($lnk)
$s.TargetPath       = $Python
$s.Arguments        = '-m keylight'
$s.WorkingDirectory = $root
if (Test-Path $ico) { $s.IconLocation = "$ico,0" }
$s.Description      = '狼途 T98 键盘灯控（Python 跨平台版）'
$s.WindowStyle      = 1
$s.Save()

Write-Output "已创建：$lnk"
Write-Output "目标：$Python -m keylight  工作目录：$root"