"""T98 RGB 键盘灯光协议 —— 纯逻辑，不碰任何平台库。

逆向自官方驱动抓包，所有数值都实测过：
    帧长固定 65 字节：00 | AA 55 CC 33 | CMD | payload(59B)
    00        ReportID（hidapi 要求首字节是 ReportID，所以为 0）
    AA55CC33  魔数
    CMD       命令字
    色表槽位：包号 = key_index / 18，槽号 = key_index % 18，字节偏移 = 3 * 槽号
"""

VID = 0x1A2C
PID_WIRED = 0xA047      # 有线 USB 直连
PID_24G = 0x8FFF        # 2.4G 接收器
PIDS = (PID_WIRED, PID_24G)   # 有线优先：接收器不管键盘在不在无线档都会应答握手

FRAME_LEN = 65
MAGIC = bytes((0xAA, 0x55, 0xCC, 0x33))
PAYLOAD_LEN = 59

PACKETS = 6
SLOTS = 18
SLOT_BYTES = 3
PACKET_BYTES = SLOTS * SLOT_BYTES          # 54
TABLE_LEN = PACKETS * PACKET_BYTES         # 324

CMD_HANDSHAKE = 0x0E
CMD_EFFECT = 0x07
CMD_COMMIT = 0x0B
CMD_TABLE0 = 0xF6                          # 0xF6..0xFB 共 6 包

# 亮度 5 / 速度 4 / 自定义模式
EFFECT_CUSTOM = bytes((0x17, 0x04, 0x03, 0x00, 0x07))


def frame(cmd: int, payload: bytes = b"") -> bytes:
    """拼一帧 65 字节报文。payload 超过 59 字节会被截断（固件只认 59）。"""
    buf = bytearray(FRAME_LEN)
    buf[0] = 0x00
    buf[1:5] = MAGIC
    buf[5] = cmd & 0xFF
    if payload:
        buf[6:6 + min(len(payload), PAYLOAD_LEN)] = payload[:PAYLOAD_LEN]
    return bytes(buf)


def slot_of(key_index: int) -> tuple[int, int]:
    """key_index -> (包号, 槽号)。固件按 key_index 顺序取色，不是按物理行列。"""
    return key_index // SLOTS, key_index % SLOTS


def offset_of(key_index: int) -> int:
    """key_index -> 扁平色表里的字节偏移（RGB 三连的第一个字节）。"""
    return key_index * SLOT_BYTES


def index_of(packet: int, slot: int) -> int:
    """(包号, 槽号) -> key_index，调试时用。"""
    return packet * SLOTS + slot


def table_packet(table: bytes, packet: int) -> bytes:
    """从扁平色表切出某一包的 54 字节颜色区（没有前缀，直接就是 RGB 串）。"""
    start = packet * PACKET_BYTES
    return bytes(table[start:start + PACKET_BYTES])
