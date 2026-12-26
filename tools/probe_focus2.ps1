$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK35 {
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int dx, int dy, uint d, uint e);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool f);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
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
  public static void Force(IntPtr h) {
    uint pid; uint tid = GetWindowThreadProcessId(h, out pid);
    AttachThreadInput(GetCurrentThreadId(), tid, true);
    ShowWindow(h, 9); BringWindowToTop(h); SetForegroundWindow(h);
    AttachThreadInput(GetCurrentThreadId(), tid, false);
  }
  public static void Click(int x, int y) {
    SetCursorPos(x, y); System.Threading.Thread.Sleep(150);
    mouse_event(0x02, 0, 0, 0, 0); System.Threading.Thread.Sleep(90);
    mouse_event(0x04, 0, 0, 0, 0); System.Threading.Thread.Sleep(200);
  }
  public static void Key(byte vk) {
    keybd_event(vk, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
    keybd_event(vk, 0, 2, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
  }
}
'@
function PrintWin($hwnd, $path) {
  $r = New-Object PK35+RECT
  [PK35]::GetWindowRect($hwnd, [ref]$r) | Out-Null
  $bmp = New-Object System.Drawing.Bitmap(($r.Right - $r.Left), ($r.Bottom - $r.Top))
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $hdc = $g.GetHdc(); [PK35]::PrintWindow($hwnd, $hdc, 0) | Out-Null; $g.ReleaseHdc($hdc); $g.Dispose()
  $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
}
$d = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar'
$exe = Join-Path $d 'bin\Release\net10.0-windows\PocketGuitar.exe'
$docs = Join-Path $d 'docs'
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 4
$h = [PK35]::Find([uint32]$p.Id, 'Fingersonic')
$r = New-Object PK35+RECT
[PK35]::SetWindowPos($h, [IntPtr]::Zero, 20, 0, 1100, 780, 0x0040) | Out-Null
Start-Sleep -Milliseconds 400
[PK35]::GetWindowRect($h, [ref]$r) | Out-Null
[PK35]::Force($h); Start-Sleep -Milliseconds 500

# 先点一下画面空白（让焦点离开下拉框），再按键盘
[PK35]::Click($r.Left + 500, $r.Top + 420)
Start-Sleep -Milliseconds 400
"点击画面后按 F7（映射=1 弦）"
[PK35]::Key(0x76); Start-Sleep -Milliseconds 900
$main = [System.Windows.Automation.AutomationElement]::FromHandle($h)
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
$main.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | ForEach-Object { $_.Current.Name } | Where-Object { $_ -match '弦　MIDI|和弦 (北|东|西|南)|真机和弦' } | ForEach-Object { "  " + $_ }
PrintWin $h (Join-Path $docs 'pocket_keymap_after_click_f7.png')
$p | Stop-Process -Force
