using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Text;
using System.Windows.Forms;

namespace KeyLightGui
{
    /// <summary>
    /// 全部发声测试：把键盘上所有"有音高"的键按音高从低到高逐个弹一遍，一边点灯一边发声，
    /// 跑完给一份逐键清单（%USERPROFILE%\.keylight\midi-test-时间.txt）。
    ///
    /// 为什么单做一个窗口：灯亮不等于有声。C# 版的映射表（KeySoundMap）里有些键根本没绑音高，
    /// 有些键音高太低（41Hz 一带）在扬声器上听不见，只有逐颗听一遍才能确认。
    /// </summary>
    public sealed class SoundTestForm : Form
    {
        readonly MidiOut midi;
        readonly Action<int, Color> highlight;   // 点亮某颗键（界面键帽 + 物理灯）
        readonly Action restore;                 // 测试结束把用户原来的配色还回去

        readonly List<(int idx, int note)> plan = new List<(int idx, int note)>();
        readonly List<string> silent = new List<string>();   // 表里没绑音的键
        readonly List<string> failed = new List<string>();   // 发送失败的键
        readonly Dictionary<int, string> names = new Dictionary<int, string>();

        readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
        readonly ProgressBar bar = new ProgressBar();
        readonly Label lblNow = new Label();
        readonly Label lblCount = new Label();
        readonly Label lblState = new Label();
        readonly Label lblLog = new Label();

        int pos;
        int lastPitch = -1;
        int stepMs = 260;

        static readonly Color Cyan = Color.FromArgb(0, 220, 255);
        static readonly Color Off = Color.FromArgb(0, 0, 0);
        static readonly Color Dim = Color.FromArgb(122, 122, 133);

        public SoundTestForm(MidiOut midi, Action<int, Color> highlight, Action restore)
        {
            this.midi = midi;
            this.highlight = highlight;
            this.restore = restore;

            plan = KeySoundMap.InNoteOrder();
            BuildNames();
            BuildSilentList();
            RebuildPlan();

            Text = "全部发声测试 · 逐键核对 MIDI";
            ClientSize = new Size(580, 236);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            StartPosition = FormStartPosition.CenterParent;
            MaximizeBox = false;
            MinimizeBox = false;
            BackColor = Color.FromArgb(21, 21, 23);
            ForeColor = Color.FromArgb(214, 220, 230);
            Font = new Font("Microsoft YaHei UI", 9f);

            var row = new FlowLayoutPanel
            {
                Left = 10, Top = 8, Width = 560, Height = 36,
                FlowDirection = FlowDirection.LeftToRight, WrapContents = false,
            };
            row.Controls.Add(MkBtn("▶ 全部发声测试", () => Start(260), 130));
            row.Controls.Add(MkBtn("慢速 0.6 秒", () => Start(600), 100));
            row.Controls.Add(MkBtn("停", Stop, 50));
            row.Controls.Add(MkBtn("全部铺满后每颗都发声", Spread, 172));
            row.Controls.Add(MkBtn("关闭", () => Close(), 54));
            Controls.Add(row);

            bar.Left = 10; bar.Top = 50; bar.Width = 470; bar.Height = 18;
            bar.Minimum = 0; bar.Maximum = Math.Max(1, plan.Count);
            Controls.Add(bar);

            lblCount.Left = 488; lblCount.Top = 52; lblCount.AutoSize = true;
            lblCount.Text = "0 / " + plan.Count;
            Controls.Add(lblCount);

            lblNow.Left = 10; lblNow.Top = 78; lblNow.AutoSize = true;
            lblNow.Font = new Font("Microsoft YaHei UI", 11f, FontStyle.Bold);
            lblNow.Text = "当前：—";
            Controls.Add(lblNow);

            lblState.Left = 10; lblState.Top = 110; lblState.AutoSize = false;
            lblState.Width = 560; lblState.Height = 60;
            lblState.Text = "点上面的按钮开始：从最低音往上逐颗发声，缺音 / 只亮不响会在这里点名。";
            lblState.ForeColor = Dim;
            Controls.Add(lblState);

            lblLog.Left = 10; lblLog.Top = 176; lblLog.AutoSize = false;
            lblLog.Width = 560; lblLog.Height = 50;
            lblLog.ForeColor = Dim;
            lblLog.Text = "跑完会在 %USERPROFILE%\\.keylight 写一份逐键清单（键名 / key_index / 音名 / 发声音高 / 结果）。";
            Controls.Add(lblLog);

            timer.Tick += Timer_Tick;
            FormClosing += (s, e) => Stop();
            // CenterParent 在有些 WinForms 场景下会算错（会贴到屏幕左上角并被裁掉），
            // 显示后按 owner 的实际位置再摆一次，稳一点。
            Shown += (s, e) =>
            {
                if (Owner != null)
                {
                    Left = Owner.Left + Math.Max(0, (Owner.Width - Width) / 2);
                    Top = Owner.Top + Math.Max(0, (Owner.Height - Height) / 2);
                }
            };
        }

