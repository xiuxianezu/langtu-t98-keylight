"""跨平台按键捕获：pynput（Windows / macOS / Linux 同一套 API）。

macOS 需要在「系统设置 → 隐私与安全性 → 辅助功能 / 输入监控」里给终端或 Python 放行，
否则监听不到任何按键 —— 这一点在 README 里也写了。
"""

from __future__ import annotations

import sys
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

_SPECIAL_MAP = {
    "space": "Space", "enter": "Enter", "backspace": "Backspace", "tab": "Tab",
    "esc": "Esc", "shift": "Shift", "shift_r": "Shift",
    "ctrl": "Ctrl", "ctrl_r": "Ctrl", "alt": "Alt", "alt_r": "Alt",
    "alt_gr": "Alt", "cmd": "Win", "cmd_r": "Win",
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


def platform_hint() -> str:
    if sys.platform == "darwin":
        return "macOS 首次运行请在「系统设置 → 隐私与安全性 → 输入监控/辅助功能」里勾选终端或 Python"
    return ""

