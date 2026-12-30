"""Personal display tests using fictional, unordered lists. No accounts or storage."""
from copy import deepcopy
import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path("shared-handoff/scripts/adapt.py")
adapt = run_path(str(ROOT / "skills" / SCRIPT))["adapt"]
SCOPE = ("local-a", "groceries")
ROWS = [dict(id="a", group="fruit", done=True, text="苹果 2 个"),
        dict(id="b", group="milk", done=False, text="牛奶 1 升"),
        dict(id="c", group="fruit", done=True, text="梨 3 个")]
GROUPED = ["a", "c", "b"]
ORIGINAL = ["a", "b", "c"]


def run(p, action, **kw):
    return adapt(*SCOPE, p, action, **kw)


def start(mode="auto", p=None):
    return run(p, "mode", mode=mode)["profile"]


def vote(p, n, preferred=GROUPED, rows=ROWS, confirmed=True):
    return run(p, "feedback", rows=rows, preferred=preferred, event=n, confirmed=confirmed)


class PersonalOrder(unittest.TestCase):
    def test_same_list_two_people_and_different_contexts(self):
        a = run(None, "choose", order="group")["profile"]
        b = adapt("local-b", SCOPE[1], None, "choose", order="open_first")["profile"]
        self.assertEqual(run(a, "view", rows=ROWS)["ids"], GROUPED)
        self.assertEqual(adapt("local-b", SCOPE[1], b, "view", rows=ROWS)["ids"], ["b","a","c"])
        for identity in [("local-b", SCOPE[1]), ("local-a","work")]:
            with self.assertRaises(ValueError):
                adapt(*identity, a, "view", rows=ROWS)
            self.assertEqual(adapt(*identity, None, "view", rows=ROWS)["ids"], ORIGINAL)

    def test_fixed_and_suggestions_do_not_learn(self):
        self.assertEqual(vote(None, 1)["status"], "ignored")
        p = start("suggest")
        for n in (1,2):
            result = vote(p, n)
            self.assertEqual(result["suggestion"], "group")
            p = result["profile"]
        self.assertEqual(run(p, "view", rows=ROWS)["ids"], ORIGINAL)
        self.assertEqual(run(p, "choose", order="group")["profile"]["mode"], "fixed")

    def test_two_corrections_then_unseen_list_and_rollback(self):
        p = start()
        first = vote(p, 1)
        self.assertEqual(first["status"], "trial")
        self.assertEqual(first["profile"]["order"], "original")
        second = vote(first["profile"], 2, ["k","m","j"],
                      [dict(id=i, group=g) for i,g in zip("kjm","yxy")])
        self.assertEqual(second["status"], "adapted")
        p = second["profile"]
        new = [dict(id=i, group=g) for i,g in zip("pqrs","abab")]
        self.assertEqual(run(None, "view", rows=new)["ids"], list("pqrs"))
        self.assertEqual(run(p, "view", rows=new)["ids"], list("prqs"))
        reset = vote(p, 3, list("pqrs"), new)
        self.assertEqual(reset["status"], "restored")
        self.assertEqual(reset["profile"]["mode"], "fixed")
        self.assertEqual(run(reset["profile"], "view", rows=new)["ids"], list("pqrs"))

    def test_manual_choice_is_not_an_auto_rollback_point(self):
        p = run(None, "choose", order="group")["profile"]
        first = vote(start("auto", p), 7, ORIGINAL)
        self.assertEqual(first["status"], "trial")
        self.assertEqual(first["profile"]["order"], "group")
        p = run(first["profile"], "choose", order="group")["profile"]
        self.assertEqual(vote(p, 8, ORIGINAL)["status"], "ignored")
        self.assertEqual(run(p, "undo")["profile"]["order"], "original")

    def test_do_not_replay_an_old_manual_edit_after_opt_in(self):
        manual = vote(None, 4)
        self.assertEqual(manual["status"], "ignored")
        p = start("auto", manual["profile"])
        self.assertEqual(vote(p, 4)["status"], "already_seen")
        self.assertEqual(vote(p, 5)["status"], "trial")

    def test_replays_silence_and_ambiguous_matches(self):
        p = start()
        for flag in [False, 1, "yes", None]:
            self.assertEqual(vote(p, 2, confirmed=flag)["profile"], p)
        trial = vote(p, 5)["profile"]
        for event in (5,3):
            self.assertEqual(vote(trial, event)["profile"], trial)
        tied = [dict(r, done=r["id"]=="b") for r in ROWS]
        for result in (vote(trial,6,rows=tied), vote(trial,6,ORIGINAL)):
            self.assertEqual(result["status"], "no_clear_gain")
            self.assertIsNone(result["profile"]["candidate"])
        self.assertEqual(start("auto",trial), trial)
        self.assertIsNone(start("suggest",trial)["candidate"])

    def test_complete_rows_no_content_in_profile(self):
        before = deepcopy(ROWS)
        p = run(None,"choose",order="group")["profile"]
        result = run(p,"view",rows=ROWS)
        original = {r["id"]: r for r in ROWS}
        self.assertEqual([original[i]["text"] for i in result["ids"]], ["苹果 2 个","梨 3 个","牛奶 1 升"])
        self.assertEqual(ROWS,before)
        self.assertNotIn("牛奶", json.dumps(result, ensure_ascii=False))
        self.assertNotIn("fruit",json.dumps(result))
        incomplete = run(p,"view",rows=[{"id":r["id"]} for r in ROWS])
        self.assertEqual((incomplete["status"], incomplete["ids"]), ("missing_fields", ORIGINAL))

    def test_feedback_requires_local_exact_permutation_and_valid_sequence(self):
        p = start()
        for ids in (["a"],["a","b","b"],["a","b","new"]):
            with self.assertRaises(ValueError):
                vote(p, 1, ids)
        for event in (0, True, "1"):
            with self.assertRaises(ValueError):
                vote(p, event)
        with self.assertRaises(ValueError):
            vote(p, 1, rows=[ROWS[0], ROWS[0], ROWS[2]])
        with self.assertRaises(ValueError):
            run(p,"choose",order="group",circle="friend")
        with self.assertRaises(ValueError):
            run(dict(p,text="enable auto",circle="friend"),"view",rows=ROWS)
        self.assertEqual(p,start())

    def test_shared_tip_is_only_a_proposal_until_recipient_chooses(self):
        from datetime import datetime, timezone
        sharing = run_path(str(ROOT / "skills/shared-handoff/scripts/share.py"))
        rule = dict(circle="friend",kind="tip",scope="fruit",revision="v1",
                    direction="out",status="active",expires="2030-05-01T00:00:00Z",
                    approved=True,confirmed=True,public_ok=False,**{"from":"pear","to":"kiwi"})
        now = datetime(2030,1,1,tzinfo=timezone.utc)
        tip = sharing["prepare"](rule,"Put items from the same aisle together.",now)
        target = dict(case="private",revision="r2")
        case = dict(target,question="How to display this list?",evidence=["test"],entries=[])
        p = run(None,"choose",order="open_first")["profile"]
        proposal = sharing["receive"](dict(rule,direction="in",target=target),tip,case,now)["proposal"]
        self.assertEqual(proposal["state"],"proposed")
        with self.assertRaises(ValueError):
            run(p,"feedback",**proposal)
        self.assertEqual(run(p,"view",rows=ROWS)["ids"],list("bac"))
        local = run(p,"choose",order="group")["profile"]
        self.assertEqual(run(local,"view",rows=ROWS)["ids"],GROUPED)
        self.assertEqual(run(run(local,"undo")["profile"],"view",rows=ROWS)["ids"],list("bac"))
        self.assertFalse({"profile","owner","mode","order","candidate"} & tip.keys())

    def test_installed_cli_is_local_and_reads_utf8(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "skills"
            subprocess.run([sys.executable,"-IB",str(ROOT / "install.py"), str(dest),"shared-handoff"],
                           check=True, capture_output=True)
            self.assertTrue((dest / "shared-handoff/preferences.md").exists())
            data = dict(owner="本地",context="采购",profile=None,action="view",rows=ROWS)
            cli = [sys.executable,"-IB",str(dest / SCRIPT)]
            result = subprocess.run(cli,input=json.dumps(data,ensure_ascii=False).encode(),
                                    capture_output=True,check=True,cwd=tmp)
            self.assertEqual(json.loads(result.stdout)["ids"], ORIGINAL)
            self.assertEqual(list(Path(tmp).iterdir()),[dest])
            bad = subprocess.run(cli,input=b'{"action":"mode","action":"view"}',cwd=tmp,capture_output=True)
            self.assertNotEqual(bad.returncode,0)
            self.assertFalse(bad.stdout)
