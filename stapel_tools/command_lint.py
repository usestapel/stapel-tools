"""
stapel-command-lint — two apps shipping a management command under one name.

Django has one flat namespace for management commands. When two installed apps
ship ``management/commands/<name>.py``, ``manage.py <name>`` runs the one whose
app is listed FIRST in ``INSTALLED_APPS``; the other stops running and nothing
says so — no check, no warning, exit 0. A library release that adds a command
therefore changes what a consumer's existing command does, depending only on app
order, with no consumer edit. ``stapel-workspaces`` 0.39.0 did that with
``provision_space``: a host that lists the library before its own app lost its
own command of that name.

The library convention that avoids it is a module prefix:
``<module>_<verb>_<noun>`` (``billing_grant_credits``, ``cdn_sweep_unclaimed``).

Rules
-----
Both are warnings while the fleet is being renamed: they print and do not fail
``stapel-verify``; ``stapel-command-lint --strict`` exits 1 on them.

CMD001  (warning) Two different ``stapel_*`` packages ship a command of the same
        name. In a library repository, its commands are compared with every
        other ``stapel_*`` package visible here (installed distributions and
        sibling checkouts). In a host project, the packages the project
        installs are compared with each other.
CMD002  (warning) A host app of the project and an installed ``stapel_*`` package
        ship a command of the same name.

Deferring aliases
-----------------
A library that renames a command can keep the old name as an alias that runs
another app's command whenever there is one. Such a file declares it with a
module-level assignment naming the command it is an alias of::

    __stapel_defers_to_host__ = "billing_grant_credits"

The declaration is honoured only when the named command is a different one and
ships in the same ``management/commands/`` directory, so it cannot exempt a
command that has no prefixed home. It is a claim about runtime behaviour that
this linter does not execute: the library's own tests have to prove the alias
hands over. Two aliases of the same name have nobody to hand over to and are
still reported.

Why static
----------
``stapel-verify`` boots no Django, and Django's own registry
(``get_commands()``) is a dict keyed by name: by the time it can be read, the
losing command is already gone from it. The files are the only place both
halves of a collision are still visible. The command set is read the way Django
reads it: every module (not subpackage) under ``management/commands/`` whose
name does not start with ``_``.

What a host project "installs"
------------------------------
The union of the ``stapel-*`` pins in ``requirements*.txt`` and the
``stapel_*`` entries of ``INSTALLED_APPS``, plus the members of an installed
composite (a package shipping ``preset.py``). A project holding several
services (several ``manage.py``) is graded per service, because two services
are two command namespaces.

What it cannot see
------------------
* Whether a deferring alias really hands over: the declaration is trusted.
* A package that is neither installed here nor checked out next to the project.
* An app added to ``INSTALLED_APPS`` by code from a package the requirements do
  not name.
* Collisions with Django's or a third-party app's commands, and between two
  host apps: neither half is a stapel release.
* App order, so it does not say which of the two currently wins.

Suppression
-----------
A deliberate override (a host command that replaces a library one, with its app
listed first) says so on the ``class Command`` line, or on the line that
imports ``Command``: ``# noqa: CMD002 - <why>``. A collision between two
packages a host cannot edit is waived per rule in ``stapel-lint.toml``.

Usage
-----
    stapel-command-lint [project_dir] [--workspace ROOT ...] [--fleet] [--json]

``--fleet`` compares every visible ``stapel_*`` package with every other,
whatever the project installs.

Exit codes: 0 clean or warnings only, 1 findings with ``--strict``, 2
usage/environment errors.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import re
import sys
import tomllib
from dataclasses import asdict, dataclass, field
from importlib import metadata
from itertools import combinations
from pathlib import Path
from typing import Iterable, Optional

from . import adoption_lint, escape

#: Directory names under which a ``management/commands`` tree belongs to a
#: suite or to generator input, not to a deployed app.
NON_APP_DIRS = frozenset({"tests", "test", "e2e", "fixtures", "_templates", "vendor"})


#: The assignment that declares a deferring alias (see the module docstring).
DEFERS_MARKER = "__stapel_defers_to_host__"


@dataclass(frozen=True)
class Command:
    name: str
    #: dotted app name, as it would be written in INSTALLED_APPS
    app: str
    path: Path
    #: import name of the owning stapel package, "" for a host app
    package: str = ""
    #: the canonical command this file is a deferring alias of, or ""
    alias_of: str = ""

    @property
    def dotted(self) -> str:
        return f"{self.app}.management.commands.{self.name}"


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    message: str
    level: str = "warning"

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: [{self.rule}] {self.message}"


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------


def declared_alias(path: Path) -> str:
    """The canonical command *path* declares itself a deferring alias of."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return ""
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == DEFERS_MARKER for t in node.targets)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            target = node.value.value
            if target != path.stem and (path.parent / f"{target}.py").is_file():
                return target
    return ""


