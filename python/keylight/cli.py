"""命令行版：probe / set / fill / off / demo / watch。

    python -m keylight probe
    python -m keylight set A FF0000
    python -m keylight fill 00FF00
    python -m keylight off
"""

from __future__ import annotations

import argparse
import sys
import time

from . import protocol as P
from .colortable import ColorTable
from .device import T98Device, enumerate_light_ifaces, pid_label
from .keys import KeyListener
from .notes import index_of_name, key_name_of_index


def parse_rgb(text: str) -> tuple[int, int, int]:
    t = text.strip().lstrip("#")
    if len(t) == 6:
        return int(t[0:2], 16), int(t[2:4], 16), int(t[4:6], 16)
    if "," in t:
        r, g, b = (int(v) for v in t.split(","))
        return r, g, b
    raise ValueError("颜色写成 RRGGBB 或 r,g,b")


def parse_key(text: str) -> int:
    t = text.strip()
    if t.startswith("#"):
        return int(t[1:])
    if t.isdigit():
        return int(t)
    return index_of_name(t)


def cmd_probe(_args) -> int:
    ifaces = enumerate_light_ifaces()
    print(f"找到 {len(ifaces)} 个灯光接口")
    for d in ifaces:
        print(f"  {pid_label(d['product_id']):10s} path={d['path']!r} iface={d.get('interface_number')}")
    dev = T98Device()
    if dev.open():
        print(f"已连接：{dev.port_name}")
        dev.close()
        return 0
    print(f"连不上：{dev.last_error}")
    return 1


def _open_or_die() -> T98Device:
    dev = T98Device()
    if not dev.open():
        print(f"连不上：{dev.last_error}", file=sys.stderr)
        raise SystemExit(1)
    return dev


def cmd_set(args) -> int:
    dev = _open_or_die()
    idx = parse_key(args.key)
    rgb = parse_rgb(args.color)
    dev.table.set_index(idx, rgb)
    dev.flush()
    print(f"{key_name_of_index(idx) or ('#' + str(idx))} -> {rgb}")
    dev.close()
    return 0


def cmd_fill(args) -> int:
    dev = _open_or_die()
    dev.table.fill(parse_rgb(args.color))
    dev.flush()
    print(f"全键 {args.color}")
    dev.close()
    return 0


def cmd_off(_args) -> int:
    dev = _open_or_die()
    dev.table.clear()
    dev.flush()
    print("全灭")
    dev.close()
    return 0


def cmd_demo(_args) -> int:
    dev = _open_or_die()
    colors = [(255, 0, 0), (255, 160, 0), (255, 255, 0), (0, 255, 120), (0, 160, 255), (160, 80, 255)]
    for c in colors:
        dev.table.fill(c)
        dev.flush()
        time.sleep(0.35)
    dev.table.clear()
    dev.flush()
    dev.close()
    return 0


def cmd_watch(_args) -> int:
    """按下哪个键就点亮哪个键（按住亮、松开灭）。"""
    dev = _open_or_die()
    dev.table.clear()
    dev.flush()
    state: dict[int, bool] = {}

    def on_press(name: str) -> None:
        idx = index_of_name(name)
        if idx:
            state[idx] = True
            dev.table.set_index(idx, (0, 200, 255))
            dev.flush_dirty()

    def on_release(name: str) -> None:
        idx = index_of_name(name)
        if idx:
            state[idx] = False
            dev.table.off_index(idx)
            dev.flush_dirty()

    lis = KeyListener(on_press, on_release)
    if not lis.start():
        print("按键监听启动失败（pynput 没装 / macOS 没给权限）", file=sys.stderr)
        return 1
    print("按键盘任意键看灯，Ctrl+C 退出")
    try:
        while True:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        lis.stop()
        dev.table.clear()
        dev.flush()
        dev.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="keylight", description="狼途 T98 键灯（Python 跨平台版）")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("probe", help="列出灯光接口并试连").set_defaults(func=cmd_probe)
    p_set = sub.add_parser("set", help="点亮一个键")
    p_set.add_argument("key", help="键名（A / Shift / 1! …）或 key_index（也可写 #59）")
    p_set.add_argument("color", help="RRGGBB 或 r,g,b")
    p_set.set_defaults(func=cmd_set)
    p_fill = sub.add_parser("fill", help="全键同色")
    p_fill.add_argument("color")
    p_fill.set_defaults(func=cmd_fill)
    sub.add_parser("off", help="全灭").set_defaults(func=cmd_off)
    sub.add_parser("demo", help="跑一遍颜色").set_defaults(func=cmd_demo)
    sub.add_parser("watch", help="按键点灯（按住亮）").set_defaults(func=cmd_watch)

    args = ap.parse_args(argv)
    if not getattr(args, "cmd", None):
        ap.print_help()
        return 0
    return args.func(args)
