"""Summarize independent reviews and a coordinator's evidence checks offline."""

import argparse
import json
from pathlib import Path
import sys


def check_record(record, fields, arrays=()):
    if not isinstance(record, dict) or set(record) != set(fields.split()):
        raise ValueError(f"expected fields: {fields}")
    for key, value in record.items():
        if key in arrays:
            if not isinstance(value, list):
                raise ValueError(f"{key} must be an array")
        elif not isinstance(value, str) or not value.strip() or value != value.strip():
            raise ValueError(f"{key} must be nonempty, trimmed text")


def review(data):
    """Collect every claim before applying the single writer's decisions."""
    check_record(data, "case revision required receipts decisions",
                 ("required", "receipts", "decisions"))
    required = data["required"]
    if not required or any(not isinstance(r, str) or not r or r != r.strip()
                           for r in required):
        raise ValueError("required must list at least one reviewer using trimmed names")
    if len(set(required)) != len(required):
        raise ValueError("duplicate required reviewer")

    reviewers = {}
    issues = {}
    for receipt in data["receipts"]:
        check_record(receipt, "case revision reviewer state evidence findings", ("findings",))
        if any(receipt[k] != data[k] for k in ("case", "revision")):
            raise ValueError("receipt case or revision mismatch")
        name = receipt["reviewer"]
        if name not in required or name in reviewers:
            raise ValueError("unexpected or duplicate reviewer")
        if receipt["state"] != "returned":
            raise ValueError("only returned receipts are accepted")
        reviewers[name] = receipt["evidence"]

        seen = set()
        for finding in receipt["findings"]:
            check_record(finding, "id severity claim source")
            key = finding["id"]
            if key in seen:
                raise ValueError("duplicate finding ID in one receipt")
            seen.add(key)
            if finding["severity"] not in ("low", "medium", "high", "critical"):
                raise ValueError("invalid severity")
            issue = issues.setdefault(key, {
                "id": key, "claims": [], "status": "unresolved", "basis": None,
            })
            issue["claims"].append({
                "reviewer": name, "evidence": reviewers[name],
                "severity": finding["severity"], "claim": finding["claim"],
                "source": finding["source"],
            })

    for decision in data["decisions"]:
        check_record(decision, "id status basis")
        key = decision["id"]
        if key not in issues or issues[key]["basis"] is not None:
            raise ValueError("unknown or duplicate decision ID")
        if decision["status"] not in ("confirmed", "rejected", "unresolved"):
            raise ValueError("invalid decision status")
        issues[key].update(decision)

    missing = [r for r in required if r not in reviewers]
    status = "reviewed"
    if missing:
        status = "incomplete"
    elif any(item["status"] == "unresolved" for item in issues.values()):
        status = "needs_verification"
    return {
        "case": data["case"], "revision": data["revision"],
        "status": status, "missing": missing,
        "reviewers": [{"reviewer": r, "evidence": reviewers[r]}
                      for r in required if r in reviewers],
        "issues": list(issues.values()),
    }


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UTF-8 JSON file or - for stdin")
    args = parser.parse_args()
    try:
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        result = review(json.loads(raw, object_pairs_hook=unique_object))
    except OSError:
        parser.error("cannot read input")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
