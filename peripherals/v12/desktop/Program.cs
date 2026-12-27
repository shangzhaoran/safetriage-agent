using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("SafeTriage")]
[assembly: AssemblyProduct("SafeTriage")]
[assembly: AssemblyVersion("1.2.0.0")]
[assembly: AssemblyFileVersion("1.2.0.0")]
[assembly: DefaultDllImportSearchPaths(DllImportSearchPath.System32)]

namespace SafeTriage {
    sealed class MainWindow : Form {
        const string AppUrl="https://safetriage.invalid/app.html";
        readonly string home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SafeTriage");
        readonly bool test;
        readonly Timer timer=new Timer {Interval=45000};
        Archive archive;
        WebView2 browser;
        string temporary;
        bool finished;
        public MainWindow(bool check) {
            test=check;
            Text="SafeTriage   ·   对话安全工作台  1.2";
            Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            StartPosition=FormStartPosition.CenterScreen;
            AutoScaleMode=AutoScaleMode.Dpi;
            MinimumSize=new Size(840,560);
            var area=Screen.PrimaryScreen.WorkingArea;
            Size=new Size(Math.Min(1460,area.Width), Math.Min(960,area.Height));
            if(area.Width<1320 || area.Height<860)WindowState=FormWindowState.Maximized;
            Shown+=Start;
            FormClosed+=(o,a)=>{
                if(archive!=null)archive.Dispose();
                if(temporary!=null)try {File.Delete(temporary);} catch(IOException) {}
            };
        }
        void Finish(bool success,string message) {
            if(finished)return;
            finished=true;
            timer.Stop();
            Environment.ExitCode=success?0:1;
            if(!test) MessageBox.Show(this,message,"SafeTriage",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            else try {File.WriteAllText(Path.Combine(home,"self-test.txt"),DateTime.Now.ToString("s")+" "+(success?"PASS ":"FAIL ")+message);} catch {Environment.ExitCode=1;}
            Close();
        }
        async void Start(object sender,EventArgs args) {
            string stage="创建本地数据目录";
            try {
                Directory.CreateDirectory(home);
                string file=Path.Combine(home,"workbench.sqlite3");
                if(test) {
                    timer.Tick+=(o,a)=>Finish(false,"等待桌面自检超时");
                    timer.Start();
                    stage="SQLite 与当前账号数据保护";
                    temporary=Path.Combine(home,"check-"+Guid.NewGuid().ToString("N")+".sqlite3");
                    ArchiveTest.Verify(temporary);
                    File.Delete(temporary);
                    file=temporary;
                }
                stage="打开本机 SQLite 数据库";
                archive=new Archive(file);
                stage="加载 WebView2 运行时";
                CoreWebView2Environment.SetLoaderDllFolderPath(AppDomain.CurrentDomain.BaseDirectory);
                var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(home,"WebView"));
                if(IsDisposed)return;
                browser=new WebView2{Dock=DockStyle.Fill};
                Controls.Add(browser);
                await browser.EnsureCoreWebView2Async(env);
                if(IsDisposed)return;
                var web=browser.CoreWebView2;
                web.Settings.AreHostObjectsAllowed=false;
                web.Settings.IsWebMessageEnabled=true;
                web.Settings.AreDevToolsEnabled=false;
                web.Settings.AreDefaultContextMenusEnabled=false;
                web.NewWindowRequested+=(o,a)=>a.Handled=true;
                web.PermissionRequested+=(o,a)=>a.State=CoreWebView2PermissionState.Deny;
                web.NavigationStarting+=(o,a)=>a.Cancel=a.Uri!=AppUrl;
                web.FrameNavigationStarting+=(o,a)=>a.Cancel=true;
                // Synthetic origin only. Neither the HTML nor the database requires a listener.
                web.AddWebResourceRequestedFilter("https://*",CoreWebView2WebResourceContext.All);
                web.AddWebResourceRequestedFilter("http://*",CoreWebView2WebResourceContext.All);
                web.WebResourceRequested+=(o,a)=>{
                    bool app=a.Request.Uri==AppUrl && a.Request.Method=="GET";
                    var stream=app?Assembly.GetExecutingAssembly().GetManifestResourceStream("Studio.html"):null;
                    a.Response=app?env.CreateWebResourceResponse(stream,200,"OK","Content-Type: text/html; charset=utf-8\r\nCache-Control: no-store")
                                    :env.CreateWebResourceResponse(null,403,"Forbidden","");
                };
                web.WebMessageReceived+=(o,a)=>{
                    if(a.Source!=AppUrl||web.Source!=AppUrl||finished)return;
                    var raw=a.WebMessageAsJson;
                    if(test && (raw=="\"check-ok\""||raw=="\"check-fail\"")) {
                        bool ok=raw=="\"check-ok\"";
                        BeginInvoke((Action)(()=>Finish(ok,ok?"SQLite, DPAPI, WebView2, bridge, classifier":"页面与数据库联调失败")));
                        return;
                    }
                    web.PostWebMessageAsJson(archive.Dispatch(raw));
                };
                web.NavigationCompleted+=async(o,a)=>{
                    if(!a.IsSuccess){Finish(false,"无法加载内嵌工作台");return;}
                    if(test)try {await web.ExecuteScriptAsync("desktopSelfTest()");}catch{Finish(false,"无法执行页面自检");}
                };
                stage="启动离线界面";
                web.Navigate(AppUrl);
            } catch(Exception e) {
                Finish(false,stage+"失败（"+e.GetType().Name+"）。\r\n请完整解压，检查 .NET Framework 4.8、WebView2 Runtime 和本地目录写权限。\r\n也可使用随包的 SafeTriage.html，网页版与桌面版的数据分开保存。");
            }
        }
        [STAThread]
        public static void Main(string[] args) {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            bool check=Array.IndexOf(args,"--self-test")>=0;
            if(check)Environment.ExitCode=2;
            Application.Run(new MainWindow(check));
        }
    }
}
