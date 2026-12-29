"""纯逻辑自测（不需要键盘、不需要 MIDI 端口）：

    python tests/selftest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from keylight import protocol as P                      # noqa: E402
from keylight import smf                                 # noqa: E402
from keylight.colortable import ColorTable               # noqa: E402
from keylight.device import T98Device                    # noqa: E402
from keylight.follow import FollowEngine                 # noqa: E402
from keylight.game import GameEngine                     # noqa: E402
from keylight.layout import caps_by_index, layout_size, load_layout  # noqa: E402
from keylight.notes import (index_of_name, key_name_of_index,  # noqa: E402
                            note_name, note_of_index)

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "little-star.mid"


class FakeHid:
    """假的 hidapi：记录写进去的帧，方便验证协议。"""

    class _Dev:
        def __init__(self, log):
            self.log = log

        def open_path(self, path):
            self.log.append(("open", path))

        def set_nonblocking(self, _v):
            pass

        def write(self, buf):
            self.log.append(("write", bytes(buf)))
            return len(buf)

        def read(self, n):
            return []

        def close(self):
            pass

    def __init__(self):
        self.log = []

    def enumerate(self, *_a):
        return [
            {"vendor_id": P.VID, "product_id": P.PID_WIRED, "interface_number": 0,
             "usage_page": 0xFF02, "path": b"fake-mi-00"},
            {"vendor_id": P.VID, "product_id": P.PID_WIRED, "interface_number": 1,
             "usage_page": 0x0001, "path": b"fake-kbd"},
        ]

    def device(self):
        return FakeHid._Dev(self.log)


def test_protocol() -> None:
    f = P.frame(P.CMD_HANDSHAKE)
    assert len(f) == 65 and f[:6] == bytes((0, 0xAA, 0x55, 0xCC, 0x33, 0x0E)), "帧头不对"
    assert P.slot_of(59) == (3, 5) and P.offset_of(59) == 177, "A 的槽位换算不对"
    assert P.slot_of(90) == (5, 0), "左 Shift 应该是第 5 包第 0 槽"
    assert len(P.frame(0x07, P.EFFECT_CUSTOM)) == 65


def test_colortable() -> None:
    t = ColorTable()
    t.set_index(59, (255, 0, 0))
    assert t.get_index(59) == (255, 0, 0) and 3 in t.dirty
    assert len(t.packet(3)) == 54 and t.packet(3, 0) == bytes(54)
    assert t.packet(3, 50)[15:18] == b"\x80\x00\x00"   # 亮度 50% 缩放
    t.clear()
    assert t.get_index(59) == (0, 0, 0)


def test_layout() -> None:
    caps = load_layout()
    assert len(caps) == 98, f"键帽数应为 98（F12 与 DEL 之间那颗无字空键已删），实际 {len(caps)}"
    w, h = layout_size(caps)
    assert 700 < w < 900 and 180 < h < 260
    assert not [k for k, v in caps_by_index(caps).items() if len(v) > 1], "有重复 key_index"


def test_notes() -> None:
    assert index_of_name("A") == 59 and key_name_of_index(59) == "A"
    assert index_of_name("Shift") == 90
    assert note_of_index(66) == 60 and note_name(60) == "C4"    # K = 中央 C
    assert note_name(61) == "C#4"


def test_device() -> None:
    fake = FakeHid()
    dev = T98Device(hid_module=fake)
    assert dev.open(), "假设备应该能打开"
    writes = [x for x in fake.log if x[0] == "write"]
    assert [w[1][5] for w in writes][:3] == [P.CMD_HANDSHAKE, P.CMD_EFFECT, P.CMD_COMMIT]
    dev.table.set_index(59, (0, 255, 0))
    dev.flush()
    writes = [x for x in fake.log if x[0] == "write"]
    table_cmds = [w[1][5] for w in writes if w[1][5] >= P.CMD_TABLE0]
    assert table_cmds == [0xF6, 0xF7, 0xF8, 0xF9, 0xFA, 0xFB], "应当按顺序发 6 包"
    pkt3 = [w[1][6:60] for w in writes if w[1][5] == 0xF9][0]
    assert pkt3[15:18] == bytes((0, 255, 0)), "A 的颜色没落在第 3 包的第 15 字节"
    dev.close()


def test_smf_and_engines() -> None:
    if not SAMPLE.exists():
        print("（跳过 MIDI 测试：没找到 little-star.mid）")
        return
    song = smf.load(SAMPLE)
    assert len(song.notes) == 42, f"小星星应有 42 个音，实际 {len(song.notes)}"
    assert 15 < song.length < 30, f"时长应约 20 秒，实际 {song.length}"

    fe = FollowEngine(song.notes, wait_mode=True)
    fe.start(0.0)
    fe.update(0.1)
    st = fe.current
    assert st is not None and st.keys, "跟弹第一步应该有键"
    first = st.keys[0]
    want = (0, 200, 90) if st.hands[first] == "L" else (230, 60, 60)
    assert fe.colors(0.2)[first] == want, "该按的键应按左右手亮绿/红"
    assert fe.press(first, 0.3) == "hit"
    assert fe.colors(0.32)[first] == (255, 255, 255), "按对应白闪"
    assert fe.stats.hits == 1
    assert fe.press(15, 0.4) == "wrong"
    assert fe.colors(0.5)[15] == (255, 200, 0), "弹错的那颗键应黄闪"

    ge = GameEngine(song.notes)
    ge.start(100.0)
    b = ge.next_block(100.0)
    assert b is not None
    assert ge.press(b.pitch, 100.0 + b.time) == "perfect"
    assert ge.score == 303 and ge.combo == 1
    ge.update(100.0 + b.time + 1.2)
    assert ge.counts["miss"] >= 1, "过窗没按应当记 Miss"


def test_follow_hands() -> None:
    """按手分色：左手（< 中央 C）绿、右手（>= 中央 C）红，不能混。"""
    from keylight.smf import Note
    # 同一拍里左手 C3(48) 和右手 C5(72)，应该是绿 + 红两颗
    notes = [Note(start=0.0, dur=0.5, pitch=48), Note(start=0.0, dur=0.5, pitch=72)]
    fe = FollowEngine(notes, wait_mode=True)
    fe.start(0.0)
    fe.update(0.1)
    st = fe.current
    assert st is not None and len(st.keys) == 2
    col = fe.colors(0.3)
    left = [k for k in st.keys if st.hands[k] == "L"]
    right = [k for k in st.keys if st.hands[k] == "R"]
    assert len(left) == 1 and len(right) == 1, f"应各有一颗，实际 左{left} 右{right}"
    assert col[left[0]] == (0, 200, 90), "左手该亮绿"
    assert col[right[0]] == (230, 60, 60), "右手该亮红"


def test_midi_effects() -> None:
    """延音 CC64 与揉音弯音的报文编码：14 位弯音必须低 7 位在前、高位在后。"""
    import keylight.midi_ports as mp

    class Fake:
        def __init__(self) -> None:
            self.sent: list[tuple[int, int, int]] = []

        def send(self, status: int, d1: int = 0, d2: int = 0) -> None:
            self.sent.append((status, d1, d2))

        def close(self) -> None:
            pass

    fake = Fake()
    old = mp.backend
    mp.backend = lambda: fake          # 临时换掉后端，只看发出去的字节
    try:
        out = mp.MidiOutput()
        out.control_change(64, 127)     # 延音踩下
        out.pitch_bend(0)               # 回正
        out.pitch_bend(8191)            # 最大
        out.pitch_bend(-8192)           # 最小
        out.pitch_bend(4096)            # 四分之一
    finally:
        mp.backend = old
    assert fake.sent[0] == (0xB0, 64, 127), f"CC64 报文不对：{fake.sent[0]}"
    assert fake.sent[1] == (0xE0, 0, 64), f"弯音中心应为 0x4000：{fake.sent[1]}"
    assert fake.sent[2] == (0xE0, 127, 127), f"弯音最大应为 0x3FFF：{fake.sent[2]}"
    assert fake.sent[3] == (0xE0, 0, 0), f"弯音最小应为 0：{fake.sent[3]}"
    assert fake.sent[4] == (0xE0, 0, 96), f"弯音 +4096 应为 0x3000：{fake.sent[4]}"


def test_piano_geometry() -> None:
    """虚拟 88 键的几何：A0–C8 共 88 个键、52 白 36 黑，黑键压在前一个白键的右缝上。"""
    from keylight.ui.piano import HIGH_NOTE, LOW_NOTE, counts, layout_keys

    w, b = counts()
    assert (w, b) == (52, 36), f"88 键应是 52 白 + 36 黑，实际 {w} 白 {b} 黑"
    rects = layout_keys(1000.0, 200.0)
    assert len(rects) == 88, f"总键数应为 88，实际 {len(rects)}"
    assert rects[0].pitch == LOW_NOTE and rects[-1].pitch == HIGH_NOTE, "音域应是 A0–C8"
    whites = [r for r in rects if not r.black]
    xs = [r.x for r in whites]
    assert all(a < b2 for a, b2 in zip(xs, xs[1:])), "白键必须从左到右依次排开、不能重叠"
    assert abs(whites[-1].right - 1000.0) < 0.01, "白键应正好铺满整条宽度"
    for r in rects:
        if r.black:
            assert r.h < whites[0].h, f"黑键 {r.pitch} 应比白键短"
            prev = next(x for x in whites if x.pitch == r.pitch - 1)
            assert prev.x < r.x < prev.right, f"黑键 {r.pitch} 应压在前一个白键的右缝上"


def test_binding_map() -> None:
    """键位 ↔ 88 键关联表：一对一、可锁定、能存档往返，出厂 35 个音。"""
    from keylight import notes

    notes.reset_bindings()
    assert len(notes.bindings()) == 35, f"出厂表应是 35 个音，实际 {len(notes.bindings())}"
    assert notes.key_of_note(60) == 66 and notes.note_of_index(66) == 60, "默认 K 应是中央 C"

    ok, msg = notes.set_binding(21, 30)          # A0 默认没键，绑到空闲键位 30
    assert ok, msg
    assert notes.key_of_note(21) == 30 and notes.note_of_index(30) == 21

    ok, msg = notes.set_binding(22, 30)          # 同一颗键被另一个音抢：原来的音必须自动让位
    assert ok, msg
    assert notes.key_of_note(21) == 0, "一对一：老音应被自动解绑"
    assert notes.note_of_index(30) == 22

    assert notes.set_lock(22, True)[0]
    assert not notes.set_binding(23, 30)[0], "键位锁给 22 后，别的音不该抢走"
    assert not notes.clear_binding(22)[0], "锁定的音不该能直接解除"
    assert not notes.set_binding(22, 44)[0], "锁定的音不该能换键"

    notes.lock_all(False)
    assert notes.clear_binding(22)[0] and notes.note_of_index(30) == 0

    notes.set_binding(60, 70)                    # C4 从 K 换到 4
    notes.set_lock(60, True)
    saved = notes.export_saved()
    notes.reset_bindings()
    assert notes.key_of_note(60) == 66, "恢复默认后 C4 应回 K"
    notes.apply_saved(saved)
    assert notes.key_of_note(60) == 70 and notes.is_locked(60), "存档往返要连锁一起还原"

    notes.reset_bindings()                       # 收尾：别把自检用的表留给界面
    assert len(notes.bindings()) == 35 and not notes.locked_notes()


def test_waterfall_hands() -> None:
    """瀑布流下落块按左右手分色：中央 C 以下绿、以上红；判定色不能和手色混淆。"""
    from keylight.follow import SPLIT_PITCH, hand_of
    from keylight.ui.waterfall import HAND_FILL, JUDGE_FILL, block_color

    assert hand_of(59) == "L" and hand_of(60) == "R", "判手口径应是中央 C 划界"
    assert block_color(48) == HAND_FILL["L"], "左手块应是绿色"
    assert block_color(SPLIT_PITCH) == HAND_FILL["R"], "中央 C 归右手（红）"
    assert block_color(72) == HAND_FILL["R"], "右手块应是红色"
    assert HAND_FILL["L"] != HAND_FILL["R"], "左右手颜色必须不同"
    for kind in ("perfect", "great", "good", "miss"):
        c = block_color(48, kind)
        assert c == JUDGE_FILL[kind], f"{kind} 应先用判定色"
        assert c not in HAND_FILL.values(), f"{kind} 的判定色和左右手颜色撞了"


def test_bindings_roundtrip() -> None:
    """关联表导出 / 导入往返：map 与锁都要一致；坏条目跳过、不抛错。"""
    import json

    from keylight import notes

    notes.reset_bindings()
    total = len(notes.bindings())
    assert notes.set_binding(21, 30)[0]
    assert notes.set_lock(21, True)[0]
    text = json.dumps(notes.export_saved(), ensure_ascii=False)   # 存成文件就是这串
    notes.reset_bindings()
    assert notes.key_of_note(21) == 0, "恢复默认后 A0 应该没绑键"
    n = notes.apply_saved(json.loads(text))
    assert notes.key_of_note(21) == 30, "导入后 A0 应回到 30 号键"
    assert notes.is_locked(21), "锁定状态要跟着一起回来"
    assert n == total + 1, f"导入后应有 {total + 1} 个音键对，实际 {n}"

    # 坏数据：跳过非法条目，不能抛错，也不能把别的有效条目带坏
    notes.apply_saved({"map": {"48": 82, "999": 3, "60": -5}, "locked": ["abc"]})
    assert notes.key_of_note(48) == 82, "合法条目照常生效"
    assert notes.locked_notes() == set(), "非数字锁条目应被忽略"
    notes.reset_bindings()


def test_single_instance() -> None:
    """单实例守卫：第一次拿到锁，第二次必须被拦下（否则双击两下就会抢设备）。"""
    from keylight import single_instance as SI

    title = "狼途 T98 键灯 · 单元测试"
    assert SI.acquire(title) is True, "第一次启动应该拿到锁"
    assert SI.acquire(title) is False, "第二次启动应该被拦下"


def test_keyworker_cmd() -> None:
    """按键子进程命令：源码走 -m，打包后走 exe 的 --keyworker。"""
    from keylight import keys as K

    plain = K.keyworker_cmd()
    assert plain[1:] == ["-m", "keylight.keyworker"], f"源码命令不对：{plain}"

    old = getattr(sys, "frozen", None)
    sys.frozen = True                       # 假装自己是 PyInstaller 打出来的 exe
    try:
        frozen = K.keyworker_cmd()
        assert frozen[1:] == ["--keyworker"], f"打包后应该用 --keyworker：{frozen}"
    finally:
        if old is None:
            del sys.frozen
        else:
            sys.frozen = old


def test_spread_all() -> None:
    """全部铺满：98 颗键全都要有音，且按 行（自下而上）→ 列（左→右）连续升高。"""
    from keylight import notes
    from keylight.layout import load_layout

    notes.reset_bindings()
    caps = load_layout()
    first = {}                                  # 同一个 key_index 可能有多块键帽，取第一块
    for c in caps:
        first.setdefault(c.index, c)

    n, top = notes.spread_all()
    assert n == len(first), f"应该 {len(first)} 颗键都有音，实际 {n}"
    for idx in first:
        assert notes.note_of_index(idx) != 0, f"{notes.key_name_of_index(idx)} 还是没音"

    order = sorted(first.values(), key=lambda c: (-c.y, c.x))
    vals = [notes.note_of_index(c.index) for c in order]
    assert vals == sorted(vals), "音高应该随 行（自下而上）→ 列（左→右）单调升高"
    assert vals == list(range(21, 21 + len(vals))), "应该是从 A0 起的连续半音"
    assert top == vals[-1]

    # 用户实测报过的 E 键：铺满后必须能发声（出厂表里它是没音的）
    notes.reset_bindings()
    e = notes.index_of_name("E")
    assert notes.note_of_index(e) == 0, "出厂表里 E 本来就没绑音"
    notes.spread_all()
    assert notes.note_of_index(e) != 0, "铺满后 E 必须有音"
    notes.reset_bindings()


def test_first_run_fill() -> None:
    """第一次运行（没有存档表）要自动铺满；已经有表时一颗键都不许动。"""
    from keylight import notes

    # 1) 完全没有存档：自动铺满，98 颗键都有音
    notes.reset_bindings()
    res = notes.first_run_fill({})
    assert res is not None, "空存档时应该自动铺满"
    n, top = res
    assert n == 98 and top > 108, f"应该 98 颗全有音，实际 {n}"

    # 2) 存档损坏、读成 None：也算第一次运行，仍要能铺满
    notes.reset_bindings()
    assert notes.first_run_fill(None) is not None, "存档坏了也应该照铺满"

    # 3) 用户自己「恢复默认」出来的 35 音白键表：不能再被自动铺满覆盖
    notes.reset_bindings()
    table = notes.export_saved()
    assert len(table["map"]) == 35
    notes.reset_bindings()
    assert notes.first_run_fill(table) is None, "已有用户表时不许自动改"
    assert len(notes.bindings()) == 35, "已有用户表应保持 35 个音"
    notes.reset_bindings()


def test_sound_test_order() -> None:
    """「全部发声测试」的播放清单：只列有音的键，从低到高，音高不重复。"""
    from keylight import notes

    notes.reset_bindings()
    plan = notes.keys_in_note_order()
    assert len(plan) == 35, f"出厂表应有 35 个音，实际 {len(plan)}"
    assert all(i and n for i, n in plan), "清单里不能有 key_index=0 或 note=0 的行"

    notes.spread_all()
    plan = notes.keys_in_note_order()
    assert len(plan) == 98, f"铺满后应有 98 颗，实际 {len(plan)}"
    pitches = [n for _, n in plan]
    assert pitches == sorted(pitches), "发声测试必须从最低音往高排"
    assert len(set(pitches)) == 98, "音高不能重复，否则两颗键会抢同一个音"
    assert len({i for i, _ in plan}) == 98, "key_index 也不能重复"
    notes.reset_bindings()


def test_audible_pitch() -> None:
    """发声音域：过低音折上来（方向键 E1/F1 那种 27–43Hz 在扬声器上听不见），
    过高音折下来（数字行被铺到 F#7–A6，GM 音色在那里只剩一下"咔"，同样听着没声）。"""
    from keylight import notes

    assert notes.audible_pitch(28) == 40, "E1 要折到 E2 才听得见"
    assert notes.audible_pitch(29) == 41, "F1 → F2"
    assert notes.audible_pitch(30) == 42, "F#1 → F#2"
    assert notes.audible_pitch(21) == 45, "A0 折两次到 A2"
    assert notes.audible_pitch(40) == 40, "E2 本身就在可听音域，不许动"
    assert notes.audible_pitch(69) == 69, "A4 不动"
    assert notes.audible_pitch(84) == 84, "C6 是上限，本身不动"
    assert notes.audible_pitch(118) == 82, "A#8 折下来到 A#5"
    assert notes.audible_pitch(102) == 78, "F#7（数字行 1）折到 F#5"
    assert notes.audible_pitch(93) == 81, "A6（数字行 0）折到 A5"
    # 方向键四颗：折完之后都必须 >= 40
    for name in ("←", "↓", "→", "↑"):
        idx = notes.index_of_name(name)
        assert idx, f"{name} 应该有键位"
        assert notes.audible_pitch(notes.note_of_index(idx)) >= 40, f"{name} 折完还是听不见"
    # 铺满后 98 颗键的发声音高都要落在 E2–C6（40–84）
    notes.spread_all(21)
    for idx, note in notes.keys_in_note_order():
        p = notes.audible_pitch(note)
        assert 40 <= p <= 84, f"{idx} 原音 {note} 折成 {p}，超出可听区间"


def main() -> int:
    tests = [test_protocol, test_colortable, test_layout, test_notes,
             test_device, test_smf_and_engines, test_follow_hands, test_midi_effects,
             test_piano_geometry, test_binding_map, test_waterfall_hands,
             test_bindings_roundtrip, test_single_instance, test_keyworker_cmd,
             test_spread_all, test_first_run_fill, test_sound_test_order,
             test_audible_pitch]
    for t in tests:
        t()
        print(f"✓ {t.__name__}")
    print(f"全部 {len(tests)} 组通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


