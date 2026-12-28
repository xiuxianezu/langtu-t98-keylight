# langtu-t98-keylight

狼途 LANGTU **T98 RGB** 键盘的单键灯光控制。两种连接方式都支持：**2.4G 接收器 `VID_1A2C / PID_8FFF`**、**有线 USB 直连 `VID_1A2C / PID_A047`**（两者帧格式完全同构）。协议不是官方文档里的，是抓官方驱动的 HID 报文逆出来的，实测可用。

> 本仓库只放**键盘（键灯）**相关的东西：WinForms 图形版、跨平台命令行版、Avalonia 图形版，以及键位生成器。
> 弹奏用的另一个程序「**口袋吉他 PocketGuitar**」（琴颈指板 / 简谱 / 唱名 / 五线谱 / 瀑布流跟弹 / sforzando 音源）已经独立成库：
> <https://github.com/xiuxianezu/PocketGuitar>

## 目录结构

Windows 版和跨平台版分开放，各自一个目录、各自一个解决方案，互不干扰：

```
windows/                     仅 Windows（C# WinForms）
  LangtuT98.Windows.sln
  KeyLightGui/               WinForms 图形界面（点灯 + MIDI 跟弹 + 瀑布流游戏）
python/                      跨平台（Windows / macOS / Linux）★ 推荐
  pyproject.toml
  keylight/                  协议 / 设备 / 按键 / MIDI / 引擎 / tkinter 界面
  tests/selftest.py          纯逻辑自测，不需要真键盘
cross/                       跨平台（C#）
  LangtuT98.Cross.sln
  KeyLightCross/             命令行版
  KeyLightAvalonia/          Avalonia 图形界面版
tools/                       三个生成器 + 键位坐标 layout.json + 截图/探测脚本
```

| 工程 | 平台 | 说明 |
|---|---|---|
| `windows/KeyLightGui` | 仅 Windows | WinForms 图形界面，98 键位按实物照片逐键重建；左键点键帽上色、右键熄灭、「按 N 次后熄灭」计数、亮度缩放、全灭/全键同色。另含 **MIDI 跟弹练习**（开 `.mid` 走谱，黄=该按/绿=按对/红=按错，等待型或原速两种节奏，可示范发声与统计命中）、**瀑布流弹奏小游戏**（Perfect/Great/Good/Miss 判定、连击计分、S~D 评级、键盘/钢琴 88 键/吉他 6 弦三种视图）、**按键转 MIDI 输出**（键盘当 MIDI 键盘，可接到 GS Wavetable 或 loopMIDI 给 DAW 用） |
| `cross/KeyLightCross` | Windows / Linux / macOS | 命令行版（`probe` / `keys` / `off` / `fill` / `set` / `demo` / `watch`），点灯走 HidSharp，按键在 Linux/macOS 直接读 HID 输入报告、Windows 用键盘钩子 |
| `cross/KeyLightAvalonia` | Windows / Linux / macOS | Avalonia 图形界面版（跨平台 GUI），键帽是 XAML 里的普通 `Button`，可在 VS / Rider 里可视化编辑；左键上色、右键熄灭、按 N 次熄灭、调色板 + 取色器 + 亮度 + 全灭/全同色 |

98 键布局不是官方 XML 里的 104 键，是按实物键盘照片逐键重建的（含一颗无字占位键）。

## 连接方式与选口

| 连接 | VID / PID | 灯光接口 |
|---|---|---|
| 2.4G 接收器 | `1A2C` / `8FFF` | `MI_00`（in/out 65） |
| 有线 USB | `1A2C` / `A047` | `MI_00`（in/out 65） |

两路同时插着时 **有线优先（A047 → 8FFF）**。因为接收器就算键盘不在无线档也会应答 `0x0E` 握手，光靠握手区分不了哪一路真正连着键盘。

## 协议速查（实测结论）

帧长固定 65 字节：

```
00 | AA 55 CC 33 | CMD | payload(59B)
 ↑ReportID   ↑魔数      ↑命令
```

| CMD | 作用 |
|---|---|
| `0x0E` | 握手（唯一稳定回包的帧，回包 payload 第 0 字节 = 0x55） |
| `0x07` | 灯效参数：payload `17 04 03 00 07`（亮度 5 / 速度 4 / 自定义） |
| `0x0B` | 提交，切到自定义（逐键）灯效 |
| `0xF6`–`0xFB` | 逐键色表，6 包，每包 54 字节 = 18 组 RGB |

**色表槽位换算（关键，错了会整体错一槽）**

```
包号 = key_index / 18      槽号 = key_index % 18      字节偏移 = 3 * 槽号（payload 从第 0 字节起）
```

