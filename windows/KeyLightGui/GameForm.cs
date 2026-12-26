using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Reflection;
using System.Windows.Forms;

namespace KeyLightGui
{
    /// <summary>
    /// 瀑布流弹奏小游戏（借鉴 Embers 的瀑布流显示）：音符从上方落到判定线，落到底线时按下对应的物理键。
    /// 界面控件都在 GameForm.Designer.cs 里（可以在 VS 设计器打开），只有 panelBoard 里的下落画面用 Paint 画动画。
    /// </summary>
    public partial class GameForm : Form
    {
        readonly GameEngine game = new GameEngine();
        readonly GsSynth synth = new GsSynth();

        // 灯光交给主窗口统一写设备（避免两处同时写同一个 HID 通道）
        readonly Action<int, Color> setKeyLight;
        readonly Action flushLights;
        readonly Action clearLights;

        sealed class Fx
        {
            public string Text;
            public int Lvl;
            public double At;       // 音乐时间
            public int Col;
        }

        readonly List<Fx> fx = new List<Fx>();
        readonly Dictionary<int, List<GameEngine.Note>> byColumn = new Dictionary<int, List<GameEngine.Note>>();
        Dictionary<int, Color> litNow = new Dictionary<int, Color>();

        long lastTick;
        double lightAcc;
        int lastCol = -1;
        string midiPath;

        static readonly Color CPerfect = Color.FromArgb(255, 210, 63);
        static readonly Color CGreat = Color.FromArgb(63, 211, 192);
        static readonly Color CGood = Color.FromArgb(90, 169, 255);
        static readonly Color CMiss = Color.FromArgb(255, 77, 77);
        static readonly Color CYellow = Color.FromArgb(255, 200, 0);
        static readonly Color CGreen = Color.FromArgb(0, 210, 90);
        static readonly Color CRed = Color.FromArgb(255, 60, 60);

        public GameForm(Action<int, Color> setKey, Action flush, Action clearAll)
        {
            setKeyLight = setKey;
            flushLights = flush;
            clearLights = clearAll;

            InitializeComponent();
            DoubleBuffered = true;
            // Panel 的 DoubleBuffered 是 protected，这里用反射打开，避免下落画面闪
            try
            {
                typeof(Control).GetProperty("DoubleBuffered", BindingFlags.Instance | BindingFlags.NonPublic)
                               ?.SetValue(panelBoard, true);
            }
            catch { }

            game.Judged += OnJudged;
            game.Finish += OnFinish;
            game.SoundOn += (note, vel) => { synth.NoteOn(note, vel); };
            game.SoundOff += note => synth.NoteOff(note);

            game.Speed = (double)numSpeed.Value;
            game.DemoVoice = chkDemo.Checked;
            cmbMode.SelectedIndex = 0;          // 默认键盘视图

            lastTick = Environment.TickCount64;
            timerGame.Start();
        }

