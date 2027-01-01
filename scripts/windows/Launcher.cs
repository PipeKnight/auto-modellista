using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("Auto Modellista")]
[assembly: AssemblyCompany("PipeKnight")]
[assembly: AssemblyProduct("Auto Modellista Recomp")]

internal sealed class Launcher : Form
{
    const string Title = "Auto Modellista";
    const string Help = "AutoModellista.exe [--disc ISO_OR_ZIP] [--data-dir PATH] [--direct | --prepare | --inspect-disc]\n" +
        "  [--fullscreen | --windowed | --headless] [--frame-limit N] [--render-scale auto|1..4] [--low-spec] [--aspect RATIO]\n" +
        "  [--controller-layout classic|racing-triggers|wheel] [--mouse] [--ally] [--pal-480p]\n" +
        "  [--wheel-ffb trace|1..20] [--wheel-invert]\n" +
        "  [--install FOLDER] [--shortcut PATH.lnk] [--version]\n";
    static readonly string Exe = Assembly.GetExecutingAssembly().Location;
    static string Data = Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA") ??
        Path.Combine(Path.GetDirectoryName(Exe), "AutoModellistaData");
    static string Last { get { return Path.Combine(Data, "local", "windows", "disc.txt"); } }
    static string Log { get { return Path.Combine(Data, "launcher.log"); } }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr CreateJobObject(IntPtr security, string name);
    [DllImport("kernel32.dll")]
    static extern bool SetInformationJobObject(IntPtr job, int kind, byte[] limits, uint size);
    [DllImport("kernel32.dll")]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll")]
    static extern bool CloseHandle(IntPtr handle);

    // Whoever ends this program, for example in the Task Manager, ends only this one process. Windows then ends the setup or the game with it,
    // because nobody else holds the job. After my ports of the first WRC and R: Racing Evolution.
    static bool EndTogether(IntPtr job, bool wanted)
    {
        var limits = new byte[144];  // JOBOBJECT_EXTENDED_LIMIT_INFORMATION of a 64-bit program
        if (wanted) limits[17] = 0x20;  // LimitFlags at 16: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, 0x2000
        return SetInformationJobObject(job, 9, limits, (uint)limits.Length);
    }

