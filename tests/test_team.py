from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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

    def test_reordered_receipts_do_not_duplicate_a_proposal(self):
        self.request["receipts"][2]["findings"] = [
            dict(id="F2", severity="medium", claim="Check unit", source="Row 2")]
        self.request["decisions"].append(dict(id="F2", status="rejected", basis="Unit given"))
        self.case["entries"].append(self.finish()["proposal"])
        self.request["receipts"].reverse()
        self.assertIsNone(self.finish()["proposal"])
        self.request["decisions"][1]["basis"] = "New evidence"
        self.assertIsNotNone(self.finish()["proposal"])

    def test_same_review_already_accepted_is_not_proposed_again(self):
        self.case["entries"].append(dict(self.finish()["proposal"], state="accepted"))
        self.assertIsNone(self.finish()["proposal"])

    def partial(self):
        saved = self.plan()
        saved["request"]["receipts"] = self.request["receipts"][:2]
        return saved

    def resume(self, saved, *unstarted):
        return team["prepare"](self.case, self.snapshot, NAMES, CLOCK, saved, unstarted)

    def test_resume_only_verified_unstarted_no_double_charge(self):
        saved = self.partial()
        self.snapshot["pools"]["claude-week"]["remaining_pct"] = 0
        result = self.resume(saved, "gemini")
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["plan"]["assignments"], [{"job": "review/gemini", "route": "gemini"}])
        self.assertEqual(result["request"], saved["request"])
        self.assertEqual(set(result["packet"]), {"case", "revision", "question", "evidence"})
        self.assertNotIn(self.request["receipts"][1]["evidence"], json.dumps(result["packet"]))
        quota = result["plan"]["pools"]["codex-week"]
        self.assertEqual(quota["budget_pct"], quota["unassigned_pct"])

        result["request"]["receipts"][0]["evidence"] = "Rewritten"
        self.assertNotEqual(result["request"], saved["request"])

    def test_resume_cli_using_old_plan_format(self):
        args = [sys.executable, "-IB", str(ROOT / "skills" / TEAM), "plan",
                str(ROOT / "examples/handoff.json"), str(ROOT / "examples/team.json"),
                "--at", CLOCK, "--resume", "-"]
        raw = json.dumps(self.partial())
        hold = json.loads(subprocess.check_output(args, input=raw, text=True))
        self.assertEqual(hold["status"], "hold")
        ready = json.loads(subprocess.check_output(args + ["--unstarted", "gemini"],
                                                   input=raw, text=True))
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(len(ready["plan"]["assignments"]), 1)
        rejected = subprocess.run(args, input="null", text=True, capture_output=True)
        self.assertEqual(rejected.returncode, 2)
        self.assertEqual(rejected.stdout, "")

    def test_plan_brief_omits_evidence_and_does_not_double_count(self):
        args = [sys.executable, "-IB", str(ROOT / "skills" / TEAM), "plan",
                str(ROOT / "examples/handoff.json"), str(ROOT / "examples/team.json"),
                "--at", CLOCK, "--resume", "-", "--brief"]
        saved = self.partial()
        raw = json.dumps(saved)
        def show(flags):
            return subprocess.check_output(args + flags, input=raw, text=True)
        hold = show([])
        ready = show(["--unstarted", "gemini"])
        self.assertIn('"gemini"  check original run', hold)
        self.assertIn('"gemini"  planned', ready)
        for line in [hold, ready]:
            for row in saved["request"]["receipts"]:
                self.assertNotIn(row["evidence"], line)
            self.assertNotIn(saved["packet"]["question"], line)
            self.assertNotIn(saved["request"]["receipts"][1]["findings"][0]["claim"], line)
        refused = subprocess.run(args[:3] + ["finish"] + args[4:6] + ["--brief"],
                                 capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("--brief applies to plan only", refused.stderr)
        no_saved = subprocess.run(args[:-3] + ["--brief"], capture_output=True, text=True)
        self.assertEqual(no_saved.returncode, 2)
        self.assertIn("--brief needs --resume", no_saved.stderr)
        self.assertEqual(no_saved.stdout, "")

    def test_summary_in_an_embedded_text_stream(self):
        stream = StringIO()
        with tempfile.TemporaryDirectory() as folder:
            saved = Path(folder) / "saved.json"
            saved.write_text(json.dumps(self.partial()), encoding="utf-8")
            args = [TEAM, "plan", str(ROOT / "examples/handoff.json"),
                    str(ROOT / "examples/team.json"), "--at", CLOCK, "--resume", str(saved), "--brief"]
            with patch.object(sys, "argv", args), redirect_stdout(stream):
                team["main"]()
        self.assertIn("Reviews received 2/3 | New reviews planned 0", stream.getvalue())

    def test_brief_separates_unrelated_work_and_unconfirmed_starts(self):
        saved = self.plan()
        saved["request"]["receipts"] = self.request["receipts"][:1]
        job = self.snapshot["jobs"][0]
        self.snapshot["jobs"].append(dict(job, id="review/unrelated", priority=1,
                                          costs={"codex": job["costs"]["codex"]}))
        result = self.resume(saved, "gemini")
        self.assertEqual(result["plan"]["assignments"][0]["job"], "review/unrelated")
        brief = team["brief"](result)
        self.assertIn("New reviews planned 0", brief)
        self.assertIn('"claude"  check original run', brief)
        self.assertIn('"gemini"  on hold', brief)
        self.assertNotIn("unrelated", brief)
        self.snapshot["pools"]["agy-session"]["remaining_pct"] = 1
        self.assertIn('"gemini"  on hold', team["brief"](self.resume(saved, "claude", "gemini")))

    def test_team_outputs_utf8_even_on_a_legacy_console(self):
        self.case["question"] = "萤络 · 核对数量"
        raw = json.dumps(self.case, ensure_ascii=False).encode("utf-8")
        args = [sys.executable, "-B", str(ROOT / "skills" / TEAM), "plan", "-",
                str(ROOT / "examples/team.json"), "--at", CLOCK]
        out = subprocess.check_output(args, input=raw, env=dict(os.environ, PYTHONIOENCODING="gbk"))
        self.assertEqual(json.loads(out.decode("utf-8"))["packet"]["question"], self.case["question"])

    def test_no_second_copy_via_reserved_job_id(self):
        saved = self.partial()
        self.snapshot["jobs"].append(dict(self.snapshot["jobs"][0], id="review/claude"))
        with self.assertRaises(ValueError):
            self.resume(saved, "gemini")

    def test_resume_unknown_running_or_unfunded_never_replays(self):
        saved = self.partial()
        for state, names in [("ready", []), ("running", ["gemini"]), ("blocked", ["gemini"])]:
            self.snapshot["jobs"][0]["state"] = state
            out = self.resume(saved, *names)
            self.assertEqual(out["waiting"], ["gemini"])
            self.assertIsNone(out["packet"])
            self.assertEqual(out["plan"]["assignments"], [])
        self.snapshot["jobs"][0]["state"] = "ready"
        self.snapshot["pools"]["agy-session"]["remaining_pct"] = 1
        self.assertEqual(self.resume(saved, "gemini")["status"], "hold")

    def test_resume_collected_needs_no_new_assignments_or_approval(self):
        saved = self.partial()
        saved["request"]["receipts"] = self.request["receipts"]
        out = self.resume(saved)
        self.assertEqual(out["status"], "collected")
        self.assertIsNone(out["packet"])
        self.assertEqual(out["plan"]["assignments"], [])
        self.assertIsNone(team["finish"](self.case, out["request"], NAMES, saved)["proposal"])

    def test_resume_rejects_wrong_packet_roster_and_started_names(self):
        for names in [("claude",), ("gemini", "gemini"), ("other",)]:
            with self.assertRaises(ValueError):
                self.resume(self.partial(), *names)
        saved = self.partial()
        saved["request"]["required"].pop()
        with self.assertRaises(ValueError):
            self.resume(saved)
        saved = self.partial()
        self.case["evidence"][0] = "Different source with same revision label"
        with self.assertRaises(ValueError):
            self.resume(saved, "gemini")
        with self.assertRaises(ValueError):
            team["finish"](self.case, self.request, NAMES, saved)

    def test_finish_preserves_saved_first_pass(self):
        saved = self.plan()
        saved["request"]["receipts"] = example("review")["receipts"][:1]
        self.assertIsNotNone(team["finish"](self.case, self.request, NAMES, saved)["proposal"])
        self.request["receipts"][0]["evidence"] = "Edited after reading peers"
        with self.assertRaises(ValueError):
            team["finish"](self.case, self.request, NAMES, saved)

    def test_late_claim_cannot_inherit_a_saved_decision_without_rechecking(self):
        saved = self.partial()
        saved["request"]["decisions"] = example("review")["decisions"]
        finding = self.request["receipts"][1]["findings"][0]
        late = dict(finding, claim="The count is 16.", source="Second check")
        self.request["receipts"][2]["findings"] = [late]
        with self.assertRaisesRegex(ValueError, "recheck"):
            team["finish"](self.case, self.request, NAMES, saved)
        self.request["decisions"].clear()
        self.assertIsNone(team["finish"](self.case, self.request, NAMES, saved)["proposal"])
        self.request["decisions"].append(dict(id="F1", status="confirmed",
            basis="The new count assumes four loose units. Row 2 has three."))
        result = team["finish"](self.case, self.request, NAMES, saved)
        self.assertEqual(result["proposal"]["state"], "proposed")
        self.assertEqual([c["claim"] for c in result["review"]["issues"][0]["claims"]],
                         [finding["claim"], late["claim"]])

    def test_different_wording_before_a_first_decision_is_valid(self):
        saved = self.partial()
        finding = self.request["receipts"][1]["findings"][0]
        self.request["receipts"][2]["findings"] = [dict(finding, claim="One short, total 15.")]
        result = team["finish"](self.case, self.request, NAMES, saved)
        self.assertEqual(result["proposal"]["state"], "proposed")
        self.assertEqual(len(result["review"]["issues"][0]["claims"]), 2)

    def test_matching_claim_or_separate_issue_does_not_invalidate_saved_decision(self):
        saved = self.partial()
        saved["request"]["decisions"] = example("review")["decisions"]
        finding = self.request["receipts"][1]["findings"][0]
        self.request["receipts"][2]["findings"] = [
            dict(finding, source="Independent count", severity="low"),
            dict(finding, id="F2", claim="Two units missing."),
        ]
        self.request["decisions"].append(dict(id="F2", status="rejected", basis="Only one missing."))
        result = team["finish"](self.case, self.request, NAMES, saved)
        self.assertEqual(result["proposal"]["state"], "proposed")

    def test_partial_confirmation_holds_group_without_blocking_other_work(self):
        saved = self.plan()
        saved["request"]["receipts"] = self.request["receipts"][:1]
        self.snapshot["jobs"].append(dict(id="other", priority=1, state="ready",
                                          costs={"claude": {"claude-session": 9, "claude-week": 2}}))
        out = self.resume(saved, "gemini")
        self.assertEqual(out["status"], "hold")
        self.assertEqual(out["plan"]["assignments"], [{"job": "other", "route": "claude"}])
        self.assertIsNone(out["packet"])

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