        /// <summary>主窗口把手里的谱子送过来（没有就留空）。</summary>
        public void LoadMidi(string path)
        {
            if (string.IsNullOrEmpty(path) || !System.IO.File.Exists(path)) return;
            try
            {
                var notes = Smf.Load(path);
                game.Load(notes);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "解析失败：" + ex.Message, "MIDI", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            midiPath = path;
            BuildColumnIndex();
            fx.Clear();
            litNow.Clear();
            lblSong.Text = $"{System.IO.Path.GetFileName(path)}（{game.Total} 音符 / {game.KeyCount} 个有键）";
            lblJudge.Text = "准备";
            lblJudge.ForeColor = CPerfect;
            lblHint.Text = "已载入，点「▶ 开始」：音符落到底线时按下对应的键";
            UpdateHud();
        }

        void BuildColumnIndex()
        {
            byColumn.Clear();
            foreach (var n in game.Notes)
            {
                if (!game.ColumnOf.TryGetValue(n.Number, out var col)) continue;
                if (!byColumn.TryGetValue(col, out var list)) byColumn[col] = list = new List<GameEngine.Note>();
                list.Add(n);
            }
        }

        // ── 按键：由主窗口的键盘钩子转发进来 ──
        public void HandleKey(int keyIndex, bool up)
        {
            if (keyIndex <= 0 || up) return;
            int note = KeySoundMap.NoteOf(keyIndex);
            if (note < 0) return;

            int mainNote = KeySoundMap.NoteOf(KeySoundMap.MainKeyOf(keyIndex));
            if (game.ColumnOf.TryGetValue(mainNote, out var col)) lastCol = col;

            game.Press(keyIndex);
        }

        // ── 判定反馈 ──
        void OnJudged(GameEngine.Note note, int lvl)
        {
            int col = lastCol;
            if (note != null && game.ColumnOf.TryGetValue(note.Number, out var c)) col = c;

            string text = lvl == GameEngine.JPerfect ? "PERFECT"
                        : lvl == GameEngine.JGreat ? "GREAT"
                        : lvl == GameEngine.JGood ? "GOOD"
                        : lvl == GameEngine.JMiss ? "MISS"
                        : "X";

            fx.Add(new Fx { Text = text, Lvl = lvl, At = game.Clock, Col = Math.Max(0, col) });
            lblJudge.Text = text;
            lblJudge.ForeColor = ColorOf(lvl);
        }

        static Color ColorOf(int lvl) =>
            lvl == GameEngine.JPerfect ? CPerfect :
            lvl == GameEngine.JGreat ? CGreat :
            lvl == GameEngine.JGood ? CGood :
            lvl == GameEngine.JMiss ? CMiss : Color.FromArgb(150, 158, 170);

        void OnFinish()
        {
            synth.AllNotesOff();
            lblJudge.Text = "结束";
            lblJudge.ForeColor = CPerfect;
            lblPauseReset();
        }

        void lblPauseReset()
        {
            btnPause.Text = "⏸ 暂停";
        }

        // ── 按钮 ──
        void btnOpenMidi_Click(object sender, EventArgs e)
        {
            using var dlg = new OpenFileDialog
            {
                Title = "选择 MIDI 文件",
                Filter = "MIDI 文件 (*.mid;*.midi)|*.mid;*.midi|所有文件 (*.*)|*.*"
            };
            if (dlg.ShowDialog(this) != DialogResult.OK) return;
            LoadMidi(dlg.FileName);
        }

        void btnStart_Click(object sender, EventArgs e)
        {
            if (game.Total == 0)
            {
                lblHint.Text = "先打开一个 MIDI 文件";
                return;
            }
            if (!synth.IsOpen) synth.Open();
            game.Speed = (double)numSpeed.Value;
            game.DemoVoice = chkDemo.Checked;
            game.Start();
            fx.Clear();
            lastCol = -1;
            lblPauseReset();
            lastTick = Environment.TickCount64;
            lblHint.Text = "开始！音符落到底线时按下对应的键";
        }

        void btnPause_Click(object sender, EventArgs e)
        {
            if (!game.Running || game.Finished) return;
            if (game.Paused) { game.Resume(); btnPause.Text = "⏸ 暂停"; }
            else { game.Pause(); btnPause.Text = "▶ 继续"; }
        }

        void btnStop_Click(object sender, EventArgs e)
        {
            game.Stop();
            game.Reset();
            fx.Clear();
            litNow.Clear();
            ClearBoardLights();
            lblJudge.Text = "准备";
            lblJudge.ForeColor = CPerfect;
            lblPauseReset();
            lblHint.Text = "已重置，点「▶ 开始」";
            UpdateHud();
        }

        void numSpeed_ValueChanged(object sender, EventArgs e)
        {
            game.Speed = (double)numSpeed.Value;
        }

        void chkDemo_CheckedChanged(object sender, EventArgs e)
        {
            game.DemoVoice = chkDemo.Checked;
        }

        /// <summary>切换视图：键盘（T98 键位）/ 钢琴 88 键 / 吉他 6 弦。判定和点灯不受影响，只换显示。</summary>
        void cmbMode_SelectedIndexChanged(object sender, EventArgs e)
        {
            if (cmbMode.SelectedIndex < 0) return;
            game.SetMode((GameEngine.ViewMode)cmbMode.SelectedIndex);
            BuildColumnIndex();
            fx.Clear();
            lastCol = -1;
            ClearBoardLights();
            panelBoard.Invalidate();
            if (game.Total > 0) lblHint.Text = $"已切到「{cmbMode.Text}」视图：音符落到底线时按对应的键";
        }

        // ── 每帧 ──
        void timerGame_Tick(object sender, EventArgs e)
        {
            long now = Environment.TickCount64;
            double dt = now - lastTick;
            lastTick = now;
            if (dt < 0) dt = 0;

            if (game.Running) game.Advance(dt);

            // 飘字过期（按音乐时间）
            fx.RemoveAll(f => game.Clock - f.At > 430 || game.Clock < f.At - 10);

            lightAcc += dt;
            if (lightAcc >= 110)
            {
                lightAcc = 0;
                UpdateLights();
            }

            UpdateHud();
            panelBoard.Invalidate();
        }

        void UpdateHud()
        {
            lblCombo.Text = "COMBO " + game.Combo;
            lblScore.Text = game.Score.ToString("N0");
            lblAcc.Text = game.JudgeCount == 0 ? "准确率 --" : $"准确率 {game.Accuracy * 100:0.0}%";
            lblStats.Text = $"P {game.Perfect} · G {game.Great} · 好 {game.Good} · 错 {game.Miss} · 误按 {game.Wrong}";

            if (game.Finished)
            {
                lblHint.Text = $"本曲结束：{game.Rank} 级 · 分数 {game.Score} · 最大连击 {game.MaxCombo}　按「■ 重来」再弹一次";
                return;
            }
            if (!game.Running)
            {
                if (string.IsNullOrEmpty(midiPath)) lblHint.Text = "打开谱子后点开始：音符落到底线时按下对应的键";
                return;
            }

            var next = game.NextNote();
            if (next == null) { lblHint.Text = "最后一段，撑住"; return; }
            var key = GameEngine.KeyLabelOf(next.Number);
            double left = (next.StartMs - game.Clock) / 1000.0;
            lblHint.Text = left > 0
                ? $"下一按：{key}　·　{KeySoundMap.NoteName(next.Number)}　·　还有 {left:0.0}s"
                : $"现在该按：{key}　·　{KeySoundMap.NoteName(next.Number)}";
        }

        void ClearBoardLights()
        {
            foreach (var kv in litNow) setKeyLight?.Invoke(kv.Key, Color.Black);
            litNow.Clear();
            flushLights?.Invoke();
        }

        void UpdateLights()
        {
            var want = new Dictionary<int, Color>();
            foreach (var n in game.Notes)
            {
                if (n.KeyIndex <= 0) continue;
                Color? c = null;
                if ((n.Judge == GameEngine.JPerfect || n.Judge == GameEngine.JGreat || n.Judge == GameEngine.JGood)
                    && game.Clock - n.JudgeMs < 260) c = CGreen;
                else if (n.Judge == GameEngine.JMiss && game.Clock - n.JudgeMs < 340) c = CRed;
                else if (n.Judge == GameEngine.JNone && game.Clock >= n.StartMs - 420 && game.Clock <= n.EndMs + 180) c = CYellow;

                if (c == null) continue;
                var cc = c.Value;
                if (!want.TryGetValue(n.KeyIndex, out var old) || Rank(cc) > Rank(old)) want[n.KeyIndex] = cc;
            }

            foreach (var kv in want)
                if (!litNow.TryGetValue(kv.Key, out var old) || old != kv.Value)
                    setKeyLight?.Invoke(kv.Key, kv.Value);

            foreach (var kv in litNow)
                if (!want.ContainsKey(kv.Key)) setKeyLight?.Invoke(kv.Key, Color.Black);

            litNow = want;
            flushLights?.Invoke();
        }

        static int Rank(Color c) =>
            c == CGreen ? 3 : c == CRed ? 2 : c == CYellow ? 1 : 0;

        // ══ 画面 ══
        void panelBoard_Paint(object sender, PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            int W = panelBoard.Width, H = panelBoard.Height;
            if (W <= 0 || H <= 0) return;

            using (var bg = new LinearGradientBrush(new Rectangle(0, 0, W, H),
                       Color.FromArgb(14, 16, 22), Color.FromArgb(26, 31, 42), 90f))
                g.FillRectangle(bg, 0, 0, W, H);

            int cols = game.Columns.Length;
            if (cols == 0)
            {
                DrawCenterText(g, W, H, "打开一个 MIDI 文件，然后点「▶ 开始」", Color.FromArgb(150, 158, 170), 12f);
                return;
            }

            double[] cx, cw;
            LayoutColumns(W, out cx, out cw);
            int judgeY = H - 96;
            double ppm = game.PxPerMs;

            // 列底色（隔列提亮一点，方便看竖列；钢琴/吉他不隔列，靠键位本身分辨）
            if (game.Mode == GameEngine.ViewMode.Keyboard)
            {
                for (int c = 0; c < cols; c++)
                {
                    if (c % 2 == 1)
                        using (var sb = new SolidBrush(Color.FromArgb(10, 255, 255, 255)))
                            g.FillRectangle(sb, (float)cx[c], 0, (float)cw[c], judgeY + 2);
                }
            }
            else if (game.Mode == GameEngine.ViewMode.Guitar)
            {
                // 吉他：每根弦一条纵线
                using var sp = new Pen(Color.FromArgb(45, 255, 255, 255), 1f);
                for (int c = 1; c < cols; c++)
                    g.DrawLine(sp, (float)cx[c], 0, (float)cx[c], judgeY);
            }
            else
            {
                // 钢琴：黑键列压暗一条，模仿真实琴键的凹凸
                for (int c = 0; c < cols; c++)
                {
                    if (!GameEngine.IsBlackNote(game.Columns[c])) continue;
                    using var sb = new SolidBrush(Color.FromArgb(16, 0, 0, 0));
                    g.FillRectangle(sb, (float)cx[c], 0, (float)cw[c], judgeY + 2);
                }
            }

            // 秒刻度（每 1 秒一条淡线，跟着音符一起流）
            using (var secPen = new Pen(Color.FromArgb(40, 255, 255, 255), 1f))
            {
                double fromSec = Math.Floor(game.Clock / 1000.0);
                for (int k = 0; k < 30; k++)
                {
                    double t = (fromSec + k) * 1000.0;
                    float y = (float)(judgeY - (t - game.Clock) * ppm);
                    if (y < 0 || y > judgeY) continue;
                    g.DrawLine(secPen, 0, y, W, y);
                }
            }

            // 音符
            foreach (var n in game.Notes)
            {
                if (!game.ColumnOf.TryGetValue(n.Number, out var ci)) continue;

                float y = (float)(judgeY - (n.StartMs - game.Clock) * ppm);
                float h = (float)Math.Max(10, n.DurMs * ppm);
                if (y > H || y + h < 0) continue;

                // 还没判的块落到底线就停住（不压到下面的键带），错过了才继续掉下去
                if (n.Judge == GameEngine.JNone)
                {
                    if (y > judgeY) continue;
                    if (y + h > judgeY) h = Math.Max(4, judgeY - y);
                }

                float x = (float)(cx[ci] + cw[ci] * 0.06);
                float w = (float)(cw[ci] * 0.88);
                if (w < 4) { w = 4; x = (float)cx[ci]; }

                bool hit = n.Judge == GameEngine.JPerfect || n.Judge == GameEngine.JGreat || n.Judge == GameEngine.JGood;
                if (hit)
                {
                    // 命中：音符消失，只留判定线上的爆炸圈
                    double age = game.Clock - n.JudgeMs;
                    if (age >= 0 && age < 220)
                    {
                        float r = (float)(10 + age * 0.35);
                        var c = ColorOf(n.Judge);
                        using var pen = new Pen(Color.FromArgb((int)(160 * (1 - age / 220)), c), 3f);
                        g.DrawEllipse(pen, x + w / 2 - r, judgeY - r, r * 2, r * 2);
                    }
                    continue;
                }

                Color fill = n.Judge == GameEngine.JMiss
                    ? Color.FromArgb(140, 255, 70, 70)
                    : NoteColor(n.Number);
                Color edge = n.Judge == GameEngine.JMiss
                    ? Color.FromArgb(255, 130, 130)
                    : Lighten(fill);

                using (var path = RoundRect(new RectangleF(x, y, w, h), 5f))
                {
                    using (var br = new SolidBrush(fill)) g.FillPath(br, path);
                    using (var pn = new Pen(edge, 1.6f)) g.DrawPath(pn, path);
                }

                // 块够大就写上"该按的键"，吉他模式额外写品号
                if (w >= 13 && h >= 12)
                {
                    string label = BlockLabel(n.Number);
                    if (w < 34) label = ShortKey(label);
                    if (!string.IsNullOrEmpty(label))
                    {
                        float fs = Math.Min(10f, (float)(w / 1.9));
                        if (fs < 5.5f) fs = 5.5f;
                        using var f = new Font("Microsoft YaHei UI", fs, FontStyle.Bold);
                        using var br = new SolidBrush(Color.FromArgb(235, 255, 255, 255));
                        using var sf = new StringFormat
                        {
                            Alignment = StringAlignment.Center,
                            LineAlignment = StringAlignment.Center,
                            FormatFlags = StringFormatFlags.NoWrap
                        };
                        g.DrawString(label, f, br, new RectangleF(x, y, w, h), sf);
                    }
                }
            }

            // 判定线 + 上方辉光
            using (var glow = new LinearGradientBrush(new Rectangle(0, judgeY - 30, W, 30),
                       Color.FromArgb(0, 120, 220, 255), Color.FromArgb(70, 120, 220, 255), 90f))
            {
                g.FillRectangle(glow, 0, judgeY - 30, W, 30);
            }
            using (var line = new Pen(Color.FromArgb(230, 130, 225, 255), 2.4f))
                g.DrawLine(line, 0, judgeY, W, judgeY);

            // 底部键位带：按模式画 T98 键帽 / 88 键钢琴 / 6 根弦
            int bandTop = judgeY + 8;
            int bandH = H - bandTop - 6;
            if (bandH > 10)
            {
                if (game.Mode == GameEngine.ViewMode.Piano) DrawBandPiano(g, bandTop, bandH, cx, cw);
                else if (game.Mode == GameEngine.ViewMode.Guitar) DrawBandGuitar(g, bandTop, bandH, cx, cw);
                else DrawBandKeyboard(g, bandTop, bandH, cx, cw);
            }

            // 飘字
            foreach (var f in fx)
            {
                double age = game.Clock - f.At;
                if (age < 0 || age > 430) continue;
                float alpha = (float)(1 - age / 430.0);
                var c = ColorOf(f.Lvl);
                int fc = cx.Length == 0 ? 0 : Math.Max(0, Math.Min(f.Col, cx.Length - 1));
                float fxp = cx.Length == 0 ? W / 2f : (float)(cx[fc] + cw[fc] / 2);
                float fy = judgeY - 40 - (float)(age * 0.30);
                using var font = new Font("Microsoft YaHei UI", 13f, FontStyle.Bold);
                using var back = new SolidBrush(Color.FromArgb((int)(220 * alpha), 10, 10, 12));
                using var fore = new SolidBrush(Color.FromArgb((int)(255 * alpha), c));
                var sz = g.MeasureString(f.Text, font);
                g.DrawString(f.Text, font, back, fxp - sz.Width / 2 + 1.5f, fy + 1.5f);
                g.DrawString(f.Text, font, fore, fxp - sz.Width / 2, fy);
            }

            // 顶部进度细条 + 时间
            using (var pb = new SolidBrush(Color.FromArgb(30, 255, 255, 255)))
                g.FillRectangle(pb, 0, 0, W, 3);
            using (var pb = new SolidBrush(Color.FromArgb(200, 0, 200, 255)))
                g.FillRectangle(pb, 0, 0, (float)(W * game.Progress), 3);

            string timeText = $"{Mmss(game.Clock)} / {Mmss(game.MaxMs)}";
            using (var f = new Font("Consolas", 10f, FontStyle.Bold))
            using (var br = new SolidBrush(Color.FromArgb(200, 255, 255, 255)))
                g.DrawString(timeText, f, br, 10, 8);

            // 开始前倒计时
            if (game.Running && game.Clock < 0)
            {
                int sec = (int)Math.Ceiling(-game.Clock / 1000.0);
                DrawCenterText(g, W, judgeY / 2, $"{sec}", Color.FromArgb(255, 200, 0), 42f);
            }

            // 结算
            if (game.Finished) DrawResult(g, W, H, judgeY);
        }

        // ── 列几何 & 三种底部视图 ──

        /// <summary>按当前模式算每列的横向位置与宽度。钢琴模式黑白键宽度不同，其余等宽。</summary>
        void LayoutColumns(int W, out double[] cx, out double[] cw)
        {
            int n = game.Columns.Length;
            cx = new double[n];
            cw = new double[n];
            if (n == 0) return;

            if (game.Mode == GameEngine.ViewMode.Piano)
            {
                int whites = 0;
                for (int i = 0; i < n; i++) if (!GameEngine.IsBlackNote(game.Columns[i])) whites++;
                if (whites <= 0) whites = 1;
                double bw = W / (double)whites;
                int wi = 0;
                for (int i = 0; i < n; i++)
                {
                    if (!GameEngine.IsBlackNote(game.Columns[i]))
                    {
                        cx[i] = wi * bw;
                        cw[i] = bw;
                        wi++;
                    }
                    else
                    {
                        double half = bw * 0.34;
                        cx[i] = wi * bw - half;      // 黑键压在前一个白键右缘
                        cw[i] = half * 2;
                    }
                }
                return;
            }

            double colW = W / (double)n;
            for (int i = 0; i < n; i++) { cx[i] = i * colW; cw[i] = colW; }
        }

        /// <summary>块上写什么：键盘/钢琴写键名，吉他写"品 · 键"。</summary>
        string BlockLabel(int note)
        {
            string key = GameEngine.KeyLabelOf(note);
            if (game.Mode == GameEngine.ViewMode.Guitar)
            {
                string fret = game.FretOf.TryGetValue(note, out var f) ? (f <= 0 ? "空弦" : f + " 品") : "";
                if (string.IsNullOrEmpty(key)) return fret;
                return string.IsNullOrEmpty(fret) ? key : fret + " · " + key;
            }
            return key;
        }

        /// <summary>窄格子里显示用的短键名（Enter/Backspace 这类长名换符号，避免换行挤成一列）。</summary>
        static string ShortKey(string k)
        {
            if (string.IsNullOrEmpty(k) || k.Length <= 2) return k ?? "";
            switch (k)
            {
                case "Enter": return "↵";
                case "Backspace": return "⌫";
                case "Shift": return "⇧";
                case "Ctrl": return "⌃";
                case "Alt": return "⎇";
                case "Tab": return "⇥";
                case "Space": return "␣";
                case "CapsLock": return "⇪";
                case "Esc": return "⎋";
                case "Delete": return "⌦";
                default: return k.Substring(0, 2);
            }
        }

        /// <summary>列状态对应的配色：3 命中绿 / 1 待按黄 / 2 错过红 / 0 原色。</summary>
        void StateColors(int state, Color normal, Color normalEdge, out Color fill, out Color line)
        {
            if (state == 3) { fill = CGreen; line = Color.FromArgb(190, 255, 220); }
            else if (state == 1) { fill = CYellow; line = Color.FromArgb(255, 240, 190); }
            else if (state == 2) { fill = CRed; line = Color.FromArgb(255, 190, 190); }
            else { fill = normal; line = normalEdge; }
        }

        /// <summary>键盘模式：底部每个列一个 T98 键帽。</summary>
        void DrawBandKeyboard(Graphics g, int bandTop, int bandH, double[] cx, double[] cw)
        {
            for (int c = 0; c < game.Columns.Length; c++)
            {
                int state = ColumnState(c);
                StateColors(state, Color.FromArgb(40, 44, 54), Color.FromArgb(64, 70, 84), out var kc, out var ke);
                float bx = (float)cx[c] + 1;
                float bw = (float)cw[c] - 2;
                if (bw < 2) bw = 2;
                using (var path = RoundRect(new RectangleF(bx, bandTop, bw, bandH), 4f))
                {
                    using (var br = new SolidBrush(kc)) g.FillPath(br, path);
                    using (var pn = new Pen(ke, 1f)) g.DrawPath(pn, path);
                }

                string label = GameEngine.KeyLabelOf(game.Columns[c]);
                if (string.IsNullOrEmpty(label) || bw < 12) continue;
                if (bw < 20 && label.Length > 1) label = label.Substring(0, 1);
                using var f = new Font("Microsoft YaHei UI", bw >= 24 ? 9f : 7f, FontStyle.Bold);
                using var brText = new SolidBrush(state > 0 ? Color.FromArgb(20, 20, 20) : Color.FromArgb(190, 196, 206));
                var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
                g.DrawString(label, f, brText, new RectangleF(bx, bandTop, bw, bandH), sf);
            }
        }

        /// <summary>钢琴模式：底部画一架 88 键钢琴（白键 + 叠在上面的黑键），键面写对应物理键名。</summary>
        void DrawBandPiano(Graphics g, int bandTop, int bandH, double[] cx, double[] cw)
        {
            int n = game.Columns.Length;

            // 白键
            for (int c = 0; c < n; c++)
            {
                if (GameEngine.IsBlackNote(game.Columns[c])) continue;
                int state = ColumnState(c);
                StateColors(state, Color.FromArgb(230, 233, 239), Color.FromArgb(150, 156, 166), out var kc, out var ke);
                float bx = (float)cx[c] + 0.5f;
                float bw = (float)cw[c] - 1f;
                if (bw < 2) bw = 2;
                using (var path = RoundRect(new RectangleF(bx, bandTop, bw, bandH), 3f))
                {
                    using (var br = new SolidBrush(kc)) g.FillPath(br, path);
                    using (var pn = new Pen(ke, 1f)) g.DrawPath(pn, path);
                }

                string label = ShortKey(GameEngine.KeyLabelOf(game.Columns[c]));
                if (string.IsNullOrEmpty(label) || bw < 9) continue;
                using var f = new Font("Microsoft YaHei UI", bw >= 22 ? 8f : 6.5f, FontStyle.Bold);
                using var brText = new SolidBrush(Color.FromArgb(70, 74, 84));
                using var sf = new StringFormat
                {
                    Alignment = StringAlignment.Center,
                    LineAlignment = StringAlignment.Far,
                    FormatFlags = StringFormatFlags.NoWrap
                };
                g.DrawString(label, f, brText, new RectangleF(bx, bandTop, bw, bandH - 5), sf);
            }

            // 黑键（矮一截，压在白键上）
            for (int c = 0; c < n; c++)
            {
                if (!GameEngine.IsBlackNote(game.Columns[c])) continue;
                int state = ColumnState(c);
                StateColors(state, Color.FromArgb(28, 30, 36), Color.FromArgb(8, 10, 14), out var kc, out var ke);
                float hh = bandH * 0.62f;
                float bx = (float)cx[c] + 0.5f;
                float bw = (float)cw[c] - 1f;
                if (bw < 3) bw = 3;
                using (var path = RoundRect(new RectangleF(bx, bandTop, bw, hh), 3f))
                {
                    using (var br = new SolidBrush(kc)) g.FillPath(br, path);
                    using (var pn = new Pen(ke, 1f)) g.DrawPath(pn, path);
                }

                string label = ShortKey(GameEngine.KeyLabelOf(game.Columns[c]));
                if (string.IsNullOrEmpty(label) || bw < 11) continue;
                using var f = new Font("Microsoft YaHei UI", 6.5f, FontStyle.Bold);
                using var brText = new SolidBrush(Color.FromArgb(230, 236, 246));
                using var sf = new StringFormat
                {
                    Alignment = StringAlignment.Center,
                    LineAlignment = StringAlignment.Near,
                    FormatFlags = StringFormatFlags.NoWrap
                };
                g.DrawString(label, f, brText, new RectangleF(bx, bandTop + 4, bw, hh), sf);
            }
        }

        /// <summary>吉他模式：底部 6 个弦块，写弦名 + 此刻该按的品数与键名。</summary>
        void DrawBandGuitar(Graphics g, int bandTop, int bandH, double[] cx, double[] cw)
        {
            for (int c = 0; c < game.Columns.Length; c++)
            {
                int state = ColumnState(c);
                StateColors(state, Color.FromArgb(40, 44, 54), Color.FromArgb(64, 70, 84), out var kc, out var ke);
                float bx = (float)cx[c] + 2;
                float bw = (float)cw[c] - 4;
                if (bw < 3) bw = 3;
                using (var path = RoundRect(new RectangleF(bx, bandTop, bw, bandH), 4f))
                {
                    using (var br = new SolidBrush(kc)) g.FillPath(br, path);
                    using (var pn = new Pen(ke, 1f)) g.DrawPath(pn, path);
                }

                using (var fName = new Font("Microsoft YaHei UI", 8f, FontStyle.Regular))
                using (var brName = new SolidBrush(state > 0 ? Color.FromArgb(30, 32, 40) : Color.FromArgb(160, 168, 180)))
                    g.DrawString(GameEngine.OpenStringName[c], fName, brName, bx + 6, bandTop + 6);

                string cur = GuitarCellText(c);
                if (string.IsNullOrEmpty(cur)) continue;
                using var fBig = new Font("Microsoft YaHei UI", 11f, FontStyle.Bold);
                using var brBig = new SolidBrush(state > 0 ? Color.FromArgb(25, 27, 34) : Color.FromArgb(228, 234, 244));
                var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
                g.DrawString(cur, fBig, brBig, new RectangleF(bx, bandTop, bw, bandH), sf);
            }
        }

        /// <summary>某根弦上"最近该按"的音，写成「3 品 · K」。</summary>
        string GuitarCellText(int col)
        {
            if (!byColumn.TryGetValue(col, out var list)) return "";
            GameEngine.Note best = null;
            foreach (var n in list)
            {
                if (n.Judge != GameEngine.JNone || n.KeyIndex <= 0) continue;
                if (best == null || n.StartMs < best.StartMs) best = n;
            }
            if (best == null) return "";
            string key = GameEngine.KeyLabelOf(best.Number);
            string fret = game.FretOf.TryGetValue(best.Number, out var f) ? (f <= 0 ? "空弦" : f + " 品") : "";
            return string.IsNullOrEmpty(key) ? fret : fret + " · " + key;
        }

        /// <summary>列状态：3 命中 / 1 待按 / 2 错过 / 0 空闲。</summary>
        int ColumnState(int col)
        {
            if (!byColumn.TryGetValue(col, out var list)) return 0;
            int state = 0;
            foreach (var n in list)
            {
                if (n.KeyIndex <= 0) continue;
                if ((n.Judge == GameEngine.JPerfect || n.Judge == GameEngine.JGreat || n.Judge == GameEngine.JGood)
                    && game.Clock - n.JudgeMs < 260) return 3;
                if (n.Judge == GameEngine.JMiss && game.Clock - n.JudgeMs < 340) state = Math.Max(state, 2);
                else if (n.Judge == GameEngine.JNone && game.Clock >= n.StartMs - 300 && game.Clock <= n.EndMs + 150)
                    state = Math.Max(state, 1);
            }
            return state;
        }

        void DrawResult(Graphics g, int W, int H, int judgeY)
        {
            using (var b = new SolidBrush(Color.FromArgb(200, 8, 10, 14))) g.FillRectangle(b, 0, 0, W, H);

            using var fRank = new Font("Microsoft YaHei UI", 54f, FontStyle.Bold);
            using var fMain = new Font("Microsoft YaHei UI", 13f, FontStyle.Bold);
            using var fSub = new Font("Microsoft YaHei UI", 10f, FontStyle.Regular);
            using var brGold = new SolidBrush(CPerfect);
            using var brWhite = new SolidBrush(Color.FromArgb(235, 240, 246));
            using var brGray = new SolidBrush(Color.FromArgb(160, 168, 180));

            var sf = new StringFormat { Alignment = StringAlignment.Center };
            g.DrawString(game.Rank, fRank, brGold, new RectangleF(0, 40, W, 80), sf);
            g.DrawString($"得分 {game.Score:N0}", fMain, brWhite, new RectangleF(0, 130, W, 30), sf);
            g.DrawString($"准确率 {game.Accuracy * 100:0.0}%　·　最大连击 {game.MaxCombo}", fMain, brWhite, new RectangleF(0, 164, W, 30), sf);
            g.DrawString($"PERFECT {game.Perfect}　GREAT {game.Great}　GOOD {game.Good}　MISS {game.Miss}　误按 {game.Wrong}", fSub, brGray,
                         new RectangleF(0, 198, W, 24), sf);
            g.DrawString("按「■ 重来」，或换一首谱子", fSub, brGray, new RectangleF(0, 228, W, 24), sf);
        }

        void DrawCenterText(Graphics g, int W, int H, string text, Color c, float size)
        {
            using var f = new Font("Microsoft YaHei UI", size, FontStyle.Bold);
            using var br = new SolidBrush(c);
            var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
            g.DrawString(text, f, br, new RectangleF(0, 0, W, H), sf);
        }

        static string Mmss(double ms)
        {
            if (ms < 0) ms = 0;
            int total = (int)(ms / 1000);
            return $"{total / 60}:{total % 60:00}";
        }

        static Color NoteColor(int note)
        {
            if (note < 48) return Color.FromArgb(230, 74, 163, 255);    // 低音：蓝
            if (note < 72) return Color.FromArgb(230, 60, 211, 160);    // 中音：青绿
            return Color.FromArgb(230, 176, 107, 255);                  // 高音：紫
        }

        static Color Lighten(Color c) =>
            Color.FromArgb(255, Math.Min(255, c.R + 45), Math.Min(255, c.G + 45), Math.Min(255, c.B + 45));

        static GraphicsPath RoundRect(RectangleF r, float rad)
        {
            if (r.Width < 1) r.Width = 1;
            if (r.Height < 1) r.Height = 1;
            float d = Math.Min(rad, Math.Min(r.Width, r.Height) / 2);
            var p = new GraphicsPath();
            if (d <= 1)
            {
                p.AddRectangle(r);
                return p;
            }
            p.AddArc(r.X, r.Y, d * 2, d * 2, 180, 90);
            p.AddArc(r.Right - d * 2, r.Y, d * 2, d * 2, 270, 90);
            p.AddArc(r.Right - d * 2, r.Bottom - d * 2, d * 2, d * 2, 0, 90);
            p.AddArc(r.X, r.Bottom - d * 2, d * 2, d * 2, 90, 90);
            p.CloseFigure();
            return p;
        }

        void GameForm_FormClosing(object sender, FormClosingEventArgs e)
        {
            timerGame.Stop();
            game.Stop();
            ClearBoardLights();
            synth.AllNotesOff();
            synth.Dispose();
        }

        // 打谱时按键是"乐器"：Enter / Tab / 方向键不能被窗口按钮吃掉
        protected override bool ProcessDialogKey(Keys keyData) => true;

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData) => true;
    }
}