    static FileStream Session()
    {
        try {
            return new FileStream(Path.Combine(Data, "session.lock"), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
        } catch (IOException e) {
            if ((e.HResult & 0xffff) != 32) throw;  // ERROR_SHARING_VIOLATION
            throw new IOException("Auto Modellista is already preparing or running. Close it before you start it again.", e);
        }
    }

    static void WriteFile(string file, byte[] bytes)
    {
        if (File.Exists(file) && new FileInfo(file).Length == bytes.Length &&
            File.ReadAllBytes(file).SequenceEqual(bytes)) return;
        Directory.CreateDirectory(Path.GetDirectoryName(file));
        string temp = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try {
            File.WriteAllBytes(temp, bytes);
            if (File.Exists(file)) File.Replace(temp, file, null);
            else File.Move(temp, file);
        } finally { File.Delete(temp); }
    }

    static void Restore()
    {
        using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("support.zip"))
        using (var archive = new ZipArchive(stream, ZipArchiveMode.Read)) {
            foreach (var item in archive.Entries) {
                string path = Path.GetFullPath(Path.Combine(Data, item.FullName));
                if (!path.StartsWith(Data + "\\", StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("Invalid launcher resource");
                using (var target = new MemoryStream())
                using (Stream source = item.Open()) {
                    source.CopyTo(target);
                    WriteFile(path, target.ToArray());
                }
            }
        }
    }

    static void Install(string location, string link)
    {
        string target = Exe;
        if (location != null) {
            target = Path.Combine(Path.GetFullPath(location), "AutoModellista.exe");
            if (!String.Equals(target, Exe, StringComparison.OrdinalIgnoreCase))
                WriteFile(target, File.ReadAllBytes(Exe));
        }
        if (link == null) return;
        link = Path.GetFullPath(link);
        if (!link.EndsWith(".lnk", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Choose a .lnk shortcut file");
        Directory.CreateDirectory(Path.GetDirectoryName(link));
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell", true));
        dynamic shortcut = shell.CreateShortcut(link);
        shortcut.TargetPath = target;
        shortcut.WorkingDirectory = Path.GetDirectoryName(target);
        shortcut.Arguments = "";
        shortcut.Description = Title;
        shortcut.Save();
    }

    static string Quote(string s)
    {
        if (s.IndexOfAny(new char[] {'"', '\r', '\n'}) >= 0) throw new ArgumentException("Invalid argument");
        return "\"" + s + "\"";
    }

    static int Run(string image, List<string> options, Action<string> status)
    {
        if (String.IsNullOrWhiteSpace(image) && File.Exists(Last)) image = File.ReadAllText(Last);
        if (String.IsNullOrWhiteSpace(image) || !File.Exists(image))
            throw new FileNotFoundException("Choose an Auto Modellista ISO or a ZIP containing one ISO.");
        Directory.CreateDirectory(Data);
        using (var session = Session()) {
            status("Checking launcher files...");
            Restore();
            string shell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            string args = "-NoLogo -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File " +
                Quote(Path.Combine(Data, "Start.ps1")) + " -LauncherAssembly " + Quote(Exe) + " -Iso " + Quote(Path.GetFullPath(image)) + " " +
                String.Join(" ", options);
            var start = new ProcessStartInfo(shell, args) {
                WorkingDirectory = Data, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true
            };
            using (var output = new StreamWriter(Log, false, new UTF8Encoding(false)))
            using (var child = new Process { StartInfo = start }) {
                output.AutoFlush = true;
                output.WriteLine(Title + " " + Release.Version);
                DataReceivedEventHandler update = delegate(object sender, DataReceivedEventArgs e) {
                    if (String.IsNullOrEmpty(e.Data)) return;
                    lock (output) { output.WriteLine(e.Data); }
                    if (e.Data.StartsWith("progress ") || e.Data.StartsWith("wrong-input ")) status(e.Data);
                    else if (e.Data.StartsWith("[run]")) status("Starting the game...");
                    else if (e.Data.StartsWith("[setup] ")) status(e.Data.Substring(8));
                    else if (e.Data.StartsWith("[window] started")) status("Game running");
                    else if (e.Data.StartsWith("[") && Char.IsDigit(e.Data.ElementAtOrDefault(1)))
                        status("Preparing game  " + e.Data.Split(']')[0] + "]");
                    else if (e.Data.Contains("layout=")) status(e.Data.Split(':')[0] + "  /  Disc verified");
                    else if (e.Data.Contains(" MB")) status(e.Data.Trim());
                };
                child.OutputDataReceived += update;
                child.ErrorDataReceived += update;
                status("Checking tools and disc...");
                IntPtr job = CreateJobObject(IntPtr.Zero, null);
                child.Start();
                if (job == IntPtr.Zero || !EndTogether(job, true) || !AssignProcessToJobObject(job, child.Handle))
                    lock (output) { output.WriteLine("The parts of the setup are not tied together"); }
                child.BeginOutputReadLine();
                child.BeginErrorReadLine();
                child.WaitForExit();
                // An editor that the player opened from the game with keys.ini belongs to the job too. It stays open.
                if (job != IntPtr.Zero && EndTogether(job, false)) CloseHandle(job);
                return child.ExitCode;
            }
        }
    }

    readonly TextBox disc = new TextBox();
    readonly Label message = new Label();
    readonly ProgressBar busy = new ProgressBar();
    readonly Panel actions = new Panel();
    readonly List<string> flags;
    bool running;

    Button ButtonAt(string title, int x, int y, int width, Action click)
    {
        var b = new Button { Text = title, Location = new Point(x, y), Size = new Size(width, 36),
                             FlatStyle = FlatStyle.System, AccessibleName = title };
        b.Click += delegate { click(); };
        actions.Controls.Add(b);
        return b;
    }

    void TextAt(Control parent, string text, int x, int y, int width, int height, float size, Color color)
    {
        parent.Controls.Add(new Label { Text = text, Location = new Point(x, y), Size = new Size(width, height),
            Font = new Font("Segoe UI", size), ForeColor = color, UseMnemonic = false });
    }

    Launcher(string path, List<string> options)
    {
        flags = options;
        Text = Title + "   /   " + Release.Version;
        Font = new Font("Segoe UI", 10);
        AutoScaleMode = AutoScaleMode.Font;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(636, 520);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        BackColor = Color.White;
        var header = new Panel { Dock = DockStyle.Top, Height = 85, BackColor = Color.FromArgb(21, 33, 54) };
        Controls.Add(header);
        TextAt(header, Title, 22, 8, 460, 45, 23, Color.White);
        TextAt(header, "PS2   /   WINDOWS  x64                                    VERSION   " + Release.Version,
               26, 54, 574, 26, 10, Color.LightSteelBlue);
        actions.SetBounds(0, 85, 636, 362);
        Controls.Add(actions);
        TextAt(actions, "Your PS2 disc   /   ISO or single-disc ZIP", 24, 12, 555, 24, 10, Color.Black);
        disc.Text = path ?? (File.Exists(Last) ? File.ReadAllText(Last) : "");
        disc.SetBounds(26, 44, 469, 32);
        disc.AccessibleName = "PS2 disc";
        actions.Controls.Add(disc);
        ButtonAt("Browse...", 506, 39, 105, delegate {
            using (var select = new OpenFileDialog { Filter = "Disc images|*.iso;*.zip", Title = "Select your PS2 disc" })
                if (select.ShowDialog(this) == DialogResult.OK) disc.Text = select.FileName;
        });
        AllowDrop = true;
        DragEnter += delegate(object s, DragEventArgs e) {
            if (!running && e.Data.GetDataPresent(DataFormats.FileDrop)) e.Effect = DragDropEffects.Copy;
        };
        DragDrop += delegate(object s, DragEventArgs e) {
            if (!running) disc.Text = ((string[])e.Data.GetData(DataFormats.FileDrop))[0];
        };
        string[] labels = { "Racing triggers", "Mouse steering", "Fullscreen", "US Ally preset", "PAL 480p", "Wheel (F6)" };
        string[] switches = { "-Racing", "-Mouse", "-Fullscreen", "-Ally", "-Pal480p", "-Wheel" };
        var boxes = new Dictionary<string, CheckBox>();
        for (int i = 0; i < labels.Length; ++i) {
            string flag = switches[i];
            var box = new CheckBox { Text = labels[i], Checked = flags.Contains(flag), AutoSize = true,
                Location = new Point(26 + (i % 3) * 195, 91 + (i / 3) * 30) };
            box.CheckedChanged += delegate {
                if (box.Checked) {
                    if (flag == "-Wheel") boxes["-Racing"].Checked = false;
                    if (flag == "-Racing") boxes["-Wheel"].Checked = false;
                    flags.Add(flag);
                } else flags.Remove(flag);
            };
            boxes.Add(flag, box);
            actions.Controls.Add(box);
        }
        TextAt(actions, "Render scale", 25, 157, 125, 30, 10, Color.Black);
        var scale = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, AccessibleName = "Render scale" };
        scale.SetBounds(150, 152, 222, 30);
        scale.Items.AddRange(new[] { "Saved / preset", "Auto (2x to 1x)", "1x", "2x", "3x", "4x" });
        string[] values = { "", "-Scale auto", "-Scale 1", "-Scale 2", "-Scale 3", "-Scale 4" };
        scale.SelectedIndex = Math.Max(0, Array.IndexOf(values, flags.Find(x => x.StartsWith("-Scale "))));
        scale.SelectedIndexChanged += delegate {
            flags.RemoveAll(x => x.StartsWith("-Scale "));
            if (scale.SelectedIndex > 0) flags.Add(values[scale.SelectedIndex]);
        };
        actions.Controls.Add(scale);
        var low = new CheckBox { Text = "Low Spec", Checked = flags.Contains("-LowSpec"),
            AutoSize = true, Location = new Point(416, 155) };
        low.CheckedChanged += delegate {
            if (low.Checked) flags.Add("-LowSpec");
            else flags.Remove("-LowSpec");
        };
        actions.Controls.Add(low);
        TextAt(actions, "W / S   Gas / brake       A / D   Steer       Space   Handbrake       C   Camera\r\n" +
               "F1   Menu      F5 / F8   Save / load      F10   Graphics      F11   Fullscreen",
               25, 198, 595, 54, 10, Color.FromArgb(49, 65, 87));
        ButtonAt("Desktop shortcut", 25, 263, 148, delegate {
            try {
                Install(null, Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Title + ".lnk"));
                message.Text = "Desktop shortcut created.";
            } catch (Exception ex) { message.Text = ex.Message; }
        });
        ButtonAt("Open data", 183, 263, 110, delegate {
            Directory.CreateDirectory(Data);
            Process.Start("explorer.exe", Quote(Data));
        });
        ButtonAt("Prepare / repair", 307, 263, 151, delegate { Launch(true); });
        AcceptButton = ButtonAt("Play", 468, 263, 143, delegate { Launch(false); });
        TextAt(actions, "First launch downloads build tools and prepares your disc locally.", 25, 317, 592, 42,
               10, Color.DimGray);
        message.SetBounds(25, 446, 590, 44);
        message.Text = "Ready";
        message.UseMnemonic = false;
        Controls.Add(message);
        busy.SetBounds(26, 491, 584, 9);
        Controls.Add(busy);
        FormClosing += delegate(object sender, FormClosingEventArgs e) {
            if (running && e.CloseReason == CloseReason.UserClosing) {
                e.Cancel = true;
                message.Text = "Finish preparation or close the game before closing this window.";
            }
        };
    }

    // A plain image of another disc is named at once, before any tool is downloaded. am.py knows the other kinds (.bin, .cue, .zip) and checks the whole disc.
    static string WrongDisc(string image)
    {
        if (!File.Exists(image) || !image.EndsWith(".iso", StringComparison.OrdinalIgnoreCase)) return null;
        return DiscImage.Wrong(image, "Auto Modellista, US (SLUS-20642) or Europe (SLES-51191)", "SLUS_206.42", "SLES_511.91");
    }

    async void Launch(bool prepare)
    {
        if (running) return;
        string wrong = WrongDisc(disc.Text.Trim());
        if (wrong != null) { message.Text = wrong; return; }
        running = true;
        actions.Enabled = false;
        busy.Style = ProgressBarStyle.Marquee;
        string image = disc.Text.Trim();
        var options = new List<string>(flags);
        if (prepare) options.Add("-Prepare");
        try {
            int result = await Task.Run(() => Run(image, options, s =>
                BeginInvoke(new Action(() => message.Text = s))));
            message.Text = result != 0 ? "Could not start. Open data and check launcher.log." :
                (prepare ? "Disc prepared. Select Play to start." : "Game closed.");
            if (result == 0 && File.Exists(Last)) disc.Text = File.ReadAllText(Last);
        } catch (Exception e) { message.Text = e.Message; }
        finally {
            busy.Style = ProgressBarStyle.Blocks;
            actions.Enabled = true;
            running = false;
        }
    }

    [STAThread]
    static int Main(string[] args)
    {
        string image = null, install = null, link = null;
        var options = new List<string>();
        bool direct = false;
        try {
            for (int i = 0; i < args.Length; i++) {
                string key = args[i];
                Func<string> next = delegate {
                    if (++i >= args.Length) throw new ArgumentException("Missing value for " + key);
                    return args[i];
                };
                switch (key) {
                    case "--help": Console.Write(Help); return 0;
                    case "--version": Console.WriteLine(Title + " " + Release.Version); return 0;
                    case "--data-dir": Data = next(); break;
                    case "--disc": image = next(); break;
                    case "--install": install = next(); break;
                    case "--shortcut": link = next(); break;
                    case "--direct": direct = true; options.Add("-Direct"); break;
                    case "--inspect-disc": direct = true; options.Add("-Inspect"); break;
                    case "--prepare": direct = true; options.Add("-Prepare"); break;
                    case "--headless": direct = true; options.Add("-Headless"); break;
                    case "--frame-limit": options.Add("-FrameLimit " + UInt32.Parse(next())); break;
                    case "--render-scale":
                        string resolution = next();
                        if (resolution != "auto" && (resolution.Length != 1 || !"1234".Contains(resolution)))
                            throw new ArgumentException("Expected auto or 1 to 4");
                        options.RemoveAll(x => x.StartsWith("-Scale "));
                        options.Add("-Scale " + resolution);
                        break;
                    case "--low-spec": if (!options.Contains("-LowSpec")) options.Add("-LowSpec"); break;
                    case "--aspect": options.Add("-Aspect " + Quote(next())); break;
                    case "--fullscreen": options.Add("-Fullscreen"); break;
                    case "--windowed": options.Add("-Windowed"); break;
                    case "--mouse": options.Add("-Mouse"); break;
                    case "--ally": options.Add("-Ally"); break;
                    case "--pal-480p": options.Add("-Pal480p"); break;
                    case "--wheel-ffb":
                        string gain = next();
                        int percent;
                        if (gain != "trace" && (!Int32.TryParse(gain, out percent) || percent < 1 ||
                            percent > 20 || percent.ToString() != gain)) throw new ArgumentException("Expected trace or 1 to 20");
                        options.Add("-WheelFfb " + gain);
                        break;
                    case "--wheel-invert": options.Add("-WheelInvert"); break;
                    case "--controller-layout":
                        string layout = next();
                        options.Remove("-Racing");
                        options.Remove("-Wheel");
                        if (layout == "racing-triggers") options.Add("-Racing");
                        else if (layout == "wheel") options.Add("-Wheel");
                        else if (layout != "classic") throw new ArgumentException("Unknown controller layout");
                        break;
                    default:
                        if (image != null || key.StartsWith("-")) throw new ArgumentException("Unknown argument: " + key);
                        image = key;
                        break;
                }
            }
            Data = Path.GetFullPath(Data).TrimEnd('\\');
            if (install != null || link != null) { Install(install, link); return 0; }
            if (direct) {
                int code = Run(image, options, Console.WriteLine);
                if (code != 0) Console.Error.WriteLine("See " + Log);
                return code;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Launcher(image, options));
            return 0;
        } catch (Exception e) {
            Console.Error.WriteLine(e.Message);
            if (args.Length == 0) MessageBox.Show(e.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 2;
        }
    }
}
