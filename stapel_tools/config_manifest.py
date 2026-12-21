"""
CONFIG.MD manifest — parse + aggregate (static-scaffold-and-config.md §2).

Two consumers share this module:

* the **advisor** (§1.2) asks ``aggregate_config_md(libs)`` for the union of
  the CONFIG.MD registries the selected stapel libs ship — that is the
  project's config surface, what it must ask the client for and what
  boot-smoke will check;
* ``assemble_scaffold`` (§1.3) writes that aggregate into the generated
  project's root ``CONFIG.MD`` and runs ``config_lint`` (CFG000–CFG007) over
  the result in its verify pass.

The format is the one ``stapel_core.config.get_config`` routes on — a GFM table
per ``## <owner>`` section:

    ## stapel-core
    | Key | Source | Purpose | Required | Default |
    |-----|--------|---------|----------|---------|
    | SECRET_KEY | vault | Django secret | yes | |

Source is one of three: ``env`` (process environment), ``vault`` (the
``stapel_core.secrets`` provider seam — for secrets), or ``settings`` (a
declared, non-secret constant that belongs in code — e.g. a rate card such as
stapel-agent's ``EMBEDDING_PRICES``: a reviewer should see it diffed in
settings.py, not folded into an env file). ``settings`` is refused on a key
that reads as a secret/credential (by name, or an explicit ``secret = true``
in an optional ``Secret`` column) — see ``_looks_secret`` / ``ConfigEntry.
is_secret``; declare those ``vault`` (or ``env`` if genuinely non-sensitive)
instead.

This module keeps its own parser (stapel-tools carries no runtime deps and must
install without stapel-core); the two parsers agree on the format by contract.

Per-module CONFIG.MD sweep of all ~19 libs is the NEXT wave — today only
stapel-core ships one. A lib without a CONFIG.MD is a reported gap
(``missing``), never a crash: the mechanism is here, the content follows.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

CONFIG_MD = "CONFIG.MD"
SOURCE_ENV = "env"
SOURCE_VAULT = "vault"
SOURCE_SETTINGS = "settings"
_SOURCES = (SOURCE_ENV, SOURCE_VAULT, SOURCE_SETTINGS)

_TRUTHY = {"yes", "y", "true", "1", "да", "required", "req"}
_NO_DEFAULT = {"", "-", "—", "–", "none", "n/a", "нет"}

# `source = settings` (a declared constant that belongs in code, e.g. a rate
# card — see EMBEDDING_PRICES) is refused when the key itself reads as a
# secret/credential: a name whose underscore-separated words hit this set.
# Whole-word match only ("SECRET" matches SECRET_KEY, not ASSEMBLYAI which
# has no such word) — deliberately broad (KEY, TOKEN) because the cost of a
# false positive is "declare it vault/env instead", not a leaked credential.
_SENSITIVE_NAME_WORDS = {
    "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "CREDENTIALS",
    "TOKEN", "KEY", "APIKEY", "PRIVATE",
}

# A certificate is a credential only as what the key names: its last word
# (TLS_CERT, SIGNING_CERTIFICATE), or the word before a file/PEM suffix
# (CLIENT_CERT_PATH, CERT_PEM). Anywhere else the word is domain vocabulary:
# a course's CERTIFICATE_NUMBER_PREFIX is a prefix, not a credential.
_CERT_WORDS = {"CERT", "CERTIFICATE"}
_FILE_SUFFIXES = {"FILE", "PATH", "PEM"}


def _looks_secret(key: str) -> bool:
    """True when ``key``'s underscore-separated words name a credential."""
    words = key.upper().split("_")
    if _SENSITIVE_NAME_WORDS & set(words):
        return True
    if words[-1] in _CERT_WORDS:
        return True
    return len(words) >= 2 and words[-1] in _FILE_SUFFIXES and words[-2] in _CERT_WORDS


class ConfigManifestError(Exception):
    """A CONFIG.MD row is malformed (unknown source, a secret-looking key
    declared ``source = settings``, …)."""


