$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK14 {
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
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
}
'@
function PrintWin($hwnd, $path) {
  $r = New-Object PK14+RECT
  [PK14]::GetWindowRect($hwnd, [ref]$r) | Out-Null
  $w = $r.Right - $r.Left; $hh = $r.Bottom - $r.Top
  if ($w -le 0 -or $hh -le 0) { "窗口尺寸异常: $w x $hh"; return }
  $bmp = New-Object System.Drawing.Bitmap($w, $hh)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc(); [PK14]::PrintWindow($hwnd, $hdc, 0) | Out-Null; $g.ReleaseHdc($hdc); $g.Dispose()
  $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
}

$exe = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\KeyLightGui\bin\Release\net10.0-windows\T98KeyLightGui.exe'
$out = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\KeyLightGui\docs\main_no_pocket.png'
Get-Process T98KeyLightGui -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 4
if ($p.HasExited) { "进程退出: " + $p.ExitCode; exit 1 }
$h = [PK14]::Find([uint32]$p.Id, 'T98')
[PK14]::SetWindowPos($h, [IntPtr]::Zero, 20, 0, 1250, 860, 0x0040) | Out-Null
Start-Sleep -Milliseconds 600
PrintWin $h $out

$form = [System.Windows.Automation.AutomationElement]::FromHandle($h)
$c = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
$names = @()
foreach ($e in $form.FindAll([System.Windows.Automation.TreeScope]::Descendants, $c)) { $names += $e.Current.Name }
"窗口按钮里是否还有『口袋吉他』：" + ($names -contains '口袋吉他')
"现有按钮：" + ($names -join '、')
"进程仍在运行：" + (!$p.HasExited)
