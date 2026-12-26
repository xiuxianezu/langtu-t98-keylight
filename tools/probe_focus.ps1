$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class PK33 {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool f);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder sb, int n);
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
  public static bool Force(IntPtr h) {
    uint pid; uint tid = GetWindowThreadProcessId(h, out pid);
    AttachThreadInput(GetCurrentThreadId(), tid, true);
    ShowWindow(h, 9); BringWindowToTop(h); SetWindowPos(h, (IntPtr)(-1), 0, 0, 0, 0, 0x0003);
    bool ok = SetForegroundWindow(h);
    AttachThreadInput(GetCurrentThreadId(), tid, false);
    return ok;
  }
  public static void Key(byte vk) {
    keybd_event(vk, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
    keybd_event(vk, 0, 2, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
  }
  public static string Title() { var sb = new StringBuilder(256); GetWindowText(GetForegroundWindow(), sb, 256); return sb.ToString(); }
}
'@
$d = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar'
$exe = Join-Path $d 'bin\Release\net10.0-windows\PocketGuitar.exe'
Get-Process PocketGuitar -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 300
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 4
$h = [PK33]::Find([uint32]$p.Id, 'Fingersonic')
"窗口句柄：" + $h
"强制前台成功：" + [PK33]::Force($h)
Start-Sleep -Milliseconds 700
"当前前台窗口标题：" + [PK33]::Title()
[PK33]::Key(0x76)
Start-Sleep -Milliseconds 700
"按 F7 之后前台标题：" + [PK33]::Title()
$p | Stop-Process -Force
