using System;
using System.Linq;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Interactivity;
using Avalonia.Media;
using Avalonia.Threading;
using KeyLightCross;

namespace KeyLightAvalonia
{
    public partial class MainWindow : Window
    {
        readonly T98Hid dev = new T98Hid();

        Color current = Color.FromRgb(255, 40, 40);
        int brightness = 100;
        bool countMode;
        int targetIdx = -1, countLeft, totalTimes = 3;
        int selIdx = -1;
        bool syncingPicker;

        public MainWindow()
        {
            InitializeComponent();

            // 键帽事件在代码里统一挂一次（界面本身仍然是 XAML 里的普通 Button）
            // Button 自己会把 PointerPressed 标记为已处理，所以右键用隧道阶段预埋；左键直接用 Click。
            foreach (var b in PanelKeys.Children.OfType<Button>())
            {
                b.Click += Key_Click;
                b.AddHandler(InputElement.PointerPressedEvent, Key_RightDown, RoutingStrategies.Tunnel);
            }

            Bright.PropertyChanged += (s, e) =>
            {
                if (e.Property == Slider.ValueProperty)
                {
                    brightness = (int)Bright.Value;
                    Status.Text = $"  亮度 {brightness}%";
                }
            };

            ChkCount.PropertyChanged += (s, e) =>
            {
                if (e.Property != CheckBox.IsCheckedProperty) return;
                countMode = ChkCount.IsChecked == true;
                targetIdx = -1;
                Status.Text = countMode ? "  计数熄灭已开启：点一个键点亮它，再按它 N 次" : "  直接点灯模式";
            };

            Picker.PropertyChanged += (s, e) =>
            {
                if (e.Property != ColorPicker.ColorProperty || syncingPicker) return;
                var c = Picker.Color;
                if (c.A == 0) return;   // 还没选过色，忽略
                current = Color.FromRgb(c.R, c.G, c.B);
                Preview.Background = new SolidColorBrush(current);
                RecolorSelection();
            };

            Opened += (s, e) => Connect();
            Closed += (s, e) => dev.Dispose();
        }

        // ── 连接 ──
        void Connect()
        {
            dev.Dispose();
            var (light, keys) = dev.Open();
            if (!light)
            {
                Status.Text = "  没找到键盘：确认 2.4G 接收器已插好，并先退出官方驱动";
                return;
            }

            dev.EnterCustomMode();
            dev.Flush();
            dev.KeyDown += (idx, name) => Dispatcher.UIThread.Post(() => CountPress(idx));
            dev.StartKeyReader();

            RefreshKeys();
            Status.Text = $"  键盘已连接（1A2C / {dev.ConnectedPid:X4}，{(dev.ConnectedPid == T98Hid.PidWired ? "有线" : "2.4G")}），按键来源：{dev.KeySource}";
        }

        // ── 上色 ──
        static Color Scale(Color c, int percent) =>
            Color.FromRgb((byte)(c.R * percent / 100), (byte)(c.G * percent / 100), (byte)(c.B * percent / 100));

        void Apply(int idx, Color color)
        {
            if (idx <= 0) { Status.Text = "  这个键没有灯（占位键）"; return; }

            var c = Scale(color, brightness);
            dev.SetKey(idx, c.R, c.G, c.B);
            dev.Flush();

            foreach (var b in PanelKeys.Children.OfType<Button>())
                if (TagOf(b) == idx) PaintCap(b, c);
        }

        // 亮色键帽配深色字、暗色键帽配浅色字，字母始终看得清
        static Color TextOn(Color bg)
        {
            int y = (bg.R * 299 + bg.G * 587 + bg.B * 114) / 1000;
            return y > 130 ? Color.FromRgb(24, 24, 24) : Color.FromRgb(214, 220, 230);
        }

        static void PaintCap(Button b, Color bg)
        {
            b.Background = new SolidColorBrush(bg);
            b.Foreground = new SolidColorBrush(TextOn(bg));
        }

        static int TagOf(Button b) => int.TryParse(b.Tag?.ToString(), out var v) ? v : 0;

        static (int r, int g, int b) TableColor(T98Hid d, int idx)
        {
            var (p, s) = T98Hid.SlotOf(idx);
            int o = p * 54 + s * 3;
            return (d.Table[o], d.Table[o + 1], d.Table[o + 2]);
        }

        void RefreshKeys()
        {
            foreach (var b in PanelKeys.Children.OfType<Button>())
            {
                var idx = TagOf(b);
                if (idx <= 0) continue;
                var (r, g, bl) = TableColor(dev, idx);
                PaintCap(b, Color.FromRgb((byte)r, (byte)g, (byte)bl));
            }
        }

