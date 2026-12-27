import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "independent-review" / "scripts" / "review.py"
SAMPLE = ROOT / "examples" / "review.json"
sys.path.insert(0, str(SCRIPT.parent))
from review import review


def sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


class IndependentReviewTests(unittest.TestCase):
    def test_minority_finding_survives_with_evidence(self):
        data = sample()
        result = review(data)
        self.assertEqual(result["status"], "reviewed")
        self.assertEqual(result["missing"], [])
        self.assertEqual(len(result["reviewers"]), 3)
        issue, = result["issues"]
        self.assertEqual(issue["status"], "confirmed")
        self.assertIn("15", issue["basis"])
        claim, = issue["claims"]
        self.assertEqual(claim["reviewer"], "claude")
        self.assertEqual(claim["evidence"], data["receipts"][1]["evidence"])
        self.assertEqual(claim["source"], data["receipts"][1]["findings"][0]["source"])

    def test_one_unverified_issue_blocks_even_at_low_severity(self):
        data = sample()
        data["receipts"][1]["findings"][0]["severity"] = "low"
        data["decisions"] = []
        result = review(data)
        self.assertEqual(result["status"], "needs_verification")
        self.assertEqual(result["issues"][0]["status"], "unresolved")
        data["decisions"] = [{"id": "F1", "status": "unresolved", "basis": "Row 2 missing."}]
        self.assertEqual(review(data)["status"], "needs_verification")

    def test_keep_distinct_claims_and_dispositions(self):
        data = sample()
        data["receipts"][0]["findings"] = [
            dict(data["receipts"][1]["findings"][0], severity="medium"),
            {"id": "F2", "severity": "critical", "claim": "Count is 16.", "source": "Row 2"},
        ]
        data["decisions"].append({"id": "F2", "status": "rejected", "basis": "Recount gives 15."})
        result = review(data)
        self.assertEqual(result["status"], "reviewed")
        first, second = result["issues"]
        self.assertEqual([c["severity"] for c in first["claims"]], ["medium", "high"])
        self.assertEqual(second["status"], "rejected")

    def test_missing_precedes_unresolved_and_empty_arrays_are_valid(self):
        data = sample()
        data["decisions"] = []
        data["receipts"].pop()
        result = review(data)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["missing"], ["gemini"])
        self.assertEqual(result["issues"][0]["status"], "unresolved")
        data["receipts"] = []
        self.assertEqual(review(data)["missing"], data["required"])
        data["receipts"] = sample()["receipts"]
        data["receipts"][1]["findings"] = []
        self.assertEqual(review(data)["status"], "reviewed")

    def test_reject_stale_duplicate_pending_and_invalid_records(self):
        for change in (
            lambda d: d.update(required=[]),
            lambda d: d["required"].append("codex"),
            lambda d: d["receipts"].append(d["receipts"][0]),
            lambda d: d["receipts"][0].update(reviewer="other"),
            lambda d: d["receipts"][0].update(case="other"),
            lambda d: d["receipts"][0].update(revision="r1"),
            lambda d: d["receipts"][0].update(state="planned"),
            lambda d: d["receipts"][0].update(evidence=" "),
            lambda d: d["receipts"][0].update(findings={}),
            lambda d: d["receipts"][1]["findings"].__imul__(2),
            lambda d: d["receipts"][1]["findings"][0].update(severity="confirmed"),
            lambda d: d["receipts"][1]["findings"][0].pop("source"),
            lambda d: d["decisions"].append(d["decisions"][0]),
            lambda d: d["decisions"][0].update(id="unknown"),
            lambda d: d["decisions"][0].update(basis=""),
            lambda d: d["decisions"][0].update(status="approved"),
        ):
            data = sample()
            change(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                review(data)

    def test_file_and_stdin_agree_and_duplicate_keys_fail(self):
        command = [sys.executable, str(SCRIPT)]
        raw = SAMPLE.read_text(encoding="utf-8")
        for path in (str(SAMPLE), "-"):
            output = subprocess.check_output(command + [path], text=True,
                                             input=raw if path == "-" else None, timeout=10)
            self.assertEqual(json.loads(output), review(sample()))
        invalid = raw.replace('"case":', '"case": "other", "case":', 1)
        proc = subprocess.run(command + ["-"], text=True, input=invalid, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(proc.stdout)
        self.assertIn("duplicate JSON field", proc.stderr)


if __name__ == "__main__":
    unittest.main()
