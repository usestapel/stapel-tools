"""
stapel-cdn-lint — a CDN ref is stored in a ``CdnRef*`` field, nowhere else.

Why this exists
---------------
stapel-cdn is a reference counter with a collector: every upload nobody
claims is destroyed ``UNCLAIMED_TTL_HOURS`` after it became unreferenced.
Before stapel-core 0.105.0 a module that stored a ref had to register the
claim by hand, and the hand-written registration came in four dialects and
was forgotten everywhere else: a host project lost every post photo 48 hours
after upload because the posts library never claimed, and the profiles
library claimed the avatar on one write path of four. The write of a ref and
the registration of its claim were two statements in two places, and nothing
connected them.

stapel-core 0.105.0 made the field type own the claim
(``CdnRefField`` / ``CdnRefListField`` + ``cdn_claim = CdnClaim(...)``, see
``stapel_core.django.cdn.claims``). These rules are the static half of the
guard: they find a ref stored any other way.

The rules
---------
CDN001 (error) **a ref stored outside the type.** A model field whose class
    is a plain ``CharField`` / ``TextField`` / ``JSONField`` / ``ArrayField``
    and (a) whose name is in the media vocabulary
    (``stapel_core.django.cdn.claims.MEDIA_FIELD_NAMES``, read from the
    installed core without importing Django), or (b) whose ``help_text`` or
    adjoining comment says "cdn", or (c) whose ``validators=`` name a CDN-ref
    validator, or that is assigned, in the same package, from a value a
    CDN-ref validator checked. A field that legitimately holds something else
    is declared on the model, with a reason, in
    ``CDN_EXEMPT_FIELDS = {"image": "external catalogue URL snapshot"}`` — the
    same attribute the boot check ``stapel_core.cdn.E003`` reads. An empty
    reason is itself a CDN001 error.
CDN002 (error) **hand-rolled registration.** A call to ``sync_cdn_refs``, or
    the comm name ``"cdn.refs_sync"`` / ``"cdn.ref.sync"`` as a string (a
    ``call(...)`` argument or a setting the module calls through), outside
    stapel-core and stapel-cdn. The field is the only caller; a second mechanism is how
    the four dialects appeared.
CDN003 (error) **a write that bypasses the field.** ``.update(<field>=...)``,
    ``.bulk_update(..., [<field>, ...])`` and ``._raw_delete(...)`` whose
    receiver resolves to a claim model of the package, where ``<field>`` is a
    ref field or a field the claim's ``watch`` / ``entity_id`` read, and raw
    SQL (UPDATE / DELETE / INSERT / TRUNCATE) naming a claim model's table.
    The sanctioned forms are ``claims.update(queryset, ...)`` /
    ``claims.bulk_update(objs, fields)``, or a ``claims.resync(...)`` later in
    the same function. Migrations are read too; a data migration older than
    the app's adoption of the field type is history (it ran against a plain
    column; the bootstrap ``cdn_claims_sync`` re-asserts what it wrote).
CDN004 (error) **a claim without a proof.** A model with ``CdnRef*`` fields
    whose ``cdn_claim`` has no ``proof=``, or whose ``proof`` node id does not
    resolve to a test function that uses
    ``stapel_cdn.testing.sweep_survival`` (directly or through a helper in the
    same test module).
CDN005 (warning) **default identity in a library.** A library model whose
    claim relies on the derived ``service`` / ``entity_type``, or states them
    but no test pins the key. Renaming the model or the app then orphans
    every claim written under the old key, silently.

What these rules cannot see
---------------------------
Refs inside a field with a neutral name and no hint (a ``body`` with embedded
refs) — ``manage.py cdn_claims_audit`` walks real rows for those. A dynamic
``.update(**kwargs)``, a queryset handed across packages, ``update`` through a
related manager — the runtime guard (``UntrackedCdnRefWrite``) refuses the
plain-value forms. Whether the proof test asserts anything — the
``assert_every_claim_proven`` session finalizer of stapel-cdn counts that.

There is no ``# noqa`` for these rules: ``CDN_EXEMPT_FIELDS`` with a reason is
the only waiver, and it is shared with the boot check.

Exit codes: 0 clean (warnings allowed), 1 errors present, 2 usage errors.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

#: Fallback copy of ``stapel_core.django.cdn.claims.MEDIA_FIELD_NAMES`` for an
#: environment without stapel-core >= 0.105.0. ``tests/test_cdn_lint.py``
#: holds it equal to the installed core's, so the copy cannot drift silently.
_MEDIA_FIELD_NAMES_FALLBACK = frozenset({
    "attachment", "attachments",
    "avatar",
    "banner",
    "carousel_icon", "catalog_icon",
    "cover", "cover_image", "cover_media_id",
    "gallery",
    "icon",
    "image", "images",
    "logo",
    "media_id", "media_ids",
    "og_image",
    "photo", "photos",
    "picture", "pictures",
    "thumbnail",
})

#: The class attribute a model declares its exemptions in (core's EXEMPT_ATTR).
EXEMPT_ATTR = "CDN_EXEMPT_FIELDS"

#: Field types that hold refs and own the claim.
REF_FIELD_TYPES = frozenset({
    "CdnRefField", "CdnRefListField", "CdnImageField", "CdnImageListField",
})

#: Plain storage a ref must not live in.
PLAIN_FIELD_TYPES = frozenset({"CharField", "TextField", "JSONField", "ArrayField"})

#: The two distributions that own the mechanism (CDN002 does not apply there).
OWNER_DISTRIBUTIONS = frozenset({"stapel-core", "stapel-cdn"})

#: Comm names of the hand-rolled registration (Function and event).
SYNC_NAMES = frozenset({"cdn.refs_sync", "cdn.ref.sync"})

#: Where ``SYNC_NAMES`` is defined: in this one file of this one distribution
#: the names are the rule's vocabulary, not a registration.
VOCABULARY_HOME = ("stapel-tools", "stapel_tools/cdn_lint.py")

SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", "site-packages",
}

#: Directories whose code may write untracked on purpose (a test asserting the
#: runtime guard refuses ``.update()``), so CDN002/CDN003 do not read them.
TEST_DIRS = {"tests", "test", "testing"}

_CDN_WORD_RE = re.compile(r"\bcdn\b", re.IGNORECASE)
_CDN_VALIDATOR_RE = re.compile(r"(validate\w*cdn|cdn\w*valid)", re.IGNORECASE)


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    message: str
    level: str = "error"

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


# ---------------------------------------------------------------------------
# the vocabulary — one fact, owned by stapel-core
# ---------------------------------------------------------------------------


def _core_claims_source() -> Optional[Path]:
    """``stapel_core/django/cdn/claims.py`` of the installed core, located
    without importing it (importing stapel_core.django pulls in Django)."""
    try:
        spec = importlib.util.find_spec("stapel_core")
    except (ImportError, ValueError):
        return None
    if spec is None or not spec.submodule_search_locations:
        return None
    for root in spec.submodule_search_locations:
        candidate = Path(root) / "django" / "cdn" / "claims.py"
        if candidate.is_file():
            return candidate
    return None


def _frozenset_literal(tree: ast.Module, name: str) -> Optional[frozenset]:
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            continue
        value = node.value
        if isinstance(value, ast.Call) and value.args:
            value = value.args[0]
        if isinstance(value, (ast.Set, ast.List, ast.Tuple)):
            items = [e.value for e in value.elts if isinstance(e, ast.Constant)]
            if items and all(isinstance(i, str) for i in items):
                return frozenset(items)
    return None


def media_field_names() -> tuple[frozenset, str]:
    """``(names, source)``: core's ``MEDIA_FIELD_NAMES`` when an installed
    stapel-core carries it, else the fallback copy."""
    source = _core_claims_source()
    if source is not None:
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            tree = None
        names = _frozenset_literal(tree, "MEDIA_FIELD_NAMES") if tree else None
        if names:
            return names, str(source)
    return _MEDIA_FIELD_NAMES_FALLBACK, "stapel_tools.cdn_lint (fallback copy)"


# ---------------------------------------------------------------------------
# reading the tree
# ---------------------------------------------------------------------------


def _python_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root).parts
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel):
            continue
        yield path


def _rel(project: Path, path: Path) -> str:
    try:
        return str(path.relative_to(project))
    except ValueError:
        return str(path)


def _is_test_path(project: Path, path: Path) -> bool:
    rel = path.relative_to(project).parts
    return (
        any(part in TEST_DIRS for part in rel[:-1])
        or rel[-1].startswith("test_")
        or rel[-1] == "conftest.py"
    )


def _is_migration(path: Path) -> bool:
    return path.parent.name == "migrations"


def _call_name(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return ""


def _imports(tree: ast.Module) -> dict[str, str]:
    """``{local name: source module}`` for ``from X import Y [as Z]``."""
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                out[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return out


def _django_field_type(call: ast.Call, imports: dict[str, str]) -> Optional[str]:
    """The Django model field class a call constructs, or ``None`` when the
    call is not a model field (a serializer / form field shares the name)."""
    func = call.func
    if isinstance(func, ast.Attribute):
        name = func.attr
        base = func.value
        base_name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", "")
        if name in REF_FIELD_TYPES:
            return name
        if name in PLAIN_FIELD_TYPES and base_name in {"models", "fields", "postgres"}:
            return name
        return None
    if isinstance(func, ast.Name):
        name = func.id
        origin = imports.get(name, "")
        if origin:
            name = origin.rsplit(".", 1)[-1]
        if name in REF_FIELD_TYPES:
            return name
        if name in PLAIN_FIELD_TYPES and origin.startswith(("django.db", "django.contrib.postgres")):
            return name
    return None


def _kwarg(call: ast.Call, name: str) -> Optional[ast.expr]:
    for kw in call.keywords:
        if kw.arg == name:
            return kw.value
    return None


def _const_str(node: Optional[ast.expr]) -> Optional[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _string_text(node: Optional[ast.expr]) -> str:
    """Every string constant inside *node* (``_("...")``, concatenations)."""
    if node is None:
        return ""
    return " ".join(
        n.value for n in ast.walk(node)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    )


@dataclass
class ModelField:
    name: str
    type: str
    line: int
    call: ast.Call
    comment: str = ""
    owner: str = ""


@dataclass
class ModelInfo:
    name: str
    path: Path
    line: int
    fields: dict[str, ModelField] = field(default_factory=dict)
    bases: list[str] = field(default_factory=list)
    abstract: bool = False
    exempt: Optional[dict[str, Optional[str]]] = None
    exempt_line: int = 0
    claim: Optional[ast.Call] = None
    claim_line: int = 0
    app_label: Optional[str] = None
    db_table: Optional[str] = None
    inherited_from: list[str] = field(default_factory=list)

    def ref_fields(self) -> list[str]:
        return [f.name for f in self.fields.values() if f.type in REF_FIELD_TYPES]

    def claim_kw(self, name: str) -> Optional[ast.expr]:
        return _kwarg(self.claim, name) if self.claim is not None else None

    def tracked_fields(self) -> set[str]:
        tracked = set(self.ref_fields())
        watch = self.claim_kw("watch")
        if isinstance(watch, (ast.Tuple, ast.List, ast.Set)):
            tracked.update(e.value for e in watch.elts if isinstance(e, ast.Constant))
        elif _const_str(watch):
            tracked.add(_const_str(watch))
        entity_id = _const_str(self.claim_kw("entity_id"))
        if entity_id:
            tracked.add(entity_id)
            if entity_id.endswith("_id"):
                tracked.add(entity_id[:-3])
        return tracked


def _comment_near(lines: list[str], start: int, end: int) -> str:
    """Comments on the statement's own lines and the comment block above it."""
    out: list[str] = []
    for i in range(start - 1, min(end, len(lines))):
        if "#" in lines[i]:
            out.append(lines[i].split("#", 1)[1])
    i = start - 2
    while i >= 0 and lines[i].strip().startswith("#"):
        out.append(lines[i].strip()[1:])
        i -= 1
    return " ".join(out)


