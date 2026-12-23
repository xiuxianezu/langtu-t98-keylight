using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using HidSharp;

// ───────────── 设备层：狼途 T98 RGB（2.4G 接收器 VID_1A2C / PID_8FFF，灯光走 MI_00）─────────────
class T98Keyboard
{
    const int VID = 0x1A2C, PID = 0x8FFF;
    HidStream stream;

    public byte[] Table = new byte[6 * 54];   // 6 行 × 18 列，每列 RGB 三字节（扁平存储）

    public bool Connect()
    {
        var dev = DeviceList.Local.GetHidDevices(VID, PID)
                         .FirstOrDefault(d => d.DevicePath.Contains("mi_00"));
        if (dev == null) return false;
        stream = dev.Open();
        stream.ReadTimeout = 300;
        return true;
    }

    // 帧结构： 00 | AA 55 CC 33 | CMD | payload(59B)
    void Send(byte cmd, byte[] payload)
    {
        var buf = new byte[65];
        buf[1] = 0xAA; buf[2] = 0x55; buf[3] = 0xCC; buf[4] = 0x33; buf[5] = cmd;
        if (payload != null) Array.Copy(payload, 0, buf, 6, Math.Min(payload.Length, 59));
        try { stream.Write(buf); } catch (Exception e) { Console.WriteLine("写入失败: " + e.Message); }
    }

    // 切到自定义（逐键）灯效：0x07 参数 + 0x0B 提交，与官方驱动完全一致
    public void EnterCustomMode()
    {
        Send(0x0E, new byte[59]);                                   // 握手，读一次设备信息
        Send(0x07, new byte[] { 0x17, 0x04, 0x03, 0x00, 0x07 });    // 亮度5 / 速度4 / 自定义
        Thread.Sleep(30);
        Send(0x0B, new byte[59]);                                   // 提交模式
        Thread.Sleep(30);
        Drain();
    }

    // 把整张色表下发（6 条 0xF6..0xFB），这是唯一被固件接受的点灯方式
    public void Flush()
    {
        for (byte row = 0; row < 6; row++)
        {
            var payload = new byte[57];        // 3 字节对齐 + 18*3 颜色
            Array.Copy(Table, row * 54, payload, 3, 54);
            Send((byte)(0xF6 + row), payload);
            Thread.Sleep(8);
        }
        Drain();
    }

    void Drain()   // 把设备回包读掉，避免缓冲区堵住
    {
        var r = new byte[65];
        try { while (stream.Read(r, 0, 65) > 0) { } } catch { }
    }

    public void SetKey(int row, int col, byte r, byte g, byte b)
    {
        Table[row * 54 + col * 3 + 0] = r;
        Table[row * 54 + col * 3 + 1] = g;
        Table[row * 54 + col * 3 + 2] = b;
    }

    public void Fill(byte r, byte g, byte b)
    {
        for (int row = 0; row < 6; row++)
            for (int col = 0; col < 18; col++)
                SetKey(row, col, r, g, b);
    }

    public void Clear() => Fill(0, 0, 0);

    public void Close() => stream?.Dispose();
}

// ───────────── 全局键盘钩子：拿到你按了哪个键 ─────────────
static class Hook
{
    public const int WH_KEYBOARD_LL = 13, WM_KEYDOWN = 0x0100, WM_SYSKEYDOWN = 0x0104;
    delegate IntPtr Proc(int nCode, IntPtr wParam, IntPtr lParam);

    [StructLayout(LayoutKind.Sequential)]
    struct KBDLLHOOKSTRUCT { public int vkCode, scanCode, flags, time; public IntPtr dwExtraInfo; }

