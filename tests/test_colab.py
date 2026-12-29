"""Offline tests with synthetic data only. Never invoke Google or a real GPU."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import setup_colab as setup
import colab_check as app


def reply(text="", rc=0):
    return subprocess.CompletedProcess([], rc, text, "private diagnostic")


EMPTY = reply("[colab] No active sessions found on server.\n")
OTHER = reply("[other] private-endpoint | Hardware: CPU | Variant: DEFAULT\n")
USAGE = reply("Current balance: 0.00 compute units\nUsage rate: 0.00/hr\nActive assignments: 0\n")
GPU = reply("MOCHI_CUDA_OK Tesla T4 29\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.out = StringIO()
        self.err = StringIO()
        for ctx in (redirect_stdout(self.out), redirect_stderr(self.err)):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__, None, None, None)

    def run_cli(self, *args):
        with patch.object(sys, "argv", ["colab_check.py", *args]):
            return app.main()


class Setup(Base):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        root = self.directory / "isolated"
        changing = patch.multiple(setup, ROOT=root, CLI=root / "venv/bin/colab")
        changing.start()
        self.addCleanup(changing.stop)

    def metadata(self, domain="files.pythonhosted.org"):
        return json.dumps({"urls": [{"filename": setup.WHEEL,
                                    "url": f"https://{domain}/{setup.WHEEL}"}]}).encode()

    def test_untrusted_domain(self):
        with patch.object(setup, "fetch", return_value=self.metadata("other.invalid")) as get:
            with self.assertRaises(RuntimeError):
                setup.download(self.directory)
            self.assertEqual(get.call_count, 1)

    def test_corrupt_download(self):
        with patch.object(setup, "fetch", side_effect=[self.metadata(), b"corrupt"]):
            with self.assertRaises(RuntimeError):
                setup.download(self.directory)
        self.assertFalse((self.directory / setup.WHEEL).exists())

    def test_verified_download(self):
        data = b"synthetic wheel"
        with patch.object(setup, "fetch", side_effect=[self.metadata(), data]), \
             patch.object(setup, "SHA256", hashlib.sha256(data).hexdigest()):
            self.assertEqual(setup.download(self.directory).read_bytes(), data)

    def test_existing_directory_preserved(self):
        setup.ROOT.mkdir()
        marker = setup.ROOT / "existing"
        marker.write_text("ok")
        with patch.object(setup, "download") as get, self.assertRaises(RuntimeError):
            setup.install()
        get.assert_not_called()
        self.assertEqual(marker.read_text(), "ok")

    def test_failed_install_cleanup(self):
        with patch.object(setup, "download"), \
             patch.object(setup, "create_env", side_effect=RuntimeError("test failure")), \
             self.assertRaises(RuntimeError):
            setup.install()
        self.assertFalse(setup.ROOT.exists())

    def test_install_repeat_offline(self):
        def fake_env(_wheel):
            setup.CLI.parent.mkdir(parents=True)
            setup.CLI.write_text(
                "#!/bin/sh\ncase \"$1\" in\n"
                "version) echo 'Version: 0.8.1' ;;\n"
                "skill) echo 'name: colab-operator' ;;\n"
                "*) exit 30 ;;\nesac\n")
            setup.CLI.chmod(0o700)
        with patch.object(setup, "download") as get, \
             patch.object(setup, "create_env", side_effect=fake_env):
            setup.install()
            setup.install()
            get.assert_called_once()
        self.assertIn("本机检查通过", self.out.getvalue())

    def test_missing_skill(self):
        setup.CLI.parent.mkdir(parents=True)
        setup.CLI.touch(mode=0o700)
        with patch.object(setup, "local", side_effect=["Version: 0.8.1", "missing"]), \
             self.assertRaises(RuntimeError):
            setup.check()


class OnlineCommandsSimulated(Base):
    def setUp(self):
        super().setUp()
        self.cli = Mock()
        ctx = patch.multiple(app, check=Mock(), call=self.cli)
        ctx.start()
        self.addCleanup(ctx.stop)

    def probe(self, *replies):
        self.cli.side_effect = replies
        return self.run_cli("probe", "--allow-compute")

    def test_flag_required(self):
        for flags in ([], ["--allow"]):
            with self.assertRaises(SystemExit):
                self.run_cli("probe", *flags)
        self.cli.assert_not_called()

    def test_verify_only(self):
        self.cli.side_effect = [OTHER, USAGE]
        self.assertEqual(self.run_cli("verify"), 0)
        self.assertEqual([x.args[0] for x in self.cli.call_args_list], ["sessions", "usage"])
        self.assertNotIn("private-endpoint", self.out.getvalue())

    def test_auth_needed(self):
        self.assertEqual(self.probe(reply("private oauth link", 1)), 1)
        self.assertEqual(self.cli.call_count, 1)
        self.assertNotIn("private", self.out.getvalue() + self.err.getvalue())

    def test_missing_usage(self):
        self.assertEqual(self.probe(EMPTY, reply("unknown")), 1)
        self.assertEqual(self.cli.call_count, 2)

    def test_existing_session_untouched(self):
        self.assertEqual(self.probe(OTHER, USAGE, GPU, OTHER), 0)
        self.assertEqual([x.args[0] for x in self.cli.call_args_list],
                         ["sessions", "usage", "run", "sessions"])
        cmd = self.cli.call_args_list[2].args
        self.assertIn("T4", cmd)
        self.assertNotIn("--keep", cmd)
        self.assertFalse(Path(cmd[-1]).exists())

    def test_pending_session(self):
        self.assertEqual(self.probe(EMPTY, USAGE, GPU, OTHER), 2)
        self.assertIn("释放未确认", self.err.getvalue())

    def test_unknown_cleanup(self):
        self.assertEqual(self.probe(EMPTY, USAGE, GPU, reply("unrecognized")), 2)

    def test_wrong_result(self):
        self.assertEqual(self.probe(EMPTY, USAGE, reply("MOCHI_CUDA_OK T4 30"), EMPTY), 1)
        self.assertNotIn("实算通过", self.out.getvalue())

    def test_timeout_still_checks_sessions(self):
        self.assertEqual(self.probe(EMPTY, USAGE, subprocess.TimeoutExpired("run", 300), OTHER), 1)
        self.assertEqual(self.cli.call_args.args, ("sessions",))
        self.assertIn("释放未确认", self.err.getvalue())

    def test_user_modified_test(self):
        with patch.object(app, "DIGEST", "0" * 64):
            self.assertEqual(self.probe(), 1)
        self.cli.assert_not_called()

    def test_no_cuda(self):
        torch = Mock()
        torch.cuda.is_available.return_value = False
        with patch.dict(sys.modules, torch=torch), self.assertRaises(RuntimeError):
            runpy.run_path(str(app.PROBE))
        torch.tensor.assert_not_called()

    def test_network_no_credentials(self):
        opener = Mock()
        opener.open.side_effect = TimeoutError()
        with patch("urllib.request.build_opener", return_value=opener):
            self.assertEqual(self.run_cli("network"), 1)
        self.cli.assert_not_called()
        self.assertEqual(opener.open.call_count, len(app.HOSTS))


if __name__ == "__main__":
    unittest.main()
