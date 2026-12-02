#!/usr/bin/env python3
"""Validate every SKILL.md in the selcy skills tree.

Runs the official validator (skills_ref.validate) against each skill directory
and prints one line per skill. Exits non-zero if any skill fails.

Usage:
    python tools/validate_skills.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import skills_ref

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "skills"


def main() -> int:
    skill_dirs = sorted(
        d for d in SKILLS_ROOT.glob("*/*/") if (d / "SKILL.md").is_file()
    )
    if not skill_dirs:
        print(f"ERROR: no SKILL.md found under {SKILLS_ROOT}", file=sys.stderr)
        return 2

    failures = 0
    print(f"Validating {len(skill_dirs)} skills under {SKILLS_ROOT}")
    for skill_dir in skill_dirs:
        rel = skill_dir.relative_to(SKILLS_ROOT).as_posix()
        try:
            errors = skills_ref.validate(skill_dir)
        except Exception as exc:  # parse crash is a failure too
            print(f"FAIL  {rel}  ({type(exc).__name__}: {exc})")
            failures += 1
            continue
        if errors:
            for err in errors:
                print(f"FAIL  {rel}  {err}")
            failures += 1
        else:
            print(f"PASS  {rel}")

    print()
    if failures:
        print(f"{failures} skill(s) FAILED validation")
        return 1
    print(f"All {len(skill_dirs)} skills PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
