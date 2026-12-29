# -*- coding: utf-8 -*-
"""Windows 打包入口：等价于 `python -m keylight`（PyInstaller 从这里开始收集）。"""

from keylight.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
