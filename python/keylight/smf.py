"""读 .mid（SMF）成"绝对时间的音符表"，给跟弹和瀑布流共用。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

try:
    import mido
except Exception:  # pragma: no cover
    mido = None


@dataclass
class Note:
    start: float          # 秒
    dur: float            # 秒
    pitch: int            # MIDI 音高
    velocity: int = 100

    @property
    def end(self) -> float:
        return self.start + self.dur


@dataclass
class Song:
    notes: list[Note] = field(default_factory=list)
    length: float = 0.0
    name: str = ""

    def pitches(self) -> list[int]:
        return sorted({n.pitch for n in self.notes})


def load(path: str | Path) -> Song:
    """解析 MIDI 文件；多轨会按 tempo 合并成一条绝对时间线。"""
    if mido is None:
        raise RuntimeError("没装 mido，先 pip install mido")
    p = Path(path)
    mf = mido.MidiFile(str(p))
    notes: list[Note] = []
    pending: dict[tuple[int, int], tuple[float, int]] = {}   # (通道, 音高) -> (起始秒, 力度)
    t = 0.0
    # 注意：merge_tracks 给的是 tick 差值，必须走 MidiFile 迭代器才会按 tempo 换成秒
    for msg in mf:
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            pending[(msg.channel, msg.note)] = (t, msg.velocity)
        elif msg.type in ("note_off",) or (msg.type == "note_on" and msg.velocity == 0):
            key = (msg.channel, msg.note)
            if key in pending:
                st, vel = pending.pop(key)
                notes.append(Note(start=st, dur=max(0.05, t - st), pitch=msg.note, velocity=vel))
    # 没有收尾的 note 按 0.3 秒算
    for (ch, pitch), (st, vel) in pending.items():
        notes.append(Note(start=st, dur=0.3, pitch=pitch, velocity=vel))
    notes.sort(key=lambda n: (n.start, n.pitch))
    length = max((n.end for n in notes), default=0.0)
    return Song(notes=notes, length=length, name=p.stem)


def group_steps(notes: list[Note], tolerance: float = 0.03) -> list[tuple[float, list[Note]]]:
    """把同时发声的音符并成"一步"（和弦 / 多键同按），跟弹按步走。"""
    steps: list[tuple[float, list[Note]]] = []
    for n in sorted(notes, key=lambda x: x.start):
        if steps and abs(n.start - steps[-1][0]) <= tolerance:
            steps[-1][1].append(n)
        else:
            steps.append((n.start, [n]))
    return steps