def _dict_literal(node: ast.expr) -> Optional[dict[str, Optional[str]]]:
    if not isinstance(node, ast.Dict):
        return None
    out: dict[str, Optional[str]] = {}
    for key, value in zip(node.keys, node.values):
        k = _const_str(key)
        if k is None:
            continue
        if isinstance(value, ast.Constant):
            out[k] = value.value if isinstance(value.value, str) else None
        else:
            out[k] = "<expression>"  # a computed reason is a reason
    return out


def _parse_models(path: Path, tree: ast.Module, text: str) -> list[ModelInfo]:
    imports = _imports(tree)
    lines = text.splitlines()
    models: list[ModelInfo] = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        info = ModelInfo(
            name=node.name, path=path, line=node.lineno,
            bases=[
                b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "")
                for b in node.bases
            ],
        )
        for stmt in node.body:
            if isinstance(stmt, ast.ClassDef) and stmt.name == "Meta":
                for meta in stmt.body:
                    if not isinstance(meta, ast.Assign):
                        continue
                    for target in meta.targets:
                        if not isinstance(target, ast.Name):
                            continue
                        if target.id == "abstract" and isinstance(meta.value, ast.Constant):
                            info.abstract = bool(meta.value.value)
                        elif target.id == "app_label":
                            info.app_label = _const_str(meta.value)
                        elif target.id == "db_table":
                            info.db_table = _const_str(meta.value)
                continue
            if isinstance(stmt, ast.AnnAssign):
                targets, value = [stmt.target], stmt.value
            elif isinstance(stmt, ast.Assign):
                targets, value = stmt.targets, stmt.value
            else:
                continue
            if len(targets) != 1 or not isinstance(targets[0], ast.Name) or value is None:
                continue
            name = targets[0].id
            if name == EXEMPT_ATTR:
                info.exempt = _dict_literal(value) or {}
                info.exempt_line = stmt.lineno
                continue
            if not isinstance(value, ast.Call):
                continue
            if name == "cdn_claim" and _call_name(value) == "CdnClaim":
                info.claim = value
                info.claim_line = stmt.lineno
                continue
            ftype = _django_field_type(value, imports)
            if ftype:
                info.fields[name] = ModelField(
                    name, ftype, stmt.lineno, value,
                    _comment_near(lines, stmt.lineno, stmt.end_lineno or stmt.lineno),
                    owner=node.name,
                )
        if info.fields or info.claim is not None or info.exempt is not None:
            models.append(info)
    return models