@dataclass
class ConfigEntry:
    key: str
    source: str
    purpose: str = ""
    required: bool = False
    default: Optional[str] = None
    owner: Optional[str] = None
    line: int = 0
    secret: bool = False
    namespace: Optional[str] = None
    # The cell text as written (pipe-unescaped, whitespace-trimmed) for the
    # columns whose parsed value drops decoration: a code-span wrapper on the
    # key/source, `yes`/`true`, a `—` default. The renderer writes the cell
    # back verbatim while it still parses to the entry's value.
    cells: dict[str, str] = field(default_factory=dict, repr=False, compare=False)

    @property
    def library_owned(self) -> bool:
        """A key owned by a stapel lib (read inside the lib) — exempt from the
        CFG003 'declared but never read in the project' rule."""
        return bool(self.owner) and self.owner.lower().startswith("stapel-")

    @property
    def is_secret(self) -> bool:
        """Explicit ``secret = true`` wins; otherwise the name heuristic."""
        return self.secret or _looks_secret(self.key)


# --- parsing ----------------------------------------------------------------


_UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")

# A section heading that NAMES AN OWNER — `## stapel-profiles`, `## project`,
# or an owner followed by a qualifier (`## stapel-classified — `STAPEL_...``).
# Every other heading is a SUB-SECTION of the owner above it, not a new owner.
#
# That distinction is the whole of D-CFG003/profiles: a lib CONFIG.MD is free
# to break its registry into prose sections (`## Corpora`, `## Ingest`) and to
# document a NESTED settings block under its own heading — stapel-profiles'
# ``## `STAPEL_PROFILES["CONTACTS"]` ``. The parser used to read any level-2
# heading as a new owner, so those rows came out owned by a string that is not
# a library: `library_owned` said False, and CFG003 called three keys the
# module reads itself ("REVEAL_PER_HOUR", "POLICIES", "OTP_PROVIDER") stale
# rows in every project that selects profiles. `regenerate_config_md` made the
# same mistake in the other direction — it preserved them as hand-authored
# "project" rows and stopped refreshing them from the lib.
_OWNER_HEADING = re.compile(r"^(stapel-[a-z0-9][a-z0-9-]*|project)(?:\s|$)")


def _heading_owner(heading: str) -> Optional[str]:
    """The owner a section heading names, or None when it is a sub-section."""
    match = _OWNER_HEADING.match(heading.strip().strip("`").strip())
    return match.group(1) if match else None


def _raw_cell(value: str) -> str:
    return value.replace("\\|", "|").strip()


def _unwrap_code(text: str) -> str:
    """Drop a code-span wrapper only when the whole cell is ONE span. A cell
    that merely starts or ends with a span (`` `a` — text``, ``text `a` ``)
    keeps both of its backticks."""
    if len(text) >= 2 and text[0] == "`" and text[-1] == "`" and "`" not in text[1:-1]:
        return text[1:-1].strip()
    return text


def _cell(value: str) -> str:
    return _unwrap_code(_raw_cell(value))


def _split_row(line: str) -> list[str]:
    parts = _UNESCAPED_PIPE.split(line.strip())
    # Border pipes yield a leading/trailing length-0 element; drop only those
    # (a genuinely empty cell between pipes carries at least a space).
    if parts and parts[0] == "":
        parts = parts[1:]
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return parts


def _is_separator_row(cells: list[str]) -> bool:
    stripped = [c.strip() for c in cells]
    return bool(stripped) and all(
        set(c) <= {"-", ":"} and "-" in c for c in stripped if c
    ) and any(c for c in stripped)


def _parse_bool(value: str) -> bool:
    return _cell(value).lower() in _TRUTHY


def _parse_default(value: str) -> Optional[str]:
    token = _cell(value)
    return None if token.lower() in _NO_DEFAULT else token


