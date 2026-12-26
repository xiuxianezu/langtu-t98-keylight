using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace KeyLightGui
{
    /// <summary>下拉框条目：Id 为设备号，-1 表示不使用。</summary>
    public sealed class MidiDeviceItem
    {
        public int Id { get; }
        public string Name { get; }
        public MidiDeviceItem(int id, string name) { Id = id; Name = name; }
        public override string ToString() => Name;
    }

    /// <summary>
    /// 系统 MIDI 输出（winmm）。选一个设备后把键盘按键转成 MIDI 音符发出去：
    /// 选 Microsoft GS Wavetable 就是"键盘当琴弹"；选 loopMIDI / teVirtualMIDI 的虚拟端口，
    /// DAW、FreePiano 等就能把这块 T98 当 MIDI 键盘接收。
    /// </summary>
    public sealed class MidiOut
    {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct MIDIOUTCAPS
        {
            public ushort wMid, wPid;
            public uint vDriverVersion;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string szPname;
            public ushort wTechnology, wVoices, wNotes, wChannelMask;
            public uint dwSupport;
        }

        [DllImport("winmm.dll")] static extern uint midiOutGetNumDevs();
        [DllImport("winmm.dll", CharSet = CharSet.Unicode)]
        static extern uint midiOutGetDevCaps(IntPtr id, out MIDIOUTCAPS caps, uint size);
        [DllImport("winmm.dll")] static extern uint midiOutOpen(out IntPtr h, uint deviceId, IntPtr cb, IntPtr inst, uint flags);
        [DllImport("winmm.dll")] static extern uint midiOutClose(IntPtr h);
        [DllImport("winmm.dll")] static extern uint midiOutReset(IntPtr h);
        [DllImport("winmm.dll")] static extern uint midiOutShortMsg(IntPtr h, uint msg);

        IntPtr _h;
        public bool IsOpen => _h != IntPtr.Zero;
        public int DeviceId { get; private set; } = -1;
        public string DeviceName { get; private set; } = "";

        /// <summary>列出所有 MIDI 输出设备（id 就是 midiOutOpen 的设备号）。</summary>
        public static List<(int id, string name)> Enumerate()
        {
            var list = new List<(int, string)>();
            uint n = midiOutGetNumDevs();
            for (uint i = 0; i < n; i++)
            {
                if (midiOutGetDevCaps((IntPtr)i, out var caps, (uint)Marshal.SizeOf<MIDIOUTCAPS>()) != 0) continue;
                list.Add(((int)i, caps.szPname ?? ("MIDI Out " + i)));
            }
            return list;
        }

        public bool Open(int deviceId)
        {
            Close();
            if (midiOutOpen(out _h, (uint)deviceId, IntPtr.Zero, IntPtr.Zero, 0) != 0)
            {
                _h = IntPtr.Zero;
                return false;
            }
            DeviceId = deviceId;
            foreach (var d in Enumerate())
                if (d.id == deviceId) { DeviceName = d.name; break; }
            return true;
        }

        public void NoteOn(int note, int velocity, int channel = 0)
        {
            if (!IsOpen) return;
            uint msg = 0x90u | (uint)(channel & 0x0F) | ((uint)(note & 0x7F) << 8) | ((uint)(velocity & 0x7F) << 16);
            midiOutShortMsg(_h, msg);
        }

        public void NoteOff(int note, int channel = 0)
        {
            if (!IsOpen) return;
            uint msg = 0x80u | (uint)(channel & 0x0F) | ((uint)(note & 0x7F) << 8);
            midiOutShortMsg(_h, msg);
        }

        public void AllNotesOff()
        {
            if (!IsOpen) return;
            midiOutReset(_h);
        }

        public void Close()
        {
            if (!IsOpen) return;
            try { midiOutReset(_h); midiOutClose(_h); } catch { }
            _h = IntPtr.Zero;
            DeviceId = -1;
            DeviceName = "";
        }
    }
}
