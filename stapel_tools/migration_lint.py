"""
stapel-migration-lint — expand/contract gate for Django migrations
(docs/release-management.md §3.2, R-1).

Analyzes Django migration FILES statically (AST) across a project tree, a
single app, or a stapel-* module repo. Two consumers, one mechanism:

* **customer-project gate** — runs at cut-release on the project checkout
  (and feeds the `migration_lint` gate of ``release.json``, see
  ``stapel_tools.release``);
* **stapel-* module CI** — the same discipline on our own migrations, which
  reach customers through module bumps.

Why AST and not import-and-inspect
----------------------------------
Importing migrations sees the *real* operations list, but requires configured
Django settings, every INSTALLED_APP importable, and — fatally for the
``--base-sha`` check and for module CI — a runnable project at an arbitrary
git sha. A stapel-* module repo is not a runnable project, and a customer
checkout at cut time must be lintable without booting Django. Migration files
are declarative by convention (a static ``operations = [...]`` list written
by ``makemigrations``), so AST sees everything that matters; the rare
dynamically-built operations list is reported as a WARNING (MIG101) instead
of being silently half-analyzed.

Rules
-----
MIG001  destructive operation (RemoveField, DeleteModel, RenameField,
        RenameModel, AlterField that narrows: null→NOT NULL or max_length
        shrink) in a migration carrying neither phase marker → ERROR.
        Two markers license a destructive operation, and they mean
        different things — see "Choosing a phase marker" below.
MIG002  with ``--base-sha <sha of the previous release>``: a destructive
        operation in a migration file that did NOT exist at the base sha,
        whose target (removed field / deleted or renamed model / renamed
        field's old name) is still referenced by the app's non-migration
        sources at that sha → ERROR, marker or not. Grep-level word-boundary
        check via ``git show`` — a common-word field name ("name") can
        false-positive against sibling models in the same app; that is the
        deliberate price of a dependency-free check. Narrowing AlterField
        is exempt (the field legitimately still exists at N-1).
MIG003  RunPython/RunSQL without a reverse (``reverse_code``/``reverse_sql``)
        in a migration without the ``# stapel: irreversible`` marker → ERROR.
        The marker lowers the app's ``reversible_floor`` to that migration
        (recorded in release.json; rollback tooling refuses to cross it).
MIG004  a NOT NULL column the database cannot fill → ERROR. Two shapes:

        * AddField NOT NULL (no ``null=True``) without ``db_default`` on a
          model that already exists. A Python-level ``default=`` does NOT
          pass: Django uses it to backfill the existing rows and then drops
          it from the column, so the previous release's code — which does
          not know the column — INSERTs without it during the migrate→swap
          window (and after any rollback) and gets NotNullViolation. Only
          ``db_default`` (Django ≥ 5.0) or ``null=True`` keeps N-1 writes
          working.
        * AlterField null → NOT NULL with no ``default``/``db_default`` and
          no data-carrying RunPython before it in the same ``operations``
          list: any existing NULL row aborts the migration. (Whether N-1
          code still WRITES NULL is MIG001's question — a tightening is a
          narrowing and needs a phase marker regardless.)

        A published AddField is fixed forward, not edited: a later
        AlterField of the same field that adds ``db_default`` (or
        ``null=True``) clears the AddField's finding.

        History is not reported, and no git is consulted to tell history
        apart. Two sources say what counts as history: the published fleet
        migrations listed in ``stapel_tools._mig004_published`` (exact
        app/migration/field triples, so no configuration is needed), and
        ``[tool.stapel.migration_lint] mig004_baseline = {"<app_label>" =
        "<number>"}`` in the nearest pyproject.toml (migrations numbered
        at or below it; outside a git checkout only the linted directory's
        own pyproject.toml is read). Not reporting is not the same as safe:
        those columns still have no database default, so a rollback to a
        release that does not know them fails its INSERTs today. The fix is
        forward — an AlterField that adds ``db_default`` — and it also
        clears the finding. ``--write-baseline`` records the newest
        migration number of every app that still has a finding; run it on
        the published main, or it records your own unreleased defect as
        history.

        Exempt: a model created in the same file, or — with ``--base-sha``
        — in any migration file new since the base (a new table has no N-1
        writer and no old rows); ManyToManyField, GeneratedField and auto
        fields (an INSERT never supplies them). Suppress with
        ``# noqa: MIG004`` on the line the AddField/AlterField call opens
        on (e.g. a table no released code writes to).
MIG005  both ``# stapel: contract-phase`` and ``# stapel: cutover-phase``
        on one file → ERROR. The two markers assert incompatible things
        about the same release; an author who writes both does not know
        which claim they are making, so neither licenses anything and the
        destructive operations are reported by MIG001 as well.
MIG006  a ``dependencies`` entry names an app label this app does not have,
        for a migration that IS this app's own. Django resolves dependencies
        by LABEL (``apps.py``'s ``label``, else the last component of
        ``name``), and a hand-written migration is written by somebody looking
        at the PACKAGE name — ``("stapel_cdn", "0009_…")`` when the label is
        ``cdn``. The graph then carries a dangling node and every host that
        installs the app fails on the first test touching a database, while
        the library's own suite stays green because it never builds the graph.
        Seen twice in one hour on 2026-09-16, in two libraries, released both
        times.

        Deliberately narrow: only fires when the named migration file EXISTS
        IN THIS APP. A dependency on another distribution's app is normal and
        its label is not knowable from here, so it is never graded.

MIG101  ``operations`` is not a static list — cannot analyze → WARNING.
MIG102  ``# stapel: irreversible`` marker on a migration whose operations
        are all reversible — stale marker needlessly lowers the app's
        reversible_floor → WARNING.

Markers are file-level comment lines anywhere in the migration file:
``# stapel: contract-phase``, ``# stapel: cutover-phase`` and
``# stapel: irreversible``.

Choosing a phase marker
-----------------------
``# stapel: contract-phase`` — the destructive change ships one release
AFTER the code stopped using the target (expand rN → contract rN+1). The
target is dead code by the time this migration runs. This is the default
shape and the only one safe under a rolling deploy, where old and new code
run against the same schema at the same time.

``# stapel: cutover-phase`` — deletion-driven cutover: the SAME migration
carries the data out (a RunPython that moves the rows somewhere else) and
then removes the target, in ONE release. Code stops using the target and
the target dies together. Safe ONLY where a deployment never runs old and
new code against the same schema simultaneously — a stop-the-world deploy
(``docker compose up -d``, which is what this fleet uses). Under rolling
or blue/green deploys the old process would keep writing to a table that
has already been drained and dropped: there, split the work and use
contract-phase.

The marker is not a bare assertion. MACHINE-CHECKED: the file must contain
a data-carrying ``RunPython`` — forward code that is not
``RunPython.noop`` — positioned BEFORE the destructive operation in the
same ``operations`` list (copy first, drop second; the reverse order is a
deletion with no data path). A destructive operation with no data-carrying
step before it is still MIG001, marker or not. NOT CHECKED, and therefore
still the author's assertion: that the RunPython carries the rows of THIS
target (the callable's body is out of AST reach), and that the deployment
model is stop-the-world. ``RunSQL`` does not count as the data path: from
the AST a copying INSERT…SELECT and a destructive DDL string look alike.

``cutover-phase`` is not a synonym for ``contract-phase`` and not a
general licence for destructive migrations: it buys exactly one thing, the
right to destroy in the same release as the code change, and only because
the data path out of the target is in the same file.

reversible_floor semantics (shared with the manifest builder)
-------------------------------------------------------------
Per app, migrations are ordered by filename (Django's zero-padded numeric
prefix). A migration is irreversible when it factually contains a
RunPython/RunSQL without reverse OR carries the ``# stapel: irreversible``
marker (the declaration is trusted — conservative for rollback). The floor is
the NAME OF THE LATEST irreversible migration: ``manage.py migrate <app>
<floor>`` is the earliest safe rollback target, because any earlier target
would have to reverse the irreversible migration. No irreversible migrations
→ floor is ``"zero"`` (the whole app history rolls back).

Exit codes: 0 clean (warnings allowed), 1 errors (``--strict`` promotes
warnings to errors), 2 usage/environment errors: a path that does not
exist, an unreadable base sha, an unreadable or malformed pyproject.toml
configuration, or a baseline ``--write-baseline`` cannot place safely.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from dataclasses import field as _dc_field
from pathlib import Path
from typing import Iterable, Optional

from . import escape
from ._mig004_published import PUBLISHED_BEFORE_DB_DEFAULT

MARKER_CONTRACT_PHASE = "contract-phase"
MARKER_CUTOVER_PHASE = "cutover-phase"
MARKER_IRREVERSIBLE = "irreversible"
_MARKER_RE = re.compile(r"#\s*stapel:\s*([a-z][a-z\-]*)")

FLOOR_ZERO = "zero"

SKIP_DIRS = {
    "__pycache__",
    ".git",
    ".hg",
    ".tox",
    ".venv",
    "venv",
    "node_modules",
    "htmlcov",
    "build",
    "dist",
    ".claude",
    "worktrees",
    "site-packages",
}

#: Field types an INSERT never supplies a value for: no column on the
#: model's table (M2M), computed by the database (GeneratedField), or filled
#: by the column's own sequence (auto fields). MIG004 does not apply.
_NO_INSERT_VALUE_FIELDS = frozenset({
    "ManyToManyField", "GeneratedField",
    "AutoField", "BigAutoField", "SmallAutoField",
})

class UsageError(SystemExit):
    """A configuration or invocation error: exit status 2, with a message.
    ``str()`` is the message; ``main`` prints it and returns 2."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = 2


