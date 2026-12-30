"""Windows: everything still starts when a launcher left an unusable standard input (WinError 50). No game needed."""
import contextlib
import ctypes
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from synthetic_disc import am

HELLO = [sys.executable, "-I", "-c", "print(\"[1/1] hello\")"]


def stale_handle(me, api):
    """A handle of this process that Windows refuses to duplicate, as a stale number from a launcher can be one."""
    for handle in range(4, 4000, 4):
        try:
            api.CloseHandle(api.DuplicateHandle(me, handle, me, 0, 1, api.DUPLICATE_SAME_ACCESS))
        except OSError as error:
            if error.winerror == 50:
                return handle
    raise unittest.SkipTest("Windows has no such handle in this process")


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class StaleInput(unittest.TestCase):
    def setUp(self):
        import _winapi
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [wintypes.DWORD], wintypes.HANDLE
        kernel.SetStdHandle.argtypes = [wintypes.DWORD, wintypes.HANDLE]
        self.addCleanup(kernel.SetStdHandle, 0xfffffff6, kernel.GetStdHandle(0xfffffff6))
        kernel.SetStdHandle(0xfffffff6, stale_handle(_winapi.GetCurrentProcess(), _winapi))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        reporting = mock.patch.dict(os.environ, {"AM_LAUNCHER_DATA": folder.name, "AM_PROGRESS": "1"})
        reporting.start()
        self.addCleanup(reporting.stop)

    def test_the_handle_is_unusable(self):
        with self.assertRaises(OSError):
            am.subprocess.run(HELLO, stdout=am.subprocess.PIPE)

    def test_game(self):
        with (self.folder / "log").open("w") as log:
            am.run_player(*HELLO, env=dict(os.environ, PS2_GPU_BACKEND="vulkan"), stdout=log, stderr=log)
        self.assertIn("hello", (self.folder / "log").read_text())

    def test_download_and_compile(self):
        with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())):
            am.fetch(HELLO, None, self.folder, 0.1, "Downloading")
            am.run_steps(HELLO, 0.2, 0.5, "Compiling")

    def test_first_race(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(am.warmup.run_warmup(HELLO, self.folder, None, self.folder / "warm.log", 10), 0)
        self.assertIn(b"hello", (self.folder / "warm.log").read_bytes())


if __name__ == "__main__":
    unittest.main()
