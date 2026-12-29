using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;

namespace KeyLightGui
{
    // 界面全部在 MainForm.Designer.cs 里（108 个键帽 + 跟弹面板都是普通控件），这里只放逻辑
    public partial class MainForm : Form
    {
        readonly T98Device dev = new T98Device();
        readonly FollowEngine follow = new FollowEngine();
        readonly GsSynth synth = new GsSynth();

        Color currentColor = Color.FromArgb(255, 40, 40);
        int brightness = 100;          // 软件侧亮度 0-100
        bool countMode;                // 勾选"按 N 次后熄灭"
        int targetIdx = -1;            // 正在计数的键（key_index）
        int countLeft, totalTimes = 3;

        // ── 键盘当 MIDI 键盘：选中的输出设备一选中就启动，选"不使用"就停 ──
        readonly MidiOut kbdMidi = new MidiOut();
        readonly Dictionary<int, int> midiDown = new Dictionary<int, int>();   // key_index → 正在响的音高

        // 瀑布流小游戏（非模态，按键由下面的 timerPump 转发进去）
        GameForm game;

        // 键位→音高映射单独放在 KeySoundMap.cs（MIDI 输出与跟弹共用，可被自检程序直接验证）
        // ── 跟弹状态 ──
        bool followActive;
        string midiPath;
        string pendingMidi;            // 启动参数里带的谱子
        long lastFrameMs;
        readonly Dictionary<int, bool> lit = new Dictionary<int, bool>();

        public MainForm() : this(null) { }

        public MainForm(string initialMidi)
        {
            pendingMidi = initialMidi;
            InitializeComponent();
            KeyPreview = true;

            // 启动即初始化键音表：第一次运行时会在这一步自动"全部铺满"并落盘，
            // 否则这张表要等到第一次按键才建，用户会觉得"一半键没声、还没存档"。
            try { int _n = KeySoundMap.KeyToNote.Count; } catch { }

            follow.NoteOnRequest += (n, v) => synth.NoteOn(n, v);
            follow.NoteOffRequest += n => synth.NoteOff(n);
            follow.ItemHit += it => { if (!string.IsNullOrEmpty(it.KeyName)) FlashStatus($"  按对：{it.KeyName}"); };
            follow.ItemMiss += it => { if (!string.IsNullOrEmpty(it.KeyName)) FlashStatus($"  错过：{it.KeyName}"); };

            AddSoundTestButton();       // 侧栏底部追加「全部发声测试」入口（按现有控件实际位置算，不改 Designer）
        }

        // ── 全部发声测试：灯亮不等于有声，逐颗听一遍才靠谱 ──
        void AddSoundTestButton()
        {
            // 放在「MIDI 跟弹练习」面板右下角的空白区（右侧那块黄字提示下面是空的），
            // 用 Anchor 跟着面板走；不改 Designer，避免动到 108 个键帽的布局。
            var btn = new Button
            {
                Text = "▶ 全部发声测试（逐键核对 MIDI）",
                Width = 250,
                Height = 32,
                Left = Math.Max(0, panelFollow.ClientSize.Width - 250 - 8),
                Top = Math.Max(0, panelFollow.ClientSize.Height - 32 - 8),
                Anchor = AnchorStyles.Right | AnchorStyles.Bottom,
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(30, 96, 140),
                ForeColor = Color.White,
            };
            btn.FlatAppearance.BorderColor = Color.FromArgb(80, 170, 220);
            btn.Click += (s, e) => OpenSoundTest();
            panelFollow.Controls.Add(btn);
            btn.BringToFront();
        }

        void OpenSoundTest()
        {
            if (!kbdMidi.IsOpen)
            {
                lblStatus.Text = "  MIDI 输出没开：先在下面「MIDI 输出」选一个端口（例如 Microsoft GS Wavetable Synth）";
                return;
            }
            var snapshot = SnapshotColors();                       // 先记住用户当前配色
            var form = new SoundTestForm(kbdMidi, ApplyColor, () => RestoreColors(snapshot));
            form.Show(this);
        }