#: sentinel — a value the AST could not resolve to a constant
UNKNOWN = object()


@dataclass
class Violation:
    path: str
    line: int
    rule: str
    message: str
    level: str = "error"  # "error" | "warning"

    def __str__(self) -> str:
        tag = self.rule if self.level == "error" else f"{self.rule} warning"
        return f"{self.path}:{self.line}: [{tag}] {self.message}"

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "line": self.line,
            "rule": self.rule,
            "message": self.message,
            "level": self.level,
        }


@dataclass
class FieldInfo:
    """What the linter can see of a field definition from the AST."""

    type: str = ""
    null: object = False        # True | False | UNKNOWN
    max_length: object = None   # int | None | UNKNOWN
    has_default: bool = False
    has_db_default: bool = False


@dataclass
class Op:
    """One parsed entry of a migration's ``operations`` list."""

    kind: str
    line: int
    model: Optional[str] = None      # lowercase model key (state tracking)
    name: Optional[str] = None       # field name / model name / old_name
    new_name: Optional[str] = None
    field: Optional[FieldInfo] = None
    fields: list = _dc_field(default_factory=list)  # CreateModel: [(name, FieldInfo)]
    has_reverse: Optional[bool] = None           # RunPython / RunSQL
    forward_noop: Optional[bool] = None          # RunPython: forward is a noop


@dataclass
class MigrationScan:
    name: str                 # filename without .py
    path: Path
    markers: set
    ops: list                 # list[Op]
    analyzable: bool
    lines: list               # source lines (noqa lookup)
    #: ``[(app_label, migration_name, line), …]`` from ``dependencies``.
    dependencies: list = _dc_field(default_factory=list)

    @property
    def irreversible_ops(self) -> list:
        return [
            op for op in self.ops
            if op.kind in ("RunPython", "RunSQL") and op.has_reverse is False
        ]

    @property
    def is_irreversible(self) -> bool:
        return bool(self.irreversible_ops) or MARKER_IRREVERSIBLE in self.markers


@dataclass
class AppScan:
    label: str
    app_dir: Path
    migrations: list  # list[MigrationScan], ordered by name
    #: the pyproject.toml whose ``mig004_baseline`` applies (None: none)
    pyproject: Optional[Path] = None

    @property
    def watermark(self) -> str:
        """Max migration FILE present in the codebase — the artifact's
        watermark, not any database's applied state."""
        return self.migrations[-1].name


# ---------------------------------------------------------------------------
# AST extraction
# ---------------------------------------------------------------------------


def _call_name(func) -> str:
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return ""


def _kwargs(call: ast.Call) -> dict:
    return {kw.arg: kw.value for kw in call.keywords if kw.arg}


def _const(node):
    if isinstance(node, ast.Constant):
        return node.value
    return UNKNOWN


