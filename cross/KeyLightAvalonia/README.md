# KeyLightAvalonia —— 跨平台图形界面版

Avalonia 12 + .NET 10，Windows / Linux / macOS 通用；设备与按键逻辑复用 `KeyLightCross`（`T98Hid` / `KeyTable` / `WinKeys`）。

## 功能

- 98 键实物布局（`tools/layout.json` → `tools/gen_axaml.py` → `MainWindow.axaml`），每个键帽都是普通 `Button`，XAML 在 VS / Rider 里可视化编辑
- 左键点键帽：选中它并按当前颜色点亮（选中的键有青色边框）
- 点调色板色块 / 拖取色器：**直接改当前选中键的颜色**，不用再按「点亮」；没选中键时只记住这个颜色
- 右键点键帽：熄灭
- 侧栏「点亮 / 熄灭」：作用于当前选中的键（先点键帽选中，再按这两个按钮上色/熄灭）
- 勾选“按 N 次后熄灭”：先点一个键点亮它，然后在键盘上真按它 N 次，每次变暗一档，按够就灭（按键来源见状态栏）
- 调色板 12 色 + 取色器、亮度滑块（软件侧缩放 0–100%）、全部熄灭、全键盘同色、重新连接

## 编译

```powershell
cd ../tools
python gen_axaml.py            # 先生成 KeyLightAvalonia/MainWindow.axaml
cd ..
dotnet build -c Release LangtuT98.Cross.sln
dotnet run --project KeyLightAvalonia
```

## 注意

- 跑之前先退出官方驱动 `DeviceDriver.exe`，否则它独占句柄并覆写灯光。
- `App.axaml` 必须引入 `avares://Avalonia.Controls.ColorPicker/Themes/Fluent/Fluent.xaml`，否则取色器控件是一片空白。
- Windows 下键盘的 `MI_01` 接口被系统独占，按键监听走低级键盘钩子（失败则退化为 `GetAsyncKeyState` 轮询）；Linux/macOS 直接读 HID 输入报告。