        // 把 98 颗键当前的灯色都记下来（测试结束原样还回去，不能把用户的配色刷黑）
        List<(int idx, Color color)> SnapshotColors()
        {
            var list = new List<(int, Color)>();
            var seen = new HashSet<int>();
            foreach (Control ctl in panelKeys.Controls)
            {
                if (!(ctl is Button b) || !(b.Tag is int idx) || idx <= 0) continue;
                if (!seen.Add(idx)) continue;
                var (packet, slot) = SlotOf(idx);
                var (r, g, bl) = dev.GetSlot(packet, slot);
                list.Add((idx, Color.FromArgb(r, g, bl)));
            }
            return list;
        }

        void RestoreColors(List<(int idx, Color color)> snapshot)
        {
            if (snapshot == null) return;
            foreach (var (idx, color) in snapshot)
            {
                var (packet, slot) = SlotOf(idx);
                dev.SetSlot(packet, slot, color.R, color.G, color.B);
            }
            try { dev.Flush(); } catch { }
            RefreshKeyButtons();
        }

        // ── key_index / 色表槽位 互转（实测：颜色从 payload 字节 0 起，无前缀；包=idx/18，槽=idx%18）──
        static (int Packet, int Slot) SlotOf(int idx) => (idx / 18, idx % 18);

        // KeyMap 里没有单独立项的键（右 Shift / 右 Ctrl / 右 Alt），直接给实测 key_index
        static readonly Dictionary<string, int> KeyAlias = new Dictionary<string, int>
        {
            ["ShiftR"] = 79,
            ["CtrlR"] = 98,
            ["AltR"] = 95,
        };

        static int IdxOfName(string name)
        {
            if (string.IsNullOrEmpty(name)) return -1;
            if (KeyAlias.TryGetValue(name, out var alias)) return alias;
            return KeyMap.Pos.TryGetValue(name, out var p) ? p.Packet * 18 + p.Slot + 1 : -1;
        }

        /// <summary>
        /// 按键报文诊断：只有设了环境变量 KEYLIGHT_DEBUG=1 才写
        /// %USERPROFILE%\.keylight\key-debug.txt，用来核对"某颗键到底有没有被认出来"。
        /// </summary>
        static readonly bool DbgLogOn = Environment.GetEnvironmentVariable("KEYLIGHT_DEBUG") == "1";

        static void KeyDebug(int code, string name, int idx)
        {
            if (!DbgLogOn) return;
            try
            {
                string dir = System.IO.Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".keylight");
                System.IO.Directory.CreateDirectory(dir);

                string vk = "0x" + (code & 0xFF).ToString("X2");
                string scan = "0x" + ((code >> 8) & 0xFF).ToString("X2");
                string dirWord = (code & KeyHook.UpFlag) != 0 ? "up" : "down";
                string nm = name == null ? "(null)" : name;
                string line = DateTime.Now.ToString("HH:mm:ss.fff")
                            + "\tvk=" + vk + "\tscan=" + scan + "\t" + dirWord
                            + "\tname=" + nm + "\tidx=" + idx
                            + "\tnote=" + KeySoundMap.NoteOf(idx) + "\r\n";

                System.IO.File.AppendAllText(System.IO.Path.Combine(dir, "key-debug.txt"), line);
            }
            catch { }
        }

        // ── 生命周期 ──
        void MainForm_Load(object sender, EventArgs e)
        {
            ConnectDevice();
            BuildMidiList();
            chkWait.Checked = true;
            chkDemo.Checked = true;
            chkSoundHit.Checked = true;
            SyncFollowOptions();

            if (!string.IsNullOrEmpty(pendingMidi) && System.IO.File.Exists(pendingMidi))
            {
                LoadMidiFile(pendingMidi);
                pendingMidi = null;
            }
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
            lblStatus.Text = $"  键盘已连接（VID_1A2C / PID_{dev.ConnectedPid:X4} {(dev.ConnectedPid == 0xA047 ? "有线" : "2.4G")}），左键点键帽上色，右键熄灭";
        }