def _arg(call: ast.Call, index: int, kwname: str):
    """Positional-or-keyword argument node, or None."""
    if len(call.args) > index:
        return call.args[index]
    return _kwargs(call).get(kwname)


def _str_arg(call: ast.Call, index: int, kwname: str) -> Optional[str]:
    value = _const(_arg(call, index, kwname) or ast.Constant(value=None))
    return value if isinstance(value, str) else None


def _field_info(node) -> FieldInfo:
    if not isinstance(node, ast.Call):
        return FieldInfo(type="", null=UNKNOWN, max_length=UNKNOWN)
    kw = _kwargs(node)
    info = FieldInfo(type=_call_name(node.func))
    if "null" in kw:
        value = _const(kw["null"])
        info.null = value if isinstance(value, bool) else UNKNOWN
    if "max_length" in kw:
        value = _const(kw["max_length"])
        info.max_length = value if isinstance(value, int) else UNKNOWN
    if "default" in kw:
        # default=None is not a usable backfill value for a NOT NULL column
        info.has_default = _const(kw["default"]) is not None
    if "db_default" in kw:
        info.has_db_default = _const(kw["db_default"]) is not None
    return info


def _has_reverse(call: ast.Call, kwname: str) -> bool:
    """RunPython(code, reverse_code) / RunSQL(sql, reverse_sql)."""
    reverse = call.args[1] if len(call.args) > 1 else _kwargs(call).get(kwname)
    if reverse is None:
        return False
    return not (isinstance(reverse, ast.Constant) and reverse.value is None)


def _is_noop(node) -> bool:
    """``migrations.RunPython.noop`` / a bare ``noop`` / ``None`` — a step
    that moves nothing. Anything else is assumed to do work."""
    if node is None:
        return True
    if isinstance(node, ast.Constant) and node.value is None:
        return True
    if isinstance(node, ast.Attribute):
        return node.attr == "noop"
    if isinstance(node, ast.Name):
        return node.id == "noop"
    return False


def _parse_operation(node) -> tuple[list, bool]:
    """Parse one element of the operations list → (ops, analyzable)."""
    if not isinstance(node, ast.Call):
        return [], False
    kind = _call_name(node.func)
    line = node.lineno
    kw = _kwargs(node)

    if kind.startswith("CreateModel") or kind.endswith("CreateModel"):
        # CreateModelIfAbsent and similar subclasses create the table too.
        kind = "CreateModel"
        name = _str_arg(node, 0, "name")
        fields_node = _arg(node, 1, "fields")
        fields = []
        if isinstance(fields_node, (ast.List, ast.Tuple)):
            for element in fields_node.elts:
                if isinstance(element, (ast.Tuple, ast.List)) and len(element.elts) >= 2:
                    fname = _const(element.elts[0])
                    if isinstance(fname, str):
                        fields.append((fname, _field_info(element.elts[1])))
        return [Op(kind, line, model=(name or "").lower(), name=name, fields=fields)], True

    if kind == "DeleteModel":
        name = _str_arg(node, 0, "name")
        return [Op(kind, line, model=(name or "").lower(), name=name)], True

    if kind in ("AddField", "RemoveField", "AlterField"):
        model = (_str_arg(node, 0, "model_name") or "").lower()
        fname = _str_arg(node, 1, "name")
        info = _field_info(kw.get("field") or (node.args[2] if len(node.args) > 2 else None))
        return [Op(kind, line, model=model, name=fname, field=info)], True

    if kind == "RenameField":
        model = (_str_arg(node, 0, "model_name") or "").lower()
        return [Op(kind, line, model=model,
                   name=_str_arg(node, 1, "old_name"),
                   new_name=_str_arg(node, 2, "new_name"))], True

    if kind == "RenameModel":
        return [Op(kind, line,
                   name=_str_arg(node, 0, "old_name"),
                   new_name=_str_arg(node, 1, "new_name"))], True

    if kind == "RunPython":
        return [Op(
            kind, line,
            has_reverse=_has_reverse(node, "reverse_code"),
            forward_noop=_is_noop(_arg(node, 0, "code")),
        )], True

    if kind == "RunSQL":
        return [Op(kind, line, has_reverse=_has_reverse(node, "reverse_sql"))], True

    if kind == "SeparateDatabaseAndState":
        # Only database_operations touch the DB; state_operations are no-ops
        # for schema/rollback purposes.
        db_ops = kw.get("database_operations")
        ops: list = []
        analyzable = True
        if isinstance(db_ops, (ast.List, ast.Tuple)):
            for element in db_ops.elts:
                sub_ops, sub_ok = _parse_operation(element)
                ops.extend(sub_ops)
                analyzable = analyzable and sub_ok
        elif db_ops is not None:
            analyzable = False
        return ops, analyzable

    # AddIndex, AddConstraint, AlterModelOptions, … — not in the destructive
    # set (§3.2) and reversible by construction.
    return [Op(kind, line)], True


def scan_migration_file(path: Path) -> MigrationScan:
    name = path.stem
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return MigrationScan(name, path, set(), [], analyzable=False, lines=[])

    lines = src.splitlines()
    markers = set()
    for line in lines:
        match = _MARKER_RE.search(line)
        if match:
            markers.add(match.group(1))

    try:
        tree = ast.parse(src, filename=str(path))
    except SyntaxError:
        return MigrationScan(name, path, markers, [], analyzable=False, lines=lines)

    ops: list = []
    dependencies: list = []
    analyzable = False
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for item in node.body:
            if not isinstance(item, ast.Assign):
                continue
            targets = [t.id for t in item.targets if isinstance(t, ast.Name)]
            if "dependencies" in targets and isinstance(item.value, (ast.List, ast.Tuple)):
                for element in item.value.elts:
                    if not isinstance(element, (ast.Tuple, ast.List)):
                        continue  # swappable_dependency(...) and friends
                    parts = [_const(part) for part in element.elts]
                    if len(parts) == 2 and all(isinstance(part, str) for part in parts):
                        dependencies.append((parts[0], parts[1], element.lineno))
            if "operations" not in targets:
                continue
            if isinstance(item.value, (ast.List, ast.Tuple)):
                analyzable = True
                for element in item.value.elts:
                    parsed, ok = _parse_operation(element)
                    ops.extend(parsed)
                    analyzable = analyzable and ok
            else:
                analyzable = False
    return MigrationScan(
        name, path, markers, ops, analyzable=analyzable, lines=lines,
        dependencies=dependencies,
    )


