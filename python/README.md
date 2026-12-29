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
- **效果行**（只作用于「按键转 MIDI」的输出，不碰键灯和跟弹）：
  - **延音**：勾上等同踩住延音踏板——既发 `CC64=127` 给 DAW/软音源，又在本地把 `note_off` 延后，所以不认 CC64 的波表音源也照样不断音；取消勾选时发 `CC64=0` 并把留住的音一起收回
  - **揉音**：勾上后只要还有音在响，就按 5.5Hz 正弦让弯音轮在 ±0.35 个半音（±35 音分）来回摆，听感是颤音；没音在响或取消勾选时立刻回正 `pitch bend = 0`，不会把音永久拉偏
  - 弯音与踏板的报文编码见 `tests/selftest.py` 的 `test_midi_effects`（14 位弯音必须低 7 位在前）
- 「选 MIDI 曲目」→「开始跟弹」：**该按的键按左右手分色**——左手（音高 < 中央 C，MIDI 60）= 绿、右手（音高 ≥ 60）= 红；**按对**=白闪、**弹错 / 错过**=黄闪（按错的那颗键自己闪黄，能看出是哪颗）；「等待型」= 不按对就停在这一步
- 「瀑布流」：音符块从画布顶端下落，落线时按对应键，Perfect ≤65ms / Great ≤130ms / Good ≤210ms。
  **下落块也按左右手分色**：左手 = 墨绿、右手 = 砖红（比键帽板暗一档，一眼能分开「还没弹 / 已经判了」）；
  判定后换成等级色（Perfect 白 / Great 亮绿 / Good 黄 / Miss 红）；底栏那排键名同样按手着色，中间画一条左右手分界线

  ![瀑布流左右手分色](docs_mac_waterfall.png)

## 启动即点亮 / 配色记忆

以前每次连上键盘都会把整张色表下发一遍，而色表默认是全黑，所以「打开软件一片黑」；
退出时还会主动熄灯。现在改成：

- 启动时先读 `~/.keylight/state.json`（Windows 是 `C:\\Users\\<你>\\.keylight\\state.json`），把上次的配色、亮度、当前色搬回来再下发；
- **第一次运行**没有存过状态，就铺一条彩虹色，保证一开软件灯就是亮的；
- 改色、拖亮度、点「全灭 / 全同色」都会自动存盘（攒 400ms 再写，拖滑块不会刷盘）；
- 退出时**不再灭灯**，键盘保持你调好的样子，下次打开连状态一起恢复；
- 想回到初始状态，删掉 `~/.keylight/state.json` 再启动即可。

## 桌面快捷方式与图标

仓库自带图标资源 `assets/keylight.ico`（Windows 多尺寸）与 `assets/keylight.png`（跨平台），
主窗启动时会自动把它设成标题栏/任务栏/Dock 图标。

Windows 一键在桌面建快捷方式（用 `pythonw.exe` 启动，双击不会弹黑窗口）：

```powershell
powershell -ExecutionPolicy Bypass -File tools\install_shortcut.ps1
# 需要指定解释器时：-Python "C:\Python313\pythonw.exe"；想改名字：-Name "T98 键灯"
```

macOS 想双击启动，可以自己写一个 `~/Desktop/T98 键灯.command`：

```bash
#!/bin/zsh
cd "<仓库>/python" && .venv/bin/python -m keylight
```

再 `chmod +x` 它即可（首次会问「输入监控」权限，勾上终端/Python 就行）。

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
| 虚拟 88 键钢琴条 | — | ✅（主窗下方，A0–C8，跟手亮、可点弹） |
| 键位 ↔ 88 键 映射设置 | — | ✅（互看 / 互改 / 互锁，可按实物键绑定，自动存档，可导出/导入 JSON） |
| 运行平台 | 仅 Windows | Windows / macOS / Linux |

## 虚拟 88 键（看弹奏效果）

主窗第 5 行右侧「虚拟钢琴」勾选框（默认开），窗口下方会多出一条标准 88 键：白键 52、黑键 36，
音域 A0–C8，每个 C 键底下标 `C1…C8`。