@dataclass
class Package:
    project: Path
    distribution: Optional[str]
    files: dict[Path, tuple[ast.Module, str]]
    models: list[ModelInfo]
    app_labels: dict[Path, str]

    def claim_models(self) -> list[ModelInfo]:
        """Concrete models that hold refs: ``CdnRef*`` fields, or a declared
        ``cdn_claim`` (refs living in ``extra_refs`` only)."""
        return [
            m for m in self.models
            if not m.abstract and (m.ref_fields() or m.claim is not None)
        ]

    def app_label_for(self, model: ModelInfo) -> Optional[str]:
        if model.app_label:
            return model.app_label
        for directory in [model.path.parent, *model.path.parent.parents]:
            if directory in self.app_labels:
                return self.app_labels[directory]
            if directory == self.project:
                break
        return model.path.parent.name if model.path.parent != self.project else None


def _app_label_of_appsconfig(tree: ast.Module) -> Optional[str]:
    label = name = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and any(
            (b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "")) == "AppConfig"
            for b in node.bases
        ):
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                    target = stmt.targets[0]
                    if isinstance(target, ast.Name) and target.id == "label":
                        label = _const_str(stmt.value)
                    elif isinstance(target, ast.Name) and target.id == "name":
                        name = _const_str(stmt.value)
    if label:
        return label
    return name.rsplit(".", 1)[-1] if name else None


