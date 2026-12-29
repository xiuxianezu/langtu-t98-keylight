"""「键位 ↔ 88 键」映射管理窗口：把实体键盘上的键和虚拟钢琴上的音对起来。

三件事：
1. **互看**：左表是 88 个音（A0–C8），右表是 98 颗实体键位；点任一边的一行，
   键帽板和钢琴条上对应的一颗同时闪一下（青色），一眼就知道「这个音在哪颗键上」。
2. **互改**：左选音 + 右选键 → 点「关联」就把这个音绑到这颗键；原来占着这颗键的音
   自动让位（一对一，不会两颗键抢一个音）。也可以「按实物键绑定」——按一下真键盘就绑上。
3. **互锁**：锁上的音键对，两边都改不了、也不会被别的音抢占（防手滑）。
4. **搬表**：导出 / 导入 JSON，换机器或者备份同一套关联表时用。

改完立刻生效并写进 ~/.keylight/bindings.json，下次启动照旧。
"""

from __future__ import annotations

import datetime
import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import notes, store
from ..layout import load_layout

BG = "#151517"
CYAN = (0, 220, 255)
LOCK_MARK = "🔒"
LOW_NOTE = 21          # A0
HIGH_NOTE = 108        # C8

FILTERS = ("全部", "已关联", "未关联", "已锁定")