- **跟手亮**：按键盘上的音高键，钢琴条上对应的那颗键立刻亮；配色和键帽板完全一致——
  白=空闲、淡蓝=按住、绿=该弹（左手）/红=该弹（右手）/白闪=按对/黄闪=弹错。
- **点着弹**：直接点钢琴键就能试听。有对应键位的音会模拟按下那颗键（灯和音一起走），
  没有对应键位的音走纯 MIDI。
- 关掉勾选框会把这一条收起来，主窗高度自动回落；勾上再放出来，位置固定在状态栏上方。

![主窗（含虚拟 88 键）](docs_mac_piano.png)

## 映射设置（键位 ↔ 88 键钢琴）

主窗第 5 行「映射设置」打开。左边是 88 个音（A0–C8），右边是实物键盘的 98 颗键：

- **互看**：点左表任一音，键帽板上对应的那颗键和钢琴上那颗音同时闪青色（点右表反过来同理），
  一眼就能确认「这个音到底在哪颗键上」。
- **互改**：左选音 + 右选键 → 「关联」。一对一：一颗键只绑一个音，原来的音自动让位；
  也可以「按实物键绑定」——按一下真键盘那颗键就绑上（Esc 取消），不用在表里找键名。
- **互锁**：锁上的一对两边都改不了，也不能被别的音抢占（防手滑）。可单条锁，也可「全部锁定 / 全部解锁」。
- 顶部可按「全部 / 已关联 / 未关联 / 已锁定」筛选，也能按音名（C4）或键名（K）搜索。
- 「恢复默认」回到出厂表（35 个音）。
- **「全部铺满」**：出厂表只有 35 个白键音（C2–A6），所以字母区一大半键
  （`Q W E R T`、`A S D F`…）按下去只亮灯不出声，容易以为键坏了。这个按钮把 98 颗键
  按「最下一行起、行内从左到右」依次配成半音阶，**每颗键都有音**：同一行越靠右越高，
  越往上越高（`Z X C V …` 低音区，`Q W E R T` 中音区，F 行最高）。
- **导出 / 导入 JSON**：把整张表连锁定状态存成一个人也能看懂的文件（`"notes": {"60": "C4 ↔ K"}`），
  换机器或换环境时导入即用；导入前会确认覆盖，坏文件（缺 `map`、不是 JSON）只报错不改表。

![映射设置窗口](docs_mac_bindmap.png)
- 改完立刻生效并自动写进 `~/.keylight/bindings.json`（`KEYLIGHT_HOME` 可改目录）；
  按键转 MIDI、88 键点击试听、MIDI 跟弹全部按这张新表走。

## 测试按键（逐颗核对灯光）

主窗工具行 4 点「测试按键」打开核对窗口，用来检查每颗键的灯是否都能亮、位置对不对：

| 按钮 | 作用 |
| --- | --- |
| 逐键扫描 1 秒 | 每颗键单独亮 1 秒，按「ESC → F1…F12 → 数字行 → QWERTY → 底行」顺序逐颗移动，适合人眼逐颗核对 |
| 逐键扫描 0.3 秒 | 同上但更快，适合先粗看一遍有没有整段黑掉 |
| 全白 3 秒 | 全部键同时亮白光，检查有没有暗键、偏色 |
| 彩虹全亮 | 全部键按彩虹配色全亮，检查亮度一致性 |
| 停止 | 随时中断，并立刻把界面恢复成你原来的配色 |
| 关闭 | 关窗并恢复原配色 |

- 扫描时键盘上**只有一颗青灯**，进度条和「当前：键名（key_index）」同步显示，能直接对上画面与实物。
- `F12` 右边那个无字位置（`key_index=0`）固件没有灯，扫到它时不会亮，属正常；所以物理可亮的键是 98 颗、灯位共 99 个。
- 扫描结束后会自动 `push_all()`，把主界面里你自己配的颜色重新推回键盘，不会留下测试用色。