        Button MkBtn(string text, Action onClick, int width)
        {
            var b = new Button
            {
                Text = text, Width = width, Height = 28,
                FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(38, 38, 44),
                ForeColor = Color.FromArgb(230, 235, 245), Margin = new Padding(0, 0, 6, 0),
            };
            b.FlatAppearance.BorderColor = Color.FromArgb(70, 72, 80);
            b.Click += (s, e) => onClick();
            return b;
        }

        void BuildNames()
        {
            foreach (var kv in KeyMap.Pos)
            {
                int idx = kv.Value.Packet * 18 + kv.Value.Slot + 1;
                if (!names.ContainsKey(idx)) names[idx] = kv.Key;
            }
        }

        void BuildSilentList()
        {
            foreach (var kv in KeyMap.Pos)
            {
                int idx = kv.Value.Packet * 18 + kv.Value.Slot + 1;
                if (KeySoundMap.NoteOf(idx) < 0) silent.Add(kv.Key);
            }
            silent.Sort(StringComparer.Ordinal);
        }

        string NameOf(int idx) => names.TryGetValue(idx, out var n) ? n : ("key" + idx);

        /// <summary>按当前映射重建播放清单、进度条和"没绑音"名单。</summary>
        void RebuildPlan()
        {
            plan.Clear();
            plan.AddRange(KeySoundMap.InNoteOrder());
            silent.Clear();
            BuildSilentList();
            bar.Maximum = Math.Max(1, plan.Count);
            bar.Value = 0;
            lblCount.Text = "0 / " + plan.Count;
        }

        /// <summary>
        /// 全部铺满：98 颗键从 A0 起逐个半音（出厂表只覆盖 50 颗，其余只亮不响）。
        /// 铺完自动存盘，重启 C# 版也还是这张表。
        /// </summary>
        void Spread()
        {
            var (keys, top) = KeySoundMap.SpreadAll();
            bool ok = KeySoundMap.Save();
            RebuildPlan();
            lblState.ForeColor = Color.FromArgb(0, 190, 120);
            lblState.Text = $"已铺满：{keys} 颗键全部有音高（{KeySoundMap.NoteName(21)}–{KeySoundMap.NoteName(top)}）"
                          + (ok ? "，已存盘。" : "，存盘失败（重启后会回到出厂表）。")
                          + " 现在点「全部发声测试」听一遍。";
            lblNow.Text = "当前：—";
        }

        void Start(int ms)
        {
            if (!midi.IsOpen)
            {
                lblState.ForeColor = Color.FromArgb(240, 120, 120);
                lblState.Text = "MIDI 输出没开：先在主窗「MIDI 输出」里选一个端口（例如 Microsoft GS Wavetable Synth）再测。";
                return;
            }
            if (plan.Count == 0)
            {
                lblState.ForeColor = Color.FromArgb(240, 120, 120);
                lblState.Text = "映射表里一个音都没有。";
                return;
            }

            stepMs = ms;
            pos = 0;
            lastPitch = -1;
            failed.Clear();
            bar.Maximum = Math.Max(1, plan.Count);
            bar.Value = 0;
            lblCount.Text = "0 / " + plan.Count;
            lblNow.Text = "当前：—";
            lblState.ForeColor = Color.FromArgb(0, 190, 120);
            lblState.Text = $"正在逐个发声：{plan.Count} 颗有音的键，从最低音往上…";
            timer.Interval = stepMs;
            timer.Start();
        }

