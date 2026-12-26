$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK36 {
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool f);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId2(IntPtr h, out uint pid);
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
  public static void Force(IntPtr h) {
    uint pid; uint tid = GetWindowThreadProcessId(h, out pid);
    AttachThreadInput(GetCurrentThreadId(), tid, true);
    ShowWindow(h, 9); BringWindowToTop(h); SetForegroundWindow(h);
    AttachThreadInput(GetCurrentThreadId(), tid, false);
  }
  public static void Key(byte vk) {
    keybd_event(vk, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(80);
    keybd_event(vk, 0, 2, UIntPtr.Zero); System.Threading.Thread.Sleep(80);
  }
}
'@
$d = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar'
$exe = Join-Path $d 'bin\Release\net10.0-windows\PocketGuitar.exe'
$bin = Join-Path $d 'bin\Release\net10.0-windows'
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 4
$h = [PK36]::Find([uint32]$p.Id, 'Fingersonic')
[PK36]::SetWindowPos($h, [IntPtr]::Zero, 20, 0, 1100, 780, 0x0040) | Out-Null
[PK36]::Force($h); Start-Sleep -Milliseconds 600
$main = [System.Windows.Automation.AutomationElement]::FromHandle($h)
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
function RightPaneTail($el) {
  $el.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | ForEach-Object { $_.Current.Name } | Select-Object -Last 12
}
"---- 启动后最后 12 条文本 ----"
RightPaneTail $main | ForEach-Object { "  " + ($_ -replace "`r`n", ' / ') }
[PK36]::Key(0x20)      # 空格 = 扫弦（内置）
Start-Sleep -Milliseconds 1000
"---- 按空格后 ----"
RightPaneTail $main | ForEach-Object { "  " + ($_ -replace "`r`n", ' / ') }
[PK36]::Key(0x76)      # F7 = 映射 1 弦
Start-Sleep -Milliseconds 1000
"---- 按 F7 后 ----"
RightPaneTail $main | ForEach-Object { "  " + ($_ -replace "`r`n", ' / ') }
"---- 配置文件当前内容 ----"
Get-Content (Join-Path $bin '键位映射.json') -Raw
$p | Stop-Process -Force