布局自检也覆盖了这个窗口：`python tools/layout_test.py --testwin`。

![测试按键窗口（macOS）](docs_mac_test.png)

## 布局自检（三平台通用）

```bash
python tools/layout_test.py                        # 实测当前平台的窗口/工具栏/键帽板
python tools/layout_test.py --waterfall --matrix   # 连瀑布流一起测，并跑 4 档 tk scaling
```

检查项：工具栏不被裁切、纵向装得下、键帽板在窗口内、画布内容不被切、键帽可点击区够大、键帽互不重叠、键帽字体在本机存在。
全部通过返回码 0，有失败项返回 1，可以直接接进 CI。

## macOS 权限清单（macOS 26.7.1 实测）

| 功能 | 需要的权限 | 不勾会怎样 |
| --- | --- | --- |
| **点亮键盘 / 测试按键 / 全灭 / 彩虹** | **不需要任何权限** | —（实测 2.4G 接收器可直接打开、逐键下发） |
| 按键跟弹、按键转 MIDI、按键高亮灯 | 系统设置 → 隐私与安全性 → **输入监控**，勾实际运行的进程（双击桌面 App 时列表里显示为 `python3.14`） | 状态栏提示「macOS 没给输入监控权限」，灯和界面都正常，但按键盘没反应 |
| 发 MIDI 到「网络RTP会话」/ iOS 设备 | 隐私与安全性 → **本地网络**（系统会弹「允许查找本地网络设备」） | RTP-MIDI 端口在列表里但发不出去 |
| BLE-MIDI | 隐私与安全性 → **蓝牙** | 蓝牙 MIDI 端口不出现 |

程序启动时若没授权，会主动 `CGRequestListenEventAccess()` 弹一次系统授权框，并把本程序登记进「输入监控」列表（只做预检不申请的话，列表里根本找不到可勾项）；点弹框里的「打开系统设置」勾上，切回程序每 2 秒自动复检，**不用重启**。

唯一会互相抢的资源不是权限而是设备：同一时刻只能有一个进程打开键盘的厂商接口（0xFF02），同时开两个实例，后一个会显示「未连接」。

### 数字小键盘（1 号键起算那块）

pynput 的 `Key` 枚举里**没有** numpad 键（macOS 版连 NumLock 都没有），NumLock 打开时系统还会把它当普通字符 `7` 送上来——只按字符认就会点亮顶排那颗 7。所以小键盘一律**先按虚拟键码**认：

| 键 | Windows VK | macOS 键码 | 点亮的键位 |
| --- | --- | --- | --- |
| 小键盘 0–9 | `0x60`–`0x69` | `0x52`–`0x5C` | 右侧小键盘对应数字 |
| `*` `+` `-` | `0x6A` `0x6B` `0x6D` | `0x43` `0x45` `0x4E` | 小键盘 × + − |
| `/` `.` | `0x6F` `0x6E` | `0x4B` `0x41` | 小键盘 / 和 . |
| NumLock | `0x90` | `0x47` | LOCK |
| 小键盘 Enter | 与主回车同码，认不出 | `0x4C` | ENTER（小键盘那颗，仅 macOS） |


1. **输入监控权限（最要紧）**：没授权时 pynput 一建事件监听，进程会被系统直接 `SIGTRAP` 杀掉（Python 抓不到异常）。本版做了两件事：
   - 启动前用 `CGPreflightListenEventAccess()` 预检，没权限就不去启动，状态栏提示并显示「授权输入监控」按钮（点了直接跳到系统设置页）；
   - 按键监听整个放到子进程（`keylight/keyworker.py`），子进程崩了主界面照常可用，等你在系统设置里勾上权限，程序每 2 秒自动重试，**不用重启**。
