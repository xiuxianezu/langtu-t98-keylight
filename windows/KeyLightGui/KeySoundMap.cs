using System;
using System.Collections.Generic;
using System.IO;

namespace KeyLightGui
{
    /// <summary>
    /// 物理键（T98 key_index）→ MIDI 音高 的映射，MIDI 输出和跟弹判定共用。
    /// 主体由 NoteKeyMap（note→key_index）反查得到，再补齐 FreePiano 表里的空缺键。
    /// 单独拆成一个类，方便自检程序直接验证"哪个键有没有声、音高对不对"。
    /// </summary>
    public static class KeySoundMap
    {
        /// <summary>key_index → MIDI note（表里没有的键 = 不发声）。</summary>
        public static readonly Dictionary<int, int> KeyToNote = Build();

        /// <summary>用户点过「全部铺满」后存的文件（下次启动照它走）。</summary>
        static string SavePath => Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".keylight", "bindings-csharp.txt");

        static Dictionary<int, int> Build()
        {
            var d = new Dictionary<int, int>();

            // 1) 先用 Pico 那张 FreePiano 表反查（同一键取最低音）
            for (int n = 21; n < 128; n++)
            {
                int k = NoteKeyMap.ToKeyIndex[n];
                if (k > 0 && !d.ContainsKey(k)) d[k] = n;
            }

            // 2) 再补 FreePiano 表里整片空缺的键（按标准钢琴位置）
            //    注意：必须写成局部数组，不能引用别的静态字段（静态初始化按声明顺序）
            //    黑键位置要取真正的 C#3/D#3/F#3/G#3/A#3 = 49,51,54,56,58
            //    （37,39,41,43,45 是 C#2..A2，会和左手白键 V/B/N 撞音，不能用）
            int[] extra =
            {
                56, 49, 55, 51, 54, 54, 53, 56, 52, 58,          // Q W E R T = C#3 D#3 F#3 G#3 A#3
                59, 48, 60, 50, 61, 52, 62, 53,                  // A S D F   = C3 D3 E3 F3
                17, 70, 18, 73, 19, 75, 20, 78, 21, 80, 22, 82,  // 1~6 = A#4..A#5（7 起接原有的 B5~A6）
            };
            for (int i = 0; i < extra.Length; i += 2) d[extra[i]] = extra[i + 1];

            // 3) 第一次运行（还没有存档）：直接铺满，别让用户再去点按钮。
            //    原因：出厂这张表只有 50 颗键有音，另外 48 颗（F 排、数字行、方向键……）
            //    按下去只亮不响，用户报的就是"一半按键没声音"。
            if (LoadSaved(d)) return d;

            try
            {
                SpreadInto(d);
                // 顺手落盘，下次启动照这张表走
                Directory.CreateDirectory(Path.GetDirectoryName(SavePath));
                var sb = new System.Text.StringBuilder();
                sb.AppendLine("# 狼途 T98 · C# 版 键位→音高 映射（一颗键一个音，首次运行自动铺满）");
                foreach (var kv in d) sb.AppendLine($"{kv.Key}={kv.Value}");
                File.WriteAllText(SavePath, sb.ToString());
            }
            catch (Exception ex)
            {
                // 存不下去也不影响本次发声；留个痕迹方便排查
                try
                {
                    File.WriteAllText(Path.Combine(Path.GetDirectoryName(SavePath), "csharp-build-error.txt"), ex.ToString());
                }
                catch { }
            }
            return d;
        }

        /// <summary>
        /// 把 d 里的键全部铺成从 startNote 起的连续半音（每颗键都有音、且不重复）。
        /// 返回 (键数, 最高音)。首次运行和「全部铺满」按钮共用这一份逻辑。
        /// </summary>
        static (int keys, int top) SpreadInto(Dictionary<int, int> d, int startNote = 21)
        {
            d.Clear();
            int note = startNote;
            foreach (int idx in KeysInBoardOrder())
            {
                if (note > 127) break;
                d[idx] = note++;
            }
            int top = 0;
            foreach (var kv in d) if (kv.Value > top) top = kv.Value;
            return (d.Count, top);
        }

        /// <summary>读回用户上次「全部铺满」的结果；返回是否读到了存档。</summary>
        static bool LoadSaved(Dictionary<int, int> d)
        {
            try
            {
                string p = SavePath;
                if (!File.Exists(p)) return false;
                var loaded = new Dictionary<int, int>();
                foreach (var line in File.ReadAllLines(p))
                {
                    var s = line.Trim();
                    if (s.Length == 0 || s[0] == '#') continue;
                    int eq = s.IndexOf('=');
                    if (eq <= 0) continue;
                    if (int.TryParse(s.Substring(0, eq), out int idx) &&
                        int.TryParse(s.Substring(eq + 1), out int note) &&
                        idx > 0 && note >= 0 && note < 128)
                        loaded[idx] = note;
                }
                if (loaded.Count > 0) { d.Clear(); foreach (var kv in loaded) d[kv.Key] = kv.Value; return true; }
                return false;
            }
            catch { /* 存档坏了就用出厂表，不影响点亮 */ return false; }
        }

