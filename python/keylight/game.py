"""瀑布流判定引擎（Embers 风格）：音符块按音高分列下落，落线时按对应键。

判定窗：Perfect ≤65ms，Great ≤130ms，Good ≤210ms，超过算 Miss，
窗口里没有该音却按了算误按。计分与 C# 版一致：
    Perfect 300 / Great 200 / Good 100，另加连击加成 min(120, 连击*3)
"""

from __future__ import annotations

from dataclasses import dataclass

from .smf import Note

PERFECT, GREAT, GOOD = 0.065, 0.130, 0.210

JUDGE_SCORE = {"perfect": 300, "great": 200, "good": 100, "miss": 0}


@dataclass
class Block:
    pitch: int
    time: float                       # 应当按下的时刻（相对开始）
    col: int = 0
    judged: str = ""                  # '' / perfect / great / good / miss
    offset: float = 0.0               # 实际按下的偏差（负=早）


class GameEngine:
    def __init__(self, notes: list[Note], speed: float = 1.0) -> None:
        self.speed = max(0.3, min(3.0, speed))
        self.blocks: list[Block] = []
        pitches = sorted({n.pitch for n in notes})
        self.pitches = pitches
        self.col_of_pitch = {p: i for i, p in enumerate(pitches)}
        # 同一音高同时按下的多个音符只留一个块（键盘上同一音高只有一个键）
        seen: set[tuple[int, int]] = set()
        for n in notes:
            key = (n.pitch, int(round(n.start * 100)))
            if key in seen:
                continue
            seen.add(key)
            self.blocks.append(Block(pitch=n.pitch, time=n.start, col=self.col_of_pitch[n.pitch]))
        self.blocks.sort(key=lambda b: b.time)
        self.t0 = 0.0
        self.running = False
        self.finished = False
        self.combo = 0
        self.max_combo = 0
        self.score = 0
        self.counts = {"perfect": 0, "great": 0, "good": 0, "miss": 0, "wrong": 0}

    # ---------- 控制 ----------
    def start(self, now: float) -> None:
        self.t0 = now
        self.running = bool(self.blocks)
        self.finished = not self.blocks
        self.combo = 0
        self.max_combo = 0
        self.score = 0
        self.counts = {"perfect": 0, "great": 0, "good": 0, "miss": 0, "wrong": 0}
        for b in self.blocks:
            b.judged = ""
            b.offset = 0.0

    def stop(self) -> None:
        self.running = False

    def elapsed(self, now: float) -> float:
        return now - self.t0

    # ---------- 判定 ----------
    def press(self, pitch: int, now: float) -> str:
        """按下某个音高，返回判定结果（'' = 误按）。"""
        if not self.running or pitch not in self.col_of_pitch:
            return ""
        t = self.elapsed(now)
        best: Block | None = None
        best_dt = 9.9
        for b in self.blocks:
            if b.judged or b.pitch != pitch:
                continue
            dt = abs(t - b.time)
            if dt < best_dt:
                best, best_dt = b, dt
        if best is not None and best_dt <= GOOD:
            kind = "perfect" if best_dt <= PERFECT else "great" if best_dt <= GREAT else "good"
            best.judged = kind
            best.offset = t - best.time
            self.combo += 1
            self.max_combo = max(self.max_combo, self.combo)
            self.counts[kind] += 1
            self.score += JUDGE_SCORE[kind] + min(120, self.combo * 3)
            return kind
        self.counts["wrong"] += 1
        self.combo = 0
        return ""

    def update(self, now: float) -> None:
        """把过窗没按的块记成 Miss。"""
        if not self.running:
            return
        t = self.elapsed(now)
        for b in self.blocks:
            if not b.judged and t - b.time > GOOD:
                b.judged = "miss"
                self.counts["miss"] += 1
                self.combo = 0
        if all(b.judged for b in self.blocks):
            self.finished = True

    # ---------- 成绩 ----------
    @property
    def judged_count(self) -> int:
        return sum(1 for b in self.blocks if b.judged)

    @property
    def accuracy(self) -> float:
        if not self.judged_count:
            return 0.0
        return min(100.0, self.score / (300 * self.judged_count) * 100)

    @property
    def grade(self) -> str:
        acc = self.accuracy
        if acc >= 95:
            return "S"
        if acc >= 90:
            return "A"
        if acc >= 80:
            return "B"
        if acc >= 70:
            return "C"
        return "D"

    # ---------- 给 UI ----------
    def visible(self, now: float, approach: float = 3.0) -> list[Block]:
        """还在下落 / 刚判定的块（判定后 0.4 秒内还画一会，给个反馈）。"""
        t = self.elapsed(now)
        out = []
        for b in self.blocks:
            dt = b.time - t
            if -0.5 <= dt <= approach / self.speed:
                out.append(b)
        return out

    def next_block(self, now: float) -> Block | None:
        t = self.elapsed(now)
        for b in self.blocks:
            if not b.judged and b.time >= t - GOOD:
                return b
        return None
