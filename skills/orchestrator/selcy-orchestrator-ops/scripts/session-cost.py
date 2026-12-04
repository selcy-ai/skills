#!/usr/bin/env python3
"""Attribute an opencode project's spend by loop stage.

Read-only query over the opencode session database. Use it before proposing
any structural change to a running loop (drop a stage, defer review to the
end, merge sessions): intuition about which stage is expensive is reliably
wrong, because every stage feels slow while it is the only thing watched.

Usage:
    session-cost.py [project-dir]      # all projects when omitted
    session-cost.py [project-dir] --feature [NN]   # group by feature, not stage

Output: per project, session counts and token totals by stage class, plus the
two violations the aggregate hides — one feature costing several build
sessions, and one feature costing several review rounds.

`--feature` switches the grouping key from stage to feature: one row per
feature (build + review + test + verify, total), optionally restricted to one
feature, e.g. `--feature 04`. The feature key is parsed from the session
title, which is the same title the orchestrator passes to `opencode run
--title` and the card records as its session id (orchestrator B1a/B3a/B3c) —
so no second database is read and no new contract is introduced. Sessions
whose title carries no feature number are reported as `unattributed` rather
than dropped, so a title-convention drift shows up as a line instead of a
silently smaller total.

Schema (opencode >= schema with session_v2):
    session_v2: title, directory (the project path), tokens_input,
                tokens_output, tokens_reasoning, tokens_cache_read
    project:    name is NOT reliably populated — group on session_v2.directory
                instead of joining to project.name.
"""

import os
import re
import sqlite3
import sys
from collections import defaultdict

DB = os.path.expanduser("~/.local/share/opencode/opencode.db")


def classify(title):
    t = (title or "").strip().lower()
    if not t:
        return "untitled"
    if "review" in t:
        return "review"
    if t.endswith("-test") or re.search(r"(^|\s|-)test(\s|-|$)", t):
        return "test"
    if (
        t.startswith(("feat-", "ui-change", "cp", "cp-"))
        or "implement" in t
        or "build" in t
    ):
        return "build"
    if any(k in t for k in ("probe", "smoke", "greeting", "say ok", "quick")):
        return "probe"
    return "other"


# -r2, -v4, -build3, -review-r2, -test-r1 — the sibling-session suffixes a
# feature accumulates when the one-build-session rule keeps breaking.
SIBLING = re.compile(r"(-r\d+)?(-v\d+)?(-build\d+)?(-review(-r\d+)?)?(-test(-r\d+)?)?$")


def base_name(title):
    return SIBLING.sub("", (title or "").strip().lower()).rstrip("-")


# feat-04-auth, feat-w2-rev-04, ui-change-07, cp04-rev, 04-test — the feature
# number the orchestrator puts in every title it creates (B1a/B3a/B3c). The
# card records that title as its session id, so this is the per-feature key
# the loop already holds, not a new contract.
NUM = re.compile(r"\d+")


def feature_key(title):
    """Read the feature number out of a session title, or None.

    Sibling suffixes are stripped first so `feat-04-auth-r2` resolves to 04,
    and the **last** number wins: `feat-w2-rev-04` is wave 2's review of
    feature 04 (orchestrator B3a), so the wave number must not win over the
    feature. Titles with no number anywhere are unattributed — reported, not
    dropped, because a missing number is a title-convention drift the engineer
    should see rather than a total that silently shrinks.
    """
    t = SIBLING.sub("", (title or "").strip().lower())
    nums = NUM.findall(t)
    if not nums:
        return None
    n = int(nums[-1])
    return f"{n:02d}" if n < 100 else None