def _distribution(project: Path) -> Optional[str]:
    """``stapel-<lib>`` for a library checkout (no ``manage.py``), else None."""
    if (project / "manage.py").is_file():
        return None
    pyproject = project / "pyproject.toml"
    if not pyproject.is_file():
        return None
    try:
        text = pyproject.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r'(?m)^\s*name\s*=\s*["\']([^"\']+)["\']', text)
    if not match:
        return None
    name = match.group(1).strip().lower().replace("_", "-")
    return name if name.startswith("stapel-") else None


def load_package(project: Path) -> Package:
    files: dict[Path, tuple[ast.Module, str]] = {}
    models: list[ModelInfo] = []
    app_labels: dict[Path, str] = {}
    for path in _python_files(project):
        try:
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text, filename=str(path))
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            continue
        files[path] = (tree, text)
        if path.name == "apps.py":
            label = _app_label_of_appsconfig(tree)
            if label:
                app_labels[path.parent] = label
        if _is_migration(path) or _is_test_path(project, path):
            continue
        models.extend(_parse_models(path, tree, text))
    package = Package(project, _distribution(project), files, models, app_labels)
    _inherit_abstract_fields(package)
    return package


def _inherit_abstract_fields(package: Package) -> None:
    """A concrete subclass of an abstract holder in the same package holds
    its ref fields (core registers the subclass, not the abstract base)."""
    by_name = {m.name: m for m in package.models}
    for model in package.models:
        if model.abstract:
            continue
        seen: set[str] = set()
        stack = list(model.bases)
        while stack:
            base = by_name.get(stack.pop())
            if base is None or base.name in seen or not base.abstract:
                continue
            seen.add(base.name)
            for name, f in base.fields.items():
                model.fields.setdefault(name, f)
            if model.claim is None and base.claim is not None:
                model.claim, model.claim_line = base.claim, base.claim_line
            if model.exempt is None and base.exempt is not None:
                model.exempt = base.exempt
            model.inherited_from.append(base.name)
            stack.extend(base.bases)


# ---------------------------------------------------------------------------
# CDN001 — a ref stored outside the type
# ---------------------------------------------------------------------------


def _validated_assignments(package: Package) -> dict[str, tuple[Path, int]]:
    """``{attribute name: (file, line)}`` assigned, in some function of the
    package, from a value a CDN-ref validator checked in that same function."""
    out: dict[str, tuple[Path, int]] = {}
    for path, (tree, _text) in package.files.items():
        if _is_test_path(package.project, path) or _is_migration(path):
            continue
        for func in ast.walk(tree):
            if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            validated: set[str] = set()
            for node in ast.walk(func):
                if isinstance(node, ast.Call) and _CDN_VALIDATOR_RE.search(_call_name(node)):
                    for arg in node.args:
                        if isinstance(arg, ast.Name):
                            validated.add(arg.id)
            if not validated:
                continue
            for node in ast.walk(func):
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name) \
                        and node.value.id in validated:
                    for target in node.targets:
                        if isinstance(target, ast.Attribute):
                            out.setdefault(target.attr, (path, node.lineno))
                        elif isinstance(target, ast.Subscript) and _const_str(target.slice):
                            out.setdefault(_const_str(target.slice), (path, node.lineno))
                if isinstance(node, ast.Call):
                    for kw in node.keywords:
                        if kw.arg and isinstance(kw.value, ast.Name) and kw.value.id in validated:
                            out.setdefault(kw.arg, (path, node.lineno))
    return out


