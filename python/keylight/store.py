"""把界面上的配色 / 亮度记到用户目录，下次启动直接照原样点亮键盘。

为什么需要它：程序每次连上键盘都会把整张色表下发一遍，如果色表还是空的，
键盘就被刷成全黑——用户看到的现象就是「打开软件灯不亮了」。所以启动时先把上次
的配色读回来，再下发；第一次运行就默认点亮一条彩虹。

存的位置：<用户目录>/.keylight/state.json（可用环境变量 KEYLIGHT_HOME 改目录）
"""

from __future__ import annotations

import json
import os
from pathlib import Path

FILENAME = "state.json"
BINDINGS = "bindings.json"      # 「键位 ↔ 88 键」关联表单独存一份，配色坏了也不影响映射


def state_path() -> Path:
    home = os.environ.get("KEYLIGHT_HOME")
    base = Path(home) if home else Path.home() / ".keylight"
    return base / FILENAME


def bindings_path() -> Path:
    return state_path().with_name(BINDINGS)


def _load_json(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_json(path: Path, state: dict) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
        tmp.replace(path)
        return True
    except Exception:
        return False


def load_bindings() -> dict:
    """读关联表存档；没有或坏了都返回空 dict（调用方就保持出厂表）。"""
    return _load_json(bindings_path())


def save_bindings(data: dict) -> bool:
    """写关联表；写失败返回 False（调用方提示一下，不弹异常）。"""
    return _save_json(bindings_path(), data)


def load() -> dict:
    """读上次的配色；文件不存在或坏了都返回空 dict，不影响启动。"""
    return _load_json(state_path())


def save(state: dict) -> None:
    """写回配色；写失败只忽略，不弹错误（磁盘权限之类的问题不该挡住点灯）。"""
    _save_json(state_path(), state)
