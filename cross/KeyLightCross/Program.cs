using System;
using System.Linq;
using System.Text;

namespace KeyLightCross
{
    /// <summary>HID Usage ID → key_index。键盘接口给的是 HID usage，不是 Windows 的 VK 码。</summary>
    public static class HidUsage
    {
        public static (int idx, string name) Lookup(byte u)
        {
            string name = null;

            if (u >= 0x04 && u <= 0x1D) name = ((char)('A' + (u - 0x04))).ToString();      // A-Z
            else if (u >= 0x1E && u <= 0x26) name = ((char)('1' + (u - 0x1E))) + "x";        // 1..9（主键区）
            else if (u == 0x27) name = "0x";
            else if (u >= 0x3A && u <= 0x45) name = "F" + (u - 0x39);                       // F1-F12
            else if (u >= 0x59 && u <= 0x61) name = ((char)('1' + (u - 0x59))) + "x_np";     // 小键盘 1..9
            else if (u == 0x62) name = "0x_np";
            else if (u == 0xE0) name = "Ctrl";
            else if (u == 0xE1) name = "LShift";
            else if (u == 0xE2) name = "Alt";
            else if (u == 0xE3) name = "Win";
            else if (u == 0xE4) name = "Ctrl2";
            else if (u == 0xE5) name = "RShift";
            else if (u == 0xE6) name = "Alt2";
            else if (u == 0xE7) name = "Win";
            else name = u switch
            {
                0x28 => "Enter", 0x29 => "Esc", 0x2A => "Backspace", 0x2B => "Tab", 0x2C => "Space",
                0x2D => "-_", 0x2E => "=+", 0x2F => "[{", 0x30 => "]}", 0x31 => "\\|",
                0x33 => ";:", 0x34 => "'\"", 0x35 => "`~", 0x36 => ",<", 0x37 => ".>", 0x38 => "/?",
                0x39 => "CapsLock",
                0x49 => "Insert", 0x4B => "PgUp", 0x4C => "Del", 0x4E => "PgDn",
                0x4F => "→", 0x50 => "←", 0x51 => "↓", 0x52 => "↑",
                0x53 => "num", 0x54 => "/", 0x55 => "*", 0x56 => "-", 0x57 => "+", 0x58 => "enter",
                0x63 => ".",
                _ => null,
            };

            if (name == null) return (0, null);
            return KeyTable.TryIdx(name, out var idx) ? (idx, name) : (0, name);
        }
    }