    [DllImport("user32.dll")] static extern IntPtr SetWindowsHookEx(int id, Proc fn, IntPtr mod, uint tid);
    [DllImport("user32.dll")] static extern bool UnhookWindowsHookEx(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr CallNextHookEx(IntPtr h, int n, IntPtr w, IntPtr l);
    [DllImport("kernel32.dll")] static extern IntPtr GetModuleHandle(string name);

    public static readonly System.Collections.Concurrent.ConcurrentQueue<int> Queue = new();
    static IntPtr handle;
    static Proc proc;   // 必须保持引用，否则被 GC 回收后钩子会崩

    [DllImport("user32.dll")] static extern bool PeekMessage(out MSG m, IntPtr h, uint a, uint b, uint remove);
    [DllImport("user32.dll")] static extern bool TranslateMessage(ref MSG m);
    [DllImport("user32.dll")] static extern IntPtr DispatchMessage(ref MSG m);
    [StructLayout(LayoutKind.Sequential)] struct MSG { public IntPtr hwnd; public uint message; public IntPtr wParam, lParam; public uint time; public int x, y; }

    public static bool Install()
    {
        proc = Callback;
        handle = SetWindowsHookEx(WH_KEYBOARD_LL, proc, GetModuleHandle(null), 0);
        return handle != IntPtr.Zero;
    }

    static IntPtr Callback(int nCode, IntPtr wParam, IntPtr lParam)
    {
        // 回调必须立刻返回，所以只把键码塞进队列，真正的点灯在消息循环里做
        if (nCode >= 0 && ((int)wParam == WM_KEYDOWN || (int)wParam == WM_SYSKEYDOWN))
        {
            var info = Marshal.PtrToStructure<KBDLLHOOKSTRUCT>(lParam);
            Queue.Enqueue(info.vkCode);
        }
        return CallNextHookEx(handle, nCode, wParam, lParam);
    }

    // 低层钩子靠消息循环派发，必须由装钩子的同一个线程调用
    public static void PumpOnce()
    {
        MSG m;
        while (PeekMessage(out m, IntPtr.Zero, 0, 0, 1))
        {
            TranslateMessage(ref m);
            DispatchMessage(ref m);
        }
    }

    public static void Remove() { if (handle != IntPtr.Zero) UnhookWindowsHookEx(handle); }

    // 取 VK 码 → 键名（对应按键表里的名字）
    public static string VkToName(int vk)
    {
        if (vk >= 0x41 && vk <= 0x5A) return ((char)vk).ToString();              // A-Z
        if (vk >= 0x30 && vk <= 0x39)                                            // 主键区数字：1! 2@ …
            return KeyMap.Pos.Keys.FirstOrDefault(k => k[0] == (char)vk && k.Length > 1) ?? ((char)vk).ToString();
        var special = new Dictionary<int, string>
        {
            [0x1B] = "Esc", [0x09] = "Tab", [0x14] = "CapsLock", [0x20] = "Space",
            [0x0D] = "Enter", [0x08] = "Backspace", [0x10] = "Shift", [0x11] = "Ctrl",
            [0x12] = "Alt", [0x5B] = "Win", [0x25] = "<", [0x27] = ">",
            [0x26] = "^", [0x28] = "v",
            [0x2D] = "Insert", [0x2E] = "Del", [0x24] = "Home", [0x23] = "End",
            [0x21] = "PgUp", [0x22] = "PgDn",
        };
        if (vk >= 0x70 && vk <= 0x7B) return "F" + (vk - 0x6F);                  // F1-F12
        return special.TryGetValue(vk, out var n) ? n : null;
    }
}

class Program
{
    static T98Keyboard kb = new T98Keyboard();

