"""跨平台按键捕获：pynput（Windows / macOS / Linux 同一套 API）。

macOS 需要在「系统设置 → 隐私与安全性 → 辅助功能 / 输入监控」里给终端或 Python 放行，
否则监听不到任何按键 —— 这一点在 README 里也写了。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

try:
    from pynput import keyboard as _kb
except Exception:  # pragma: no cover
    _kb = None

# 符号键（含 Shift 后的样子）→ 键名
_CHAR_MAP = {
    "`": "`~", "~": "`~",
    "-": "-_", "_": "-_",
    "=": "=+", "+": "=+",
    "[": "[{", "{": "[{",
    "]": "]}", "}": "]}",
    "\\": "\\|", "|": "\\|",
    ";": ";:", ":": ";:",
    "'": "'\"", '"': "'\"",
    ",": ",<", "<": ",<",
    ".": ".>", ">": ".>",
    "/": "/?", "?": "/?",
    "!": "1!", "@": "2@", "#": "3#", "$": "4$", "%": "5%",
    "^": "6^", "&": "7&", "*": "8*", "(": "9(", ")": "0)",
}

# 数字小键盘：pynput 的 Key 枚举里根本没有 numpad 键（macOS 版连 num_lock 都没有），
# 而且 NumLock 打开时系统把它当普通字符 '7' 送上来 —— 只按字符认就会跑到顶排数字上。
# 所以小键盘一律先按「虚拟键码」认：认到就用小键盘那颗键的名字。
# 两台系统的键码完全不同（macOS 的 0x41 是小键盘小数点，Windows 的 0x41 却是字母 A），必须分开。
_NUMPAD_VK_DARWIN = {
    0x52: "0", 0x53: "1", 0x54: "2", 0x55: "3", 0x56: "4",
    0x57: "5", 0x58: "6", 0x59: "7", 0x5B: "8", 0x5C: "9",
    0x41: ".", 0x43: "*", 0x45: "+", 0x4B: "/", 0x4E: "-",
    0x47: "num", 0x4C: "enter",
}
_NUMPAD_VK_WIN32 = {
    0x60: "0", 0x61: "1", 0x62: "2", 0x63: "3", 0x64: "4",
    0x65: "5", 0x66: "6", 0x67: "7", 0x68: "8", 0x69: "9",
    0x6A: "*", 0x6B: "+", 0x6C: ".", 0x6D: "-", 0x6E: ".", 0x6F: "/",
    0x90: "num",
}
_NUMPAD_VK = (_NUMPAD_VK_DARWIN if sys.platform == "darwin"
              else _NUMPAD_VK_WIN32 if sys.platform == "win32" else {})

_SPECIAL_MAP = {
    "space": "Space", "enter": "Enter", "backspace": "Backspace", "tab": "Tab",
    "esc": "Esc", "shift": "Shift", "shift_r": "RShift",      # 左右 Shift 是两颗键，不能折叠
    "ctrl": "Ctrl", "ctrl_r": "Ctrl2", "alt": "Alt", "alt_r": "Alt2",
    "alt_gr": "Alt2", "cmd": "Win", "cmd_r": "Win",
    "caps_lock": "CapsLock", "delete": "Del", "insert": "Insert",
    "page_up": "PgUp", "page_down": "PgDn", "end": "End",
    "up": "↑", "down": "↓", "left": "←", "right": "→",
    "num_lock": "num", "pause": "Pause", "scroll_lock": "ScrollLock",
    "print_screen": "PrintScreen", "menu": "Fn",
}


def canonical(key) -> str:
    """pynput 的按键对象 → 键位表里的键名；认不出来返回空串。"""
    if _kb is None:
        return ""
    if isinstance(key, _kb.Key):
        nm = str(key).replace("Key.", "")
        if nm in _SPECIAL_MAP:
            return _SPECIAL_MAP[nm]
        if nm.startswith("f") and nm[1:].isdigit() and 1 <= int(nm[1:]) <= 12:
            return nm.upper()
        return ""
    # 小键盘先按虚拟键码认（优先级高于字符：NumLock 开着时它也会带一个数字字符）
    vk = getattr(key, "vk", None)
    if vk is not None:
        np = _NUMPAD_VK.get(vk)
        if np is not None:
            return np
    ch = getattr(key, "char", None)
    if not ch:
        return ""
    if ch.isalpha():
        return ch.upper()
    if ch.isdigit():
        return {"1": "1!", "2": "2@", "3": "3#", "4": "4$", "5": "5%",
                "6": "6^", "7": "7&", "8": "8*", "9": "9(", "0": "0)"}[ch]
    return _CHAR_MAP.get(ch, "")


class KeyListener:
    """全局按键监听。回调里只做轻量动作（点灯 / 发 MIDI），重活丢给队列。"""

    def __init__(self, on_press: Callable[[str], None], on_release: Callable[[str], None]) -> None:
        self._on_press = on_press
        self._on_release = on_release
        self._listener = None

    @property
    def available(self) -> bool:
        return _kb is not None

    @property
    def is_listening(self) -> bool:
        return self._listener is not None

    def start(self) -> bool:
        if _kb is None:
            return False
        if self._listener is not None:
            return True
        try:
            self._listener = _kb.Listener(on_press=self._press, on_release=self._release)
            self._listener.daemon = True
            self._listener.start()
            return True
        except Exception:
            self._listener = None
            return False

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

    # ---- 内部 ----
    def _press(self, key) -> None:
        nm = canonical(key)
        if nm:
            try:
                self._on_press(nm)
            except Exception:
                pass

    def _release(self, key) -> None:
        nm = canonical(key)
        if nm:
            try:
                self._on_release(nm)
            except Exception:
                pass


def can_listen() -> "tuple[bool, str]":
    """macOS 上先问系统给没给「输入监控」权限。

    实测：没权限时 pynput 一建 CGEventTap，进程会被系统 SIGTRAP 直接杀掉（连异常都抓不到），
    所以必须先 CGPreflightListenEventAccess() 预检，没权限就别去启动监听。
    """
    if sys.platform != "darwin":
        return True, ""
    try:
        import ctypes
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGPreflightListenEventAccess.restype = ctypes.c_bool
        if bool(cg.CGPreflightListenEventAccess()):
            return True, ""
    except Exception:
        return True, ""          # 拿不到就按有权限处理，交给 pynput 自己报错
    return False, ("macOS 没给「输入监控」权限：系统设置 → 隐私与安全性 → 输入监控，"
                   "勾选运行本程序的终端（或 Python），再回到本程序即可")


def request_listen_access() -> bool:
    """向系统正式申请一次「输入监控」。

    为什么必须申请：只做预检的话，系统设置 → 输入监控 的列表里根本找不到本程序，
    用户点「授权输入监控」过去也无可勾项（实测 macOS 26）。CGRequestListenEventAccess()
    会弹一次系统授权框并把本程序登记进列表；用户勾上后，程序每 2 秒自动复检、不必重启。
    返回 False 表示还没授权（用户点了拒绝，或对话框被关掉）。
    """
    if sys.platform != "darwin":
        return True
    try:
        import ctypes
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGRequestListenEventAccess.restype = ctypes.c_bool
        return bool(cg.CGRequestListenEventAccess())
    except Exception:
        return False


def open_permission_settings() -> None:
    """打开 macOS「输入监控」设置页（非 macOS 什么也不做）。"""
    if sys.platform != "darwin":
        return
    import subprocess
    subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent"])


def platform_hint() -> str:
    if sys.platform == "darwin":
        return "macOS 首次运行请在「系统设置 → 隐私与安全性 → 输入监控/辅助功能」里勾选终端或 Python"
    return ""



def keyworker_cmd() -> list[str]:
    """按键子进程的启动命令。

    源码运行：`python -m keylight.keyworker`
    打包运行：`狼途T98键灯.exe --keyworker`（冻结后 sys.executable 就是 exe，
             不能再靠 -m，否则会被当成命令行参数进 cli 分支）
    """
    if getattr(sys, "frozen", False):
        return [sys.executable, "--keyworker"]
    return [sys.executable, "-m", "keylight.keyworker"]


class SubprocessKeyListener:
    """把 pynput 放到子进程里跑（原因见 keylight/keyworker.py 顶部说明）。

    父子之间只走 stdout 的 JSON 行；子进程崩了主程序只会显示"未监听"，不会连界面一起消失。
    """

    def __init__(self, on_press: Callable[[str], None], on_release: Callable[[str], None]) -> None:
        self.on_press = on_press
        self.on_release = on_release
        self._proc = None
        self._thread = None
        self._ready = False
        self._error = ""

    @property
    def available(self) -> bool:
        return _kb is not None

    @property
    def error(self) -> str:
        return self._error

    @property
    def is_listening(self) -> bool:
        return self._ready and self._proc is not None and self._proc.poll() is None

    def start(self) -> bool:
        import os
        import subprocess
        import threading

        if self._proc is not None and self._proc.poll() is None:
            return True
        root = str(Path(__file__).resolve().parents[1])        # python/ 目录，保证子进程能 import keylight
        env = dict(os.environ)
        env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["PYTHONUNBUFFERED"] = "1"
        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = 0x08000000              # CREATE_NO_WINDOW：不要弹黑框
        # 打包成 exe 后 sys.executable 是那个 exe（带 -m 启动会进命令行分支），
        # 所以冻结环境改用 "--keyworker" 走同一个 exe 的内部子命令；源码环境仍走 -m。
        cmd = keyworker_cmd()
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,          # 留着这个管道：父进程一死它就 EOF，worker 据此自杀
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=env, text=True, encoding="utf-8", errors="replace", **kwargs,
            )
        except Exception as exc:                              # pragma: no cover
            self._error = f"按键子进程启动失败：{exc}"
            return False
        self._thread = threading.Thread(target=self._pump, args=(self._proc,), daemon=True)
        self._thread.start()
        return True

    def _pump(self, proc) -> None:
        import json

        if proc.stdout is None:
            return
        for line in proc.stdout:
            line = line.strip()
            if not line.startswith("["):
                continue
            try:
                msg = json.loads(line)
            except Exception:
                continue
            kind = msg[0] if msg else ""
            if kind == "ready":
                self._ready = True
            elif kind == "press" and len(msg) > 1:
                self.on_press(msg[1])
            elif kind == "release" and len(msg) > 1:
                self.on_release(msg[1])
            elif kind == "error":
                self._error = msg[1] if len(msg) > 1 else "按键监听失败"
        self._ready = False

    def stop(self) -> None:
        self._ready = False
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:                                # pragma: no cover
                pass
