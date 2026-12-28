"""6 包 × 18 槽的逐键色表，带"哪些包需要重发"的脏标记。"""

from .protocol import PACKETS, PACKET_BYTES, TABLE_LEN, offset_of, slot_of

RGB = tuple[int, int, int]


class ColorTable:
    """扁平色表：第 key_index 个键的颜色就在第 key_index*3 字节处。

    非键盘硬件（不认识 key_index）也能用：直接 set_slot(包, 槽, rgb)。
    """

    def __init__(self) -> None:
        self.data = bytearray(TABLE_LEN)
        self.dirty = set(range(PACKETS))

    # ---- 按 key_index ----
    def set_index(self, key_index: int, rgb: RGB) -> None:
        if not 0 <= key_index < PACKETS * 18:
            return
        o = offset_of(key_index)
        self.data[o:o + 3] = bytes(rgb)
        self.dirty.add(key_index // 18)

    def get_index(self, key_index: int) -> RGB:
        o = offset_of(key_index)
        return table_get(self, o)

    def off_index(self, key_index: int) -> None:
        self.set_index(key_index, (0, 0, 0))

    # ---- 按 (包, 槽) ----
    def set_slot(self, packet: int, slot: int, rgb: RGB) -> None:
        o = packet * PACKET_BYTES + slot * 3
        self.data[o:o + 3] = bytes(rgb)
        self.dirty.add(packet)

    def get_slot(self, packet: int, slot: int) -> RGB:
        o = packet * PACKET_BYTES + slot * 3
        return table_get(self, o)

    # ---- 整体 ----
    def fill(self, rgb: RGB) -> None:
        for i in range(0, TABLE_LEN, 3):
            self.data[i:i + 3] = bytes(rgb)
        self.dirty = set(range(PACKETS))

    def clear(self) -> None:
        self.fill((0, 0, 0))

    def packet(self, packet: int, brightness: int = 100) -> bytes:
        """某一包的 54 字节颜色；brightness 0..100 在软件侧缩放（固件另有 5 档硬件亮度）。"""
        start = packet * PACKET_BYTES
        raw = bytes(self.data[start:start + PACKET_BYTES])
        if brightness >= 100:
            return raw
        f = max(0, min(100, brightness)) / 100.0
        return bytes(int(v * f + 0.5) for v in raw)

    def snapshot(self) -> bytes:
        return bytes(self.data)


def table_get(table: ColorTable, offset: int) -> RGB:
    return (table.data[offset], table.data[offset + 1], table.data[offset + 2])


def slot_packets(key_index: int) -> tuple[int, int]:
    return slot_of(key_index)
