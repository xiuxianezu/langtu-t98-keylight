using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using HidSharp;

namespace KeyLightCross
{
    /// <summary>
    /// 狼途 T98 RGB 的跨平台驱动层（Windows / Linux / macOS，统一走 HidSharp 的 hid.dll / hidraw / IOKit 后端）。
    /// 灯光通道：65 字节 Output 报告的接口（UsagePage 0xFF02 / Usage 0x0002）。
    /// 按键通道：标准 boot keyboard 输入报告（UsagePage 0x0001 / Usage 0x0006）。
    /// Windows 上该接口被系统独占，打不开时由 WinKeys 兜底。
    /// </summary>
    public sealed class T98Hid : IDisposable
    {
        public const int Vid = 0x1A2C, Pid = 0x8FFF;
        public const int Packets = 6, Slots = 18;

        public HidDevice LightDevice { get; private set; }
        public HidDevice KeyDevice { get; private set; }

        HidStream _light, _keys;
        Thread _reader;
        volatile bool _run;

        public byte[] Table = new byte[Packets * Slots * 3];

        /// <summary>按键通道打开失败时的原因，排查用。</summary>
        public string KeyOpenError { get; private set; } = "";

        /// <summary>包号 = idx/18，槽号 = idx%18，颜色从 payload 第 0 字节起。</summary>
        public static (int Packet, int Slot) SlotOf(int idx) => (idx / 18, idx % 18);

        /// <summary>枚举同一 VID/PID 下的所有 HID 接口，用于排查。</summary>
        public static string[] Enumerate()
        {
            try
            {
                return DeviceList.Local.GetHidDevices(Vid, Pid)
                    .OrderBy(d => d.DevicePath)
                    .Select(d => $"{d.DevicePath}\n    in={d.MaxInputReportLength} out={d.MaxOutputReportLength}")
                    .DefaultIfEmpty("(没有找到 VID_1A2C / PID_8FFF 的 HID 设备)")
                    .ToArray();
            }
            catch (Exception e) { return new[] { "枚举失败: " + e.Message }; }
        }

        /// <summary>打开设备。返回 (灯光通道是否成功, 按键通道是否成功)。</summary>
        public (bool light, bool keys) Open()
        {
            var all = DeviceList.Local.GetHidDevices(Vid, Pid).ToList();
            if (all.Count == 0) return (false, false);

            // 灯光通道：唯一能发 65 字节 Output 报告的那个接口
            LightDevice = all.FirstOrDefault(d => d.MaxOutputReportLength >= 65);

            // 按键通道：标准 boot keyboard 输入报告 = 8 字节；Windows 上 HidSharp 会带 1 字节 ReportID，所以是 9
            // 依次试候选接口，把每次失败原因记下来，方便在不同平台上排查
            var cands = all.Where(d => d != LightDevice && d.MaxInputReportLength >= 8 && d.MaxInputReportLength <= 16)
                           .OrderBy(d => Math.Abs(d.MaxInputReportLength - 8))
                           .ToList();
            foreach (var d in cands)
            {
                try
                {
                    if (d.TryOpen(out var s)) { KeyDevice = d; _keys = s; }
                }
                catch (Exception e) { KeyOpenError += "\n  " + d.DevicePath + " → " + e.Message; }
                if (_keys != null) break;
            }
            if (_keys == null && cands.Count == 0) KeyOpenError = "（没有 8~16 字节输入报告的候选接口）";

            bool lightOk = false, keysOk = _keys != null;

            if (LightDevice != null && LightDevice.TryOpen(out _light))
            {
                _light.ReadTimeout = 300;
                lightOk = true;
            }

            if (keysOk) _keys.ReadTimeout = 50;

            return (lightOk, keysOk);
        }

        // ───────────── 写：灯光 ─────────────

        void Send(byte cmd, byte[] payload)
        {
            if (_light == null) return;
            var buf = new byte[65];
            buf[1] = 0xAA; buf[2] = 0x55; buf[3] = 0xCC; buf[4] = 0x33; buf[5] = cmd;
            if (payload != null) Array.Copy(payload, 0, buf, 6, Math.Min(payload.Length, 59));
            try { _light.Write(buf); } catch (Exception e) { Console.Error.WriteLine("写入失败: " + e.Message); }
        }

        /// <summary>握手 + 切到自定义（逐键）灯效：0x0E → 0x07 → 0x0B。</summary>
        public void EnterCustomMode()
        {
            Send(0x0E, new byte[59]);
            Send(0x07, new byte[] { 0x17, 0x04, 0x03, 0x00, 0x07 });   // 亮度 5 / 速度 4 / 自定义
            Thread.Sleep(30);
            Send(0x0B, new byte[59]);
            Thread.Sleep(30);
            Drain();
        }

