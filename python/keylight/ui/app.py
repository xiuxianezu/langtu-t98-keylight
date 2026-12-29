"""主窗口：键灯 + MIDI 输出 + 跟弹练习 + 瀑布流入口。全部用 tkinter/ttk，三平台通用。"""

from __future__ import annotations

import math
import queue
import sys
import time
from pathlib import Path
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from ..colortable import ColorTable
from ..device import T98Device
from ..follow import FollowEngine
from ..keys import (SubprocessKeyListener, can_listen, open_permission_settings,
                    platform_hint, request_listen_access)
from ..midi_ports import MidiOutput, list_outputs, pick_default_output
from ..notes import index_of_name, key_of_note, note_name, note_of_index, note_from_name
from .. import notes
from .. import smf
from .. import store
from .board import Board, BG
from .piano import Piano
from ..layout import layout_size
from .waterfall import WaterfallWindow
from .testkeys import KeyTestWindow
from .bindmap import BindMapWindow

TICK_MS = 33
VIBRATO_HZ = 5.5          # 揉音（颤音）频率：每秒摆 5.5 次，听着像人手的揉弦
VIBRATO_SEMITONE = 0.35   # 揉音幅度：上下各 0.35 个半音，半音里的 35 音分，不会跑调
PALETTE = [(255, 60, 60), (255, 170, 0), (255, 240, 0), (60, 230, 90),
           (0, 200, 255), (80, 110, 255), (200, 80, 255), (255, 255, 255)]


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("狼途 T98 键灯 · Python 跨平台版")
        self.configure(bg=BG)
        self.geometry("900x412")
        self.minsize(640, 520)          # 板子会等比缩放；再小顶栏和 88 键条会被切，所以兜个底

        self.device = T98Device()
        self.user_table = ColorTable()          # 用户自己点的颜色（不被跟弹覆盖）
        self.cur_color = PALETTE[0]
        self.home_after_n = 0                   # 按 N 次后熄灭，0 = 不限
        self.counters: dict[int, int] = {}

        self.midi_out = MidiOutput()
        self.held: dict[int, int] = {}          # key_index -> note（松键要配对）
        self.pressed: set[int] = set()          # 物理按住没松的键：界面上要亮起来，松手还原
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        # 按键监听放子进程：同进程里 Tk 主循环 + pynput 在 macOS 上会被 SIGTRAP 杀掉
        self.listener = SubprocessKeyListener(self._queue_press, self._queue_release)

        self.follow: FollowEngine | None = None
        self.song: smf.Song | None = None
        self.follow_wait = tk.BooleanVar(value=True)
        self.key_midi = tk.BooleanVar(value=True)      # 按键是否转成 MIDI（关掉就只听不发）
        self.key_sustain = tk.BooleanVar(value=False)  # 延音：松手也不断音，等同踩住踏板（CC64）
        self.key_vibrato = tk.BooleanVar(value=False)  # 揉音：按着音的时候自动加颤音（弯音来回摆）
        self.show_piano = tk.BooleanVar(value=True)    # 界面下方的虚拟 88 键钢琴
        self.sustained: set[int] = set()               # 被延音留住、还没收回的音高
        self._bend_phase = 0.0                         # 揉音正弦相位
        self._bend_sent = 0                            # 上一次发给合成器的弯音值（避免重复发）
        self.flashes: dict[int, tuple[tuple[int, int, int], float]] = {}
        self._lit: dict[int, tuple[int, int, int]] = {}
        self._last_status = ""
        self._perm_check_at = 0.0
        self._save_job = None                   # 配色落盘的 after id

        saved = store.load_bindings()
        notes.apply_saved(saved)                  # 先把「键位 ↔ 88 键」关联表读回来
        if notes.first_run_fill(saved):            # 第一次运行：直接铺满，保证每颗键都发声
            store.save_bindings(notes.export_saved())
        self._build()
        self._set_icon()
        self._restore_state()                  # 先把上次的配色读回来，避免连上就刷成全黑
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(200, self.connect_device)
        self.after(400, self._try_listener)
        self.after(TICK_MS, self._loop)

    # ================= UI =================
    # ---------- 窗口/任务栏图标 ----------
    def _set_icon(self) -> None:
        """assets/keylight.png（所有平台）与 assets/keylight.ico（Windows 任务栏）都用上。

        找不到资源就静默跳过：图标只是好看，不能影响启动。
        """
        base = Path(__file__).resolve().parents[2] / "assets"   # python/assets
        png, ico = base / "keylight.png", base / "keylight.ico"
        try:
            if png.exists():
                self._icon_img = tk.PhotoImage(file=str(png))      # 必须留引用，否则会被回收
                self.iconphoto(True, self._icon_img)
        except Exception:
            pass
        try:
            if ico.exists() and sys.platform == "win32":
                self.iconbitmap(str(ico))
        except Exception:
            pass

    # ================= 配色记忆 =================
    def _restore_state(self) -> None:
        """把上次退出时的配色/亮度搬回界面；第一次运行就铺一条彩虹，别让键盘黑着。"""
        state = store.load()
        colors = state.get("colors") or {}
        filled = False
        for key, rgb in colors.items():
            try:
                idx = int(key)
                r, g, b = (int(x) for x in rgb)
            except Exception:
                continue
            if 0 <= idx < len(self.user_table.data):
                self.user_table.set_index(idx, (r, g, b))
                filled = True

        if not filled:
            # 首次启动：每颗键按调色板轮一遍，一眼就能看出灯是通的
            for i, cap in enumerate(self.board.caps):
                if cap.index:
                    self.user_table.set_index(cap.index, PALETTE[i % len(PALETTE)])

        bright = state.get("brightness")
        if isinstance(bright, int):
            self.var_bright.set(bright)
            self.lbl_bright.config(text=f"{int(bright)}%")

        hexcol = state.get("color")
        if isinstance(hexcol, str) and len(hexcol) == 7 and hexcol.startswith("#"):
            try:
                self.set_color((int(hexcol[1:3], 16), int(hexcol[3:5], 16), int(hexcol[5:7], 16)))
            except Exception:
                pass
        self.board.refresh()

    def _remember(self) -> None:
        """攒一下再写盘：拖亮度会连发很多次，没必要每次都落盘。"""
        if getattr(self, "_save_job", None):
            try:
                self.after_cancel(self._save_job)
            except Exception:
                pass
        self._save_job = self.after(400, self._save_now)

    def _save_now(self) -> None:
        self._save_job = None
        colors = {}
        table = self.user_table
        for idx in range(len(table.data) // 3):     # data 是扁平 RGB 字节数组
            r, g, b = table.get_index(idx)
            if r or g or b:                          # 全黑的键不存，文件小
                colors[str(idx)] = [r, g, b]
        cr, cg, cb = self.cur_color
        store.save({
            "colors": colors,
            "brightness": int(self.var_bright.get()),
            "color": "#%02X%02X%02X" % (cr, cg, cb),
        })

    def _build(self) -> None:
        # 五条工具行：每行都短，macOS（aqua 主题 + AppleSystemUIFont，控件更宽更高）也不会挤到换行裁切
        bar1 = ttk.Frame(self, padding=(8, 6, 8, 2))
        bar1.pack(fill="x")
        self.btn_connect = ttk.Button(bar1, text="连接键盘", width=9, command=self.toggle_device)
        self.btn_connect.pack(side="left")
        self.lbl_dev = ttk.Label(bar1, text="未连接", foreground="#B44")
        self.lbl_dev.pack(side="left", padx=(6, 12))

        ttk.Button(bar1, text="取色", width=6, command=self.pick_color).pack(side="left")
        self.swatch = tk.Label(bar1, width=3, relief="solid", bd=1, bg="#FF3C3C")
        self.swatch.pack(side="left", padx=4)
        for rgb in PALETTE:
            # 色板用 Label 画：macOS 的 aqua 主题会忽略 tk.Button 的 bg，按钮会全变白
            color = "#%02X%02X%02X" % rgb
            sw = tk.Label(bar1, bg=color, width=2, height=1, padx=5, pady=6,
                          relief="solid", bd=1, cursor="hand2")
            sw.pack(side="left", padx=1)
            sw.bind("<Button-1>", lambda _e, c=rgb: self.set_color(c))

        # 第二条：亮度 / 全灭 / 全同色 / 按 N 次后熄灭
        bar2 = ttk.Frame(self, padding=(8, 2, 8, 2))
        bar2.pack(fill="x")
        ttk.Label(bar2, text="亮度").pack(side="left", padx=(0, 2))
        self.var_bright = tk.IntVar(value=100)
        ttk.Scale(bar2, from_=0, to=100, variable=self.var_bright, length=110,
                  command=lambda _v: self.on_brightness()).pack(side="left")
        self.lbl_bright = ttk.Label(bar2, text="100%", width=5)
        self.lbl_bright.pack(side="left")
        ttk.Button(bar2, text="全灭", width=5, command=self.all_off).pack(side="left", padx=(12, 2))
        ttk.Button(bar2, text="全同色", width=7, command=self.all_same).pack(side="left")
        ttk.Label(bar2, text="按").pack(side="left", padx=(14, 1))
        self.var_n = tk.IntVar(value=0)
        ttk.Spinbox(bar2, from_=0, to=20, width=3, textvariable=self.var_n).pack(side="left")
        ttk.Label(bar2, text="次后熄灭").pack(side="left")

        # 第三条：MIDI 输出
        bar3 = ttk.Frame(self, padding=(8, 2, 8, 2))
        bar3.pack(fill="x")
        ttk.Label(bar3, text="MIDI 输出").pack(side="left")
        self.cmb_midi = ttk.Combobox(bar3, width=28, state="readonly")
        self.cmb_midi.pack(side="left", padx=(4, 4))
        self.cmb_midi.bind("<<ComboboxSelected>>", lambda _e: self.on_midi_select())
        ttk.Button(bar3, text="刷新", width=5, command=self.refresh_midi).pack(side="left")
        ttk.Checkbutton(bar3, text="按键转 MIDI", variable=self.key_midi).pack(side="left", padx=(4, 0))
        self.lbl_midi = ttk.Label(bar3, text="未启用", foreground="#888", anchor="w")
        self.lbl_midi.pack(side="left", padx=6, fill="x", expand=True)

        # 效果行：弹的时候随手开关，不影响键灯和跟弹
        bar_eff = ttk.Frame(self, padding=(8, 2, 8, 2))
        bar_eff.pack(fill="x")
        ttk.Label(bar_eff, text="效果").pack(side="left")
        ttk.Checkbutton(bar_eff, text="延音（松手不断音）", variable=self.key_sustain,
                        command=self.on_sustain_toggle).pack(side="left", padx=(6, 14))
        ttk.Checkbutton(bar_eff, text="揉音（按着自动颤音）", variable=self.key_vibrato,
                        command=self.on_vibrato_toggle).pack(side="left")
        self.lbl_eff = ttk.Label(bar_eff, text="", foreground="#888", anchor="w")
        self.lbl_eff.pack(side="left", padx=10, fill="x", expand=True)
        ttk.Checkbutton(bar_eff, text="虚拟钢琴", variable=self.show_piano,
                        command=self.on_piano_toggle).pack(side="right")

        # 第五条：跟弹 / 瀑布流
        bar4 = ttk.Frame(self, padding=(8, 2, 8, 2))
        bar4.pack(fill="x")
        ttk.Button(bar4, text="选 MIDI 曲目", command=self.pick_song).pack(side="left", padx=(0, 4))
        self.btn_follow = ttk.Button(bar4, text="开始跟弹", width=9, command=self.toggle_follow)
        self.btn_follow.pack(side="left")
        ttk.Checkbutton(bar4, text="等待型", variable=self.follow_wait).pack(side="left", padx=4)
        ttk.Button(bar4, text="瀑布流", width=7, command=self.open_waterfall).pack(side="left", padx=4)
        ttk.Button(bar4, text="测试按键", width=8, command=self.open_test).pack(side="left", padx=4)
        ttk.Button(bar4, text="映射设置", width=8, command=self.open_bindmap).pack(side="left", padx=4)
        self.lbl_song = ttk.Label(bar4, text="未选曲目", foreground="#888", anchor="w")
        self.lbl_song.pack(side="left", padx=6, fill="x", expand=True)

        # macOS 没给「输入监控」权限时，给一个按钮直接跳到系统设置（其余平台不显示）
        self.btn_perm = None
        if sys.platform == "darwin":
            self.btn_perm = ttk.Button(bar4, text="授权输入监控", width=12,
                                       command=self._ask_permission)

        self.board = Board(self, self.user_table, self.on_cap_click)
        self.board.pack(fill="both", expand=True)

        # 虚拟 88 键钢琴：放在键帽板下面、状态栏上面，看弹奏效果用
        self.piano_box = ttk.Frame(self)
        self.piano = Piano(self.piano_box, on_click=self.on_piano_click)
        self.piano.pack(fill="both", expand=True, padx=8, pady=(2, 2))

        status = ttk.Frame(self, padding=(8, 2, 8, 6))
        status.pack(fill="x")
        self.status_bar = status
        self.piano_box.pack(fill="x", before=status)
        self.lbl_status = ttk.Label(status, text="左键点键帽上色，右键熄灭", foreground="#999")
        self.lbl_status.pack(side="left")
        # 配色图例常驻：跟弹时不用猜颜色含义
        self.lbl_legend = ttk.Label(
            status, text="跟弹：左手=绿 · 右手=红 · 按对=白 · 弹错/错过=黄", foreground="#888")
        self.lbl_legend.pack(side="right")

        # 自适应窗口：按本机实测的“所需宽度/高度”撑开，任何平台都不会把右侧控件裁掉。
        # （macOS 同一套控件比 Windows 宽约 20%～25%，写死 900x412 在 Mac 上会被切）
        self.update_idletasks()
        rows = (bar1, bar2, bar3, bar_eff, bar4, status)
        self._rows = rows                        # 「授权输入监控」按钮是后来才 pack 的，需要重算宽度
        need_w = max(w.winfo_reqwidth() for w in rows) + 16
        board_w, board_h = layout_size(self.board.caps)
        need_h = sum(w.winfo_reqheight() for w in rows) + board_h + 26 + 116   # 116 = 88 键条
        win_w = int(min(max(880, need_w), self.winfo_screenwidth() - 40))
        win_h = int(min(max(520, need_h), self.winfo_screenheight() - 100))
        self.geometry(f"{win_w}x{win_h}")
        self.minsize(min(640, win_w), min(520, win_h))

        self.refresh_midi(select_default=True)

    def _fit_width(self) -> None:
        """按当前控件实宽把窗口撑到够用（后来才 pack 的按钮不会被挤掉/裁掉）。"""
        try:
            self.update_idletasks()
            need = max(w.winfo_reqwidth() for w in self._rows) + 16
        except Exception:
            return
        if need > self.winfo_width():
            w = int(min(need, self.winfo_screenwidth() - 40))
            self.geometry(f"{w}x{self.winfo_height()}")

    # ================= 设备 =================
    def connect_device(self) -> None:
        ok = self.device.open()
        self.device.set_brightness(self.var_bright.get())
        if ok:
            self.lbl_dev.config(text=f"已连接 · {self.device.port_name}", foreground="#2A8")
            self.btn_connect.config(text="断开")
            self.push_all()
        else:
            self.lbl_dev.config(text=f"未连接（{self.device.last_error}）", foreground="#B44")
        self.update_status()

    def toggle_device(self) -> None:
        if self.device.is_open:
            self.device.close()
            self.btn_connect.config(text="连接键盘")
            self.lbl_dev.config(text="未连接", foreground="#B44")
        else:
            self.connect_device()
        self.update_status()

    def push_all(self) -> None:
        """把用户色表整张下发。"""
        self._copy_user_to_device()
        self.device.flush()
        self.board.refresh()
        self._remember()

    def _copy_user_to_device(self) -> None:
        self.device.table.data[:] = self.user_table.data
        self.device.table.dirty = set(range(6))

    # ================= 键帽交互 =================
    def set_color(self, rgb: tuple[int, int, int]) -> None:
        self.cur_color = rgb
        self.swatch.config(bg="#%02X%02X%02X" % rgb)
        self._remember()

    def pick_color(self) -> None:
        rgb, _ = colorchooser.askcolor(color="#%02X%02X%02X" % self.cur_color, title="选颜色")
        if rgb:
            self.set_color(tuple(int(v) for v in rgb))

    def on_cap_click(self, cap, button: int) -> None:
        if cap.index == 0:
            return
        if button == 3:
            self.user_table.off_index(cap.index)
            self.counters.pop(cap.index, None)
        else:
            n = int(self.var_n.get() or 0)
            if n > 0:
                c = self.counters.get(cap.index, 0) + 1
                if c >= n:
                    self.user_table.off_index(cap.index)
                    self.counters.pop(cap.index, None)
                    self._flash(cap.index, (255, 255, 255), 0.12)
                else:
                    self.counters[cap.index] = c
                    self.user_table.set_index(cap.index, self.cur_color)
            else:
                self.user_table.set_index(cap.index, self.cur_color)
        self._apply_user_key(cap.index)
        self.board.refresh()

    def _apply_user_key(self, idx: int) -> None:
        """单个键改色后立刻写下去（如果不在跟弹里）。"""
        if self.follow is None and idx not in self._lit:
            self.device.table.set_index(idx, self.user_table.get_index(idx))
            self.device.flush_dirty()
        self._remember()

    def all_off(self) -> None:
        self.user_table.clear()
        if self.follow is None:
            self.push_all()

    def all_same(self) -> None:
        self.user_table.fill(self.cur_color)
        if self.follow is None:
            self.push_all()

    def on_brightness(self) -> None:
        v = int(self.var_bright.get())
        self.lbl_bright.config(text=f"{v}%")
        self.device.set_brightness(v)
        if self.follow is None:
            self.device.table.dirty = set(range(6))
            self.device.flush_dirty()
        self._remember()

    def _flash(self, idx: int, rgb: tuple[int, int, int], seconds: float = 0.25) -> None:
        self.flashes[idx] = (rgb, time.monotonic() + seconds)

    # ================= 按键监听 =================
    def _ask_permission(self) -> None:
        """按钮动作：先向系统申请（本程序才会出现在「输入监控」列表里），再打开设置页。"""
        request_listen_access()
        open_permission_settings()

    def _try_listener(self) -> None:
        allowed, why = can_listen()
        if not allowed:
            if not getattr(self, "_asked_perm", False):
                self._asked_perm = True
                request_listen_access()      # 启动时弹一次系统授权框，把本程序登记进列表
            # 没授权就别启动监听：macOS 会让建事件监听的进程直接崩掉
            self.lbl_status.config(text=why)
            if self.btn_perm is not None and not self.btn_perm.winfo_ismapped():
                self.btn_perm.pack(side="left", padx=6)
                self._fit_width()               # 多一个按钮就撑宽窗口，别让它把右边的字挤掉
            return
        if self.btn_perm is not None and self.btn_perm.winfo_ismapped():
            self.btn_perm.pack_forget()
        ok = self.listener.start()
        if not ok:
            hint = self.listener.error or platform_hint() or "按键监听启动失败（pynput 没装上？）"
            self.lbl_status.config(text=hint)
        self.update_status()

    def _queue_press(self, name: str) -> None:
        self.events.put(("press", name))

    def _queue_release(self, name: str) -> None:
        self.events.put(("release", name))

    def _drain_events(self) -> None:
        while True:
            try:
                kind, name = self.events.get_nowait()
            except queue.Empty:
                return
            idx = index_of_name(name)
            if not idx:
                continue
            if kind == "press":
                self.on_key_press(idx)
            else:
                self.on_key_release(idx)

    def on_key_press(self, idx: int) -> None:
        # 按下就亮：不点亮的话「按了没反应」——界面和键盘上都看不出你按了哪个键
        self.pressed.add(idx)
        cb = getattr(self, "_bind_capture", None)
        if cb is not None:                  # 映射窗口正在等一颗实物键
            cancel = getattr(self, "_bind_capture_cancel", None)
            self._bind_capture = None
            self._bind_capture_cancel = None
            if idx == index_of_name("Esc"):      # 按 Esc 当取消，别把 Esc 绑上去
                if cancel:
                    cancel()
            else:
                cb(idx)
            return
        note = note_of_index(idx)
        if self.key_midi.get() and self.midi_out.is_open and note:
            pitch = notes.audible_pitch(note)      # 过低（27–39Hz）按八度折上来，否则听不见
            self.midi_out.note_on(pitch, 100)
            self.held[idx] = pitch                  # 松手要按同一个音高收，不能记原音高
        if self.follow is not None:
            res = self.follow.press(idx, time.monotonic())
            if res == "hit":
                self._flash(idx, (0, 220, 80), 0.3)
        if self.waterfall is not None and self.waterfall.alive:
            self.waterfall.on_key(note)

    def on_key_release(self, idx: int) -> None:
        self.pressed.discard(idx)
        note = self.held.pop(idx, 0)
        if not note or not self.midi_out.is_open:
            return
        if self.key_sustain.get():
            self.sustained.add(note)               # 延音开着：先不绝音，等关延音时再收
        else:
            self.midi_out.note_off(note)

    # ================= 虚拟 88 键钢琴 =================
    def on_piano_toggle(self) -> None:
        """显示/隐藏钢琴条；重新 pack 时用 before=状态栏，位置固定在键帽板下面。"""
        if self.show_piano.get():
            self.piano_box.pack(fill="x", before=self.status_bar)
        else:
            self.piano_box.pack_forget()

    def on_piano_click(self, pitch: int) -> None:
        """点钢琴键试听：能对上实物键位的就当成按了那颗键（键灯也亮），对不上就直接发声。"""
        idx = key_of_note(pitch)
        if idx:
            self.on_key_press(idx)
            self.after(320, lambda: self.on_key_release(idx))
        elif self.midi_out.is_open:
            pitch = notes.audible_pitch(pitch)
            self.midi_out.note_on(pitch, 100)
            self.after(320, lambda: self.midi_out.note_off(pitch))

    # ================= 效果：延音 / 揉音 =================
    def on_sustain_toggle(self) -> None:
        """延音开关：踩下等同 MIDI CC64=127，松开则 CC64=0 并把留住的音收掉。

        两手一起做：既发 CC64 让 DAW / 软音源那边也当成踏板事件录进去，
        又在本地把 note_off 延后，这样对不认 CC64 的音源（有些 GS 波表）也有效。
        """
        on = bool(self.key_sustain.get())
        if self.midi_out.is_open:
            self.midi_out.control_change(64, 127 if on else 0)
        if not on:
            still_down = set(self.held.values())
            for note in sorted(self.sustained):
                if note not in still_down and self.midi_out.is_open:
                    self.midi_out.note_off(note)
            self.sustained.clear()
        self._update_eff_label()

    def on_vibrato_toggle(self) -> None:
        """揉音开关：关掉时把弯音回正，不然音会一直偏高偏低。"""
        if not self.key_vibrato.get():
            self._bend_phase = 0.0
            if self.midi_out.is_open and self._bend_sent:
                self.midi_out.pitch_bend(0)
            self._bend_sent = 0
        self._update_eff_label()

    def _update_eff_label(self) -> None:
        parts = []
        if self.key_sustain.get():
            parts.append("延音开：松手不断音，关掉时一起收")
        if self.key_vibrato.get():
            parts.append(f"揉音开：{VIBRATO_HZ:g}Hz ±{VIBRATO_SEMITONE:g} 半音")
        self.lbl_eff.config(text=" · ".join(parts))

    def _effects_tick(self, now: float) -> None:
        """每帧推揉音：有音在响就让弯音轮按正弦摆，听起来就是颤音。"""
        if not (self.midi_out.is_open and self.key_vibrato.get()):
            return
        if not (self.pressed or self.sustained):     # 没音在响就回正，别把音永久拉偏
            if self._bend_sent:
                self.midi_out.pitch_bend(0)
                self._bend_sent = 0
                self._bend_phase = 0.0
            return
        self._bend_phase = (self._bend_phase + VIBRATO_HZ * (TICK_MS / 1000.0)) % 1.0
        semis = math.sin(2 * math.pi * self._bend_phase) * VIBRATO_SEMITONE
        val = int(8192 * semis / 2.0)                # 默认弯音范围是 ±2 个半音
        if val != self._bend_sent:
            self.midi_out.pitch_bend(val)
            self._bend_sent = val

    # ================= MIDI =================
    def refresh_midi(self, select_default: bool = False) -> None:
        ports = list_outputs()
        self._midi_ports = ports
        self.cmb_midi["values"] = ["不使用"] + [f"{i} · {n}" for i, n in ports]
        if select_default or not self.cmb_midi.get():
            best = pick_default_output()
            if best:
                idx, name = best
                self.cmb_midi.set(f"{idx} · {name}")
                self.midi_out.open(idx)
                self.lbl_midi.config(text="已启用：" + name[:34], foreground="#2A8")
                self.midi_out.program_change(24)   # 尼龙吉他，接近 Fingersonic 音色
            else:
                self.cmb_midi.set("不使用")
                self.lbl_midi.config(text="没有可用的输出端口", foreground="#888")
        self.update_status()

    def on_midi_select(self) -> None:
        text = self.cmb_midi.get()
        self._bend_sent = 0                     # 换音源：弯音从头算，别带着上个端口的值
        self._bend_phase = 0.0
        self.sustained.clear()
        if not text or text == "不使用":
            self.midi_out.close()
            self.lbl_midi.config(text="未启用", foreground="#888")
        else:
            dev_id = int(text.split("·")[0].strip())
            if self.midi_out.open(dev_id):
                self.lbl_midi.config(text="已启用：" + self.midi_out.name[:34], foreground="#2A8")
                self.midi_out.program_change(24)
            else:
                self.lbl_midi.config(text="打开失败", foreground="#B44")
        self.update_status()

    # ================= 跟弹 =================
    def pick_song(self) -> None:
        p = filedialog.askopenfilename(title="选一个 MIDI", filetypes=[("MIDI", "*.mid *.midi"), ("全部", "*.*")])
        if not p:
            return
        try:
            self.song = smf.load(p)
        except Exception as e:
            messagebox.showerror("读不了这个 MIDI", str(e))
            return
        self.lbl_song.config(text=f"{self.song.name} · {len(self.song.notes)} 音 · {self.song.length:.1f}s",
                             foreground="#CCC")

    def toggle_follow(self) -> None:
        if self.follow is not None:
            self.stop_follow()
            return
        if self.song is None:
            messagebox.showinfo("先选曲目", "点「选 MIDI 曲目」挑一个 .mid 文件。")
            return
        if not self.listener.is_listening:
            # 没在监听就别假装开始了：否则用户按键盘没有任何反应，还以为是程序坏了
            why = can_listen()[1] or "按键监听没启动（pynput 没装上？）"
            messagebox.showwarning("按键不会被识别", why + "\n\n授权后回来再点「开始跟弹」（不用重启程序）。")
            self.lbl_status.config(text=why)
            if self.btn_perm is not None and not self.btn_perm.winfo_ismapped():
                self.btn_perm.pack(side="left", padx=6)
                self._fit_width()               # 多一个按钮就撑宽窗口，别让它把右边的字挤掉
            return
        self.follow = FollowEngine(self.song.notes, lead=1.2, wait_mode=bool(self.follow_wait.get()))
        self.follow.start(time.monotonic())
        self.btn_follow.config(text="停止跟弹")
        self.lbl_status.config(text="跟弹中：左手=绿，右手=红，按对=白闪，弹错=黄闪")

    def stop_follow(self) -> None:
        self.follow = None
        self.btn_follow.config(text="开始跟弹")
        self._restore_user_all()
        self.lbl_status.config(text="跟弹已停止")

    def _restore_user_all(self) -> None:
        self._lit.clear()
        self._copy_user_to_device()
        self.device.flush()
        self.board.refresh()

    # ================= 瀑布流 =================
    waterfall = None

    def open_test(self) -> None:
        """打开按键测试窗口（逐颗点亮核对，不影响用户配色）。"""
        win = getattr(self, "_test_win", None)
        if win is not None and win.winfo_exists():
            win.lift()
            win.focus_force()
            return
        self._test_win = KeyTestWindow(self)

    # ================= 键位 ↔ 88 键 映射 =================
    def open_bindmap(self) -> None:
        """打开映射管理窗口（同一个窗口只开一个，重复点就提到前面）。"""
        win = getattr(self, "_bind_win", None)
        if win is not None and win.winfo_exists():
            win.lift()
            win.focus_force()
            return
        self._bind_win = BindMapWindow(self)

    def flash_key(self, idx: int, rgb: tuple[int, int, int], seconds: float = 0.6) -> None:
        """让某颗键（以及它在钢琴上对应的音）闪一下：映射窗口「互看」用。"""
        self._flash(idx, rgb, seconds)

    def on_bindings_changed(self) -> None:
        """关联表被改了：钢琴条按新表重画，键帽板也刷一遍，状态栏说一句。"""
        try:
            self.piano._redraw()
        except Exception:
            pass
        self.board.refresh()
        n = len(notes.bindings())
        self.lbl_status.config(text=f"关联表已更新：{n} 个音绑在实体键上（自动保存）")

    def start_bind_capture(self, on_key, on_cancel=None) -> None:
        """等下一次物理按键：按下哪颗键就把回调交出去（Esc 视作取消）。"""
        self._bind_capture = on_key
        self._bind_capture_cancel = on_cancel

    def cancel_bind_capture(self) -> None:
        self._bind_capture = None
        self._bind_capture_cancel = None

    def open_waterfall(self) -> None:
        if self.song is None:
            messagebox.showinfo("先选曲目", "瀑布流也要先选一个 .mid 曲目。")
            return
        if self.waterfall is not None and self.waterfall.alive:
            self.waterfall.focus()
            return
        self.waterfall = WaterfallWindow(self, self.song, self.device, self.user_table)

    # ================= 主循环 =================
    def _loop(self) -> None:
        now = time.monotonic()
        self._drain_events()
        # 用户去系统设置里勾了权限后，不用重启程序，自动开始监听
        if not self.listener.is_listening and now > self._perm_check_at:
            self._perm_check_at = now + 2.0
            if can_listen()[0]:
                self._try_listener()
        active: dict[int, tuple[int, int, int]] = {}
        follow_colors: dict[int, tuple[int, int, int]] = {}
        if self.follow is not None:
            self.follow.update(now)
            follow_colors = self.follow.colors(now)
            if self.follow.finished:
                self.stop_follow()
            else:
                cur, total = self.follow.progress(now)
                s = self.follow.stats
                tail = "" if self.listener.is_listening else " · ⚠ 未授权输入监控，按键不会被识别"
                self.lbl_status.config(
                    text=f"跟弹 {cur:.1f}/{total:.1f}s · 命中 {s.hits} · 错过 {s.misses} · 误按 {s.wrong}{tail}")
        for k in [k for k, (_, until) in self.flashes.items() if until <= now]:
            self.flashes.pop(k, None)
        for idx in self.pressed:                   # 按住的键亮白
            active.setdefault(idx, (255, 255, 255))
        # 跟弹色要压在「按住白」之上：否则按错的那颗一直是白的，看不出黄闪
        active.update(follow_colors)
        for k, (rgb, until) in self.flashes.items():
            active[k] = rgb
        self._apply_active(active)
        self.device.flush_dirty()
        self._effects_tick(now)
        self._loop_job = self.after(TICK_MS, self._loop)

    def _apply_active(self, active: dict[int, tuple[int, int, int]]) -> None:
        """把跟弹/闪烁的颜色盖到设备色表上，退出的键恢复成用户自己的颜色。"""
        changed = set(active) ^ set(self._lit) or any(active[k] != self._lit.get(k) for k in active)
        for k in self._lit:
            if k not in active:
                self.device.table.set_index(k, self.user_table.get_index(k))
        for k, rgb in active.items():
            self.device.table.set_index(k, rgb)
        self._lit = dict(active)
        if changed:
            self.board.refresh(active)
        # 88 键条跟键帽板用同一套颜色：白色高亮在白键上会自动变淡蓝（见 piano.py）
        if self.show_piano.get():
            pm: dict[int, tuple[int, int, int]] = {}
            for idx, rgb in active.items():
                pitch = note_of_index(idx)
                if pitch:
                    pm[pitch] = rgb
            self.piano.refresh(pm)

    def update_status(self) -> None:
        dev = self.device.port_name if self.device.is_open else "未连接"
        lis = "监听中" if self.listener.is_listening else "未监听"
        mid = self.midi_out.name if self.midi_out.is_open else "未启用"
        text = f"设备 {dev} · 按键 {lis} · MIDI {mid}"
        if self.lbl_status.cget("text").startswith("设备") or text != self._last_status:
            if self.follow is None:
                self.lbl_status.config(text=text)
        self._last_status = text

    # ================= 退出 =================
    def on_close(self) -> None:
        job = getattr(self, "_loop_job", None)
        if job:                                 # 先撤掉待跑的主循环，否则 destroy 后它会报 invalid command name
            try:
                self.after_cancel(job)
            except Exception:
                pass
            self._loop_job = None
        try:
            self._save_now()                    # 退出前把配色落盘
        except Exception:
            pass
        try:
            self.listener.stop()
            # 不再 clear_all()：关软件不等于把灯关掉，键盘保持你调好的样子
            self.device.close()
            if self._bend_sent:                 # 退出前把弯音回正、踏板抬起
                self.midi_out.pitch_bend(0)
                self.midi_out.control_change(64, 0)
            self.midi_out.all_notes_off()
            self.midi_out.close()
        except Exception:
            pass
        self.destroy()


def main() -> None:
    app = App()
    app.mainloop()





