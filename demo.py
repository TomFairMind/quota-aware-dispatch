"""Replay a synthetic three-agent review, entirely in memory. No calls or writes."""
from copy import deepcopy
import json
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parent
SKILLS = globals().get("SKILLS", ROOT / "skills")
AT = "2030-05-01T12:00:00Z"
ROSTER = ["codex", "claude", "gemini"]
team = run_path(str(SKILLS / "independent-review/scripts/team.py"))
handoff = run_path(str(SKILLS / "shared-handoff/scripts/handoff.py"))["handoff"]


def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


def replay():
    case, snapshot, replies = map(example, ("handoff", "team", "review"))
    # Change one reading while keeping weekly capacity and all costs fixed.
    low = deepcopy(snapshot)
    low["pools"]["agy-session"]["remaining_pct"] = 1
    blocked = team["prepare"](case, low, ROSTER, AT)
    ready = team["prepare"](case, snapshot, ROSTER, AT)
    if blocked["status"] != "hold" or blocked["packet"] is not None or ready["status"] != "ready":
        raise ValueError("unexpected plans, check the sample inputs")
    packet = ready["packet"]
    if packet != handoff("blind", case) or set(packet) != {"case", "revision", "question", "evidence"}:
        raise ValueError("unexpected blind packet")

    # Start with the planner's empty request. Use only fixture receipts for this case.
    request = ready["request"]
    if any(request[k] != replies[k] for k in ("case", "revision", "required")):
        raise ValueError("review fixture belongs to a different request")
    request["receipts"] = replies["receipts"][:2]
    partial = team["finish"](case, request, ROSTER)
    request["receipts"] = replies["receipts"]
    pending = team["finish"](case, request, ROSTER)
    # In real work the writer must check the original evidence before this step.
    request["decisions"] = replies["decisions"]
    complete = team["finish"](case, request, ROSTER)
    updated = handoff("record", case, complete["proposal"])
    repeat = team["finish"](updated, request, ROSTER)
    return blocked, ready, partial, pending, complete, updated, repeat


def resume_demo(ready):
    """Play three outcomes from the same saved plan with fictional receipts."""
    case, snapshot, replies = map(example, ("handoff", "team", "review"))
    saved = deepcopy(ready)
    saved["request"]["receipts"] = replies["receipts"][:2]
    unknown = team["prepare"](case, snapshot, ROSTER, AT, saved)
    unstarted = team["prepare"](case, snapshot, ROSTER, AT, saved, ["gemini"])
    saved["request"]["receipts"] = replies["receipts"]
    collected = team["prepare"](case, snapshot, ROSTER, AT, saved)
    return unknown, unstarted, collected


def main():
    blocked, ready, partial, pending, checked, updated, repeat = replay()
    issue, = checked["review"]["issues"]
    old, = handoff("resume", updated)["entries"]
    print("Offline replay | Synthetic quota snapshots and fictional reviews | No model calls")
    print("1. HOLD    Waiting for", *blocked["waiting"], "| review jobs assigned:",
          len(blocked["plan"]["assignments"]))
    for name, plan in (("Hold", blocked), ("Ready", ready)):
        pool = plan["plan"]["pools"]["codex-week"]
        print(f"   {name:5}   Codex weekly points left in this planning interval: {pool['unassigned_pct']:.2f}")
    print("2. READY   Same evidence, no previous decisions:", ", ".join(ready["packet"]))
    for label, result in zip(("Start unknown", "Confirmed never started", "Reply arrived"),
                             resume_demo(ready)):
        print(f"\n   {label}")
        print(team["brief"](result))
    print()
    print("3. CHECK   Missing:", *partial["review"]["missing"], "| after all replies:",
          pending["review"]["status"])
    print("   Flagged by", issue["claims"][0]["reviewer"], "|", issue["basis"])
    print("4. HANDOFF", checked["proposal"]["state"], "| earlier decision stale:", old["stale"],
          "| second proposal on replay:", repeat["proposal"] is not None)


if __name__ == "__main__":
    main()
