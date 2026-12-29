"""单实例守卫。

为什么需要：键盘的厂商接口（usage 0xFF02）同一时刻只能被一个进程打开，
用户双击两次图标时第二个实例抢不到设备，界面上什么也看不到就退掉了，
看着就像"程序运行不起来"。这里改成：第二次启动不开新窗口，而是把已经
开着的那个窗口叫到最前面。

跨平台：
- Windows：命名互斥体 + FindWindow/SetForegroundWindow
- macOS / Linux：~/.keylight/instance.lock 文件锁（记 pid），
  macOS 上再用 osascript 把那个进程提到前面
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_LOCK_PREFIX = "Local\\KeylightT98-"
_win_mutex = None      # 必须留引用，句柄一关锁就没了
_posix_lock = None     # 同上，文件对象留着锁才有效


def _tag(title: str) -> str:
    """把窗口标题折算成一个跨进程稳定的短串（不能用内置 hash()，它每次进程都变）。"""
    import zlib

    return f"{zlib.crc32(title.encode('utf-8')) & 0xFFFFFFFF:08x}"


def _home() -> Path:
    base = os.environ.get("KEYLIGHT_HOME")
    return Path(base) if base else Path.home() / ".keylight"


# ---------------- Windows ----------------
def _acquire_win(title: str) -> bool:
    import ctypes
    from ctypes import wintypes

    global _win_mutex
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    _win_mutex = k32.CreateMutexW(None, False, _LOCK_PREFIX + _tag(title))
    if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS：已经有一个在跑
        _focus_win(title)
        return False
    return True


def _focus_win(title: str) -> None:
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.FindWindowW.restype = wintypes.HWND
    u32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
    hwnd = u32.FindWindowW(None, title)
    if not hwnd:
        return
    u32.ShowWindow(hwnd, 9)                 # SW_RESTORE：最小化了也拉回来
    u32.SetForegroundWindow(hwnd)


# ---------------- macOS / Linux ----------------
def _acquire_posix(title: str) -> bool:
    import fcntl

    global _posix_lock
    d = _home()
    d.mkdir(parents=True, exist_ok=True)
    f = open(d / f"instance-{_tag(title)}.lock", "a+", encoding="utf-8")
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.seek(0)
        pid = f.read().strip()
        f.close()
        _focus_mac(pid)
        return False
    f.seek(0)
    f.truncate()
    f.write(str(os.getpid()))
    f.flush()
    _posix_lock = f
    return True


def _focus_mac(pid: str) -> None:
    """macOS 上把已有窗口提到前面；其它平台没有简便办法，就安静退出。"""
    if sys.platform != "darwin" or not pid.isdigit():
        return
    import subprocess
    try:
        subprocess.run(
            ["osascript", "-e",
             f'tell application "System Events" to set frontmost of '
             f'(first process whose unix id is {pid}) to true'],
            check=False, timeout=3,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def acquire(title: str) -> bool:
    """True = 我是第一个实例，可以开窗口；False = 已经有实例，已把它叫到前面。"""
    if sys.platform == "win32":
        return _acquire_win(title)
    return _acquire_posix(title)
