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
                if (e.Property != ColorPicker.ColorProperty) return;
                var c = Picker.Color;
                if (c.A == 0) return;   // 还没选过色，忽略
                current = Color.FromRgb(c.R, c.G, c.B);
                Preview.Background = new SolidColorBrush(current);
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
            Status.Text = $"  键盘已连接（1A2C / 8FFF），按键来源：{dev.KeySource}";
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
                if (TagOf(b) == idx) b.Background = new SolidColorBrush(c);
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
                b.Background = new SolidColorBrush(Color.FromRgb((byte)r, (byte)g, (byte)bl));
            }
        }

        void Key_Click(object sender, RoutedEventArgs e)
        {
            if (sender is not Button b) return;
            var idx = TagOf(b);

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
            Apply(TagOf(b), Colors.Black);
            Status.Text = $"  {b.Content} 已熄灭";
            e.Handled = true;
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
        public void OnPaletteClick(object sender, RoutedEventArgs e)
        {
            if (sender is not Button b || b.Background is not SolidColorBrush brush) return;
            current = brush.Color;
            Preview.Background = brush;
            Picker.Color = current;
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
            RefreshKeys();
            Status.Text = "  全键盘已点亮";
        }

        public void OnReconnect(object sender, RoutedEventArgs e) => Connect();
    }
}
