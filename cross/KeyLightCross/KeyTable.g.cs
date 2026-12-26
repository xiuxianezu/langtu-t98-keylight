namespace KeyLightCross
{
    // 自动生成：tools/gen_keytable.py ← tools/layout.json，不要手改
    public static class KeyTable
    {
        public static readonly (string Name, int Idx)[] All =
        {
            ("__blank", 0),
            ("F12", 3),
            ("F11", 4),
            ("F10", 5),
            ("F9", 6),
            ("F8", 7),
            ("F7", 8),
            ("F6", 9),
            ("F5", 10),
            ("F4", 11),
            ("F3", 12),
            ("F2", 13),
            ("F1", 14),
            ("Esc", 15),
            ("`~", 16),
            ("1x", 17),
            ("2x", 18),
            ("3x", 19),
            ("4x", 20),
            ("5x", 21),
            ("6x", 22),
            ("7x", 23),
            ("8x", 24),
            ("9x", 25),
            ("0x", 26),
            ("-_", 27),
            ("=+", 28),
            ("Backspace", 29),
            ("Insert", 30),
            ("PgUp", 32),
            ("num", 33),
            ("/", 34),
            ("*", 35),
            ("-", 36),
            ("+", 37),
            ("9x_np", 38),
            ("8x_np", 39),
            ("7x_np", 40),
            ("PgDn", 41),
            ("Del", 43),
            ("\\|", 44),
            ("]}", 45),
            ("[{", 46),
            ("P", 47),
            ("O", 48),
            ("I", 49),
            ("U", 50),
            ("Y", 51),
            ("T", 52),
            ("R", 53),
            ("E", 54),
            ("W", 55),
            ("Q", 56),
            ("Tab", 57),
            ("CapsLock", 58),
            ("A", 59),
            ("S", 60),
            ("D", 61),
            ("F", 62),
            ("G", 63),
            ("H", 64),
            ("J", 65),
            ("K", 66),
            ("L", 67),
            (";:", 68),
            ("'\"", 69),
            ("Enter", 70),
            ("4x_np", 71),
            ("5x_np", 72),
            ("6x_np", 73),
            ("enter", 74),
            ("3x_np", 75),
            ("2x_np", 76),
            ("1x_np", 77),
            ("↑", 78),
            ("RShift", 79),
            ("/?", 80),
            (".>", 81),
            (",<", 82),
            ("M", 83),
            ("N", 84),
            ("B", 85),
            ("V", 86),
            ("C", 87),
            ("X", 88),
            ("Z", 89),
            ("LShift", 90),
            ("Ctrl", 91),
            ("Win", 92),
            ("Alt", 93),
            ("Space", 94),
            ("Alt2", 95),
            ("Fn", 97),
            ("Ctrl2", 98),
            ("←", 99),
            ("↓", 100),
            ("→", 101),
            ("0x_np", 102),
            (".", 103),
        };

        public static bool TryIdx(string name, out int idx)
        {
            foreach (var e in All)
                if (string.Equals(e.Name, name, System.StringComparison.OrdinalIgnoreCase))
                { idx = e.Idx; return true; }
            idx = 0;
            return false;
        }

        public static string NameOf(int idx)
        {
            foreach (var e in All)
                if (e.Idx == idx) return e.Name;
            return idx.ToString();
        }
    }
}
