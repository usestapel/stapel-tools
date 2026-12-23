"""``stapel-exposure-lint`` — a private name must not reach a public repository.

The rule
--------
The ``stapel-*`` libraries and the ``@stapel/*`` packages are open source; the
products built on them and the fleets that deploy them are private clients.
A client's name, domain or deploy path has no business in a library's
changelog, a docstring, a test fixture or a commit message — and yet that is
exactly where it lands, because the person filing a fix names the place they
found it. Twice now the fleet has had to scrub a client name out of published
trees (one of them by rewriting history), so the check is a gate rather than
a reminder.

Rules
-----
EXP001  (error) a private name appears in a file of a PUBLIC project, or in
        a file's NAME or path (see "Scope" for how a project is recognised).
EXP002  (error) a private name appears in the message of a commit that is
        not yet on any remote — ``--commits``; with ``--pushed``, in the
        message of a commit or an annotated tag being pushed. A published
        message cannot be un-published without rewriting history, which is
        why this runs BEFORE the push.
EXP003  (error, ``--strict``) the directory is not recognised as a project.
EXP004  (error) a private name appears in the name of a branch or a tag
        being pushed — ``--pushed`` only, see "Modes".
EXP000  (error) the private-names list resolved to zero names, or holds an
        entry nothing can match — the run checked nothing, and a green run
        out of zero names is not a pass, it is an unconfigured gate. See
        "The list" for when this fires.

What is matched
---------------
Text and names are reduced to one form before they are compared
(``stapel_tools.private_names``), so an entry is found whatever its case,
with separators inside it (space, hyphen, underscore, dot, line break), with
accents, full-width letters or zero-width characters, with Latin, Cyrillic
and Greek letters that look alike swapped in either direction, and behind
``\\uXXXX``, URL (``%20``) and HTML-entity escapes. A listed bare word covers
its domain (``client.example``) and its repositories (``client-fleet``).

NOT caught, so list the spelling as an entry of its own: transliterations
into another alphabet, two-word names written differently (abbreviated,
reordered). Not caught at all: ``\\xNN`` escapes, double URL-encoding,
base64, digits written for letters, commit author names and addresses, and
what the README lists under "Not caught".

What is scanned
---------------
Every file is read whole, however large; there is no size limit. Binary
files are skipped by rule: a suffix from a fixed list (images, fonts,
archives, compiled code, ``.mo``) or a NUL byte in the first 8192 bytes of a
file that is not UTF-16. Text that is not valid UTF-8 is scanned with the
undecodable bytes replaced. Directories of installed or built files
(``node_modules``, ``.venv``, ``dist``, ``build`` ...) are not opened. File
names are checked for all of these except, in the working tree, files inside
those directories. The summary line counts what was skipped. A symbolic link is
not followed: its name and the text of its target are checked, as git stores
them.

What cannot be read is not a pass. A file or directory without read permission
is exit 2 with ``--strict``, ``--require-names``, ``--commits`` and in CI, and a
count in the summary line otherwise. In a public project ``--pushed`` and
``--commits`` are exit 2 when git is missing, refuses the repository or cannot
read an object, and ``--commits`` outside a repository is too. In any other
repository, the modes above and ``--pushed`` are exit 2 when git cannot say where
it pushes. Pipes, sockets and devices are never opened; they are counted.

What a finding prints
---------------------
Never the name, the line, or anything that could contain them, because the
output ends in logs that are themselves public. A finding is a location, the
kind of object, and the hash of the list entry. A path, branch or tag that
itself holds a name is printed as a hash.

* The entry hash is the first 8 hex digits of the SHA-256 of the entry in its
  compared form. It is a pointer, not a secret: whoever guesses the name can
  confirm the guess, so keep it out of public issues.
* ``--local-detail`` adds the entry's position in the list and the matched
  line, for a person at a terminal. It is refused when ``CI`` is set.
* In CI (``CI`` or ``GITHUB_ACTIONS`` set) the output is one verdict line
  with counts: no locations and no hashes. Run the lint locally to see them.

The list
--------
The names are private too, so they live outside every repository:
``$STAPEL_PRIVATE_NAMES_FILE`` or ``~/.stapel/private-names`` — one name per
line, ``#`` comments allowed. A line starting with ``!`` is an EXCEPTION: a
longer token that merely contains a private name but is not one — a
dictionary word in another language, an option code from a public dataset
(``!acme-widget`` for a name ``acme``). A hit is dropped only when every
occurrence on the line sits inside an excepted token, and the exception lives
in the same owner-held file, never in a repository.

``$STAPEL_PRIVATE_NAMES_EXTRA_FILE`` may name a second list, in the same
format, of spelling variants. Set but missing, unreadable or empty, it fails
every run (EXP000).

With no list — the file absent, unreadable, or without a name — nothing can be
checked. What that does to the EXIT CODE depends on where it runs:

* ``--pushed`` and ``--commits`` (what hooks call), ``--strict``, ``--require-names``, and any
  run in CI: exit non-zero with ``EXP000``. A push that was not checked must
  not look like one that was.
* ``--pushed`` and ``--commits`` in a project classified PRIVATE (see "Scope":
  no remote of the ``usestapel`` organisation), outside CI and without the
  two flags: the banner, exit 0. The names belong there, so the missing list
  hid nothing. When git cannot name the remotes, it fails like the others.
* A local run over the working tree: a banner on stderr, exit 0. A developer
  without the owner's list is not blocked from using the rest of the tool.
* ``--allow-empty`` forces the local behaviour — an explicit, visible opt-out
  that a workflow or a person passes, never the default. It does nothing in
  the two hook modes, which have the opt-out below.

A contributor who does not have the list cannot change what a hook passes, so
hook mode has one opt-out: ``STAPEL_EXPOSURE_LINT_NO_LIST=contributor``. It
prints the banner and exits 0. It is ignored

* when a list is there: the names are checked as usual;
* when ``$STAPEL_PRIVATE_NAMES_FILE`` is set, or the default file exists but
  cannot be used: that is a broken setup, not an absent list;
* in CI, and with ``--require-names``;
* when ANY remote, whatever it is called, pushes to the ``usestapel``
  organisation, or git cannot say where the remotes push. A contributor's
  clone pushes to a fork only; whoever can push to the real repository needs
  the list. (A fork's clone that also fetches from the organisation gives that
  remote another push URL: ``git remote set-url --push upstream no-push``.)

The remotes are all it looks at: a push to a URL typed by hand is not seen. A
fork's changes are checked in CI and by the maintainer's push.

Checking the list itself
------------------------
A green run proves only that nothing LISTED was found. ``--selftest FILE``
turns that round: FILE names places known to hold a private name, and the run
fails unless the current list and engine flag every one of them. One per line,
``#`` comments allowed::

    ../old-notes/2024.md                 # a file, a directory or a .whl/.zip/.tar.gz/.tgz
    stapel-thing@1.2.3                   # tag v1.2.3 of the sibling checkout
    @stapel/thing-react@0.4.0            # that package at its tag in stapel-react

Paths are relative to FILE; sibling checkouts are looked for in
``$SIBLING_ROOT`` (default: the parent of the project directory). A fixture
that cannot be read is a failure, and so is a FILE without fixtures. Such a
file says where the names are, so it is as private as the list: keep it next to
it (``~/.stapel/exposure-selftest``), never in a repository. Results are
printed by line number of FILE.

Scope
-----
A project is recognised, in this order, by:

1. ``.stapel-visibility`` at the root, first word ``public`` or ``private`` —
   an explicit declaration for a repository no manifest describes (a
   generated example project, a docs repo);
2. ``pyproject.toml`` — public when ``name`` starts with ``stapel-``;
3. ``package.json`` — public when ``name`` starts with ``@stapel/`` and it is
   not ``private``; a monorepo is public when one of ``packages/*`` is;
4. ``settings.gradle.kts`` / ``settings.gradle`` — public when
   ``rootProject.name`` starts with ``stapel-``.

Those are files, and an edit to one must not switch the check off. So a
repository with ANY remote that fetches from or pushes to the ``usestapel``
organisation is public whatever its files say, ``.stapel-visibility: private``
included; the files can only add to that. The one exception is a private
repository mirrored into the organisation: ``git config --local
stapel.visibility private`` in that clone lets the files decide again. No commit
can carry it, it does not make a public manifest private, every run says that it
applies, and CI ignores it.

A recognised project that is not public (a client fleet, a studio checkout)
is where the names are SUPPOSED to be; the lint answers "not applicable"
there rather than failing a repository for containing its own name. A
directory none of these describe is NOT RECOGNISED, which is a different
answer: before 0.81.3 it read "not applicable" too, and a public Gradle
repository passed every push having checked nothing. Generated artifacts are not
skipped: ``docs/schema.json`` carries docstrings into the published wheel,
so a hit there is exactly the one that matters — fix the docstring and
regenerate.

Modes
-----
``stapel-exposure-lint [DIR] [--commits]``
    The working tree (EXP001) and, with ``--commits``, the messages of
    commits no remote holds (EXP002). For a person at a keyboard.

``stapel-exposure-lint [DIR] --pushed LOCAL_SHA [--remote REMOTE_SHA]``
    What is being PUSHED, and nothing else: EXP001 over the committed tree
    at ``LOCAL_SHA`` (read with ``git ls-tree``/``git cat-file``, including
    the ``pyproject.toml``/``package.json`` that decide whether the project
    is public), EXP002 over ``REMOTE_SHA..LOCAL_SHA`` — or, for a new branch
    (no ``--remote``, or the all-zero sha git passes), over the commits
    reachable from ``LOCAL_SHA`` that no remote holds. The filesystem is
    never read. This is the mode the generated ``.githooks/pre-push`` uses:
    two sessions sharing one worktree once had a peer's UNCOMMITTED files
    fail the other's push, because the hook scanned ``.`` — a pre-push hook
    judges the commits being pushed, never the working tree.

    For a new ref (no ``--remote``) the ref's NAME is checked too (EXP004).
    The hook's command line does not carry it, so every local branch and tag
    pointing at ``LOCAL_SHA`` is checked; ``--ref NAME`` (repeatable) names
    the refs instead, and is the only way to see a remote name that differs
    from the local one (``git push origin local:other``).

Every run also prints a NOTE (never a finding, never an exit code) when THIS
checkout's own ``.githooks/pre-push`` still hands the tool a directory. A note
rather than a rule because on the day it shipped 38 of the fleet's 39
repositories carried the old hook, and failing all of their pushes to say so
would have taught one thing only: ``--no-verify``.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
import zipfile
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional

from .private_names import EXTRA_ENV, Names, normalise

DEFAULT_LIST = Path.home() / ".stapel" / "private-names"
LIST_ENV = "STAPEL_PRIVATE_NAMES_FILE"
#: Set to "contributor", lets hook mode pass without a list. See "The list".
NO_LIST_ENV = "STAPEL_EXPOSURE_LINT_NO_LIST"

# A gate whose input is "whatever the environment handed it" must not read as
# green when that input is empty. CI unset the secret (STAPEL_PRIVATE_NAMES,
# translated by the workflow into $STAPEL_PRIVATE_NAMES_FILE) is exactly that
# case: zero names checked, zero findings, historically a silent pass.
_CI_ENV_VARS = ("CI", "GITHUB_ACTIONS")


def _public_log() -> bool:
    """Whether what is printed may be read by anybody: any CI at all."""
    return any(os.environ.get(v) for v in _CI_ENV_VARS)


def names_state(path: Optional[Path] = None) -> str:
    """Why the list resolved to zero names: missing | unreadable | empty |
    exceptions-only | variants-unusable. Only meaningful when it did."""
    if path is None and _extra_unusable():
        return "variants-unusable"
    path = path or list_path()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "missing"
    except (OSError, UnicodeError):
        return "unreadable"
    lines = [ln.split("#", 1)[0].strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    if lines and all(ln.startswith("!") for ln in lines):
        return "exceptions-only"
    return "empty"


def _empty_names_note() -> str:
    """The banner printed whenever the list resolves to zero names.

    Several lines on purpose: the one-line form scrolled past on a new
    machine and a whole push went out having checked zero names."""
    path = list_path()
    state = names_state(path)
    where = f"{path}" + ("" if os.environ.get(LIST_ENV) else f" (default; ${LIST_ENV} unset)")
    why = {
        "missing": "the file does not exist",
        "unreadable": "the file cannot be read",
        "empty": "the file holds no names",
        "exceptions-only": "the file holds only !exceptions, no names",
        "variants-unusable": f"the list of variants (${EXTRA_ENV}) is missing, "
                             "unreadable or empty",
    }[state]
    bar = "!" * 72
    return (
        f"{bar}\n"
        f"stapel-exposure-lint: checked 0 private names — NOTHING VERIFIED\n"
        f"  list: {where}\n"
        f"  why:  {why}\n"
        f"  A green run from here proves nothing. Restore the owner's list\n"
        f"  (one name per line) before pushing; a push refuses (EXP000).\n"
        f"  outside contributors without the list: set {NO_LIST_ENV}=contributor\n"
        f"{bar}"
    )


def _plain_names(names: Optional[list[str]]) -> list[str]:
    return [n for n in names or () if not n.startswith("!")]


_SKIP_DIRS = frozenset({
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".pytest_cache", ".ruff_cache", ".mypy_cache", "coverage", ".turbo",
})
_SKIP_SUFFIXES = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2",
    ".ttf", ".otf", ".pdf", ".zip", ".gz", ".whl", ".pyc", ".so", ".dylib",
    ".mo",
})
_BINARY_PROBE = 8192


def _text_of(raw: bytes) -> Optional[str]:
    """The text of a file, or None for a binary one (see "What is scanned")."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    if b"\0" in raw[:_BINARY_PROBE]:
        return None
    return raw.decode("utf-8", "replace")


