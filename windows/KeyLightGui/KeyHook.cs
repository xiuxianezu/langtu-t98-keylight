using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace KeyLightGui
{

// 全局低级键盘钩子：灯光通道不回传按键，只能从系统层面监听
public static class KeyHook
{
    const int WH_KEYBOARD_LL = 13, WM_KEYDOWN = 0x0100, WM_SYSKEYDOWN = 0x0104;

    public static readonly ConcurrentQueue<int> Queue = new ConcurrentQueue<int>();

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
        if (nCode >= 0 && ((int)wParam == WM_KEYDOWN || (int)wParam == WM_SYSKEYDOWN))
            Queue.Enqueue(Marshal.PtrToStructure<KBDLLHOOKSTRUCT>(lParam).vkCode);
        return CallNextHookEx(handle, nCode, wParam, lParam);
    }

    // VK 码 → 键名（对应 KeyLayout 里的 Name）
    public static string VkToName(int vk)
    {
        if (vk >= 0x41 && vk <= 0x5A) return ((char)vk).ToString();
        if (vk >= 0x30 && vk <= 0x39)
        {
            char c = (char)vk;
            foreach (var name in KeyMap.Pos.Keys)                       // 主键区 "1!" "2@" …
                if (name.Length > 1 && name[0] == c) return name;
            return c.ToString();
        }
        if (vk >= 0x70 && vk <= 0x7B) return "F" + (vk - 0x6F);

        var sp = new Dictionary<int, string>
        {
            [0x1B] = "Esc", [0x09] = "Tab", [0x14] = "CapsLock", [0x20] = "Space",
            [0x0D] = "enter", [0x08] = "Backspace", [0x10] = "Shift", [0x11] = "Ctrl",
            [0x12] = "Alt", [0x5B] = "Win", [0x25] = "←", [0x27] = "→",
            [0x26] = "↑", [0x28] = "↓",
            [0x2D] = "Insert", [0x2E] = "Del", [0x24] = "Home", [0x23] = "End",
            [0x21] = "PgUp", [0x22] = "PgDn",
        };
        return sp.TryGetValue(vk, out var n) ? n : null;
    }
}
}
