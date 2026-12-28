"""音高 ↔ T98 键位表的对应关系。

数据来自 FreePiano 的 keymap（HID → 音高）与 T98 的 key_index 表，
也就是 KeyLightGui 里 NoteKeyMap.g.cs 的同一份数据，换成 Python 结构。
"""

from __future__ import annotations

# MIDI note(0..127) -> T98 key_index，0 表示这个音在键盘上没有对应键
NOTE_TO_KEY: list[int] = [
    0, 0, 0, 0, 0, 0, 0, 0,            # 0..7
    0, 0, 0, 0, 0, 0, 0, 0,            # 8..15
    0, 0, 0, 0, 0, 0, 0, 0,            # 16..23
    0, 0, 0, 0, 0, 0, 0, 0,            # 24..31
    0, 0, 0, 90, 89, 0, 88, 0,         # 32..39
    87, 86, 0, 85, 0, 84, 0, 83,       # 40..47
    82, 0, 81, 0, 80, 79, 0, 63,       # 48..55
    0, 64, 0, 65, 66, 0, 67, 0,        # 56..63
    68, 69, 0, 70, 0, 51, 0, 50,       # 64..71
    49, 0, 48, 0, 47, 46, 0, 45,       # 72..79
    0, 44, 0, 23, 24, 0, 25, 0,        # 80..87
    26, 27, 0, 28, 0, 29, 0, 0,        # 88..95
    0, 0, 0, 0, 0, 0, 0, 0,            # 96..103
    0, 0, 0, 0, 0, 0, 0, 0,            # 104..111
    0, 0, 0, 0, 0, 0, 0, 0,            # 112..119
    0, 0, 0, 0, 0, 0, 0, 0,            # 120..127
]

# T98 key_index -> 键名（界面显示 / 键位映射用）
KEY_NAMES: list[str] = [
    "Pause", "ScrollLock", "PrintScreen", "F12", "F11", "F10",
    "F9", "F8", "F7", "F6", "F5", "F4",
    "F3", "F2", "F1", "Esc", "`~", "1!",
    "2@", "3#", "4$", "5%", "6^", "7&",
    "8*", "9(", "0)", "-_", "=+", "Backspace",
    "Insert", "", "PgUp", "num", "/", "*",
    "-", "+", "9", "8", "7", "PgDn",
    "End", "Del", "\\|", "]}", "[{", "P",
    "O", "I", "U", "Y", "T", "R",
    "E", "W", "Q", "Tab", "CapsLock", "A",
    "S", "D", "F", "G", "H", "J",
    "K", "L", ";:", "'\"", "Enter", "4",
    "5", "6", "enter", "3", "2", "1",
    "↑", "RShift", "/?", ".>", ",<", "M",
    "N", "B", "V", "C", "X", "Z",
    "Shift", "Ctrl", "Win", "Alt", "Space", "Alt2",
    "", "Fn", "Ctrl2", "←", "↓", "→",
    "0", ".",
]

KEY_TO_NOTE: dict[int, int] = {idx: note for note, idx in enumerate(NOTE_TO_KEY) if idx}

# 左右修饰键在键盘上是两颗不同的键（key_index 不同），名字必须分开：
# 之前把 RShift/Alt2/Ctrl2 都折叠成左边的名字，按右 Shift 会点亮左边那颗（用户实测报的 bug）。
_ALIASES = {"LShift": "Shift"}          # 只有"左"的别名是等价写法，右的一律独立

NAME_TO_INDEX: dict[str, int] = {}
for _i, _n in enumerate(KEY_NAMES):
    if _n and _n not in NAME_TO_INDEX:
        NAME_TO_INDEX[_n] = _i
NAME_TO_INDEX["Shift"] = 90             # 主键名显式指向左 Shift（KEY_NAMES 里 79 已改为 RShift）


def index_of_name(name: str) -> int:
    return NAME_TO_INDEX.get(_ALIASES.get(name, name), 0)


def key_name_of_index(idx: int) -> str:
    return KEY_NAMES[idx] if 0 <= idx < len(KEY_NAMES) else ""


def note_of_index(idx: int) -> int:
    return KEY_TO_NOTE.get(idx, 0)


def key_of_note(note: int) -> int:
    return NOTE_TO_KEY[note] if 0 <= note < 128 else 0


_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_name(note: int) -> str:
    """60 -> C4（科学音高，中央 C = C4）。"""
    return f"{_NOTE_NAMES[note % 12]}{note // 12 - 1}"


def is_black(note: int) -> bool:
    return "#" in note_name(note)


def note_from_name(text: str) -> int:
    """'C4' / 'F#5' -> 音高；认不出来返回 0。"""
    t = text.strip()
    if not t:
        return 0
    pc = _NOTE_NAMES.index(t[:-1]) if t[:-1] in _NOTE_NAMES else -1
    if pc < 0:
        return 0
    try:
        octave = int(t[-1])
    except ValueError:
        return 0
    return (octave + 1) * 12 + pc