def _binary_name(path: str) -> bool:
    return Path(path).suffix.lower() in _SKIP_SUFFIXES


class ScanError(RuntimeError):
    """The input could not be read, so there is no verdict."""


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    message: str
    level: str = "error"
    kind: str = ""
    entry: str = ""

    def __str__(self) -> str:
        tag = self.rule if self.level == "error" else f"{self.rule} warning"
        return f"{self.path}:{self.line}: [{tag}] {self.message}"

    def to_dict(self) -> dict:
        return {
            "path": self.path, "line": self.line, "rule": self.rule,
            "message": self.message, "level": self.level,
            "kind": self.kind, "entry": self.entry,
        }


FILE_CONTENT = "file content"
FILE_NAME = "file name"
COMMIT_MESSAGE = "commit message"
TAG_MESSAGE = "tag message"
REF_NAME = "branch or tag name"

_ADVICE = {
    FILE_CONTENT: "say 'a client' or 'a client fleet' instead (generated? fix "
                  "the source and regenerate)",
    FILE_NAME: "rename the file",
    COMMIT_MESSAGE: "reword it before the push (git commit --amend / rebase)",
    TAG_MESSAGE: "recreate the tag with another message before the push",
    REF_NAME: "a local branch or tag at the pushed commit; rename it before "
              "the push, or name the pushed ref with --ref",
}


