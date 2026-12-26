using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace KeyLightGui
{

// 全局低级键盘钩子：灯光通道不回传按键，只能从系统层面监听
public static class KeyHook
{
    const int WH_KEYBOARD_LL = 13, WM_KEYDOWN = 0x0100, WM_SYSKEYDOWN = 0x0104;
    const int WM_KEYUP = 0x0101, WM_SYSKEYUP = 0x0105;

    /// <summary>按键队列：编码 = vk | (扫描码 &lt;&lt; 8) | (扩展键 ? 0x10000 : 0) | (抬起 ? 0x20000 : 0)。</summary>
    public static readonly ConcurrentQueue<int> Queue = new ConcurrentQueue<int>();

    public const int UpFlag = 0x20000;

    delegate IntPtr Proc(int nCode, IntPtr wParam, IntPtr lParam);

    [StructLayout(LayoutKind.Sequential)]
    struct KBDLLHOOKSTRUCT { public int vkCode, scanCode, flags, time; public IntPtr dwExtraInfo; }

    [DllImport("user32.dll")] static extern IntPtr SetWindowsHookEx(int id, Proc fn, IntPtr mod, uint tid);
    [DllImport("user32.dll")] static extern bool UnhookWindowsHookEx(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr CallNextHookEx(IntPtr h, int n, IntPtr w, IntPtr l);
    [DllImport("kernel32.dll")] static extern IntPtr GetModuleHandle(string name);

    static IntPtr handle;
    static Proc proc;    // 必须保留引用，否则被 GC 回收后钩子失效

    public static bool Install()
    {
        if (handle != IntPtr.Zero) return true;
        proc = Callback;
        handle = SetWindowsHookEx(WH_KEYBOARD_LL, proc, GetModuleHandle(null), 0);
        return handle != IntPtr.Zero;
    }

    public static void Uninstall()
    {
        if (handle != IntPtr.Zero) { UnhookWindowsHookEx(handle); handle = IntPtr.Zero; }
    }

    static IntPtr Callback(int nCode, IntPtr wParam, IntPtr lParam)
    {
        // 回调必须立刻返回：只入队，点灯交给界面线程的定时器
        int msg = (int)wParam;
        if (nCode >= 0 && (msg == WM_KEYDOWN || msg == WM_SYSKEYDOWN || msg == WM_KEYUP || msg == WM_SYSKEYUP))
        {
            var s = Marshal.PtrToStructure<KBDLLHOOKSTRUCT>(lParam);
            int code = (s.vkCode & 0xFF) | ((s.scanCode & 0xFF) << 8);
            if ((s.flags & 0x01) != 0) code |= 0x10000;      // 扩展键：小键盘回车、右 Ctrl/Alt、方向键
            if (msg == WM_KEYUP || msg == WM_SYSKEYUP) code |= UpFlag;
            Queue.Enqueue(code);
        }
        return CallNextHookEx(handle, nCode, wParam, lParam);
    }

    static readonly Dictionary<int, string> Oem = new Dictionary<int, string>
    {
        [0xBA] = ";:",   // ;
        [0xBB] = "=+",   // =
        [0xBC] = ",<",   // ,
        [0xBD] = "-_",   // -
        [0xBE] = ".>",   // .
        [0xBF] = "/?",   // /
        [0xC0] = "`~",   // `
        [0xDB] = "[{",   // [
        [0xDC] = "\\|",  // \
        [0xDD] = "]}",   // ]
        [0xDE] = "'\"",  // '
    };

    // 主键盘数字（键帽上印两个字符，KeyMap 里的名字就是 "1!" 这种）
    static readonly string[] DigitNames = { "1!", "2@", "3#", "4$", "5%", "6^", "7&", "8*", "9(", "0)" };

    // VK/扫描码 → 键名（对应 KeyMap.Pos 里的 Name）
    public static string VkToName(int code)
    {
        int vk = code & 0xFF;
        int scan = (code >> 8) & 0xFF;
        bool ext = (code & 0x10000) != 0;

        if (vk >= 0x41 && vk <= 0x5A) return ((char)vk).ToString();          // A-Z
        if (vk >= 0x31 && vk <= 0x39) return DigitNames[vk - 0x31];
        if (vk == 0x30) return DigitNames[9];
        if (vk >= 0x70 && vk <= 0x7B) return "F" + (vk - 0x6F);              // F1-F12

        // 小键盘数字与运算符（和主键区是两个不同的 key_index）
        if (vk >= 0x60 && vk <= 0x69) return ((char)('0' + (vk - 0x60))).ToString();
        switch (vk)
        {
            case 0x6A: return "*";
            case 0x6B: return "-";
            case 0x6C: return "+";
            case 0x6E: return ".";
            case 0x6F: return "/";
        }

        if (Oem.TryGetValue(vk, out var oem)) return oem;

        // 左右靠扫描码区分：同一个 VK 但键位不同
        switch (vk)
        {
            case 0x10: return scan == 0x36 ? "ShiftR" : "Shift";
            case 0x11: return ext ? "CtrlR" : "Ctrl";
            case 0x12: return ext ? "AltR" : "Alt";
            case 0x0D: return ext ? "enter" : "Enter";                      // 小键盘回车 / 主回车
        }

        var sp = new Dictionary<int, string>
        {
            [0x1B] = "Esc", [0x09] = "Tab", [0x14] = "CapsLock", [0x20] = "Space",
            [0x08] = "Backspace", [0x5B] = "Win", [0x25] = "←", [0x27] = "→",
            [0x26] = "↑", [0x28] = "↓",
            [0x2D] = "Insert", [0x2E] = "Del", [0x24] = "Home", [0x23] = "End",
            [0x21] = "PgUp", [0x22] = "PgDn", [0x2C] = "PrintScreen", [0x91] = "ScrollLock",
        };
        return sp.TryGetValue(vk, out var n) ? n : null;
    }
}
}
