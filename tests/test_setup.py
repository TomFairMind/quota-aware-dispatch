from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

installer = run_path(str(Path(__file__).resolve().parents[1] / "install.py"))


class SetupTests(TestCase):
    def run_setup(self, home, hosts):
        with patch("shutil.which", side_effect=lambda h: h if h in hosts else None):
            log = StringIO()
            with redirect_stdout(log):
                installer["setup"](home)
            return log.getvalue()

    def test_shared_path_replay_and_idempotence(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            hosts = ["codex", "claude", "gemini"]
            log = self.run_setup(home, hosts)
            self.assertEqual(log.count("Offline demo passed"), 2)
            for expected in ("codex: /skills", "claude: /skills", "gemini: /skills list",
                             "still unverified", "were not enabled", *installer["FILES"]):
                self.assertIn(expected, log)
            self.assertEqual(len(list(home.rglob("SKILL.md"))), 6)
            self.assertEqual(self.run_setup(home, hosts).count("Already installed"), 2)
            self.assertFalse((home / ".gemini").exists())

    def test_conflict_in_second_destination_leaves_first_untouched(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            target = home / ".claude/skills/independent-review/SKILL.md"
            target.parent.mkdir(parents=True)
            target.write_text("custom")
            with self.assertRaisesRegex(ValueError, "different files"):
                self.run_setup(home, ["codex", "claude"])
            self.assertFalse((home / ".agents").exists())
            self.assertEqual(target.read_text(), "custom")

    def test_no_client_and_single_client(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            with self.assertRaisesRegex(ValueError, "No supported CLI"):
                self.run_setup(home, [])
            self.assertEqual(list(home.iterdir()), [])
            self.assertIn("Offline demo passed", self.run_setup(home, ["claude"]))
            self.assertEqual(len(list(home.rglob("SKILL.md"))), 3)
            self.assertFalse((home / ".agents").exists())

    def test_existing_gemini_customization_is_not_shadowed(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            custom = home / ".gemini/skills/shared-handoff/SKILL.md"
            custom.parent.mkdir(parents=True)
            custom.write_text("custom")
            with self.assertRaisesRegex(ValueError, "shared-handoff"):
                self.run_setup(home, ["codex", "gemini", "claude"])
            self.assertEqual(list(home.iterdir()), [home / ".gemini"])
