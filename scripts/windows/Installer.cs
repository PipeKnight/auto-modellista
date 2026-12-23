using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Auto Modellista Setup")]
[assembly: AssemblyCompany("PipeKnight")]
[assembly: AssemblyProduct("Auto Modellista Recomp")]

internal sealed class Installer : Form
{
    const string Title = "Auto Modellista";
    readonly TextBox folder = new TextBox();
    readonly CheckBox desktop = new CheckBox();
    readonly CheckBox launch = new CheckBox();

    static string Install(string destination, string shortcut)
    {
        destination = Path.GetFullPath(destination);
        string file = Path.Combine(destination, "AutoModellista.exe");
        if (File.Exists(file) && FileVersionInfo.GetVersionInfo(file).ProductName != "Auto Modellista Recomp")
            throw new IOException("A different program uses this file name. Choose another folder.");
        Directory.CreateDirectory(destination);
        string temp = Path.Combine(destination, "setup-" + Guid.NewGuid().ToString("N") + ".exe");
        try {
            using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream("AutoModellista.exe"))
            using (var output = new FileStream(temp, FileMode.CreateNew, FileAccess.Write))
                input.CopyTo(output);
            if (File.Exists(file)) File.Replace(temp, file, null);
            else File.Move(temp, file);
        } finally { File.Delete(temp); }
        if (shortcut != null) {
            var start = new ProcessStartInfo(file, "--shortcut \"" + Path.GetFullPath(shortcut) + "\"") {
                UseShellExecute = false, WorkingDirectory = destination
            };
            using (var child = Process.Start(start)) {
                child.WaitForExit();
                if (child.ExitCode != 0) throw new IOException("Installed, but could not create the shortcut.");
            }
        }
        return file;
    }

    Installer()
    {
        Text = Title + " Setup   /   " + Release.Version;
        StartPosition = FormStartPosition.CenterScreen;
        Font = new Font("Segoe UI", 10);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        ClientSize = new Size(563, 269);
        Controls.Add(new Label { Text = "Install or update Auto Modellista", Font = new Font("Segoe UI", 16),
                                 Location = new Point(20, 13), Size = new Size(518, 39) });
        Controls.Add(new Label { Text = "Choose a writable folder. Updates keep your saves and settings.",
                                 Location = new Point(22, 57), Size = new Size(525, 26) });
        folder.SetBounds(25, 93, 404, 27);
        folder.Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                   "Programs", "Auto Modellista");
        var browse = new Button { Text = "Browse...", Location = new Point(438, 88), Size = new Size(100, 34) };
        browse.Click += delegate {
            using (var picker = new FolderBrowserDialog { Description = "Installation folder", SelectedPath = folder.Text })
                if (picker.ShowDialog(this) == DialogResult.OK) folder.Text = picker.SelectedPath;
        };
        desktop.Text = "Create a desktop shortcut";
        desktop.SetBounds(25, 137, 460, 28);
        launch.Text = "Open launcher after installation";
        launch.SetBounds(25, 167, 460, 28);
        launch.Checked = true;
        var install = new Button { Text = "Install", Location = new Point(410, 211), Size = new Size(128, 36) };
        install.Click += delegate {
            try {
                string link = desktop.Checked ?
                    Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Title + ".lnk") : null;
                string target = Install(folder.Text.Trim(), link);
                if (launch.Checked) Process.Start(target);
                else MessageBox.Show(this, "Installed in " + Path.GetDirectoryName(target), Title);
                Close();
            } catch (Exception ex) { MessageBox.Show(this, ex.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error); }
        };
        AcceptButton = install;
        Controls.AddRange(new Control[] { folder, browse, desktop, launch, install });
    }

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--version") {
            Console.WriteLine(Title + " Setup " + Release.Version);
            return 0;
        }
        if (args.Length > 0) {
            if ((args.Length != 2 && args.Length != 4) || args[0] != "--install" ||
                (args.Length == 4 && args[2] != "--shortcut")) return 2;
            try {
                Install(args[1], args.Length == 4 ? args[3] : null);
                return 0;
            } catch (Exception ex) { Console.Error.WriteLine(ex.Message); return 1; }
        }
        Application.EnableVisualStyles();
        Application.Run(new Installer());
        return 0;
    }
}
