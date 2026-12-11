"""Exercise the installer's pin checkout using local Git repositories only."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PinnedNodeCheckout(unittest.TestCase):
    def test_pin_checkout_preserves_local_files(self):
        script = (ROOT / "install.sh").read_text()
        start = script.index('  if [ -n "${pin:-}" ]; then')
        end = script.index('\n  if [ "$install_deps"', start)
        block = script[start:end]
        for case in ("untracked", "tracked-modified", "untracked-collision", "ignored-collision"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as scratch:
                working = Path(scratch)
                source, dest = working / "source", working / "dest"

                def git(path, *args):
                    return subprocess.check_output(
                        ["git", "-C", str(path), *args], text=True, stderr=subprocess.PIPE
                    ).strip()

                source.mkdir()
                git(source, "init", "-q")
                git(source, "config", "user.name", "Test")
                git(source, "config", "user.email", "test@example.invalid")
                (source / "node.py").write_text("old\n")
                (source / ".gitignore").write_text("generated.txt\n")
                git(source, "add", ".")
                git(source, "commit", "-qm", "old")
                old = git(source, "rev-parse", "HEAD")
                git(working, "clone", "-q", str(source), str(dest))
                (source / "node.py").write_text("new\n")
                (source / "generated.txt").write_text("upstream\n")
                (source / "new.txt").write_text("upstream\n")
                git(source, "add", "-f", "node.py", "generated.txt", "new.txt")
                git(source, "commit", "-qm", "target")
                pin = git(source, "rev-parse", "HEAD")
                local = dest / {
                    "untracked": "my-notes.txt",
                    "tracked-modified": "node.py",
                    "untracked-collision": "new.txt",
                    "ignored-collision": "generated.txt",
                }[case]
                local.write_text("local\n")
                subprocess.run(
                    ["bash", "-eu", "-c", "for name in synthetic; do\n" + block + "\ndone"],
                    env={**os.environ, "dest": str(dest), "pin": pin},
                    check=True, capture_output=True, text=True,
                )
                self.assertEqual(local.read_text(), "local\n")
                self.assertEqual(git(dest, "rev-parse", "HEAD"), pin if case == "untracked" else old)
