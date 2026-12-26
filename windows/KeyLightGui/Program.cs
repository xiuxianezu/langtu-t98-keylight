using System;
using System.Windows.Forms;

namespace KeyLightGui
{
    static class Program
    {
        [STAThread]
        static void Main(string[] args)
        {
            Application.SetHighDpiMode(HighDpiMode.DpiUnaware);
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            // 兜底：任何未处理异常都写日志 + 弹窗，不要静默退出
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
            Application.ThreadException += (s, e) => Report(e.Exception);
            AppDomain.CurrentDomain.UnhandledException += (s, e) => Report(e.ExceptionObject as Exception);

            // 支持：把 .mid 拖到 exe 上、或命令行带路径，启动后直接载入
            string midi = args != null && args.Length > 0 ? args[0] : null;
            Application.Run(new MainForm(midi));
        }

        static void Report(Exception ex)
        {
            if (ex == null) return;
            try
            {
                string path = System.IO.Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "error.log");
                System.IO.File.AppendAllText(path, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + ex + "\r\n\r\n");
            }
            catch { }
            MessageBox.Show(ex.Message + "\r\n\r\n详情见 error.log", "出错了", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
