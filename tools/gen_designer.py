"""tools/gen_designer.py —— 由 layout.json 生成 KeyLightGui/MainForm.Designer.cs

用法：在 tools 目录里执行  python gen_designer.py

生成的 MainForm.Designer.cs 里每个键帽都是普通 System.Windows.Forms.Button
（控件名 btnK0..btnK98，Tag = key_index），所以在 VS 设计器里能直接拖动、改属性。
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
layout = json.load(open(os.path.join(HERE, 'layout.json'), encoding='utf-8'))
OUT = os.path.join(HERE, '..', 'windows', 'KeyLightGui', 'MainForm.Designer.cs')

PADW, PADH = 962, 362                     # panelKeys 画布尺寸
seen, keys = set(), []
for k in layout:                          # 同一位置重复登记的键只留一个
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
S = min((PADW - 30) / bw, (PADH - 26) / bh)     # 1u 网格 → 像素的缩放比
offX = (PADW - bw * S) / 2 - minL * S
offY = (PADH - bh * S) / 2 - minT * S


def esc(s):
    return s.replace('\\', '\\\\').replace('"', '\\"')


def font_of(k):
    return round(min(9.0, max(4.8, k.get('font', 6.0) * S * 0.92)), 1)


L = []
A = L.append

A('namespace KeyLightGui {')
A('    partial class MainForm')
A('    {')
A('        private System.ComponentModel.IContainer components = null;')
A('')
A('        protected override void Dispose(bool disposing)')
A('        {')
A('            if (disposing && (components != null)) components.Dispose();')
A('            base.Dispose(disposing);')
A('        }')
A('')
A('        private void InitializeComponent()')
A('        {')
A('            this.components = new System.ComponentModel.Container();')
A('            this.panelKeys = new System.Windows.Forms.Panel();')
A('            this.panelSide = new System.Windows.Forms.Panel();')
A('            this.lblTitle = new System.Windows.Forms.Label();')
A('            this.panelPreview = new System.Windows.Forms.Panel();')
A('            this.lblBright = new System.Windows.Forms.Label();')
A('            this.trackBright = new System.Windows.Forms.TrackBar();')
A('            this.chkCount = new System.Windows.Forms.CheckBox();')
A('            this.numTimes = new System.Windows.Forms.NumericUpDown();')
A('            this.btnAllOff = new System.Windows.Forms.Button();')
A('            this.btnAllOn = new System.Windows.Forms.Button();')
A('            this.btnReconnect = new System.Windows.Forms.Button();')
A('            this.lblHint = new System.Windows.Forms.Label();')
A('            this.btnCustom = new System.Windows.Forms.Button();')
A('            this.lblStatus = new System.Windows.Forms.Label();')
A('            this.timerPump = new System.Windows.Forms.Timer(this.components);')
A('            this.SuspendLayout();')

# ── 99 个键帽 ──
for i, k in enumerate(keys):
    idx, name = k['idx'], 'btnK%d' % i
    x, y = int(round(offX + k['left'] * S)), int(round(offY + k['top'] * S))
    w, h = int(round(k['w'] * S)) - 2, int(round(k['h'] * S)) - 2
    A('            this.%s = new System.Windows.Forms.Button();' % name)
    A('            this.panelKeys.Controls.Add(this.%s);' % name)
    A('            this.%s.BackColor = System.Drawing.Color.FromArgb(38, 41, 48);' % name)
    A('            this.%s.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(70, 76, 86);' % name)
    A('            this.%s.FlatStyle = System.Windows.Forms.FlatStyle.Flat;' % name)
    A('            this.%s.ForeColor = System.Drawing.Color.FromArgb(190, 196, 206);' % name)
    A('            this.%s.Location = new System.Drawing.Point(%d, %d);' % (name, x, y))
    A('            this.%s.Name = "%s";' % (name, name))
    A('            this.%s.Size = new System.Drawing.Size(%d, %d);' % (name, w, h))
    A('            this.%s.Font = new System.Drawing.Font("Microsoft YaHei UI", %sF);' % (name, font_of(k)))
    A('            this.%s.TabIndex = %d;' % (name, i))
    A('            this.%s.Tag = %d;   // key_index' % (name, idx))
    A('            this.%s.Text = "%s";' % (name, esc(k.get('label', k['name']))))
    A('            this.%s.Padding = new System.Windows.Forms.Padding(0);' % name)
    A('            this.%s.UseVisualStyleBackColor = false;' % name)
    A('            this.%s.MouseDown += new System.Windows.Forms.MouseEventHandler(this.KeyButton_MouseDown);' % name)

# ── 键盘画布 ──
A('            this.panelKeys.BackColor = System.Drawing.Color.FromArgb(18, 20, 24);')
A('            this.panelKeys.BorderStyle = System.Windows.Forms.BorderStyle.FixedSingle;')
A('            this.panelKeys.Location = new System.Drawing.Point(10, 10);')
A('            this.panelKeys.Name = "panelKeys";')
A('            this.panelKeys.Size = new System.Drawing.Size(962, 362);')
A('            this.panelKeys.TabIndex = 0;')

# ── 侧栏 ──
A('            this.panelSide.BackColor = System.Drawing.Color.FromArgb(24, 27, 33);')
A('            this.panelSide.BorderStyle = System.Windows.Forms.BorderStyle.FixedSingle;')
A('            this.panelSide.Location = new System.Drawing.Point(980, 10);')
A('            this.panelSide.Name = "panelSide";')
A('            this.panelSide.Size = new System.Drawing.Size(308, 420);')
A('            this.panelSide.TabIndex = 1;')

A('            this.lblTitle.AutoSize = true;')
A('            this.lblTitle.Font = new System.Drawing.Font("Microsoft YaHei UI", 13F, System.Drawing.FontStyle.Bold);')
A('            this.lblTitle.ForeColor = System.Drawing.Color.FromArgb(0, 200, 255);')
A('            this.lblTitle.Location = new System.Drawing.Point(14, 10);')
A('            this.lblTitle.Name = "lblTitle";')
A('            this.lblTitle.Text = "单键点灯";')

A('            this.panelPreview.BackColor = System.Drawing.Color.FromArgb(255, 40, 40);')
A('            this.panelPreview.BorderStyle = System.Windows.Forms.BorderStyle.FixedSingle;')
A('            this.panelPreview.Location = new System.Drawing.Point(14, 42);')
A('            this.panelPreview.Name = "panelPreview";')
A('            this.panelPreview.Size = new System.Drawing.Size(276, 26);')
A('            this.panelPreview.TabIndex = 2;')

palette = [(255, 40, 40), (255, 140, 0), (255, 220, 0), (0, 220, 120), (0, 200, 255), (60, 90, 255),
           (160, 60, 255), (255, 60, 180), (255, 255, 255), (120, 255, 200), (200, 200, 200), (0, 0, 0)]
for i, c in enumerate(palette):
    x = 14 + (i % 6) * 47
    y = 76 + (i // 6) * 34
    A('            this.btnColor%d = new System.Windows.Forms.Button();' % i)
    A('            this.btnColor%d.BackColor = System.Drawing.Color.FromArgb(%d, %d, %d);' % (i, c[0], c[1], c[2]))
    A('            this.btnColor%d.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);' % i)
    A('            this.btnColor%d.FlatStyle = System.Windows.Forms.FlatStyle.Flat;' % i)
    A('            this.btnColor%d.Location = new System.Drawing.Point(%d, %d);' % (i, x, y))
    A('            this.btnColor%d.Name = "btnColor%d";' % (i, i))
    A('            this.btnColor%d.Size = new System.Drawing.Size(41, 28);' % i)
    A('            this.btnColor%d.TabIndex = %d;' % (i, 3 + i))
    A('            this.btnColor%d.Text = "%s";' % (i, "灭" if i == 11 else ""))
    A('            this.btnColor%d.ForeColor = System.Drawing.Color.White;' % i)
    A('            this.btnColor%d.UseVisualStyleBackColor = false;' % i)
    A('            this.btnColor%d.Click += new System.EventHandler(this.ColorButton_Click);' % i)

A('            this.btnCustom.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);')
A('            this.btnCustom.FlatStyle = System.Windows.Forms.FlatStyle.Flat;')
A('            this.btnCustom.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);')
A('            this.btnCustom.Location = new System.Drawing.Point(14, 152);')
A('            this.btnCustom.Name = "btnCustom";')
A('            this.btnCustom.Size = new System.Drawing.Size(276, 30);')
A('            this.btnCustom.TabIndex = 15;')
A('            this.btnCustom.Text = "自定义颜色…";')
A('            this.btnCustom.UseVisualStyleBackColor = false;')
A('            this.btnCustom.Click += new System.EventHandler(this.btnCustom_Click);')

A('            this.lblBright.AutoSize = true;')
A('            this.lblBright.ForeColor = System.Drawing.Color.FromArgb(150, 158, 170);')
A('            this.lblBright.Location = new System.Drawing.Point(14, 190);')
A('            this.lblBright.Name = "lblBright";')
A('            this.lblBright.Text = "亮度（软件缩放）";')

A('            this.trackBright.Location = new System.Drawing.Point(10, 210);')
A('            this.trackBright.Maximum = 100;')
A('            this.trackBright.Name = "trackBright";')
A('            this.trackBright.Size = new System.Drawing.Size(284, 45);')
A('            this.trackBright.TabIndex = 16;')
A('            this.trackBright.TickStyle = System.Windows.Forms.TickStyle.None;')
A('            this.trackBright.Value = 100;')
A('            this.trackBright.Scroll += new System.EventHandler(this.trackBright_Scroll);')

A('            this.chkCount.AutoSize = true;')
A('            this.chkCount.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);')
A('            this.chkCount.Location = new System.Drawing.Point(14, 260);')
A('            this.chkCount.Name = "chkCount";')
A('            this.chkCount.Text = "按 N 次后熄灭";')
A('            this.chkCount.TabIndex = 17;')
A('            this.chkCount.CheckedChanged += new System.EventHandler(this.chkCount_CheckedChanged);')

A('            this.numTimes.BackColor = System.Drawing.Color.FromArgb(38, 41, 48);')
A('            this.numTimes.BorderStyle = System.Windows.Forms.BorderStyle.FixedSingle;')
A('            this.numTimes.ForeColor = System.Drawing.Color.White;')
A('            this.numTimes.Location = new System.Drawing.Point(220, 257);')
A('            this.numTimes.Maximum = 50;')
A('            this.numTimes.Minimum = 1;')
A('            this.numTimes.Name = "numTimes";')
A('            this.numTimes.Size = new System.Drawing.Size(70, 25);')
A('            this.numTimes.TabIndex = 18;')
A('            this.numTimes.Value = 3;')

A('            this.btnAllOff.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);')
A('            this.btnAllOff.FlatStyle = System.Windows.Forms.FlatStyle.Flat;')
A('            this.btnAllOff.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);')
A('            this.btnAllOff.Location = new System.Drawing.Point(14, 292);')
A('            this.btnAllOff.Name = "btnAllOff";')
A('            this.btnAllOff.Size = new System.Drawing.Size(132, 32);')
A('            this.btnAllOff.TabIndex = 19;')
A('            this.btnAllOff.Text = "全部熄灭";')
A('            this.btnAllOff.UseVisualStyleBackColor = false;')
A('            this.btnAllOff.Click += new System.EventHandler(this.btnAllOff_Click);')

A('            this.btnAllOn.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);')
A('            this.btnAllOn.FlatStyle = System.Windows.Forms.FlatStyle.Flat;')
A('            this.btnAllOn.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);')
A('            this.btnAllOn.Location = new System.Drawing.Point(158, 292);')
A('            this.btnAllOn.Name = "btnAllOn";')
A('            this.btnAllOn.Size = new System.Drawing.Size(132, 32);')
A('            this.btnAllOn.TabIndex = 20;')
A('            this.btnAllOn.Text = "全键盘同色";')
A('            this.btnAllOn.UseVisualStyleBackColor = false;')
A('            this.btnAllOn.Click += new System.EventHandler(this.btnAllOn_Click);')

A('            this.btnReconnect.FlatAppearance.BorderColor = System.Drawing.Color.FromArgb(90, 96, 106);')
A('            this.btnReconnect.FlatStyle = System.Windows.Forms.FlatStyle.Flat;')
A('            this.btnReconnect.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);')
A('            this.btnReconnect.Location = new System.Drawing.Point(14, 330);')
A('            this.btnReconnect.Name = "btnReconnect";')
A('            this.btnReconnect.Size = new System.Drawing.Size(276, 32);')
A('            this.btnReconnect.TabIndex = 21;')
A('            this.btnReconnect.Text = "重新连接键盘";')
A('            this.btnReconnect.UseVisualStyleBackColor = false;')
A('            this.btnReconnect.Click += new System.EventHandler(this.btnReconnect_Click);')

A('            this.lblHint.ForeColor = System.Drawing.Color.FromArgb(130, 138, 150);')
A('            this.lblHint.Location = new System.Drawing.Point(14, 368);')
A('            this.lblHint.Name = "lblHint";')
A('            this.lblHint.Size = new System.Drawing.Size(276, 46);')
A('            this.lblHint.Text = "左键点键帽上色 / 右键熄灭\\r\\n运行前请先退出官方驱动。";')

A('            this.lblStatus.BackColor = System.Drawing.Color.FromArgb(28, 31, 38);')
A('            this.lblStatus.ForeColor = System.Drawing.Color.FromArgb(160, 168, 180);')
A('            this.lblStatus.Location = new System.Drawing.Point(10, 440);')
A('            this.lblStatus.Name = "lblStatus";')
A('            this.lblStatus.Padding = new System.Windows.Forms.Padding(10, 0, 0, 0);')
A('            this.lblStatus.Size = new System.Drawing.Size(1278, 26);')
A('            this.lblStatus.TextAlign = System.Drawing.ContentAlignment.MiddleLeft;')
A('            this.lblStatus.Text = "准备就绪";')

A('            this.timerPump.Interval = 20;')
A('            this.timerPump.Tick += new System.EventHandler(this.timerPump_Tick);')

A('            this.BackColor = System.Drawing.Color.FromArgb(18, 20, 24);')
A('            this.ClientSize = new System.Drawing.Size(1300, 478);')
A('            this.Controls.Add(this.panelKeys);')
A('            this.Controls.Add(this.panelSide);')
A('            this.Controls.Add(this.lblStatus);')
A('            this.Font = new System.Drawing.Font("Microsoft YaHei UI", 9F);')
A('            this.ForeColor = System.Drawing.Color.FromArgb(220, 226, 235);')
A('            this.FormBorderStyle = System.Windows.Forms.FormBorderStyle.FixedSingle;')
A('            this.MaximizeBox = false;')
A('            this.Name = "MainForm";')
A('            this.StartPosition = System.Windows.Forms.FormStartPosition.CenterScreen;')
A('            this.Text = "狼途 T98 RGB 单键点灯控制台";')
A('            this.Load += new System.EventHandler(this.MainForm_Load);')

side = ['lblTitle', 'panelPreview'] + ['btnColor%d' % i for i in range(12)] + [
    'btnCustom', 'lblBright', 'trackBright', 'chkCount', 'numTimes',
    'btnAllOff', 'btnAllOn', 'btnReconnect', 'lblHint']
A('            this.panelSide.Controls.AddRange(new System.Windows.Forms.Control[] {')
for i, c in enumerate(side):
    A('                this.%s%s' % (c, '});' if i == len(side) - 1 else ','))

A('            this.panelKeys.ResumeLayout(false);')
A('            this.panelSide.ResumeLayout(false);')
A('            this.panelSide.PerformLayout();')
A('            this.ResumeLayout(false);')
A('        }')
A('')
A('        private System.Windows.Forms.Panel panelKeys;')
A('        private System.Windows.Forms.Panel panelSide;')
A('        private System.Windows.Forms.Label lblTitle;')
A('        private System.Windows.Forms.Panel panelPreview;')
A('        private System.Windows.Forms.Label lblBright;')
A('        private System.Windows.Forms.TrackBar trackBright;')
A('        private System.Windows.Forms.CheckBox chkCount;')
A('        private System.Windows.Forms.NumericUpDown numTimes;')
A('        private System.Windows.Forms.Button btnAllOff;')
A('        private System.Windows.Forms.Button btnAllOn;')
A('        private System.Windows.Forms.Button btnReconnect;')
A('        private System.Windows.Forms.Button btnCustom;')
A('        private System.Windows.Forms.Label lblHint;')
A('        private System.Windows.Forms.Label lblStatus;')
A('        private System.Windows.Forms.Timer timerPump;')
for i in range(12):
    A('        private System.Windows.Forms.Button btnColor%d;' % i)
A('        // 键帽 %d 个（Tag = key_index，用于换算色表槽位）' % len(keys))
for n in range(len(keys)):
    A('        private System.Windows.Forms.Button btnK%d;' % n)
A('    }')
A('}')

with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(L) + '\n')
print('designer generated, keys=%d -> %s' % (len(keys), os.path.normpath(OUT)))
