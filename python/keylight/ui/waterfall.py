"""瀑布流窗口：音符块从画布顶端落下，落线时按对应键（Embers 风格）。"""

from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from ..game import GameEngine
from ..notes import key_name_of_index, note_name, key_of_note
from ..smf import Song

JUDGE_Y_GAP = 78          # 判定线离底边的距离
BLOCK_H = 14
COUNTDOWN = 3.0


class WaterfallWindow(tk.Toplevel):
    def __init__(self, app, song: Song, device, user_table) -> None:
        super().__init__(app)
        self.title("瀑布流 · 落线时按对应键")
        self.configure(bg="#0E0E10")
        self.geometry("980x640")
        self.app = app
        self.song = song
        self.device = device
        self.user_table = user_table
        self.alive = True

        self.engine = GameEngine(song.notes, speed=1.0)
        self.state = "idle"
        self.count_end = 0.0
        self.last_judge = ("", 0.0)
        self.flash: dict[int, tuple[tuple[int, int, int], float]] = {}

        self.px_per_sec = 220.0
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(16, self._tick)

    # ---------- UI ----------
    def _build(self) -> None:
        bar = ttk.Frame(self, padding=6)
        bar.pack(fill="x")
        ttk.Button(bar, text="开始 / 重来", command=self.restart).pack(side="left")
        ttk.Label(bar, text="流速").pack(side="left", padx=(10, 2))
        self.var_speed = tk.DoubleVar(value=1.0)
        cb = ttk.Combobox(bar, width=5, state="readonly", textvariable=self.var_speed,
                          values=(0.5, 0.75, 1.0, 1.5, 2.0, 3.0))
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda _e: self._set_speed())
        self.lbl_judge = ttk.Label(bar, text="", foreground="#EEE", font=("", 11, "bold"))
        self.lbl_judge.pack(side="left", padx=12)
        self.lbl_combo = ttk.Label(bar, text="COMBO 0", foreground="#FFD24A")
        self.lbl_combo.pack(side="left", padx=6)
        self.lbl_stat = ttk.Label(bar, text="", foreground="#9A9AA4")
        self.lbl_stat.pack(side="left", padx=8)

        self.canvas = tk.Canvas(self, bg="#121216", highlightthickness=0, height=520)
        self.canvas.pack(fill="both", expand=True)

    def _set_speed(self) -> None:
        self.engine.speed = max(0.3, min(3.0, float(self.var_speed.get())))

    # ---------- 控制 ----------
    def restart(self) -> None:
        self.engine = GameEngine(self.song.notes, speed=float(self.var_speed.get()))
        self.state = "countdown"
        self.count_end = time.monotonic() + COUNTDOWN
        self.flash.clear()

    def on_key(self, note: int) -> None:
        """由主窗口的按键监听转发过来（音高）。"""
        if self.state != "running" or not note:
            return
        res = self.engine.press(note, time.monotonic())
        if res:
            self.last_judge = (res, time.monotonic())
            idx = key_of_note(note)
            if idx:
                self.flash[idx] = ((0, 220, 80) if res in ("perfect", "great", "good") else (230, 40, 40),
                                   time.monotonic() + 0.25)
        else:
            self.last_judge = ("wrong", time.monotonic())

    def on_close(self) -> None:
        self.alive = False
        self.app.waterfall = None
        self.destroy()

    # ---------- 每帧 ----------
    def _tick(self) -> None:
        if not self.alive:
            return
        now = time.monotonic()
        if self.state == "countdown":
            if now >= self.count_end:
                self.state = "running"
                self.engine.start(now)
        elif self.state == "running":
            self.engine.update(now)
            if self.engine.finished:
                self.state = "done"
        self._draw(now)
        self._push_lights(now)
        self.after(16, self._tick)

    def _push_lights(self, now: float) -> None:
        for k in [k for k, (_, until) in self.flash.items() if until <= now]:
            self.flash.pop(k, None)
        act = {}
        for k, (rgb, until) in self.flash.items():
            act[k] = rgb
        self.app._apply_active(act)
        self.device.flush_dirty()

    # ---------- 绘制 ----------
    def _draw(self, now: float) -> None:
        c = self.canvas
        c.delete("all")
        w = c.winfo_width() or 900
        h = c.winfo_height() or 520
        judge_y = h - JUDGE_Y_GAP
        pitches = self.engine.pitches
        if not pitches:
            c.create_text(w / 2, h / 2, text="这个 MIDI 里没有音符", fill="#888")
            return
        col_w = max(14.0, min(60.0, (w - 40) / max(1, len(pitches))))
        x0 = (w - col_w * len(pitches)) / 2

        # 判定线
        c.create_line(0, judge_y, w, judge_y, fill="#3C3C46", width=2)
        # 顶部渐隐
        for i in range(6):
            c.create_line(0, i * 6, w, i * 6, fill="#121216", width=6,
                          stipple="gray12" if i < 3 else "gray25")

        t = self.engine.elapsed(now) if self.state == "running" else 0.0
        for b in self.engine.visible(now, approach=h / self.px_per_sec * self.engine.speed * 0.9):
            cx = x0 + b.col * col_w + col_w / 2
            dt = b.time - t
            y = judge_y - dt * self.px_per_sec / self.engine.speed
            if y < -BLOCK_H:
                continue
            color = "#4FC3F7"
            if b.judged == "perfect":
                color = "#38E07A"
            elif b.judged == "great":
                color = "#B6E33A"
            elif b.judged == "good":
                color = "#FFD24A"
            elif b.judged == "miss":
                color = "#E04040"
            half = col_w / 2 - 2
            c.create_rectangle(cx - half, y - BLOCK_H / 2, cx + half, y + BLOCK_H / 2,
                               fill=color, outline="")

        # 底部键带
        c.create_rectangle(0, judge_y, w, h, fill="#17171C", outline="")
        for i, p in enumerate(pitches):
            cx = x0 + i * col_w + col_w / 2
            idx = key_of_note(p)
            name = key_name_of_index(idx) or "-"
            c.create_text(cx, judge_y + 16, text=name, fill="#D8D8E0",
                          font=("", 8, "bold"))
            c.create_text(cx, judge_y + 34, text=note_name(p), fill="#7E7E8C", font=("", 7))

        # 倒计时
        if self.state == "countdown":
            left = max(0.0, self.count_end - now)
            c.create_text(w / 2, h / 2, text=str(int(left) + 1 if left > 0 else 1),
                          fill="#FFFFFF", font=("", 64, "bold"))
            c.create_text(w / 2, h / 2 + 60, text="准备…", fill="#9A9AA4")
        elif self.state == "done":
            e = self.engine
            c.create_text(w / 2, h / 2 - 20, text=f"评级 {e.grade}", fill="#FFD24A", font=("", 40, "bold"))
            c.create_text(w / 2, h / 2 + 30,
                          text=f"准确率 {e.accuracy:.1f}% · 得分 {e.score} · 最大连击 {e.max_combo}",
                          fill="#DDD")
        elif self.state == "idle":
            c.create_text(w / 2, h / 2, text="点「开始 / 重来」", fill="#888")

        # 顶部状态字
        e = self.engine
        kind, when = self.last_judge
        if kind and now - when < 0.6:
            label = {"perfect": "PERFECT", "great": "GREAT", "good": "GOOD",
                     "miss": "MISS", "wrong": "误按"}.get(kind, "")
            color = {"perfect": "#38E07A", "great": "#B6E33A", "good": "#FFD24A",
                     "miss": "#E04040", "wrong": "#E04040"}.get(kind, "#EEE")
            c.create_text(w / 2, judge_y - 120, text=label, fill=color, font=("", 22, "bold"))
        self.lbl_judge.config(text=("自动伴奏" if self.state == "running" else ""))
        self.lbl_combo.config(text=f"COMBO {e.combo}")
        self.lbl_stat.config(
            text=f"P {e.counts['perfect']} / G {e.counts['great']} / 好 {e.counts['good']} / "
                 f"错 {e.counts['miss']} / 误 {e.counts['wrong']}   {e.score} 分")