def main():
    if not os.path.exists(DB):
        sys.exit(f"no opencode database at {DB}")
    args = [a for a in sys.argv[1:] if a != "--feature"]
    by_feature = "--feature" in sys.argv[1:]
    want_feat = None
    want = None
    for a in args:
        if a.isdigit():
            want_feat = f"{int(a):02d}"
        elif not a.startswith("-"):
            want = a

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        # The session schema carries a version number in its table name
        # (session_v2 at time of writing) and is mid-migration across
        # opencode releases. Querying session_v2 blindly fails with a
        # table-not-found error on any older or newer schema, which reads
        # as "no data" instead of "unrecognized schema" — so probe the
        # shape first and name what we found instead of guessing at it.
        tables = {
            row[0]
            for row in con.execute(
                "select name from sqlite_master where type='table'"
            ).fetchall()
        }
        SESSION_TABLE = "session_v2"
        if SESSION_TABLE not in tables:
            known = ", ".join(sorted(tables)) or "(no tables)"
            sys.exit(
                f"unrecognized session schema in {DB}: no {SESSION_TABLE} table "
                f"(found {known}). The session schema carries a version number "
                "and this script was written against session_v2; the table has "
                "moved on, so the grouping keys below cannot be derived from "
                "column names alone. Update the query to the current schema "
                "before trusting any spend attribution — a silent read of the "
                "wrong table shape would attribute cost to stages that do not "
                "exist."
            )
        # Column presence is the second half of the guard: a table named
        # session_v2 that lacks a column the grouping reads is a schema
        # this script does not recognize either.
        cols = {row[1] for row in con.execute("pragma table_info(session_v2)")}
        missing = {
            "title", "directory", "tokens_input", "tokens_output",
            "tokens_reasoning", "tokens_cache_read",
        } - cols
        if missing:
            sys.exit(
                f"unrecognized session schema in {DB}: session_v2 is missing "
                f"column(s) {', '.join(sorted(missing))}. The query and the "
                "stage grouping below read those columns, so the totals would "
                "silently undercount or misattribute. Update the script to the "
                "current schema before trusting any spend attribution."
            )
        rows = con.execute(
            """
            select coalesce(directory, path), title,
                   tokens_input, tokens_output, tokens_reasoning,
                   tokens_cache_read
            from session_v2
            """
        ).fetchall()
    finally:
        con.close()

    # inner value: [n, ti, to, tr, tc, tot] keyed by stage class (default) or
    # by feature number (--feature, with a nested per-stage breakdown).
    per_proj = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, 0, 0, 0]))
    per_feat_stage = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, 0, 0, 0]))
    for directory, title, ti, to, tr, tc in rows:
        if want and not (directory or "").startswith(want):
            continue
        k = classify(title)
        a = per_proj[directory or "?"][k]
        a[0] += 1
        a[1] += ti or 0
        a[2] += to or 0
        a[3] += tr or 0
        a[4] += tc or 0
        a[5] += (ti or 0) + (to or 0)
        if by_feature:
            f = feature_key(title) or "unattributed"
            if want_feat and f != want_feat:
                continue
            b = per_feat_stage[directory or "?"][(f, k)]
            b[0] += 1
            b[1] += ti or 0
            b[2] += to or 0
            b[3] += tr or 0
            b[4] += tc or 0
            b[5] += (ti or 0) + (to or 0)

    if not per_proj:
        sys.exit(f"no sessions under {want}")
    if by_feature and not per_feat_stage:
        sys.exit(f"no sessions for feature {want_feat} under {want}")

    def fmt(x):
        return f"{x / 1e6:.1f}M" if x >= 1e6 else f"{x / 1e3:.0f}K"

    if by_feature:
        for directory in sorted(per_feat_stage, key=lambda d: -sum(v[5] for v in per_feat_stage[d].values())):
            stages = per_feat_stage[directory]
            feats = defaultdict(lambda: [0, 0, 0, 0, 0, 0])
            for (f, k), v in stages.items():
                for i in range(6):
                    feats[f][i] += v[i]
            total = sum(v[5] for v in feats.values())
            print(f"\n=== {directory}  ({sum(v[0] for v in feats.values())} sessions, {fmt(total)} in+out, per feature)")
            for f in sorted(feats, key=lambda f: -feats[f][5]):
                n, ti, to, tr, tc, tot = feats[f]
                label = f"feature {f}" if f != "unattributed" else "unattributed (no feature number in title)"
                print(f"  {label}: n={n:3d}  in={fmt(ti):>7s} out={fmt(to):>6s} reasoning={fmt(tr):>6s} cache={fmt(tc):>7s}  ({tot / (total or 1) * 100:3.0f}% of in+out)")
                for (f2, k), v in sorted(stages.items()):
                    if f2 != f or v[5] == 0:
                        continue
                    print(f"      {k:9s} n={v[0]:3d}  in={fmt(v[1]):>7s} out={fmt(v[2]):>6s}")
        return

    for directory in sorted(per_proj, key=lambda d: -sum(v[5] for v in per_proj[d].values())):
        classes = per_proj[directory]
        total = sum(v[5] for v in classes.values())
        print(f"\n=== {directory}  ({sum(v[0] for v in classes.values())} sessions, {fmt(total)} in+out)")
        for k in sorted(classes, key=lambda k: -classes[k][5]):
            n, ti, to, tr, tc, tot = classes[k]
            print(f"  {k:9s} n={n:3d}  in={fmt(ti):>7s} out={fmt(to):>6s} reasoning={fmt(tr):>6s} cache={fmt(tc):>7s}  ({tot / (total or 1) * 100:3.0f}% of in+out)")

        # Sibling detection: a feature with several build or review sessions
        # is the one-build-session-per-feature rule breaking.
        titles_by_class = defaultdict(list)
        for directory2, title, *_ in rows:
            if (directory2 or "?") != directory:
                continue
            titles_by_class[classify(title)].append((title or "").strip())
        counts = defaultdict(lambda: defaultdict(int))
        for k, titles in titles_by_class.items():
            for t in titles:
                counts[k][base_name(t)] += 1
        for k in ("build", "review"):
            dupes = {b: c for b, c in counts.get(k, {}).items() if c > 1}
            if dupes:
                worst = sorted(dupes.items(), key=lambda kv: -kv[1])[:5]
                named = ", ".join(f"{b} x{c}" for b, c in worst)
                print(f"  !! repeated {k} sessions for one feature: {named}")


if __name__ == "__main__":
    main()