2. **HID**：macOS 把键盘当受保护设备，hidapi 走的是 IOHIDManager，一般不需要额外授权；实测 2.4G 接收器（`8FFF`）可直接打开、逐键下发、全灭。
3. **没有 GS Wavetable**：macOS 系统不提供 MIDI 合成器。两种办法：
   - `brew install fluid-synth` 然后 `fluidsynth -a coreaudio -m coremidi <soundfont.sf2>`，程序里选 FluidSynth 的端口；
   - 或者用「音频 MIDI 设置」打开 IAC 总线，把 MIDI 送进 Logic / GarageBand 之类的 DAW。
   本版的 MIDI 输出走原生 CoreMIDI（ctypes），不需要装 mido/pygame 也能出声。
4. **tkinter**：Homebrew 的 Python 默认不带 tk，`brew install python-tk@3.12` 之类补上；用 python.org 的安装包则自带。
5. **界面外观**：aqua 主题会忽略 `tk.Button` 的 `bg`，所以色板色块用 `tk.Label` 画；键帽字体按平台选（macOS `Helvetica Neue` / Windows `Segoe UI` / Linux `DejaVu Sans`）。

### macOS 实测记录（2026-12-28，Mac mini / macOS 26.7.1 / Tk 9.0 / 1920×1080）

| 项目 | 结果 |
|---|---|
| 主窗布局 | 880×405pt，最宽一行需 697pt（余量 +183），五条工具行全部完整 |
| 键帽板 | 画布 769×219pt，99 颗键帽互不重叠、无裁切 |
| 瀑布流 | 980×640pt 正常，下落块与底部键带（K/L/;/"/Enter/Y）完整 |
| 真机点灯 | 2.4G 接收器 `PID 8FFF`：`open=True`，9 键逐键下发 + 全灭成功 |
| MIDI 输出 | CoreMIDI 列出「网络 RTP会话1」并成功打开 |
| 按键监听 | 同进程 + Tk 主循环会崩 → 改子进程后 `is_listening=True` |
| 修复项 | 工具栏由 3 行拆成 5 行 + 自适应窗口宽高、色板改 Label、键帽字体按平台、权限预检 + 自动重试 |

## 已知限制（跟固件有关，不是 bug）

- `key_index = 0` 是没有灯的无字占位键
- Insert / PgUp / PgDn / Del 与几个数字键共用 `key_index`，点亮一颗会亮两颗
- 插着 2.4G 接收器又插线时自动选有线那一路（接收器不管键盘在不在无线档都会应答握手）

## 免责声明

协议是从官方驱动的 HID 报文逆出来的，未做任何担保；据此操作造成的设备异常请自行承担。
## 打包成 Windows 版（双击即用，目标机不用装 Python）

在 Windows 上，`python\` 目录里执行：

```powershell
powershell -ExecutionPolicy Bypass -File build_win.ps1
```

脚本建 `.venv-build`、装 `hidapi/mido/pynput/pyinstaller`，一次打两份：

| 版本 | 位置 | 特点 |
| --- | --- | --- |
| 单文件版 | `dist\狼途T98键灯.exe`（约 13 MB） | 一个文件就能拷走，首次启动要解包，慢 2~5 秒 |
| 文件夹版 | `dist\狼途T98键灯\狼途T98键灯.exe`（约 27 MB） | 启动 2 秒内，最不容易被杀软误拦，日常用这个 |

两份功能完全一样：98 键点灯 / 取色色板亮度 / 按键转 MIDI / 跟弹（左右手分色）/
延音揉音 / 虚拟 88 键 / 映射设置 / 瀑布流。

打包相关细节：

- 打包用的是最新 `main`。图标 `assets\keylight.ico/.png` 和键位表
  `keylight\data\layout.json` 都打进包里，所以 `--add-data` 不能省。
- 按键监听是同一个 exe 加 `--keyworker` 跑子进程（源码版走 `-m keylight.keyworker`），
  冻结后不能再用 `-m`，见 `keys.py:keyworker_cmd()`。
- **单实例**：第二次双击不会再开一个抢设备的窗口，只会把已有窗口提到前面。
- 启动或运行崩了会写 `~/.keylight/startup.log` 并弹错误框，不再静默消失。
- 首次运行若弹「Windows Defender SmartScreen」，点「更多信息 → 仍要运行」。