def parse_config_md(
    source: str | Path,
    *,
    path_label: str | None = None,
    bad_sources: list[tuple[int, str, str]] | None = None,
) -> list[ConfigEntry]:
    """Parse a CONFIG.MD (path or text) into an ordered list of entries.

    A row whose source is outside ``env|vault|settings`` raises
    ``ConfigManifestError`` — unless *bad_sources* is given, in which case the
    row is recorded there as ``(line, key, source)`` and skipped, so a linter
    can report every such row instead of stopping at the first.
    """
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8")
        label = path_label or str(source)
    elif isinstance(source, str) and "\n" not in source and source.upper().endswith(".MD"):
        p = Path(source)
        text = p.read_text(encoding="utf-8")
        label = path_label or str(p)
    else:
        text = str(source)
        label = path_label or "<config.md>"

    entries: list[ConfigEntry] = []
    owner: Optional[str] = None
    namespace: Optional[str] = None
    header: Optional[list[str]] = None
    col: dict[str, int] = {}

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            heading = line.lstrip("#").strip()
            if level == 1:
                owner = None
                namespace = None
            elif level == 2:
                named = _heading_owner(heading) if heading else None
                if named is not None:
                    owner, namespace = named, None
                else:
                    # A sub-section of whatever owner is open: the rows below
                    # still belong to that library. `owner` is deliberately NOT
                    # cleared — see _OWNER_HEADING.
                    namespace = heading or None
            else:
                namespace = heading or None
            header = None
            continue
        if not line.startswith("|"):
            header = None
            continue

        cells = _split_row(line)
        if _is_separator_row(cells):
            continue
        lowered = [c.strip().lower() for c in cells]
        if header is None:
            if "key" in lowered and "source" in lowered:
                header = lowered
                col = {name: i for i, name in enumerate(header)}
            continue

        def _get(name: str, _cells=cells, _col=col) -> str:
            i = _col.get(name)
            return _cells[i] if i is not None and i < len(_cells) else ""

        key = _cell(_get("key"))
        if not key:
            continue
        source_val = _cell(_get("source")).lower()
        if source_val not in _SOURCES:
            if bad_sources is not None:
                bad_sources.append((lineno, key, source_val))
                continue
            raise ConfigManifestError(
                f"{label}:{lineno}: config key {key!r} has source {source_val!r}; "
                f"expected one of {', '.join(_SOURCES)}."
            )
        cells = {
            name: _raw_cell(_get(name))
            for name in ("key", "source", "required", "default")
        }
        secret_val = _parse_bool(_get("secret"))
        if source_val == SOURCE_SETTINGS and (secret_val or _looks_secret(key)):
            reason = "is marked `secret = true`" if secret_val else "looks like a secret/credential by name"
            raise ConfigManifestError(
                f"{label}:{lineno}: config key {key!r} declares source "
                f"'settings' but {reason} — a secret cannot live in settings.py; "
                "declare it 'vault' (or 'env' for a non-sensitive override)."
            )
        entries.append(ConfigEntry(
            key=key,
            source=source_val,
            purpose=_raw_cell(_get("purpose")),
            required=_parse_bool(_get("required")),
            default=_parse_default(_get("default")),
            owner=owner,
            line=lineno,
            secret=secret_val,
            namespace=namespace,
            cells=cells,
        ))
    return entries


# --- lib CONFIG.MD location -------------------------------------------------


def _default_workspace_root() -> Path:
    """Directory the stapel-<lib> repos are siblings of (the stapel-tools
    checkout's parent in the workspace layout)."""
    return Path(__file__).resolve().parent.parent.parent


def locate_lib_config_md(lib: str, workspace_root: Path | None = None) -> Optional[Path]:
    """CONFIG.MD of ``stapel-<lib>``: a workspace sibling repo first, then the
    installed ``stapel_<lib>`` package directory. None when neither has one."""
    root = workspace_root or _default_workspace_root()
    sibling = root / f"stapel-{lib}" / CONFIG_MD
    if sibling.is_file():
        return sibling
    try:
        spec = importlib.util.find_spec(f"stapel_{lib.replace('-', '_')}")
    except (ImportError, ValueError, ModuleNotFoundError):
        spec = None
    if spec is not None and spec.submodule_search_locations:
        cand = Path(list(spec.submodule_search_locations)[0]) / CONFIG_MD
        if cand.is_file():
            return cand
    return None


# --- aggregation + rendering ------------------------------------------------


def collect_lib_entries(
    libs: Iterable[str], workspace_root: Path | None = None
) -> tuple[list[ConfigEntry], list[str]]:
    """Union of the selected libs' CONFIG.MD entries (owner defaulted to
    ``stapel-<lib>``) + the list of libs that ship no CONFIG.MD yet."""
    entries: list[ConfigEntry] = []
    missing: list[str] = []
    seen: set[tuple[Optional[str], Optional[str], str]] = set()
    for lib in libs:
        path = locate_lib_config_md(lib, workspace_root)
        if path is None:
            missing.append(lib)
            continue
        for entry in parse_config_md(path):
            if entry.owner is None:
                entry.owner = f"stapel-{lib}"
            # Keyed by (owner, sub-section, key): two libraries' knobs of one
            # name are two knobs, each resolved in its own STAPEL_<MOD>
            # (listings' and reviews' ALLOW_ANONYMOUS_WRITES, five libraries'
            # SCOPE_PROVIDER). Keyed by name alone, the second lib's row was
            # dropped from the project registry. A row re-documented under the
            # SAME owner is still written once (first wins).
            ident = (entry.owner, entry.namespace, entry.key)
            if ident in seen:
                continue
            seen.add(ident)
            entries.append(entry)
    return entries, missing


