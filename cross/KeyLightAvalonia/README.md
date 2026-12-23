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
- 键帽亮色时字母自动转深色（按亮度判断），亮黄/白也不会看不清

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
- 同一时间只开一个点灯窗口，否则第二个拿不到设备句柄。
- `App.axaml` 必须引入 `avares://Avalonia.Controls.ColorPicker/Themes/Fluent/Fluent.xaml`，否则取色器控件是一片空白。
- Windows 下键盘的 `MI_01` 接口被系统独占，按键监听走低级键盘钩子（失败则退化为 `GetAsyncKeyState` 轮询）；Linux/macOS 直接读 HID 输入报告。

## macOS 打包

在 Windows 上也能打出 .app（用 pwsh 跑，别用老版 powershell，否则中文注释会被当成 ANSI）：

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File tools\build_mac.ps1 -Arch both
```

产物在 `out\mac\`：`T98KeyLight-arm64.app.zip`（Apple 芯片）、`T98KeyLight-x64.app.zip`（Intel）。拷到 Mac 后：

```bash
unzip T98KeyLight-arm64.app.zip
xattr -dr com.apple.quarantine T98KeyLight.app
chmod +x T98KeyLight.app/Contents/MacOS/T98KeyLightAvalonia
open T98KeyLight.app          # 或右键 → 打开
```

- 未签名、未公证，首次只能「右键 → 打开」放行；要正式分发得在 macOS 上 `codesign` + `notarytool` 提交公证。
- 读键盘原始 HID 输入可能需要在「系统设置 → 隐私与安全 → 输入监视」里给这个 app 授权；只下发灯光通常不需要。
- zip 不保留可执行位，所以 `chmod +x` 那步别省。
