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

# ------- 可编辑的「键位 ↔ 音高」关联表 -------
# NOTE_TO_KEY 是出厂默认表（只读，恢复默认时用）；真正生效的是下面这两张可变表，
# 用户在「映射设置」窗口里改的就是它们：一个音只绑一颗键、一颗键只绑一个音（互相锁定）。
DEFAULT_BINDINGS: dict[int, int] = {n: i for n, i in enumerate(NOTE_TO_KEY) if i}
_bind: dict[int, int] = dict(DEFAULT_BINDINGS)       # 音高 -> key_index
_key2note: dict[int, int] = {i: n for n, i in _bind.items()}
_locked: set[int] = set()                            # 被锁定的音高：不经解锁改不了

# 老代码直接读这个 dict，保留它指向同一份内容的“只读习惯用法”；
# 真正判断请用 note_of_index() / key_of_note()（它们走可编辑表）
KEY_TO_NOTE: dict[int, int] = _key2note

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
    """键位 -> 音高（走可编辑关联表，0 表示这颗键没绑音）。"""
    return _key2note.get(idx, 0)


def key_of_note(note: int) -> int:
    """音高 -> 键位（走可编辑关联表，0 表示这个音没绑键）。"""
    return _bind.get(note, 0)


# ================= 「键位 ↔ 音高」关联表的管理接口 =================
# 主窗「映射设置」窗口就调这几个函数：改一处，键帽板和 88 键条两边同时生效。
# 规则：一对一。一个音只能绑一颗键，一颗键也只能绑一个音；绑定是「互相锁定」的。

def bindings() -> dict[int, int]:
    """当前生效的关联表：{音高: key_index}（返回副本，外面改不动内部）。"""
    return dict(_bind)


def locked_notes() -> set[int]:
    """被锁定的音高集合。"""
    return set(_locked)


def is_locked(note: int) -> bool:
    return note in _locked


def set_binding(note: int, idx: int) -> tuple[bool, str]:
    """把音高 note 绑到键位 idx。返回 (是否成功, 给人看的说明)。

    互锁规则：
    - 音被锁定 → 拒绝（要先解锁）；
    - 这颗键当前绑的另一个音若被锁定 → 拒绝；
    - 否则那颗键原来绑的音自动解绑（一对一，不会两颗键抢一个音）。
    """
    if not (0 <= note < 128):
        return False, f"音高 {note} 超出范围"
    if not idx or not key_name_of_index(idx):
        return False, "没有选到可用的键位"
    if note in _locked:
        return False, f"{note_name(note)} 已锁定，先解锁再改"
    old_note = _key2note.get(idx, 0)
    if old_note and old_note in _locked:
        return False, f"键位 {key_name_of_index(idx)} 已锁定给 {note_name(old_note)}，不能抢占"
    if old_note == note:
        return True, f"{note_name(note)} 本来就绑在 {key_name_of_index(idx)}，没有改动"
    if old_note:
        _bind.pop(old_note, None)          # 一对一：老音让位
    prev = _bind.get(note, 0)              # 这个音原先在别的键上？
    if prev:
        _key2note.pop(prev, None)
    _bind[note] = idx
    _key2note[idx] = note
    extra = f"（{note_name(old_note)} 已自动解绑）" if old_note else ""
    return True, f"{note_name(note)} → {key_name_of_index(idx)}{extra}"


def clear_binding(note: int) -> tuple[bool, str]:
    """解除某个音的绑定（先查锁）。"""
    if note in _locked:
        return False, f"{note_name(note)} 已锁定，先解锁再解除"
    idx = _bind.pop(note, 0)
    if not idx:
        return False, f"{note_name(note)} 本来就没绑键"
    _key2note.pop(idx, None)
    return True, f"{note_name(note)} 与 {key_name_of_index(idx)} 已解除"


def set_lock(note: int, on: bool) -> tuple[bool, str]:
    """锁定 / 解锁一个音键对。锁上之后两边都不能被改或被抢占。"""
    if on:
        if not _bind.get(note):
            return False, f"{note_name(note)} 还没绑键，先关联再锁"
        _locked.add(note)
        return True, f"{note_name(note)} 已锁定"
    _locked.discard(note)
    return True, f"{note_name(note)} 已解锁"


def lock_all(on: bool) -> int:
    """全部锁定 / 全部解锁，返回改动条数。"""
    if on:
        _locked.update(n for n, i in _bind.items() if i)
    else:
        _locked.clear()
    return len(_locked)


def reset_bindings(keep_locks: bool = False) -> int:
    """恢复出厂默认表（35 个音）；默认把锁一起清掉，否则默认表里的音还会被锁着。"""
    global _bind, _key2note
    _bind = dict(DEFAULT_BINDINGS)
    _key2note = {i: n for n, i in _bind.items()}
    KEY_TO_NOTE.clear()
    KEY_TO_NOTE.update(_key2note)
    if not keep_locks:
        _locked.clear()
    return len(_bind)


