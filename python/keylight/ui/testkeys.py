"""按键测试窗口：一键把每颗键单独点亮，用眼睛核对有没有暗键 / 灯位错位。

为什么做成独立窗口：扫一遍要几十秒，进度和当前键名得看得见；而且扫完要能把界面
恢复成用户自己的配色，不能把用户正在用的颜色弄乱。
"""

from __future__ import annotations

import datetime
import tkinter as tk
from tkinter import ttk

from .. import notes, store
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

        self._job = None          # after id（灯光扫描）
        self._snd_job = None      # after id（发声测试）
        self._prev = None         # 上一颗要熄掉的 key_index
        self._pos = 0
        self._fail = 0
        self._snd_plan: list[tuple[int, int]] = []
        self._snd_pos = 0
        self._snd_fail: list[str] = []
        self._snd_silent: list[str] = []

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

        # 第二排：发声测试（灯亮不等于有声，所以单独一排，避免和灯光扫描混在一起误点）
        snd = ttk.Frame(self._body, padding=(8, 0, 8, 4))
        snd.pack(fill="x")
        ttk.Button(snd, text="▶ 全部发声测试（98 键逐个响）",
                   command=lambda: self.sound_test(260)).pack(side="left")
        ttk.Button(snd, text="慢速 0.6 秒", command=lambda: self.sound_test(600)).pack(side="left", padx=(6, 0))
        ttk.Button(snd, text="停", width=4, command=self.stop).pack(side="left", padx=(6, 0))
        self.lbl_snd = ttk.Label(snd, text="从最低音往上一颗颗弹，缺音会听出来", foreground="#7A7A85")
        self.lbl_snd.pack(side="left", padx=8)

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
        self.bar["maximum"] = len(self._order)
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

    # ---------- 全部发声测试 ----------
    def sound_test(self, step_ms: int = 260) -> None:
        """全部发声测试：把 98 颗键对应的 MIDI 音从最低到最高逐个弹一遍，并逐键核对有没有音。

        为什么和灯光扫描分开：灯亮不等于有声（出厂表只绑 35 个白键音，63 颗键按下去
        只亮不响）。这里一边点灯一边真发声，跑完在 ~/.keylight 留一份逐键清单，
        哪颗键没音高、哪一颗发不出去，一眼能看出来。
        """
        self.stop()
        app = self.app
        if not app.midi_out.is_open:
            app.refresh_midi(select_default=True)        # 没开就按默认端口自动开一次
        if not app.midi_out.is_open:
            self.lbl_state.config(
                text="MIDI 没打开：先在主窗「MIDI 输出」里选一个端口（例如 Microsoft GS Wavetable Synth）再测。",
                foreground="#D66")
            return

        plan = notes.keys_in_note_order()
        if not plan:
            self.lbl_state.config(text="关联表里一个音都没有：先去「映射设置」点「全部铺满」。", foreground="#D66")
            return

        self._snd_plan = plan
        self._snd_pos = 0
        self._snd_fail = []
        self._snd_silent = [self._names[c.index] for c in self._caps
                            if not notes.note_of_index(c.index)]
        self._delay = step_ms / 1000.0
        self.bar["maximum"] = len(plan)
        self.bar["value"] = 0
        self.lbl_prog.config(text=f"0 / {len(plan)}")
        self.lbl_state.config(text=f"正在逐个发声（{len(plan)} 颗键，从最低音往上）…", foreground="#2A8")
        if app.device.is_open:
            app.device.table.clear()
            app.device.flush()
        self._prev = None
        self._sound_step()

    def _sound_step(self) -> None:
        app = self.app
        if self._snd_pos >= len(self._snd_plan):
            self._sound_finish()
            return
        idx, note = self._snd_plan[self._snd_pos]
        pitch = notes.audible_pitch(note)          # 过低音按八度折上来，跟真实按键发声一致

        # 1) 真发声：按下就安排松手，留一点余音，听起来像"叮—"
        try:
            app.midi_out.note_on(pitch, 100)
            self.after(min(int(self._delay * 700), 220),
                       lambda n=pitch: app.midi_out.note_off(n))
        except Exception:                                  # pragma: no cover
            self._snd_fail.append(self._names.get(idx, str(idx)))

        # 2) 点物理灯 + 界面上闪一下：哪颗键在响，眼睛也能跟上
        if app.device.is_open:
            try:
                if self._prev is not None:
                    app.device.table.set_index(self._prev, (0, 0, 0))
                app.device.table.set_index(idx, CYAN)
                app.device.flush_dirty()
            except Exception:                              # pragma: no cover
                pass
            self._prev = idx
        app._flash(idx, CYAN, 0.2)

        self._snd_pos += 1
        self.bar["value"] = self._snd_pos
        self.lbl_prog.config(text=f"{self._snd_pos} / {len(self._snd_plan)}")
        self.lbl_snd.config(
            text=(f"{self._names.get(idx, idx)} → {notes.note_name(pitch)}（note {pitch}）"
                  if pitch == note else
                  f"{self._names.get(idx, idx)} → {notes.note_name(note)} 折八度发 {notes.note_name(pitch)}"))
        self._snd_job = self.after(int(self._delay * 1000), self._sound_step)

    def _sound_finish(self) -> None:
        self._snd_job = None
        if self._prev is not None and self.app.device.is_open:
            try:
                self.app.device.table.set_index(self._prev, (0, 0, 0))
                self.app.device.flush_dirty()
            except Exception:                              # pragma: no cover
                pass
        self._prev = None
        try:
            self.app.midi_out.all_notes_off()              # 万一有音卡住，收一下
        except Exception:                                  # pragma: no cover
            pass

        path = self._write_sound_log()
        good = len(self._snd_plan) - len(self._snd_fail)
        text = f"发声测试完成：{good}/{len(self._snd_plan)} 颗键发出对应 MIDI 音"
        if self._snd_fail:
            text += f"，发送失败 {len(self._snd_fail)} 颗（{', '.join(self._snd_fail[:8])}）"
        if self._snd_silent:
            text += (f"；另有 {len(self._snd_silent)} 颗键没有音高、只会亮灯："
                     f"{', '.join(self._snd_silent[:10])}{'…' if len(self._snd_silent) > 10 else ''}"
                     f"（去「映射设置」点「全部铺满」即可）")
        else:
            text += "，没有只亮不响的键"
        self.lbl_state.config(text=text, foreground="#D66" if (self._snd_fail or self._snd_silent) else "#2A8")
        self.lbl_snd.config(text=f"逐键清单：{path}", foreground="#7A7A85")
        self.lbl_now.config(text="当前：—")
        self._restore()

    def _write_sound_log(self) -> str:
        """把这一遍的逐键结果写成 txt，方便事后核对/发给别人看。"""
        base = store.state_path().parent
        path = base / f"midi-test-{datetime.datetime.now():%Y%m%d-%H%M%S}.txt"
        caps = {c.index: c.label for c in self._caps}
        lines = [
            f"全部发声测试  {datetime.datetime.now():%Y-%m-%d %H:%M:%S}",
            f"MIDI 输出：{self.app.midi_out.name or '—'}（后端 {self.app.midi_out.backend_name}）",
            f"关联表：{len(notes.bindings())} 个音 / 键盘 {len(self._caps)} 颗键",
            "",
            "键名\tkey_index\t音名\tMIDI note\t发声音高\t结果",
        ]
        for idx, note in self._snd_plan:
            pitch = notes.audible_pitch(note)
            tail = "已发声" if pitch == note else f"已发声（折八度 {notes.note_name(pitch)}）"
            lines.append(f"{caps.get(idx, '')}\t{idx}\t{notes.note_name(note)}\t{note}\t{pitch}\t{tail}")
        for name in self._snd_silent:
            lines.append(f"{name}\t\t—\t0\t没有音高（只亮不响）")
        for name in self._snd_fail:
            lines.append(f"{name}\t\t—\t—\t发送失败")
        try:
            base.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(lines), encoding="utf-8-sig")
        except Exception:                                  # pragma: no cover
            return "（写文件失败）"
        return str(path)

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
        if self._snd_job is not None:
            try:
                self.after_cancel(self._snd_job)
            except Exception:                          # pragma: no cover
                pass
            self._snd_job = None
            try:
                self.app.midi_out.all_notes_off()      # 停止时把可能卡住的音收掉
            except Exception:                          # pragma: no cover
                pass
            if self.lbl_state.cget("text").startswith("正在逐个发声"):
                self.lbl_state.config(text="已停止。", foreground="#888")
            self.lbl_now.config(text="当前：—")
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
