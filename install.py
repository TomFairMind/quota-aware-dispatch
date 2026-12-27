#!/usr/bin/env python3
"""Copy selected skill files into an explicit skills directory."""
import argparse
from pathlib import Path
import shutil

FILES = {
    "quota-aware-dispatch": ["references/inputs.md", "scripts/dispatch.py", "scripts/normalize.py"],
    "independent-review": ["scripts/review.py", "scripts/team.py"],
    "shared-handoff": ["scripts/handoff.py"],
}


def install(dest, names):
    src = Path(__file__).resolve().parent / "skills"
    pending = []
    for name in dict.fromkeys(names or FILES):
        if name not in FILES:
            raise ValueError("unknown skill " + name)
        target = dest / name
        files = ["SKILL.md", "agents/openai.yaml", *FILES[name]]
        if target.exists() or target.is_symlink():
            if all((target / f).is_file() and (target / f).read_bytes() ==
                   (src / name / f).read_bytes() for f in files):
                continue
            raise ValueError(f"{name} exists with different files, choose a new directory")
        pending.append((name, files))
    for name, files in pending:
        target = dest / name
        target.mkdir(parents=True)
        for file in files:
            (target / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / name / file, target / file)
    return [name for name, _ in pending]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("skills", nargs="*", help="omit for all, or select from " + ", ".join(FILES))
    args = parser.parse_args()
    try:
        copied = install(args.destination, args.skills)
        print("Installed " + ", ".join(copied) if copied else "Already installed")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