def check_ref_outside_type(package: Package, vocabulary: frozenset) -> list[Finding]:
    findings: list[Finding] = []
    validated = _validated_assignments(package)
    for model in package.models:
        rel = _rel(package.project, model.path)
        exempt = model.exempt or {}
        for name, reason in exempt.items():
            if reason is None or not str(reason).strip():
                findings.append(Finding(
                    rel, model.exempt_line, "CDN001",
                    f"{model.name}.{EXEMPT_ATTR}[{name!r}] has no reason. An exemption "
                    f"states what the column holds instead of CDN refs (e.g. "
                    f"\"external catalogue URL snapshot\"); an empty one exempts "
                    f"nothing — write the reason, or store the value in a "
                    f"CdnRefField / CdnRefListField.",
                ))
        for f in model.fields.values():
            if f.type not in PLAIN_FIELD_TYPES or f.name in exempt:
                continue
            if f.owner != model.name:
                continue  # reported on the abstract base that declares it
            why = _why_media(f, vocabulary, validated, package)
            if not why:
                continue
            kind = "CdnRefListField" if f.type in {"JSONField", "ArrayField"} else "CdnRefField"
            findings.append(Finding(
                rel, f.line, "CDN001",
                f"{model.name}.{f.name} is a plain {f.type} that {why}. A CDN ref "
                f"stored outside the claiming type is reaped by the CDN sweep 48 h "
                f"after upload. Fix: declare it as `{kind}` (from "
                f"stapel_core.django.cdn) with a `cdn_claim = CdnClaim(service=..., "
                f"entity_type=..., proof=...)` on the model — the column does not "
                f"change, the migration is an AlterField with no DDL. If it holds "
                f"something else, say so: `{EXEMPT_ATTR} = {{{f.name!r}: \"<what it "
                f"holds>\"}}`.",
            ))
    return findings


#: ``<kind>/<64 hex>``: the shortest hash ref stapel-cdn issues.
MIN_REF_LENGTH = 66


def _can_hold_ref(f: ModelField) -> bool:
    """Whether the column can store a hash ref at all. A hint ("cdn" in the
    help text) on an enum or a short column describes a discriminator, not a
    ref (``avatar_source`` = "file / url / gravatar / cdn")."""
    if _kwarg(f.call, "choices") is not None:
        return False
    max_length = _kwarg(f.call, "max_length")
    if isinstance(max_length, ast.Constant) and isinstance(max_length.value, int):
        return max_length.value >= MIN_REF_LENGTH
    return True


def _why_media(f: ModelField, vocabulary: frozenset, validated: dict, package: Package) -> str:
    if f.name in vocabulary:
        return "is named in the media vocabulary (MEDIA_FIELD_NAMES)"
    if not _can_hold_ref(f):
        return ""
    help_text = _string_text(_kwarg(f.call, "help_text")) + " " + _string_text(
        _kwarg(f.call, "verbose_name")
    )
    if _CDN_WORD_RE.search(help_text):
        return "says it holds a CDN value in its help_text"
    if _CDN_WORD_RE.search(f.comment):
        return "says it holds a CDN value in its comment"
    validators = _kwarg(f.call, "validators")
    if validators is not None:
        for node in ast.walk(validators):
            name = node.id if isinstance(node, ast.Name) else (
                node.attr if isinstance(node, ast.Attribute) else ""
            )
            if name and _CDN_VALIDATOR_RE.search(name):
                return f"is validated by the CDN-ref validator {name}"
    if f.name in validated:
        where, line = validated[f.name]
        return (
            f"is assigned a value checked by a CDN-ref validator "
            f"({_rel(package.project, where)}:{line})"
        )
    return ""


# ---------------------------------------------------------------------------
# CDN002 — hand-rolled registration
# ---------------------------------------------------------------------------


