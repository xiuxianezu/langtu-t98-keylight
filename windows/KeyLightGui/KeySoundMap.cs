using System.Collections.Generic;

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

            return d;
        }

        /// <summary>该键有没有音；没有返回 -1。</summary>
        public static int NoteOf(int keyIndex) =>
            KeyToNote.TryGetValue(keyIndex, out var n) ? n : -1;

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
