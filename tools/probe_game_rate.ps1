$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK43 {
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, uint d, uint e);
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
  public static void Click(int x, int y) {
    SetCursorPos(x, y); System.Threading.Thread.Sleep(120);
    mouse_event(0x02, 0, 0, 0, 0); System.Threading.Thread.Sleep(70);
    mouse_event(0x04, 0, 0, 0, 0);
  }
}
'@
function ClickName($dlgH, $name) {
  $el = [System.Windows.Automation.AutomationElement]::FromHandle($dlgH)
  $btn = $el.FindFirst([System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, $name)))
  if ($btn -eq $null) { "  ⚠ 找不到按钮：$name"; return }
  $rc = $btn.Current.BoundingRectangle
  [PK43]::Click([int]($rc.X + $rc.Width / 2), [int]($rc.Y + $rc.Height / 2))
}
$d = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar'
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath (Join-Path $d 'bin\Release\net10.0-windows\PocketGuitar.exe') -PassThru
Start-Sleep -Seconds 5
$h = [PK43]::Find([uint32]$p.Id, 'Fingersonic')
ClickName $h '吉他瀑布流…'
Start-Sleep -Milliseconds 1200
$gh = [PK43]::Find([uint32]$p.Id, '吉他瀑布流')
[PK43]::SetWindowPos($gh, [IntPtr]::Zero, 150, 60, 915, 660, 0x0040) | Out-Null
Start-Sleep -Milliseconds 300
$sw = [System.Diagnostics.Stopwatch]::StartNew()
ClickName $gh '开始'
for ($i = 0; $i -lt 10; $i++) {
  Start-Sleep -Milliseconds 500
  $el = [System.Windows.Automation.AutomationElement]::FromHandle($gh)
  $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
  $txt = $el.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | ForEach-Object { $_.Current.Name } | Where-Object { $_ -match '进度' } | Select-Object -First 1
  "{0,5:N1}s  {1}" -f $sw.Elapsed.TotalSeconds, $txt
}
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
