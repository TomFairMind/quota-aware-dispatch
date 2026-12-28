"""Exercise the opt-in without network access or real applications."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

installer = run_path(str(Path(__file__).resolve().parents[1] / "install.py"))
offer = installer["offer_ai_quota"]


class MacOptionTests(TestCase):
    def choose(self, flag=None, *, tty=True, answer="", supported=True, existing=False):
        install = Mock()
        home = Path("test-home")
        with patch.dict(offer.__globals__, supports_ai_quota=lambda: supported,
                        install_ai_quota=install), patch("sys.stdin") as stdin, \
                patch("builtins.input", side_effect=[answer]) as ask, \
                patch.object(Path, "exists", return_value=existing), \
                patch.object(Path, "is_symlink", return_value=False), redirect_stdout(StringIO()):
            stdin.isatty.return_value = tty
            offer(home, flag)
        if install.called:
            install.assert_called_once_with(home / "Applications")
        return ask.call_count, install.call_count

    def test_interactive_opt_in(self):
        for answer in ("y", " YES "):
            self.assertEqual(self.choose(answer=answer), (1, 1))
        for answer in ("", "n", "maybe", EOFError()):
            self.assertEqual(self.choose(answer=answer), (1, 0))

    def test_unattended_and_flags(self):
        self.assertEqual(self.choose(tty=False), (0, 0))
        self.assertEqual(self.choose(False), (0, 0))
        self.assertEqual(self.choose(True, tty=False), (0, 1))

    def test_existing_copy_is_preserved(self):
        for flag in (None, True):
            self.assertEqual(self.choose(flag, existing=True), (0, 0))

    def test_unsupported_platform(self):
        self.assertEqual(self.choose(supported=False), (0, 0))
        with self.assertRaisesRegex(ValueError, "Apple silicon"):
            self.choose(True, supported=False)

    def test_platform_detection(self):
        supported = installer["supports_ai_quota"]
        with patch("sys.platform", "linux"):
            self.assertFalse(supported())
        with patch("sys.platform", "darwin"), patch("platform.mac_ver") as version, \
                patch("platform.machine") as cpu, patch("subprocess.check_output") as check:
            cpu.return_value = "arm64"
            version.return_value = ("12.6",)
            self.assertFalse(supported())
            version.return_value = ("13.0",)
            self.assertTrue(supported())
            cpu.return_value = "x86_64"
            check.return_value = b"0"
            self.assertFalse(supported())
            check.return_value = b"1"
            self.assertTrue(supported())

    def test_bad_download_stops_before_extraction_and_keeps_skills(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            dest = home / ".agents/skills"
            installer["install"](dest, [])
            with patch.dict(offer.__globals__, download_ai_quota=lambda p: p.write_bytes(b"bad")), \
                    patch("subprocess.run") as run, self.assertRaisesRegex(ValueError, "SHA-256"):
                installer["install_ai_quota"](home / "Applications")
            run.assert_not_called()
            self.assertEqual(list((home / "Applications").iterdir()), [])
            self.assertEqual(installer["plan"](dest, []), [])
            self.assertTrue((dest / "quota-aware-dispatch/SKILL.md").is_file())
