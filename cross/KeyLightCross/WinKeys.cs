using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace KeyLightCross
{
    /// <summary>
    /// Windows 专用兜底：系统的键盘 HID 集合不允许普通进程直接读（mi_01 打不开），
    /// 所以 Windows 上用低级键盘钩子；Linux / macOS 走 hidraw / IOKit 直接读输入报告。
    /// 钩子装不上时再退化为轮询全局键状态。
    /// </summary>
    public static class WinKeySource
    {
        const int WH_KEYBOARD_LL = 13, WM_KEYDOWN = 0x0100, WM_SYSKEYDOWN = 0x0104;

        delegate IntPtr Proc(int nCode, IntPtr wParam, IntPtr lParam);

        [StructLayout(LayoutKind.Sequential)]
        struct KBDLLHOOKSTRUCT { public int vkCode, scanCode, flags, time; public IntPtr dwExtraInfo; }

        [StructLayout(LayoutKind.Sequential)]
        struct MSG { public IntPtr hwnd; public uint message; public IntPtr wParam, lParam; public uint time; public int x, y; }

        [DllImport("user32.dll")] static extern IntPtr SetWindowsHookEx(int id, Proc fn, IntPtr mod, uint tid);
        [DllImport("user32.dll")] static extern bool UnhookWindowsHookEx(IntPtr h);
        [DllImport("user32.dll")] static extern IntPtr CallNextHookEx(IntPtr h, int n, IntPtr w, IntPtr l);
        [DllImport("kernel32.dll")] static extern IntPtr GetModuleHandle(string name);
        [DllImport("user32.dll")] static extern bool PeekMessage(out MSG m, IntPtr h, uint a, uint b, uint remove);
        [DllImport("user32.dll")] static extern bool TranslateMessage(ref MSG m);
        [DllImport("user32.dll")] static extern IntPtr DispatchMessage(ref MSG m);
        [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);

        static Action<int, string> _onDown;

        public static void Run(Action<int, string> onDown, Func<bool> alive)
        {
            _onDown = onDown;
            var hook = SetWindowsHookEx(WH_KEYBOARD_LL, Callback, GetModuleHandle(null), 0);

            if (hook != IntPtr.Zero)
            {
                while (alive())                       // 低级钩子靠消息循环派发，必须在本线程跑
                {
                    MSG m;
                    while (PeekMessage(out m, IntPtr.Zero, 0, 0, 1))
                    {
                        TranslateMessage(ref m);
                        DispatchMessage(ref m);
                    }
                    Thread.Sleep(5);
                }
                UnhookWindowsHookEx(hook);
                return;
            }

            Poll(onDown, alive);                      // 钩子装不上（权限受限）时的退化方案
        }

        static IntPtr Callback(int nCode, IntPtr wParam, IntPtr lParam)
        {
            if (nCode >= 0 && ((int)wParam == WM_KEYDOWN || (int)wParam == WM_SYSKEYDOWN))
            {
                int vk = Marshal.PtrToStructure<KBDLLHOOKSTRUCT>(lParam).vkCode;
                var (idx, name) = VkToKey(vk);
                if (idx > 0) _onDown?.Invoke(idx, name);   // 只做映射+回调，立刻返回，别阻塞输入
            }
            return CallNextHookEx(IntPtr.Zero, nCode, wParam, lParam);
        }

        static void Poll(Action<int, string> onDown, Func<bool> alive)
        {
            var prev = new bool[256];
            while (alive())
            {
                for (int vk = 1; vk < 256; vk++)
                {
                    bool down = (GetAsyncKeyState(vk) & 0x8000) != 0;
                    if (down && !prev[vk])
                    {
                        var (idx, name) = VkToKey(vk);
                        if (idx > 0) onDown(idx, name);
                    }
                    prev[vk] = down;
                }
                Thread.Sleep(3);
            }
        }

        /// <summary>Windows VK 码 → (key_index, 键名)，与 KeyTable 里的名字对齐。</summary>
        public static (int idx, string name) VkToKey(int vk)
        {
            string name = null;

            if (vk >= 0x41 && vk <= 0x5A) name = ((char)vk).ToString();                    // A-Z
            else if (vk >= 0x30 && vk <= 0x39) name = ((char)vk) + "x";                    // 主键区 1..0
            else if (vk >= 0x60 && vk <= 0x69) name = ((char)('0' + (vk - 0x60))) + "x_np"; // 小键盘 0..9
            else if (vk >= 0x70 && vk <= 0x7B) name = "F" + (vk - 0x6F);                   // F1-F12
            else name = vk switch
            {
                0x1B => "Esc", 0x09 => "Tab", 0x14 => "CapsLock", 0x20 => "Space",
                0x0D => "Enter", 0x08 => "Backspace",
                0xA0 => "LShift", 0xA1 => "RShift",
                0xA2 => "Ctrl", 0xA3 => "Ctrl2",
                0xA4 => "Alt", 0xA5 => "Alt2",
                0x5B => "Win", 0x5C => "Win",
                0xC0 => "`~", 0xBD => "-_", 0xBB => "=+", 0xDB => "[{", 0xDD => "]}", 0xDC => "\\|",
                0xBA => ";:", 0xDE => "'\"", 0xBC => ",<", 0xBE => ".>", 0xBF => "/?",
                0x25 => "←", 0x26 => "↑", 0x27 => "→", 0x28 => "↓",
                0x2D => "Insert", 0x2E => "Del", 0x21 => "PgUp", 0x22 => "PgDn",
                0x90 => "num", 0x6A => "*", 0x6B => "+", 0x6D => "-", 0x6E => ".", 0x6F => "/",
                _ => null,
            };

            if (name == null) return (0, null);
            return KeyTable.TryIdx(name, out var idx) ? (idx, name) : (0, name);
        }
    }
}
