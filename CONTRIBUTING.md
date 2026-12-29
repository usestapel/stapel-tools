# Contributing to stapel-tools

Part of the [Stapel framework](https://github.com/usestapel) — composable
Django apps for monolith-or-microservices deployments.

## Dev setup

```bash
git clone https://github.com/usestapel/stapel-tools.git && cd stapel-tools
python -m venv .venv && source .venv/bin/activate
pip install -e ".[all]" || pip install -e .
pip install pytest pytest-django ruff
./setup-hooks.sh   # enables the git hooks — do this in every clone
```

`./setup-hooks.sh` (equivalently `stapel-hooks install`) points
`core.hooksPath` at `.githooks/`. That setting is **per clone and not
versioned**, so a fresh clone has no hooks until someone runs it, and an
inactive hook looks exactly like a passing one. `make check` runs
`stapel-hooks doctor`, which fails when the hooks are not active or when
`.githooks/pre-push` is older than the template this repo ships.

The pre-push hook refuses to push a BRANCH that does not contain
`origin/main`: merge `origin/main` into your branch, resolve the conflicts
and push again. Rebasing a published branch is not the fix, and
`--no-verify` is not acceptable.

## Running tests

The packages use a flat layout (`package-dir = {{"stapel_tools": "."}}`), so the
repo root shadows the installed package under pytest. Run tests the way CI
does:

```bash
pip install .            # not -e: install a snapshot
mv __init__.py __init__.py.hidden
pytest tests/
mv __init__.py.hidden __init__.py
```

## Lint

```bash
ruff check . --select E,F,W --ignore E501
```

The pre-push hook runs the same command; CI rejects anything it flags.

## Scaffold output is golden

`make golden` regenerates every frontend of a matrix of compositions
(`scripts/golden_scaffold.py`) and compares it file by file with
`tests/golden/*.json`. A change that is meant to move generated output (a
template edit, a pair pin) runs `make golden-update` in the same commit and
reads the printed diff: it names every file that moved. A refactor moves
nothing.

The brick registry is split: neutral nav entries and embeds in
`stapel_tools/composition/bricks.py`, React delivery facts in
`stapel_tools/composition/react/bindings.py`; `FRONTEND_REACT_LIBS` is a view
over both. After editing either, `make registry-export` rewrites
`stapel_tools/data/composition-registry.json` and the route-plan fixtures
(`make registry-export-check` and the suite fail when they are stale).

## Design rules (the short version)

- **No new hardcoded behavior.** Anything a host project might want to
  change goes through the package's settings namespace
  (`STAPEL_<PACKAGE>` dict; see `conf.py`) — with a dotted-path
  `import_string` escape hatch for swappable classes.
- **Modules never import each other.** Cross-module communication uses
  `stapel_core.comm`: Actions (`emit`/`@on_action`, transactional outbox),
  Functions (`call`/`@function`), Tasks for long-running work.
- **Every event/function has a JSON Schema** in `schemas/` — CI validates
  payloads against them.
- **Raise the floor, don't guard the ceiling**: security checks fail
  closed; user-supplied redirect targets are allowlisted; money paths are
  idempotent.

## Commit style

Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`); one logical
change per commit; add a CHANGELOG entry under **Unreleased**.

## Cutting a release

1. On `main`: version in `pyproject.toml`, a `## [X.Y.Z]` CHANGELOG section,
   registry pins current (`make pins-check`); commit, push, wait for CI green.
2. `make release-check` — run it bare, never through a pipe; it runs
   `release-check.sh`, `scripts/check_release_version.py` (clean tree,
   HEAD = `origin/main`, `vX.Y.Z` unused, CHANGELOG section), the strict pin
   gate, `make index-check` (needs npm), `make frontend-gate` (needs pnpm:
   generated front ends install from npm, lint, build and test; exit 2 means the
   registry was not reached), `scripts/export_gdpr_owners.py --check` (the shipped
   GDPR owner list equals the pins) and `make check`, and exits non-zero on the
   first red gate.
3. `git tag -a vX.Y.Z -m "…" && git push origin vX.Y.Z` (annotated, by name).
4. Wait for the Publish run. Its pin step refuses only a pin that is not on
   PyPI or not a final release inside its range; a newer upstream that
   appeared after the tag is a warning plus a follow-up issue — move the pin
   in the next release.
5. Verify on the index: `pip index versions stapel-tools --no-cache-dir` and
   `https://pypi.org/pypi/stapel-tools/json`. A failed publish is never fixed
   by moving the tag: bump the patch.

## Coverage policy (CI)

Two Codecov statuses with different semantics (see `codecov.yml`):

- **`codecov/project` — ratchet.** Total coverage must not drop by more
  than 0.5% — the "quality ratchets never silently regress" invariant.
- **`codecov/patch` — floor (80%).** New code needs tests, but a diff is
  measured against a fixed floor, not against the project average.
  Migrations/tests/scaffolding are excluded from coverage.

If a legitimately hard-to-test diff trips the floor, split the testable
part or justify in the PR — do not lower the floor in `codecov.yml`.
