"""tools/gen_axaml.py —— 由 layout.json 生成 KeyLightAvalonia/MainWindow.axaml

在 tools 目录里执行：python gen_axaml.py
键帽全部是普通 Button（Name=K0..K98，Tag=key_index），XAML 可在 VS / Rider 里直接可视化编辑。
色块按钮的色值放在 Tag="#RRGGBB"，代码读 Tag 取色，不受主题影响。
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
layout = json.load(open(os.path.join(HERE, 'layout.json'), encoding='utf-8'))
OUT = os.path.join(HERE, '..', 'cross', 'KeyLightAvalonia', 'MainWindow.axaml')

PADW, PADH = 962, 362
seen, keys = set(), []
for k in layout:
    t = (k['left'], k['top'], k['w'], k['h'])
    if t in seen:
        continue
    seen.add(t)
    k['idx'] = int(k.get('idx') or 0)
    keys.append(k)
keys.sort(key=lambda k: (k['idx'] <= 0, k['idx'], k['top'], k['left']))

minL = min(k['left'] for k in keys)
minT = min(k['top'] for k in keys)
bw = max(k['left'] + k['w'] for k in keys) - minL
bh = max(k['top'] + k['h'] for k in keys) - minT
S = min((PADW - 30) / bw, (PADH - 26) / bh)
offX = (PADW - bw * S) / 2 - minL * S
offY = (PADH - bh * S) / 2 - minT * S


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
             .replace('"', '&quot;'))


def font_of(k):
    return round(min(13.5, max(7.0, k.get('font', 6.0) * S * 1.35)), 1)


FONT = 'Segoe UI, Microsoft YaHei UI, Noto Sans CJK SC'

L = []
A = L.append
A('<Window xmlns="https://github.com/avaloniaui"')
A('        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"')
A('        x:Class="KeyLightAvalonia.MainWindow"')
A('        Title="狼途 T98 RGB 单键点灯（跨平台）" Width="1300" Height="586" CanResize="False"')
A('        Background="#12141A" FontFamily="%s">' % FONT)
A('  <Canvas>')
A('    <Canvas x:Name="PanelKeys" Canvas.Left="0" Canvas.Top="0" Width="962" Height="362" Background="#12141A">')

# ── 键帽 ──
for i, k in enumerate(keys):
    x, y = int(round(offX + k['left'] * S)), int(round(offY + k['top'] * S))
    w, h = int(round(k['w'] * S)) - 2, int(round(k['h'] * S)) - 2
    A('    <Button x:Name="K%d" Canvas.Left="%d" Canvas.Top="%d" Width="%d" Height="%d"'
      % (i, x, y, w, h))
    A('            Content="%s" Tag="%d" FontSize="%s" Padding="0" CornerRadius="3"' % (esc(k.get('label', k['name'])), k['idx'], font_of(k)))
    A('            Background="#262930" Foreground="#BEC4CE" BorderBrush="#464C56" BorderThickness="1"')
    A('            HorizontalContentAlignment="Center" VerticalContentAlignment="Center"')
    A('            FontFamily="%s"/>' % FONT)

A('    </Canvas>')

# ── 侧栏 ──
A('    <Border Canvas.Left="980" Canvas.Top="10" Width="308" Height="520" Background="#181B21"')
A('            BorderBrush="#2C313A" BorderThickness="1" CornerRadius="4">')
A('      <StackPanel Margin="14" Spacing="8">')
A('        <TextBlock Text="单键点灯" Foreground="#00C8FF" FontSize="19" FontWeight="Bold"/>')
A('        <Border x:Name="Preview" Height="26" Background="#FF2828" BorderBrush="#2C313A" BorderThickness="1"/>')
A('        <WrapPanel x:Name="Palette" ItemWidth="46" ItemHeight="32">')
for i, c in enumerate([(255, 40, 40), (255, 140, 0), (255, 220, 0), (0, 220, 120), (0, 200, 255), (60, 90, 255),
                       (160, 60, 255), (255, 60, 180), (255, 255, 255), (120, 255, 200), (200, 200, 200), (0, 0, 0)]):
    label = '灭' if i == 11 else ''
    A('          <Button x:Name="C%d" Content="%s" Width="41" Height="28" Margin="0,0,4,4" Padding="0"'
      % (i, label))
    A('                  Tag="#%02X%02X%02X" Background="#%02X%02X%02X" Foreground="White" Click="OnPaletteClick"/>' % (c[0], c[1], c[2], c[0], c[1], c[2]))
A('        </WrapPanel>')
A('        <ColorPicker x:Name="Picker" Color="#FF2828" IsAlphaVisible="False" HorizontalAlignment="Stretch"/>')
A('        <TextBlock Text="亮度（软件缩放）" Foreground="#969EAA"/>')
A('        <Slider x:Name="Bright" Minimum="0" Maximum="100" Value="100"/>')
A('        <StackPanel Orientation="Horizontal" Spacing="10">')
A('          <CheckBox x:Name="ChkCount" Content="按 N 次后熄灭" VerticalAlignment="Center"/>')
A('          <NumericUpDown x:Name="NumTimes" Minimum="1" Maximum="50" Value="3" Width="92"/>')
A('        </StackPanel>')
A('        <StackPanel Orientation="Horizontal" Spacing="8">')
A('          <Button x:Name="BtnLight" Content="点亮" Click="OnLight" Width="132"/>')
A('          <Button x:Name="BtnDark" Content="熄灭" Click="OnDark" Width="132"/>')
A('        </StackPanel>')
A('        <TextBlock x:Name="SelInfo" Text="当前未选中键：先左键点一个键帽" Foreground="#969EAA"/>')
A('        <Button x:Name="BtnAllOff" Content="全部熄灭" Click="OnAllOff" HorizontalAlignment="Stretch"/>')
A('        <Button x:Name="BtnAllOn" Content="全键盘同色" Click="OnAllOn" HorizontalAlignment="Stretch"/>')
A('        <Button x:Name="BtnReconnect" Content="重新连接键盘" Click="OnReconnect" HorizontalAlignment="Stretch"/>')
A('        <TextBlock Text="左键点键帽上色 / 右键熄灭&#10;点色块或取色器会直接改选中键颜色&#10;运行前请先退出官方驱动。" Foreground="#828A96" TextWrapping="Wrap"/>')
A('      </StackPanel>')
A('    </Border>')
A('    <TextBlock x:Name="Status" Canvas.Left="10" Canvas.Top="540" Width="1278" Height="40"')
A('               Foreground="#A0A8B4" VerticalAlignment="Center"/>')
A('  </Canvas>')
A('</Window>')

text = '\n'.join(L) + '\n'
with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write(text)
print('axaml generated, keys=%d -> %s' % (len(keys), os.path.normpath(OUT)))
