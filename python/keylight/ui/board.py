"""键帽板：一块 Canvas 上按 layout.json 的坐标铺 98 颗键帽。"""

from __future__ import annotations

import sys
import tkinter as tk

from ..colortable import ColorTable
from ..layout import KeyCap, layout_size, load_layout

BG = "#151517"

# 键帽上的字母用什么字体：Windows 的 Segoe UI、macOS 的 SF/Helvetica Neue、Linux 的常见无衬线
KEY_FONT = {"win32": "Segoe UI", "darwin": "Helvetica Neue"}.get(sys.platform, "DejaVu Sans")
BOARD_BG = "#232327"
CAP_OFF = "#2B2B31"
CAP_EDGE = "#3A3A42"


def text_color_for(rgb: tuple[int, int, int]) -> str:
    """键帽底色亮的时候字要变深，否则看不清（这条踩过坑）。"""
    r, g, b = rgb
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return "#101012" if lum > 150 else "#F2F2F5"


class Board(tk.Frame):
    def __init__(self, master, table: ColorTable, on_key, scale: float = 1.0) -> None:
        super().__init__(master, bg=BG)
        self.table = table
        self.on_key = on_key          # on_key(cap: KeyCap, button: int)
        self.scale = scale
        self.caps: list[KeyCap] = load_layout()
        w, h = layout_size(self.caps)
        self.canvas = tk.Canvas(
            self, width=int(w * scale), height=int(h * scale),
            bg=BOARD_BG, highlightthickness=1, highlightbackground="#3A3A42",
        )
        self.canvas.pack(padx=6, pady=6)
        # 按「在 self.caps 里的序号」存 item，不能按 cap.name 存：
        # layout.json 里主键区数字行与小键盘数字键都叫 1x/2x…/0x（label 都是 1…0），
        # 用 name 当字典键会被后画的小键盘覆盖，主键区 1-0 就永远刷新不到、界面一直是暗的。
        self._items: list[int] = []               # 序号 -> 矩形 item
        self._texts: list[int] = []               # 序号 -> 文字 item
        self._draw()
        self.canvas.bind("<Button-1>", lambda e: self._click(e, 1))
        self.canvas.bind("<Button-3>", lambda e: self._click(e, 3))
        self.canvas.bind("<Button-2>", lambda e: self._click(e, 3))   # macOS 右键
        self.canvas.bind("<Motion>", self._hover)

    # ---------- 绘制 ----------
    def _draw(self) -> None:
        s = self.scale
        for cap in self.caps:
            x0, y0 = cap.x * s, cap.y * s
            x1, y1 = (cap.x + cap.w) * s, (cap.y + cap.h) * s
            rid = self.canvas.create_rectangle(
                x0, y0, x1, y1, fill=CAP_OFF, outline=CAP_EDGE, width=1,
            )
            tid = self.canvas.create_text(
                (x0 + x1) / 2, (y0 + y1) / 2, text=cap.label,
                fill="#C9C9D2", font=(KEY_FONT, max(7, int(cap.font * 1.35 * s)), "bold"),
            )
            self._items.append(rid)               # 按绘制顺序存，名字重复也不怕
            self._texts.append(tid)
        self.refresh()

    def refresh(self, overlay: dict[int, tuple[int, int, int]] | None = None) -> None:
        """把色表颜色搬到键帽上；overlay 是跟弹/闪烁的临时颜色，优先显示。"""
        for i, cap in enumerate(self.caps):
            rgb = overlay.get(cap.index) if overlay else None
            if rgb is None:
                rgb = self.table.get_index(cap.index)
            if cap.index == 0:                     # 无字占位键没有灯
                fill = CAP_OFF
            else:
                fill = "#%02X%02X%02X" % rgb if any(rgb) else CAP_OFF
            rid = self._items[i] if i < len(self._items) else None
            tid = self._texts[i] if i < len(self._texts) else None
            if rid:
                self.canvas.itemconfigure(rid, fill=fill)
            if tid:
                self.canvas.itemconfigure(tid, fill=text_color_for(rgb) if any(rgb) else "#8E8E99")

    # ---------- 命中 ----------
    def cap_at(self, x: int, y: int) -> KeyCap | None:
        s = self.scale
        for cap in self.caps:
            if (cap.x * s <= x <= (cap.x + cap.w) * s) and (cap.y * s <= y <= (cap.y + cap.h) * s):
                return cap
        return None

    def _click(self, event, button: int) -> None:
        cap = self.cap_at(event.x, event.y)
        if cap is not None:
            self.on_key(cap, button)

    def _hover(self, event) -> None:
        pass