def _digest(text: str, length: int) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:length]


def entry_hash(entry: str) -> str:
    """The printed pointer to a list entry; case and punctuation do not change it."""
    return _digest(normalise(entry), 8)


@lru_cache(maxsize=8)
def _matcher(names: tuple[str, ...]) -> Names:
    plain, exceptions = _split_names(list(names))
    return Names(plain, sorted(exceptions))


class Scan:
    """One run: the names, what was read, and what was found.

    ``details`` holds the matched text and is filled only for
    ``--local-detail``; it is not part of a :class:`Finding`, which other tools
    print and serialise."""

    def __init__(self, names: list[str], *, detail: bool = False) -> None:
        self.names = _matcher(tuple(names))
        self.detail = detail
        self.details: list[str] = []
        self.findings: list[Finding] = []
        self.counts: Counter = Counter()

    def _add(self, rule: str, kind: str, where: str, line: int, entry: int, text: str) -> None:
        digest = entry_hash(self.names.entries[entry])
        self.findings.append(Finding(
            where, line, rule,
            f"private name (list entry {digest}) in a {kind} — {_ADVICE[kind]}",
            kind=kind, entry=digest,
        ))
        if self.detail:
            self.details.append(f"entry {entry + 1} of the list: {text.strip()!r}")

    def text(self, rule: str, kind: str, where: str, text: str) -> None:
        """Check a text; ``where`` must already be safe to print."""
        found = self.names.find(text)
        lines = text.splitlines() if found and self.detail else []
        for line, entry in found:
            self._add(rule, kind, where, line, entry, lines[line - 1] if lines else "")

    def label(self, rule: str, kind: str, label: str) -> str:
        """Check a path or a ref name; return it in a form safe to print."""
        found = self.names.find(label)
        if not found:
            return label
        masked = f"<{kind} {_digest(label, 12)}>"
        self._add(rule, kind, masked, 0, found[0][1], label)
        return masked

    def file(self, path: str, raw: Optional[bytes]) -> None:
        """Check one file: its relative path and, unless binary, its content."""
        where = self.label("EXP001", FILE_NAME, path)
        text = None if raw is None else _text_of(raw)
        if text is None:
            self.counts["binary"] += 1
            return
        self.counts["files"] += 1
        self.text("EXP001", FILE_CONTENT, where, text)


def without_locations(findings: Iterable[Finding]) -> list[Finding]:
    """The findings as a public log may show them: one per rule and kind."""
    findings = list(findings)
    out = [f for f in findings if not f.kind]
    for (rule, kind), n in sorted(Counter((f.rule, f.kind) for f in findings if f.kind).items()):
        out.append(Finding(
            "<withheld>", 0, rule,
            f"{n} private name(s) in: {kind} — run stapel-exposure-lint locally for "
            "the locations", kind=kind,
        ))
    return out


# ---------------------------------------------------------------------------
# the private list
# ---------------------------------------------------------------------------


def list_path() -> Path:
    override = os.environ.get(LIST_ENV)
    return Path(override).expanduser() if override else DEFAULT_LIST


