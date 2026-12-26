using System;
using System.Collections.Generic;

namespace KeyLightGui
{
    /// <summary>
    /// 瀑布流弹奏引擎：时间轴推进、音符下落、Perfect/Great/Good/Miss 判定与计分。
    /// 只负责数据与判定，画面（GameForm）和声音（SoundOn/SoundOff 回调）由外面处理，方便单独验证。
    /// </summary>
    public sealed class GameEngine
    {
        public const int JNone = 0, JPerfect = 1, JGreat = 2, JGood = 3, JMiss = 4;

        public sealed class Note
        {
            public int Number;              // MIDI 音高
            public int Velocity;
            public int KeyIndex;            // 落到哪个物理键（0 = 超出 T98 键盘音域，只当伴奏）
            public double StartMs, EndMs;
            public int Judge = JNone;       // 判定结果
            public double JudgeMs;          // 判定发生的音乐时间
            public bool DemoSounded;

            public double DurMs => EndMs - StartMs;
        }

        public readonly List<Note> Notes = new List<Note>();

        // 音高 → 物理主键：先用 NoteKeyMap 原表，再把后来补的 Q/W/E/R/T、数字行等兜进来
        static readonly Dictionary<int, int> NoteToKey = BuildNoteToKey();

        static Dictionary<int, int> BuildNoteToKey()
        {
            var d = new Dictionary<int, int>();
            for (int n = 0; n < NoteKeyMap.ToKeyIndex.Length; n++)
            {
                int k = NoteKeyMap.ToKeyIndex[n];
                if (k > 0) d[n] = k;
            }
            for (int k = 1; k <= 103; k++)
            {
                int note = KeySoundMap.NoteOf(k);
                if (note >= 0 && !d.ContainsKey(note)) d[note] = KeySoundMap.MainKeyOf(k);
            }
            return d;
        }

        public double Clock;                // 音乐时间（ms），开始前是负数（预备拍）
        public bool Running, Paused, Finished;

        public int Perfect, Great, Good, Miss, Combo, MaxCombo, Score, Wrong;
        public int KeyCount;                // 有物理键的音数（参与判定的总数）
        public double MaxMs;

        public double Speed = 1.0;          // 流速倍率（界面可调 0.3–3.0）
        public double BasePxPerMs = 0.32;   // 1 倍速时每毫秒下落多少像素（=320px/s）
        public double PxPerMs => BasePxPerMs * Speed;

        public bool DemoVoice = false;      // 勾上则未按的音也自动发声（示范/伴奏），关掉只有按对才响
        public bool SoundOnHit = true;
        public int LeadInMs = 1600;

        public double WinPerfect = 65, WinGreat = 130, WinGood = 210;

        // 列：视图模式决定列怎么排
        public enum ViewMode { Keyboard = 0, Piano = 1, Guitar = 2 }

        public ViewMode Mode = ViewMode.Keyboard;

        public const int PianoLow = 21, PianoHigh = 108;              // 88 键：A0 ~ C8
        public static readonly int[] OpenString = { 40, 45, 50, 55, 59, 64 };   // 吉他定弦 E2 A2 D3 G3 B3 E4
        public static readonly string[] OpenStringName = { "E2", "A2", "D3", "G3", "B3", "E4" };

        public int[] Columns = new int[0];              // 每列代表音高（键盘/钢琴）；吉他模式为各列开放弦音高
        public Dictionary<int, int> ColumnOf = new Dictionary<int, int>();
        public Dictionary<int, int> FretOf = new Dictionary<int, int>();   // 吉他模式：音高 → 品号

        public static bool IsBlackNote(int note)
        {
            int pc = note % 12;
            return pc == 1 || pc == 3 || pc == 6 || pc == 8 || pc == 10;
        }

        public event Action<int, int> SoundOn;      // (note, velocity)
        public event Action<int> SoundOff;          // note
        public event Action<Note, int> Judged;      // (音符, 等级)；等级 JNone 表示误按（音符为空）
        public event Action Finish;

        readonly List<(int note, double offAt)> sounding = new List<(int, double)>();

        public int Total => Notes.Count;
        public int JudgeCount => Perfect + Great + Good + Miss;

