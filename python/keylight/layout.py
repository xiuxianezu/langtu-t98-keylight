"""键位表：把 tools/layout.json 读成 KeyCap 列表（98 键按实物照片重建的坐标）。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

_DATA = Path(__file__).parent / "data" / "layout.json"


@dataclass(frozen=True)
class KeyCap:
    name: str          # 唯一名字（1x、2x 这种是数字行，和按键名区分）
    label: str         # 键帽上印的字
    index: int         # key_index，决定色表槽位
    x: float
    y: float
    w: float
    h: float
    font: float


def load_layout(path: str | Path | None = None) -> list[KeyCap]:
    p = Path(path) if path else _DATA
    raw = json.loads(p.read_text(encoding="utf-8"))
    return [
        KeyCap(
            name=k["name"], label=k["label"], index=int(k["idx"]),
            x=float(k["left"]), y=float(k["top"]), w=float(k["w"]), h=float(k["h"]),
            font=float(k.get("font", 7.0)),
        )
        for k in raw
    ]


def layout_size(caps: list[KeyCap]) -> tuple[float, float]:
    """键帽板的整体宽高（含右边距）。"""
    w = max(c.x + c.w for c in caps) + 8
    h = max(c.y + c.h for c in caps) + 8
    return w, h


def caps_by_index(caps: list[KeyCap]) -> dict[int, list[KeyCap]]:
    """一个 key_index 可能落在一块或多块键帽上（Insert/PgUp/Del 与数字键共用槽位，固件事实）。"""
    out: dict[int, list[KeyCap]] = {}
    for c in caps:
        out.setdefault(c.index, []).append(c)
    return out