def _canonical_required(cell: str) -> str:
    return "yes" if _parse_bool(cell) else "no"


def _canonical_default(cell: str) -> str:
    return _parse_default(cell) or ""


def _written(entry: ConfigEntry, name: str, value: str, parse) -> str:
    """The cell text for column ``name``: the text the entry was parsed from
    while it still means ``value``, otherwise the canonical ``value``."""
    raw = entry.cells.get(name)
    if raw is not None and parse(raw) == value:
        return raw.replace("|", "\\|")
    return value.replace("|", "\\|")


def render_config_md(entries: Iterable[ConfigEntry], *, title: str = "CONFIG.MD") -> str:
    """Render entries back to a CONFIG.MD, grouped by owner (declaration order
    preserved within and across owners)."""
    entries = list(entries)
    lines = [
        f"# {title}",
        "",
        "Generated config registry (static-scaffold-and-config.md §2): one row",
        "per key, its source (`env` = process environment; `vault` = the",
        "`stapel_core.secrets` provider seam; `settings` = a declared, non-secret",
        "constant that belongs in code, e.g. a rate card), purpose, whether it is",
        "required, and its default. `get_config(key)` routes reads here; the",
        "`config-lint` gate (CFG000-CFG007) keeps this file and the settings in sync.",
        "",
    ]
    order: list[str] = []
    # owner -> sub-section (None = the owner's own table) -> rows, both in
    # declaration order. A lib that documents a nested settings block keeps it
    # nested here instead of having its members flattened into the module's
    # table, where `REVEAL_PER_HOUR` would read as a top-level knob.
    by_owner: dict[str, dict[Optional[str], list[ConfigEntry]]] = {}
    for entry in entries:
        owner = entry.owner or "project"
        if owner not in by_owner:
            by_owner[owner] = {}
            order.append(owner)
        by_owner[owner].setdefault(entry.namespace, []).append(entry)

    def _table(rows: list[ConfigEntry]) -> None:
        lines.append("| Key | Source | Purpose | Required | Default |")
        lines.append("|-----|--------|---------|----------|---------|")
        for e in rows:
            key = _written(e, "key", e.key, _cell)
            source = _written(e, "source", e.source, lambda c: _cell(c).lower())
            req = _written(e, "required", "yes" if e.required else "no", _canonical_required)
            default = _written(e, "default", e.default or "", _canonical_default)
            purpose = (e.purpose or "").replace("|", "\\|")
            lines.append(f"| {key} | {source} | {purpose} | {req} | {default} |")
        lines.append("")

    for owner in order:
        sections = by_owner[owner]
        lines.append(f"## {owner}")
        lines.append("")
        if None in sections:
            _table(sections[None])
        for namespace, rows in sections.items():
            if namespace is None:
                continue
            # Level 3: a sub-section never reads back as a new owner, whichever
            # heading text the lib chose.
            lines.append(f"### {namespace}")
            lines.append("")
            _table(rows)
    return "\n".join(lines).rstrip() + "\n"


def aggregate_config_md(
    libs: Iterable[str],
    workspace_root: Path | None = None,
    *,
    title: str = "CONFIG.MD",
    extra_entries: Iterable[ConfigEntry] = (),
) -> tuple[str, list[str]]:
    """Aggregate the CONFIG.MD of the selected libs (+ optional project-owned
    ``extra_entries``) into one rendered CONFIG.MD. Returns (text, missing_libs)."""
    entries, missing = collect_lib_entries(libs, workspace_root)
    covered = {e.key for e in entries}
    for extra in extra_entries:
        if extra.key not in covered:
            entries.append(extra)
            covered.add(extra.key)
    return render_config_md(entries, title=title), missing


# --- regeneration (pre-commit hook, §57 owner directive item 8) ------------