        /// <summary>准确率：Perfect 满分 300，Great 200，Good 100。</summary>
        public double Accuracy
        {
            get
            {
                int n = JudgeCount;
                if (n == 0) return 1.0;
                return (300.0 * Perfect + 200.0 * Great + 100.0 * Good) / (300.0 * n);
            }
        }

        public double Progress => MaxMs <= 0 ? 0 : Math.Min(1, Math.Max(0, Clock / MaxMs));

        public string Rank
        {
            get
            {
                if (JudgeCount == 0) return "-";
                double a = Accuracy;
                if (a >= 0.95) return "S";
                if (a >= 0.90) return "A";
                if (a >= 0.80) return "B";
                if (a >= 0.70) return "C";
                return "D";
            }
        }

        public void Load(List<Smf.Note> notes)
        {
            Notes.Clear();
            sounding.Clear();
            KeyCount = 0;
            MaxMs = 0;

            foreach (var n in notes)
            {
                int key = NoteToKey.TryGetValue(n.Number, out var k) ? k : 0;
                var it = new Note
                {
                    Number = n.Number,
                    Velocity = Math.Max(40, n.Velocity),
                    KeyIndex = key,
                    StartMs = n.StartMs,
                    EndMs = n.EndMs
                };
                if (it.DurMs < 30) it.EndMs = it.StartMs + 30;
                Notes.Add(it);
                if (it.EndMs > MaxMs) MaxMs = it.EndMs;
                if (key > 0) KeyCount++;
            }

            BuildColumns();
            Reset();
        }

        /// <summary>
        /// 排瀑布列。三种视图模式列的含义不同，但都是"一个音高固定一列"，
        /// 这样音符块和底部键位永远对得上（不会像早期那样把相邻音并成一列导致错位）。
        /// </summary>
        void BuildColumns()
        {
            Columns = new int[0];
            ColumnOf.Clear();
            FretOf.Clear();
            if (Notes.Count == 0) return;

            // 吉他模式：6 列 = 6 根弦（低音弦在左），音高按"最低品"归到某一根弦
            if (Mode == ViewMode.Guitar)
            {
                Columns = (int[])OpenString.Clone();
                foreach (var n in Notes)
                {
                    if (ColumnOf.ContainsKey(n.Number)) continue;
                    int best = -1, bestFret = int.MaxValue;
                    for (int s = 0; s < OpenString.Length; s++)
                    {
                        int f = n.Number - OpenString[s];
                        if (f < 0 || f > 24) continue;
                        if (f < bestFret) { bestFret = f; best = s; }
                    }
                    if (best < 0) continue;
                    ColumnOf[n.Number] = best;
                    FretOf[n.Number] = bestFret;
                }
                return;
            }

            int min, max;
            if (Mode == ViewMode.Piano)
            {
                min = PianoLow;
                max = PianoHigh;                  // 钢琴模式固定画满 88 键
            }
            else
            {
                min = 127; max = 0;
                foreach (var n in Notes) { if (n.Number < min) min = n.Number; if (n.Number > max) max = n.Number; }
                min = Math.Max(0, min);
                max = Math.Min(127, max);
            }
            if (max < min) return;

            int count = max - min + 1;
            var rep = new int[count];
            for (int i = 0; i < count; i++) rep[i] = min + i;
            foreach (var n in Notes)
                if (n.Number >= min && n.Number <= max) ColumnOf[n.Number] = n.Number - min;
            Columns = rep;
        }

        public void SetMode(ViewMode m)
        {
            Mode = m;
            BuildColumns();
        }

        public void Reset()
        {
            Clock = -LeadInMs;
            Running = false;
            Paused = false;
            Finished = false;
            Perfect = Great = Good = Miss = Combo = MaxCombo = Score = Wrong = 0;
            foreach (var n in Notes) { n.Judge = JNone; n.JudgeMs = 0; n.DemoSounded = false; }
            sounding.Clear();
        }

        public void Start()
        {
            Reset();
            Running = true;
        }

        public void Pause() { if (Running && !Finished) Paused = true; }

        public void Resume() { if (Running && !Finished) Paused = false; }

        public void Stop()
        {
            Running = false;
            foreach (var s in sounding) SoundOff?.Invoke(s.note);
            sounding.Clear();
        }