# ---------------------------------------------------------------------------
# App discovery
# ---------------------------------------------------------------------------


def resolve_app_label(app_dir: Path) -> str:
    """Django app label: explicit ``label = "…"`` in apps.py wins, then the
    last component of the AppConfig ``name``, then the directory name."""
    apps_py = app_dir / "apps.py"
    label = name = None
    if apps_py.is_file():
        try:
            tree = ast.parse(apps_py.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if not isinstance(node, ast.ClassDef):
                    continue
                for item in node.body:
                    if not isinstance(item, ast.Assign):
                        continue
                    targets = [t.id for t in item.targets if isinstance(t, ast.Name)]
                    value = _const(item.value)
                    if not isinstance(value, str):
                        continue
                    if "label" in targets and label is None:
                        label = value
                    if "name" in targets and name is None:
                        name = value
    if label:
        return label
    if name:
        return name.rsplit(".", 1)[-1]
    return app_dir.name.replace("-", "_")


def discover_apps(root: Path) -> list:
    """Every app in the tree owning a ``migrations/`` dir with at least one
    migration file. Returns AppScans sorted by (label, path)."""
    root = Path(root).resolve()
    apps = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and not d.endswith(".egg-info")
        )
        if Path(dirpath).name != "migrations":
            continue
        migration_files = sorted(
            f for f in filenames if f.endswith(".py") and not f.startswith("__")
        )
        if not migration_files:
            continue
        app_dir = Path(dirpath).parent
        migrations = [scan_migration_file(Path(dirpath) / f) for f in migration_files]
        apps.append(AppScan(resolve_app_label(app_dir), app_dir, migrations))
    apps.sort(key=lambda a: (a.label, str(a.app_dir)))
    return apps


def compute_reversible_floor(app: AppScan) -> str:
    """Earliest safe rollback target (see module docstring): the latest
    irreversible migration's name, or ``"zero"`` when fully reversible."""
    floor = FLOOR_ZERO
    for migration in app.migrations:
        if migration.is_irreversible:
            floor = migration.name
    return floor


def app_report(app: AppScan) -> dict:
    """Machine summary consumed by --json and the release manifest builder."""
    return {
        "watermark": app.watermark,
        "reversible_floor": compute_reversible_floor(app),
        "migrations": [m.name for m in app.migrations],
        "irreversible": [m.name for m in app.migrations if m.is_irreversible],
    }


# ---------------------------------------------------------------------------
# git plumbing for --base-sha
# ---------------------------------------------------------------------------


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True
    )


