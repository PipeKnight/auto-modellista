"""A setup closed while it unpacks a library must not block the next one; its progress moves and its jobs fit the computer. No network, no game files."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import am

SDL = "SDL2-2.32.10/x86_64-w64-mingw32/"
LIBRARIES = {  # script, folder, address of the archive, its content, the file that am.py asks for
    "wgpu": ("wgpu-native", "wgpu-linux-x86_64-release.zip", {"include/webgpu/webgpu.h": b"h", "lib/libwgpu_native.a": b"library" * 9}),
    "sdl2": ("sdl2", "SDL2-devel-2.32.10-mingw.zip", {SDL + "include/SDL2/SDL.h": b"h", SDL + "lib/libSDL2.a": b"library"}),
    "dxc": ("dxc", "dxc_2026_09_29.zip", {"bin/x64/dxcompiler.dll": b"library", "bin/x64/dxil.dll": b"library", "LICENSE-MS.txt": b"terms"}),
}


@unittest.skipUnless(sys.platform == "linux" and shutil.which("unzip"), "runs the shell scripts of a Linux package")
class Downloads(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="am downloads ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.deps = self.root / "local/third_party"
        (self.root / "downloads").mkdir()
        (self.root / "scripts").mkdir()
        for lib, (_, archive, files) in LIBRARIES.items():
            with zipfile.ZipFile(self.root / "downloads" / archive, "w") as out:
                for name, data in files.items():
                    out.writestr(name, data)
            script = (ROOT / f"scripts/fetch_{lib}.sh").read_text()
            pin = hashlib.sha256((self.root / "downloads" / archive).read_bytes()).hexdigest()
            for old in {"wgpu": ["95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a"],
                        "sdl2": ["f15cff5fca62ec9381a016ef1d42a95c638cd72d2f226ba5781c76fe43dbd1ac"],
                        "dxc": ["ad31b1fc8443175d204f77a611fdb3ef2ec42759bdc2f1167368de24a4a7e7f1"]}[lib]:
                self.assertIn(old, script)
                script = script.replace(old, pin)
            (self.root / f"scripts/fetch_{lib}.sh").write_text(script)
        shutil.copyfile(ROOT / "scripts/fetch_lib.sh", self.root / "scripts/fetch_lib.sh")

    def dependencies(self):
        with patch.object(am, "ROOT", self.root), patch.object(am, "LOCAL", self.root / "local"), patch.object(am, "HOST", "windows"):
            return am.dependencies()

    def complete(self):
        self.assertEqual(self.dependencies(), self.deps / "wgpu-native")
        for name in ("wgpu-native/include/webgpu/webgpu.h", "wgpu-native/lib/libwgpu_native.a", "sdl2/include/SDL2/SDL.h", "sdl2/lib/libSDL2.a",
                     "dxc/dxcompiler.dll", "dxc/dxil.dll", "dxc/LICENSE-MS.txt"):
            self.assertTrue((self.deps / name).is_file(), name)
        self.assertEqual((self.deps / "wgpu-native/lib/libwgpu_native.a").read_bytes(), b"library" * 9)
        self.assertEqual(sorted(p.name for p in self.deps.iterdir()), ["dxc", "sdl2", "wgpu-native"])
        self.assertEqual(list(self.deps.rglob("*.zip")), [])

    def test_first_setup_and_reuse(self):
        self.complete()
        before = {p: p.stat().st_mtime_ns for p in self.deps.rglob("*")}
        self.dependencies()
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.deps.rglob("*")})

    def test_half_folders_of_older_versions_are_replaced(self):
        for lib, (folder, _, _) in LIBRARIES.items():
            marker = {"wgpu": "lib/libwgpu_native.a", "sdl2": "include/SDL2/SDL.h", "dxc": "dxcompiler.dll"}[lib]
            (self.deps / folder / marker).parent.mkdir(parents=True)
            (self.deps / folder / marker).write_bytes(b"lib")
            (self.deps / folder / f"{lib}.zip").write_bytes(b"archive")
        self.complete()

    def test_closed_while_unpacking(self):
        # Each program the scripts call after the download ends them in turn, as a closed window does.
        stopped = 0
        for lib in LIBRARIES:
            for tool in ("unzip", "cp", "rm", "mv"):
                for call in (1, 2, 3):
                    shutil.rmtree(self.deps, ignore_errors=True)
                    bin = self.root / "bin"
                    shutil.rmtree(bin, ignore_errors=True)
                    bin.mkdir()
                    count = self.root / "count"
                    count.write_text("")
                    (bin / tool).write_text(f'#!/bin/sh\necho x >> "{count}"\n[ "$(wc -l < "{count}")" = {call} ] && kill -9 $PPID && exit 1\n'
                                            f'exec {shutil.which(tool)} "$@"\n')
                    (bin / tool).chmod(0o755)
                    env = dict(os.environ, AM_DEPS="local/third_party", PATH=f"{bin}:{os.environ['PATH']}")
                    code = subprocess.run(["bash", f"scripts/fetch_{lib}.sh"], cwd=self.root, env=env, capture_output=True).returncode
                    stopped += code != 0
                    with self.subTest(lib=lib, tool=tool, call=call):
                        self.complete()
        self.assertGreater(stopped, 12)


class Steps(unittest.TestCase):
    def test_compile_jobs(self):
        gigabyte = 1 << 30
        for threads, free, jobs in ((2, 8 * gigabyte, "2"), (16, 32 * gigabyte, "16"), (16, 2 * gigabyte, str(2 * gigabyte // am.COMPILER_MEMORY)),
                                    (4, 1 << 20, "1"), (4, None, "4"), (32, None, "6")):
            with self.subTest(threads=threads, free=free), patch.dict(os.environ), patch.object(am, "available_memory", return_value=free), \
                    patch.object(os, "sched_getaffinity", return_value=set(range(threads)), create=True):
                os.environ.pop("AM_JOBS", None)
                self.assertEqual(am.compile_jobs(), jobs)
                os.environ["AM_JOBS"] = "3"
                self.assertEqual(am.compile_jobs(), "3")

    def test_memory_is_plausible(self):
        free = am.available_memory()
        self.assertTrue(free and 1 << 24 < free < 1 << 46, free)

    def lines(self, reporting, call):
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with patch.dict(os.environ, AM_PROGRESS=reporting), contextlib.redirect_stdout(out):
            call()
            out.flush()
        return out.buffer.getvalue().decode()

    def test_ninja_steps(self):
        ninja = [sys.executable, "-c", "print('ninja: Entering'); [print(f'[{i}/250] Building file{i}') for i in range(1, 251)]"]
        text = self.lines("1", lambda: am.run_steps(ninja, 0.2, 0.5, "Compiling"))
        parts = [float(n) for n in re.findall(r"^progress (\S+) Compiling, step \d+ of 250$", text, re.M)]
        self.assertEqual(parts, sorted(parts))
        self.assertEqual((len(parts), parts[0], parts[-1]), (101, 0.2, 0.5))
        self.assertIn("[250/250] Building file250", text)
        self.assertNotIn("progress", self.lines("0", lambda: am.run_steps(ninja, 0.2, 0.5, "Compiling")))
        with self.assertRaises(subprocess.CalledProcessError):
            self.lines("1", lambda: am.run_steps([sys.executable, "-c", "raise SystemExit(1)"], 0, 1, ""))

    def test_download_size(self):
        with tempfile.TemporaryDirectory() as temp:
            code = ("import pathlib, sys, time; p = pathlib.Path(sys.argv[1], '.x-new-1'); p.mkdir(); f = (p / 'x.zip').open('wb'); "
                    "f.write(bytes(3 << 20)); f.flush(); time.sleep(2.5)")
            text = self.lines("1", lambda: am.fetch([sys.executable, "-c", code, temp], None, Path(temp), 0.11, "Downloading"))
        self.assertEqual(text.split("\n")[:2], ["progress 0.110 Downloading", "progress 0.110 Downloading, 3 MB"])

    def test_last_line(self):
        self.assertEqual(self.lines("1", lambda: am.warmup.progress(1, "ready")), "progress 1.0 ready\n")

    def test_first_race(self):
        log = [b"[ee-live +0.3s f60] no code\n", b"[track] frame 2500 0 0\n", b"[track] frame 2501 0 0\n",
               b"[vu-live +9.0s] 24 new vector programs compiled in 2 s\n", b"[track] frame 5000 0 0\n",
               b"[vu-live +9.0s] 24 new vector programs compiled in 2 s\n", b"[ee] stopped after 5000 frames: frame limit reached\n"]
        raw = io.BytesIO()
        text = self.lines("1", lambda: am.warmup.forward_progress(iter(log), raw, 5000))
        self.assertEqual(raw.getvalue(), b"".join(log))
        parts = [float(n) for n in re.findall(r"^progress (\S+) ", text, re.M)]
        self.assertEqual(parts, [0.75, 0.75, 0.95, 0.95, 0.96])


if __name__ == "__main__":
    unittest.main()