        /// <summary>把当前映射写盘（「全部铺满」后调用，换机器/重启都还在）。</summary>
        public static bool Save()
        {
            try
            {
                string p = SavePath;
                Directory.CreateDirectory(Path.GetDirectoryName(p));
                var sb = new System.Text.StringBuilder();
                sb.AppendLine("# 狼途 T98 · C# 版 键位→音高 映射（一颗键一个音）");
                foreach (var kv in KeyToNote) sb.AppendLine($"{kv.Key}={kv.Value}");
                File.WriteAllText(p, sb.ToString());
                return true;
            }
            catch { return false; }
        }

        /// <summary>界面上真实存在的 98 颗键，按"行自下而上、行内左→右"排好。</summary>
        public static List<int> KeysInBoardOrder()
        {
            var rows = new List<(int idx, int packet, int slot)>();
            foreach (var kv in KeyMap.Pos)
                rows.Add((kv.Value.Packet * 18 + kv.Value.Slot + 1, kv.Value.Packet, kv.Value.Slot));
            // 包号大的在下面（0 是最上面那排），槽号大的在左边
            rows.Sort((a, b) => a.packet != b.packet ? b.packet.CompareTo(a.packet) : b.slot.CompareTo(a.slot));

            var list = new List<int>();
            var seen = new HashSet<int>();
            foreach (var r in rows)
                if (seen.Add(r.idx)) list.Add(r.idx);
            return list;
        }

        /// <summary>
        /// 全部铺满：98 颗键从 A0 起逐个半音，保证每颗键按下去都有音。
        /// 为什么需要：出厂表只覆盖 50 颗键，剩下 48 颗（F 排、数字行、方向键…）按下去只亮灯不出声。
        /// </summary>
        public static (int keys, int top) SpreadAll(int startNote = 21)
        {
            return SpreadInto(KeyToNote, startNote);
        }

        /// <summary>该键有没有音；没有返回 -1。</summary>
        public static int NoteOf(int keyIndex) =>
            KeyToNote.TryGetValue(keyIndex, out var n) ? n : -1;

        /// <summary>
        /// 发声时的可听下限：E2 = 40（约 82Hz）。
        /// 低于它的音（A0–D#2，27–39Hz）在笔记本扬声器上基本放不出来，
        /// GM 音色（尤其尼龙吉他）也没有这么低的采样，按下去就像"没发声"。
        /// </summary>
        public const int AudibleLow = 40;

        /// <summary>
        /// 可听上限：C6 = 84（约 1046Hz）。
        /// 再往上（C#6–A#8）GM 尼龙吉他/钢琴这类音色已经超出采样区，只剩一下"咔"，
        /// 用户听到的同样是"这颗键没声音"——数字行被铺到 F#7–A6 就是这么被他发现的。
        /// </summary>
        public const int AudibleHigh = 84;

        /// <summary>
        /// 把超出可听区间的音按八度折回来，保证按下去真能听见。只改"发声音高"，不动映射表，
        /// 键位/跟弹/瀑布流的对应关系都不变。
        /// 实测问题①：方向键拿到 E1/F1/F#1（41–46Hz），听着就是"方向键没声"；
        /// 实测问题②：数字行被铺到 F#7–A6（2.6–3kHz）、小键盘 7/8/9 到 G#5–A#5，同样听着没声。
        /// </summary>
        public static int AudiblePitch(int note)
        {
            if (note < 0) return note;
            while (note < AudibleLow && note + 12 <= 127) note += 12;   // 太低：往上折
            while (note > AudibleHigh && note - 12 >= 0) note -= 12;    // 太高：往下折
            return note;
        }

        /// <summary>这个音有没有被折过八度（给测试窗口显示"原音 X → 发 Y"用）。</summary>
        public static bool WasFolded(int note) => note >= 0 && AudiblePitch(note) != note;

        /// <summary>按音高从低到高排出全部有音的键：(key_index, note)。「全部发声测试」照这个顺序弹。</summary>
        public static List<(int idx, int note)> InNoteOrder()
        {
            var list = new List<(int, int)>();
            foreach (var kv in KeyToNote) list.Add((kv.Key, kv.Value));
            list.Sort((a, b) => a.Item2 != b.Item2 ? a.Item2.CompareTo(b.Item2) : a.Item1.CompareTo(b.Item1));
            return list;
        }

        /// <summary>
        /// 同一音高可能对应多个物理键（A 与 , 同音）；跟弹判定统一折算到 NoteKeyMap 里的"主键"。
        /// </summary>
        public static int MainKeyOf(int keyIndex)
        {
            int note = NoteOf(keyIndex);
            if (note < 0) return keyIndex;
            int main = NoteKeyMap.ToKeyIndex[note];
            return main > 0 && main != keyIndex ? main : keyIndex;
        }

        /// <summary>音名，例如 48 → C3。</summary>
        public static string NoteName(int note)
        {
            if (note < 0) return "-";
            string[] names = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" };
            return names[(note % 12 + 12) % 12] + (note / 12 - 1);
        }
    }
}