        /// <summary>推进一步（dtMs 是真实流逝毫秒，卡顿时会被截断，避免跳太远）。</summary>
        public void Advance(double dtMs)
        {
            if (!Running || Paused || Finished) return;
            if (dtMs > 200) dtMs = 200;
            Clock += dtMs;

            // 到点出声：超出键盘音域的音总是发声（当伴奏），键上的音看 DemoVoice
            foreach (var n in Notes)
            {
                if (n.DemoSounded || Clock < n.StartMs) continue;
                n.DemoSounded = true;
                if (n.KeyIndex <= 0 || DemoVoice)
                {
                    SoundOn?.Invoke(n.Number, n.Velocity);
                    sounding.Add((n.Number, Clock + Math.Max(90, n.DurMs)));
                }
            }

            for (int i = sounding.Count - 1; i >= 0; i--)
            {
                if (Clock >= sounding[i].offAt)
                {
                    SoundOff?.Invoke(sounding[i].note);
                    sounding.RemoveAt(i);
                }
            }

            // 过了判定窗还没按 = 错过
            foreach (var n in Notes)
            {
                if (n.Judge != JNone || n.KeyIndex <= 0) continue;
                if (Clock > n.StartMs + WinGood) MarkMiss(n);
            }

            if (Clock > MaxMs + 2000)
            {
                Running = false;
                Finished = true;
                Finish?.Invoke();
            }
        }

        void MarkMiss(Note n)
        {
            n.Judge = JMiss;
            n.JudgeMs = Clock;
            Miss++;
            Combo = 0;
            Judged?.Invoke(n, JMiss);
        }

        /// <summary>
        /// 用户按下某个 key_index（来自全局键盘钩子）。返回判定等级，JNone = 窗口里没有该按的音（误按）。
        /// 同音多键（A 与 ,）会先折算成主键，按任意一个都算。
        /// </summary>
        public int Press(int keyIndex)
        {
            if (!Running || Paused || Finished) return JNone;
            if (keyIndex <= 0) return JNone;
            if (KeySoundMap.NoteOf(keyIndex) < 0) return JNone;   // 没音的键不参与判定
            int main = KeySoundMap.MainKeyOf(keyIndex);

            Note best = null;
            double bestDelta = double.MaxValue;
            foreach (var n in Notes)
            {
                if (n.Judge != JNone || n.KeyIndex != main) continue;
                double delta = Clock - n.StartMs;
                if (delta < -WinGood || delta > WinGood) continue;
                double abs = Math.Abs(delta);
                if (abs < bestDelta) { best = n; bestDelta = abs; }
            }

            if (best == null)
            {
                Wrong++;
                Judged?.Invoke(null, JNone);
                return JNone;
            }

            int lvl = bestDelta <= WinPerfect ? JPerfect : bestDelta <= WinGreat ? JGreat : JGood;
            best.Judge = lvl;
            best.JudgeMs = Clock;
            switch (lvl)
            {
                case JPerfect: Perfect++; Score += 300; break;
                case JGreat: Great++; Score += 200; break;
                default: Good++; Score += 100; break;
            }
            Combo++;
            if (Combo > MaxCombo) MaxCombo = Combo;
            Score += Math.Min(120, Combo * 3);           // 连击加成

            if (SoundOnHit)
            {
                SoundOn?.Invoke(best.Number, best.Velocity);
                sounding.Add((best.Number, Clock + Math.Max(90, best.DurMs)));
            }

            Judged?.Invoke(best, lvl);
            return lvl;
        }

        /// <summary>该音高对应的物理键名（没映射返回空串）。</summary>
        public static string KeyLabelOf(int note)
        {
            if (!NoteToKey.TryGetValue(note, out var idx)) return "";
            string name = FollowEngine.NameOfIdx(idx);
            return name.StartsWith("#") ? "" : name;
        }

        /// <summary>取出"最近该按的音"，给底部提示行用。</summary>
        public Note NextNote()
        {
            Note best = null;
            foreach (var n in Notes)
            {
                if (n.Judge != JNone) continue;
                if (n.KeyIndex <= 0) continue;
                if (best == null || n.StartMs < best.StartMs) best = n;
            }
            return best;
        }
    }
}
