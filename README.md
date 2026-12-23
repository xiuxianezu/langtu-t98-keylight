# langtu-t98-keylight

狼途 LANGTU **T98 RGB** 键盘的单键灯光控制（Windows / C# / WinForms，设备为 2.4G 接收器 `VID_1A2C / PID_8FFF`）。协议不是官方文档里的，是抓官方驱动的 HID 报文逆出来的，实测可用。

功能：左键点键帽上色、右键熄灭、勾选“按 N 次后熄灭”（每按一下变暗一档，按完自动熄），另有全键盘同色、全部熄灭、软件侧亮度缩放。

98 键布局不是官方 XML 里的 104 键，是按实物键盘照片逐键重建的（含一颗无字占位键）。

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
全部键的 `key_index` 见 `KeyLightGui/KeyMap.g.cs`。

## 编译与运行

需要 .NET 10 SDK（直接用 VS 打开 `LangtuT98.sln` 也行）：

```powershell
cd tools
python gen_designer.py      # 先生成界面文件，见下节
cd ..
dotnet build -c Release
```

## 界面 Designer 文件是生成的

`KeyLightGui/MainForm.Designer.cs`（约 2400 行）不在仓库里，由 `tools/gen_designer.py` 根据 `tools/layout.json`（98 键 1u 网格坐标）生成，只用到 Python 标准库：

```powershell
cd tools
python gen_designer.py
```

生成后每个键帽都是普通 `System.Windows.Forms.Button`（`btnK0..btnK98`，`Tag = key_index`），在 VS 设计器里能直接拖动、改属性，不是“代码里画界面”。要改键位或大小，只改 `tools/layout.json` 再跑一次即可。

## 使用注意

- 跑之前**先退出官方驱动**（`DeviceDriver.exe`），它会独占句柄并覆写灯光。
- 程序连接时会自动发 `0x0E → 0x07 → 0x0B` 切到自定义灯效。
- `key_index = 0` 是那颗无字占位键，没有灯；Insert/PgUp/PgDn/Del 与几个键共用同一 `key_index`，点亮一颗会亮两颗（固件事实，不是 bug）。
- 亮度是软件侧缩放（0–100%），固件本身还有 5 档硬件亮度。

## 免责声明

仅用于学习和自己设备的美化，逆向得到的报文格式未做任何担保；据此操作造成的设备异常请自行承担。
