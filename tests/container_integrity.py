"""Exercise builder selection without pulling a base image or opening a disc."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import am


class BuilderIntegrity(unittest.TestCase):
    def build(self, result, inspected):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            calls = []

            def command(*args):
                calls.append(args)
                if args[1] == "build":
                    args[args.index("--iidfile") + 1].write_text(result, encoding="ascii")

            with patch.object(am, "LOCAL", root), patch.object(am.shutil, "which", return_value="/bin/podman"), \
                    patch.object(am, "run", command), patch.object(am.os, "access", return_value=True), \
                    patch.object(am.subprocess, "check_output", return_value=inspected):
                self.calls = calls
                return am.container_build(root / "test.iso", True, root)[1]

    def test_build_and_live_compiler_use_the_same_id(self):
        image = "3" * 64
        env = self.build("sha256:" + image, image + "\n")
        self.assertEqual(env["AM_BUILDER_IMAGE"], image)
        self.assertIn(image, self.calls[1])

    def test_reject_wrong_or_missing_identity_before_running(self):
        for result in ("latest", "", "2" * 64):
            with self.assertRaises(ValueError):
                self.build(result, "1" * 64)
            self.assertEqual([cmd[1] for cmd in self.calls], ["build"])


if __name__ == "__main__":
    unittest.main()
