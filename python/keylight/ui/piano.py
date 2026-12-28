"""虚拟 88 键钢琴：只用来"看"弹奏效果，不参与点灯判定。

几何计算单独抽成纯函数 layout_keys()，不依赖 Tk，方便自检里算：
    A0(21) … C8(108) 正好 88 个键；白键 52 个、黑键 36 个。
白键等宽铺满整条，黑键贴在"前一个白键右侧"的缝上，宽度是白键的 0.62、高度是白键的 0.62，
和真钢琴的比例一致——这样看哪个键亮，一眼就能对上音高。
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass

from ..notes import is_black, note_name

LOW_NOTE = 21          # A0
HIGH_NOTE = 108        # C8，88 键的上下界
WHITE_PCS = {0, 2, 4, 5, 7, 9, 11}     # 一个八度里哪些半音是白键
LABEL_H = 16           # 底部留给 C1…C8 音名的高度

WHITE_FACE = "#F6F6F6"
BLACK_FACE = "#141414"
WHITE_EDGE = "#8A8A8A"
BLACK_EDGE = "#000000"
WHITE_HIT = "#BFE3FF"  # 白键被"白色高亮"命中时改用淡蓝，否则白底白字看不出来


@dataclass(frozen=True)
class KeyRect:
    pitch: int
    black: bool
    x: float
    y: float
    w: float
    h: float

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def right(self) -> float:
        return self.x + self.w


def layout_keys(width: float, height: float) -> list[KeyRect]:
    """把 88 键铺进 width × height 的矩形里，返回每个键的位置（含黑键压在白键上）。"""
    whites = [p for p in range(LOW_NOTE, HIGH_NOTE + 1) if p % 12 in WHITE_PCS]
    if not whites or width <= 0 or height <= 0:
        return []
    ww = width / len(whites)                    # 白键宽度
    wh = max(1.0, height - LABEL_H)             # 白键高度（底下留音名带）
    bw = ww * 0.62                              # 黑键宽度
    bh = wh * 0.62                              # 黑键高度
    out: list[KeyRect] = []
    left_of: dict[int, float] = {}              # 音高 -> 白键左边界，给黑键定位用
    cur = 0.0
    for p in range(LOW_NOTE, HIGH_NOTE + 1):
        if p % 12 in WHITE_PCS:
            out.append(KeyRect(p, False, cur, 0.0, ww, wh))
            left_of[p] = cur
            cur += ww
        else:
            prev = left_of.get(p - 1, max(0.0, cur - ww))
            out.append(KeyRect(p, True, prev + ww - bw / 2.0, 0.0, bw, bh))
    return out


def counts() -> tuple[int, int]:
    """(白键数, 黑键数)，自检用。"""
    rects = layout_keys(1000.0, 200.0)
    w = sum(1 for r in rects if not r.black)
    return w, len(rects) - w


class Piano(tk.Canvas):
    """88 键示意图：refresh({音高: 颜色}) 把正在响/该按的键涂上颜色。"""

    def __init__(self, master: tk.Misc, on_click=None, height: int = 108, **kw) -> None:
        super().__init__(master, height=height, bg="#0E0E0E",
                         highlightthickness=0, bd=0, **kw)
        self._on_click = on_click
        self._rects: list[KeyRect] = []
        self._items: dict[int, int] = {}
        self._labels: list[int] = []
        self._act: dict[int, tuple[int, int, int]] = {}
        self._geo: tuple[int, int] = (0, 0)
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Button-1>", self._clicked)

    # ---------- 画 ----------
    def _redraw(self) -> None:
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 40 or (w, h) == self._geo:
            return
        self._geo = (w, h)
        pad = 4
        self.delete("all")
        self._rects = layout_keys(w - pad * 2, h - pad * 2)
        self._items = {}
        self._labels = []
        off = pad
        # 先白键，再黑键：黑键必须画在白键上面，否则会被白键盖住
        for r in sorted(self._rects, key=lambda r: r.black):
            item = self.create_rectangle(off + r.x, off + r.y, off + r.right, off + r.bottom,
                                         fill=WHITE_FACE if not r.black else BLACK_FACE,
                                         outline=WHITE_EDGE if not r.black else BLACK_EDGE,
                                         width=1)
            self._items[r.pitch] = item
        # 每个 C 键底下标音名（C1…C8），方便对音高
        for r in self._rects:
            if r.pitch % 12 == 0 and not r.black:
                tx, ty = off + r.x + r.w / 2, off + r.bottom + LABEL_H / 2
                self._labels.append(self.create_text(tx, ty, text=note_name(r.pitch),
                                                     fill="#666", font=("Helvetica Neue", 7)))
        self._paint()

    def _fill_of(self, r: KeyRect, rgb: tuple[int, int, int] | None) -> str:
        if rgb is None:
            return WHITE_FACE if not r.black else BLACK_FACE
        r_, g_, b_ = rgb
        if not r.black and r_ > 220 and g_ > 220 and b_ > 220:
            return WHITE_HIT           # 白键上的白色高亮换成淡蓝，否则看不见
        return "#%02x%02x%02x" % (r_, g_, b_)

    def _paint(self) -> None:
        for r in self._rects:
            item = self._items.get(r.pitch)
            if item:
                self.itemconfig(item, fill=self._fill_of(r, self._act.get(r.pitch)))

    # ---------- 外部调用 ----------
    def refresh(self, active: dict[int, tuple[int, int, int]]) -> None:
        """active: 音高 -> RGB。和键帽板用的是同一套颜色。"""
        if active == self._act:
            return
        self._act = dict(active)
        self._paint()

    def pitch_at(self, x: float, y: float) -> int:
        """点在哪颗键上（黑键优先，因为黑键压在白键上层）。"""
        off = 4
        for r in self._rects:
            if not r.black:
                continue
            if off + r.x <= x <= off + r.right and off + r.y <= y <= off + r.bottom:
                return r.pitch
        for r in self._rects:
            if r.black:
                continue
            if off + r.x <= x <= off + r.right and off + r.y <= y <= off + r.bottom:
                return r.pitch
        return 0

    def _clicked(self, e: tk.Event) -> None:
        pitch = self.pitch_at(e.x, e.y)
        if pitch and self._on_click:
            self._on_click(pitch)