def spread_all(start_note: int = 21) -> tuple[int, int]:
    """一键铺满：把界面上所有键帽按"行→列"（从上到下、从左到右）依次配成半音阶。

    为什么要这个：出厂表只有 35 个白键音（C2–A6），字母区一大半键（Q W E R T、
    A S D F…）按下去只亮灯不出声，看着像"坏了"。铺满之后每颗键都有音，
    而且"同一行里越靠右越高、越往上越高"，摸一遍就知道规律。

    98 颗键要 98 个音，所以音高会一路排到 C8 以上；88 键钢琴条只画到 C8，
    最高的那几个音听得到但在钢琴条上看不到，属正常。

    返回 (绑上的键数, 最高音)。
    """
    from .layout import load_layout

    # 从最下面一行往上排：最底一行是最低音区，越往上越高（跟钢琴"低音在下"一致）
    caps = sorted(load_layout(), key=lambda c: (-c.y, c.x))
    _bind.clear()
    _key2note.clear()
    _locked.clear()

    note = start_note
    seen = set()
    for cap in caps:
        if cap.index in seen or not key_name_of_index(cap.index):
            continue
        seen.add(cap.index)
        if note > 127:                                  # MIDI 上限，再多也不给了
            break
        _bind[note] = cap.index
        _key2note[cap.index] = note
        note += 1

    # KEY_TO_NOTE 在模块加载时就是 _key2note 的同一个对象，直接 clear() 会把自己清空；
    # 只有两者不是同一个对象（reset/apply 换过新 dict）时才需要先清再同步。
    if KEY_TO_NOTE is not _key2note:
        KEY_TO_NOTE.clear()
    KEY_TO_NOTE.update(_key2note)
    return len(_key2note), max(_bind) if _bind else 0


def first_run_fill(stored: object) -> "tuple[int, int] | None":
    """第一次运行（存档里还没有「键位↔音高」表）时，直接把 98 颗键铺满。

    为什么要在启动时做：出厂表只有 35 个白键音，98 颗键里 63 颗按下去只亮灯不出声，
    用户第一次打开就会判定"一半按键没有 MIDI"（实测反馈）。而「全部铺满」按钮藏在校验窗口里，
    多数人根本不会去点。所以第一次启动就自动铺满并落盘，之后就一直按这张表走。

    已经有表（包括用户自己「恢复默认」得到的 35 音白键表）就返回 None，绝不覆盖用户的选择。

    返回 (绑上的键数, 最高音)；不需要动手时返回 None。
    """
    if isinstance(stored, dict) and stored.get("map"):
        return None                     # 有用户表：什么都不动
    return spread_all()


def apply_saved(data: object) -> int:
    """从存档（bindings.json）恢复关联表与锁；坏数据就保持默认，不抛错。"""
    n = reset_bindings()
    if not isinstance(data, dict):
        return n
    raw_map = data.get("map")
    if isinstance(raw_map, dict):
        _bind.clear()
        _key2note.clear()
        for k, v in raw_map.items():
            try:
                note, idx = int(k), int(v)
            except Exception:
                continue
            if 0 <= note < 128 and idx > 0 and key_name_of_index(idx):
                _bind[note] = idx
                _key2note[idx] = note
        KEY_TO_NOTE.clear()
        KEY_TO_NOTE.update(_key2note)
    raw_lock = data.get("locked")
    if isinstance(raw_lock, list):
        for k in raw_lock:
            try:
                _locked.add(int(k))
            except Exception:
                continue
    return len(_bind)


def export_saved() -> dict:
    """导出成可写 JSON 的结构：{"map": {"60": 66, ...}, "locked": [60, ...]}。"""
    return {
        "map": {str(n): i for n, i in sorted(_bind.items())},
        "locked": sorted(_locked),
    }


def keys_in_note_order() -> "list[tuple[int, int]]":
    """所有绑了音的键，按音高从低到高排：[(key_index, note), …]。

    「全部发声测试」就按这个顺序一颗一颗弹：从最低音往上走，中间少一个音立刻听出来。
    """
    return sorted(((i, n) for i, n in _key2note.items() if i and n), key=lambda p: (p[1], p[0]))


# 发声时的「最低可听音」：E2 = 40。低于它的音（A0–D#2，27–39Hz 一带）在笔记本扬声器上
# 基本是听不见的，GM 音色（尤其尼龙吉他）也没有这么低的采样，按下去就像"没发声"。
AUDIBLE_LOW = 40

# 发声时的「最高可听音」：C6 = 84。再往上（C#6–A#8）GM 尼龙吉他/钢琴已经出了采样区，
# 只剩一下"咔"，用户听到的同样是"这颗键没声音"——数字行被铺到 F#7–A6 就是这么被发现的。
AUDIBLE_HIGH = 84


def audible_pitch(note: int, low: int = AUDIBLE_LOW, high: int = AUDIBLE_HIGH) -> int:
    """把超出可听区间的音按八度折回来，保证按下去真能听见。

    为什么需要：铺满后最下面两行（方向键、Z X C V…）拿到 A0–D#2，基频 27–39Hz，
    笔记本扬声器放不出来、吉他音色也没有这么低的样本——"方向键没声"；
    最上面几行（数字行、F 区）反而被铺到 C#6–A#8（1–3kHz+），GM 音色在那里只剩一下"咔"，
    同样听着没声。所以上下两端都折，只改发声音高，关联表里显示的仍是原音高，
    键位/跟弹/瀑布流的对应关系都不变。
    """
    n = int(note)
    while n < low and n + 12 <= 127:
        n += 12
    while n > high and n - 12 >= 0:
        n -= 12
    return n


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
