"""按键测试窗口：一键把每颗键单独点亮，用眼睛核对有没有暗键 / 灯位错位。

为什么做成独立窗口：扫一遍要几十秒，进度和当前键名得看得见；而且扫完要能把界面
恢复成用户自己的配色，不能把用户正在用的颜色弄乱。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..layout import load_layout

BG = "#151517"
BOARD_BG = "#232327"
CYAN = (0, 220, 255)
WHITE = (255, 255, 255)
RAINBOW = [(255, 60, 60), (255, 170, 0), (255, 240, 0), (60, 230, 90),
           (0, 200, 255), (80, 110, 255), (200, 80, 255)]


class KeyTestWindow(tk.Toplevel):
    """逐键扫描 / 全亮 / 彩虹 三种测试，可随时停止。"""

    def __init__(self, app) -> None:
        super().__init__(app)
        self.title("按键测试 · 逐颗核对灯光")
        self.configure(bg=BG)
        self.app = app

        self._caps = [c for c in load_layout() if c.index is not None]
        self._order = self._sort_caps()
        self._names = {c.index: (c.label or f"[{c.index}]") for c in self._caps}

        self._job = None          # after id
        self._prev = None         # 上一颗要熄掉的 key_index
        self._pos = 0
        self._fail = 0

        self._build()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # 留一点余量：macOS 的按钮比 Windows 宽，紧贴内容会看起来发挤
        self.update_idletasks()
        w = min(self.winfo_reqwidth() + 20, self.winfo_screenwidth() - 60)
        h = self.winfo_reqheight() + 10
        self.geometry(f"{w}x{h}")
        self.minsize(560, 150)

    # ---------- 排序：按行从上到下、行内从左到右 ----------
    def _sort_caps(self) -> list[int]:
        rows: dict[float, list] = {}
        for c in self._caps:
            rows.setdefault(round(c.y), []).append(c)
        order: list[int] = []
        for y in sorted(rows):
            for c in sorted(rows[y], key=lambda c: c.x):
                order.append(c.index)
        return order

    # ---------- UI ----------
    def _build(self) -> None:
        # 所有内容放进一个 ttk 容器：窗口留白时露出来的是主题底色，而不是 tk 的深色，
        # 否则 macOS 上会看到一圈黑边/底部黑条
        self._body = ttk.Frame(self)
        self._body.pack(fill="both", expand=True)

        top = ttk.Frame(self._body, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        ttk.Button(top, text="逐键扫描 1 秒", command=lambda: self.start_scan(1.0)).pack(side="left")
        ttk.Button(top, text="逐键扫描 0.3 秒", command=lambda: self.start_scan(0.32)).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="全白 3 秒", command=self.light_all).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="彩虹全亮", command=self.light_rainbow).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="停止", width=6, command=self.stop).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="关闭", width=6, command=self.on_close).pack(side="right")

        mid = ttk.Frame(self._body, padding=(8, 4, 8, 4))
        mid.pack(fill="x")
        self.bar = ttk.Progressbar(mid, length=430, maximum=len(self._order))
        self.bar.pack(side="left")
        self.lbl_prog = ttk.Label(mid, text=f"0 / {len(self._order)}", width=12)
        self.lbl_prog.pack(side="left", padx=8)

        info = ttk.Frame(self._body, padding=(8, 2, 8, 2))
        info.pack(fill="x")
        self.lbl_now = ttk.Label(info, text="当前：—", font=("", 12, "bold"))
        self.lbl_now.pack(side="left")

        state = ttk.Frame(self._body, padding=(8, 2, 8, 4))
        state.pack(fill="x")
        self.lbl_state = ttk.Label(state, text="点上面的按钮开始；键盘没连接会直接提示。", foreground="#888")
        self.lbl_state.pack(side="left")

        tip = ttk.Frame(self._body, padding=(8, 2, 8, 8))
        tip.pack(fill="x")
        # 用 ttk.Label 而不是 tk.Label：macOS 的 aqua 主题底色是浅色，tk.Label 的暗底色会露出一个黑块
        ttk.Label(tip, foreground="#7A7A85", justify="left", wraplength=700,
                  text=("核对方法：扫描时键盘上应只有一颗青灯，并按“ESC → F1…F12 → 数字行 → QWERTY → 底行”逐颗移动。"
                        "F12 右边那个无字位置（key_index=0）固件没有灯，扫到它时不会亮，属正常。"
                        )).pack(side="left", fill="x")

    # ---------- 设备检查 ----------
    def _ready(self) -> bool:
        if not self.app.device.is_open:
            self.lbl_state.config(text="键盘没连接：先回主窗点「连接键盘」，再回来测试。", foreground="#D66")
            return False
        return True

    # ---------- 三种测试 ----------
    def light_all(self) -> None:
        self.stop()
        if not self._ready():
            return
        self.app.device.table.fill(WHITE)
        self.app.device.set_brightness(self.app.var_bright.get())
        self.app.device.flush()
        self.lbl_now.config(text="当前：全键同色 白")
        self.lbl_state.config(text="全白已下发，保持 3 秒后恢复你自己的配色。", foreground="#2A8")
        self._job = self.after(3000, self._restore)

    def light_rainbow(self) -> None:
        self.stop()
        if not self._ready():
            return
        d = self.app.device
        d.table.clear()
        for i, idx in enumerate(sorted(self._names)):
            d.table.set_index(idx, RAINBOW[i % len(RAINBOW)])
        d.flush()
        self.lbl_now.config(text="当前：彩虹全亮")
        self.lbl_state.config(text="彩虹已下发，请核对有没有暗键；点「停止」或关闭窗口即恢复。", foreground="#2A8")

    def start_scan(self, delay: float) -> None:
        self.stop()
        if not self._ready():
            return
        self._delay = delay
        self._pos = 0
        self._fail = 0
        self._prev = None
        self.bar["value"] = 0
        self.lbl_prog.config(text=f"0 / {len(self._order)}")
        self.lbl_state.config(text="正在扫描，请看键盘…", foreground="#2A8")
        self.app.device.table.clear()
        self.app.device.flush()
        self._step()

    def _step(self) -> None:
        d = self.app.device
        if not d.is_open:
            self.lbl_state.config(text="键盘断开了，扫描中止。", foreground="#D66")
            self._job = None
            return
        if self._pos >= len(self._order):
            self._finish()
            return

        idx = self._order[self._pos]
        if self._prev is not None:
            d.table.set_index(self._prev, (0, 0, 0))
        d.table.set_index(idx, CYAN)
        try:
            d.flush_dirty()
        except Exception as exc:                      # pragma: no cover
            self._fail += 1
            self.lbl_state.config(text=f"写入失败：{exc}", foreground="#D66")

        self._prev = idx
        self._pos += 1
        self.bar["value"] = self._pos
        self.lbl_prog.config(text=f"{self._pos} / {len(self._order)}")
        self.lbl_now.config(text=f"当前：{self._names[idx]}（key_index={idx}）")
        self._job = self.after(int(self._delay * 1000), self._step)

    def _finish(self) -> None:
        if self._prev is not None and self.app.device.is_open:
            self.app.device.table.set_index(self._prev, (0, 0, 0))
            self.app.device.flush_dirty()
        self._prev = None
        self._job = None
        text = f"扫描完成：{len(self._order)} 颗全部点亮过" + (f"，写入失败 {self._fail} 次" if self._fail else "，无写入失败")
        self.lbl_state.config(text=text, foreground="#2A8")
        self.lbl_now.config(text="当前：—")
        self._restore()

    # ---------- 收尾 ----------
    def _restore(self) -> None:
        """把键盘恢复成主界面里用户自己的配色。"""
        if self.app.device.is_open:
            self.app.push_all()
        self._job = None

    def stop(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:                          # pragma: no cover
                pass
            self._job = None
        if self._prev is not None and self.app.device.is_open:
            try:
                self.app.device.table.set_index(self._prev, (0, 0, 0))
                self.app.device.flush_dirty()
            except Exception:                          # pragma: no cover
                pass
            self._prev = None
        if self.lbl_state.cget("text").startswith("正在扫描"):
            self.lbl_state.config(text="已停止。", foreground="#888")

    def on_close(self) -> None:
        self.stop()
        self._restore()
        self.destroy()