        /// <summary>下发整张色表（6 条 0xF6..0xFB），固件唯一接受的点灯方式。</summary>
        public void Flush()
        {
            if (_light == null) return;
            for (byte p = 0; p < Packets; p++)
            {
                var payload = new byte[57];
                Array.Copy(Table, p * 54, payload, 0, 54);      // 颜色就在 payload 字节 0..53，没有前缀
                Send((byte)(0xF6 + p), payload);
                Thread.Sleep(6);
            }
            Drain();
        }

        void Drain()
        {
            var r = new byte[65];
            try { while (_light.Read(r, 0, r.Length) > 0) { } } catch { }
        }

        public void SetSlot(int packet, int slot, byte r, byte g, byte b)
        {
            if (packet < 0 || packet >= Packets || slot < 0 || slot >= Slots) return;
            int o = packet * 54 + slot * 3;
            Table[o] = r; Table[o + 1] = g; Table[o + 2] = b;
        }

        public void SetKey(int idx, byte r, byte g, byte b)
        {
            if (idx <= 0) return;                                  // idx 0 是无字占位键，没有灯
            var (p, s) = SlotOf(idx);
            SetSlot(p, s, r, g, b);
        }

        public void Fill(byte r, byte g, byte b)
        {
            for (int i = 0; i < Table.Length; i += 3) { Table[i] = r; Table[i + 1] = g; Table[i + 2] = b; }
        }

        // ───────────── 读：按键 ─────────────

        /// <summary>按下某个键时触发（在独立线程上，回调里别做重活）。参数为 key_index 与键名。</summary>
        public event Action<int, string> KeyDown;

        /// <summary>按键来源说明：HID 输入报告（Linux/macOS）或 Windows 键状态轮询。</summary>
        public string KeySource { get; private set; } = "无";

        /// <summary>按键通道是否可用（Windows 上不需要真打开接口，靠钩子/轮询也可以）。</summary>
        public bool KeyCaptureAvailable => _keys != null || OperatingSystem.IsWindows();

        /// <summary>开始监听按键：优先读键盘接口的标准输入报告，Windows 上退回系统级监听。</summary>
        public bool StartKeyReader()
        {
            if (_run) return true;
            _run = true;

            if (_keys != null)
            {
                KeySource = "HID 输入报告";
                _reader = new Thread(HidLoop) { IsBackground = true, Name = "t98-keys" };
                _reader.Start();
                return true;
            }

            if (OperatingSystem.IsWindows())
            {
                KeySource = "Windows 键盘钩子";
                _reader = new Thread(() => WinKeySource.Run((i, n) => KeyDown?.Invoke(i, n), () => _run))
                { IsBackground = true, Name = "win-keys" };
                _reader.Start();
                return true;
            }

            KeySource = "无";
            _run = false;
            return false;
        }

        void HidLoop()
        {
            var buf = new byte[16];
            var prev = new HashSet<byte>();
            while (_run)
            {
                int n;
                try { n = _keys.Read(buf, 0, buf.Length); }
                catch { Thread.Sleep(10); continue; }

                if (n < 8) continue;
                // 兼容带 ReportID 的报告：真正的 HID 键盘报告总是最后 8 字节
                int o = n - 8;
                var cur = new HashSet<byte>();
                for (int i = 2; i < 8; i++)                       // 6 个滚动按键槽
                {
                    byte u = buf[o + i];
                    if (u >= 0x04) cur.Add(u);                     // 0x00 空槽、0x01 是 ErrorRollOver
                }
                for (int b = 0; b < 8; b++)                        // 修饰键（Ctrl/Shift/Alt/Win 左右各一）
                    if ((buf[o] & (1 << b)) != 0) cur.Add((byte)(0xE0 + b));

                foreach (var u in cur)
                {
                    if (prev.Contains(u)) continue;
                    var (idx, name) = HidUsage.Lookup(u);
                    if (idx > 0) KeyDown?.Invoke(idx, name);
                }
                prev = cur;
            }
        }

        public void StopKeyReader()
        {
            _run = false;
            try { _reader?.Join(300); } catch { }
        }

        public void Dispose()
        {
            StopKeyReader();
            try { _light?.Dispose(); } catch { }
            try { _keys?.Dispose(); } catch { }
            _light = null; _keys = null;
        }
    }
}
