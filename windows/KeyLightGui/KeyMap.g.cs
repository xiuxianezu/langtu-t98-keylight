using System.Collections.Generic;

namespace KeyLightGui
{
// 自动生成：官方 kb-k600t.xml 的 key_index → 色表槽位 (包号, 槽号)
// 已实测校验：(3,1)=Q、(3,4)=A，固件按 key_index 顺序取色，不是按物理行列
public static class KeyMap
{
    public static readonly Dictionary<string, (int Packet, int Slot)> Pos = new()
    {
        ["Esc"] = (0, 14),   // key_index 15, row_col 0#0
        ["F1"] = (0, 13),   // key_index 14, row_col 0#1
        ["F2"] = (0, 12),   // key_index 13, row_col 0#2
        ["F3"] = (0, 11),   // key_index 12, row_col 0#3
        ["F4"] = (0, 10),   // key_index 11, row_col 0#4
        ["F5"] = (0, 9),   // key_index 10, row_col 0#5
        ["F6"] = (0, 8),   // key_index 9, row_col 0#6
        ["F7"] = (0, 7),   // key_index 8, row_col 0#7
        ["F8"] = (0, 6),   // key_index 7, row_col 0#8
        ["F9"] = (0, 5),   // key_index 6, row_col 0#9
        ["F10"] = (0, 4),   // key_index 5, row_col 0#10
        ["F11"] = (0, 3),   // key_index 4, row_col 0#11
        ["F12"] = (0, 2),   // key_index 3, row_col 0#12
        ["Del"] = (2, 6),   // key_index 43, row_col 0#13
        ["Insert"] = (1, 11),   // key_index 30, row_col 0#14
        ["PgUp"] = (1, 13),   // key_index 32, row_col 0#15
        ["PgDn"] = (2, 4),   // key_index 41, row_col 0#16
        ["PrintScreen"] = (0, 1),   // key_index 2, row_col 0#14
        ["ScrollLock"] = (0, 0),   // key_index 1, row_col 0#15
        ["`~"] = (0, 15),   // key_index 16, row_col 1#0
        ["1!"] = (0, 16),   // key_index 17, row_col 1#1
        ["2@"] = (0, 17),   // key_index 18, row_col 1#2
        ["3#"] = (1, 0),   // key_index 19, row_col 1#3
        ["4$"] = (1, 1),   // key_index 20, row_col 1#4
        ["5%"] = (1, 2),   // key_index 21, row_col 1#5
        ["6^"] = (1, 3),   // key_index 22, row_col 1#6
        ["7&"] = (1, 4),   // key_index 23, row_col 1#7
        ["8*"] = (1, 5),   // key_index 24, row_col 1#8
        ["9("] = (1, 6),   // key_index 25, row_col 1#9
        ["0)"] = (1, 7),   // key_index 26, row_col 1#10
        ["-_"] = (1, 8),   // key_index 27, row_col 1#11
        ["=+"] = (1, 9),   // key_index 28, row_col 1#12
        ["Backspace"] = (1, 10),   // key_index 29, row_col 1#13
        ["num"] = (1, 14),   // key_index 33, row_col 1#14
        ["/"] = (1, 15),   // key_index 34, row_col 1#15
        ["*"] = (1, 16),   // key_index 35, row_col 1#16
        ["-"] = (1, 17),   // key_index 36, row_col 1#17
        ["Tab"] = (3, 2),   // key_index 57, row_col 2#0
        ["Q"] = (3, 1),   // key_index 56, row_col 2#1
        ["W"] = (3, 0),   // key_index 55, row_col 2#2
        ["E"] = (2, 17),   // key_index 54, row_col 2#3
        ["R"] = (2, 16),   // key_index 53, row_col 2#4
        ["T"] = (2, 15),   // key_index 52, row_col 2#5
        ["Y"] = (2, 14),   // key_index 51, row_col 2#6
        ["U"] = (2, 13),   // key_index 50, row_col 2#7
        ["I"] = (2, 12),   // key_index 49, row_col 2#8
        ["O"] = (2, 11),   // key_index 48, row_col 2#9
        ["P"] = (2, 10),   // key_index 47, row_col 2#10
        ["[{"] = (2, 9),   // key_index 46, row_col 2#11
        ["]}"] = (2, 8),   // key_index 45, row_col 2#12
        ["\\|"] = (2, 7),   // key_index 44, row_col 2#13
        ["7"] = (2, 3),   // key_index 40, row_col 2#14
        ["8"] = (2, 2),   // key_index 39, row_col 2#15
        ["9"] = (2, 1),   // key_index 38, row_col 2#16
        ["+"] = (2, 0),   // key_index 37, row_col 2#17
        ["End"] = (2, 5),   // key_index 42, row_col 2#15
        ["CapsLock"] = (3, 3),   // key_index 58, row_col 3#0
        ["A"] = (3, 4),   // key_index 59, row_col 3#1
        ["S"] = (3, 5),   // key_index 60, row_col 3#2
        ["D"] = (3, 6),   // key_index 61, row_col 3#3
        ["F"] = (3, 7),   // key_index 62, row_col 3#4
        ["G"] = (3, 8),   // key_index 63, row_col 3#5
        ["H"] = (3, 9),   // key_index 64, row_col 3#6
        ["J"] = (3, 10),   // key_index 65, row_col 3#7
        ["K"] = (3, 11),   // key_index 66, row_col 3#8
        ["L"] = (3, 12),   // key_index 67, row_col 3#9
        [";:"] = (3, 13),   // key_index 68, row_col 3#10
        ["'\""] = (3, 14),   // key_index 69, row_col 3#11
        ["Enter"] = (3, 15),   // key_index 70, row_col 3#12
        ["4"] = (3, 16),   // key_index 71, row_col 3#13
        ["5"] = (3, 17),   // key_index 72, row_col 3#14
        ["6"] = (4, 0),   // key_index 73, row_col 3#15
        ["Shift"] = (4, 17),   // key_index 90, row_col 4#0
        ["Z"] = (4, 16),   // key_index 89, row_col 4#1
        ["X"] = (4, 15),   // key_index 88, row_col 4#2
        ["C"] = (4, 14),   // key_index 87, row_col 4#3
        ["V"] = (4, 13),   // key_index 86, row_col 4#4
        ["B"] = (4, 12),   // key_index 85, row_col 4#5
        ["N"] = (4, 11),   // key_index 84, row_col 4#6
        ["M"] = (4, 10),   // key_index 83, row_col 4#7
        [",<"] = (4, 9),   // key_index 82, row_col 4#8
        [".>"] = (4, 8),   // key_index 81, row_col 4#9
        ["/?"] = (4, 7),   // key_index 80, row_col 4#10
        ["↑"] = (4, 5),   // key_index 78, row_col 4#12
        ["1"] = (4, 4),   // key_index 77, row_col 4#13
        ["2"] = (4, 3),   // key_index 76, row_col 4#14
        ["3"] = (4, 2),   // key_index 75, row_col 4#15
        ["enter"] = (4, 1),   // key_index 74, row_col 4#16
        ["Ctrl"] = (5, 0),   // key_index 91, row_col 5#0
        ["Win"] = (5, 1),   // key_index 92, row_col 5#1
        ["Alt"] = (5, 2),   // key_index 93, row_col 5#2
        ["Space"] = (5, 3),   // key_index 94, row_col 5#3
        ["Fn"] = (5, 6),   // key_index 97, row_col 5#5
        ["←"] = (5, 8),   // key_index 99, row_col 5#7
        ["↓"] = (5, 9),   // key_index 100, row_col 5#8
        ["→"] = (5, 10),   // key_index 101, row_col 5#9
        ["0"] = (5, 11),   // key_index 102, row_col 5#10
        ["."] = (5, 12),   // key_index 103, row_col 5#11
    };
}
}