        void Stop()
        {
            if (timer.Enabled) timer.Stop();
            try
            {
                if (lastPitch >= 0) { midi.NoteOff(lastPitch, 0); lastPitch = -1; }
                midi.AllNotesOff();
            }
            catch { }
        }

        void Timer_Tick(object sender, EventArgs e)
        {
            if (pos >= plan.Count) { Finish(); return; }

            // 上一个音收掉（每颗只响一个步长，听起来是"叮 叮 叮"）
            if (lastPitch >= 0) { try { midi.NoteOff(lastPitch, 0); } catch { } lastPitch = -1; }

            var item = plan[pos];
            int pitch = KeySoundMap.AudiblePitch(item.note);
            try
            {
                midi.NoteOn(pitch, 100, 0);
                lastPitch = pitch;
            }
            catch { failed.Add(NameOf(item.idx)); }

            try { highlight(item.idx, Cyan); } catch { }

            lblNow.Text = pitch == item.note
                ? $"当前：{NameOf(item.idx)} → {KeySoundMap.NoteName(pitch)}（note {pitch}）"
                : $"当前：{NameOf(item.idx)} → {KeySoundMap.NoteName(item.note)} 折八度发 {KeySoundMap.NoteName(pitch)}";

            pos++;
            bar.Value = Math.Min(pos, bar.Maximum);
            lblCount.Text = pos + " / " + plan.Count;
        }

        void Finish()
        {
            timer.Stop();
            if (lastPitch >= 0) { try { midi.NoteOff(lastPitch, 0); } catch { } lastPitch = -1; }
            try { midi.AllNotesOff(); } catch { }

            int last = plan.Count - 1;
            try { highlight(plan[last].idx, Off); } catch { }
            try { restore?.Invoke(); } catch { }

            lblNow.Text = "当前：—";
            int good = plan.Count - failed.Count;
            var sb = new StringBuilder();
            sb.Append($"发声测试完成：{good}/{plan.Count} 颗键发出 MIDI 音");
            if (failed.Count > 0) sb.Append($"，发送失败 {failed.Count} 颗（{string.Join("、", failed.GetRange(0, Math.Min(8, failed.Count)))}）");
            if (silent.Count > 0)
            {
                sb.Append($"；另有 {silent.Count} 颗键没绑音高、只会亮灯：");
                sb.Append(string.Join("、", silent.GetRange(0, Math.Min(10, silent.Count))));
                if (silent.Count > 10) sb.Append("…");
            }
            else sb.Append("，没有只亮不响的键");

            string path = WriteLog();
            lblState.ForeColor = (failed.Count > 0 || silent.Count > 0) ? Color.FromArgb(240, 160, 90) : Color.FromArgb(0, 190, 120);
            lblState.Text = sb.ToString();
            lblLog.Text = "逐键清单：" + path;
        }

        string WriteLog()
        {
            try
            {
                string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".keylight");
                Directory.CreateDirectory(dir);
                string path = Path.Combine(dir, $"midi-test-{DateTime.Now:yyyyMMdd-HHmmss}.txt");

                var sb = new StringBuilder();
                sb.AppendLine($"全部发声测试  {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
                sb.AppendLine($"MIDI 输出：{midi.DeviceName}");
                sb.AppendLine($"映射表：{plan.Count} 个有音的键，未绑音 {silent.Count} 颗");
                sb.AppendLine();
                sb.AppendLine("键名\tkey_index\t音名\tMIDI note\t发声音高\t结果");
                foreach (var it in plan)
                {
                    int pitch = KeySoundMap.AudiblePitch(it.note);
                    string tail = pitch == it.note ? "已发声" : $"已发声（折八度 {KeySoundMap.NoteName(pitch)}）";
                    sb.AppendLine($"{NameOf(it.idx)}\t{it.idx}\t{KeySoundMap.NoteName(it.note)}\t{it.note}\t{pitch}\t{tail}");
                }
                foreach (var n in silent) sb.AppendLine($"{n}\t\t—\t—\t—\t没有音高（只亮不响）");
                foreach (var n in failed) sb.AppendLine($"{n}\t\t—\t—\t—\t发送失败");

                File.WriteAllText(path, sb.ToString(), new UTF8Encoding(true));
                return path;
            }
            catch (Exception ex)
            {
                return "（写文件失败：" + ex.Message + "）";
            }
        }
    }
}
