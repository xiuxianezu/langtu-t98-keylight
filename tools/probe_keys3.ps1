$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK38 {
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr wp, IntPtr lp);
  [DllImport("user32.dll")] public static extern int MapVirtualKey(uint code, uint map);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  public static IntPtr Find(uint pid, string part) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => {
      uint p; GetWindowThreadProcessId(h, out p);
      if (p != pid || !IsWindowVisible(h)) return true;
      var sb = new StringBuilder(256); GetWindowText(h, sb, 256);
      if (sb.ToString().Contains(part)) { found = h; return false; }
      return true;
    }, IntPtr.Zero);
    return found;
  }
  public static void PostKey(IntPtr h, int vk) {
    int scan = MapVirtualKey((uint)vk, 0);
    IntPtr lpDown = (IntPtr)(1 | (scan << 16));
    IntPtr lpUp = (IntPtr)(unchecked((1 | (scan << 16)) | (1 << 30) | (1u << 31)));
    PostMessage(h, 0x0100, (IntPtr)vk, lpDown);
    System.Threading.Thread.Sleep(60);
    PostMessage(h, 0x0101, (IntPtr)vk, lpUp);
    System.Threading.Thread.Sleep(300);
  }
}
'@
function PrintWin($hwnd, $path) {
  $r = New-Object PK38+RECT
  [PK38]::GetWindowRect($hwnd, [ref]$r) | Out-Null
  $bmp = New-Object System.Drawing.Bitmap(($r.Right - $r.Left), ($r.Bottom - $r.Top))
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc(); [PK38]::PrintWindow($hwnd, $hdc, 0) | Out-Null; $g.ReleaseHdc($hdc); $g.Dispose()
  $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
}
$d = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar'
$docs = Join-Path $d 'docs'
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath (Join-Path $d 'bin\Release\net10.0-windows\PocketGuitar.exe') -PassThru
Start-Sleep -Seconds 4
$h = [PK38]::Find([uint32]$p.Id, 'Fingersonic')
[PK38]::SetWindowPos($h, [IntPtr]::Zero, 20, 0, 1100, 780, 0x0040) | Out-Null
Start-Sleep -Milliseconds 400
$main = [System.Windows.Automation.AutomationElement]::FromHandle($h)
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
function Chords($el) {
  $el.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | ForEach-Object { $_.Current.Name } |
    Where-Object { $_ -match '·' -or $_ -match '弦　.*MIDI' } | ForEach-Object { "  " + ($_ -replace "`r`n", ' / ') }
}
"---- 初始 ----"; Chords $main
[PK38]::PostKey($h, 0x78)   # F9 → 映射「和弦 西北」
"---- 按 F9（映射 dir8）----"; Chords $main
PrintWin $h (Join-Path $docs 'pocket_keymap_f9_dir8.png')
[PK38]::PostKey($h, 0x76)   # F7 → 映射「1 弦」
"---- 按 F7（映射 str1）----"; Chords $main
PrintWin $h (Join-Path $docs 'pocket_keymap_f7_pluck.png')
[PK38]::PostKey($h, 0x51)   # Q → 内置「和弦 北」
"---- 按 Q（内置 dir1）----"; Chords $main
[PK38]::PostKey($h, 0x31)   # 1 → 内置「1 弦」
"---- 按 1（内置 str1）----"; Chords $main
PrintWin $h (Join-Path $docs 'pocket_keymap_builtin_mix.png')
$p | Stop-Process -Force
"完成"


