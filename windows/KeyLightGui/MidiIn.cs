using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace KeyLightGui
{
    /// <summary>
    /// 系统 MIDI 输入（winmm）。用来接真实 MIDI 设备：Fingersonic 口袋吉他（USB MIDI）、
    /// loopMIDI 之类的虚拟端口，或任何 GM 键盘。收到短报文后按类型分发事件。
    /// 注意：回调运行在 winmm 自己的线程上，UI 层必须用 BeginInvoke 切回界面线程。
    /// </summary>
    public sealed class MidiIn
    {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct MIDIINCAPS
        {
            public ushort wMid, wPid;
            public uint vDriverVersion;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string szPname;
            public uint dwSupport;
        }

        delegate void MidiInProc(IntPtr hMidiIn, uint wMsg, IntPtr dwInstance, IntPtr dwParam1, IntPtr dwParam2);

        [DllImport("winmm.dll")] static extern uint midiInGetNumDevs();
        [DllImport("winmm.dll", CharSet = CharSet.Unicode)]
        static extern uint midiInGetDevCaps(IntPtr id, out MIDIINCAPS caps, uint size);
        [DllImport("winmm.dll")] static extern uint midiInOpen(out IntPtr h, uint deviceId, MidiInProc cb, IntPtr inst, uint flags);
        [DllImport("winmm.dll")] static extern uint midiInStart(IntPtr h);
        [DllImport("winmm.dll")] static extern uint midiInStop(IntPtr h);
        [DllImport("winmm.dll")] static extern uint midiInReset(IntPtr h);
        [DllImport("winmm.dll")] static extern uint midiInClose(IntPtr h);

        const uint CALLBACK_FUNCTION = 0x00030000;
        const uint MIM_DATA = 0x3C3;

        IntPtr _h;
        MidiInProc _proc;       // 必须持有委托实例，否则被 GC 回收后回调直接崩

        public bool IsOpen => _h != IntPtr.Zero;
        public int DeviceId { get; private set; } = -1;
        public string DeviceName { get; private set; } = "";

        /// <summary>Note On：音高、力度、通道、原始 3 字节报文。</summary>
        public event Action<int, int, int, int> NoteOn;
        /// <summary>Note Off（含 0x90 力度 0 的写法）：音高、通道。</summary>
        public event Action<int, int> NoteOff;
        /// <summary>其他报文（CC / Program / 时钟等），已格式化成十六进制字符串。</summary>
        public event Action<string> RawMessage;

        public static List<(int id, string name)> Enumerate()
        {
            var list = new List<(int, string)>();
            uint n = midiInGetNumDevs();
            for (uint i = 0; i < n; i++)
            {
                if (midiInGetDevCaps((IntPtr)i, out var caps, (uint)Marshal.SizeOf<MIDIINCAPS>()) != 0) continue;
                list.Add(((int)i, caps.szPname ?? ("MIDI In " + i)));
            }
            return list;
        }

        public bool Open(int deviceId)
        {
            Close();
            _proc = OnMidiIn;
            uint r = midiInOpen(out _h, (uint)deviceId, _proc, IntPtr.Zero, CALLBACK_FUNCTION);
            if (r != 0)
            {
                _h = IntPtr.Zero;
                return false;
            }
            midiInStart(_h);
            DeviceId = deviceId;
            foreach (var d in Enumerate())
                if (d.id == deviceId) { DeviceName = d.name; break; }
            return true;
        }

        public void Close()
        {
            if (!IsOpen) { DeviceId = -1; DeviceName = ""; return; }
            try { midiInStop(_h); midiInReset(_h); midiInClose(_h); } catch { }
            _h = IntPtr.Zero;
            DeviceId = -1;
            DeviceName = "";
        }

        void OnMidiIn(IntPtr h, uint msg, IntPtr inst, IntPtr p1, IntPtr p2)
        {
            if (msg != MIM_DATA) return;
            int m = (int)p1.ToInt64();
            int status = m & 0xFF, b1 = (m >> 8) & 0xFF, b2 = (m >> 16) & 0xFF;
            int cmd = status & 0xF0, ch = status & 0x0F;

            if (cmd == 0x90 && b2 > 0)
                NoteOn?.Invoke(b1, b2, ch, m & 0xFFFFFF);
            else if (cmd == 0x80 || (cmd == 0x90 && b2 == 0))
                NoteOff?.Invoke(b1, ch);
            else
                RawMessage?.Invoke($"{cmd:X2} {b1:X2} {b2:X2}  通道 {ch + 1}");
        }
    }
}