    static class Program
    {
        static int Main(string[] args)
        {
            Console.OutputEncoding = Encoding.UTF8;
            string cmd = args.Length > 0 ? args[0].ToLowerInvariant() : "help";

            if (cmd is "help" or "-h" or "--help" or "?")
            {
                Console.WriteLine(@"跨平台单键点灯 —— 狼途 T98 RGB（VID 1A2C / PID 8FFF）

  T98KeyLightCross list                 列出所有 HID 接口（排查用，不写设备）
  T98KeyLightCross probe                连接并报告灯光/按键通道是否可用（不写设备）
  T98KeyLightCross keys                 列出全部键名与 key_index
  T98KeyLightCross off                  全部熄灭
  T98KeyLightCross fill 2030FF          全键盘单色
  T98KeyLightCross set F FF0000         只点亮 F（其余熄灭）
  T98KeyLightCross demo F 3             点亮 F，按 3 次后熄灭
  T98KeyLightCross watch                实时打印你按下了哪个键（用来确认键名）

键名不区分大小写，也可以直接写 key_index，例如  set 62 FF0000");
                return 0;
            }

            if (cmd == "list")
            {
                foreach (var s in T98Hid.Enumerate()) Console.WriteLine(s);
                return 0;
            }

            if (cmd == "keys")
            {
                foreach (var e in KeyTable.All.Where(e => e.Idx > 0))
                    Console.WriteLine($"{e.Idx,4}  {e.Name}");
                return 0;
            }

            var kb = new T98Hid();
            var (light, keys) = kb.Open();

            if (cmd == "probe")
            {
                Console.WriteLine($"灯光通道: {(light ? "OK" : "不可用")}" +
                                  (light ? $"（PID {kb.ConnectedPid:X4} {(kb.ConnectedPid == T98Hid.PidWired ? "有线" : "2.4G 接收器")}）" : ""));
                var keyOk = kb.KeyCaptureAvailable;
                Console.WriteLine($"按键通道: {(keyOk ? "OK" : "不可用")}{(keyOk && !keys ? "（Windows 键状态轮询）" : "")}");
                if (light) Console.WriteLine($"  灯光接口 {kb.LightDevice.DevicePath}");
                if (keys) Console.WriteLine($"  按键接口 {kb.KeyDevice.DevicePath}");
                else if (kb.KeyOpenError != "") Console.WriteLine("  按键接口打不开:" + kb.KeyOpenError);
                if (!light) PrintHints();
                kb.Dispose();
                return light ? 0 : 2;
            }

            if (!light)
            {
                Console.Error.WriteLine("没找到灯光通道。请确认 2.4G 接收器已插好，并已退出官方驱动。");
                PrintHints();
                kb.Dispose();
                return 2;
            }

            int rc = 0;
            switch (cmd)
            {
                case "off":
                    kb.EnterCustomMode(); kb.Fill(0, 0, 0); kb.Flush();
                    Console.WriteLine("已全部熄灭");
                    break;

                case "fill":
                {
                    var c = ParseColor(Arg(args, 1, "2030FF"));
                    kb.EnterCustomMode(); kb.Fill(c.r, c.g, c.b); kb.Flush();
                    Console.WriteLine($"全键盘已点亮 #{c.r:X2}{c.g:X2}{c.b:X2}");
                    break;
                }

                case "set":
                {
                    int idx = ResolveKey(Arg(args, 1, "F"));
                    if (idx <= 0) { rc = 1; break; }
                    var c = ParseColor(Arg(args, 2, "FF0000"));
                    kb.EnterCustomMode(); kb.Fill(0, 0, 0); kb.SetKey(idx, c.r, c.g, c.b); kb.Flush();
                    Console.WriteLine($"{KeyTable.NameOf(idx)} 已点亮 #{c.r:X2}{c.g:X2}{c.b:X2}");
                    break;
                }

                case "demo":
                {
                    int idx = ResolveKey(Arg(args, 1, "F"));
                    if (idx <= 0) { rc = 1; break; }
                    int times = int.Parse(Arg(args, 2, "3"));
                    rc = RunDemo(kb, idx, times);
                    break;
                }

                case "watch":
                {
                    if (!kb.KeyCaptureAvailable) { Console.Error.WriteLine("没找到按键通道，无法监听按键。"); rc = 2; break; }
                    Console.WriteLine("实时监听中，按 Ctrl+C 退出：");
                    kb.KeyDown += (idx, name) => Console.WriteLine($"  {name}  (key_index={idx})");
                    kb.StartKeyReader();
                    WaitCtrlC();
                    break;
                }

                default:
                    Console.Error.WriteLine("未知命令: " + cmd + "（试试 help）");
                    rc = 1;
                    break;
            }

            kb.Dispose();
            return rc;
        }

        static int RunDemo(T98Hid kb, int idx, int times)
        {
            kb.EnterCustomMode();
            kb.Fill(0, 0, 0);
            kb.SetKey(idx, 0xFF, 0x00, 0x00);
            kb.Flush();

            string name = KeyTable.NameOf(idx);
            Console.WriteLine($"已点亮 {name}（红）。请按它 {times} 次，按完自动熄灭。Ctrl+C 退出。");

            if (!kb.KeyCaptureAvailable)
            {
                Console.Error.WriteLine("警告：按键通道不可用，只能用 watch 之外的设备自行验证 —— 演示结束。");
                return 2;
            }

            int count = 0, last = -1;
            kb.KeyDown += (hit, n) =>
            {
                if (hit != idx) return;
                int c = System.Threading.Interlocked.Increment(ref count);
                if (c == last) return;

                int left = times - c;
                if (left <= 0)
                {
                    kb.SetKey(idx, 0, 0, 0);
                    kb.Flush();
                    Console.WriteLine($"[{c}] 熄灭");
                }
                else
                {
                    byte level = (byte)(0xFF * left / times);      // 越按越暗，纯软件侧缩放
                    kb.SetKey(idx, level, 0, 0);
                    kb.Flush();
                    Console.WriteLine($"[{c}] 还有 {left} 次，亮度 {level}");
                }
            };

            kb.StartKeyReader();
            WaitCtrlC();
            kb.Fill(0, 0, 0); kb.Flush();                          // 退出时收尾，别让键一直亮着
            return 0;
        }

        static void WaitCtrlC()
        {
            using var done = new System.Threading.ManualResetEventSlim(false);
            Console.CancelKeyPress += (s, e) => { e.Cancel = true; done.Set(); };
            done.Wait();
        }

        static string Arg(string[] a, int i, string def) => a.Length > i ? a[i] : def;

        static int ResolveKey(string s)
        {
            if (int.TryParse(s, out var num)) return num;
            if (KeyTable.TryIdx(s, out var idx)) return idx;
            Console.Error.WriteLine($"没有这个键: {s}（用 keys 命令查看全部键名）");
            return -1;
        }

        static (byte r, byte g, byte b) ParseColor(string s)
        {
            s = s.TrimStart('#'); s = s.Trim();
            if (s.Length == 3) s = string.Concat(s.Select(ch => new string(ch, 2)));
            if (s.Length != 6) throw new FormatException("颜色要写成 RRGGBB，例如 FF0000");
            return ((byte)Convert.ToInt32(s.Substring(0, 2), 16),
                    (byte)Convert.ToInt32(s.Substring(2, 2), 16),
                    (byte)Convert.ToInt32(s.Substring(4, 2), 16));
        }

        static void PrintHints()
        {
            Console.WriteLine("排查提示：");
            Console.WriteLine("  Windows：先退出官方 DeviceDriver.exe；驱动没装也能用（HID 是系统自带的）。");
            Console.WriteLine("  Linux：需要 udev 规则放行 hidraw，例如 /etc/udev/rules.d/99-langtu-t98.rules");
            Console.WriteLine("         SUBSYSTEM==\"hidraw\", ATTRS{idVendor}==\"1a2c\", ATTRS{idProduct}==\"8fff\", MODE=\"0666\"");
            Console.WriteLine("         然后 sudo udevadm control --reload && sudo udevadm trigger，重新插接收器。");
            Console.WriteLine("  macOS：HidSharp 的 macOS 后端能力有限；若读按键失败，用 sudo 运行或改用 hidapi 方案。");
        }
    }
}