def check_hand_rolled(package: Package) -> list[Finding]:
    if package.distribution in OWNER_DISTRIBUTIONS:
        return []
    findings: list[Finding] = []
    for path, (tree, _text) in package.files.items():
        if _is_test_path(package.project, path):
            continue
        rel = _rel(package.project, path)
        defines_names = (package.distribution, Path(rel).as_posix()) == VOCABULARY_HOME
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and _call_name(node) == "sync_cdn_refs":
                what = "sync_cdn_refs(...)"
            elif (
                isinstance(node, ast.Constant) and isinstance(node.value, str)
                and node.value in SYNC_NAMES
                and not defines_names
            ):
                # The call itself, or the comm name parked in a setting the
                # module later calls (``"MEDIA_REFS_FUNCTION": "cdn.refs_sync"``).
                what = f"the comm name {node.value!r}"
            else:
                continue
            findings.append(Finding(
                rel, node.lineno, "CDN002",
                f"{what} registers a CDN claim by hand. Since stapel-core 0.105.0 the "
                f"field type owns the claim, and a second mechanism is how the four "
                f"dialects (and the forgotten write paths) appeared. Fix: store the "
                f"ref in a CdnRefField / CdnRefListField with `cdn_claim = "
                f"CdnClaim(...)` on the model and delete this call; a backfill is "
                f"`manage.py cdn_claims_sync`, a queryset write is "
                f"`claims.update(queryset, ...)`.",
            ))
    return findings


# ---------------------------------------------------------------------------
# CDN003 — writes that bypass the field
# ---------------------------------------------------------------------------


def _adoption_migration(directory: Path, package: Package) -> Optional[str]:
    """Name of the first migration in *directory* that mentions a ref type."""
    names = sorted(
        p.name for p in package.files
        if p.parent == directory and p.name[:1].isdigit()
    )
    for name in names:
        _tree, text = package.files[directory / name]
        if any(t in text for t in REF_FIELD_TYPES):
            return name
    return None


def _receiver_root(node: ast.expr, aliases: dict[str, str]) -> Optional[str]:
    """The model a ``X.objects.filter(...).update`` chain starts from."""
    while True:
        if isinstance(node, ast.Call):
            node = node.func
        elif isinstance(node, ast.Attribute):
            node = node.value
        elif isinstance(node, ast.Subscript):
            node = node.value
        else:
            break
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    return None


def _aliases(func: ast.AST, model_names: set[str]) -> dict[str, str]:
    """Local names bound to a claim model or to a queryset of one:
    ``Post = apps.get_model("posts", "Post")``, ``qs = Post.objects.filter()``."""
    out: dict[str, str] = {}
    for node in ast.walk(func):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        value = node.value
        if isinstance(value, ast.Call) and _call_name(value) == "get_model":
            consts = [_const_str(a) for a in value.args]
            model = consts[-1] if consts and consts[-1] else None
            if model and "." in model:
                model = model.rsplit(".", 1)[-1]
            if model in model_names:
                out[target.id] = model
                continue
        root = _receiver_root(value, out)
        if root in model_names and root != target.id:
            out[target.id] = root
    return out


def _sql_pattern(tables: Iterable[str]) -> Optional[re.Pattern]:
    tables = sorted(set(tables))
    if not tables:
        return None
    alt = "|".join(re.escape(t) for t in tables)
    return re.compile(
        rf"\b(update|delete\s+from|insert\s+into|truncate(\s+table)?)\s+[\"`]?({alt})\b",
        re.IGNORECASE,
    )