        // ── MIDI 输出设备：选中即启动，选"不使用"即停止 ──
        void BuildMidiList()
        {
            int keep = kbdMidi.IsOpen ? kbdMidi.DeviceId : -1;

            cmbMidiOut.SelectedIndexChanged -= cmbMidiOut_SelectedIndexChanged;
            cmbMidiOut.Items.Clear();
            cmbMidiOut.Items.Add(new MidiDeviceItem(-1, "（不使用，键盘只做灯提示）"));
            foreach (var d in MidiOut.Enumerate())
                cmbMidiOut.Items.Add(new MidiDeviceItem(d.id, d.name));

            int sel = 0;
            for (int i = 0; i < cmbMidiOut.Items.Count; i++)
                if (((MidiDeviceItem)cmbMidiOut.Items[i]).Id == keep) { sel = i; break; }
            cmbMidiOut.SelectedIndex = sel;
            cmbMidiOut.SelectedIndexChanged += cmbMidiOut_SelectedIndexChanged;
        }

        void btnMidiRefresh_Click(object sender, EventArgs e)
        {
            BuildMidiList();
            lblStatus.Text = $"  已刷新 MIDI 设备：共 {Math.Max(0, cmbMidiOut.Items.Count - 1)} 个输出端口";
        }

        void cmbMidiOut_SelectedIndexChanged(object sender, EventArgs e)
        {
            // 下拉列表交互中 SelectedItem 可能暂时为空，不能直接强转
            if (!(cmbMidiOut.SelectedItem is MidiDeviceItem it)) return;
            ToggleMidiOut(it.Id);
        }

        void ToggleMidiOut(int id)
        {
            kbdMidi.AllNotesOff();
            midiDown.Clear();

            if (id < 0)
            {
                kbdMidi.Close();
                lblMidiDev.ForeColor = Color.FromArgb(150, 158, 170);
                lblMidiDev.Text = "未启用（键盘只做灯提示）";
                lblStatus.Text = "  MIDI 输出已关闭";
                ActiveControl = null;
                return;
            }

            if (!kbdMidi.Open(id))
            {
                lblMidiDev.ForeColor = Color.FromArgb(255, 90, 90);
                lblMidiDev.Text = "打开失败：端口被占用";
                lblStatus.Text = "  这个 MIDI 端口打不开，换一个或先关掉占用它的程序";
                return;
            }

            lblMidiDev.ForeColor = Color.FromArgb(0, 200, 255);
            lblMidiDev.Text = "已启动：" + kbdMidi.DeviceName;
            lblStatus.Text = $"  键盘已作为 MIDI 键盘输出到「{kbdMidi.DeviceName}」（给 DAW/FreePiano 用请选虚拟端口，如 loopMIDI）";
            ActiveControl = null;    // 焦点离开下拉框，方向键不会被下拉框吃掉
        }

        void MidiKeyDown(int idx, string name)
        {
            if (!kbdMidi.IsOpen) return;
            int note = KeySoundMap.NoteOf(idx); if (note < 0) return;    // 该键没有对应音高
            if (midiDown.ContainsKey(idx)) return;                       // 防系统重复事件
            int pitch = KeySoundMap.AudiblePitch(note);                  // 过低（27–39Hz）按八度折上来，否则听不见
            kbdMidi.NoteOn(pitch, 100, 0);
            midiDown[idx] = pitch;                                       // 松手要按同一个音高收
            lblMidiDev.Text = $"{kbdMidi.DeviceName} · {name}→{KeySoundMap.NoteName(pitch)}";
        }

        void MidiKeyUp(int idx)
        {
            if (!kbdMidi.IsOpen) return;
            if (!midiDown.TryGetValue(idx, out var note)) return;
            kbdMidi.NoteOff(note, 0);
            midiDown.Remove(idx);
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

            PaintKeyButtons(idx, c);
        }

