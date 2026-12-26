$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK37 {
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr wp, IntPtr lp);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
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
  public static string FG() { var sb = new StringBuilder(256); GetWindowText(GetForegroundWindow(), sb, 256); return sb.ToString(); }
  public static void PostKey(IntPtr h, int vk) {
    int scan = MapVirtualKey((uint)vk, 0);
    IntPtr lpDown = (IntPtr)(1 | (scan << 16));
    IntPtr lpUp = (IntPtr)(unchecked((1 | (scan << 16)) | (1 << 30) | (1u << 31)));
    PostMessage(h, 0x0100, (IntPtr)vk, lpDown);
    System.Threading.Thread.Sleep(70);
    PostMessage(h, 0x0101, (IntPtr)vk, lpUp);
    System.Threading.Thread.Sleep(200);
  }
  [DllImport("user32.dll")] public static extern int MapVirtualKey(uint code, uint map);
}
'@
$d = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar'
$exe = Join-Path $d 'bin\Release\net10.0-windows\PocketGuitar.exe'
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 4
$h = [PK37]::Find([uint32]$p.Id, 'Fingersonic')
[PK37]::SetWindowPos($h, [IntPtr]::Zero, 20, 0, 1100, 780, 0x0040) | Out-Null
Start-Sleep -Milliseconds 400
"当前前台窗口：" + [PK37]::FG()
$main = [System.Windows.Automation.AutomationElement]::FromHandle($h)
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
function Tail($el) { $el.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | ForEach-Object { $_.Current.Name } | Select-Object -Last 3 | ForEach-Object { "  " + ($_ -replace "`r`n", ' / ') } }
"---- 启动后 ----"; Tail $main
[PK37]::PostKey($h, 0x20)   # 空格 扫弦
"---- PostMessage 空格后 ----"; Tail $main
[PK37]::PostKey($h, 0x76)   # F7 映射 1 弦
"---- PostMessage F7 后 ----"; Tail $main
$p | Stop-Process -Force
