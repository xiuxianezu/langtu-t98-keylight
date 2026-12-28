"""MIDI 输出：按平台挑原生后端，不依赖 pygame / rtmidi 这类要编译的库。

    Windows  → winmm（GS Wavetable、loopMIDI 都能用）
    macOS    → CoreMIDI（FluidSynth / IAC / 任何 MIDI 端口）
    Linux    → pygame.midi（装了就用，没装就只报"无端口"）
实在没有端口时返回 NullBackend，界面照常能用（只是不发声）。
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading

_lock = threading.RLock()


class MidiBackend:
    name = "null"

    def outputs(self) -> list[tuple[int, str]]:
        return []

    def inputs(self) -> list[tuple[int, str]]:
        return []

    def open(self, dev_id: int) -> bool:
        return False

    def close(self) -> None:
        pass

    def send(self, status: int, d1: int = 0, d2: int = 0) -> None:
        pass

    def reset(self) -> None:
        """全部音符关掉（松键丢了也不会嗡嗡响）。"""
        self.send(0xB0, 123, 0)

    @property
    def is_open(self) -> bool:
        return False

    @property
    def current_name(self) -> str:
        return ""


# ============ Windows：winmm ============
class _MIDIOUTCAPSW(ctypes.Structure):
    _fields_ = [
        ("wMid", ctypes.c_uint16), ("wPid", ctypes.c_uint16),
        ("vDriverVersion", ctypes.c_uint32),
        ("szPname", ctypes.c_wchar * 32),
        ("wTechnology", ctypes.c_uint16), ("wVolume", ctypes.c_uint16),
        ("wSupport", ctypes.c_uint16), ("wVoices", ctypes.c_uint16),
        ("wNotes", ctypes.c_uint16), ("wChannelMask", ctypes.c_uint16),
        ("dwSupport", ctypes.c_uint32),
    ]


class WinMMBackend(MidiBackend):
    name = "winmm"

    def __init__(self) -> None:
        self.dll = ctypes.WinDLL("winmm")
        self.h = ctypes.c_void_p()
        self.dev_id = -1
        self.dev_name = ""
        self._cache: list[tuple[int, str]] | None = None

    def outputs(self) -> list[tuple[int, str]]:
        if self._cache is not None:
            return self._cache
        count = self.dll.midiOutGetNumDevs()
        out = []
        for i in range(count):
            caps = _MIDIOUTCAPSW()
            if self.dll.midiOutGetDevCapsW(ctypes.c_uint(i), ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                out.append((i, caps.szPname))
        self._cache = out
        return out

    def open(self, dev_id: int) -> bool:
        self.close()
        handle = ctypes.c_void_p()
        rc = self.dll.midiOutOpen(ctypes.byref(handle), ctypes.c_uint(dev_id), None, None, 0)
        if rc != 0:
            return False
        self.h = handle
        self.dev_id = dev_id
        self.dev_name = dict(self.outputs()).get(dev_id, "")
        return True

    @property
    def is_open(self) -> bool:
        return bool(self.h and self.h.value)

    @property
    def current_name(self) -> str:
        return self.dev_name if self.is_open else ""

    def send(self, status: int, d1: int = 0, d2: int = 0) -> None:
        if not self.is_open:
            return
        msg = (status & 0xFF) | ((d1 & 0x7F) << 8) | ((d2 & 0x7F) << 16)
        self.dll.midiOutShortMsg(self.h, ctypes.c_uint32(msg))

    def close(self) -> None:
        if self.is_open:
            try:
                self.dll.midiOutReset(self.h)
                self.dll.midiOutClose(self.h)
            except Exception:
                pass
        self.h = ctypes.c_void_p()
        self.dev_id = -1
        self.dev_name = ""


# ============ macOS：CoreMIDI ============
class CoreMidiBackend(MidiBackend):
    name = "coremidi"

    BUFSIZE = 1024

    def __init__(self) -> None:
        self.core = ctypes.CDLL("/System/Library/Frameworks/CoreMIDI.framework/CoreMIDI")
        self.cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.client = ctypes.c_void_p()
        self.port = ctypes.c_void_p()
        self.dest = ctypes.c_void_p()
        self.dev_name = ""
        self._init_types()
        name = self._cfstr("keylight")
        if self.core.MIDIClientCreate(name, None, None, ctypes.byref(self.client)) != 0:
            raise RuntimeError("MIDIClientCreate 失败")
        if self.core.MIDIOutputPortCreate(self.client, name, ctypes.byref(self.port)) != 0:
            raise RuntimeError("MIDIOutputPortCreate 失败")
        self._cfrelease(name)
        # 包缓冲用 8 字节对齐的内存，MIDIPacketList 要求对齐
        self._buf = (ctypes.c_uint64 * (self.BUFSIZE // 8))()

    def _init_types(self) -> None:
        self.core.MIDIClientCreate.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.POINTER(ctypes.c_void_p)]
        self.core.MIDIOutputPortCreate.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                                   ctypes.POINTER(ctypes.c_void_p)]
        self.core.MIDIGetNumberOfDestinations.restype = ctypes.c_ulong
        self.core.MIDIGetDestination.argtypes = [ctypes.c_ulong]
        self.core.MIDIGetDestination.restype = ctypes.c_void_p
        self.core.MIDIObjectGetStringProperty.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                                          ctypes.POINTER(ctypes.c_void_p)]
        self.core.MIDISend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        self.core.MIDIFlushOutput.argtypes = [ctypes.c_void_p]
        self.core.MIDIPacketListInit.restype = ctypes.c_void_p
        self.core.MIDIPacketListInit.argtypes = [ctypes.c_void_p]
        self.core.MIDIPacketListAdd.restype = ctypes.c_void_p
        self.core.MIDIPacketListAdd.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
                                                ctypes.c_uint64, ctypes.c_ulong, ctypes.c_char_p]
        self.cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        self.cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        self.cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
        self.cf.CFRelease.argtypes = [ctypes.c_void_p]

    def _cfstr(self, text: str) -> ctypes.c_void_p:
        return ctypes.c_void_p(self.cf.CFStringCreateWithCString(None, text.encode(), 0x08000100))

    def _cfrelease(self, ref) -> None:
        try:
            self.cf.CFRelease(ref)
        except Exception:
            pass

    def _name_of(self, endpoint) -> str:
        prop = ctypes.c_void_p.in_dll(self.core, "kMIDIPropertyDisplayName").value
        out = ctypes.c_void_p()
        if self.core.MIDIObjectGetStringProperty(endpoint, prop, ctypes.byref(out)) != 0:
            return ""
        buf = ctypes.create_string_buffer(256)
        self.cf.CFStringGetCString(out, buf, 256, 0x08000100)
        self._cfrelease(out)
        return buf.value.decode("utf-8", "ignore")

    def outputs(self) -> list[tuple[int, str]]:
        n = self.core.MIDIGetNumberOfDestinations()
        out = []
        for i in range(n):
            ep = self.core.MIDIGetDestination(i)
            if ep:
                out.append((i, self._name_of(ep)))
        return out

    def open(self, dev_id: int) -> bool:
        self.close()
        ep = self.core.MIDIGetDestination(dev_id)
        if not ep:
            return False
        self.dest = ctypes.c_void_p(ep)
        self.dev_name = self._name_of(ep)
        return True

    @property
    def is_open(self) -> bool:
        return bool(self.dest and self.dest.value)

    @property
    def current_name(self) -> str:
        return self.dev_name if self.is_open else ""

    def send(self, status: int, d1: int = 0, d2: int = 0) -> None:
        if not self.is_open:
            return
        data = bytes((status & 0xFF, d1 & 0x7F, d2 & 0x7F))
        pkt = self.core.MIDIPacketListInit(ctypes.byref(self._buf))
        if not pkt:
            return
        cur = self.core.MIDIPacketListAdd(ctypes.byref(self._buf), self.BUFSIZE, pkt, 0, len(data), data)
        if cur:
            self.core.MIDISend(self.port, self.dest, ctypes.byref(self._buf))

    def close(self) -> None:
        if self.is_open:
            try:
                self.core.MIDIFlushOutput(self.dest)
            except Exception:
                pass
        self.dest = ctypes.c_void_p()
        self.dev_name = ""


# ============ 通用兜底：pygame.midi（Linux 常用，其它平台装了也能用）============
class PygameBackend(MidiBackend):
    name = "pygame"

    def __init__(self) -> None:
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame.midi as pm
        self.pm = pm
        pm.init()
        self.out = None
        self.dev_name = ""

    def outputs(self) -> list[tuple[int, str]]:
        out = []
        for i in range(self.pm.get_count()):
            info = self.pm.get_device_info(i)
            if info and info[3]:
                name = info[1].decode("utf-8", "ignore") if isinstance(info[1], bytes) else info[1]
                out.append((i, name))
        return out

    def inputs(self) -> list[tuple[int, str]]:
        out = []
        for i in range(self.pm.get_count()):
            info = self.pm.get_device_info(i)
            if info and info[2]:
                name = info[1].decode("utf-8", "ignore") if isinstance(info[1], bytes) else info[1]
                out.append((i, name))
        return out

    def open(self, dev_id: int) -> bool:
        self.close()
        try:
            self.out = self.pm.Output(device_id=dev_id, latency=0)
            self.dev_name = dict(self.outputs()).get(dev_id, "")
            return True
        except Exception:
            self.out = None
            return False

    @property
    def is_open(self) -> bool:
        return self.out is not None

    @property
    def current_name(self) -> str:
        return self.dev_name if self.is_open else ""

    def send(self, status: int, d1: int = 0, d2: int = 0) -> None:
        if self.out is None:
            return
        try:
            self.out.write_short(status & 0xFF, d1 & 0x7F, d2 & 0x7F)
        except Exception:
            pass

    def close(self) -> None:
        if self.out is not None:
            try:
                self.out.close()
            except Exception:
                pass
        self.out = None
        self.dev_name = ""


# ============ 选后端 ============
_backend: MidiBackend | None = None


def backend() -> MidiBackend:
    global _backend
    if _backend is not None:
        return _backend
    with _lock:
        if _backend is not None:
            return _backend
        cands: list[type[MidiBackend]] = []
        if sys.platform == "win32":
            cands.append(WinMMBackend)
        elif sys.platform == "darwin":
            cands.append(CoreMidiBackend)
        cands.append(PygameBackend)
        for cls in cands:
            try:
                _backend = cls()
                return _backend
            except Exception:
                continue
        _backend = MidiBackend()
        return _backend


def list_outputs() -> list[tuple[int, str]]:
    return backend().outputs()


def list_inputs() -> list[tuple[int, str]]:
    return backend().inputs()


def pick_default_output() -> tuple[int, str] | None:
    ports = list_outputs()
    for kw in ("wavetable", "gs ", "fluidsynth", "dls", "iac", "synth"):
        for idx, name in ports:
            if kw in name.lower():
                return idx, name
    return ports[0] if ports else None


class MidiOutput:
    """界面只跟这个类打交道，换后端不用改 UI。"""

    def __init__(self) -> None:
        self._be = backend()

    @property
    def is_open(self) -> bool:
        return self._be.is_open

    @property
    def name(self) -> str:
        return self._be.current_name

    @property
    def backend_name(self) -> str:
        return self._be.name

    def open(self, device_id: int) -> bool:
        return self._be.open(device_id)

    def close(self) -> None:
        self._be.close()

    def note_on(self, pitch: int, velocity: int = 100, channel: int = 0) -> None:
        self._be.send(0x90 | (channel & 0x0F), pitch, velocity)

    def note_off(self, pitch: int, channel: int = 0) -> None:
        self._be.send(0x80 | (channel & 0x0F), pitch, 0)

    def program_change(self, program: int, channel: int = 0) -> None:
        self._be.send(0xC0 | (channel & 0x0F), program, 0)

    def all_notes_off(self, channel: int = 0) -> None:
        self._be.send(0xB0 | (channel & 0x0F), 123, 0)

    def control_change(self, cc: int, value: int, channel: int = 0) -> None:
        """控制器（延音踏板 = CC64，127 踩下 / 0 松开）。"""
        self._be.send(0xB0 | (channel & 0x0F),
                      max(0, min(127, int(cc))), max(0, min(127, int(value))))

    def pitch_bend(self, value: int, channel: int = 0) -> None:
        """弯音：value 取 -8192..8191，0 = 不弯。

        MIDI 规定先发低 7 位、再发高 7 位，两个字节都要加上 0x2000 的偏移，
        所以不能直接 (value & 0x7F) 就发——这里按 14 位有符号的做法算。
        """
        v = max(-8192, min(8191, int(value))) + 8192
        self._be.send(0xE0 | (channel & 0x0F), v & 0x7F, (v >> 7) & 0x7F)
