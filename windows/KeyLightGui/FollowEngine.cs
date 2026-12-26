using System;
using System.Collections.Generic;
using System.Drawing;

namespace KeyLightGui
{
    /// <summary>
    /// MIDI 跟弹引擎：按 MIDI 时间轴推进，负责"待按键提示 / 命中 / 错过"三态和灯光颜色。
    /// 键位来自 T98 key_index，判定与界面无关，方便复用。
    /// </summary>
    public sealed class FollowEngine
    {
        public sealed class Item
        {
            public int Number;              // MIDI 音高
            public int Velocity;
            public int KeyIndex;            // T98 key_index，0 = 无对应键
            public string KeyName;
            public double StartMs, EndMs;
            public int State;               // 0 待按 / 1 命中 / 2 错过
            public double MarkMs;           // 判定发生的音乐时间
            public bool Demo;               // 示范音是否已发出
        }

        public List<Item> Items = new List<Item>();

        public int AdvanceMs = 800;         // 提前多少毫秒开始提示
        public int GraceMs = 400;           // 谱面结束后还允许补按多久
        public bool WaitMode;               // 等待型：按对才继续
        public bool AutoDemo = true;        // 按时间轴自动发声（示范）
        public bool SoundOnHit = true;      // 按对时发声（跟着弹）
        public bool Running;

        public int Total, Mapped, Hit, Miss, WrongPress;
        public double MaxMs;

        double clock;                       // 音乐时间 ms
        double waitAcc;                     // 等待型当前累计等待
        readonly List<(int note, double offAt)> sounding = new List<(int, double)>();
        readonly Dictionary<int, double> wrongFlash = new Dictionary<int, double>();
        readonly HashSet<int> pendingKeys = new HashSet<int>();   // 当前应亮黄的键
        readonly HashSet<Item> pendingItems = new HashSet<Item>();
        bool waitHold;                                          // 是否需要冻结时间轴等用户
        double focalStart;                                      // 当前等待组的时间点

        public double Now => clock;
        public double Progress => MaxMs <= 0 ? 0 : Math.Min(1.0, clock / MaxMs);

        public event Action<int, int> NoteOnRequest;      // (note, velocity)
        public event Action<int> NoteOffRequest;          // note
        public event Action<Item> ItemHit;
        public event Action<Item> ItemMiss;

        public void Load(List<Smf.Note> notes)
        {
            Items.Clear();
            Hit = Miss = WrongPress = 0;
            Mapped = 0;
            MaxMs = 0;
            foreach (var n in notes)
            {
                var it = new Item
                {
                    Number = n.Number,
                    Velocity = n.Velocity,
                    KeyIndex = n.KeyIndex,
                    KeyName = n.KeyIndex > 0 ? NameOfIdx(n.KeyIndex) : null,
                    StartMs = n.StartMs,
                    EndMs = n.EndMs,
                    State = 0
                };
                Items.Add(it);
                if (it.KeyIndex > 0) Mapped++;
                if (it.EndMs > MaxMs) MaxMs = it.EndMs;
            }
            Total = Items.Count;
            clock = 0;
            waitAcc = 0;
            sounding.Clear();
            wrongFlash.Clear();
            ComputePending();
        }

        public void Start()
        {
            clock = 0;
            waitAcc = 0;
            sounding.Clear();
            wrongFlash.Clear();
            foreach (var it in Items) { it.State = 0; it.MarkMs = 0; it.Demo = false; }
            Hit = Miss = WrongPress = 0;
            Running = true;
            ComputePending();
        }

        public void Stop()
        {
            Running = false;
            foreach (var s in sounding) NoteOffRequest?.Invoke(s.note);
            sounding.Clear();
            wrongFlash.Clear();
            pendingKeys.Clear();
            pendingItems.Clear();
        }

        /// <summary>重新计算"该亮黄"的键：时间轴模式下是窗口内全部；等待型只亮最早那一组。</summary>
        void ComputePending()
        {
            pendingKeys.Clear();
            pendingItems.Clear();
            waitHold = false;

            Item focal = null;
            foreach (var it in Items)
            {
                if (it.State != 0 || it.KeyIndex <= 0) continue;
                if (clock < it.StartMs - AdvanceMs || clock > it.EndMs + GraceMs) continue;
                if (focal == null || it.StartMs < focal.StartMs) focal = it;
            }
            if (focal == null) return;

            waitHold = true;
            focalStart = focal.StartMs;
            foreach (var it in Items)
            {
                if (it.State != 0 || it.KeyIndex <= 0) continue;
                if (clock < it.StartMs - AdvanceMs || clock > it.EndMs + GraceMs) continue;
                if (WaitMode && Math.Abs(it.StartMs - focal.StartMs) > 150) continue;   // 等待型只等当前这组
                pendingKeys.Add(it.KeyIndex);
                pendingItems.Add(it);
            }
        }

        /// <summary>界面"下一个要按"的提示文字。</summary>
        public string NextHintText(out int pendingCount)
        {
            pendingCount = pendingKeys.Count;
            Item first = null;
            foreach (var it in pendingItems)
                if (first == null || it.StartMs < first.StartMs) first = it;

            if (first == null)
            {
                foreach (var it in Items)      // 还没进窗口：显示最近的下一个
                {
                    if (it.State != 0 || it.KeyIndex <= 0) continue;
                    if (first == null || it.StartMs < first.StartMs) first = it;
                }
                if (first == null) return Running ? "（本曲已走完）" : "（未开始）";
                return $"{first.KeyName}  ·  {NoteName(first.Number)}  ·  还有 {(first.StartMs - clock) / 1000.0:0.0}s";
            }

            string name = first.KeyName ?? "（无对应键）";
            return $"{name}  ·  {NoteName(first.Number)}  ·  {first.StartMs / 1000.0:0.00}s";
        }

