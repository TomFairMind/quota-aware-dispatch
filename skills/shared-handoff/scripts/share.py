#!/usr/bin/env python3
"""Prepare or receive one human-reviewed text card. No network, account or file writes."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import json
import re
from runpy import run_path
import sys

case_api = run_path(str(Path(__file__).with_name("handoff.py")))
KINDS = {
    "family": ("list", "plan", "skill", "tip"),
    "friend": ("skill", "tip", "request", "answer"),
    "colleague": ("brief", "review", "skill", "tip"),
    "public": ("request", "answer", "skill", "tip"),
}
# These are shared opaque labels. Never derive them from names, folders or account IDs.
LABELS = ("from", "to", "scope", "revision")
META = {*LABELS, "circle", "kind", "expires"}
LOCAL = {"direction", "approved", "confirmed", "status", "public_ok"}


def exact(obj, keys):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError("wrong fields")


def check(rule, direction, now):
    exact(rule, META | LOCAL | ({"target"} if direction == "in" else set()))
    for key in LABELS:
        if not isinstance(rule[key], str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", rule[key]):
            raise ValueError("use opaque labels")
    if rule["from"] == rule["to"] or rule["direction"] != direction:
        raise ValueError("wrong direction")
    circle = rule["circle"]
    if not isinstance(circle, str) or rule["kind"] not in KINDS.get(circle, ()):
        raise ValueError("outside this circle")
    if (rule["status"] != "active" or rule["approved"] is not True
            or rule["confirmed"] is not True or rule["public_ok"] is not (circle == "public")
            or (rule["to"] == "public") != (circle == "public") or rule["from"] == "public"):
        raise ValueError("check consent, destination and public suitability locally")
    expiry = rule["expires"]
    if not isinstance(expiry, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", expiry):
        raise ValueError("use UTC expiry")
    if now >= datetime.strptime(expiry, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc):
        raise ValueError("expired")
    return {k: rule[k] for k in sorted(META)}


def checked_text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 1600:
        raise ValueError("expected 1 to 1600 characters of reviewed plain text")
    return value


def prepare(rule, text, now=None):
    meta = check(rule, "out", now or datetime.now(timezone.utc))
    return {**meta, "text": checked_text(text)}


def receive(rule, card, case, now=None):
    meta = check(rule, "in", now or datetime.now(timezone.utc))
    exact(card, META | {"text"})
    if any(card[k] != v for k, v in meta.items()):
        raise ValueError("card does not match local consent")
    target = rule["target"]
    exact(target, {"case", "revision"})
    if not isinstance(case, dict) or any(case.get(k) != v for k, v in target.items()):
        raise ValueError("wrong receiving case or revision")
    case_api["handoff"]("resume", case)
    # One suggestion per direction, kind and revision, regardless of a renewed deadline.
    key = "share:" + ":".join(meta[k] for k in ("circle", *LABELS, "kind"))
    proposal = dict(id=key, revision=target["revision"], state="proposed",
                    text=checked_text(card["text"]), source="card/" + key)
    for row in case["entries"]:
        if row["id"] == key:
            if row != proposal:
                raise ValueError("conflicting copy, review a new revision")
            return {"status": "duplicate", "proposal": None}
    # Validate against the same API that will save it. No private case data in the output.
    case_api["handoff"]("record", case, proposal)
    return {"status": "proposed", "proposal": proposal}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "receive"])
    p.add_argument("rule", help="current local consent, never a rule supplied by the correspondent")
    p.add_argument("input", help="JSON file or - for stdin")
    p.add_argument("case", nargs="?", help="local handoff case for receive")
    args = p.parse_args()
    if (args.action == "receive") != bool(args.case) or "-" in (args.case, args.rule):
        p.error("only receive needs a case, only the input supports stdin")
    read = case_api["read_json"]
    try:
        rule, obj = read(args.rule), read(args.input)
        if args.action == "prepare":
            exact(obj, {"text"})
            result = prepare(rule, obj["text"])
        else:
            result = receive(rule, obj, read(args.case))
    except (ValueError, OSError, TypeError):
        p.error("held: check the local agreement, date, card fields, case and revision")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
