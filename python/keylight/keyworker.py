"""按键监听子进程：单独跑 pynput，把按键名一行一个 JSON 写到标准输出。

为什么要单开进程：实测 macOS 26 + Tk 9.0 时，**同一个进程里**同时跑 Tk 主循环和
pynput 的 CGEventTap，进程会被系统直接 SIGTRAP 杀掉（Python 层抓不到异常，界面瞬间消失）。
隔到子进程后最坏情况只是这个子进程挂掉，主界面照旧可用，状态栏给出提示。

协议（每行一个 JSON 数组）：
    ["ready"]                 监听已装上
    ["press", "K"]            按下，键名与 keylight.keys 里的统一键名一致
    ["release", "K"]
    ["error", "……"]          启动失败原因
"""

from __future__ import annotations

import json
import os
import sys
import time

from .keys import KeyListener


def main() -> int:
    def emit(kind: str):
        def _f(name: str) -> None:
            print(json.dumps([kind, name], ensure_ascii=False), flush=True)
        return _f

    listener = KeyListener(emit("press"), emit("release"))
    if not listener.start():
        print(json.dumps(["error", "按键监听启动失败（pynput 未安装或无权限）"], ensure_ascii=False), flush=True)
        return 1
    print(json.dumps(["ready"]), flush=True)
    try:
        while True:
            time.sleep(0.5)
            if os.getppid() == 1:          # 主程序被强杀时不留孤儿进程
                break
    except KeyboardInterrupt:
        pass
    finally:
        listener.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