def _walk_into(name: str) -> bool:
    """Whether a directory can hold a deployed app or service. A dot-directory
    is not importable, and is where nested worktrees and vendored copies live."""
    return not (
        name.startswith(".")
        or name in adoption_lint.SKIP_DIRS
        or name in NON_APP_DIRS
        or name.endswith(".egg-info")
    )


def _settings_files(root: Path) -> list[Path]:
    return [
        path
        for path in adoption_lint.find_settings_files(root)
        if all(_walk_into(part) for part in path.relative_to(root).parts[:-1])
    ]


def commands_under(
    root: Path, *, package: str = "", skip: frozenset[str] = frozenset()
) -> list[Command]:
    """Every command an app under *root* ships. *package* is the import name
    *root* is the directory of (empty for host code); *skip* holds canonical
    names of directories that are somebody else's checkout."""
    found: list[Command] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d
            for d in dirnames
            if _walk_into(d) and adoption_lint.canon_dist(d) not in skip
        )
        here = Path(dirpath)
        if here.name != "commands" or here.parent.name != "management":
            continue
        parts = here.parent.parent.relative_to(root).parts
        app = ".".join(([package] if package else []) + list(parts)) or root.name
        for fname in sorted(filenames):
            if fname.endswith(".py") and not fname.startswith("_"):
                path = here / fname
                found.append(
                    Command(fname[:-3], app, path, package, declared_alias(path))
                )
    return found


