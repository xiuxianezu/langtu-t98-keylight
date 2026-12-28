"""键帽板：一块 Canvas 上按 layout.json 的坐标铺 98 颗键帽。

窗口能拽多大，板子就跟着多大：Canvas 填满可用区域，键帽按等比缩放居中重排
（不会拉伸变形，也不会留一圈黑边）。键帽字长超过键帽宽度时（BACKSPACE / ENTER 这类）
自动把字号降下来，保证整串字母完整显示、不被键帽边切掉。
"""

from __future__ import annotations

import sys
import tkinter as tk
import tkinter.font as tkfont

from ..colortable import ColorTable
from ..layout import KeyCap, layout_size, load_layout

BG = "#151517"

# 键帽上的字母用什么字体：Windows 的 Segoe UI、macOS 的 SF/Helvetica Neue、Linux 的常见无衬线
KEY_FONT = {"win32": "Segoe UI", "darwin": "Helvetica Neue"}.get(sys.platform, "DejaVu Sans")
BOARD_BG = "#232327"
CAP_OFF = "#2B2B31"
CAP_EDGE = "#3A3A42"

MIN_FONT = 4          # 缩放再小，字也不小于这个磅值（再小就糊成一团）
TEXT_MARGIN = 3       # 字左右各留的空隙，避免贴着键帽边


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
        self.caps: list[KeyCap] = load_layout()
        self.base_w, self.base_h = layout_size(self.caps)    # layout.json 里的原始尺寸
        self.canvas = tk.Canvas(
            self, bg=BOARD_BG, highlightthickness=1, highlightbackground="#3A3A42",
        )
        self.canvas.pack(fill="both", expand=True, padx=6, pady=6)
        # 按「在 self.caps 里的序号」存 item，不能按 cap.name 存：
        # layout.json 里主键区数字行与小键盘数字键都叫 1x/2x…/0x（label 都是 1…0），
        # 用 name 当字典键会被后画的小键盘覆盖，主键区 1-0 就永远刷新不到、界面一直是暗的。
        self._items: list[int] = []               # 序号 -> 矩形 item
        self._texts: list[int] = []               # 序号 -> 文字 item
        self._fonts: dict[int, tkfont.Font] = {}  # 磅值 -> 字体对象（测量+复用，不反复新建）
        self._s = scale                            # 当前缩放
        self._ox = self._oy = 0.0                  # 居中偏移
        self._resize_job = None
        self._draw()
        self.canvas.bind("<Button-1>", lambda e: self._click(e, 1))
        self.canvas.bind("<Button-3>", lambda e: self._click(e, 3))
        self.canvas.bind("<Button-2>", lambda e: self._click(e, 3))   # macOS 右键
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Configure>", self._on_configure)

    # ---------- 字体 ----------
    def _font(self, size: int) -> tkfont.Font:
        size = max(MIN_FONT, int(size))
        f = self._fonts.get(size)
        if f is None:
            f = tkfont.Font(family=KEY_FONT, size=size, weight="bold")
            self._fonts[size] = f
        return f

    def _font_size_for(self, cap: KeyCap, s: float) -> int:
        """字号：按缩放走；字比键帽宽就按「差多少」一次算到位（不是一磅一磅试）。

        BACKSPACE 这种长标签在窗口缩小时最容易出界——macOS 的 Helvetica Neue 比
        Segoe UI 宽约 10%，所以不能只靠 Windows 上的效果拍板，必须实测字宽。
        """
        size = max(MIN_FONT, int(round(cap.font * 1.35 * s)))
        if not cap.label:
            return size
        limit = max(1.0, cap.w * s - TEXT_MARGIN)
        for _ in range(6):
            w = self._font(size).measure(cap.label)
            if w <= limit or size <= MIN_FONT:
                break
            nxt = int(size * limit / w * 0.98)      # 按比例一次缩到位
            size = max(MIN_FONT, min(size - 1, nxt))
        return size

    # ---------- 绘制 ----------
    def _geom(self, cap: KeyCap) -> tuple[float, float, float, float]:
        s, ox, oy = self._s, self._ox, self._oy
        x0, y0 = cap.x * s + ox, cap.y * s + oy
        x1, y1 = (cap.x + cap.w) * s + ox, (cap.y + cap.h) * s + oy
        return x0, y0, x1, y1

    def _draw(self) -> None:
        for cap in self.caps:
            x0, y0, x1, y1 = self._geom(cap)
            rid = self.canvas.create_rectangle(
                x0, y0, x1, y1, fill=CAP_OFF, outline=CAP_EDGE, width=1,
            )
            tid = self.canvas.create_text(
                (x0 + x1) / 2, (y0 + y1) / 2, text=cap.label, fill="#C9C9D2",
                font=self._font(self._font_size_for(cap, self._s)),
            )
            self._items.append(rid)               # 按绘制顺序存，名字重复也不怕
            self._texts.append(tid)
        self.refresh()

    def _apply_geometry(self) -> None:
        """窗口尺寸变了：只挪现有 item，不重建（快、也不会闪）。"""
        for i, cap in enumerate(self.caps):
            x0, y0, x1, y1 = self._geom(cap)
            if i < len(self._items):
                self.canvas.coords(self._items[i], x0, y0, x1, y1)
            if i < len(self._texts):
                self.canvas.coords(self._texts[i], (x0 + x1) / 2, (y0 + y1) / 2)
                self.canvas.itemconfigure(
                    self._texts[i], font=self._font(self._font_size_for(cap, self._s)),
                )

    def _on_configure(self, event) -> None:
        """拖动窗口 → 30ms 后再算一次，避免拖动过程中反复重排。"""
        # 四边留 8px：贴到画布边缘的键帽（右侧那条竖着的 ENTER）会被边缘切掉半个字
        cw, ch = max(1, event.width - 8), max(1, event.height - 8)
        s = min(cw / self.base_w, ch / self.base_h)
        ox = (cw - self.base_w * s) / 2
        oy = (ch - self.base_h * s) / 2
        if abs(s - self._s) < 1e-3 and abs(ox - self._ox) < 1 and abs(oy - self._oy) < 1:
            return
        self._s, self._ox, self._oy = s, ox, oy
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.after(30, self._apply_geometry)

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
        s, ox, oy = self._s, self._ox, self._oy
        for cap in self.caps:
            if (cap.x * s + ox <= x <= (cap.x + cap.w) * s + ox) and \
               (cap.y * s + oy <= y <= (cap.y + cap.h) * s + oy):
                return cap
        return None

    def _click(self, event, button: int) -> None:
        cap = self.cap_at(event.x, event.y)
        if cap is not None:
            self.on_key(cap, button)

    def _hover(self, event) -> None:
        pass

    # ---------- 自检用 ----------
    def text_overflow(self) -> list[tuple[int, str]]:
        """哪些键帽的字比键帽还宽（自检用；正常应为空）。"""
        bad = []
        for cap in self.caps:
            if not cap.label:
                continue
            size = self._font_size_for(cap, self._s)
            if self._font(size).measure(cap.label) > cap.w * self._s - TEXT_MARGIN:
                bad.append((cap.index, cap.label))
        return bad