        /// <summary>推进一步（dtMs 为真实流逝毫秒）。</summary>
        public void Advance(double dtMs)
        {
            if (!Running) return;

            ComputePending();

            double step = dtMs;
            if (WaitMode && waitHold)
            {
                // 等待型：时钟最多走到当前这组的起点，然后停住等键盘
                step = Math.Min(step, Math.Max(0, focalStart - clock));
                waitAcc += dtMs;
                if (waitAcc >= 3000)            // 等太久就判错过并放行，避免卡死
                {
                    foreach (var it in new List<Item>(pendingItems)) MarkMiss(it);
                    waitAcc = 0;
                    step = dtMs;
                }
            }
            else waitAcc = 0;

            clock += step;

            // 示范发声：越过音符起点还没按，就自己弹一下
            if (AutoDemo)
                foreach (var it in Items)
                {
                    if (it.Demo || clock < it.StartMs) continue;
                    it.Demo = true;
                    NoteOnRequest?.Invoke(it.Number, it.Velocity);
                    sounding.Add((it.Number, clock + Math.Max(120, it.EndMs - it.StartMs)));
                }

            // 结束发声
            for (int i = sounding.Count - 1; i >= 0; i--)
            {
                if (clock >= sounding[i].offAt)
                {
                    NoteOffRequest?.Invoke(sounding[i].note);
                    sounding.RemoveAt(i);
                }
            }

            // 超时判错过
            foreach (var it in Items)
                if (it.State == 0 && it.KeyIndex > 0 && clock > it.EndMs + GraceMs)
                    MarkMiss(it);

            // 清过期红闪
            var drop = new List<int>();
            foreach (var kv in wrongFlash) if (clock >= kv.Value) drop.Add(kv.Key);
            foreach (var k in drop) wrongFlash.Remove(k);

            if (clock > MaxMs + 1200 && !waitHold) Running = false;
        }

        void MarkMiss(Item it)
        {
            it.State = 2;
            it.MarkMs = clock;
            Miss++;
            ItemMiss?.Invoke(it);
        }

        /// <summary>用户按下某个 key_index（来自 HID 监听）。</summary>
        public void Press(int keyIndex)
        {
            if (!Running || keyIndex <= 0) return;

            Item best = null;
            foreach (var it in Items)
            {
                if (it.State != 0 || it.KeyIndex != keyIndex) continue;
                if (clock < it.StartMs - AdvanceMs) continue;          // 还没到提示窗口，不算
                if (clock > it.EndMs + GraceMs) continue;
                if (best == null || it.StartMs < best.StartMs) best = it;
            }

            if (best != null)
            {
                // 一次按键覆盖同一时刻的同名音（谱子里重复写同一音不会要求按两次）
                double t0 = best.StartMs;
                int hits = 0;
                foreach (var it in Items)
                {
                    if (it.State != 0 || it.KeyIndex != keyIndex) continue;
                    if (Math.Abs(it.StartMs - t0) > 150) continue;
                    if (clock < it.StartMs - AdvanceMs || clock > it.EndMs + GraceMs) continue;
                    it.State = 1;
                    it.MarkMs = clock;
                    hits++;
                }
                Hit += hits;
                waitAcc = 0;                     // 按对了，放行时间轴
                if (SoundOnHit)
                {
                    NoteOnRequest?.Invoke(best.Number, best.Velocity);
                    sounding.Add((best.Number, clock + Math.Max(120, best.EndMs - best.StartMs)));
                }
                ItemHit?.Invoke(best);
                return;
            }

            // 重复按刚命中过的键（同一和弦里补按一下）不算错
            foreach (var it in Items)
                if (it.KeyIndex == keyIndex && it.State == 1 && clock - it.MarkMs < 500) return;

            // 按错：红闪 + 计数（同一键连按只闪一次）
            WrongPress++;
            wrongFlash[keyIndex] = clock + 300;
        }

        /// <summary>取该 key_index 当前应该是什么颜色；返回 false 表示保持暗。</summary>
        public bool TryGetColor(int keyIndex, out Color c)
        {
            c = Color.Black;
            if (wrongFlash.TryGetValue(keyIndex, out var until) && clock < until)
            {
                c = Color.FromArgb(255, 0, 0);
                return true;
            }

            bool good = false, bad = false;
            foreach (var it in Items)
            {
                if (it.KeyIndex != keyIndex) continue;
                if (it.State == 1 && clock - it.MarkMs < 260) good = true;
                else if (it.State == 2 && clock - it.MarkMs < 420) bad = true;
            }

            if (good) { c = Color.FromArgb(0, 210, 90); return true; }     // 命中：绿
            if (bad) { c = Color.FromArgb(255, 30, 30); return true; }     // 错过：红
            if (pendingKeys.Contains(keyIndex)) { c = Color.FromArgb(255, 200, 0); return true; } // 待按：黄
            return false;
        }

        public static string NoteName(int note)
        {
            string[] names = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" };
            int oct = note / 12 - 1;
            return names[note % 12] + oct;
        }

        public static string NameOfIdx(int idx)
        {
            foreach (var kv in KeyMap.Pos)
                if (kv.Value.Packet * 18 + kv.Value.Slot + 1 == idx) return kv.Key;
            return "#" + idx;
        }
    }
}