def project_name(directory: Path) -> Optional[str]:
    """The import name of the stapel package whose flat-layout checkout
    *directory* is (by ``pyproject.toml``, never by the directory's name)."""
    try:
        data = tomllib.loads((directory / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    name = data.get("project", {}).get("name")
    if not isinstance(name, str) or not adoption_lint.is_stapel_module(name):
        return None
    # Flat layout: the repository root IS the package.
    if not (directory / "__init__.py").is_file():
        return None
    return adoption_lint.canon_dist(name)


def checkouts(search_roots: list[Path]) -> dict[str, Path]:
    """One checkout per stapel package found under the roots. A second copy of
    a package (a review worktree) is the same package, not a second one."""
    found: dict[str, Path] = {}
    for root in search_roots:
        # The directory named after the package wins over its copies.
        for cand in sorted(
            root.glob("stapel-*"),
            key=lambda c: (adoption_lint.canon_dist(c.name) != project_name(c), c.name),
        ):
            name = project_name(cand)
            if name:
                found.setdefault(name, cand)
    return found


def package_dir(pkg: str, search_roots: list[Path]) -> Optional[Path]:
    """The installed package, else its checkout under a root."""
    try:
        spec = importlib.util.find_spec(pkg)
    except (ImportError, ValueError):
        spec = None
    if spec is not None and spec.submodule_search_locations:
        return Path(list(spec.submodule_search_locations)[0])
    return checkouts(search_roots).get(pkg)


def visible_packages(search_roots: list[Path]) -> set[str]:
    """Every stapel package installed here or checked out under a root."""
    names = {
        adoption_lint.canon_dist(dist.metadata["Name"] or "")
        for dist in metadata.distributions()
    }
    names.update(checkouts(search_roots))
    return {n for n in names if adoption_lint.is_stapel_module(n)}


def package_commands(packages: Iterable[str], search_roots: list[Path]) -> list[Command]:
    found: list[Command] = []
    for pkg in sorted(set(packages)):
        directory = package_dir(pkg, search_roots)
        if directory is not None:
            found.extend(commands_under(directory, package=pkg))
    return found


def composite_members(pkg: str, search_roots: list[Path]) -> set[str]:
    """The stapel packages an installed composite pulls in through its preset."""
    directory = package_dir(pkg, search_roots)
    if directory is None or not (directory / "preset.py").is_file():
        return set()
    try:
        requires = metadata.requires(pkg.replace("_", "-")) or []
    except metadata.PackageNotFoundError:
        return set()
    members = set()
    for requirement in requires:
        if "extra ==" in requirement:
            continue
        match = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", requirement)
        if match and adoption_lint.is_stapel_module(match.group(0)):
            members.add(adoption_lint.canon_dist(match.group(0)))
    return members


def installed_by(service: Path, search_roots: list[Path]) -> set[str]:
    """The stapel packages the service rooted at *service* installs."""
    settings_files = _settings_files(service)
    apps, _ = adoption_lint.parse_settings(settings_files)
    names = {app.split(".")[0] for app in apps}
    names.update(
        pin.canon
        for pin in adoption_lint.parse_requirements(adoption_lint.find_requirements(service))
    )
    packages = {
        adoption_lint.canon_dist(n) for n in names if adoption_lint.is_stapel_module(n)
    }
    for pkg in list(packages):
        packages |= composite_members(pkg, search_roots)
    return packages


def service_roots(project: Path) -> list[Path]:
    """Directories holding a ``manage.py``: one command namespace each."""
    roots = []
    for dirpath, dirnames, filenames in os.walk(project):
        dirnames[:] = sorted(d for d in dirnames if _walk_into(d))
        if "manage.py" in filenames:
            roots.append(Path(dirpath))
    return roots


# ---------------------------------------------------------------------------
# what a run saw
# ---------------------------------------------------------------------------


@dataclass
class Coverage:
    """What a run actually compared, so a zero can be told from "saw nothing"."""

    packages: set[str] = field(default_factory=set)
    package_commands: set[Path] = field(default_factory=set)
    host_commands: set[Path] = field(default_factory=set)
    #: why the comparison is empty or partial
    gaps: list[str] = field(default_factory=list)
    #: True when there was nothing to compare against
    blind: bool = False

    def add(self, packages: Iterable[str], commands: list[Command],
            search_roots: list[Path]) -> None:
        self.packages.update(p for p in packages if package_dir(p, search_roots))
        self.package_commands.update(c.path for c in commands)

    def summary(self) -> str:
        return (
            f"compared {len(self.package_commands)} commands from "
            f"{len(self.packages)} stapel packages and "
            f"{len(self.host_commands)} host commands"
        )


# ---------------------------------------------------------------------------
# grading
# ---------------------------------------------------------------------------


def _anchor(command: Command) -> tuple[int, list[str]]:
    """The line a finding and its escape sit on: ``class Command``, or the
    import that provides ``Command``."""
    try:
        source = command.path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return 1, []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Command":
            return node.lineno, source.splitlines()
        if isinstance(node, ast.ImportFrom) and any(
            (alias.asname or alias.name) == "Command" for alias in node.names
        ):
            return node.lineno, source.splitlines()
    return 1, source.splitlines()


def _finding(rule: str, subject: Command, other: Command) -> Optional[Finding]:
    """A finding anchored on *subject*, or None when its line escapes it."""
    line, lines = _anchor(subject)
    if escape.any_line_suppressed(lines, rule, line):
        return None
    prefix = (subject.package or other.package).removeprefix("stapel_")
    return Finding(
        str(subject.path),
        line,
        rule,
        f"management command '{subject.name}' is shipped twice: "
        f"{subject.dotted} (app '{subject.app}') and {other.dotted} "
        f"(app '{other.app}'). Django runs only the one whose app is listed "
        f"first in INSTALLED_APPS and drops the other silently — rename one; "
        f"a library command carries its module prefix "
        f"('{prefix}_{subject.name.removeprefix(prefix + '_')}')",
    )


def _between_packages(commands: list[Command]) -> Iterable[tuple[str, Command, Command]]:
    by_name: dict[str, list[Command]] = {}
    for command in commands:
        by_name.setdefault(command.name, []).append(command)
    for name in sorted(by_name):
        for first, second in combinations(by_name[name], 2):
            # Exactly one deferring alias hands over to the other command.
            if first.package != second.package and bool(first.alias_of) == bool(second.alias_of):
                yield "CMD001", first, second


def lint_project(
    project: Path,
    *,
    search_roots: Optional[list[Path]] = None,
    fleet: bool = False,
    notes: Optional[list[str]] = None,
    coverage: Optional[Coverage] = None,
) -> list[Finding]:
    project = project.resolve()
    if search_roots is None:
        search_roots = [project.parent]
    if coverage is None:
        coverage = Coverage()
    pairs: list[tuple[str, Command, Command]] = []
    own = project_name(project)

    if fleet:
        packages = visible_packages(search_roots) - {own}
        commands = package_commands(packages, search_roots)
        coverage.add(packages, commands, search_roots)
        if own:
            mine = commands_under(project, package=own)
            commands = mine + commands
            coverage.packages.add(own)
            coverage.package_commands.update(c.path for c in mine)
        pairs.extend(_between_packages(commands))
        if not coverage.packages:
            coverage.blind = True
            coverage.gaps.append("no stapel package is installed or checked out here")
    elif own:
        mine = commands_under(project, package=own)
        packages = visible_packages(search_roots) - {own}
        others = package_commands(packages, search_roots)
        coverage.add(packages, others, search_roots)
        if not coverage.packages:
            coverage.blind = True
            coverage.gaps.append("no other stapel package is installed or checked out here")
        coverage.packages.add(own)
        coverage.package_commands.update(c.path for c in mine)
        by_name: dict[str, list[Command]] = {}
        for command in others:
            by_name.setdefault(command.name, []).append(command)
        pairs.extend(
            ("CMD001", command, other)
            for command in mine
            for other in by_name.get(command.name, [])
            if bool(command.alias_of) == bool(other.alias_of)
        )
    else:
        roots = service_roots(project)
        everywhere = installed_by(project, search_roots)
        foreign = frozenset(everywhere | visible_packages(search_roots))
        host = commands_under(project, skip=foreign)
        coverage.host_commands.update(c.path for c in host)
        # Code outside every service directory is shared by all of them.
        services = roots or [project]
        shared = [c for c in host if not any(c.path.is_relative_to(r) for r in services)]
        named: set[str] = set()
        for service in services:
            packages = installed_by(service, search_roots)
            if service != project:
                packages |= installed_by_shared(project, services, search_roots)
            named |= packages
            library = package_commands(packages, search_roots)
            coverage.add(packages, library, search_roots)
            pairs.extend(_between_packages(library))
            by_name = {}
            for command in library:
                by_name.setdefault(command.name, []).append(command)
            local = [c for c in host if c.path.is_relative_to(service)] + shared
            pairs.extend(
                ("CMD002", command, other)
                for command in local
                for other in by_name.get(command.name, [])
                if not other.alias_of
            )
        for pkg in sorted(named - coverage.packages):
            coverage.gaps.append(f"{pkg} is not installed or checked out: not compared")
        if not named:
            coverage.gaps.append(
                "no stapel package found in requirements*.txt or INSTALLED_APPS"
            )
        coverage.blind = not coverage.packages

    if notes is not None:
        notes.append(coverage.summary())
        notes.extend(coverage.gaps)

    findings: list[Finding] = []
    seen: set[tuple[str, Path, Path]] = set()
    for rule, subject, other in pairs:
        key = (rule, subject.path, other.path)
        if key in seen:
            continue
        seen.add(key)
        finding = _finding(rule, subject, other)
        if finding is not None:
            findings.append(finding)
    return findings


def installed_by_shared(
    project: Path, services: list[Path], search_roots: list[Path]
) -> set[str]:
    """Packages declared at the project root, outside every service: they apply
    to all services."""
    pins = adoption_lint.parse_requirements(adoption_lint.find_requirements(project))
    settings_files = [
        path
        for path in _settings_files(project)
        if not any(path.is_relative_to(s) for s in services)
    ]
    apps, _ = adoption_lint.parse_settings(settings_files)
    names = [p.canon for p in pins] + [a.split(".")[0] for a in apps]
    packages = {
        adoption_lint.canon_dist(n) for n in names if adoption_lint.is_stapel_module(n)
    }
    for pkg in list(packages):
        packages |= composite_members(pkg, search_roots)
    return packages


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="stapel-command-lint",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "project_dir", nargs="?", default=".",
        help="Project or library directory to lint (default: .)",
    )
    parser.add_argument(
        "--workspace", action="append", default=[],
        help="Extra root to search for sibling stapel-<mod> checkouts "
             "(repeatable). The project's parent is always searched.",
    )
    parser.add_argument(
        "--fleet", action="store_true",
        help="Compare every visible stapel package with every other.",
    )
    parser.add_argument("--json", action="store_true", help="Machine output")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on warnings")
    args = parser.parse_args(argv)

    project = Path(args.project_dir)
    if not project.is_dir():
        print(f"Error: not a directory: {project}", file=sys.stderr)
        return 2

    search_roots = [project.resolve().parent] + [Path(w).resolve() for w in args.workspace]
    notes: list[str] = []
    coverage = Coverage()
    findings = lint_project(
        project, search_roots=search_roots, fleet=args.fleet, coverage=coverage
    )
    notes = [coverage.summary(), *coverage.gaps]

    if args.json:
        print(json.dumps(
            {
                "ok": not (args.strict and findings),
                "errors": 0,
                "warnings": len(findings),
                "findings": [asdict(f) for f in findings],
                "notes": notes,
                "compared": {
                    "package_commands": len(coverage.package_commands),
                    "packages": len(coverage.packages),
                    "host_commands": len(coverage.host_commands),
                    "nothing_to_compare": coverage.blind,
                },
            },
            indent=2, sort_keys=True,
        ))
    else:
        for gap in coverage.gaps:
            print(gap, file=sys.stderr)
        for finding in findings:
            print(finding)
        verdict = f"{len(findings)} warning(s)" if findings else (
            "nothing to compare against" if coverage.blind else "no collision"
        )
        print(f"stapel-command-lint: {coverage.summary()}: {verdict}")
    return 1 if args.strict and findings else 0


if __name__ == "__main__":
    sys.exit(main())
