# KeyLightCross —— 跨平台单键点灯（.NET 10，无 WinForms / 无系统钩子依赖）

同一套代码在 **Windows / Linux / macOS** 上跑，用来控制狼途 LANGTU T98 RGB。两种连接方式都支持：

| 连接方式 | VID / PID | 灯光接口 | 说明 |
|---|---|---|---|
| 2.4G 接收器 | `1A2C` / `8FFF` | `MI_00`（in/out 65） | 键盘切到无线档 |
| 有线 USB | `1A2C` / `A047` | `MI_00`（in/out 65） | 键盘插线，帧格式与接收器完全同构 |

两路同时插着时 **有线优先**（`A047` → `8FFF`）。原因：接收器就算键盘不在无线档也会应答 `0x0E` 握手，光看握手无法区分哪一路真正连着键盘。

## 和 Windows 图形版的区别

| | KeyLightGui（WinForms） | KeyLightCross（本目录） |
|---|---|---|
| 平台 | 仅 Windows | Windows / Linux / macOS |
| 界面 | 98 键可视界面，点键帽上色 | 命令行子命令 |
| 按键来源 | `WH_KEYBOARD_LL` 钩子 | Linux/macOS：直接读键盘 HID 输入报告；Windows：钩子（装不上退化为键状态轮询） |
| 灯光协议 | 完全相同 | 完全相同 |

灯光部分不依赖操作系统，HidSharp 会自动选后端（Windows `hid.dll`、Linux `hidraw`、macOS `IOKit`）。
按键部分才是跨平台的难点：键盘接口 `MI_01` 在 Windows 上被系统独占（普通进程 `ReadFile` 打不开），所以只有 Linux / macOS 能直接读输入报告。

## 命令

```powershell
T98KeyLightCross list                  # 列出所有 HID 接口（排查用，不写设备）
T98KeyLightCross probe                 # 检查灯光/按键通道是否可用（不写设备）
T98KeyLightCross keys                  # 列出全部键名与 key_index
T98KeyLightCross off                   # 全部熄灭
T98KeyLightCross fill 2030FF           # 全键盘单色
T98KeyLightCross set F FF0000          # 只点亮 F（其余熄灭）
T98KeyLightCross demo F 3              # 点亮 F，按 3 次后熄灭
T98KeyLightCross watch                 # 实时打印按下的键名和 key_index
```

键名不区分大小写，也可以直接写 `key_index`：`set 62 FF0000` 等价于 `set F FF0000`。

## 编译 / 发布

```powershell
dotnet build -c Release

# 单文件、自包含（目标机不用装 .NET）
dotnet publish -c Release -r win-x64   --self-contained -p:PublishSingleFile=true
dotnet publish -c Release -r linux-x64 --self-contained -p:PublishSingleFile=true
dotnet publish -c Release -r osx-arm64 --self-contained -p:PublishSingleFile=true
```

## 各平台准入

- **Windows**：先退出官方 `DeviceDriver.exe`（它会独占句柄并覆写灯光）。不需要装驱动，HID 是系统自带的。
- **Linux**：`hidraw` 默认只给 root，加一条 udev 规则即可免 sudo：

  ```
  # /etc/udev/rules.d/99-langtu-t98.rules
  SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1a2c", ATTRS{idProduct}=="8fff", MODE="0666"
  SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1a2c", ATTRS{idProduct}=="a047", MODE="0666"
  ```

  ```bash
  sudo udevadm control --reload && sudo udevadm trigger   # 之后重插接收器
  ```

  按键走 `hidraw` 读输入报告，不需要 root 之外的额外权限；点灯等同。
- **macOS**：HidSharp 的 macOS 后端能力有限。若 `probe` 显示灯光通道不可用，用 `sudo ./T98KeyLightCross probe` 再试；仍不行就改用 `hidapi` 方案（协议层代码可直接复用，只换 `T98Hid` 的读写实现）。

## 已知行为

- `key_index = 0` 是无字占位键，没有灯。
- Insert / PgUp / PgDn / Del 与另外几颗键共用同一 `key_index`，点亮一颗会亮两颗 —— 固件就这样，不是 bug。
- 主键区数字键名是 `1x`…`0x`，小键盘数字是 `1x_np`…`0x_np`（`keys` 命令可查全表）。
- 亮度是软件侧缩放（发颜色前乘百分比），固件本身还有 5 档硬件亮度。

## 文件

```
KeyLightCross.csproj   net10.0，只依赖 HidSharp
T98Hid.cs              设备层：帧格式、进自定义模式、下发色表、读输入报告
WinKeys.cs             Windows 兜底：低级键盘钩子 + VK→key_index 映射
KeyTable.g.cs          由 tools/gen_keytable.py 从 tools/layout.json 生成（键名↔key_index）
Program.cs             命令行入口
```
