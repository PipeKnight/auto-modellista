"""Windows only: the start program with the mark of a downloaded file, ended by force, and started twice. No game data and no download.

The real scripts/windows/Launcher.cs, ToolIntegrity.cs and scripts/VerifiedTools.ps1 run with a made-up Start.ps1. After scripts/test_marked_exe.py of my
WRC: Rally Evolved port and scripts/test_windows_end.py of my R: Racing Evolution port."""
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SHELL = Path(os.environ.get("SystemRoot", "")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
START = r"""param([string]$LauncherAssembly, [string]$Iso, [switch]$Prepare, [switch]$Direct)
$ErrorActionPreference = 'Stop'
if ($env:START_MODE -eq 'tools') {
    . (Join-Path $PSScriptRoot 'scripts/VerifiedTools.ps1')
    Initialize-VerifiedTools (Join-Path $PSScriptRoot 'local/portable') (Join-Path $PSScriptRoot 'scripts/portable.ps1') $LauncherAssembly -AutoModellista
}
$second = Join-Path $PSScriptRoot 'second.ps1'
if ($env:START_MODE -eq 'editor') {  # as the game opens keys.ini, and then the game ends
    [void](Start-Process powershell.exe -WindowStyle Hidden -ArgumentList '-NoProfile', '-ExecutionPolicy', 'RemoteSigned', '-File', ('"' + $second + '"'))
    while (!(Test-Path "$env:REPORT.2")) { Start-Sleep -Milliseconds 50 }
    exit 0
}
Set-Content "$env:REPORT.1" $PID
& powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File $second
"""
SECOND = "Set-Content \"$env:REPORT.2\" $PID\nStart-Sleep 60\n"


@unittest.skipUnless(os.name == "nt", "Windows .NET Framework launcher")
class WindowsStart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="AM start ", ignore_cleanup_errors=True)
        cls.addClassCleanup(folder.cleanup)
        root = cls.root = Path(folder.name)
        with zipfile.ZipFile(root / "support.zip", "w") as archive:
            archive.writestr("Start.ps1", START)
            archive.writestr("second.ps1", SECOND)
            archive.write(ROOT / "scripts/VerifiedTools.ps1", "scripts/VerifiedTools.ps1")
            archive.writestr("scripts/portable.ps1", "# not the pinned one\n")
        (root / "Version.cs").write_text('internal static class Release { public const string Version = "0.0.0"; }')
        (root / "disc.iso").write_bytes(b"")
        compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        subprocess.run([sys.executable, ROOT / "scripts/ps2nr_sdk.py", root / "sdk.zip"], check=True)
        with zipfile.ZipFile(root / "sdk.zip") as sdk:
            name, = (n for n in sdk.namelist() if n.endswith("/scripts/DiscImage.cs"))
            (root / "DiscImage.cs").write_bytes(sdk.read(name))
        subprocess.run([compiler, "/nologo", "/target:winexe", "/platform:x64", "/reference:System.IO.Compression.dll", "/reference:System.Windows.Forms.dll",
                        "/reference:System.Drawing.dll", "/resource:support.zip,support.zip,private", "/out:game.exe", "Version.cs", "DiscImage.cs",
                        ROOT / "scripts/windows/Launcher.cs", ROOT / "scripts/windows/ToolIntegrity.cs"], cwd=root, check=True)
        with open(f"{root / 'game.exe'}:Zone.Identifier", "w") as mark:
            mark.write("[ZoneTransfer]\nZoneId=3\n")
        cls.env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}  # the one of PowerShell 7 is of no use to 5.1
        kernel = cls.kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]

    def start(self, name, mode, *flags):
        return subprocess.Popen([self.root / "game.exe", *flags, "--disc", self.root / "disc.iso", "--data-dir", self.root / name], cwd=self.root, text=True,
                                env={**self.env, "START_MODE": mode, "REPORT": str(self.root / f"{name}-pid")}, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def reported(self, name, number):
        """The program that wrote its number down, opened to wait for it and to end it."""
        file, end = self.root / f"{name}-pid.{number}", time.monotonic() + 60
        while not (file.is_file() and file.read_text().endswith("\n")):
            self.assertLess(time.monotonic(), end, f"{name}: program {number} was not started")
            time.sleep(0.05)
        handle = self.kernel.OpenProcess(0x100001, False, int(file.read_text()))
        self.addCleanup(self.kernel.CloseHandle, handle)
        self.addCleanup(self.kernel.TerminateProcess, handle, 1)
        return handle

    def gone(self, process, seconds=5):
        return not process or self.kernel.WaitForSingleObject(process, int(1000 * seconds)) == 0

    def test_a_downloaded_exe_checks_the_tools(self):
        by_path = f"try {{ [void][Reflection.Assembly]::LoadFile('{self.root / 'game.exe'}'); 'loaded' }} catch {{ $_.Exception.GetBaseException().Message }}"
        said = subprocess.run([SHELL, "-NoProfile", "-Command", by_path], env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
        self.assertIn("network location", " ".join(said.split()))  # so Windows does look at the mark
        self.start("marked", "tools", "--prepare").communicate(timeout=60)
        # The check comes out of the EXE and does its work: it finds that this installer is not the pinned one.
        log = (self.root / "marked/launcher.log").read_text(encoding="utf-8")
        self.assertIn("Portable installer integrity check failed", " ".join(log.split()))

    def test_nothing_outlives_an_ended_exe(self):
        for mode in ("--prepare", "--direct"):
            with self.subTest(mode=mode):
                program = self.start("ended" + mode, "wait", mode)
                self.addCleanup(program.stdout.close)
                parts = [self.reported("ended" + mode, n) for n in (1, 2)]
                program.kill()
                program.wait()
                self.assertEqual([self.gone(part) for part in parts], [True, True])

    def test_an_editor_stays_open_after_the_game(self):
        program = self.start("editor", "editor", "--direct")
        editor = self.reported("editor", 2)
        program.communicate(timeout=60)
        self.assertEqual(program.returncode, 0)
        self.assertFalse(self.gone(editor, 2))

    def test_a_second_start_says_why_it_ends(self):
        first = self.start("twice", "wait", "--direct")
        self.addCleanup(first.stdout.close)
        self.addCleanup(first.wait)
        self.addCleanup(first.kill)
        self.reported("twice", 2)
        for mode in ("--direct", "--prepare"):
            second = self.start("twice", "wait", mode)
            self.assertIn("already preparing or running", second.communicate(timeout=30)[0])
            self.assertEqual(second.returncode, 2)

    def test_a_tool_folder_that_is_held_for_a_moment_is_moved(self):
        folder = self.root / "held"
        (folder / "new").mkdir(parents=True)
        (folder / "new/clang.exe").write_text("x")
        shutil.copy(ROOT / "scripts/VerifiedTools.ps1", folder)
        with open(folder / "new/clang.exe"):
            process = subprocess.Popen([SHELL, "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-Command",
                                        "$ErrorActionPreference = 'Stop'; . ./VerifiedTools.ps1; 'ready'; Move-ToolFolder \"$pwd/new\" \"$pwd/old\"; 'moved'"],
                                       cwd=folder, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.assertEqual(process.stdout.readline().strip(), "ready")
            time.sleep(2)
            self.assertTrue((folder / "new").exists())
        self.assertIn("moved", process.communicate(timeout=60)[0])
        self.assertTrue((folder / "old/clang.exe").is_file())


if __name__ == "__main__":
    unittest.main()
