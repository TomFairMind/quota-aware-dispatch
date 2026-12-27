#!/usr/bin/env python3
"""Combine the three sibling skills locally. No model calls or writes."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ["codex", "claude", "gemini"]


def load_skill(name, script):
    return run_path(str(ROOT / name / "scripts" / (script + ".py")))


def prepare(case, snapshot, required, at=None):
    handoff = load_skill("shared-handoff", "handoff")["handoff"]
    dispatch = load_skill("quota-aware-dispatch", "dispatch")
    review = load_skill("independent-review", "review")["review"]
    packet = handoff("blind", case)
    request = dict(case=case["case"], revision=case["revision"], required=required,
                   receipts=[], decisions=[])
    review(request)
    jobs = snapshot["jobs"]
    targets = [job for job in jobs if job["id"] == "review"]
    if len(targets) != 1:
        raise ValueError("expected exactly one review job")
    job = targets[0]
    names = {name: "review/" + name for name in required}
    split = [{**job, "id": key, "costs": {name: job["costs"].get(name)}}
             for name, key in names.items()]
    i = jobs.index(job)
    now = dispatch["instant"](at) if at else datetime.now(timezone.utc)
    plan = dispatch["plan"]({**snapshot, "jobs": jobs[:i] + split + jobs[i + 1:]}, now)
    assigned = {row["job"] for row in plan["assignments"]}
    waiting = [r for r in required if names[r] not in assigned]
    if waiting and len(waiting) < len(required):
        # No reviewer starts on hold. Replan unrelated work without phantom reservations.
        reasons = {x["job"]: x["reason"] for x in plan["held"]}
        plan = dispatch["plan"]({**snapshot, "jobs": jobs[:i] + jobs[i + 1:]}, now)
        for key in names.values():
            plan["held"].append({"job": key, "reason": reasons.get(key, "review group on hold")})
    return dict(status="hold" if waiting else "ready", waiting=waiting,
                plan=plan, packet=None if waiting else packet, request=request)


def finish(case, request, required):
    handoff = load_skill("shared-handoff", "handoff")["handoff"]
    review = load_skill("independent-review", "review")["review"]
    handoff("blind", case)
    result = review(request)
    if any(case[k] != request[k] for k in ("case", "revision")):
        raise ValueError("case or revision mismatch")
    if request["required"] != required:
        raise ValueError("reviewer roster differs from the agreed roster")
    proposed = None
    if result["status"] == "reviewed":
        outcomes = [f"{issue['id']} {issue['status']} ({issue['basis']})"
                    for issue in result["issues"]]
        entry = dict(id=f"review-{len(case['entries']) + 1}", revision=case["revision"],
                     state="proposed", text=" | ".join(outcomes) or "No issues reported.",
                     source=f"Review {case['case']} at {case['revision']} by {', '.join(required)}")
        # A replay of the same proposal must not append another copy.
        if any(all(item.get(k) == entry[k] for k in ("revision", "state", "text", "source"))
               for item in case["entries"]):
            return {"review": result, "proposal": None}
        used = {item["id"] for item in case["entries"]}
        while entry["id"] in used:
            entry["id"] += "-next"
        proposed = handoff("record", case, entry)["entries"][-1]
    return {"review": result, "proposal": proposed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "finish"])
    parser.add_argument("case")
    parser.add_argument("input", help="quota snapshot for plan, review request for finish")
    parser.add_argument("--required", nargs="+", default=DEFAULT)
    parser.add_argument("--at", help="plan only, fixed time for examples")
    args = parser.parse_args()
    if args.action == "finish" and args.at is not None:
        parser.error("--at applies to plan only")
    if args.case == args.input == "-":
        parser.error("only one input may use stdin")
    try:
        read = load_skill("shared-handoff", "handoff")["read_json"]
        case, data = read(args.case), read(args.input)
        if args.action == "plan":
            result = prepare(case, data, args.required, args.at)
        else:
            result = finish(case, data, args.required)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except OSError:
        parser.error("check input files and sibling skill installation")
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "invalid input structure")


if __name__ == "__main__":
    main()
