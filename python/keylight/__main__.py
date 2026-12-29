"""程序入口。

三种跑法：
    python -m keylight                 # 图形界面（默认）
    python -m keylight probe           # 命令行（probe/set/fill/off/demo/watch）
    python -m keylight --keyworker     # 内部用：按键监听子进程

打包成 exe 后 sys.executable 就是那个 exe，所以按键子进程改用
`exe --keyworker` 启动，不再依赖 -m。

另外两件"别让人以为程序没跑起来"的事：
1. 单实例——第二次双击不再开新窗口，而是把已有窗口提到前面；
2. 启动异常写进 ~/.keylight/startup.log，并弹一个说人话的错误框，
   免得 windowed 版崩了之后什么都没留下。
"""

from __future__ import annotations

import os
import sys
import time
import traceback
from pathlib import Path

from .cli import main as cli_main

APP_TITLE = "狼途 T98 键灯 · Python 跨平台版"


def _home() -> Path:
    base = os.environ.get("KEYLIGHT_HOME")
    return Path(base) if base else Path.home() / ".keylight"


def _log(text: str) -> Path | None:
    """把一行日志追加到 ~/.keylight/startup.log，返回日志路径（写失败返回 None）。"""
    try:
        d = _home()
        d.mkdir(parents=True, exist_ok=True)
        path = d / "startup.log"
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text.rstrip()}\n")
        return path
    except Exception:
        return None


def _show_error(detail: str, log_path: Path | None) -> None:
    """弹窗告诉用户出了什么事；连 tkinter 都起不来就只写日志。"""
    hint = f"\n\n详细信息已写入：\n{log_path}" if log_path else ""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        messagebox.showerror("狼途 T98 键灯 — 启动失败", detail + hint, parent=root)
        root.destroy()
    except Exception:
        pass


def main() -> int:
    argv = sys.argv[1:]

    # 内部：按键监听子进程（打包后走这里，源码跑的时候仍可用 -m keylight.keyworker）
    if argv[:1] == ["--keyworker"]:
        from .keyworker import main as keyworker_main
        return keyworker_main()

    # 命令行模式
    if argv:
        return cli_main(argv)

    # 图形界面：单实例 + 兜底日志
    from . import single_instance

    if not single_instance.acquire(APP_TITLE):
        _log("已有实例在运行，本次启动只把旧窗口提到前面")
        return 0

    _log("开始启动图形界面")
    try:
        from .ui.app import main as gui_main
        gui_main()
    except BaseException:
        tb = traceback.format_exc()
        path = _log("启动/运行异常：\n" + tb)
        last = tb.strip().splitlines()[-1] if tb.strip() else "未知错误"
        _show_error(last, path)
        return 1
    _log("正常退出")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