        void Key_Click(object sender, RoutedEventArgs e)
        {
            if (sender is not Button b) return;
            var idx = TagOf(b);
            Select(b);

            Apply(idx, current);
            if (countMode && idx > 0)
            {
                targetIdx = idx;
                totalTimes = (int)(NumTimes.Value ?? 3);
                countLeft = totalTimes;
                Status.Text = $"  已点亮 {b.Content}：再按它 {totalTimes} 次就熄灭";
            }
            else
            {
                Status.Text = $"  {b.Content} 已点亮";
            }
        }

        void Key_RightDown(object sender, PointerPressedEventArgs e)
        {
            if (sender is not Button b) return;
            if (!e.GetCurrentPoint(b).Properties.IsRightButtonPressed) return;
            Select(b);
            Apply(TagOf(b), Colors.Black);
            Status.Text = $"  {b.Content} 已熄灭";
            e.Handled = true;
        }

        // ── 选中键（侧栏的“点亮 / 熄灭”按钮作用于它）──
        void Select(Button b)
        {
            selIdx = TagOf(b);
            SelInfo.Text = $"当前选中：{b.Content}（Tag {selIdx}）";
            foreach (var x in PanelKeys.Children.OfType<Button>())
            {
                bool on = TagOf(x) == selIdx;
                x.BorderBrush = new SolidColorBrush(on ? Color.FromRgb(0, 200, 255) : Color.FromRgb(70, 76, 86));
                x.BorderThickness = new Thickness(on ? 2 : 1);
            }
        }

        public void OnLight(object sender, RoutedEventArgs e)
        {
            if (selIdx <= 0) { Status.Text = "  先在键盘图上左键点一个键，再点“点亮”"; return; }
            Apply(selIdx, current);
            Status.Text = $"  已点亮 {selIdx}：颜色 {current.R},{current.G},{current.B}";
        }

        public void OnDark(object sender, RoutedEventArgs e)
        {
            if (selIdx <= 0) { Status.Text = "  先在键盘图上左键点一个键，再点“熄灭”"; return; }
            Apply(selIdx, Colors.Black);
            Status.Text = $"  已熄灭 {selIdx}";
        }

        // ── 计数 ──
        void CountPress(int idx)
        {
            if (!countMode || targetIdx < 0 || idx != targetIdx) return;

            countLeft--;
            if (countLeft <= 0)
            {
                Apply(targetIdx, Colors.Black);
                Status.Text = $"  已按够 {totalTimes} 次，熄灭";
                targetIdx = -1;
            }
            else
            {
                Apply(targetIdx, Scale(current, brightness * countLeft / totalTimes));
                Status.Text = $"  还剩 {countLeft} 次";
            }
        }

        // ── 侧栏 ──
        // 点色块 / 拖取色器：直接改当前选中键的颜色，不用再按“点亮”
        public void OnPaletteClick(object sender, RoutedEventArgs e)
        {
            if (sender is not Button b) return;

            // 色值放在 Tag 里（"#RRGGBB"），比读 Button.Background 稳，不受主题影响
            var tag = b.Tag?.ToString();
            if (string.IsNullOrWhiteSpace(tag) || !Color.TryParse(tag, out var c)) return;

            current = Color.FromRgb(c.R, c.G, c.B);
            Preview.Background = new SolidColorBrush(current);

            syncingPicker = true;
            Picker.Color = current;
            syncingPicker = false;

            RecolorSelection();
        }

        void RecolorSelection()
        {
            if (selIdx > 0)
            {
                Apply(selIdx, current);
                Status.Text = $"  已改色 {selIdx}：{current.R},{current.G},{current.B}";
            }
            else
            {
                Status.Text = $"  当前颜色 {current.R},{current.G},{current.B}（左键点键帽点亮它会用这个色）";
            }
        }

        public void OnAllOff(object sender, RoutedEventArgs e)
        {
            dev.SetAll(0, 0, 0);
            RefreshKeys();
            Status.Text = "  已全部熄灭";
        }

        public void OnAllOn(object sender, RoutedEventArgs e)
        {
            var c = Scale(current, brightness);
            dev.SetAll(c.R, c.G, c.B);
            dev.Flush();
            RefreshKeys();
            Status.Text = "  全键盘已点亮";
        }

        public void OnReconnect(object sender, RoutedEventArgs e) => Connect();
    }
}
