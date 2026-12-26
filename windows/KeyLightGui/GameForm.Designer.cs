namespace KeyLightGui
{
    partial class GameForm
    {
        /// <summary>设计器必需：控件容器。</summary>
        private System.ComponentModel.IContainer components = null;

        protected override void Dispose(bool disposing)
        {
            if (disposing && (components != null))
            {
                components.Dispose();
            }
            base.Dispose(disposing);
        }

        /// <summary>
        /// 设计器支持所需的方法：全部界面控件都在这里创建，
        /// 瀑布流画面本身由 panelBoard 的 Paint 事件绘制（无法用静态控件表现下落动画）。
        /// </summary>
        void InitializeComponent()
        {
            this.components = new System.ComponentModel.Container();
            this.panelTop = new System.Windows.Forms.Panel();
            this.btnOpenMidi = new System.Windows.Forms.Button();
            this.lblSong = new System.Windows.Forms.Label();
            this.btnStart = new System.Windows.Forms.Button();
            this.btnPause = new System.Windows.Forms.Button();
            this.btnStop = new System.Windows.Forms.Button();
            this.lblSpeed = new System.Windows.Forms.Label();
            this.numSpeed = new System.Windows.Forms.NumericUpDown();
            this.chkDemo = new System.Windows.Forms.CheckBox();
            this.lblMode = new System.Windows.Forms.Label();
            this.cmbMode = new System.Windows.Forms.ComboBox();
            this.lblJudge = new System.Windows.Forms.Label();
            this.lblCombo = new System.Windows.Forms.Label();
            this.panelBoard = new System.Windows.Forms.Panel();
            this.panelBottom = new System.Windows.Forms.Panel();
            this.lblHint = new System.Windows.Forms.Label();
            this.lblStats = new System.Windows.Forms.Label();
            this.lblScore = new System.Windows.Forms.Label();
            this.lblAcc = new System.Windows.Forms.Label();
            this.timerGame = new System.Windows.Forms.Timer(this.components);
            this.panelTop.SuspendLayout();
            ((System.ComponentModel.ISupportInitialize)(this.numSpeed)).BeginInit();
            this.panelBottom.SuspendLayout();
            this.SuspendLayout();
            // 
            // panelTop
            // 
            this.panelTop.BackColor = System.Drawing.Color.FromArgb(24, 27, 33);
            this.panelTop.Controls.Add(this.lblCombo);
            this.panelTop.Controls.Add(this.lblJudge);
            this.panelTop.Controls.Add(this.cmbMode);
            this.panelTop.Controls.Add(this.lblMode);
            this.panelTop.Controls.Add(this.chkDemo);
            this.panelTop.Controls.Add(this.numSpeed);
            this.panelTop.Controls.Add(this.lblSpeed);
            this.panelTop.Controls.Add(this.btnStop);
            this.panelTop.Controls.Add(this.btnPause);
            this.panelTop.Controls.Add(this.btnStart);
            this.panelTop.Controls.Add(this.lblSong);
            this.panelTop.Controls.Add(this.btnOpenMidi);
            this.panelTop.Dock = System.Windows.Forms.DockStyle.Top;
            this.panelTop.Location = new System.Drawing.Point(0, 0);
            this.panelTop.Name = "panelTop";
            this.panelTop.Size = new System.Drawing.Size(1280, 56);
            this.panelTop.TabIndex = 0;
            // 
            // btnOpenMidi
            // 
            this.btnOpenMidi.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);
            this.btnOpenMidi.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.btnOpenMidi.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);
            this.btnOpenMidi.Location = new System.Drawing.Point(10, 12);
            this.btnOpenMidi.Name = "btnOpenMidi";
            this.btnOpenMidi.Size = new System.Drawing.Size(108, 32);
            this.btnOpenMidi.TabIndex = 1;
            this.btnOpenMidi.Text = "打开 MIDI…";
            this.btnOpenMidi.UseVisualStyleBackColor = false;
            this.btnOpenMidi.Click += new System.EventHandler(this.btnOpenMidi_Click);
            // 
            // lblSong
            // 
            this.lblSong.AutoEllipsis = true;
            this.lblSong.ForeColor = System.Drawing.Color.FromArgb(150, 158, 170);
            this.lblSong.Location = new System.Drawing.Point(126, 20);
            this.lblSong.Name = "lblSong";
            this.lblSong.Size = new System.Drawing.Size(150, 20);
            this.lblSong.TabIndex = 2;
            this.lblSong.Text = "未选择谱子";
            // 
            // btnStart
            // 
            this.btnStart.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);
            this.btnStart.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.btnStart.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);
            this.btnStart.Location = new System.Drawing.Point(284, 12);
            this.btnStart.Name = "btnStart";
            this.btnStart.Size = new System.Drawing.Size(92, 32);
            this.btnStart.TabIndex = 3;
            this.btnStart.Text = "▶ 开始";
            this.btnStart.UseVisualStyleBackColor = false;
            this.btnStart.Click += new System.EventHandler(this.btnStart_Click);
            // 
            // btnPause
            // 
            this.btnPause.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);
            this.btnPause.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.btnPause.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);
            this.btnPause.Location = new System.Drawing.Point(382, 12);
            this.btnPause.Name = "btnPause";
            this.btnPause.Size = new System.Drawing.Size(92, 32);
            this.btnPause.TabIndex = 4;
            this.btnPause.Text = "⏸ 暂停";
            this.btnPause.UseVisualStyleBackColor = false;
            this.btnPause.Click += new System.EventHandler(this.btnPause_Click);
            // 
            // btnStop
            // 
            this.btnStop.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);
            this.btnStop.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.btnStop.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);
            this.btnStop.Location = new System.Drawing.Point(480, 12);
            this.btnStop.Name = "btnStop";
            this.btnStop.Size = new System.Drawing.Size(92, 32);
            this.btnStop.TabIndex = 5;
            this.btnStop.Text = "■ 重来";
            this.btnStop.UseVisualStyleBackColor = false;
            this.btnStop.Click += new System.EventHandler(this.btnStop_Click);
            // 
            // lblSpeed
            // 
            this.lblSpeed.ForeColor = System.Drawing.Color.FromArgb(150, 158, 170);
            this.lblSpeed.Location = new System.Drawing.Point(586, 20);
            this.lblSpeed.Name = "lblSpeed";
            this.lblSpeed.Size = new System.Drawing.Size(38, 20);
            this.lblSpeed.TabIndex = 6;
            this.lblSpeed.Text = "流速";
            // 
            // numSpeed
            // 
            this.numSpeed.BackColor = System.Drawing.Color.FromArgb(38, 41, 48);
            this.numSpeed.BorderStyle = System.Windows.Forms.BorderStyle.FixedSingle;
            this.numSpeed.DecimalPlaces = 1;
            this.numSpeed.ForeColor = System.Drawing.Color.White;
            this.numSpeed.Increment = new decimal(new int[] { 1, 0, 0, 65536 });
            this.numSpeed.Location = new System.Drawing.Point(628, 16);
            this.numSpeed.Maximum = new decimal(new int[] { 30, 0, 0, 65536 });
            this.numSpeed.Minimum = new decimal(new int[] { 3, 0, 0, 65536 });
            this.numSpeed.Name = "numSpeed";
            this.numSpeed.Size = new System.Drawing.Size(62, 24);
            this.numSpeed.TabIndex = 7;
            this.numSpeed.Value = new decimal(new int[] { 10, 0, 0, 65536 });
            this.numSpeed.ValueChanged += new System.EventHandler(this.numSpeed_ValueChanged);
            // 
            // chkDemo
            // 
            this.chkDemo.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);
            this.chkDemo.Location = new System.Drawing.Point(700, 18);
            this.chkDemo.Name = "chkDemo";
            this.chkDemo.Size = new System.Drawing.Size(100, 22);
            this.chkDemo.TabIndex = 8;
            this.chkDemo.Text = "自动伴奏发声";
            this.chkDemo.UseVisualStyleBackColor = false;
            this.chkDemo.CheckedChanged += new System.EventHandler(this.chkDemo_CheckedChanged);
            // 
            // lblMode
            // 
            this.lblMode.ForeColor = System.Drawing.Color.FromArgb(150, 158, 170);
            this.lblMode.Location = new System.Drawing.Point(806, 20);
            this.lblMode.Name = "lblMode";
            this.lblMode.Size = new System.Drawing.Size(36, 20);
            this.lblMode.TabIndex = 8;
            this.lblMode.Text = "模式";
            // 
            // cmbMode
            // 
            this.cmbMode.BackColor = System.Drawing.Color.FromArgb(38, 41, 48);
            this.cmbMode.DropDownStyle = System.Windows.Forms.ComboBoxStyle.DropDownList;
            this.cmbMode.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.cmbMode.ForeColor = System.Drawing.Color.White;
            this.cmbMode.Items.AddRange(new object[] {
            "键盘（T98）",
            "钢琴 88 键",
            "吉他 6 弦"});
            this.cmbMode.Location = new System.Drawing.Point(842, 16);
            this.cmbMode.Name = "cmbMode";
            this.cmbMode.Size = new System.Drawing.Size(104, 25);
            this.cmbMode.TabIndex = 9;
            this.cmbMode.SelectedIndexChanged += new System.EventHandler(this.cmbMode_SelectedIndexChanged);
            // 
            // lblJudge
            // 
            this.lblJudge.Font = new System.Drawing.Font("Microsoft YaHei UI", 18F, System.Drawing.FontStyle.Bold);
            this.lblJudge.ForeColor = System.Drawing.Color.FromArgb(255, 200, 0);
            this.lblJudge.Location = new System.Drawing.Point(952, 8);
            this.lblJudge.Name = "lblJudge";
            this.lblJudge.Size = new System.Drawing.Size(140, 40);
            this.lblJudge.TabIndex = 9;
            this.lblJudge.Text = "准备";
            this.lblJudge.TextAlign = System.Drawing.ContentAlignment.MiddleLeft;
            // 
            // lblCombo
            // 
            this.lblCombo.Font = new System.Drawing.Font("Microsoft YaHei UI", 11F, System.Drawing.FontStyle.Bold);
            this.lblCombo.ForeColor = System.Drawing.Color.FromArgb(0, 200, 255);
            this.lblCombo.Location = new System.Drawing.Point(1096, 16);
            this.lblCombo.Name = "lblCombo";
            this.lblCombo.Size = new System.Drawing.Size(180, 24);
            this.lblCombo.TabIndex = 10;
            this.lblCombo.Text = "COMBO 0";
            this.lblCombo.TextAlign = System.Drawing.ContentAlignment.MiddleLeft;
            // 
            // panelBoard
            // 
            this.panelBoard.BackColor = System.Drawing.Color.FromArgb(14, 16, 20);
            this.panelBoard.Dock = System.Windows.Forms.DockStyle.Fill;
            this.panelBoard.Location = new System.Drawing.Point(0, 56);
            this.panelBoard.Name = "panelBoard";
            this.panelBoard.Size = new System.Drawing.Size(1280, 546);
            this.panelBoard.TabIndex = 1;
            this.panelBoard.Paint += new System.Windows.Forms.PaintEventHandler(this.panelBoard_Paint);
            // 
            // panelBottom
            // 
            this.panelBottom.BackColor = System.Drawing.Color.FromArgb(20, 22, 27);
            this.panelBottom.Controls.Add(this.lblAcc);
            this.panelBottom.Controls.Add(this.lblScore);
            this.panelBottom.Controls.Add(this.lblStats);
            this.panelBottom.Controls.Add(this.lblHint);
            this.panelBottom.Dock = System.Windows.Forms.DockStyle.Bottom;
            this.panelBottom.Location = new System.Drawing.Point(0, 602);
            this.panelBottom.Name = "panelBottom";
            this.panelBottom.Size = new System.Drawing.Size(1280, 48);
            this.panelBottom.TabIndex = 2;
            // 
            // lblHint
            // 
            this.lblHint.Font = new System.Drawing.Font("Microsoft YaHei UI", 10F, System.Drawing.FontStyle.Bold);
            this.lblHint.ForeColor = System.Drawing.Color.FromArgb(0, 200, 255);
            this.lblHint.Location = new System.Drawing.Point(12, 14);
            this.lblHint.Name = "lblHint";
            this.lblHint.Size = new System.Drawing.Size(620, 22);
            this.lblHint.TabIndex = 1;
            this.lblHint.Text = "打开谱子后点开始：音符落到底线时按下对应的键";
            // 
            // lblStats
            // 
            this.lblStats.ForeColor = System.Drawing.Color.FromArgb(190, 196, 206);
            this.lblStats.Location = new System.Drawing.Point(640, 15);
            this.lblStats.Name = "lblStats";
            this.lblStats.Size = new System.Drawing.Size(320, 22);
            this.lblStats.TabIndex = 2;
            this.lblStats.Text = "P 0 · G 0 · 好 0 · 错 0";
            // 
            // lblScore
            // 
            this.lblScore.Font = new System.Drawing.Font("Microsoft YaHei UI", 14F, System.Drawing.FontStyle.Bold);
            this.lblScore.ForeColor = System.Drawing.Color.FromArgb(255, 200, 0);
            this.lblScore.Location = new System.Drawing.Point(966, 9);
            this.lblScore.Name = "lblScore";
            this.lblScore.Size = new System.Drawing.Size(150, 30);
            this.lblScore.TabIndex = 3;
            this.lblScore.Text = "0";
            this.lblScore.TextAlign = System.Drawing.ContentAlignment.MiddleRight;
            // 
            // lblAcc
            // 
            this.lblAcc.ForeColor = System.Drawing.Color.FromArgb(190, 196, 206);
            this.lblAcc.Location = new System.Drawing.Point(1122, 15);
            this.lblAcc.Name = "lblAcc";
            this.lblAcc.Size = new System.Drawing.Size(146, 22);
            this.lblAcc.TabIndex = 4;
            this.lblAcc.Text = "准确率 --";
            this.lblAcc.TextAlign = System.Drawing.ContentAlignment.MiddleRight;
            // 
            // timerGame
            // 
            this.timerGame.Interval = 20;
            this.timerGame.Tick += new System.EventHandler(this.timerGame_Tick);
            // 
            // GameForm
            // 
            this.BackColor = System.Drawing.Color.FromArgb(18, 20, 24);
            this.ClientSize = new System.Drawing.Size(1280, 650);
            this.Controls.Add(this.panelBoard);
            this.Controls.Add(this.panelTop);
            this.Controls.Add(this.panelBottom);
            this.Font = new System.Drawing.Font("Microsoft YaHei UI", 9F);
            this.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);
            this.FormBorderStyle = System.Windows.Forms.FormBorderStyle.FixedSingle;
            this.MaximizeBox = false;
            this.Name = "GameForm";
            this.StartPosition = System.Windows.Forms.FormStartPosition.CenterScreen;
            this.Text = "狼途 T98 · 瀑布流弹奏";
            this.FormClosing += new System.Windows.Forms.FormClosingEventHandler(this.GameForm_FormClosing);
            this.panelTop.ResumeLayout(false);
            ((System.ComponentModel.ISupportInitialize)(this.numSpeed)).EndInit();
            this.panelBottom.ResumeLayout(false);
            this.ResumeLayout(false);
        }

        private System.Windows.Forms.Panel panelTop;
        private System.Windows.Forms.Button btnOpenMidi;
        private System.Windows.Forms.Label lblSong;
        private System.Windows.Forms.Button btnStart;
        private System.Windows.Forms.Button btnPause;
        private System.Windows.Forms.Button btnStop;
        private System.Windows.Forms.Label lblSpeed;
        private System.Windows.Forms.NumericUpDown numSpeed;
        private System.Windows.Forms.CheckBox chkDemo;
        private System.Windows.Forms.Label lblMode;
        private System.Windows.Forms.ComboBox cmbMode;
        private System.Windows.Forms.Label lblJudge;
        private System.Windows.Forms.Label lblCombo;
        private System.Windows.Forms.Panel panelBoard;
        private System.Windows.Forms.Panel panelBottom;
        private System.Windows.Forms.Label lblHint;
        private System.Windows.Forms.Label lblStats;
        private System.Windows.Forms.Label lblScore;
        private System.Windows.Forms.Label lblAcc;
        private System.Windows.Forms.Timer timerGame;
    }
}
