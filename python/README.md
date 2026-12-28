# 狼途 T98 键灯 · Python 跨平台版

C# WinForms 版（`windows/KeyLightGui`）的 Python 复刻。按通用分层写，**同一份代码在 Windows / macOS / Linux 上都能跑**，不碰任何 Windows 专有库：

- 灯控：`hidapi`（各平台带预编译动态库的 ctypes 绑定，不用编译器）
- 按键：`pynput`
- MIDI 输出：Windows 走 `winmm`，macOS 走 `CoreMIDI`，Linux 走 `pygame.midi`——都通过同一个 `MidiBackend` 接口
- 界面：`tkinter` / `ttk`（Python 自带，无额外依赖）
- MIDI 文件：`mido`（纯 Python）

## 安装

```bash
pip install -r requirements.txt      # hidapi / mido / pynput
```

| 平台 | 额外准备 |
|---|---|
| Windows | Python 3.10+（python.org 版自带 tkinter）。跑之前**退出官方驱动** `DeviceDriver.exe`，它会独占句柄并覆写灯光 |
| macOS | `brew install python-tk`（或装 python.org 版，自带 tkinter）；MIDI 发声见下面「macOS 注意事项」；首次运行要在「系统设置 → 隐私与安全性」里给终端/Python 勾上**输入监控**和**辅助功能** |
| Linux | `sudo apt install python3-tk libhidapi-hidraw0`；hidraw 要 udev 规则（见下）；MIDI 用 `pip install pygame` 走 pygame.midi |

Linux 的 hidraw 权限（不给规则会报 `Permission denied`）：

```bash
echo 'KERNEL=="hidraw*", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1a2c", MODE="0666"' \
  | sudo tee /etc/udev/rules.d/99-langtu-t98.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## 运行

```bash
python -m keylight                 # 图形界面（键灯 + MIDI + 跟弹 + 瀑布流）
python -m keylight probe           # 列出灯光接口并试连
python -m keylight set K FF0000    # 点亮 K 键（键名或 key_index 都行，也可以写 #66）
python -m keylight fill 00FF00     # 全键同色
python -m keylight off             # 全灭
python -m keylight demo            # 过一遍颜色
python -m keylight watch           # 按住哪个键就点亮哪个键
python tests/selftest.py           # 纯逻辑自测（不需要真键盘）
```

界面上：

- 左键点键帽上色，右键熄灭；「按 N 次后熄灭」= 同一颗键点满 N 次自动灭
- 「取色」开系统取色器，旁边 8 个色块是常用色
- 亮度是**软件侧**缩放（0–100%），固件本身还有 5 档硬件亮度
- 「MIDI 输出」选端口即启用，选「不使用」即停止；「按键转 MIDI」关掉就只听不发
- 「选 MIDI 曲目」→「开始跟弹」：黄=该按、绿=按对、红=错过/按错；「等待型」= 不按对就停在这一步
- 「瀑布流」：音符块从画布顶端下落，落线时按对应键，Perfect ≤65ms / Great ≤130ms / Good ≤210ms

## 架构

```
keylight/
  protocol.py     帧格式、命令字、槽位换算（纯逻辑，零平台依赖）
  colortable.py   6 包 × 18 槽色表 + 脏包标记
  layout.py       layout.json → 99 颗键帽的坐标 / key_index
  notes.py        音高 ↔ key_index ↔ 键名（FreePiano 映射）
  device.py       HID 设备层：hidapi（可注入假模块做测试）
  keys.py         全局按键监听：pynput → 统一键名
  midi_ports.py   MIDI 输出：winmm / CoreMIDI / pygame.midi 三个后端 + 统一接口
  smf.py          .mid → 绝对时间音符表
  follow.py       跟弹引擎（时间轴 + 判定，无 UI）
  game.py         瀑布流判定与计分（无 UI）
  ui/board.py     键帽板（Canvas）
  ui/app.py       主窗口
  ui/waterfall.py 瀑布流窗口
  cli.py          命令行
  data/layout.json
```

三层可替换点：

1. **HID 传输**：`T98Device(hid_module=...)`，测试里直接塞一个假的 `hid` 模块
2. **MIDI 后端**：`MidiBackend` 子类，实现 `outputs/open/send/close` 就行
3. **界面**：`follow.py` / `game.py` 完全不依赖 tkinter，换成 Qt 只需重写 `ui/`

## 和 C# 版功能对照

| 功能 | C#（windows/KeyLightGui） | Python |
|---|---|---|
| 98 键点灯 / 右键熄灭 | ✅ | ✅ |
| 取色 / 色板 / 亮度 | ✅ | ✅ |
| 按 N 次后熄灭 | ✅ | ✅ |
| 全灭 / 全键同色 | ✅ | ✅ |
| 有线优先（A047 → 8FFF） | ✅ | ✅ |
| 键盘当 MIDI 键盘 | ✅（Windows 键盘钩子） | ✅（pynput，跨平台） |
| MIDI 跟弹练习（等待型/原速） | ✅ | ✅（点亮 + 判定 + 统计） |
| 瀑布流小游戏 | ✅（单独窗口） | ✅（单独窗口，判定/计分/评级一致） |
| 运行平台 | 仅 Windows | Windows / macOS / Linux |

## macOS 注意事项

1. **HID 权限**：macOS 把键盘当成受保护设备，第一次 `open` 可能失败。到「系统设置 → 隐私与安全性 → 输入监控」把终端（或打包后的 .app）勾上，重启程序。
2. **没有 GS Wavetable**：macOS 系统不提供 MIDI 合成器。两种办法：
   - `brew install fluid-synth` 然后 `fluidsynth -a coreaudio -m coremidi <soundfont.sf2>`，程序里选 FluidSynth 的端口；
   - 或者用「音频 MIDI 设置」打开 IAC 总线，把 MIDI 送进 Logic / GarageBand 之类的 DAW。
3. **按键监听**：pynput 需要「辅助功能」权限；否则监听不到按键（界面状态栏会写「未监听」）。
4. **tkinter**：Homebrew 的 Python 默认不带 tk，`brew install python-tk@3.12` 之类补上。

## 已知限制（跟固件有关，不是 bug）

- `key_index = 0` 是没有灯的无字占位键
- Insert / PgUp / PgDn / Del 与几个数字键共用 `key_index`，点亮一颗会亮两颗
- 插着 2.4G 接收器又插线时自动选有线那一路（接收器不管键盘在不在无线档都会应答握手）

## 免责声明

协议是从官方驱动的 HID 报文逆出来的，未做任何担保；据此操作造成的设备异常请自行承担。