def libs_from_existing_config_md(project_dir: Path) -> list[str]:
    """Recover the lib list a project's CONFIG.MD was generated against, from
    its own ``## stapel-<lib>`` section headers — self-describing, works
    regardless of whether the project wires libs via git submodules or pip
    (only the pip path leaves a trace in requirements.txt, submodules don't).
    ``"core"`` sorts first (cosmetic; matches create_project's own ordering
    convention of "core always first")."""
    path = project_dir / CONFIG_MD
    if not path.is_file():
        return []
    entries = parse_config_md(path)
    libs = {
        e.owner.removeprefix("stapel-")
        for e in entries
        if e.owner and e.owner.startswith("stapel-")
    }
    ordered = sorted(libs - {"core"})
    return (["core"] if "core" in libs else []) + ordered


def regenerate_config_md(
    project_dir: Path,
    libs: list[str] | None = None,
    workspace_root: Path | None = None,
) -> tuple[str, list[str]]:
    """Re-run the SAME aggregation ``assemble_scaffold`` used at generation
    time, against a project that already exists — the pre-commit
    regeneration hook's engine (§57 owner directive item 8), also reusable
    standalone (``stapel-config-manifest``).

    ``libs`` defaults to whatever :func:`libs_from_existing_config_md` finds
    in the project's own committed CONFIG.MD (self-describing — no need to
    re-pass ``--libs`` on every run). Any row NOT owned by a ``stapel-<lib>``
    section (i.e. hand-authored "project"-owned rows — a human's CFG002 fix,
    or a project-specific key) is preserved VERBATIM from the currently
    committed file, not re-derived from an AST scan — so a human's purpose
    text for a project-local key survives regeneration; only the
    lib-sourced sections get refreshed against each lib's current CONFIG.MD.
    """
    project_dir = Path(project_dir).resolve()
    existing_path = project_dir / CONFIG_MD
    existing_entries = parse_config_md(existing_path) if existing_path.is_file() else []
    if libs is None:
        libs = libs_from_existing_config_md(project_dir)
    project_entries = [
        e for e in existing_entries if not (e.owner or "").startswith("stapel-")
    ]
    return aggregate_config_md(
        libs,
        workspace_root,
        title=f"CONFIG.MD — {project_dir.name}",
        extra_entries=project_entries,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="stapel-config-manifest",
        description=(
            "Regenerate a project's root CONFIG.MD from its libs' own "
            "CONFIG.MD registries (the same aggregation stapel-assemble runs "
            "at generation time) — the engine behind the pre-commit "
            "config-manifest-check hook (§57 owner directive item 8)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "project_dir", nargs="?", default=".",
        help="Project directory (default: .) — must already have a CONFIG.MD, "
             "unless --libs is given explicitly.",
    )
    parser.add_argument(
        "--libs", nargs="*", default=None, metavar="LIB",
        help="Libs to aggregate (default: recovered from the project's own "
             "CONFIG.MD '## stapel-<lib>' section headers).",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="Do not write — exit 1 if regenerating would change the file "
             "(drift: a lib's CONFIG.MD changed since this project was "
             "generated/last regenerated). Exit 0 when already up to date.",
    )
    args = parser.parse_args(argv)

    project = Path(args.project_dir)
    if not project.is_dir():
        print(f"Error: not a directory: {project}", file=sys.stderr)
        return 2

    existing_path = project / CONFIG_MD
    if not existing_path.is_file() and args.libs is None:
        print(
            f"Error: no {CONFIG_MD} at {project} and no --libs given — "
            "nothing to regenerate against",
            file=sys.stderr,
        )
        return 2

    text, missing = regenerate_config_md(project, args.libs)
    if missing:
        print(
            f"stapel-config-manifest: gap — no {CONFIG_MD} yet for: "
            f"{', '.join(missing)} (per-module sweep in progress)",
            file=sys.stderr,
        )

    existing_text = existing_path.read_text(encoding="utf-8") if existing_path.is_file() else None

    if args.check:
        if existing_text == text:
            print(f"{CONFIG_MD} is up to date.")
            return 0
        print(
            f"{CONFIG_MD} is STALE — a lib's CONFIG.MD changed since this "
            f"project last regenerated. Run 'stapel-config-manifest {project}' "
            "(no --check) to refresh, then commit the result.",
            file=sys.stderr,
        )
        return 1

    if existing_text == text:
        print(f"{CONFIG_MD} already up to date — nothing to write.")
        return 0
    existing_path.write_text(text, encoding="utf-8")
    print(f"Regenerated {existing_path} — review and commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
