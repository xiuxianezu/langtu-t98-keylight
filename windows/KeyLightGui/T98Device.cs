using System;
using System.Linq;
using System.Threading;
using HidSharp;

namespace KeyLightGui
{

// 设备层：狼途 T98 RGB。2.4G 接收器 VID_1A2C / PID_8FFF，有线直连 VID_1A2C / PID_A047，灯光通道都是 MI_00
public class T98Device
{
    const int VID = 0x1A2C, PID_24G = 0x8FFF, PID_WIRED = 0xA047;

    HidStream stream;
    readonly object gate = new object();

    public const int Packets = 6, Slots = 18;
    public byte[] Table = new byte[Packets * Slots * 3];   // 扁平色表，按 key_index 槽位排列
    public readonly bool[] Dirty = new bool[Packets];      // 哪些包有变化（跟弹时只发变化的包）

    /// <summary>当前用的是有线还是 2.4G（界面状态栏用）。</summary>
    public int ConnectedPid { get; private set; }

    public bool IsOpen => stream != null;

    public bool Open()
    {
        // 有线优先：接收器即使键盘不在无线模式也会应答，插着接收器时容易写错通道
        foreach (var pid in new[] { PID_WIRED, PID_24G })
        {
            var dev = DeviceList.Local.GetHidDevices(VID, pid)
                             .FirstOrDefault(d => d.DevicePath.Contains("mi_00"));
            if (dev == null) continue;
            try
            {
                stream = dev.Open();
                stream.ReadTimeout = 300;
                ConnectedPid = pid;
                return true;
            }
            catch { stream = null; }
        }
        return false;
    }

    void Send(byte cmd, byte[] payload)
    {
        var buf = new byte[65];
        buf[1] = 0xAA; buf[2] = 0x55; buf[3] = 0xCC; buf[4] = 0x33; buf[5] = cmd;
        if (payload != null) Array.Copy(payload, 0, buf, 6, Math.Min(payload.Length, 59));
        try { stream.Write(buf); } catch { }
    }

    void Drain()
    {
        var r = new byte[65];
        try { while (stream.Read(r, 0, 65) > 0) { } } catch { }
    }

    // 握手 + 切到自定义（逐键）灯效
    public void EnterCustomMode()
    {
        lock (gate)
        {
            if (!IsOpen) return;
            Send(0x0E, new byte[59]);
            Send(0x07, new byte[] { 0x17, 0x04, 0x03, 0x00, 0x07 });   // 亮度5 / 速度4
            Thread.Sleep(25);
            Send(0x0B, new byte[59]);
            Thread.Sleep(25);
            Drain();
        }
    }

    // 把整张色表下发（6 条 0xF6..0xFB，固件按整包覆盖）
    public void Flush()
    {
        lock (gate)
        {
            if (!IsOpen) return;
            for (byte p = 0; p < Packets; p++)
            {
                var payload = new byte[57];
                Array.Copy(Table, p * 54, payload, 0, 54);   // 颜色就在 payload 字节 0..53，没有前缀
                Send((byte)(0xF6 + p), payload);
                Thread.Sleep(6);
            }
            Drain();
        }
    }

    // 直接发一帧（调试用）
    public void SendRaw(byte cmd, byte[] payload) => Send(cmd, payload);

    // 只下发有变化的包，给跟弹用（20ms 一帧也扛得住）
    public void FlushDirty()
    {
        lock (gate)
        {
            if (!IsOpen) return;
            for (byte p = 0; p < Packets; p++)
            {
                if (!Dirty[p]) continue;
                var payload = new byte[57];
                Array.Copy(Table, p * 54, payload, 0, 54);
                Send((byte)(0xF6 + p), payload);
                Dirty[p] = false;
                Thread.Sleep(5);
            }
        }
    }

    public void SetSlot(int packet, int slot, byte r, byte g, byte b)
    {
        int o = packet * 54 + slot * 3;
        Table[o] = r; Table[o + 1] = g; Table[o + 2] = b;
        Dirty[packet] = true;
    }

    public (byte r, byte g, byte b) GetSlot(int packet, int slot)
    {
        int o = packet * 54 + slot * 3;
        return (Table[o], Table[o + 1], Table[o + 2]);
    }

    public void Fill(byte r, byte g, byte b)
    {
        for (int i = 0; i < Table.Length; i += 3) { Table[i] = r; Table[i + 1] = g; Table[i + 2] = b; }
        for (int p = 0; p < Packets; p++) Dirty[p] = true;
    }

    public void Close()
    {
        lock (gate) { stream?.Dispose(); stream = null; }
    }
}
}