def _read_list(path: Path) -> Optional[list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    lines = (raw.split("#", 1)[0].strip().lower() for raw in text.splitlines())
    return list(dict.fromkeys(line for line in lines if line))


def _extra_unusable() -> bool:
    extra = os.environ.get(EXTRA_ENV)
    return bool(extra) and not _plain_names(_read_list(Path(extra).expanduser()))


def load_private_names(path: Optional[Path] = None) -> Optional[list[str]]:
    """The names, lower-cased and de-duplicated; None when there is no list.

    Without *path*: the configured list plus the list of variants, and None as
    well when a configured list of variants cannot be used."""
    if path is not None:
        return _read_list(path)
    names = _read_list(list_path())
    extra = os.environ.get(EXTRA_ENV)
    if not extra or names is None:
        return names
    if _extra_unusable():
        return None
    return list(dict.fromkeys([*names, *(_read_list(Path(extra).expanduser()) or ())]))


def _unmatchable(names: Optional[list[str]]) -> int:
    """Entries without a letter or a digit: the engine could never find them."""
    return sum(1 for n in _plain_names(names) if not normalise(n))


def _org_remote(project: Path, *, fetch: bool = True) -> Optional[bool]:
    """Whether any remote pushes to the organisation or, with *fetch*, fetches
    from it; None when git cannot say."""
    remotes = _git(project, ["remote"])
    if remotes is None:
        return None
    for name in remotes.decode("utf-8", "surrogateescape").splitlines():
        for push in ([["--push"], []] if fetch else [["--push"]]):
            url = _git(project, ["remote", "get-url", *push, "--all", name])
            if url is None:
                return None
            if re.search(rb"(?i)[:/]usestapel/", url):
                return True
    return False


def _in_a_repository(project: Path) -> bool:
    """Told from the files, for when git gives no answer."""
    project = project.resolve()
    return any(os.path.lexists(d / ".git") for d in (project, *project.parents))


def no_list_allowed(project: Path) -> bool:
    """Whether the contributor opt-out applies here. See "The list"."""
    return (
        os.environ.get(NO_LIST_ENV) == "contributor"
        and not _public_log()
        and not os.environ.get(LIST_ENV)
        and not os.environ.get(EXTRA_ENV)
        and names_state() == "missing"
        and _org_remote(project, fetch=False) is False
    )


# ---------------------------------------------------------------------------
# scope: is this a public project?
# ---------------------------------------------------------------------------


PUBLIC = "public"
PRIVATE = "private"
UNRECOGNISED = "unrecognised"

VISIBILITY_FILE = ".stapel-visibility"
GRADLE_SETTINGS = ("settings.gradle.kts", "settings.gradle")


@dataclass(frozen=True)
class Scope:
    """What the lint decided about a project, and from which file."""

    kind: str          # PUBLIC | PRIVATE | UNRECOGNISED
    source: str        # the file that decided it, or "" when nothing did
    note: str = ""     # what every run in this project must say

    @property
    def public(self) -> bool:
        return self.kind == PUBLIC


def _pyproject_name_of(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    m = re.search(r'(?m)^\s*name\s*=\s*["\']([^"\']+)["\']', text)
    return m.group(1) if m else None


def _package_json_is_public(text: Optional[str]) -> bool:
    if text is None:
        return False
    try:
        data = json.loads(text)
    except ValueError:
        return False
    if not isinstance(data, dict):
        return False
    name = data.get("name") or ""
    return name.startswith("@stapel/") and not data.get("private", False)


def _gradle_root_name_of(text: Optional[str]) -> Optional[str]:
    """``rootProject.name`` of a Gradle settings script (Kotlin or Groovy)."""
    if text is None:
        return None
    m = re.search(r'(?m)^\s*rootProject\.name\s*=\s*["\']([^"\']+)["\']', text)
    return m.group(1) if m else None


def _visibility_of(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    for raw in text.splitlines():
        word = raw.split("#", 1)[0].strip().lower()
        if word:
            return word if word in (PUBLIC, PRIVATE) else None
    return None


def classify(read, package_manifests: Iterable[str] = ()) -> Scope:
    """Decide the scope from *read* (relative path -> text or None).

    One function for the working tree and for a committed tree, so the two
    modes cannot disagree about what "public" means."""
    marker = read(VISIBILITY_FILE)
    if marker is not None:
        kind = _visibility_of(marker)
        if kind is not None:
            return Scope(kind, VISIBILITY_FILE)
    recognised = ""
    pyproject = read("pyproject.toml")
    if pyproject is not None:
        recognised = recognised or "pyproject.toml"
        name = _pyproject_name_of(pyproject)
        if name and name.startswith("stapel-"):
            return Scope(PUBLIC, "pyproject.toml")
    package = read("package.json")
    if package is not None:
        recognised = recognised or "package.json"
        if _package_json_is_public(package):
            return Scope(PUBLIC, "package.json")
    for manifest in package_manifests:
        text = read(manifest)
        if text is None:
            continue
        recognised = recognised or manifest
        if _package_json_is_public(text):
            return Scope(PUBLIC, manifest)
    for settings in GRADLE_SETTINGS:
        text = read(settings)
        if text is None:
            continue
        recognised = recognised or settings
        name = _gradle_root_name_of(text)
        if name and name.startswith("stapel-"):
            return Scope(PUBLIC, settings)
    if recognised:
        return Scope(PRIVATE, recognised)
    return Scope(UNRECOGNISED, "")


PRIVATE_BY_CONFIG = "scope: private by local git config stapel.visibility"


def _private_by_config(project: Path) -> bool:
    """The clone's own word that this is a private mirror. Only its config file
    counts, without what it includes: a tracked file could be included."""
    if _public_log():
        return False
    value = _git(project, ["config", "--local", "--no-includes", "--get", "stapel.visibility"])
    return value is not None and value.strip() == b"private"


def _widened(project: Path, scope: Scope) -> Scope:
    """The remote decides, the files only add: see "Scope"."""
    if not scope.public and _org_remote(project):
        if _private_by_config(project):
            return replace(scope, note=PRIVATE_BY_CONFIG)
        return Scope(PUBLIC, "a remote of the usestapel organisation")
    return scope


def _read(path: Path) -> Optional[str]:
    """The text of a manifest, None when there is none. One that is there but
    cannot be read decides nothing: a public project must not pass as private."""
    try:
        mode = path.stat().st_mode
        if stat.S_ISREG(mode):
            return path.read_bytes().decode("utf-8", "replace")
        if stat.S_ISDIR(mode):
            return None
        raise OSError("not a file")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return None
    except OSError:
        raise ScanError("a file that decides whether the project is public "
                        "cannot be read") from None


def _pyproject_name(project: Path) -> Optional[str]:
    return _pyproject_name_of(_read(project / "pyproject.toml"))


def _package_json_public(path: Path) -> bool:
    return _package_json_is_public(_read(path))


def project_scope(project: Path) -> Scope:
    packages = project / "packages"
    manifests = []
    try:
        manifests = sorted(f"packages/{p.name}/package.json" for p in packages.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        pass
    except OSError:
        raise ScanError("the packages directory cannot be read") from None
    return _widened(project, classify(lambda rel: _read(project / rel), manifests))


def is_public_project(project: Path) -> bool:
    """A ``stapel-*`` distribution, a public ``@stapel/*`` package (or a
    monorepo whose ``packages/*`` contain one), a ``stapel-*`` Gradle build,
    a directory that declares itself public in ``.stapel-visibility``, or a
    repository that pushes to the organisation."""
    return project_scope(project).public


def scope_note(scope: Scope) -> Optional[str]:
    """The note a non-public scope prints; None for a public one."""
    # a workspace package's directory may be named after the client
    source = "packages/*/package.json" if scope.source.startswith("packages/") else scope.source
    if scope.kind == PRIVATE:
        return (
            f"stapel-exposure-lint: not a public stapel project ({source}) "
            "— not applicable"
        )
    if scope.kind == UNRECOGNISED:
        return (
            "stapel-exposure-lint: NOT RECOGNISED — no .stapel-visibility, "
            "pyproject.toml, package.json or settings.gradle(.kts) here, so "
            "whether this tree is public was not decided and nothing was "
            f"checked. Declare it: echo public > {VISIBILITY_FILE} (or "
            "private). --strict refuses this state (EXP003)."
        )
    return None


# ---------------------------------------------------------------------------
# the scans
# ---------------------------------------------------------------------------


def _walk(root: Path, scan: Scan) -> Iterable[Path]:
    """Every file, and every symbolic link whatever it points at."""
    def unreadable(_: OSError) -> None:
        scan.counts["unreadable"] += 1

    for dirpath, dirnames, filenames in os.walk(root, onerror=unreadable):
        scan.counts["dirs"] += sum(1 for d in dirnames if d in _SKIP_DIRS and d != ".git")
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        links = [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]
        for fname in sorted(filenames + links):
            yield Path(dirpath) / fname


def _split_names(names: list[str]) -> tuple[list[str], set[str]]:
    """Private names and the ``!``-prefixed excepted tokens, separately."""
    plain = [n for n in names if not n.startswith("!")]
    exceptions = {n[1:] for n in names if n.startswith("!") and len(n) > 1}
    return plain, exceptions


def lint_tree(project: Path, names: list[str], *, scan: Optional[Scan] = None) -> list[Finding]:
    scan = scan or Scan(names)
    before = len(scan.findings)
    for path in _walk(project, scan):
        relative = path.relative_to(project).as_posix()
        raw = None
        link = path.is_symlink()
        if link or not _binary_name(relative):
            try:
                if not link and not stat.S_ISREG(path.lstat().st_mode):
                    # a pipe would block for ever; there is nothing git could store
                    scan.label("EXP001", FILE_NAME, relative)
                    scan.counts["special"] += 1
                    continue
                raw = os.fsencode(os.readlink(path)) if link else path.read_bytes()
            except OSError:
                scan.label("EXP001", FILE_NAME, relative)
                scan.counts["unreadable"] += 1
                continue
        scan.file(relative, raw)
    return scan.findings[before:]


#: NUL is the one byte a commit message cannot hold.
_LOG = ["log", "--no-show-signature", "--encoding=UTF-8", "--format=%H%x00%B%x00"]


def _parse_log(out: bytes) -> list[tuple[str, str]]:
    fields = out.decode("utf-8", "replace").split("\x00")
    commits = [(sha.strip(), body) for sha, body in zip(fields[::2], fields[1::2])]
    if fields[-1].strip() or not all(re.fullmatch("[0-9a-f]{40,64}", sha) for sha, _ in commits):
        raise ScanError("the list of commits cannot be understood")
    return commits


def _no_commits_yet(project: Path) -> bool:
    """Whether git works here and HEAD names a branch without a commit."""
    ref = (_git(project, ["symbolic-ref", "--quiet", "HEAD"]) or b"").decode(
        "utf-8", "surrogateescape").strip()
    if not ref or _git(project, ["rev-parse", "--verify", "--quiet", ref]) is not None:
        return False
    # a ref file git cannot read is a broken repository, not an empty one
    file = _git(project, ["rev-parse", "--git-path", ref])
    return file is not None and not os.path.lexists(project / os.fsdecode(file.rstrip(b"\n")))


def _unpushed_commits(project: Path) -> list[tuple[str, str]]:
    """``(sha, message)`` for commits on HEAD that no remote ref contains."""
    out = _git(project, [*_LOG, "HEAD", "--not", "--remotes"])
    if out is None:
        if _no_commits_yet(project):
            return []
        raise ScanError("the unpushed commits cannot be listed")
    return _parse_log(out)


def _lint_messages(commits: Iterable[tuple[str, str]], scan: Scan) -> list[Finding]:
    before = len(scan.findings)
    for sha, message in commits:
        scan.counts["commits"] += 1
        scan.text("EXP002", COMMIT_MESSAGE, f"commit {sha[:10]}", message)
    return scan.findings[before:]


def lint_commits(project: Path, names: list[str], *, scan: Optional[Scan] = None) -> list[Finding]:
    return _lint_messages(_unpushed_commits(project), scan or Scan(names))


# ---------------------------------------------------------------------------
# the pushed commits — the only honest input for a pre-push hook
# ---------------------------------------------------------------------------

ZERO_SHA = "0" * 40


def _is_zero(sha: Optional[str]) -> bool:
    return not sha or set(sha) == {"0"}


def _git(project: Path, args: list[str], *, stdin: bytes = b"") -> Optional[bytes]:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=project, input=stdin,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
            # what is pushed is the original object, not its local replacement
            env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return proc.stdout


def _tree_entries(project: Path, sha: str) -> list[tuple[str, str]]:
    """``(object id, path)`` of every file in the committed tree at *sha*."""
    out = _git(project, ["ls-tree", "-r", "-z", sha])
    if out is None:
        raise ScanError("the pushed tree cannot be read")
    entries = []
    for raw in out.split(b"\0"):
        meta, _, path = raw.partition(b"\t")
        fields = meta.split()
        if len(fields) == 3:
            entries.append((
                fields[2].decode() if fields[1] == b"blob" else "",  # else: a submodule
                path.decode("utf-8", "replace"),
            ))
    return entries


def _vendored(path: str) -> bool:
    return any(part in _SKIP_DIRS for part in path.split("/")[:-1])


def _tree_paths(project: Path, sha: str) -> list[str]:
    """Every path in the committed tree at *sha*, scannable ones only."""
    return [
        path for oid, path in _tree_entries(project, sha)
        if oid and not _vendored(path) and not _binary_name(path)
    ]


def _blob(project: Path, sha: str, path: str) -> str:
    """The text of a file known to be in the tree at *sha*."""
    out = _git(project, ["cat-file", "blob", f"{sha}:{path}"])
    if out is None:
        raise ScanError("a pushed file cannot be read")
    return out.decode("utf-8", "replace")


def _blobs(project: Path, oids: list[str]) -> Iterable[bytes]:
    """The blobs' contents in order, in one ``git cat-file --batch``."""
    if not oids:
        return
    buf = _git(project, ["cat-file", "--batch"], stdin="".join(f"{o}\n" for o in oids).encode())
    if buf is None:
        raise ScanError("the pushed files cannot be read")
    pos = 0
    for _ in oids:
        nl = buf.find(b"\n", pos)
        header = buf[pos:nl].split() if nl != -1 else []
        if len(header) != 3:  # "<object> missing", or a truncated answer
            raise ScanError("a pushed file cannot be read")
        size = int(header[2])
        yield buf[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1


def tree_scope(project: Path, sha: str, paths: Optional[list[str]] = None) -> Scope:
    """``project_scope`` decided from the committed tree, not from disk."""
    if paths is None:
        paths = _tree_paths(project, sha)
    known = set(paths)
    manifests = sorted(
        p for p in paths
        if p.startswith("packages/") and p.count("/") == 2
        and p.endswith("/package.json")
    )

    def read(rel: str) -> Optional[str]:
        return _blob(project, sha, rel) if rel in known else None

    return _widened(project, classify(read, manifests))


def is_public_tree(project: Path, sha: str, paths: Optional[list[str]] = None) -> bool:
    """``is_public_project`` decided from the committed tree, not from disk."""
    return tree_scope(project, sha, paths).public


def lint_tree_at(
    project: Path, sha: str, names: list[str], *, within: str = "",
    scan: Optional[Scan] = None,
) -> list[Finding]:
    """EXP001 over the committed tree at *sha*, or over its *within* directory."""
    scan = scan or Scan(names)
    before = len(scan.findings)
    readable = []
    for oid, path in _tree_entries(project, sha):
        if not path.startswith(within):
            continue
        if oid and not _vendored(path) and not _binary_name(path):
            readable.append((oid, path))
        else:
            scan.label("EXP001", FILE_NAME, path)
            scan.counts["binary" if not _vendored(path) else "vendored"] += 1
    for (_, path), raw in zip(readable, _blobs(project, [oid for oid, _ in readable])):
        scan.file(path, raw)
    return scan.findings[before:]


def _pushed_refs(project: Path, sha: str) -> list[str]:
    """Local branches and tags at *sha*: the names this push may publish."""
    out = _git(project, ["for-each-ref", "--points-at", sha, "--format=%(refname)",
                         "refs/heads", "refs/tags"])
    if out is None:
        raise ScanError("the branches and tags at the pushed commit cannot be listed")
    return out.decode("utf-8", "replace").splitlines()


def lint_refs(refs: Iterable[str], scan: Scan) -> list[Finding]:
    before = len(scan.findings)
    for ref in refs:
        scan.counts["refs"] += 1
        scan.label("EXP004", REF_NAME, re.sub(r"^refs/(heads|tags)/", "", ref))
    return scan.findings[before:]


def _range_commits(
    project: Path, local_sha: str, remote_sha: Optional[str] = None
) -> list[tuple[str, str]]:
    """``(sha, message)`` for the commits this push would publish."""
    # a new branch: everything on local_sha that no remote already holds
    unpushed = [*_LOG, local_sha, "--not", "--remotes"]
    if _is_zero(remote_sha):
        out = _git(project, unpushed)
    else:
        out = _git(project, [*_LOG, f"{remote_sha}..{local_sha}"])
        if out is None:
            # the remote sha is not an object here (a stale ref, a force-push
            # from elsewhere): fall back rather than check nothing
            out = _git(project, unpushed)
    if out is None:
        raise ScanError("the commits being pushed cannot be listed")
    return _parse_log(out)


def lint_pushed(
    project: Path,
    local_sha: str,
    remote_sha: Optional[str] = None,
    *,
    notes: Optional[list[str]] = None,
    names: Optional[list[str]] = None,
    scope: Optional[Scope] = None,
    refs: Optional[list[str]] = None,
    scan: Optional[Scan] = None,
) -> list[Finding]:
    """EXP001 over the committed tree at *local_sha*, EXP002 over the messages
    this push would publish, EXP004 over the names of new refs (or of *refs*).
    The working tree is never read."""
    project = project.resolve()
    if names is None:
        names = load_private_names()
    if scope is None:
        scope = tree_scope(project, local_sha)
    if notes is not None and scope.note:
        notes.append(scope.note)
    if not _plain_names(names):
        if notes is not None:
            notes.append(_empty_names_note())
        return []
    if not scope.public:
        if notes is not None:
            notes.append(scope_note(scope))
        return []
    scan = scan or Scan(names or [])
    lint_tree_at(project, local_sha, names or [], scan=scan)
    _lint_messages(_range_commits(project, local_sha, remote_sha), scan)
    kind = _git(project, ["cat-file", "-t", local_sha])
    tag = _git(project, ["cat-file", "tag", local_sha]) if kind and kind.strip() == b"tag" else b""
    if kind is None or tag is None:
        raise ScanError("the pushed tag cannot be read")
    if tag:
        body = tag.partition(b"\n\n")[2]
        scan.text("EXP002", TAG_MESSAGE, f"tag {local_sha[:10]}", body.decode("utf-8", "replace"))
    if refs is None and _is_zero(remote_sha):
        refs = _pushed_refs(project, local_sha)
    lint_refs(refs or [], scan)
    return scan.findings


#: A pre-push hook that hands this tool a DIRECTORY is scanning the working
#: tree — every untracked scratch file in the checkout, including another
#: session's. `--pushed <sha>` judges the commits being pushed instead. The
#: canonical hook is stapel_tools._library_templates.PRE_PUSH.
_WORKTREE_HOOK_RE = re.compile(
    r"^\s*stapel-exposure-lint(?![^\n]*--pushed\b)[ \t]+[^\s|&;]", re.MULTILINE
)


def stale_hook_note(project: Path) -> Optional[str]:
    """A note when THIS checkout's pre-push hook still scans the working tree.

    A note and not a finding, deliberately. On the day this shipped 38 of the
    fleet's 39 repositories carried the old hook, and turning every one of
    their pushes red to tell them so would have taught exactly one thing:
    ``--no-verify``. The note costs nothing, is printed on every run in the
    repository that has the problem, and names the one line to change.
    """
    hook = project / ".githooks" / "pre-push"
    try:
        text = hook.read_bytes().decode("utf-8", "replace")
    except OSError:
        return None
    if not _WORKTREE_HOOK_RE.search(text):
        return None
    return (
        "stapel-exposure-lint: .githooks/pre-push scans the WORKING TREE "
        "(`stapel-exposure-lint <dir>`), so an untracked file — a peer's, in a "
        "shared checkout — can fail a push that does not contain it. Use "
        "`--pushed \"$local_sha\" [--remote \"$remote_sha\"]` over the refs git "
        "names on stdin (stapel_tools._library_templates.PRE_PUSH)."
    )


def lint_project(
    project: Path,
    *,
    commits: bool = False,
    notes: Optional[list[str]] = None,
    names: Optional[list[str]] = None,
    scope: Optional[Scope] = None,
    scan: Optional[Scan] = None,
) -> list[Finding]:
    project = project.resolve()
    if names is None:
        names = load_private_names()
    if scope is None:
        scope = project_scope(project)
    if notes is not None and scope.note:
        notes.append(scope.note)
    if not _plain_names(names):
        if notes is not None:
            notes.append(_empty_names_note())
        return []
    if not scope.public:
        if notes is not None:
            notes.append(scope_note(scope))
        return []
    scan = scan or Scan(names or [])
    lint_tree(project, names or [], scan=scan)
    if commits:
        lint_commits(project, names or [], scan=scan)
    return scan.findings


# ---------------------------------------------------------------------------
# --selftest: does the list see what is known to exist?
# ---------------------------------------------------------------------------

_RELEASE = re.compile(r"^(@stapel/)?([A-Za-z0-9._-]+)(?:@|==)(\d[A-Za-z0-9.+-]*)$")


def _archive_members(path: Path) -> Iterable[tuple[str, bytes]]:
    raw = path.read_bytes()
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for info in archive.infolist():
                if not info.is_dir():
                    yield info.filename, archive.read(info)
        return
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive:
            if member.isfile() and (handle := archive.extractfile(member)) is not None:
                yield member.name, handle.read()


def _package_dir(checkout: Path, sha: str, name: str) -> Optional[str]:
    for path in _tree_paths(checkout, sha):
        if path.startswith("packages/") and path.count("/") == 2 and path.endswith("/package.json"):
            try:
                if json.loads(_blob(checkout, sha, path)).get("name") == name:
                    return path.removesuffix("package.json")
            except (ValueError, AttributeError):
                continue
    return None


def _scan_fixture(target: str, base: Path, siblings: Path, scan: Scan) -> Optional[str]:
    """Scan one fixture; the reason when it cannot be."""
    release = _RELEASE.match(target)
    if release:
        npm, name, version = release.groups()
        checkout = siblings / ("stapel-react" if npm else name)
        if not checkout.is_dir():
            return "no sibling checkout"
        tag = f"@stapel/{name}@{version}" if npm else f"v{version}"
        sha = _git(checkout, ["rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}"])
        if sha is None:
            return "no such tag in the sibling checkout"
        commit = sha.decode().strip()
        within = _package_dir(checkout, commit, f"@stapel/{name}") if npm else ""
        if within is None:
            return "no such package at that tag"
        lint_tree_at(checkout, commit, [], within=within, scan=scan)
        return None
    path = base / Path(target).expanduser()
    if path.is_dir():
        lint_tree(path, [], scan=scan)
    elif not path.is_file():
        return "no such file"
    elif path.name.endswith((".whl", ".zip", ".tar.gz", ".tgz")):
        for name, raw in _archive_members(path):
            scan.file(name, None if _binary_name(name) else raw)
    else:
        scan.text("EXP001", FILE_CONTENT, "", _text_of(path.read_bytes()) or "")
    return None


def selftest(fixtures: Path, names: list[str], siblings: Path) -> tuple[int, list[str]]:
    """``(fixtures checked, failures)``. Failures name lines of the file, never
    what is written there."""
    try:
        lines = fixtures.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return 0, ["the fixture file cannot be read"]
    checked, failures = 0, []
    for number, raw in enumerate(lines, 1):
        target = re.split(r"(?:^|\s)#", raw, maxsplit=1)[0].strip()
        if not target:
            continue
        checked += 1
        scan = Scan(names)
        try:
            problem = _scan_fixture(target, fixtures.parent, siblings, scan)
        except Exception:  # noqa: BLE001 — its text may be a member's name
            problem = "cannot be read"
        if problem:
            failures.append(f"fixture on line {number}: NOT CHECKED, {problem}")
        elif scan.counts["unreadable"]:
            failures.append(f"fixture on line {number}: NOT CHECKED, part of it cannot be read")
        elif not scan.findings:
            failures.append(
                f"fixture on line {number}: NOT FLAGGED — the list lacks a name "
                "(or a spelling) that is known to be there")
    if not checked:
        failures.append("the file holds no fixtures")
    return checked, failures


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


#: Short on purpose: hooks run `--help | grep -q -- '--strict'` under pipefail,
#: and a help text longer than the pipe's buffer fails there with EPIPE.
_HELP = """\
A private name must not reach a public repository.

  EXP000  the list has no usable names: nothing was checked
  EXP001  a private name in a file, or in a file's name or path
  EXP002  ... in a commit or tag message about to be published
  EXP003  (--strict) not recognised as a project
  EXP004  ... in the name of a branch or tag being pushed

The names are in $STAPEL_PRIVATE_NAMES_FILE or ~/.stapel/private-names, one per
line; `#` starts a comment, `!token` is an exception. Findings never show the
name; CI shows only counts. With --pushed or --commits a missing list is a
failure; contributors without it: STAPEL_EXPOSURE_LINT_NO_LIST=contributor.
Full description: README.md of stapel-tools, and the docstring of
stapel_tools.exposure_lint.
"""


def main(argv: Optional[list] = None) -> int:
    """The command. An unexpected error is reported by its type alone: its text
    and its traceback may hold what was scanned, or the list."""
    try:
        return _main(argv)
    except Exception as exc:  # noqa: BLE001
        print(f"stapel-exposure-lint: FAIL — internal error ({type(exc).__name__}); "
              "nothing was verified", file=sys.stderr)
        return 2


def _main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="stapel-exposure-lint",
        description=_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "project_dir", nargs="?", default=".",
        help="Project directory to lint (default: .)",
    )
    parser.add_argument(
        "--commits", action="store_true",
        help="Also check the messages of commits not yet on any remote (EXP002)",
    )
    parser.add_argument(
        "--pushed", metavar="LOCAL_SHA",
        help="Push mode: scan the committed tree at LOCAL_SHA (EXP001) and the "
             "messages of the commits this push publishes (EXP002). The "
             "working tree is never read — see the module docstring.",
    )
    parser.add_argument(
        "--remote", metavar="REMOTE_SHA",
        help="With --pushed: the sha the remote already holds. The all-zero "
             "sha (a new branch) means 'whatever no remote holds'.",
    )
    parser.add_argument(
        "--ref", metavar="NAME", action="append",
        help="With --pushed: a branch or tag name being pushed (repeatable). "
             "Default for a new ref: every local branch and tag at LOCAL_SHA.",
    )
    parser.add_argument("--json", action="store_true", help="Machine output")
    parser.add_argument(
        "--local-detail", action="store_true",
        help="Also print the matched line and the entry's position in the list. "
             "For a person at a terminal; refused when CI is set.",
    )
    parser.add_argument(
        "--selftest", metavar="FILE", type=Path,
        help="Check the list instead of the project: fail unless every place "
             "named in FILE, known to hold a private name, is flagged. FILE is "
             "private; see 'Checking the list itself'.",
    )
    parser.add_argument(
        "--require-names", action="store_true",
        help="Exit non-zero (EXP000) when the private-names list resolves to "
             "zero names — the CI default already does this; use this flag "
             "to get the same behaviour outside CI (e.g. to test the gate, "
             "or in a workflow that sets neither $CI nor $GITHUB_ACTIONS).",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="What hooks pass: --require-names, and also exit non-zero "
             "(EXP003) when the directory is not recognised as any project "
             "— see 'Scope' above.",
    )
    parser.add_argument(
        "--allow-empty", action="store_true",
        help="Exit 0 with a warning when the private-names list resolves to "
             "zero names, even in CI. An explicit opt-out of the CI default "
             "— never pass this to silence a secret you simply haven't set.",
    )
    args = parser.parse_args(argv)

    push = args.pushed is not None
    if push and not args.pushed.strip():
        parser.error("--pushed needs a commit; an empty one would check nothing")
    if args.remote and not push:
        parser.error("--remote requires --pushed")
    if args.ref and not push:
        parser.error("--ref requires --pushed")
    if args.local_detail and _public_log():
        parser.error("--local-detail prints private names and is refused in CI")
    if args.local_detail and args.json:
        parser.error("--local-detail is for a person; it does not go into --json")
    if args.selftest and (push or args.commits or args.json or args.allow_empty):
        parser.error("--selftest runs on its own")
    if args.commits and push:
        parser.error("--commits is the working-tree mode; --pushed covers EXP002")
    if (args.require_names or args.strict) and args.allow_empty:
        parser.error("--require-names/--strict and --allow-empty are mutually exclusive")

    project = Path(args.project_dir)
    if not project.is_dir():
        print("Error: not a directory", file=sys.stderr)
        return 2

    notes: list[str] = []
    hook_note = stale_hook_note(project)
    if hook_note is not None:
        notes.append(hook_note)
    names = load_private_names()
    if args.selftest:
        return _run_selftest(args.selftest, names, project)

    empty = not _plain_names(names)
    scan = Scan(names or [], detail=args.local_detail)
    try:
        if push:
            if _git(project, ["rev-parse", "--verify", "--quiet",
                              f"{args.pushed}^{{commit}}"]) is None:
                # a gate that cannot read the commit must say so, not pass
                print("Error: --pushed does not name a commit of this repository",
                      file=sys.stderr)
                return 2
            scope = tree_scope(project.resolve(), args.pushed)
            findings = lint_pushed(project, args.pushed, args.remote, notes=notes,
                                   names=names, scope=scope, refs=args.ref, scan=scan)
        else:
            scope = project_scope(project.resolve())
            findings = lint_project(project, commits=args.commits, notes=notes,
                                    names=names, scope=scope, scan=scan)
        gate = push or args.commits or args.strict or args.require_names or _public_log()
        if gate and not scope.public and _org_remote(project) is None and _in_a_repository(project):
            raise ScanError("git cannot say where this repository pushes")
    except ScanError as exc:
        print(f"stapel-exposure-lint: FAIL — {exc}; nothing was verified", file=sys.stderr)
        return 2

    findings = list(findings)
    broken = _unmatchable(names)
    if broken:
        findings.append(Finding(
            "<config>", 0, "EXP000",
            f"{broken} entry(ies) of the list hold no letter or digit and can never match",
        ))
    if empty:
        asked = args.require_names or args.strict or _public_log()
        if names_state() == "variants-unusable":
            required = True
        elif push or args.commits:
            required = args.require_names or not no_list_allowed(project)
            if scope.kind == PRIVATE and (scope.note or _org_remote(project) is False):
                # the names belong in such a project; only an explicit demand fails
                required = required and asked and not args.allow_empty
        else:
            required = asked and not args.allow_empty
        if required:
            findings.append(Finding(
                "<config>", 0, "EXP000",
                f"no private names configured ({names_state()} list"
                + ("" if _public_log() else f" at {list_path()}")
                + ") — the gate verified nothing",
            ))
    if scope.kind == UNRECOGNISED:
        if empty:
            # the names banner returned early; the scope still gets its say
            notes.append(scope_note(scope))
        if args.strict:
            findings.append(Finding(
                "<scope>", 0, "EXP003",
                "not recognised as a project — cannot tell whether this "
                f"tree is public; add {VISIBILITY_FILE} (public|private) "
                "or the manifest the project is built from",
            ))

    # an input that could not be read has no verdict
    blind = bool(scan.counts["unreadable"]) and (
        args.strict or args.require_names or args.commits or _public_log())
    verdict = _verdict(findings, scan, checked=scope.public and not empty, blind=blind)
    if args.json:
        shown = without_locations(findings) if _public_log() else findings
        print(json.dumps(
            {
                "ok": not findings and not blind,
                "errors": len(findings),
                "warnings": 0,
                "findings": [f.to_dict() for f in shown],
                "counts": dict(scan.counts),
                "notes": [] if _public_log() else notes,
            },
            indent=2, sort_keys=True, ensure_ascii=False,
        ))
    elif _public_log():
        print(verdict)
    else:
        for note in notes:
            print(note, file=sys.stderr)
        for finding in findings:
            print(finding)
        for detail in scan.details:
            print(f"  detail: {detail}")
        print(verdict, file=sys.stderr)
    return 2 if blind else 1 if findings else 0


def _run_selftest(fixtures: Path, names: Optional[list[str]], project: Path) -> int:
    if not _plain_names(names):
        print(f"stapel-exposure-lint --selftest: FAIL — EXP000, {names_state()} list",
              file=sys.stderr)
        return 1
    siblings = Path(os.environ.get("SIBLING_ROOT") or project.resolve().parent).expanduser()
    checked, failures = selftest(fixtures, names or [], siblings)
    if not _public_log():
        for failure in failures:
            print(failure)
    print(f"stapel-exposure-lint --selftest: {'FAIL' if failures else 'OK'} — "
          f"{checked} fixture(s), {len(failures)} failure(s)")
    return 1 if failures else 0


def _verdict(findings: list[Finding], scan: Scan, *, checked: bool,
             blind: bool = False) -> str:
    """One line that is safe in any log: rules, kinds and counts."""
    read = scan.counts
    parts = [f"{read['files']} files"]
    parts += [f"{read[k]} {label}" for k, label in (
        ("commits", "commit messages"), ("refs", "ref names"),
        ("binary", "binary files skipped"), ("vendored", "vendored files skipped"),
        ("dirs", "vendored directories skipped"), ("special", "pipes, sockets or devices skipped"), ("unreadable", "files or directories UNREADABLE"),
    ) if read[k]]
    hits = Counter((f.rule, f.kind) for f in findings if f.kind)
    reasons = [f"{f.rule} {f.message}" for f in findings if not f.kind]
    reasons += [f"{rule} {n} in {kind}" for (rule, kind), n in sorted(hits.items())]
    if blind:
        reasons.append("part of the input cannot be read, so there is no verdict")
    if reasons:
        state = "FAIL — " + "; ".join(reasons)
    else:
        state = "OK — 0 exposures" if checked else "NOT CHECKED (no list, or not a public project)"
    return f"stapel-exposure-lint: {state} [{', '.join(parts)}]"


if __name__ == "__main__":
    sys.exit(main())
