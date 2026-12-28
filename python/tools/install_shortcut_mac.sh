#!/bin/zsh
# 在桌面生成「狼途 T98 键灯.app」（带图标，双击即启动）
# 用法：zsh tools/install_shortcut_mac.sh   （在 python/ 目录下执行）
set -e
PYDIR="$(cd "$(dirname "$0")/.." && pwd)"
APP="$HOME/Desktop/狼途 T98 键灯.app"
PNG="$PYDIR/assets/keylight.png"

[ -f "$PNG" ] || { echo "缺少图标 $PNG"; exit 1; }

# 1) png → icns
TMP=$(mktemp -d)
mkdir -p "$TMP/AppIcon.iconset"
for s in 16 32 128 256 512; do
  sips -z $s $s "$PNG" --out "$TMP/AppIcon.iconset/icon_${s}x${s}.png" >/dev/null
  if [ $s -le 256 ]; then
    d=$((s*2)); sips -z $d $d "$PNG" --out "$TMP/AppIcon.iconset/icon_${s}x${s}@2x.png" >/dev/null
  fi
done
iconutil -c icns "$TMP/AppIcon.iconset" -o "$TMP/AppIcon.icns"

# 2) 组装 .app
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$TMP/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>狼途 T98 键灯</string>
  <key>CFBundleDisplayName</key><string>狼途 T98 键灯</string>
  <key>CFBundleIdentifier</key><string>local.keylight.t98</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launcher</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
</dict>
</plist>
PLIST
cat > "$APP/Contents/MacOS/launcher" <<SH2
#!/bin/zsh
# 双击启动：优先用项目里的 .venv（没有就退回系统 python3）
cd "$PYDIR" || exit 1
if [ -x .venv/bin/python ]; then exec .venv/bin/python -m keylight
else exec /usr/bin/env python3 -m keylight; fi
SH2
chmod +x "$APP/Contents/MacOS/launcher"
touch "$APP"
rm -rf "$TMP"
echo "已创建：$APP"
