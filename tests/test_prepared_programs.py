"""One missing program has to be noticed. No disc, no built game."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepared_programs import problems  # noqa: E402

LOG = ("[vu-live +0.1s] loaded 216 compiled vector programs from 2 files in vu\n"
       "[vu1] 0 interpreted calls at exit\n[ee] stopped after 6000 frames, 29491200000 cycles: frame limit reached\n{}")


class PreparedPrograms(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name in ("vu/00000001-setup0000.so", "vu/00000001-setup0001.so", "ee/00000001-setup0000w.so"):
            (self.folder / name).parent.mkdir(exist_ok=True)
            (self.folder / name).write_bytes(b"library")

    def check(self, *expected, more="", log=None, programs=216):
        self.assertEqual(problems(log if log is not None else LOG.format(more), self.folder, programs), list(expected))

    def test_complete(self):
        self.check()

    def test_one_program_less(self):
        self.check("215 of 216 vector programs loaded", log=LOG.format("").replace("216", "215"))

    def test_library_left_out(self):
        (self.folder / "vu/00000001-setup0002.dll").write_bytes(b"library")
        self.check("2 vector libraries loaded, 3 are there")

    def test_nothing_loaded(self):
        self.check("the run did not say once how many vector programs it loaded", "the run did not reach its end",
                   "missing programs were not counted (PS2_FRAME_LOG)", log="")

    def test_interpreted_or_compiled_during_play(self):
        self.check("1 calls of vector programs that were not there", log=LOG.format("").replace("[vu1] 0", "[vu1] 1"))
        self.check("1 vector programs compiled during play", more="[vu-live +9.0s] 1 new vector programs compiled in 2.0 s (0 with jump targets), switched in\n")

    def test_main_processor(self):
        self.check("code of the main processor during play: translating it now",
                   more="[ee-live +3.0s f200] no translated code at 0x00100000 (window 0x00100000): translating it now, the game waits\n")
        (self.folder / "ee/00000002-0001q.so").write_bytes(b"library")
        self.check("1 quick translations left: 00000002-0001q.so")


if __name__ == "__main__":
    unittest.main()