class BindMapWindow(tk.Toplevel):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.title("映射设置 · 键位 ↔ 88 键钢琴")
        self.configure(bg=BG)
        self.app = app
        self._guard = False        # 左右表互相选中时的递归保护

        # 右表只用实物键盘上真有的键（layout.json 那 98 颗）：
        # KEY_NAMES 里还有 ScrollLock / PrintScreen / End 这三颗，T98 上没有，列出来会让用户误以为能绑
        self._keys: list[int] = []
        caps = [c for c in load_layout() if c.index]
        for cap in sorted(caps, key=lambda c: (round(c.y / 10), c.x)):
            if cap.index not in self._keys:
                self._keys.append(cap.index)

        self._build()
        self.refresh()

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.update_idletasks()
        w = min(max(760, self.winfo_reqwidth() + 40), self.winfo_screenwidth() - 40)
        h = min(max(440, self.winfo_reqheight() + 30), self.winfo_screenheight() - 80)
        self.geometry(f"{w}x{h}")
        # 最小宽度不能小于工具条的请求宽度，否则「导出/导入」会被窗口边缘切掉
        self.minsize(min(max(700, self.winfo_reqwidth()), self.winfo_screenwidth() - 40), 380)

    # ================= 搭界面 =================
    def _build(self) -> None:
        head = ttk.Frame(self, padding=(10, 8, 10, 2))
        head.pack(fill="x")
        ttk.Label(
            head,
            text="一个音只绑一颗键，一颗键只绑一个音；点一行两边同时闪，锁上后两边都改不了。",
            foreground="#9A9AA2",
        ).pack(anchor="w")

        bar1 = ttk.Frame(self, padding=(10, 4, 10, 2))
        bar1.pack(fill="x")
        ttk.Label(bar1, text="筛选").pack(side="left")
        self.var_filter = tk.StringVar(value=FILTERS[0])
        cmb = ttk.Combobox(bar1, width=8, state="readonly", values=list(FILTERS),
                           textvariable=self.var_filter)
        cmb.pack(side="left", padx=(4, 10))
        cmb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Label(bar1, text="搜索").pack(side="left")
        self.var_q = tk.StringVar(value="")
        ent = ttk.Entry(bar1, width=16, textvariable=self.var_q)
        ent.pack(side="left", padx=(4, 10))
        ent.bind("<KeyRelease>", lambda _e: self.refresh())
        self.btn_arm = ttk.Button(bar1, text="按实物键绑定", width=14, command=self.arm_capture)
        self.btn_arm.pack(side="left")
        ttk.Button(bar1, text="恢复默认", width=9, command=self.reset).pack(side="left", padx=6)
        # 出厂表只有 35 个白键音，字母区大半点下去不响；这个按钮一键把 98 颗键全铺上音
        ttk.Button(bar1, text="全部铺满", width=9, command=self.spread).pack(side="left")


        bar2 = ttk.Frame(self, padding=(10, 2, 10, 4))
        bar2.pack(fill="x")
        ttk.Button(bar2, text="关联（左音 → 右键）", width=18,
                   command=self.bind_selected).pack(side="left")
        ttk.Button(bar2, text="解除关联", width=10, command=self.unbind_selected).pack(side="left", padx=6)
        self.btn_lock = ttk.Button(bar2, text="锁定 / 解锁", width=12, command=self.toggle_lock)
        self.btn_lock.pack(side="left")
        ttk.Button(bar2, text="全部锁定", width=9, command=lambda: self.lock_all(True)).pack(side="left", padx=6)
        ttk.Button(bar2, text="全部解锁", width=9, command=lambda: self.lock_all(False)).pack(side="left")


        pane = ttk.PanedWindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=10, pady=(2, 4))

        # 左：88 个音
        lf = ttk.LabelFrame(pane, text="88 键钢琴（音高）")
        pane.add(lf, weight=3)
        self.tree_note = ttk.Treeview(
            lf, columns=("note", "pitch", "key", "lock"), show="headings", selectmode="browse")
        for col, txt, w, anchor in (("note", "音名", 70, "w"), ("pitch", "音高", 56, "center"),
                                    ("key", "对应键位", 130, "w"), ("lock", "锁", 40, "center")):
            self.tree_note.heading(col, text=txt)
            self.tree_note.column(col, width=w, anchor=anchor, stretch=(col == "key"))
        sb1 = ttk.Scrollbar(lf, orient="vertical", command=self.tree_note.yview)
        self.tree_note.configure(yscrollcommand=sb1.set)
        self.tree_note.pack(side="left", fill="both", expand=True)
        sb1.pack(side="right", fill="y")
        self.tree_note.tag_configure("locked", foreground="#D8C05A")
        self.tree_note.tag_configure("free", foreground="#7A7A82")
        self.tree_note.bind("<<TreeviewSelect>>", self._on_note_select)

        # 右：实体键位
        rf = ttk.LabelFrame(pane, text="实体键盘（键位）")
        pane.add(rf, weight=2)
        self.tree_key = ttk.Treeview(
            rf, columns=("key", "note", "lock"), show="headings", selectmode="browse")
        for col, txt, w, anchor in (("key", "键位", 120, "w"), ("note", "对应音", 80, "w"),
                                    ("lock", "锁", 40, "center")):
            self.tree_key.heading(col, text=txt)
            self.tree_key.column(col, width=w, anchor=anchor, stretch=(col == "key"))
        sb2 = ttk.Scrollbar(rf, orient="vertical", command=self.tree_key.yview)
        self.tree_key.configure(yscrollcommand=sb2.set)
        self.tree_key.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")
        self.tree_key.tag_configure("locked", foreground="#D8C05A")
        self.tree_key.tag_configure("free", foreground="#7A7A82")
        self.tree_key.bind("<<TreeviewSelect>>", self._on_key_select)

        foot = ttk.Frame(self, padding=(10, 0, 10, 8))
        foot.pack(fill="x")
        # 搬表用的两个按钮放底部提示行右侧：上面两行工具条已经排得很满，放这里不挤
        ttk.Button(foot, text="导入 JSON…", width=11, command=self.import_file).pack(side="right")
        ttk.Button(foot, text="导出 JSON…", width=11, command=self.export_file).pack(side="right", padx=6)
        self.lbl_msg = ttk.Label(foot, text="选一个音、再选一颗键，点「关联」即可。", foreground="#9A9AA2")
        self.lbl_msg.pack(side="left", fill="x", expand=True)

    # ================= 表格刷新 =================
    def _iid_note(self, pitch: int) -> str:
        return f"n{pitch}"

    def _iid_key(self, idx: int) -> str:
        return f"k{idx}"

    def _match(self, text: str) -> bool:
        q = self.var_q.get().strip().lower()
        return not q or q in text.lower()

    def refresh(self) -> None:
        """重建两张表（保留当前选中项），锁和颜色一起刷。"""
        sel_note = self.selected_note()
        sel_key = self.selected_key()
        mode = self.var_filter.get()

        self.tree_note.delete(*self.tree_note.get_children())
        for pitch in range(LOW_NOTE, HIGH_NOTE + 1):
            name = notes.note_name(pitch)
            idx = notes.key_of_note(pitch)
            keytxt = notes.key_name_of_index(idx) if idx else "—"
            locked = notes.is_locked(pitch)
            if mode == "已关联" and not idx:
                continue
            if mode == "未关联" and idx:
                continue
            if mode == "已锁定" and not locked:
                continue
            if not self._match(f"{name} {pitch} {keytxt}"):
                continue
            tags = ("locked",) if locked else (() if idx else ("free",))
            self.tree_note.insert("", "end", iid=self._iid_note(pitch), tags=tags, values=(
                name, pitch, keytxt, LOCK_MARK if locked else ""))

        self.tree_key.delete(*self.tree_key.get_children())
        for idx in self._keys:
            label = notes.key_name_of_index(idx)
            if not label:
                continue
            pitch = notes.note_of_index(idx)
            nametxt = notes.note_name(pitch) if pitch else "—"
            locked = bool(pitch) and notes.is_locked(pitch)
            if mode == "已关联" and not pitch:
                continue
            if mode == "未关联" and pitch:
                continue
            if mode == "已锁定" and not locked:
                continue
            if not self._match(f"{label} {idx} {nametxt}"):
                continue
            tags = ("locked",) if locked else (() if pitch else ("free",))
            self.tree_key.insert("", "end", iid=self._iid_key(idx), tags=tags, values=(
                label, nametxt, LOCK_MARK if locked else ""))

        # 选中项尽量还原（筛选后不存在就放弃）
        if sel_note and self.tree_note.exists(self._iid_note(sel_note)):
            self.tree_note.selection_set(self._iid_note(sel_note))
        if sel_key and self.tree_key.exists(self._iid_key(sel_key)):
            self.tree_key.selection_set(self._iid_key(sel_key))
        self._update_buttons()

    def _update_buttons(self) -> None:
        pitch = self.selected_note()
        if pitch:
            locked = notes.is_locked(pitch)
            self.btn_lock.config(text="解锁" if locked else "锁定")
        else:
            self.btn_lock.config(text="锁定 / 解锁")

    # ================= 选中 & 互相提醒 =================
    def selected_note(self) -> int:
        sel = self.tree_note.selection()
        return int(sel[0][1:]) if sel else 0

    def selected_key(self) -> int:
        sel = self.tree_key.selection()
        return int(sel[0][1:]) if sel else 0

    def _flash(self, idx: int, pitch: int) -> None:
        """两边一起闪：键帽板那颗键 + 钢琴那颗音（用主窗的闪烁通道，不动物理键盘灯）。"""
        if idx:
            self.app.flash_key(idx, CYAN, 1.2)
        text = ""
        if pitch:
            text = f"{notes.note_name(pitch)}"
        if idx:
            text += f" ↔ {notes.key_name_of_index(idx)}" if text else notes.key_name_of_index(idx)
        self.lbl_msg.config(text=text or "这个音还没绑键")

    def _sync_select(self, tree: ttk.Treeview, iid: str) -> None:
        """让另一张表跟着选中同一对——已经选中的就不再设，否则两张表会互相触发死循环。"""
        if not tree.exists(iid) or tree.selection() == (iid,):
            return
        self._guard = True
        tree.selection_set(iid)
        tree.see(iid)
        self.after_idle(self._release_guard)

    def _release_guard(self) -> None:
        self._guard = False

    def _on_note_select(self, _event=None) -> None:
        if self._guard:
            return
        pitch = self.selected_note()
        if not pitch:
            return
        idx = notes.key_of_note(pitch)
        self._flash(idx, pitch)
        if idx:
            self._sync_select(self.tree_key, self._iid_key(idx))
        self._update_buttons()

    def _on_key_select(self, _event=None) -> None:
        if self._guard:
            return
        idx = self.selected_key()
        if not idx:
            return
        pitch = notes.note_of_index(idx)
        self._flash(idx, pitch)
        if pitch:
            self._sync_select(self.tree_note, self._iid_note(pitch))
        self._update_buttons()

    # ================= 改表 =================
    def _save(self) -> None:
        if not store.save_bindings(notes.export_saved()):
            self.lbl_msg.config(text="关联表写不进 ~/.keylight/bindings.json（这次改动只在本次运行有效）")
        self.app.on_bindings_changed()

    def bind_selected(self) -> None:
        pitch, idx = self.selected_note(), self.selected_key()
        if not pitch:
            self.lbl_msg.config(text="先在左边（钢琴）选一个音")
            return
        if not idx:
            self.lbl_msg.config(text="再在右边（实体键盘）选一颗键；或者用「按实物键绑定」")
            return
        ok, msg = notes.set_binding(pitch, idx)
        self.lbl_msg.config(text=msg)
        if ok:
            self._save()
            self.refresh()

    def unbind_selected(self) -> None:
        pitch = self.selected_note()
        if not pitch:
            self.lbl_msg.config(text="先在左边选一个音")
            return
        ok, msg = notes.clear_binding(pitch)
        self.lbl_msg.config(text=msg)
        if ok:
            self._save()
            self.refresh()

    def toggle_lock(self) -> None:
        pitch = self.selected_note()
        if not pitch:
            self.lbl_msg.config(text="先在左边选一个音")
            return
        ok, msg = notes.set_lock(pitch, not notes.is_locked(pitch))
        self.lbl_msg.config(text=msg)
        if ok:
            self._save()
            self.refresh()

    def lock_all(self, on: bool) -> None:
        n = notes.lock_all(on)
        self.lbl_msg.config(text=f"已锁定 {n} 个音键对" if on else "已全部解锁")
        self._save()
        self.refresh()

    def reset(self) -> None:
        if not messagebox.askokcancel("恢复默认", "恢复出厂关联表（35 个音）并清掉所有锁定？"):
            return
        n = notes.reset_bindings()
        self.lbl_msg.config(text=f"已恢复默认关联表（{n} 个音）")
        self._save()
        self.refresh()

    def spread(self) -> None:
        """一键铺满：98 颗键全都有音（从下往上、从左往右依次升高）。

        出厂表只有白键 35 个音，Q W E R T / A S D F 这些键按下去只亮不响，
        用户会以为按键坏了。铺满之后每颗键都发声，规律也直观。
        """
        if not messagebox.askokcancel(
                "全部铺满",
                "把 98 颗键全部重新配成半音阶（从最低一行往上一行一行升，行内从左往右升）。\n\n"
                "• 现在的手工关联会被覆盖；想留着就先「导出 JSON」备份。\n"
                "• 铺满后每颗键都会发声，个别高音超出 88 键钢琴条显示范围属正常。\n\n继续吗？"):
            return
        n, top = notes.spread_all()
        self.lbl_msg.config(text=f"已铺满：{n} 颗键都有音，最高到 {notes.note_name(top)}")
        self._save()
        self.refresh()
        self.app.on_bindings_changed()

    # ---------- 导出 / 导入（换机器搬表用） ----------
    def _suggest_path(self) -> str:
        d = os.path.expanduser("~/.keylight")
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, f"bindings-{datetime.date.today():%Y%m%d}.json")

    def export_file(self) -> None:
        """把当前关联表 + 锁存成一个 JSON 文件（人也能看懂：每个音叫 C4 ↔ K）。"""
        path = filedialog.asksaveasfilename(
            parent=self, title="导出关联表",
            initialdir=os.path.dirname(self._suggest_path()),
            initialfile=os.path.basename(self._suggest_path()),
            defaultextension=".json", filetypes=[("JSON 文件", "*.json"), ("全部文件", "*.*")])
        if not path:
            return
        self.lbl_msg.config(text=self.dump(path))

    def dump(self, path: str) -> str:
        """写文件本身（不弹对话框，方便脚本和自检直接调）。返回给人看的结果。"""
        data = notes.export_saved()
        data["app"] = "langtu-t98-keylight"
        data["kind"] = "bindings"
        data["version"] = 1
        # notes 只是给人看的对照，导入时不会用它（以 map 为准）
        data["notes"] = {str(n): f"{notes.note_name(n)} ↔ {notes.key_name_of_index(i)}"
                         for n, i in sorted(notes.bindings().items())}
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            return f"导出失败：{e}"
        return f"已导出 {len(data['map'])} 个音键对、{len(data['locked'])} 个锁 → {os.path.basename(path)}"

    def import_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self, title="导入关联表",
            initialdir=os.path.dirname(self._suggest_path()),
            filetypes=[("JSON 文件", "*.json"), ("全部文件", "*.*")])
        if not path:
            return
        if not messagebox.askokcancel("导入关联表", "导入会覆盖当前关联表和锁定状态，继续？"):
            return
        _ok, msg = self.load(path)
        self.lbl_msg.config(text=msg)

    def load(self, path: str) -> tuple[bool, str]:
        """读文件并应用（不弹对话框）。返回 (是否成功, 说明)。"""
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            return False, f"读不了这个文件：{e}"
        if not isinstance(data, dict) or not isinstance(data.get("map"), dict):
            return False, "这不是关联表 JSON（里面要有 map 字段）"
        n = notes.apply_saved(data)
        if not store.save_bindings(notes.export_saved()):
            self.lbl_msg.config(text="导入成功，但写不进 ~/.keylight/bindings.json（只在本次运行有效）")
        self.app.on_bindings_changed()
        self.refresh()
        return True, (f"已导入 {n} 个音键对、{len(notes.locked_notes())} 个锁"
                      f" ← {os.path.basename(path)}")

    # ---------- 按实物键绑定 ----------
    def arm_capture(self) -> None:
        """等下按真键盘那颗键，就把它绑到左边选中的音上（不用在下拉/表格里找键名）。"""
        pitch = self.selected_note()
        if not pitch:
            self.lbl_msg.config(text="先在左边选一个音，再点「按实物键绑定」")
            return
        if notes.is_locked(pitch):
            self.lbl_msg.config(text=f"{notes.note_name(pitch)} 已锁定，先解锁")
            return
        self._capture_pitch = pitch
        self.btn_arm.config(text="请按键盘…", state="disabled")
        self.lbl_msg.config(text=f"现在按一下键盘上要把 {notes.note_name(pitch)} 绑到的那颗键（Esc 取消）")
        self.app.start_bind_capture(self.on_capture, self.on_capture_cancel)

    def on_capture(self, idx: int) -> None:
        self.btn_arm.config(text="按实物键绑定", state="normal")
        pitch = getattr(self, "_capture_pitch", 0)
        if not pitch or not idx:
            return
        ok, msg = notes.set_binding(pitch, idx)
        self.lbl_msg.config(text=msg)
        if ok:
            self._save()
            self.refresh()
            iid = self._iid_key(idx)
            if self.tree_key.exists(iid):
                self.tree_key.selection_set(iid)
                self.tree_key.see(iid)

    def on_capture_cancel(self) -> None:
        self.btn_arm.config(text="按实物键绑定", state="normal")
        self.lbl_msg.config(text="已取消绑定")

    # ================= 关窗 =================
    def on_close(self) -> None:
        self.app.cancel_bind_capture()
        self.destroy()