def _functions(tree: ast.Module) -> list[ast.AST]:
    funcs: list[ast.AST] = [
        n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    return funcs + [tree]


def _resync_after(func: ast.AST, line: int) -> bool:
    for node in ast.walk(func):
        if isinstance(node, ast.Call) and _call_name(node) == "resync" and node.lineno >= line:
            return True
    return False


def _string_list(node: Optional[ast.expr]) -> Optional[list[str]]:
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return None


def check_bypassing_writes(package: Package) -> list[Finding]:
    claim_models = package.claim_models()
    if not claim_models:
        return []
    tracked = {m.name: m.tracked_fields() for m in claim_models}
    tables: dict[str, str] = {}
    for model in claim_models:
        label = package.app_label_for(model)
        table = model.db_table or (f"{label}_{model.name.lower()}" if label else None)
        if table:
            tables[table] = model.name
    sql = _sql_pattern(tables)
    adoption: dict[Path, Optional[str]] = {}
    findings: list[Finding] = []
    sanctioned = (
        "Fix: `from stapel_core.django.cdn import claims` and write through "
        "`claims.update(queryset, ...)` / `claims.bulk_update(objs, fields)` (they "
        "read the old sets, write, and publish the diffs), or save the instances, "
        "or end the function with `claims.resync(queryset)`."
    )
    for path, (tree, _text) in package.files.items():
        if _is_test_path(package.project, path):
            continue
        if _is_migration(path):
            if path.parent not in adoption:
                adoption[path.parent] = _adoption_migration(path.parent, package)
            first = adoption[path.parent]
            if first is None or path.name < first:
                continue  # history: ran against a plain column, before the claim
        rel = _rel(package.project, path)
        seen: set[tuple[int, str]] = set()
        for func in _functions(tree):
            aliases = _aliases(func, set(tracked))
            for node in ast.walk(func):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                method = node.func.attr
                if method not in {"update", "bulk_update", "_raw_delete"}:
                    continue
                model = _receiver_root(node.func.value, aliases)
                if model not in tracked:
                    continue
                if (node.lineno, method) in seen:
                    continue
                if method == "_raw_delete":
                    hit = ["<rows>"]
                    detail = f"{model}._raw_delete() deletes rows without signals"
                elif method == "update":
                    names = [kw.arg for kw in node.keywords if kw.arg in tracked[model]]
                    if not names:
                        continue
                    f_expr = [
                        kw.arg for kw in node.keywords
                        if kw.arg in names and isinstance(kw.value, ast.Call)
                        and _call_name(kw.value) == "F"
                    ]
                    hit = names
                    detail = (
                        f"{model} queryset .update({', '.join(n + '=…' for n in names)})"
                        + (" with an F() expression (no runtime guard sees it)" if f_expr else "")
                    )
                else:
                    fields = _string_list(node.args[1] if len(node.args) > 1 else _kwarg(node, "fields"))
                    hit = [n for n in (fields or []) if n in tracked[model]]
                    if not hit:
                        continue
                    detail = f"{model} .bulk_update(..., {hit!r})"
                if _resync_after(func, node.lineno):
                    continue
                seen.add((node.lineno, method))
                findings.append(Finding(
                    rel, node.lineno, "CDN003",
                    f"{detail} writes a field the CDN claim reads, past the field's "
                    f"pre_save and the model signals: the stored refs change and no "
                    f"claim is published, so the media is reaped 48 h later. "
                    f"{sanctioned}",
                ))
        if sql is None:
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            match = sql.search(node.value)
            if not match:
                continue
            findings.append(Finding(
                rel, node.lineno, "CDN003",
                f"raw SQL writes the claim model table {match.group(3)!r} "
                f"({tables.get(match.group(3), '?')}); no field, signal or runtime "
                f"guard sees it. {sanctioned}",
            ))
    return findings


# ---------------------------------------------------------------------------
# CDN004 — a claim without a proof
# ---------------------------------------------------------------------------


def _find_function(tree: ast.Module, parts: list[str]) -> Optional[ast.AST]:
    scope: list[ast.stmt] = tree.body
    found: Optional[ast.AST] = None
    for part in parts:
        found = None
        for node in scope:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                    and node.name == part:
                found = node
                break
        if found is None:
            return None
        scope = getattr(found, "body", [])
    return found if isinstance(found, (ast.FunctionDef, ast.AsyncFunctionDef)) else None


def _mentions_sweep_survival(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and sub.id == "sweep_survival":
            return True
        if isinstance(sub, ast.Attribute) and sub.attr == "sweep_survival":
            return True
    return False


def _uses_sweep_survival(tree: ast.Module, func: ast.AST) -> bool:
    if _mentions_sweep_survival(func):
        return True
    helpers = {
        n.name: n for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    called = {
        n.func.id for n in ast.walk(func)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    return any(name in helpers and _mentions_sweep_survival(helpers[name]) for name in called)


def _resolve_proof(package: Package, model: ModelInfo, node_id: str) -> Optional[str]:
    """``None`` when *node_id* resolves to a test using ``sweep_survival``,
    else the reason it does not."""
    file_part, _, rest = node_id.partition("::")
    parts = [p.split("[", 1)[0] for p in rest.split("::") if p]
    if not file_part or not parts:
        return f"{node_id!r} is not a pytest node id (`tests/test_x.py::test_name`)"
    candidates = [package.project / file_part]
    for directory in [model.path.parent, *model.path.parent.parents]:
        candidates.append(directory / file_part)
        if directory == package.project:
            break
    target = next((c for c in candidates if c.is_file()), None)
    if target is None:
        return f"{file_part} does not exist"
    entry = package.files.get(target)
    if entry is None:
        try:
            entry = (ast.parse(target.read_text(encoding="utf-8")), "")
        except (OSError, SyntaxError, UnicodeDecodeError):
            return f"{file_part} does not parse"
    tree = entry[0]
    func = _find_function(tree, parts)
    if func is None:
        return f"{'::'.join(parts)} is not defined in {file_part}"
    if not _uses_sweep_survival(tree, func):
        return (
            f"{'::'.join(parts)} does not use stapel_cdn.testing.sweep_survival, so it "
            f"never runs the real sweep against the claim"
        )
    return None


def check_proof(package: Package) -> list[Finding]:
    findings: list[Finding] = []
    for model in package.claim_models():
        rel = _rel(package.project, model.path)
        fix = (
            "Fix: add a test that writes through the module's own public path inside "
            "`with stapel_cdn.testing.sweep_survival() as media:` and calls "
            "`media.assert_survives(ref)`, and name it in "
            "`cdn_claim = CdnClaim(..., proof=\"tests/test_cdn_claims.py::test_...\")`."
        )
        if model.claim is None:
            findings.append(Finding(
                rel, model.line, "CDN004",
                f"{model.name} holds CDN refs ({', '.join(model.ref_fields()) or 'extra_refs'}) but "
                f"declares no `cdn_claim`, so nothing proves its refs survive the "
                f"sweep. {fix}",
            ))
            continue
        proof = _const_str(model.claim_kw("proof"))
        if not proof:
            findings.append(Finding(
                rel, model.claim_line, "CDN004",
                f"{model.name}.cdn_claim has no `proof=`. {fix}",
            ))
            continue
        problem = _resolve_proof(package, model, proof)
        if problem:
            findings.append(Finding(
                rel, model.claim_line, "CDN004",
                f"{model.name}.cdn_claim proof {proof!r} does not resolve: {problem}. "
                f"{fix}",
            ))
    return findings


# ---------------------------------------------------------------------------
# CDN005 — default identity in a library
# ---------------------------------------------------------------------------


def _tests_text(package: Package) -> str:
    return "\n".join(
        text for path, (_tree, text) in package.files.items()
        if _is_test_path(package.project, path)
    )


def check_identity(package: Package) -> list[Finding]:
    if package.distribution is None or package.distribution in OWNER_DISTRIBUTIONS:
        return []
    findings: list[Finding] = []
    tests = None
    for model in package.claim_models():
        rel = _rel(package.project, model.path)
        service = _const_str(model.claim_kw("service"))
        entity_type = _const_str(model.claim_kw("entity_type"))
        if not service or not entity_type:
            findings.append(Finding(
                rel, model.claim_line or model.line, "CDN005",
                f"{model.name}'s CDN claim relies on the derived identity "
                f"(app label / model name). Renaming either orphans every claim "
                f"written under the old key. Fix: state it — `cdn_claim = "
                f"CdnClaim(service=\"<app>\", entity_type=\"<model>\", ...)` — and pin "
                f"it in a test: `assert claims.claim_key(obj) == (\"<app>\", "
                f"\"<model>\", str(obj.pk))`.",
                "warning",
            ))
            continue
        if tests is None:
            tests = _tests_text(package)
        pinned = re.search(
            rf"[\"']{re.escape(service)}[\"']\s*,\s*[\"']{re.escape(entity_type)}[\"']"
            rf"|{re.escape(service)}/{re.escape(entity_type)}/",
            tests,
        )
        if not pinned:
            findings.append(Finding(
                rel, model.claim_line, "CDN005",
                f"{model.name}'s claim identity ({service!r}, {entity_type!r}) is "
                f"stated but no test pins it, so an edit to the declaration orphans "
                f"every claim written under the old key with the suite green. Fix: "
                f"`assert claims.claim_key(obj) == ({service!r}, {entity_type!r}, "
                f"str(obj.pk))` in the module's tests.",
                "warning",
            ))
    return findings


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------


def lint_project(project: Path, *, notes: Optional[list] = None) -> list[Finding]:
    """Every CDN rule against *project*."""
    project = project.resolve()
    vocabulary, source = media_field_names()
    package = load_package(project)
    if notes is not None:
        notes.append(f"cdn-lint: media vocabulary from {source}")
        if not package.models:
            notes.append(f"cdn-lint: no Django models in {project}")
    findings = check_ref_outside_type(package, vocabulary)
    findings += check_hand_rolled(package)
    findings += check_bypassing_writes(package)
    findings += check_proof(package)
    findings += check_identity(package)
    findings.sort(key=lambda f: (f.path, f.line, f.rule))
    return findings


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="stapel-cdn-lint",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("project_dir", nargs="?", default=".", help="Project root.")
    parser.add_argument("--json", action="store_true", help="Machine output.")
    parser.add_argument(
        "--strict", action="store_true", help="Fail on warnings as well as errors."
    )
    args = parser.parse_args(argv)

    project = Path(args.project_dir)
    if not project.is_dir():
        print(f"Error: not a directory: {project}", file=sys.stderr)
        return 2

    notes: list[str] = []
    findings = lint_project(project, notes=notes)
    errors = sum(1 for f in findings if f.level == "error")
    warnings = len(findings) - errors

    if args.json:
        print(json.dumps(
            {
                "ok": errors == 0 and not (args.strict and warnings),
                "errors": errors,
                "warnings": warnings,
                "findings": [f.to_dict() for f in findings],
                "notes": notes,
            },
            indent=2, sort_keys=True, ensure_ascii=False,
        ))
    else:
        for note in notes:
            print(note, file=sys.stderr)
        for finding in findings:
            print(finding)
        if errors:
            print(f"stapel-cdn-lint: {errors} error(s) in {project}")
        elif warnings:
            print(f"stapel-cdn-lint: {warnings} warning(s) in {project}")
        else:
            print(f"stapel-cdn-lint: clean ({project})")
    if errors:
        return 1
    return 1 if (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
