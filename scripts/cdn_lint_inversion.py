#!/usr/bin/env python3
"""Inversion run of ``stapel-cdn-lint`` over the CDN holder libraries.

A rule is accepted when it is red on the code that had the defect and green
on the code that fixed it. This script takes ``git archive`` of each holder's
pre-fix tag and of its fixed tag from the sibling checkouts
(``${SIBLING_ROOT:-..}/stapel-<lib>``), runs the lint over each tree and
compares the findings per rule with the table below. Any difference exits 1.

    python scripts/cdn_lint_inversion.py [--sibling-root DIR] [--json]
    python scripts/cdn_lint_inversion.py --head   # also report origin/main

A holder whose fix is not released yet has ``None`` as its fixed tag: it is
reported as pending, never as a pass. ``--head`` additionally lints each
holder's ``origin/main`` (informational, not asserted).

Old-tag counts of zero are stated, not hidden: a ref held in a field with a
neutral name (moderation's ``evidence``, search's ``card``) is invisible to an
AST rule by construction; ``manage.py cdn_claims_audit`` walks real rows for
that class.

Needs the tags in the local checkouts: ``git -C <lib> fetch --tags origin``.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stapel_tools import cdn_lint  # noqa: E402

#: (library, pre-fix tag, expected findings there, fixed tag or None).
#: The fixed tag must be clean: no CDN finding at any level.
TABLE: list[tuple[str, str, dict[str, int], Optional[str]]] = [
    ("stapel-posts", "v0.2.3", {"CDN001": 2}, "v0.3.0"),
    ("stapel-feed", "v0.1.0", {"CDN001": 1}, "v0.2.0"),
    ("stapel-courses", "v0.1.0", {"CDN001": 1}, "v0.2.0"),
    ("stapel-profiles", "v0.23.4", {"CDN001": 1, "CDN002": 1}, "v0.24.0"),
    ("stapel-cms", "v0.1.0", {"CDN001": 3, "CDN002": 1}, "v0.2.0"),
    ("stapel-listings", "v0.30.3", {"CDN001": 1, "CDN002": 2}, "v0.31.0"),
    ("stapel-chat", "v0.17.0", {"CDN001": 1, "CDN002": 2}, "v0.18.0"),
    ("stapel-orders", "v0.2.2", {"CDN001": 2}, "v0.3.0"),
    ("stapel-reservations", "v0.1.0", {"CDN001": 1}, "v0.2.0"),
    # v0.10.0 claims the evidence but names a proof test that does not exist
    # (CDN004), so the fixed tag is the release whose proof resolves.
    ("stapel-moderation", "v0.9.3", {}, "v0.10.1"),
    ("stapel-categories", "v0.25.3", {"CDN001": 3}, "v0.26.1"),
    ("stapel-search", "v0.18.4", {}, "v0.18.5"),
    ("stapel-mailtrap", "v0.2.1", {"CDN001": 1}, "v0.2.2"),
]


def archive(repo: Path, ref: str, into: Path) -> None:
    proc = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar", ref],
        capture_output=True, check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"git archive {ref} failed in {repo}: {proc.stderr.decode().strip()} "
            f"(fetch the tags: git -C {repo} fetch --tags origin)"
        )
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
        tar.extractall(into, filter="data")


def lint_ref(repo: Path, ref: str) -> dict[str, int]:
    with tempfile.TemporaryDirectory(prefix="cdn-inversion-") as tmp:
        tree = Path(tmp) / repo.name
        tree.mkdir()
        archive(repo, ref, tree)
        return dict(Counter(f.rule for f in cdn_lint.lint_project(tree)))


def run(root: Path, table=TABLE, *, head: bool = False) -> tuple[bool, list[dict]]:
    ok = True
    rows: list[dict] = []
    for lib, old, expected, new in table:
        repo = root / lib
        row: dict = {"library": lib, "old": old, "expected_old": expected, "new": new}
        if not (repo / ".git").exists():
            row["error"] = f"no checkout at {repo}"
            ok = False
            rows.append(row)
            continue
        try:
            row["found_old"] = lint_ref(repo, old)
            row["old_ok"] = row["found_old"] == expected
            if new is not None:
                row["found_new"] = lint_ref(repo, new)
                row["new_ok"] = row["found_new"] == {}
            else:
                row["new_ok"] = None  # pending: the fix is not released
            if head:
                row["found_head"] = lint_ref(repo, "origin/main")
        except RuntimeError as exc:
            row["error"] = str(exc)
        if row.get("error") or not row.get("old_ok") or row.get("new_ok") is False:
            ok = False
        rows.append(row)
    return ok, rows


def _fmt(counts: Optional[dict]) -> str:
    if counts is None:
        return "-"
    return ", ".join(f"{k}x{v}" for k, v in sorted(counts.items())) or "clean"


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    default_root = os.environ.get("SIBLING_ROOT") or str(Path(__file__).resolve().parents[2])
    parser.add_argument("--sibling-root", default=default_root)
    parser.add_argument("--head", action="store_true", help="Also lint origin/main.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    ok, rows = run(Path(args.sibling_root), head=args.head)
    if args.json:
        print(json.dumps({"ok": ok, "rows": rows}, indent=2, sort_keys=True))
        return 0 if ok else 1
    for row in rows:
        if row.get("error"):
            print(f"{row['library']:<22} ERROR {row['error']}")
            continue
        old = f"{row['old']} {_fmt(row['found_old'])}"
        old += "" if row["old_ok"] else f" (expected {_fmt(row['expected_old'])})"
        if row["new"] is None:
            new = "fix pending"
        else:
            new = f"{row['new']} {_fmt(row['found_new'])}"
        line = f"{row['library']:<22} {old:<40} {new}"
        if "found_head" in row:
            line += f"   main: {_fmt(row['found_head'])}"
        print(line)
    print("cdn-lint inversion: " + ("green" if ok else "RED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