        // 把某个 key_index 的所有键帽改成指定颜色（同 key_index 的键会一起亮）
        void PaintKeyButtons(int idx, Color c)
        {
            foreach (Control ctl in panelKeys.Controls)
                if (ctl is Button b && b.Tag is int ti && ti == idx)
                {
                    if (b.BackColor != c) b.BackColor = c;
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

        // ══ 跟弹：打开谱子 ══
        void btnOpenMidi_Click(object sender, EventArgs e)
        {
            using var dlg = new OpenFileDialog
            {
                Title = "选择 MIDI 文件",
                Filter = "MIDI 文件 (*.mid;*.midi)|*.mid;*.midi|所有文件 (*.*)|*.*"
            };
            if (dlg.ShowDialog() != DialogResult.OK) return;
            LoadMidiFile(dlg.FileName);
        }

        void LoadMidiFile(string path)
        {
            StopFollow();
            try
            {
                var notes = Smf.Load(path);
                follow.Load(notes);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "解析失败：" + ex.Message, "MIDI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            midiPath = path;
            lblMidiFile.Text = $"{System.IO.Path.GetFileName(midiPath)}（{follow.Total} 音符，{follow.Mapped} 个有灯）";
            int pend;
            lblNext.Text = "下一按：" + follow.NextHintText(out pend);
            lblStats.Text = "命中 0 · 错过 0 · 误按 0";
            progFollow.Value = 0;
            lblStatus.Text = $"  已载入 {System.IO.Path.GetFileName(midiPath)}：共 {follow.Total} 音符，可点亮 {follow.Mapped} 个";
        }

        // ══ 跟弹：开始 / 停止 ══
        void btnPlayFollow_Click(object sender, EventArgs e)
        {
            if (follow.Total == 0) { lblStatus.Text = "  先打开一个 MIDI 文件"; return; }
            if (!dev.IsOpen) { lblStatus.Text = "  键盘没连上，灯提示无法显示（声音仍可练）"; }

            if (!synth.Open()) lblStatus.Text = "  找不到 MIDI 合成器，只能看灯不发声";

            SyncFollowOptions();
            follow.Start();
            followActive = true;
            lit.Clear();
            lastFrameMs = Environment.TickCount64;
            ActiveControl = null;          // 焦点离开按钮，按键不会误触
            lblStatus.Text = $"  跟弹开始（{synth.DeviceName}）：黄=要按 · 绿=对 · 红=错";
        }

        void btnStopFollow_Click(object sender, EventArgs e)
        {
            StopFollow();
            lblStatus.Text = "  跟弹已停止";
        }

        void StopFollow()
        {
            followActive = false;
            follow.Stop();
            synth.AllNotesOff();
            if (dev.IsOpen)
            {
                dev.Fill(0, 0, 0);
                dev.Flush();
                RefreshKeyButtons();
            }
        }

        void SyncFollowOptions()
        {
            follow.AdvanceMs = (int)numAdvance.Value;
            follow.WaitMode = chkWait.Checked;
            follow.AutoDemo = chkDemo.Checked;
            follow.SoundOnHit = chkSoundHit.Checked;
        }

        void chkFollowOpt_CheckedChanged(object sender, EventArgs e)
        {
            if (follow == null) return;
            SyncFollowOptions();
        }

        void FlashStatus(string text)
        {
            lblStatus.Text = text;
        }

        // ══ 跟弹：每帧推进 + 渲染灯 ══
        void FollowTick()
        {
            long now = Environment.TickCount64;
            double dt = Math.Max(0, now - lastFrameMs);
            lastFrameMs = now;
            if (dt > 200) dt = 200;                 // 界面卡顿时不要跳帧太远

            follow.Advance(dt);

            RenderFollowLights();

            int pend;
            lblNext.Text = "下一按：" + follow.NextHintText(out pend);
            lblStats.Text = $"命中 {follow.Hit} · 错过 {follow.Miss} · 误按 {follow.WrongPress}";
            int v = (int)(follow.Progress * progFollow.Maximum);
            if (v < progFollow.Minimum) v = progFollow.Minimum;
            if (v > progFollow.Maximum) v = progFollow.Maximum;
            progFollow.Value = v;

            if (!follow.Running)
            {
                followActive = false;
                lblStatus.Text = $"  本曲结束：命中 {follow.Hit} · 错过 {follow.Miss} · 误按 {follow.WrongPress}（正确率 {(follow.Hit + follow.Miss == 0 ? 0 : follow.Hit * 100.0 / (follow.Hit + follow.Miss)):0.0}%）";
            }
        }

        void RenderFollowLights()
        {
            if (!dev.IsOpen) return;

            for (int idx = 1; idx <= 103; idx++)
            {
                var (packet, slot) = SlotOf(idx);
                Color target = Color.Black;
                bool on = follow.TryGetColor(idx, out var c);
                if (on) target = Scaled(c, brightness);

                var (r, g, b) = dev.GetSlot(packet, slot);
                if (r != target.R || g != target.G || b != target.B)
                {
                    dev.SetSlot(packet, slot, target.R, target.G, target.B);
                    PaintKeyButtons(idx, target);
                }
            }
            dev.FlushDirty();
        }

        // ══ 瀑布流小游戏 ══
        void btnGame_Click(object sender, EventArgs e)
        {
            if (game != null && !game.IsDisposed) { game.Activate(); return; }
            if (!dev.IsOpen)
            {
                lblStatus.Text = "  先连上键盘：瀑布流要靠键盘钩子吃按键、用键盘灯提示";
                return;
            }

            // 游戏自己发声，避免和"键盘当 MIDI 键盘"重复出声
            if (kbdMidi.IsOpen)
            {
                cmbMidiOut.SelectedIndexChanged -= cmbMidiOut_SelectedIndexChanged;
                cmbMidiOut.SelectedIndex = 0;          // （不使用）
                cmbMidiOut.SelectedIndexChanged += cmbMidiOut_SelectedIndexChanged;
                ToggleMidiOut(-1);
            }
            StopFollow();

            game = new GameForm(GameSetKey, GameFlush, GameClearAll);
            game.FormClosed += (s2, e2) => game = null;
            game.Show(this);
            if (!string.IsNullOrEmpty(midiPath)) game.LoadMidi(midiPath);
            lblStatus.Text = "  瀑布流已打开：音符落到底线时按下对应键，键盘灯同步提示";
        }

        // 口袋吉他已拆成独立工程：windows\PocketGuitar（PocketGuitar.exe，自己连 T98 点灯）
        // 主窗不再内置这个窗口，避免两份代码各改一半。

        // 游戏把每个键的颜色交回来，统一在这里写设备和键帽（避免两处写同一个 HID 通道）
        void GameSetKey(int idx, Color c)
        {
            if (idx <= 0 || !dev.IsOpen) return;
            var (packet, slot) = SlotOf(idx);
            dev.SetSlot(packet, slot, c.R, c.G, c.B);
            PaintKeyButtons(idx, c);
        }

        void GameFlush()
        {
            if (dev.IsOpen) dev.FlushDirty();
        }

        void GameClearAll()
        {
            if (!dev.IsOpen) return;
            dev.Fill(0, 0, 0);
            dev.Flush();
            RefreshKeyButtons();
        }

        // ── 按键：钩子队列由定时器消费 ──
        void timerPump_Tick(object sender, EventArgs e)
        {
            while (KeyHook.Queue.TryDequeue(out var code))
            {
                bool isUp = (code & KeyHook.UpFlag) != 0;
                string name = KeyHook.VkToName(code);
                int idx = IdxOfName(name);
                KeyDebug(code, name, idx);

                // 瀑布流打开时按键全部交给游戏窗口（不再走点灯/MIDI/计数）
                if (game != null && !game.IsDisposed)
                {
                    if (idx > 0) game.HandleKey(idx, isUp);
                    continue;
                }

                // 抬起只用来发 NoteOff，不参与点灯、计数、跟弹判定
                if (isUp)
                {
                    if (idx > 0) MidiKeyUp(idx);
                    continue;
                }

                if (idx > 0) MidiKeyDown(idx, name);

                if (followActive && idx > 0)
                {
                    follow.Press(KeySoundMap.MainKeyOf(idx));    // 同音多键（A 与 , 等）折算成主键再判定
                    continue;
                }

                if (!countMode || targetIdx < 0) continue;
                if (idx != targetIdx) continue;
                PressCounted();
            }

            if (followActive) FollowTick();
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
            if (game != null && !game.IsDisposed) game.Close();
            KeyHook.Uninstall();
            kbdMidi.Close();
            synth.Dispose();
            dev.Close();
            base.OnFormClosing(e);
        }

        // 跟弹时按键是"乐器"：Enter / 空格 / Tab 不能被窗口按钮吃掉（否则会误触按钮）
        protected override bool ProcessDialogKey(Keys keyData)
        {
            if (followActive) return false;
            return base.ProcessDialogKey(keyData);
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (followActive && msg.Msg == 0x0100) return true;   // WM_KEYDOWN：只给底层钩子用
            return base.ProcessCmdKey(ref msg, keyData);
        }
    }
}
