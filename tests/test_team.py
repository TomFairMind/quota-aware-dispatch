import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TEAM = "independent-review/scripts/team.py"
CLOCK = "2030-05-01T12:00:00Z"
NAMES = ["codex", "claude", "gemini"]
team = run_path(str(ROOT / "skills" / TEAM))
install = run_path(str(ROOT / "install.py"))["install"]


def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


class TeamTests(unittest.TestCase):
    def setUp(self):
        self.case = example("handoff")
        self.snapshot = example("team")
        self.request = example("review")

    def plan(self):
        return team["prepare"](self.case, self.snapshot, NAMES, CLOCK)

    def finish(self):
        return team["finish"](self.case, self.request, NAMES)

    def test_roster_and_blind_packet(self):
        result = self.plan()
        self.assertEqual(result["status"], "ready")
        self.assertEqual(sorted(a["route"] for a in result["plan"]["assignments"]), sorted(NAMES))
        self.assertNotIn("entries", result["packet"])
        self.assertNotIn(self.case["entries"][0]["text"], json.dumps(result))
        self.request = result["request"]
        self.assertEqual(self.finish()["review"]["missing"], NAMES)
        self.assertIsNone(self.finish()["proposal"])

    def test_hold_with_no_substitution(self):
        self.snapshot = example("demo")
        p = self.plan()
        self.assertEqual(p["waiting"], ["gemini"])
        self.assertIsNone(p["packet"])
        self.assertIn("double-check", [j["job"] for j in p["plan"]["held"]])

    def test_unknown_or_low_tier(self):
        self.snapshot["route_tiers"] = {"gemini": 1, "codex": 2}
        self.assertEqual(self.plan()["waiting"], ["claude", "gemini"])
        self.snapshot["jobs"][0]["min_tier"] = True
        with self.assertRaises(ValueError):
            self.plan()

    def test_inflight_and_missing_cost(self):
        job = self.snapshot["jobs"][0]
        job["state"] = "running"
        self.assertEqual(self.plan()["waiting"], NAMES)
        job["state"] = "ready"
        del job["costs"]["codex"]
        self.assertEqual(self.plan()["waiting"], ["codex"])

    def test_reject_duplicate_and_shrunk_roster(self):
        self.snapshot["jobs"].append(self.snapshot["jobs"][0])
        with self.assertRaises(ValueError):
            self.plan()
        self.request["required"].pop()
        self.request["receipts"].pop()
        with self.assertRaises(ValueError):
            self.finish()

    def test_stale_revision(self):
        self.case["revision"] = "r3"
        with self.assertRaises(ValueError):
            self.finish()

    def test_unchecked_or_missing_cannot_propose(self):
        self.request["decisions"] = []
        self.assertEqual(self.finish()["review"]["status"], "needs_verification")
        self.assertIsNone(self.finish()["proposal"])
        self.request["receipts"].pop()
        self.assertEqual(self.finish()["review"]["status"], "incomplete")
        self.assertIsNone(self.finish()["proposal"])

    def test_propose_only(self):
        result = self.finish()
        self.assertEqual(result["review"]["status"], "reviewed")
        self.assertEqual(result["proposal"]["state"], "proposed")
        self.assertIn("15", result["proposal"]["text"])
        self.assertEqual(self.case, example("handoff"))

    def test_install_separately_then_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for name, command in [
                ("shared-handoff", ["handoff.py", "blind", "handoff.json"]),
                ("independent-review", ["review.py", "review.json"]),
                ("quota-aware-dispatch", ["dispatch.py", "demo.json", "--at", CLOCK])
            ]:
                solo = dest / name
                install(solo, [name])
                args = [str(ROOT / "examples" / a) if a.endswith(".json") else a
                        for a in command[1:]]
                out = subprocess.check_output([sys.executable, "-B", str(solo / name / "scripts" /
                                               command[0]), *args], cwd=solo)
                self.assertTrue(json.loads(out))
                self.assertEqual(list(solo.iterdir()), [solo / name])
            installed = dest / "all"
            self.assertEqual(len(install(installed, [])), 3)
            self.assertEqual(install(installed, []), [])
            report = subprocess.check_output([sys.executable, "-B", str(installed / TEAM),
                "finish", str(ROOT / "examples/handoff.json"), str(ROOT / "examples/review.json")],
                cwd=installed)
            self.assertEqual(json.loads(report)["proposal"]["state"], "proposed")
            entry = installed / "shared-handoff/SKILL.md"
            entry.write_text("Custom local copy", encoding="utf-8")
            with self.assertRaises(ValueError):
                install(installed, [])
            self.assertEqual(entry.read_text(), "Custom local copy")


if __name__ == "__main__":
    unittest.main()