def _git_root(path: Path) -> Optional[Path]:
    result = _git(path, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        return None
    return Path(result.stdout.strip())


def _base_tree(git_root: Path, sha: str) -> set:
    result = _git(git_root, "ls-tree", "-r", "--name-only", sha)
    if result.returncode != 0:
        raise UsageError(
            f"Error: cannot read tree at base sha {sha!r} in {git_root}: "
            f"{result.stderr.strip()}"
        )
    return set(result.stdout.splitlines())


def _blob_at(git_root: Path, sha: str, relpath: str) -> str:
    result = _git(git_root, "show", f"{sha}:{relpath}")
    return result.stdout if result.returncode == 0 else ""


def _search_base_references(
    git_root: Path, sha: str, tree: set, app_rel: str, target: str
) -> list:
    """``path:line`` hits of ``target`` (word-boundary) in the app's
    non-migration .py sources at the base sha."""
    if app_rel in (".", ""):
        candidates = tree
    else:
        prefix = app_rel.rstrip("/") + "/"
        candidates = {p for p in tree if p.startswith(prefix)}
    pattern = re.compile(rf"(?<![\w]){re.escape(target)}(?![\w])")
    hits = []
    for relpath in sorted(candidates):
        if not relpath.endswith(".py"):
            continue
        parts = relpath.split("/")
        if "migrations" in parts:
            continue
        for lineno, line in enumerate(_blob_at(git_root, sha, relpath).splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{relpath}:{lineno}")
                break  # first hit per file is enough evidence
    return hits


# ---------------------------------------------------------------------------
# Lint pass
# ---------------------------------------------------------------------------


def _later_db_fill(app: AppScan) -> dict:
    """{(model, field): [(migration index, op index), …]} for every
    AlterField that gives the column a database-side value (``db_default``)
    or makes it nullable. A published NOT NULL AddField is fixed FORWARD by
    such an AlterField — editing the shipped AddField changes nothing in a
    database that already applied it — and ``migrate`` runs the fix before
    the new release starts, so a deployment of any age leaves the
    migrate→swap window with the default in the column."""
    found: dict = {}
    for index, migration in enumerate(app.migrations):
        for position, op in enumerate(migration.ops):
            if op.kind != "AlterField" or op.field is None:
                continue
            if op.field.has_db_default or op.field.null is True:
                found.setdefault((op.model, op.name), []).append((index, position))
    return found


CONFIG_TABLE = ("tool", "stapel", "migration_lint")
BASELINE_KEY = "mig004_baseline"
_NUMBER_RE = re.compile(r"^(\d+)")


def _migration_number(name: str) -> Optional[int]:
    match = _NUMBER_RE.match(name)
    return int(match.group(1)) if match else None


_BASELINE_VALUE_RE = re.compile(r"^(\d+)(?:_\w*)?$")


def _git_checkout_root(start: Path) -> Optional[Path]:
    """The directory holding ``.git`` at or above ``start`` (a filesystem
    look, no git command)."""
    for current in (start, *start.parents):
        if (current / ".git").exists():
            return current
    return None


def find_pyproject(start: Path, lint_root: Optional[Path] = None) -> Optional[Path]:
    """The nearest pyproject.toml at or above ``start``, searching no
    higher than the enclosing git checkout's root — or, outside any
    checkout, no higher than ``lint_root`` (the path being linted), so a
    stray pyproject.toml in some ancestor directory never configures it."""
    current = start.resolve()
    bound = _git_checkout_root(current)
    if bound is None:
        bound = (lint_root or start).resolve()
        if bound != current and bound not in current.parents:
            bound = current
    while True:
        candidate = current / "pyproject.toml"
        if candidate.is_file():
            return candidate
        if current == bound or current.parent == current:
            return None
        current = current.parent


def _config_table(data: dict, where: Path) -> dict:
    table = data
    for depth, key in enumerate(CONFIG_TABLE):
        table = table.get(key, {})
        if not isinstance(table, dict):
            dotted = ".".join(CONFIG_TABLE[: depth + 1])
            raise UsageError(f"Error: {where}: {dotted} must be a table, not {table!r}")
    return table


def _parse_baseline(data: dict, where: Path) -> dict:
    raw = _config_table(data, where).get(BASELINE_KEY, {})
    if not isinstance(raw, dict):
        raise UsageError(
            f"Error: {where}: {BASELINE_KEY} must be a table "
            f'{{ "<app_label>" = "<migration number>" }}, not {raw!r}'
        )
    baseline = {}
    for label, value in raw.items():
        number = None
        if isinstance(value, int) and not isinstance(value, bool):
            number = value
        elif isinstance(value, str):
            match = _BASELINE_VALUE_RE.match(value)
            number = int(match.group(1)) if match else None
        if number is None or number < 0:
            raise UsageError(
                f"Error: {where}: {BASELINE_KEY}.{label} = {value!r} is not a "
                f'migration number (write "0015", "0015_name" or 15)'
            )
        baseline[label] = number
    return baseline


def _read_toml(pyproject: Path) -> dict:
    try:
        return tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise UsageError(f"Error: cannot read {pyproject}: {exc}")


def load_baseline(pyproject: Optional[Path]) -> dict:
    """``{app_label: highest grandfathered migration number}`` from
    ``[tool.stapel.migration_lint] mig004_baseline``; {} when absent. Any
    malformed value is a UsageError (exit 2), never silently ignored."""
    if pyproject is None:
        return {}
    return _parse_baseline(_read_toml(pyproject), pyproject)


def _grandfathered(app: AppScan, migration: MigrationScan, op: Op,
                   baseline: dict) -> bool:
    """MIG004 does not grade a migration that predates it: a published
    fleet migration listed in ``_mig004_published``, or one numbered at or
    below this app's ``mig004_baseline``. Everything else is graded."""
    published = PUBLISHED_BEFORE_DB_DEFAULT.get(app.label, {})
    if f"{op.model}.{op.name}" in published.get(migration.name, ()):
        return True
    ceiling = baseline.get(app.label)
    number = _migration_number(migration.name)
    return ceiling is not None and number is not None and number <= ceiling


def _rel_to(path: Path, git_root: Path) -> Optional[str]:
    try:
        return path.resolve().relative_to(git_root.resolve()).as_posix()
    except ValueError:
        return None


def _noqa(lines: list, lineno: int, rule: str) -> bool:
    """The shared ``# noqa: RULE`` grammar — see ``stapel_tools.escape``."""
    if lineno < 1 or lineno > len(lines):
        return False
    return escape.line_suppressed(lines[lineno - 1], rule)


def _cutover_covered(migration: MigrationScan) -> set:
    """``id()`` of every operation preceded, in the same ``operations`` list,
    by a data-carrying RunPython — the part of a ``cutover-phase`` claim the
    AST can actually verify. Copy first, drop second: a destructive op that
    runs BEFORE the data path (or with no data path at all) destroys rows
    nothing carried out, which is what the marker promises did not happen.
    Identity keys because Op is an unhashable dataclass; the objects stay
    alive on ``migration.ops``."""
    covered = set()
    carried = False
    for op in migration.ops:
        if carried:
            covered.add(id(op))
        if op.kind == "RunPython" and op.forward_noop is False:
            carried = True
    return covered


def _destructive_ops(migration: MigrationScan, state: dict) -> tuple:
    """``(found, created_here, tightened)``: ``found`` holds (op,
    base_ref_target, description) triples, ``created_here`` the models this
    file creates, ``tightened`` the AlterField ops that turn a nullable
    column NOT NULL. Mutates ``state`` — the per-app {(model, field):
    FieldInfo} map built across migrations in order."""
    found = []
    created_here = set()
    tightened = []
    for op in migration.ops:
        kind = op.kind
        if kind == "CreateModel":
            created_here.add(op.model)
            for fname, info in op.fields:
                state[(op.model, fname)] = info
        elif kind == "AddField":
            state[(op.model, op.name)] = op.field or FieldInfo()
        elif kind == "AlterField":
            previous = state.get((op.model, op.name))
            info = op.field or FieldInfo()
            if previous is not None:
                narrows = []
                if previous.null is True and info.null is False:
                    narrows.append("null → NOT NULL")
                    tightened.append(op)
                if (
                    isinstance(previous.max_length, int)
                    and isinstance(info.max_length, int)
                    and info.max_length < previous.max_length
                ):
                    narrows.append(
                        f"max_length {previous.max_length} → {info.max_length}"
                    )
                if narrows:
                    found.append((
                        op,
                        None,  # field still exists at N-1 — no base-sha check
                        f"AlterField '{op.model}.{op.name}' narrows "
                        f"({', '.join(narrows)})",
                    ))
            state[(op.model, op.name)] = info
        elif kind == "RemoveField":
            found.append((op, op.name, f"RemoveField '{op.model}.{op.name}'"))
            state.pop((op.model, op.name), None)
        elif kind == "DeleteModel":
            found.append((op, op.name, f"DeleteModel '{op.name}'"))
            for key in [k for k in state if k[0] == op.model]:
                del state[key]
        elif kind == "RenameField":
            found.append((
                op, op.name,
                f"RenameField '{op.model}.{op.name}' → '{op.new_name}'",
            ))
            if (op.model, op.name) in state:
                state[(op.model, op.new_name)] = state.pop((op.model, op.name))
        elif kind == "RenameModel":
            found.append((op, op.name, f"RenameModel '{op.name}' → '{op.new_name}'"))
            old = (op.name or "").lower()
            new = (op.new_name or "").lower()
            for model, fname in [k for k in state if k[0] == old]:
                state[(new, fname)] = state.pop((model, fname))
    return found, created_here, tightened


def lint_app(
    app: AppScan,
    *,
    base_sha: Optional[str] = None,
    git_root: Optional[Path] = None,
    base_tree: Optional[set] = None,
    baseline: Optional[dict] = None,
) -> list:
    violations = []
    baseline = baseline or {}
    state: dict = {}
    new_tables: set = set()
    repaired = _later_db_fill(app)

    app_rel = ""
    if git_root is not None:
        try:
            app_rel = app.app_dir.resolve().relative_to(git_root.resolve()).as_posix()
        except ValueError:
            git_root = None  # app outside the repo — base check not possible

    for index, migration in enumerate(app.migrations):
        path = str(migration.path)

        if not migration.analyzable:
            violations.append(Violation(
                path, 1, "MIG101",
                "operations is not a static list — cannot analyze; "
                "MIG001-MIG004 are skipped for this migration",
                level="warning",
            ))

        destructive, created_here, tightened = _destructive_ops(migration, state)

        # A table this release creates has no N-1 writer and no old rows. With
        # --base-sha that covers every migration file new since the base; without
        # it only the file being read is knowably new.
        is_new_file = False
        if git_root is not None and base_tree is not None:
            rel = _rel_to(migration.path, git_root)
            is_new_file = rel is not None and rel not in base_tree
        if is_new_file:
            new_tables |= created_here
        fresh = created_here | new_tables

        # MIG004 — a NOT NULL column whose value the database cannot supply
        for position, op in enumerate(migration.ops):
            if op.kind != "AddField":
                continue
            info = op.field or FieldInfo()
            if op.model in fresh or info.type in _NO_INSERT_VALUE_FIELDS:
                continue
            if info.null is True or info.null is UNKNOWN:
                continue
            if info.has_db_default:
                continue
            if any(
                later > (index, position)
                for later in repaired.get((op.model, op.name), ())
            ):
                continue
            if _grandfathered(app, migration, op, baseline):
                continue
            if _noqa(migration.lines, op.line, "MIG004"):
                continue
            if info.has_default:
                why = (
                    "has only a Python-level default= — Django uses it to "
                    "backfill existing rows and then drops it from the "
                    "column, so the database has no default"
                )
                fix = (
                    "add db_default= with the same value (keep default= for "
                    "the ORM; JSONField: db_default={} / [])"
                )
            else:
                why = "has neither default= nor db_default="
                fix = "provide db_default="
            violations.append(Violation(
                path, op.line, "MIG004",
                f"AddField '{op.model}.{op.name}' is NOT NULL and {why}. "
                f"During the migrate→swap window, and on any rollback, the "
                f"previous release's code INSERTs rows without this column "
                f"and the database refuses them (NotNullViolation); {fix}, or "
                f"add it null=True now (expand) and tighten in a later "
                f"release. A table no released code writes to may say "
                f"'# noqa: MIG004' on the AddField line",
            ))

        # MIG004 — null → NOT NULL with nothing to fill the existing NULLs
        backfilled = _cutover_covered(migration)
        for op in tightened:
            info = op.field or FieldInfo()
            if op.model in fresh:
                continue
            if info.has_db_default or info.has_default or id(op) in backfilled:
                continue
            if _grandfathered(app, migration, op, baseline):
                continue
            if _noqa(migration.lines, op.line, "MIG004"):
                continue
            violations.append(Violation(
                path, op.line, "MIG004",
                f"AlterField '{op.model}.{op.name}' turns a nullable column "
                f"NOT NULL with no default=, no db_default= and no "
                f"data-carrying RunPython before it in this migration: any "
                f"existing NULL row aborts the migration. Give the field "
                f"db_default= (Django fills the NULLs from it), or backfill "
                f"the rows in a RunPython earlier in the same operations "
                f"list; '# noqa: MIG004' on the AlterField line when the "
                f"column provably holds no NULLs",
            ))

        # MIG006 — a dependency that names this app by the wrong name
        #
        # Django resolves dependencies by LABEL. A hand-written migration is
        # written by somebody looking at the PACKAGE name, so `("stapel_cdn",
        # …)` gets typed where the label is `cdn`, the graph carries a
        # dangling node, and every host that installs the app fails on the
        # first test that touches a database — while the library's own suite
        # stays green, because it never builds the graph.
        #
        # Narrow on purpose: only when the named migration IS ONE OF THIS
        # APP'S OWN. A dependency on another distribution's app is ordinary
        # and its label cannot be known from here, so it is never graded.
        own_migrations = {other.name for other in app.migrations}
        # The app's own PACKAGE/DIRECTORY name — the name that is in front of
        # whoever is typing, and the one thing the label is mistaken FOR. Not
        # "any label we do not recognise": `0001_initial` exists in every app
        # in the world, so a cross-app dependency on somebody else's
        # `0001_initial` would light up on the first sweep. It did, on three
        # studio apps and on stapel-workspaces, and every one of those was
        # legitimate.
        package_name = app.app_dir.name.replace("-", "_")
        for dep_label, dep_name, dep_line in migration.dependencies:
            if dep_label == app.label or dep_label != package_name:
                continue
            if dep_name not in own_migrations:
                continue
            violations.append(Violation(
                path, dep_line, "MIG006",
                f"dependency ('{dep_label}', '{dep_name}') names app label "
                f"'{dep_label}', but '{dep_name}' is THIS app's migration and "
                f"this app's label is '{app.label}'. Django resolves "
                f"dependencies by label, so the graph gets a dangling node: "
                f"every project installing this app fails with "
                f"NodeNotFoundError on the first test that touches a "
                f"database, while this repo's own suite stays green because "
                f"it never builds the graph. Write ('{app.label}', "
                f"'{dep_name}') — which is what makemigrations would have "
                f"written",
            ))

        # MIG005 — the two phase markers claim incompatible things
        contract_phase = MARKER_CONTRACT_PHASE in migration.markers
        cutover_phase = MARKER_CUTOVER_PHASE in migration.markers
        if contract_phase and cutover_phase:
            violations.append(Violation(
                path, 1, "MIG005",
                f"'# stapel: {MARKER_CONTRACT_PHASE}' and "
                f"'# stapel: {MARKER_CUTOVER_PHASE}' contradict each other: "
                f"the first says the code stopped using the target one "
                f"release AGO, the second says it stops in THIS release and "
                f"the data is carried out here; keep exactly one",
            ))
            # An author who wrote both does not know which claim they are
            # making — neither claim licenses anything.
            contract_phase = cutover_phase = False

        # MIG001 — destructive without a phase marker that holds
        if destructive and not contract_phase:
            covered = _cutover_covered(migration) if cutover_phase else set()
            for op, _target, description in destructive:
                if id(op) in covered:
                    continue
                hint = (
                    f"when that holds, mark the file "
                    f"'# stapel: {MARKER_CONTRACT_PHASE}'; a deletion-driven "
                    f"cutover (the data carried out and the target dropped in "
                    f"ONE release, safe only under stop-the-world deploys) is "
                    f"'# stapel: {MARKER_CUTOVER_PHASE}' and needs a "
                    f"data-carrying RunPython BEFORE this operation"
                )
                if cutover_phase:
                    hint = (
                        f"the file is marked '# stapel: {MARKER_CUTOVER_PHASE}' "
                        f"but no data-carrying RunPython precedes this "
                        f"operation — a cutover carries the rows out first and "
                        f"destroys second; add the data path, or use "
                        f"'# stapel: {MARKER_CONTRACT_PHASE}' and ship the "
                        f"destruction one release later"
                    )
                violations.append(Violation(
                    path, op.line, "MIG001",
                    f"{description} is destructive — expand/contract: it may "
                    f"only ship one release AFTER the code stopped using the "
                    f"target; {hint}",
                ))

        # MIG003 — irreversible data op without marker
        if migration.irreversible_ops and MARKER_IRREVERSIBLE not in migration.markers:
            for op in migration.irreversible_ops:
                reverse_kw = "reverse_code" if op.kind == "RunPython" else "reverse_sql"
                violations.append(Violation(
                    path, op.line, "MIG003",
                    f"{op.kind} without {reverse_kw} makes this migration "
                    f"irreversible — add a reverse (noop is fine when the "
                    f"forward op is additive) or mark the file "
                    f"'# stapel: {MARKER_IRREVERSIBLE}' to accept lowering "
                    f"this app's reversible_floor to {migration.name}",
                ))

        # MIG102 — stale irreversible marker
        if MARKER_IRREVERSIBLE in migration.markers and not migration.irreversible_ops:
            violations.append(Violation(
                path, 1, "MIG102",
                "marked '# stapel: irreversible' but every operation is "
                "reversible — the stale marker needlessly lowers the app's "
                "reversible_floor",
                level="warning",
            ))

        # MIG002 — base-sha reference check (new migrations only)
        if base_sha and destructive and git_root is not None and base_tree is not None:
            mig_rel = _rel_to(migration.path, git_root)
            if mig_rel is not None and mig_rel not in base_tree:
                for op, target, description in destructive:
                    if not target:
                        continue
                    hits = _search_base_references(
                        git_root, base_sha, base_tree, app_rel, target
                    )
                    if hits:
                        violations.append(Violation(
                            path, op.line, "MIG002",
                            f"{description}: '{target}' is still referenced at "
                            f"base {base_sha[:12]} ({hits[0]}) — expand/contract "
                            f"violated: this release both stops using and "
                            f"destroys it; ship the destructive migration in "
                            f"the NEXT release",
                        ))
    return violations


def lint_paths(paths: Iterable, base_sha: Optional[str] = None) -> tuple[list, list]:
    """Lint every app under each path. Returns (violations, apps)."""
    violations: list = []
    apps: list = []
    tree_cache: dict = {}
    baseline_cache: dict = {}
    for raw in paths:
        root = Path(raw)
        if not root.exists():
            raise UsageError(f"Error: path does not exist: {root}")
        for app in discover_apps(root):
            git_root = base_tree = None
            if base_sha:
                git_root = _git_root(app.app_dir)
                if git_root is None:
                    print(
                        f"Warning: {app.app_dir} is not inside a git repo — "
                        f"--base-sha check skipped for app '{app.label}'",
                        file=sys.stderr,
                    )
                else:
                    key = str(git_root)
                    if key not in tree_cache:
                        tree_cache[key] = _base_tree(git_root, base_sha)
                    base_tree = tree_cache[key]
            pyproject = app.pyproject = find_pyproject(app.app_dir, root)
            if pyproject not in baseline_cache:
                baseline_cache[pyproject] = load_baseline(pyproject)
            violations.extend(lint_app(
                app, base_sha=base_sha, git_root=git_root, base_tree=base_tree,
                baseline=baseline_cache[pyproject],
            ))
            apps.append(app)
    violations.sort(key=lambda v: (v.path, v.line, v.rule))
    return violations, apps


def _baseline_value(baseline: dict) -> str:
    body = ", ".join(f'"{label}" = "{number:04d}"' for label, number in sorted(baseline.items()))
    return f"{{ {body} }}"


def _baseline_line(baseline: dict) -> str:
    return f"{BASELINE_KEY} = {_baseline_value(baseline)}"


_HEADER_RE = re.compile(
    r"^\s*\[\s*tool\s*\.\s*stapel\s*\.\s*migration_lint\s*\]\s*(#.*)?$"
)
_ANY_HEADER_RE = re.compile(r"^\s*\[")
_DOTTED_RE = re.compile(
    r"^(?P<indent>\s*)(?P<prefix>(?:[A-Za-z0-9_-]+\s*\.\s*)*)migration_lint\s*\.\s*"
    r"(?P<key>[A-Za-z0-9_-]+)\s*="
)


def _trailing_comment(line: str) -> str:
    """The ``# …`` comment that ends a ``key = value`` line, or ''. A ``#``
    inside a string does not count: the part before it must parse."""
    for index, char in enumerate(line):
        if char != "#":
            continue
        try:
            tomllib.loads(line[:index])
        except tomllib.TOMLDecodeError:
            continue
        return "  " + line[index:].strip()
    return ""


def _strip_baseline(data: dict) -> dict:
    """``data`` without ``mig004_baseline`` (and without tables left empty
    by removing it) — what an edit must not change."""

    data = copy.deepcopy(data)
    chain = [data]
    for key in CONFIG_TABLE:
        nxt = chain[-1].get(key)
        if not isinstance(nxt, dict):
            return data
        chain.append(nxt)
    chain[-1].pop(BASELINE_KEY, None)
    # a table that only exists to hold the baseline is not "other content"
    for parent, key in zip(reversed(chain[:-1]), reversed(CONFIG_TABLE)):
        if parent[key] == {}:
            del parent[key]
    return data


def _candidate_texts(lines: list, merged: dict):
    """Edits that could put the baseline into ``lines``, most specific
    first. Each is verified by reading it back before anything is written."""
    value = _baseline_value(merged)
    # 1. a [tool.stapel.migration_lint] header, in any spacing, comment allowed
    for start, raw in enumerate(lines):
        if not _HEADER_RE.match(raw):
            continue
        end = next(
            (i for i in range(start + 1, len(lines)) if _ANY_HEADER_RE.match(lines[i])),
            len(lines),
        )
        out = list(lines)
        for i in range(start + 1, end):
            if re.match(rf"\s*{BASELINE_KEY}\s*=", out[i]):
                out[i] = f"{BASELINE_KEY} = {value}{_trailing_comment(out[i])}"
                break
        else:
            out.insert(start + 1, f"{BASELINE_KEY} = {value}")
        yield out
    # 2. the table defined by dotted keys (`stapel.migration_lint.x = …`
    #    under [tool], `migration_lint.x = …` under [tool.stapel], …)
    for i, raw in enumerate(lines):
        match = _DOTTED_RE.match(raw)
        if not match:
            continue
        lead = f"{match['indent']}{match['prefix']}migration_lint.{BASELINE_KEY}"
        out = list(lines)
        if match["key"] == BASELINE_KEY:
            out[i] = f"{lead} = {value}{_trailing_comment(raw)}"
        else:
            out.insert(i + 1, f"{lead} = {value}")
        yield out
    # 3. no such table anywhere: append one
    out = list(lines)
    if out and out[-1].strip():
        out.append("")
    yield out + ["[" + ".".join(CONFIG_TABLE) + "]", f"{BASELINE_KEY} = {value}"]


def write_baseline(pyproject: Path, entries: dict) -> dict:
    """Merge ``entries`` into ``pyproject``'s ``mig004_baseline`` (an entry
    never moves down) and return the merged table. Creates the file and
    the ``[tool.stapel.migration_lint]`` table when absent.

    The new text is built and read back with tomllib BEFORE the file is
    touched: it must parse, carry exactly the merged baseline, and leave
    every other key as it was. When no edit satisfies that, nothing is
    written and the error says to add the line by hand."""
    text = pyproject.read_text(encoding="utf-8") if pyproject.exists() else ""
    before = _read_toml(pyproject) if pyproject.exists() else {}
    merged = _parse_baseline(before, pyproject)
    for label, number in entries.items():
        merged[label] = max(number, merged.get(label, number))
    untouched = _strip_baseline(before)
    for lines in _candidate_texts(text.splitlines(), merged):
        result = "\n".join(lines) + "\n"
        try:
            after = tomllib.loads(result)
        except tomllib.TOMLDecodeError:
            continue
        if _strip_baseline(after) != untouched:
            continue
        try:
            if _parse_baseline(after, pyproject) != merged:
                continue
        except UsageError:
            continue
        pyproject.write_text(result, encoding="utf-8")
        return merged
    raise UsageError(
        f"Error: {pyproject}: cannot place {BASELINE_KEY} safely in this "
        f"file's layout; nothing was written. Add it by hand under "
        f"[{'.'.join(CONFIG_TABLE)}]: {_baseline_line(merged)}"
    )


def baseline_entries(violations: list, apps: list) -> dict:
    """{pyproject: {label: watermark number}} for every app that still has a
    MIG004 finding — what ``--write-baseline`` records."""
    hit_dirs = {
        str(Path(v.path).resolve().parent.parent)
        for v in violations if v.rule == "MIG004"
    }
    entries: dict = {}
    for app in apps:
        if str(app.app_dir.resolve()) not in hit_dirs:
            continue
        number = _migration_number(app.watermark)
        if number is None:
            continue
        entries.setdefault(app.pyproject, {})[app.label] = number
    return entries


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="stapel-migration-lint",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "paths", nargs="*", default=["."],
        help="Project roots, app dirs or module repos to lint (default: .)",
    )
    parser.add_argument(
        "--base-sha", metavar="SHA",
        help="Git sha of the previous release: destructive ops in migrations "
             "added since then must not target anything the code at that sha "
             "still references (MIG002)",
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Machine output: violations + per-app watermark/reversible_floor",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="Promote warnings to errors (exit 1 on any finding)",
    )
    parser.add_argument(
        "--write-baseline", action="store_true",
        help="Record, for every app with a MIG004 finding, its newest "
             "migration number as [tool.stapel.migration_lint] "
             "mig004_baseline in the nearest pyproject.toml (created at the "
             "first path when there is none), then lint again: the history "
             "stops reporting, every later migration is graded in full. Run "
             "it on the published main, not on a branch with new migrations",
    )
    args = parser.parse_args(argv)

    try:
        violations, apps = lint_paths(args.paths, base_sha=args.base_sha)
        if args.write_baseline:
            for pyproject, entries in baseline_entries(violations, apps).items():
                target = pyproject or Path(args.paths[0]) / "pyproject.toml"
                merged = write_baseline(target, entries)
                print(f"{target}: {_baseline_line(merged)}", file=sys.stderr)
            violations, apps = lint_paths(args.paths, base_sha=args.base_sha)
    except UsageError as exc:
        print(exc.message, file=sys.stderr)
        return 2

    errors = [v for v in violations if v.level == "error"]
    warnings = [v for v in violations if v.level != "error"]
    failing = violations if args.strict else errors

    if args.json:
        print(json.dumps(
            {
                "ok": not failing,
                "errors": len(errors),
                "warnings": len(warnings),
                "violations": [v.to_dict() for v in violations],
                "apps": {app.label: app_report(app) for app in apps},
            },
            indent=2, sort_keys=True, ensure_ascii=False,
        ))
    else:
        for violation in violations:
            print(violation)
        if violations:
            parts = []
            if errors:
                parts.append(f"{len(errors)} error{'s' if len(errors) > 1 else ''}")
            if warnings:
                parts.append(
                    f"{len(warnings)} warning{'s' if len(warnings) > 1 else ''}"
                )
            print(f"\n{', '.join(parts)} found across {len(apps)} app(s).")
        else:
            print(f"No violations found across {len(apps)} app(s).")

    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