验证过的对照：左 Shift `90` = 包5 槽0、`A` = 59 = 包3 槽5、`F` = 62 = 包3 槽8、`Z` = 89 = 包4 槽17。
全部键的 `key_index` 见 `windows/KeyLightGui/KeyMap.g.cs`（或 `cross/KeyLightCross/KeyTable.g.cs`）。

## Python 跨平台版（`python/`）

`windows/KeyLightGui` 的 Python 复刻，**Windows / macOS / Linux 同一份代码**，不碰 Windows 专有库：
灯控用 hidapi，按键用 pynput，MIDI 输出按平台走 winmm / CoreMIDI / pygame.midi，界面用自带的 tkinter。

```bash
cd python
pip install -r requirements.txt
python -m keylight                # 图形界面
python -m keylight probe          # 查设备
python -m keylight set K FF0000   # 点一个键
python tests/selftest.py          # 纯逻辑自测
python tools/layout_test.py --testwin   # 界面布局自检（含测试按键窗口：工具栏不裁切 / 键帽不重叠）
```

界面里的「测试按键」是逐颗核对灯光的窗口（逐键扫描 / 全白 3 秒 / 彩虹全亮 / 停止即恢复原配色），C# 版没有这个功能。

macOS 需要给终端「输入监控 / 辅助功能」权限，MIDI 发声要用 FluidSynth 或 IAC 总线——细节见 [`python/README.md`](python/README.md)。

## 编译与运行

需要 .NET 10 SDK。三个生成物（`MainForm.Designer.cs` / `MainWindow.axaml` / `KeyTable.g.cs`）已经随仓库提交，**直接 clone 就能编译**；只有改了 `tools/layout.json`（键位/键帽大小）才需要重跑生成器：

```powershell
cd tools
python gen_designer.py       # → windows/KeyLightGui/MainForm.Designer.cs
python gen_keytable.py       # → cross/KeyLightCross/KeyTable.g.cs
python gen_axaml.py          # → cross/KeyLightAvalonia/MainWindow.axaml
```

Windows 版（只碰 `windows/`，不需要任何跨平台依赖）：

```powershell
dotnet build -c Release windows/LangtuT98.Windows.sln
dotnet run --project windows/KeyLightGui
```

跨平台版：

```powershell
dotnet build -c Release cross/LangtuT98.Cross.sln
dotnet run --project cross/KeyLightAvalonia
dotnet run --project cross/KeyLightCross -- set A FF0000
```

## 三个生成物（已入库，改了才重生成）

`windows/KeyLightGui/MainForm.Designer.cs`（约 2400 行）由 `tools/gen_designer.py` 根据 `tools/layout.json` 生成：每个键帽都是普通 `System.Windows.Forms.Button`（`btnK0..btnK98`，`Tag = key_index`），在 VS 设计器里能直接拖动、改属性，不是“代码里画界面”。

`cross/KeyLightAvalonia/MainWindow.axaml` 由 `tools/gen_axaml.py` 从同一份 `layout.json` 生成：键帽是普通 `Button`（`K0..K98`，`Tag = key_index`），键帽放在 `PanelKeys` 画布里，XAML 在 VS / Rider 里同样能可视化预览、改属性。`MainWindow.axaml.cs` 里只挂事件和逻辑。

`cross/KeyLightCross/KeyTable.g.cs` 由 `tools/gen_keytable.py` 从同一份 `layout.json` 生成，给命令行版提供“键名 ↔ key_index”。要改键位或大小，只改 `tools/layout.json` 再跑三个脚本即可。

## 使用注意

- 跑之前**先退出官方驱动**（`DeviceDriver.exe`），它会独占句柄并覆写灯光。
- 插着接收器又插了线时，程序会自动选有线那一路（`A047`），`probe` 会打印当前用的是哪一路。
- 程序连接时会自动发 `0x0E → 0x07 → 0x0B` 切到自定义灯效。
- `key_index = 0` 是那颗无字占位键，没有灯；Insert/PgUp/PgDn/Del 与几个键共用同一 `key_index`，点亮一颗会亮两颗（固件事实，不是 bug）。
- 亮度是软件侧缩放（0–100%），固件本身还有 5 档硬件亮度。
- Avalonia 版的 `ColorPicker` 要在 `App.axaml` 里额外引入 `avares://Avalonia.Controls.ColorPicker/Themes/Fluent/Fluent.xaml`，否则控件是一片空白。

## 免责声明

仅用于学习和自己设备的美化，逆向得到的报文格式未做任何担保；据此操作造成的设备异常请自行承担。


