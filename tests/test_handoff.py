import json
import os
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "shared-handoff" / "scripts" / "handoff.py"
SAMPLE = ROOT / "examples" / "handoff.json"
sys.path.insert(0, str(SCRIPT.parent))
from handoff import handoff


def cli(*args, stdin=""):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        input=stdin, capture_output=True, text=True,
    )


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.new = dict(id="e2", state="accepted", revision="r2", text="Count loose units.",
                        source="r2 inventory, row 2", supersedes="e1")

    def test_utf8_roundtrip_with_bom_and_different_console_encoding(self):
        self.case["question"] = "萤络 · 核对数量"
        raw = json.dumps(self.case, ensure_ascii=False).encode("utf-8-sig")
        env = dict(os.environ, PYTHONIOENCODING="gbk")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            path.write_bytes(raw)
            for source in (str(path), "-"):
                args = [sys.executable, "-B", str(SCRIPT), "blind", source]
                output = subprocess.check_output(args, env=env, input=raw, stderr=subprocess.PIPE)
                self.assertEqual(json.loads(output.decode("utf-8"))["question"], self.case["question"])

    def test_blind_stdin_has_only_current_material(self):
        self.case["entries"][0]["text"] = "PRIOR_DECISION"
        result = cli("blind", "-", stdin=json.dumps(self.case))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            key: self.case[key] for key in ("case", "revision", "question", "evidence")
        })
        self.assertNotIn("PRIOR_DECISION", result.stdout + result.stderr)

    def test_proposal_keeps_active_decision_until_adopted(self):
        proposal = {**self.new, "state": "proposed"}
        pending = handoff("record", self.case, proposal)
        old = self.case["entries"][0]
        self.assertEqual(handoff("resume", pending)["entries"], [{**old, "stale": True}])
        adopted = {**self.new, "id": "e3"}
        updated = handoff("record", pending, adopted)
        self.assertEqual(updated["entries"], [old, proposal, adopted])
        self.assertEqual(handoff("resume", updated)["entries"], [{**adopted, "stale": False}])
        self.assertEqual(self.case["entries"], [old])

    def test_editing_a_record_does_not_rewrite_evidence_or_history(self):
        original = json.loads(SAMPLE.read_text(encoding="utf-8"))
        proposed = dict(self.new, state="proposed")
        draft = handoff("record", self.case, proposed)
        draft["entries"][0]["text"] = "Revised in the new draft"
        draft["evidence"][0] = "Different source"
        proposed["state"] = "accepted"
        self.assertEqual(self.case, original)
        self.assertEqual(draft["entries"][-1]["state"], "proposed")
        self.assertEqual([e["id"] for e in handoff("resume", draft)["entries"]], ["e1"])

    def test_unrelated_decisions_survive_and_retired_targets_are_invalid(self):
        other = dict(self.new, id="other")
        del other["supersedes"]
        both = handoff("record", self.case, other)
        updated = handoff("record", both, self.new)
        self.assertEqual([row["id"] for row in handoff("resume", updated)["entries"]],
                         ["other", "e2"])
        with self.assertRaises(ValueError):
            handoff("record", updated, dict(self.new, id="e3"))

    def test_reject_invalid_entry(self):
        for patch in (dict(id="e1"), dict(id=""), dict(revision="r1"), dict(source="  "),
                      dict(text=None), dict(supersedes="unknown"), dict(supersedes=["e1"]),
                      dict(state="approved"), dict(case="other"), dict(stale=False)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                handoff("record", self.case, {**self.new, **patch})

    def test_invalid_history_or_malformed_evidence(self):
        for patch in (dict(entries=[self.new]), dict(entries=None), dict(answer="secret"),
                      dict(evidence=[""]), dict(evidence=[{"decision": "secret"}])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                handoff("blind", {**self.case, **patch})

    def test_cli_record_returns_complete_copy_without_writing(self):
        before = SAMPLE.read_bytes()
        result = cli("record", SAMPLE, "-", stdin=json.dumps(self.new))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(SAMPLE.read_bytes(), before)
        self.assertEqual(json.loads(result.stdout), {
            **self.case, "entries": [*self.case["entries"], self.new],
        })
        resumed = cli("resume", "-", stdin=result.stdout)
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(json.loads(resumed.stdout)["entries"], [{**self.new, "stale": False}])

    def test_cli_invalid_input_emits_no_partial_document(self):
        for args in (("record", SAMPLE), ("record", "-", "-"), ("resume", SAMPLE, "-"),
                     ("record", SAMPLE, "-"), ("blind", "-")):
            with self.subTest(args=args):
                result = cli(*args, stdin='{"id":"first","id":"second"}')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)
