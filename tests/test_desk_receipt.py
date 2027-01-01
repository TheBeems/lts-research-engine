"""Exercise only a fake official checkout and a synthetic transport."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import desk_receipt as desk

LINUX = sys.platform.startswith("linux")


class Guard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(tmp.name)
        Path(".oma/leases").mkdir(parents=True)
        Path(".oma/me").write_text("example")
        Path("tools").mkdir()
        Path("tools/oma.sh").write_text('#!/bin/bash\nset -eu\nSITE=https://lefttosolve.com\nQ=handle=example\nR="$(curl -sS -m 30 "$SITE/api/desk/next?$Q")"\nexit "$EXIT"\n')
        Path("curl").write_text('#!/bin/bash\ncat fixture\n')
        for p in ("tools/oma.sh","curl"):
            Path(p).chmod(0o700)
        Path("tools/lease_files.py").write_text('import json,sys,pathlib\nr=json.load(sys.stdin)\npathlib.Path(".oma/leases/x").write_text(r["lease"])')
        # Restoring all of os.environ drops unrelated empty Git settings on Windows.
        env = dict(PATH=tmp.name+os.pathsep+os.environ["PATH"], EXIT="1",
                   OMA_BATCH="0", OMA_PREVIEW_KEY="", OMA_SITE="")
        for key, value in env.items():
            if key in os.environ:
                self.addCleanup(os.environ.__setitem__, key, os.environ[key])
            else:
                self.addCleanup(os.environ.pop, key, None)
            os.environ[key] = value
        Path("fixture").write_text(json.dumps(dict(problem=dict(id="x"),lease="dummy")))

    @unittest.skipUnless(LINUX, "Linux receipt helper")
    def test_failure(self):
        with self.assertRaises(SystemExit):
            desk.run("next","open","example")
        with self.assertRaises(SystemExit):
            desk.run("restore","x","other")
        self.assertEqual(desk.receipt()["problem"]["id"],"x")
        with self.assertRaises(SystemExit):
            desk.run("next","step","example")
        with self.assertRaises(SystemExit):
            desk.run("restore","y","example")
        desk.run("restore","x","example")
        self.assertEqual(Path(".oma/leases/x").read_text(),"dummy")
        Path(".oma/leases/x").write_text("different")
        with self.assertRaises(SystemExit):
            desk.run("restore","x","example")
        desk.run("resolved","x","example")
        self.assertFalse(desk.PENDING.exists())

    @unittest.skipUnless(LINUX, "Linux receipt helper")
    def test_malformed(self):
        Path("fixture").write_text("{")
        with self.assertRaises(SystemExit):
            desk.run("next","step","example")
        self.assertIsNone(desk.receipt())
        with self.assertRaises(SystemExit):
            desk.run("restore","x","example")
        self.assertTrue(desk.PENDING.exists())

    def test_zero_exit_without_matching_lease_blocks_next(self):
        """LTS risk: requesting another assignment while a successful claim is unresolved."""
        os.environ["EXIT"]="0"
        if not LINUX:
            # Replace only the shell boundary. Keep real receipt and lease files.
            def capture(cmd, *, check):
                self.assertEqual(cmd, ["bash", "-c", desk.CAPTURE, "desk", "formalize"])
                (desk.PENDING/"response").write_bytes(Path("fixture").read_bytes())
                return desk.subprocess.CompletedProcess(cmd, 0)
            self.enterContext(patch.object(desk.subprocess, "run", capture))
        lease = Path(".oma/leases/x")
        for saved in (None, "other"):
            if saved:
                lease.write_text(saved)
            with self.assertRaisesRegex(SystemExit, "Pending"):
                desk.run("next", "formalize", "example")
            self.assertEqual(desk.receipt()["problem"]["id"], "x")
            with self.assertRaisesRegex(SystemExit, "unresolved"):
                desk.run("next", "step", "example")
            desk.run("resolved", "x", "example")
            self.assertFalse(desk.PENDING.exists())

        # A matching lease must also allow normal progress after reconciliation.
        lease.write_text("dummy\n")
        desk.run("next","formalize","example")
        self.assertFalse(desk.PENDING.exists())


if __name__=="__main__":
    unittest.main()
