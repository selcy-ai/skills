#!/usr/bin/env python3
"""Check cross-references between selcy skills.

Scans every .md under skills/ for skill invocations — the /selcy-* slash form
and the @selcy-* at-sign form — and compares them against the skills that
actually exist. Reports:
  - invocations of a selcy-* name that is not a skill (broken ref)
  - skills that are never invoked by any other skill (orphan, warning)

A bare URL path such as github.com/selcy-ai/skills is not an invocation, so
it is excluded: the name must be introduced by / or @ and be followed by a
word boundary.

Exits non-zero on broken refs only; orphans are warnings.

Usage:
    python tools/check_refs.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "skills"

# "/selcy-foo" or "@selcy-foo", ending at a word boundary. Excludes bare URL
# paths by requiring the / or @ to not itself be preceded by a letter or digit
# — in "github.com/selcy-ai/skills" the "/" follows "m", while an invocation's
# delimiter follows a space, a backtick, an opening bracket, or a line start.
REF_RE = re.compile(
    r"(?<![A-Za-z0-9])[/@](selcy-[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9])?)\b"
)


def main() -> int:
    skill_dirs = sorted(
        d for d in SKILLS_ROOT.glob("*/*/") if (d / "SKILL.md").is_file()
    )
    known = {d.name for d in skill_dirs}
    if not known:
        print(f"ERROR: no skills found under {SKILLS_ROOT}", file=sys.stderr)
        return 2

    md_files = sorted(SKILLS_ROOT.glob("**/*.md"))
    # name -> list of (file, line_no, line)
    ref_sites: dict[str, list[tuple[Path, int, str]]] = {}
    for md in md_files:
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for name in REF_RE.findall(line):
                ref_sites.setdefault(name, []).append((md, lineno, line.strip()))

    broken = 0
    print(f"Checking {len(md_files)} markdown files against {len(known)} skills")
    print()
    print("== References to non-existent skills ==")
    for name in sorted(ref_sites):
        if name not in known:
            broken += 1
            for md, lineno, line in ref_sites[name]:
                show = line if len(line) <= 100 else line[:97] + "..."
                print(f"  /{name}  {md.relative_to(REPO_ROOT).as_posix()}:{lineno}")
                print(f"      {show}")

    print()
    print("== Orphan skills (never invoked by another skill) ==")
    for name in sorted(known):
        # a skill invoking itself does not count as being invoked
        external = [
            site
            for site in ref_sites.get(name, [])
            if site[0].parent.name != name
        ]
        if not external:
            print(f"  ORPHAN  {name}  (no other skill invokes /{name} or @{name})")

    print()
    if broken:
        print(f"{broken} broken reference(s)")
        return 1
    print("No broken references")
    return 0


if __name__ == "__main__":
    sys.exit(main())
