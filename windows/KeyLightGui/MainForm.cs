using System;
using System.Drawing;
using System.Windows.Forms;

namespace KeyLightGui
{
    // 界面全部在 MainForm.Designer.cs 里（108 个键帽都是普通 Button），这里只放逻辑
    public partial class MainForm : Form
    {
        readonly T98Device dev = new T98Device();

        Color currentColor = Color.FromArgb(255, 40, 40);
        int brightness = 100;          // 软件侧亮度 0-100
        bool countMode;                // 勾选"按 N 次后熄灭"
        int targetIdx = -1;            // 正在计数的键（key_index）
        int countLeft, totalTimes = 3;

        public MainForm()
        {
            InitializeComponent();
        }

        // ── key_index / 色表槽位 互转（实测：颜色从 payload 字节 0 起，无前缀；包=idx/18，槽=idx%18）──
        static (int Packet, int Slot) SlotOf(int idx) => (idx / 18, idx % 18);

        static int IdxOfName(string name) =>
            KeyMap.Pos.TryGetValue(name, out var p) ? p.Packet * 18 + p.Slot + 1 : -1;

        // ── 生命周期 ──
        void MainForm_Load(object sender, EventArgs e)
        {
            ConnectDevice();
        }

        void ConnectDevice()
        {
            timerPump.Stop();
            KeyHook.Uninstall();
            dev.Close();

            if (!dev.Open())
            {
                lblStatus.Text = "  没找到键盘：确认 2.4G 接收器已插好，并先退出官方驱动";
                return;
            }

            dev.EnterCustomMode();
            dev.Flush();
            KeyHook.Install();
            timerPump.Start();

            RefreshKeyButtons();
            lblStatus.Text = "  键盘已连接（VID_1A2C / PID_8FFF），左键点键帽上色，右键熄灭";
        }

        // ── 上色 ──
        static Color Scaled(Color c, int percent) =>
            Color.FromArgb(c.R * percent / 100, c.G * percent / 100, c.B * percent / 100);

        // 键帽亮色时字改深色，暗色时字用浅色，保证字母看得清
        static Color TextOn(Color bg)
        {
            int y = (bg.R * 299 + bg.G * 587 + bg.B * 114) / 1000;
            return y > 130 ? Color.FromArgb(24, 24, 24) : Color.FromArgb(214, 220, 230);
        }

        void ApplyColor(int idx, Color color)
        {
            if (idx <= 0) { lblStatus.Text = "  这个键没有灯（占位键）"; return; }

            var (packet, slot) = SlotOf(idx);
            var c = Scaled(color, brightness);
            dev.SetSlot(packet, slot, c.R, c.G, c.B);
            dev.Flush();

            // 界面上所有对应这个 key_index 的键帽一起变色
            foreach (Control ctl in panelKeys.Controls)
                if (ctl is Button b && b.Tag is int ti && ti == idx)
                {
                    b.BackColor = c;
                    b.ForeColor = TextOn(c);
                }
        }

        void RefreshKeyButtons()
        {
            foreach (Control ctl in panelKeys.Controls)
            {
                if (!(ctl is Button b) || !(b.Tag is int idx) || idx <= 0) continue;
                var (packet, slot) = SlotOf(idx);
                var (r, g, bl) = dev.GetSlot(packet, slot);
                var col = Color.FromArgb(r, g, bl);
                b.BackColor = col;
                b.ForeColor = TextOn(col);
            }
        }

        void KeyButton_MouseDown(object sender, MouseEventArgs e)
        {
            if (!(sender is Button b) || !(b.Tag is int idx)) return;

            if (e.Button == MouseButtons.Right)
            {
                ApplyColor(idx, Color.Black);
                lblStatus.Text = $"  {b.Text} 已熄灭";
                return;
            }

            ApplyColor(idx, currentColor);

            if (countMode && idx > 0)
            {
                targetIdx = idx;
                totalTimes = (int)numTimes.Value;
                countLeft = totalTimes;
                lblStatus.Text = $"  已点亮 {b.Text}：再按它 {totalTimes} 次就熄灭";
            }
            else
            {
                lblStatus.Text = $"  {b.Text} 已点亮";
            }
        }

        // ── 侧栏 ──
        void ColorButton_Click(object sender, EventArgs e)
        {
            var b = (Button)sender;
            currentColor = b.BackColor;
            panelPreview.BackColor = currentColor;
        }

        void btnCustom_Click(object sender, EventArgs e)
        {
            using var dlg = new ColorDialog { Color = currentColor, FullOpen = true };
            if (dlg.ShowDialog() == DialogResult.OK)
            {
                currentColor = dlg.Color;
                panelPreview.BackColor = currentColor;
            }
        }

        void trackBright_Scroll(object sender, EventArgs e)
        {
            brightness = trackBright.Value;
            lblStatus.Text = $"  亮度 {brightness}%";
        }

        void chkCount_CheckedChanged(object sender, EventArgs e)
        {
            countMode = chkCount.Checked;
            targetIdx = -1;
            lblStatus.Text = countMode
                ? "  计数熄灭已开启：点一个键点亮它，再按它 N 次"
                : "  直接点灯模式";
        }

        void btnAllOff_Click(object sender, EventArgs e)
        {
            dev.Fill(0, 0, 0);
            dev.Flush();
            RefreshKeyButtons();
            lblStatus.Text = "  已全部熄灭";
        }

        void btnAllOn_Click(object sender, EventArgs e)
        {
            var c = Scaled(currentColor, brightness);
            dev.Fill(c.R, c.G, c.B);
            dev.Flush();
            RefreshKeyButtons();
            lblStatus.Text = "  全键盘已点亮";
        }

        void btnReconnect_Click(object sender, EventArgs e)
        {
            ConnectDevice();
        }

        // ── 按键计数：钩子队列由定时器消费 ──
        void timerPump_Tick(object sender, EventArgs e)
        {
            while (KeyHook.Queue.TryDequeue(out var vk))
            {
                if (!countMode || targetIdx < 0) continue;
                if (IdxOfName(KeyHook.VkToName(vk)) != targetIdx) continue;
                PressCounted();
            }
        }

        void PressCounted()
        {
            countLeft--;
            if (countLeft <= 0)
            {
                ApplyColor(targetIdx, Color.Black);
                lblStatus.Text = $"  已按够 {totalTimes} 次，熄灭";
                targetIdx = -1;
            }
            else
            {
                ApplyColor(targetIdx, Scaled(currentColor, brightness * countLeft / totalTimes));
                lblStatus.Text = $"  还剩 {countLeft} 次";
            }
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            timerPump.Stop();
            KeyHook.Uninstall();
            dev.Close();
            base.OnFormClosing(e);
        }
    }
}
