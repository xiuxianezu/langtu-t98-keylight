"""设备层：狼途 T98 RGB（2.4G 8FFF / 有线 A047，灯光通道都是 MI_00）。

只用 hidapi 这一层抽象，Windows / macOS / Linux 共用同一份代码：
    pip install hidapi          # 内置各平台动态库，纯 ctypes，不用编译器
需要别的 HID 后端时，把实现了 enumerate()/device() 的模块传给 T98Device 即可。
"""

from __future__ import annotations

import threading
import time

from . import protocol as P
from .colortable import ColorTable

try:  # 允许在没有装 hidapi 的环境里只跑纯逻辑测试
    import hid as _hid
except Exception:  # pragma: no cover
    _hid = None


def enumerate_light_ifaces(hid_module=None) -> list[dict]:
    """列出所有狼途键盘的灯光接口（每台键盘一条）。"""
    mod = hid_module or _hid
    if mod is None:
        return []
    out = []
    for d in mod.enumerate(0, 0):
        if d.get("vendor_id") != P.VID:
            continue
        if d.get("product_id") not in P.PIDS:
            continue
        if not is_light_iface(d):
            continue
        out.append(d)
    # 有线优先
    out.sort(key=lambda d: 0 if d.get("product_id") == P.PID_WIRED else 1)
    return out


def is_light_iface(d: dict) -> bool:
    """灯光接口判定：Windows 是 interface 0 + usage FF02，macOS 的 interface_number 常常是 -1。"""
    if d.get("usage_page") == 0xFF02:
        return True
    path = bytes(d.get("path", b"")).decode("utf-8", "ignore").lower()
    if "mi_00" in path:
        return True
    return d.get("interface_number", -1) == 0


def pid_label(pid: int) -> str:
    return {P.PID_WIRED: "有线 USB", P.PID_24G: "2.4G 接收器"}.get(pid, f"PID {pid:04X}")


class DeviceError(RuntimeError):
    pass


class T98Device:
    """一台 T98 的灯光句柄。所有写操作串行化（GUI 线程 + 按键线程都会用）。"""

    def __init__(self, hid_module=None, path: str | bytes | None = None) -> None:
        self._mod = hid_module or _hid
        self._dev = None
        self._lock = threading.RLock()
        self.path = path
        self.pid = 0
        self.table = ColorTable()
        self.brightness = 100
        self.last_error = ""

    # ---------- 连接 ----------
    @property
    def is_open(self) -> bool:
        return self._dev is not None

    @property
    def port_name(self) -> str:
        return pid_label(self.pid) if self.is_open else "未连接"

    def open(self) -> bool:
        if self._mod is None:
            self.last_error = "没装 hidapi，先 pip install hidapi"
            return False
        with self._lock:
            if self.is_open:
                return True
            cands = enumerate_light_ifaces(self._mod)
            if self.path:
                cands = [d for d in cands if d.get("path") == self.path]
            for d in cands:
                try:
                    dev = self._mod.device()
                    dev.open_path(d["path"])
                    dev.set_nonblocking(1)
                    self._dev = dev
                    self.pid = d.get("product_id", 0)
                    self.path = d.get("path")
                    self.last_error = ""
                    self.enter_custom()
                    return True
                except Exception as e:  # 设备被官方驱动独占时会走到这里
                    self.last_error = f"打开失败：{e}"
                    self._dev = None
            if not self.last_error:
                self.last_error = "没找到 T98（检查线有没有插好 / 官方驱动是否退出）"
            return False

    def close(self) -> None:
        with self._lock:
            if self._dev is not None:
                try:
                    self._dev.close()
                except Exception:
                    pass
                self._dev = None

    # ---------- 底层发送 ----------
    def send(self, cmd: int, payload: bytes = b"") -> int:
        """发一帧，返回写入字节数；没连接直接返回 0（不抛异常，跟弹时掉线也不崩）。"""
        with self._lock:
            if self._dev is None:
                return 0
            try:
                return self._dev.write(P.frame(cmd, payload))
            except Exception as e:
                self.last_error = f"写入失败：{e}"
                return 0

    def drain(self) -> None:
        """把回包读空，避免上行缓冲堆积。"""
        with self._lock:
            if self._dev is None:
                return
            try:
                for _ in range(64):
                    if not self._dev.read(64):
                        break
            except Exception:
                pass

    # ---------- 高位操作 ----------
    def enter_custom(self) -> None:
        """握手 + 切到自定义（逐键）灯效。"""
        if not self.is_open:
            return
        self.send(P.CMD_HANDSHAKE)
        self.send(P.CMD_EFFECT, P.EFFECT_CUSTOM)
        time.sleep(0.025)
        self.send(P.CMD_COMMIT)
        time.sleep(0.025)
        self.drain()

    def flush(self, packets: list[int] | None = None) -> None:
        """下发色表。packets 为空 = 6 包全发；否则只发指定的包。"""
        if not self.is_open:
            return
        with self._lock:
            todo = range(P.PACKETS) if packets is None else packets
            for p in todo:
                self.send(P.CMD_TABLE0 + p, self.table.packet(p, self.brightness))
                time.sleep(0.006)
            self.drain()
            if packets is None:
                self.table.dirty.clear()
            else:
                self.table.dirty.difference_update(todo)

    def flush_dirty(self) -> None:
        """只发有变化的包（跟弹 20ms 一帧也扛得住）。"""
        self.flush(sorted(self.table.dirty))

    # ---------- 顺手封装 ----------
    def set_key(self, key_index: int, rgb: tuple[int, int, int]) -> None:
        self.table.set_index(key_index, rgb)

    def clear_all(self) -> None:
        self.table.clear()

    def set_brightness(self, percent: int) -> None:
        self.brightness = max(0, min(100, int(percent)))
