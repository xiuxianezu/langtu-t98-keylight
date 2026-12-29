"""跟弹引擎：按 .mid 时间轴点亮"下一个该按的键"，并判定对错。与 UI 无关，可单独测。

判定口径（按手分色，方便一眼看出该用哪只手）：
    绿 = 该按（左手，音高 < 60 中央 C）     红 = 该按（右手，音高 ≥ 60）
    白 = 按对（闪一下）                      黄 = 弹错 / 错过（闪一下）
    两种节奏：wait_mode=True 不按对就停在当前步（学新曲）；False 按原速走，过时算错过
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .notes import key_of_note
from .smf import Note, group_steps

HIT_WINDOW = 0.25          # 原速模式下，前后 250ms 内按都算这一音
FLASH = 0.35               # 命中/弹错闪烁保持时间

# 左右手分界线：MIDI 60 = 中央 C。低于它是左手，等于/高于它是右手。
SPLIT_PITCH = 60

COLOR_LEFT = (0, 200, 90)       # 左手该按：绿
COLOR_RIGHT = (230, 60, 60)     # 右手该按：红
COLOR_HIT = (255, 255, 255)     # 按对：白（和「按住就亮白」一致，看着就是打中了）
COLOR_WRONG = (255, 200, 0)     # 弹错 / 错过：黄


def hand_of(note: int) -> str:
    """按音高判手：中央 C（含）以下左手 L，以上右手 R。瀑布流和跟弹共用这一套口径。"""
    return "L" if note < SPLIT_PITCH else "R"


def hex_of(color: tuple[int, int, int]) -> str:
    """(0,200,90) -> '#00C85A'，给 tkinter 画布用。"""
    return "#%02X%02X%02X" % color


@dataclass
class Step:
    time: float
    keys: list[int]                       # key_index 列表（同一时刻的多键）
    hands: dict[int, str] = field(default_factory=dict)   # key_index -> "L"/"R"
    remaining: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.remaining = list(self.keys)


@dataclass
class Stats:
    hits: int = 0
    misses: int = 0
    wrong: int = 0
    steps_done: int = 0

    @property
    def total(self) -> int:
        return self.hits + self.misses


class FollowEngine:
    def __init__(self, notes: list[Note], lead: float = 1.2, wait_mode: bool = True) -> None:
        keys_steps = []
        for t, group in group_steps(notes):
            keys: list[int] = []
            hands: dict[int, str] = {}
            for n in group:
                idx = key_of_note(n.pitch)      # 走可编辑的关联表：用户在「映射设置」里改完，跟弹立刻照新表走
                if idx and idx not in keys:
                    keys.append(idx)
                    hands[idx] = hand_of(n.pitch)
            if keys:
                keys_steps.append(Step(time=t, keys=keys, hands=hands))
        self.steps = keys_steps
        self.lead = lead
        self.wait_mode = wait_mode
        self.stats = Stats()
        self.index = 0
        self.t0 = 0.0
        self.running = False
        self.finished = not self.steps
        self._flash: dict[int, tuple[str, float]] = {}     # key_index -> ("hit"/"miss", 截止时间)
        self._clock = 0.0                                   # wait 模式下"乐谱时间"

    # ---------- 控制 ----------
    def start(self, now: float) -> None:
        self.index = 0
        self.t0 = now
        self._clock = 0.0
        self.running = bool(self.steps)
        self.finished = not self.steps
        self.stats = Stats()
        self._flash.clear()

    def stop(self) -> None:
        self.running = False

    @property
    def current(self) -> Step | None:
        return self.steps[self.index] if self.index < len(self.steps) else None

    def elapsed(self, now: float) -> float:
        return self._clock if self.wait_mode else now - self.t0

    # ---------- 每帧 ----------
    def update(self, now: float) -> None:
        """推进判定：原速模式下把过时的步记为错过，顺手清过期闪烁。"""
        if not self.running:
            return
        if not self.wait_mode:
            while self.index < len(self.steps):
                st = self.steps[self.index]
                if now - self.t0 - st.time <= HIT_WINDOW:
                    break
                for k in st.remaining:
                    self._flash[k] = ("miss", now + FLASH)
                    self.stats.misses += 1
                st.remaining.clear()
                self.stats.steps_done += 1
                self.index += 1
            if self.index >= len(self.steps):
                self.finished = True
                self.running = False
        # 清过期闪烁
        for k in [k for k, (_, until) in self._flash.items() if until <= now]:
            self._flash.pop(k, None)

    # ---------- 按键 ----------
    def press(self, key_index: int, now: float) -> str:
        """返回 'hit' / 'wrong' / ''（按下的是无关键）。"""
        if not self.running:
            return ""
        st = self.current
        if st is None:
            return ""
        if key_index in st.remaining:
            # wait 模式只看顺序；原速模式还要在时间窗内
            if not self.wait_mode and abs(now - self.t0 - st.time) > HIT_WINDOW:
                return "wrong"
            st.remaining.remove(key_index)
            self._flash[key_index] = ("hit", now + FLASH)
            self.stats.hits += 1
            if not st.remaining:
                self.stats.steps_done += 1
                if self.wait_mode:
                    # wait 模式：整步按对后，乐谱时间跳到下一步
                    prev = st.time
                    self.index += 1
                    nxt = self.current
                    if nxt is None:
                        self.finished = True
                        self.running = False
                        self._clock = prev
                    else:
                        self._clock = nxt.time
                else:
                    self.index += 1
                    if self.index >= len(self.steps):
                        self.finished = True
                        self.running = False
            return "hit"
        # 按到当前步之外的键：按错的这颗也黄闪一下，界面能指出来是哪颗按错了
        self.stats.wrong += 1
        self._flash[key_index] = ("wrong", now + FLASH)
        return "wrong"

    # ---------- 给 UI ----------
    def colors(self, now: float) -> dict[int, tuple[int, int, int]]:
        """当前该显示的颜色。

        该按的键按手分色（左手绿、右手红），这样不用看谱也知道该用哪只手；
        命中白闪、弹错/错过黄闪，闪完就消失。
        """
        out: dict[int, tuple[int, int, int]] = {}
        if self.running:
            st = self.current
            if st is not None and self.elapsed(now) >= st.time - self.lead:
                for k in st.remaining:
                    out[k] = COLOR_LEFT if st.hands.get(k) == "L" else COLOR_RIGHT
        for k, (kind, until) in self._flash.items():
            if until > now:
                out[k] = COLOR_HIT if kind == "hit" else COLOR_WRONG
        return out

    def progress(self, now: float) -> tuple[float, float]:
        """(已过秒, 总秒)，给进度条用。"""
        total = self.steps[-1].time if self.steps else 0.0
        cur = self.elapsed(now) if self.running else total
        return max(0.0, min(cur, total)), total