    static int Main(string[] args)
    {
        if (!kb.Connect()) { Console.WriteLine("没找到键盘（请确认 2.4G 接收器已插好，且官方驱动已退出）"); return 1; }

        string cmd = args.Length > 0 ? args[0] : "help";

        switch (cmd)
        {
            case "off":
                kb.EnterCustomMode(); kb.Clear(); kb.Flush(); break;

            case "fill":
            {
                var c = ParseColor(args.Length > 1 ? args[1] : "FFFFFF");
                kb.EnterCustomMode(); kb.Fill(c.r, c.g, c.b); kb.Flush();
                Console.WriteLine("全键盘已点亮");
                break;
            }

            case "set":     // set F FF0000
            {
                if (!KeyMap.Pos.TryGetValue(args[1], out var p)) { Console.WriteLine("没有这个键: " + args[1]); return 1; }
                var c = ParseColor(args[2]);
                kb.EnterCustomMode(); kb.Clear(); kb.SetKey(p.Packet, p.Slot, c.r, c.g, c.b); kb.Flush();
                Console.WriteLine($"{args[1]} 已点亮");
                break;
            }

            case "cal":     // 校验坐标：A 红、Esc 绿、Space 蓝
            {
                kb.EnterCustomMode(); kb.Clear();
                foreach (var (n, c) in new[] { ("A", (0xFF, 0x00, 0x00)), ("Esc", (0x00, 0xFF, 0x00)), ("Space", (0x00, 0x00, 0xFF)) })
                {
                    var p = KeyMap.Pos[n];
                    kb.SetKey(p.Packet, p.Slot, (byte)c.Item1, (byte)c.Item2, (byte)c.Item3);
                }
                kb.Flush();
                Console.WriteLine("A 红 / Esc 绿 / Space 蓝");
                break;
            }

            case "demo":    // demo F 3   → 点亮 F，按 3 次后熄灭
            {
                string name = args.Length > 1 ? args[1] : "F";
                int times = args.Length > 2 ? int.Parse(args[2]) : 3;
                return RunDemo(name, times);
            }

            default:
                Console.WriteLine(@"用法:
  T98KeyLight.exe off                全部熄灭
  T98KeyLight.exe fill 2030FF         全键盘单色
  T98KeyLight.exe set F FF0000        只点亮 F 键
  T98KeyLight.exe demo F 3            点亮 F，按 3 次后熄灭");
                break;
        }

        kb.Close();
        return 0;
    }

    static (byte r, byte g, byte b) ParseColor(string s)
    {
        s = s.TrimStart('#');
        return ((byte)Convert.ToInt32(s.Substring(0, 2), 16),
                (byte)Convert.ToInt32(s.Substring(2, 2), 16),
                (byte)Convert.ToInt32(s.Substring(4, 2), 16));
    }

    static int RunDemo(string name, int times)
    {
        if (!KeyMap.Pos.TryGetValue(name, out var p)) { Console.WriteLine("没有这个键: " + name); return 1; }

        kb.EnterCustomMode();
        kb.Clear();
        kb.SetKey(p.Packet, p.Slot, 0xFF, 0x00, 0x00);
        kb.Flush();
        Console.WriteLine($"已点亮 {name} 键（红色），请按它 {times} 次，按完自动熄灭。Ctrl+C 退出。");

        int count = 0;
        string target = name;
        bool running = true;

        void Handle(int vk)
        {
            var pressed = Hook.VkToName(vk);
            if (pressed == null || pressed != target) return;
            count++;
            int left = times - count;
            if (left <= 0)
            {
                kb.SetKey(p.Packet, p.Slot, 0, 0, 0);
                Console.WriteLine($"[{count}] 熄灭");
            }
            else
            {
                byte level = (byte)(255 * left / times);
                kb.SetKey(p.Packet, p.Slot, level, 0, 0);       // 越按越暗
                Console.WriteLine($"[{count}] 剩余 {left} 次，亮度 {level}");
            }
            kb.Flush();
        }

        var worker = new Thread(() =>
        {
            if (!Hook.Install()) { Console.WriteLine("钩子安装失败，请用管理员权限运行"); running = false; return; }
            while (running)
            {
                Hook.PumpOnce();
                while (Hook.Queue.TryDequeue(out var vk)) Handle(vk);
                Thread.Sleep(5);
            }
            Hook.Remove();
        });
        worker.Start();

        Console.CancelKeyPress += (s, e) => { e.Cancel = true; running = false; };
        worker.Join();
        kb.Close();
        return 0;
    }
}
