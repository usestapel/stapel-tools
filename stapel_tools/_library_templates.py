"""Templates for ``stapel-new-library`` — a standalone stapel-* package repo.

Materializes docs/library-standard.md from the stapel workspace: flat-layout
packaging, conf namespace, comm surface with schemas, seams, community files,
CI with the codecov ratchet/floor policy, git hooks.

Placeholders: {{SLUG}} (dash name, e.g. "search"), {{PKG}} (stapel_search),
{{NAME_DASH}} (stapel-search), {{NAMESPACE}} (STAPEL_SEARCH), {{TITLE}},
{{CAMEL}} (Search), {{YEAR}}.
"""
from ._templates import CDN_MODEL_EXAMPLE

PYPROJECT = '''[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "{{NAME_DASH}}"
version = "0.1.0"
description = "{{TITLE}} for the Stapel framework"
readme = "README.md"
license = { text = "MIT" }
requires-python = ">=3.11"
keywords = ["django", "stapel", "{{SLUG}}"]
classifiers = [
    "Development Status :: 4 - Beta",
    "Framework :: Django",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Operating System :: OS Independent",
    "Programming Language :: Python :: 3 :: Only",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Programming Language :: Python :: 3.14",
    "Typing :: Typed",
]
dependencies = [
    "stapel-core>=0.37.0,<1.0",
]

[project.urls]
Homepage = "https://github.com/usestapel/{{NAME_DASH}}"
Repository = "https://github.com/usestapel/{{NAME_DASH}}"
Documentation = "https://github.com/usestapel/{{NAME_DASH}}#readme"
Changelog = "https://github.com/usestapel/{{NAME_DASH}}/blob/main/CHANGELOG.md"
Issues = "https://github.com/usestapel/{{NAME_DASH}}/issues"

[project.optional-dependencies]
all = []
# ONE declaration of what the TEST SUITE needs, as opposed to what the package
# needs. CI installs exactly this (`pip install -e ".[test]"`), so a sibling a
# test imports and this list does not name is a red release on a clean runner —
# the class that killed three of them in one night on 2026-08-24. The gate over
# this list is `stapel-sibling-lint` (SIB001-006), wired into CI below; the
# skip-vs-fail half of the contract is `tests/siblings.py`.
test = [
    "pytest",
    "pytest-django",
    "pytest-cov",
]

[tool.setuptools]
package-dir = {"{{PKG}}" = "."}
packages = [{{PACKAGES}}]

[tool.setuptools.package-data]
# The contract documents ship IN THE WHEEL: that is what makes
# `stapel-catalog --from-installed` possible, i.e. what turns catalog
# freshness from somebody's discipline into a property of the lockfile.
# A module that keeps them repo-only publishes code an agent cannot read.
{{PKG}} = ["py.typed", "docs/capabilities.json", "docs/flows.json", "docs/errors.json", "CONFIG.MD"{{PACKAGE_DATA_EXTRA}}]

[tool.ruff]
target-version = "py311"

[tool.ruff.lint]
# Single source for the git hooks and CI (they pass the same flags on the CLI).
select = ["E", "F", "W"]
ignore = ["E501"]

[tool.pytest.ini_options]
django_find_project = false
addopts = "--tb=short -q --import-mode=importlib"

[tool.coverage.run]
omit = [
    "*/tests/*",
    "*/conftest.py",
    "*/migrations/*",
]
'''

INIT = '''"""{{NAME_DASH}} — {{TITLE}} for the Stapel framework.

Public API (lazily exported, PEP 562 — importing this package never pulls
in Django or requires configured settings):

- ``{{SLUG_U}}_settings`` — resolved app settings (``{{PKG}}.conf``).
"""

__all__ = [
    "{{SLUG_U}}_settings",
]

# name -> submodule that defines it. Resolution is deferred until first
# attribute access so that `import {{PKG}}` stays Django-free.
_LAZY_EXPORTS = {
    "{{SLUG_U}}_settings": ".conf",
}


def __getattr__(name):
    if name in _LAZY_EXPORTS:
        from importlib import import_module

        value = getattr(import_module(_LAZY_EXPORTS[name], __name__), name)
        globals()[name] = value  # cache for subsequent lookups
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | set(__all__))
'''

APPS = '''from django.apps import AppConfig


class {{CAMEL}}Config(AppConfig):
    name = "{{PKG}}"
    label = "{{SLUG_U}}"
    verbose_name = "{{TITLE}}"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        # Import-time side effects: comm functions/actions, system checks,
        # error-key registration. Keep each in its own module.
        from . import checks  # noqa: F401
        from . import errors  # noqa: F401
        from . import functions  # noqa: F401
'''

CONF = '''"""Settings namespace for {{NAME_DASH}}.

All configuration is read through ``{{SLUG_U}}_settings`` (lazily, at call
time) — never via module-level ``os.getenv`` (values would freeze at import).
Resolution order per key: ``settings.{{NAMESPACE}}`` dict -> flat Django
setting of the same name -> environment variable -> default below.

Dotted-path keys listed in ``import_strings`` are resolved with
``import_string`` — the fork-free escape hatch for swappable behavior.
"""
from stapel_core.conf import AppSettings

{{SLUG_U}}_settings = AppSettings(
    "{{NAMESPACE}}",
    defaults={
        # Example knob — replace with real settings, document each in
        # MODULE.md ("Settings" table) as you add them.
        "GREETING": "pong",{{GREETING_NOQA}}
    },
    import_strings=(),
)

__all__ = ["{{SLUG_U}}_settings"]
'''

MODELS = '''"""Models for {{NAME_DASH}}.

House rules (docs/library-standard.md §3.8):
- cross-service references are UUID fields, not FKs;
- the user model is only ``settings.AUTH_USER_MODEL``;
- index names must be <= 30 characters (models.E034);
- journal-style models get a read-only ModelAdmin;
- a CDN ref is stored in a ``CdnRef*`` field, nowhere else (example below).
"""
# from django.db import models
''' + "\n" + CDN_MODEL_EXAMPLE.replace("{{MODULE}}", "{{SLUG_U}}")

DTO = '''"""Dataclass DTOs — the API models of {{NAME_DASH}} (never ORM instances)."""
from dataclasses import dataclass


@dataclass
class PingResponse:
    """Response of the scaffold ping endpoint — replace with real DTOs."""

    greeting: str
'''

SERIALIZERS = '''"""Serializers for the {{NAME_DASH}} API."""
from stapel_core.django.api.serializers import StapelDataclassSerializer

from .dto import PingResponse


class PingResponseSerializer(StapelDataclassSerializer):
    class Meta:
        dataclass = PingResponse
'''

PRESENTERS = '''"""Presenters for {{NAME_DASH}} — the DTO-building layer (§55).

Presenter discipline (docs/pending/extensibility-presenters.md; enforced by
SWAP001/SWAP002 in `stapel-verify`): views NEVER instantiate a `dto.py`
dataclass directly — every DTO is built by a presenter resolved through
`get_presenter(KEY, default=...)`, so a host project can swap the
presentation of any endpoint via `STAPEL_SWAP` without forking this module.

The scaffold ships a working example over the ping endpoint. It has no DAO
model yet (`models.py` is empty at scaffold time), so `PingPresenter` is a
plain presenter class with a `present()` method. The moment you add a real
model, base its presenter on stapel-core's DAO→DTO primitive instead —
`stapel_core.django.api.presenters.Presenter` (declares `model`/`fields`/
`custom_fields`, generates the DTO dataclass AND the serializer, lands in
the auto-catalog PRESENTERS.MD) — and keep the same declare_swap/
get_presenter plumbing shown here. Etalon:
stapel_core/django/users/presenters.py.
"""
from stapel_core.django.swappable import declare_swap, get_presenter

from .conf import {{SLUG_U}}_settings
from .dto import PingResponse

#: Swap key for the host presenter override (STAPEL_SWAP registry).
PING_PRESENTER_KEY = "{{NAMESPACE}}_PING_PRESENTER"

#: Dotted path of the default presenter — single source for both the
#: declare_swap() catalog registration and the get_presenter() fallback.
DEFAULT_PING_PRESENTER = "{{PKG}}.presenters.PingPresenter"

# Import-time declaration: makes the swap point visible to the auto-catalog
# (PRESENTERS.MD, `manage.py presenter_catalog`) even before the first
# get_ping_presenter() call.
declare_swap(PING_PRESENTER_KEY, DEFAULT_PING_PRESENTER)


class PingPresenter:
    """Builds the ping response DTO — the only place PingResponse is
    instantiated (SWAP002: views go through a presenter, never the DTO)."""

    def present(self) -> PingResponse:
        return PingResponse(greeting={{SLUG_U}}_settings.GREETING)


def get_ping_presenter() -> type:
    """The active (possibly host-swapped) ping presenter.

    Consumers call this instead of importing :class:`PingPresenter`
    directly — a direct import is exactly what a
    ``STAPEL_SWAP["{{NAMESPACE}}_PING_PRESENTER"]`` override would silently
    fail to reach (SWAP001, ``stapel_tools.swap_lint``).
    """
    return get_presenter(PING_PRESENTER_KEY, default=DEFAULT_PING_PRESENTER)


__all__ = [
    "PING_PRESENTER_KEY",
    "DEFAULT_PING_PRESENTER",
    "PingPresenter",
    "get_ping_presenter",
]
'''

VIEWS = '''"""DRF views for {{NAME_DASH}}.

Presenter-canonical from birth (§55): a view resolves its presenter through
``get_presenter`` (see ``presenters.py``) and returns the presented DTO
through its response seam — it never instantiates a ``dto.py`` dataclass
itself (SWAP002) and never imports the concrete presenter class (SWAP001).

The serializer seam comes from the core, not from a copy: ``StapelAPIView``
is ``APIView`` + ``SerializerSeamMixin`` + the two thin-view moves
(``validated_request_data`` / ``serialized_response``), shipped once in
``stapel_core.django.api.views`` since stapel-core 0.37.0. A generated
library inherits it; it does not re-derive it. Twenty-four hand-written
copies of the same four-line mixin is what that primitive was extracted to
end, and a scaffold that keeps embedding one would keep minting the
twenty-fifth.
"""
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from stapel_core.django.api.views import StapelAPIView

from .presenters import get_ping_presenter
from .serializers import PingResponseSerializer


@extend_schema(tags=["{{TITLE}}"])
class PingView(StapelAPIView):
    """Scaffold example — replace with real views, keep both seams
    (the inherited serializer seam + presenter indirection)."""

    permission_classes = [permissions.AllowAny]
    response_serializer_class = PingResponseSerializer

    @extend_schema(responses={200: PingResponseSerializer})
    def get(self, request):  # noqa: R007 — scaffold example, no flow yet
        return self.serialized_response(get_ping_presenter()().present())
'''

URLS = '''"""Root URLconf for {{NAME_DASH}} — v1 canon mount (api-versioning.md §2).

Canon: ``/<mod>/api/v1/...`` — the version segment sits right after ``api/``;
bare ``/<mod>/api/...`` paths do not exist. The host project mounts this
module root:

    path("{{SLUG}}/", include("{{PKG}}.urls"))   # -> /{{SLUG}}/api/v1/...

The actual v1 URL set lives in ``urls_v1.py``; a ``v2`` appears only when a
classified breaking change forces it (api-versioning.md §3).
"""
from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("{{PKG}}.urls_v1")),
]
'''

URLS_V1 = '''"""v1 URL set — paths here are relative to the ``api/v1/`` mount
contributed by the root ``urls.py`` (api-versioning.md §2).
"""
from django.urls import path

from .views import PingView

urlpatterns = [
    path("ping", PingView.as_view(), name="{{SLUG_U}}-ping"),
]
'''

ERRORS = '''"""i18n error keys of {{NAME_DASH}}.

Only ``error.<status>.<slug>`` keys leave this package — human-readable
strings are translations, never literals in responses.
"""
from stapel_core.django.api.errors import register_service_errors

ERR_400_EXAMPLE = "error.400.{{SLUG_U}}_example"

{{NAMESPACE}}_ERRORS = {
    ERR_400_EXAMPLE: "Example error — replace with real keys",
}

register_service_errors({{NAMESPACE}}_ERRORS)

__all__ = ["{{NAMESPACE}}_ERRORS", "ERR_400_EXAMPLE"]
'''

CHECKS = '''"""Django system checks for {{NAME_DASH}} configuration.

Policy (docs/library-standard.md §3.7): E-level for configuration the
service cannot run with; W-level for entries that degrade lazily (a broken
*unused* dotted path must not block deploys).

Example:

    from django.core import checks

    @checks.register(checks.Tags.compatibility)
    def check_default_provider(app_configs, **kwargs):
        if ...:
            return [checks.Error("...", id="{{PKG}}.E001")]
        return []
"""
'''

FUNCTIONS = '''"""comm surface of {{NAME_DASH}}.

Every Function/Action carries a JSON schema in ``schemas/`` — tests run
with ``VALIDATE_SCHEMAS`` on, so a payload drifting from its schema fails
loudly. Registration happens on import from ``apps.py:ready()``; re-imports
are no-ops.
"""
from stapel_core.comm import function

from .conf import {{SLUG_U}}_settings


@function("{{SLUG}}.ping")
def ping(payload):
    """Scaffold example Function — replace with the real comm surface.

    Input: ``{}``; output: ``{"greeting": str}``.
    """
    return {"greeting": {{SLUG_U}}_settings.GREETING}
'''

SCHEMA_PING = '''{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "{{SLUG}}.ping",
  "description": "Scaffold example Function - replace with the real contract.",
  "type": "object",
  "properties": {},
  "additionalProperties": false
}
'''

CONFTEST = '''def pytest_configure(config):
    from django.conf import settings
    if not settings.configured:
        settings.configure(
            SECRET_KEY="test-secret-key-not-for-production",
            INSTALLED_APPS=[
                "django.contrib.contenttypes",
                "django.contrib.auth",
                "django.contrib.sessions",
                "django.contrib.admin",
                "django.contrib.messages",
                "stapel_core.django.users",
                "rest_framework",
                "{{PKG}}",
            ],
            AUTH_USER_MODEL="users.User",
            DATABASES={
                "default": {
                    "ENGINE": "django.db.backends.sqlite3",
                    "NAME": ":memory:",
                }
            },
            DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
            USE_TZ=True,
            ROOT_URLCONF="{{PKG}}.tests.urls",
            CACHES={
                "default": {
                    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                }
            },
            # Synchronous in-process comm with schema validation ON, so the
            # committed contracts in schemas/ are enforced by the tests.
            STAPEL_BUS_BACKEND="stapel_core.bus.backends.memory.MemoryBus",
            STAPEL_COMM={
                "OUTBOX_ENABLED": False,
                "ACTION_TRANSPORT": "inprocess",
                "VALIDATE_SCHEMAS": True,
            },
            MIGRATION_MODULES={
                "users": None,
                "{{SLUG_U}}": None,
            },
        )
        import django
        django.setup()

        from stapel_core.comm.schemas import autoload_schemas
        autoload_schemas()


import pytest  # noqa: E402


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient
    return APIClient()
'''

TESTS_INIT = ""

# The skip-vs-fail half of the sibling contract (stapel-sibling-lint SIB004).
# A suite reaches for a sibling through `requires`, never a bare import at
# module scope: a contributor without the extra gets a named skip, and CI —
# which installs `.[test]` and sets STAPEL_TEST_STRICT_SIBLINGS=1 — gets a
# failure instead, because there a skip means the install step silently did not
# happen. Without that asymmetry a cross-module agreement test can sit unrun
# for months while every run stays green.
SIBLINGS = '''"""Sibling modules this test suite reaches for, and the one rule about them.

1. Every sibling the suite touches is **declared** in the ``test`` extra of
   ``pyproject.toml`` (``pip install -e ".[test]"``). ``stapel-sibling-lint``
   (SIB001-003) fails the build when a declaration is missing.
2. Reaching for one goes through :func:`requires`, never a bare import at
   module scope, so a contributor without the extra gets a named skip instead
   of a collection error.
3. CI sets ``STAPEL_TEST_STRICT_SIBLINGS=1``. In strict mode a missing sibling
   **fails** instead of skipping — on CI the extra is installed, so a skip
   there means the install step did not do what the workflow says it does.
"""
from __future__ import annotations

import os
from importlib.util import find_spec

import pytest

#: CI sets this. See rule 3 above.
STRICT = os.environ.get("STAPEL_TEST_STRICT_SIBLINGS", "") == "1"


def installed(module: str) -> bool:
    """Is ``module`` importable here? Never raises, never imports it."""
    try:
        return find_spec(module) is not None
    except (ImportError, ValueError):  # pragma: no cover - defensive
        return False


def requires(*modules: str):
    """Decorator: this test needs every sibling module named."""
    missing = [m for m in modules if not installed(m)]
    if not missing:
        return lambda func: func

    names = ", ".join(m.replace("_", "-") for m in missing)
    message = (
        f"{names} not installed. Declared in this package's `test` extra — "
        f\'install it with `pip install -e ".[test]"`.\'
    )

    if not STRICT:
        return pytest.mark.skip(reason=message)

    def _decorator(func):
        # Deliberately NOT functools.wraps: pytest reads the wrapped signature
        # and would build fixtures that themselves need the missing module.
        def _missing_sibling(*_args, **_kwargs):
            pytest.fail(
                f"{message} STAPEL_TEST_STRICT_SIBLINGS=1 is set, so this is a "
                f"failure rather than a skip: on CI the extra is installed, "
                f"and a skip here would mean it silently was not."
            )

        _missing_sibling.__name__ = func.__name__
        _missing_sibling.__doc__ = func.__doc__
        return _missing_sibling

    return _decorator


__all__ = ["STRICT", "installed", "requires"]
'''

TESTS_URLS = '''from django.urls import include, path

urlpatterns = [
    path("{{SLUG}}/", include("{{PKG}}.urls")),
]
'''

TEST_PUBLIC_API = '''"""Package-level public API (PEP 562 lazy exports) and import hygiene."""
import os
import subprocess
import sys

import {{PKG}}


class TestLazyExports:
    def test_all_declares_public_api(self):
        assert {{PKG}}.__all__ == [
            "{{SLUG_U}}_settings",
        ]

    def test_settings_resolve(self):
        from {{PKG}}.conf import {{SLUG_U}}_settings

        assert {{PKG}}.{{SLUG_U}}_settings is {{SLUG_U}}_settings

    def test_unknown_attribute_raises(self):
        try:
            {{PKG}}.nonexistent_export
        except AttributeError as exc:
            assert "nonexistent_export" in str(exc)
        else:
            raise AssertionError("expected AttributeError")


class TestImportWithoutDjangoSettings:
    def test_package_import_is_django_free(self):
        """`import {{PKG}}` must not import Django nor require settings."""
        env = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
        code = (
            "import sys\\n"
            "import {{PKG}}\\n"
            'polluted = [m for m in sys.modules if m == "django" or m.startswith("django.")]\\n'
            'assert not polluted, f"django imported at package import time: {polluted}"\\n'
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env=env,
            cwd=os.path.dirname(sys.executable),
        )
        assert result.returncode == 0, result.stderr
'''

TEST_PING = '''"""Scaffold example tests — replace alongside the ping example.

They demonstrate the three house test layers: HTTP endpoint, comm Function
under schema validation, and the settings seam.
"""
import pytest
from django.test import override_settings

from stapel_core.comm import call


@pytest.mark.django_db
class TestPingEndpoint:
    def test_ping(self, api_client):
        resp = api_client.get("/{{SLUG}}/api/v1/ping")
        assert resp.status_code == 200
        assert resp.json()["greeting"] == "pong"

    @override_settings({{NAMESPACE}}={"GREETING": "hi"})
    def test_greeting_is_a_setting(self, api_client):
        assert api_client.get("/{{SLUG}}/api/v1/ping").json()["greeting"] == "hi"


class TestPingFunction:
    def test_call_in_process(self):
        assert call("{{SLUG}}.ping", {}) == {"greeting": "pong"}


class TestOptionalDependency:
    """The house pattern for a test that needs an OPTIONAL dependency.

    The live case is a beat schedule: a ``get_{{SLUG_U}}_beat_schedule()``
    factory builds ``celery.schedules.crontab`` objects, but celery is NOT a
    dependency of this package — a host on any other scheduler installs
    none, and the periodic callable itself is plain Python that any scheduler
    can invoke. A test that imports celery unguarded therefore fails at
    COLLECTION wherever the base package is installed, which turns a green
    library red and costs a release number to notice.

    So: guard the import with ``importorskip``, never widen the runtime
    dependency to make a test pass, and keep whatever the factory produces
    (the schedule's keys, its task names) asserted in a test that does not
    need the scheduler at all.
    """

    def test_optional_dependency_is_guarded(self):
        crontab = pytest.importorskip("celery.schedules").crontab
        assert crontab(hour=3, minute=0) is not None
'''

MODULE_MD = '''# {{NAME_DASH}} — MODULE.md

> Agent-facing map of this module: what it provides, where to extend it
> without forking, and what not to do. Kept in the same PR as any change
> to a seam. See also README.md and CHANGELOG.md.

## What this module provides

- TODO: 3-5 bullets — domain, models, API, comm surface.

## Extension points (fork-free)

### Settings — `{{NAMESPACE}}` namespace (`conf.py`)

Resolution order per key: `settings.{{NAMESPACE}}[key]` -> flat Django setting
of the same name -> environment variable -> default. Read lazily at call
time; caches invalidate on `setting_changed`.

| Key | Default | What it customizes |
|---|---|---|
| `GREETING` | `"pong"` | Scaffold example — replace. |

State for every registry-style key whether it MERGES over built-ins
(open registry) or REPLACES a single strategy (dotted path).

### Serializer seams (`views.py`)

Views inherit `StapelAPIView` (`stapel_core.django.api.views`, core
>=0.37.0), which carries `SerializerSeamMixin`. Subclass a view, set
`request_serializer_class` / `response_serializer_class`, remount the URL —
no HTTP method body is ever copied, and this library defines no seam of its
own.

| View | Request serializer | Response serializer |
|---|---|---|
| `PingView` | — | `PingResponseSerializer` |

### Events & functions (comm surface)

| Kind | Name | Payload | Schema |
|---|---|---|---|
| Function (provides) | `{{SLUG}}.ping` | `{}` -> `{greeting}` | `schemas/functions/{{SLUG}}.ping.json` |

## Contract emission — the `info.version` convention

When this module grows a contract harness (`_codegen_settings.py` +
`make contract`, geo is the etalon), leave `SPECTACULAR_SETTINGS` **unset**
there: the emitted `docs/schema.json` must stay byte-identical to the
monolith aggregate's slice of this module, and the aggregate runs on the
drf-spectacular defaults — `info.version: "0.0.0"` with an empty
`info.title`. That is the convention, not a bug to fix: `info.version` is
not the contract's version. The version a consumer pins lives in
`pyproject.toml` and in the pair's `manifest.json` (`backend.contract`).
Passing `package=`/`version=` to `get_spectacular_settings` breaks the
byte-identity and is what `stapel-api-lint`'s SCHEMA001 flags.

## Anti-patterns

- **Don't fork to change behavior** — every knob above is a seam; if a
  change is impossible without editing this package, that is an upstream
  bug: open an issue/contribution instead.
- **Don't import other stapel modules** — cross-module communication is
  comm (Actions/Functions) by string name only.
- **Don't bypass the settings namespace** with `os.getenv` at import time.

## App-layer override vs upstream contribution — rule of thumb

**App-layer** (host project, no fork) if the change fits a seam above: a
settings key, a subclass + URL remount, a comm subscriber.

**Upstream contribution** if it needs new model fields/migrations, new
endpoints, a new settings key or seam, or changes a committed schema.

Litmus test: if you'd have to monkeypatch or edit code inside
`{{PKG}}/` — it's upstream. If a setting, subclass, receiver or comm
call gets you there — it's app-layer.
'''

README = '''# {{NAME_DASH}}

{{TITLE}} for the [Stapel framework](https://github.com/usestapel) —
composable Django apps that deploy as a monolith or as microservices
without changing module code.

## Install

```bash
pip install {{NAME_DASH}}
```

```python
INSTALLED_APPS = [
    # ...
    "{{PKG}}",
]

# urls.py
path("{{SLUG}}/", include("{{PKG}}.urls"))
```

## Settings

All configuration lives in the `{{NAMESPACE}}` namespace (dict setting,
flat setting, or env var — resolved lazily):

| Key | Default | Meaning |
|---|---|---|
| `GREETING` | `"pong"` | Scaffold example — replace. |

## comm surface

| Kind | Name | Contract |
|---|---|---|
| Function | `{{SLUG}}.ping` | `{}` -> `{"greeting": str}` |

## Extension points

See [MODULE.md](MODULE.md) — the agent-facing map of every fork-free seam
(settings, serializer seams, registries, comm surface).

## Development

```bash
pip install -e . && pip install pytest pytest-django ruff
./setup-hooks.sh
pytest tests/
```

## Checks

Install the pre-commit hooks once:

```bash
pip install pre-commit
pre-commit install
```

Every commit then runs `stapel-verify .` — R001-R008, SWAP001-004,
CFG000-008, URL001, ADO-codes, MIG-codes, DOC001. Run the full suite on
demand with `pre-commit run --all-files`.

## License

MIT
'''

CHANGELOG = '''# Changelog

All notable changes to {{NAME_DASH}} are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Pre-1.0 semver: **minor = breaking**, patch = compatible.

## [Unreleased]

### Added
- Initial scaffold (`stapel-new-library`).
'''

LICENSE = '''MIT License

Copyright (c) {{YEAR}} Stapel contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''

CONTRIBUTING = '''# Contributing to {{NAME_DASH}}

Part of the [Stapel framework](https://github.com/usestapel) — composable
Django apps for monolith-or-microservices deployments. The normative
package standard lives in the stapel workspace
(`docs/library-standard.md`); the short version is below.

## Dev setup

```bash
git clone https://github.com/usestapel/{{NAME_DASH}}.git && cd {{NAME_DASH}}
python -m venv .venv && source .venv/bin/activate
pip install -e ".[all]" || pip install -e .
pip install pytest pytest-django ruff
./setup-hooks.sh   # enables the ruff pre-commit/pre-push hooks
```

## Running tests

```bash
pytest tests/
```

## Lint

```bash
ruff check . --select E,F,W --ignore E501
```

The pre-push hook runs the same command; CI rejects anything it flags.

## Design rules (the short version)

- **No new hardcoded behavior.** Anything a host project might want to
  change goes through the package's settings namespace
  (`{{NAMESPACE}}` dict; see `conf.py`) — with a dotted-path
  `import_string` escape hatch for swappable classes.
- **Modules never import each other.** Cross-module communication uses
  `stapel_core.comm`: Actions (`emit`/`@on_action`, transactional outbox),
  Functions (`call`/`@function`), Tasks for long-running work.
- **Every event/function has a JSON Schema** in `schemas/` — tests
  validate payloads against them.
- **Every seam is documented in MODULE.md** — in the same PR that adds
  or changes it.

## Commit style

Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`); one logical
change per commit; add a CHANGELOG entry under **Unreleased**.

## Coverage policy (CI)

Two Codecov statuses with different semantics (see `codecov.yml`):

- **`codecov/project` — ratchet.** Total coverage must not drop by more
  than 0.5%.
- **`codecov/patch` — floor (80%).** New code needs tests, but a diff is
  measured against a fixed floor, not against the project average.

If a legitimately hard-to-test diff trips the floor, split the testable
part or justify in the PR — do not lower the floor in `codecov.yml`.
'''

SECURITY = '''# Security policy

## Reporting a vulnerability

Please report vulnerabilities **privately** via
[GitHub Security Advisories](https://github.com/usestapel/{{NAME_DASH}}/security/advisories/new)
— do not open public issues for security problems.

You can expect an acknowledgement within 72 hours. Please include a
minimal reproduction and the affected version/commit.

## Supported versions

The `main` branch and the latest release receive security fixes.
'''

CODE_OF_CONDUCT = '''# Code of Conduct

This project follows the
[Contributor Covenant v2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/).

In short: be respectful, assume good faith, no harassment of any kind.
Report unacceptable behavior privately to the maintainers via GitHub.
'''

CODECOV = '''# Coverage gate policy (codified in the stapel workspace,
# docs/system-design.md §7.13.5):
#
# - `project` is the RATCHET: total coverage must not degrade silently.
# - `patch` is a FLOOR, not a ratchet: new code needs solid coverage, but
#   a diff is not judged against the historical project average.
#
# Migrations and test scaffolding are excluded from coverage entirely.
coverage:
  status:
    project:
      default:
        target: auto
        threshold: 0.5%
    patch:
      default:
        target: 80%

ignore:
  - "**/migrations/**"
  - "**/tests/**"
  - "conftest.py"
  - "setup-hooks.sh"

comment:
  layout: "condensed_header, diff, files"
  require_changes: true
'''

CI_YML = '''name: CI
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.11", "3.12", "3.13", "3.14"]
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: pip

      # stapel-core and siblings resolve from PyPI by the declared range;
      # git-main core is the advisory `core-main` job below.
      # Optional dependencies are NOT optional for the test job: a test that
      # imports celery, boto3 or a vendor SDK fails at collection when CI
      # installed the base package only — a red run on green code, and two
      # release numbers burned before anyone reads the traceback.
      # `pip install ".[all]" || pip install .` hid a genuine resolution
      # failure behind the fallback, so the extra is chosen from
      # pyproject.toml instead of from whether the first install crashed.
      - name: Install (with the `all` extra when this package declares one)
        run: |
          if python -c "import sys, tomllib; sys.exit(0 if 'all' in tomllib.load(open('pyproject.toml', 'rb')).get('project', {}).get('optional-dependencies', {}) else 1)"; then
            echo "pyproject declares an [all] extra — installing it"
            pip install ".[all]"
          else
            pip install .
          fi

      - name: Lint
        run: |
          pip install ruff --quiet
          ruff check . --select E,F,W --ignore E501

      - name: Import check
        run: python -c "import {{PKG}}; print('import OK')"

      # The suite's dependencies are DECLARED, in the `test` extra, and CI
      # installs exactly that. A hand-typed list here is how three releases
      # shipped red in one night (2026-08-24): a test imported a sibling the
      # shared development virtualenv happened to have, nothing declared it,
      # and the runner was the first machine to find out.
      - name: Install test dependencies (the declared `test` extra)
        run: pip install -e ".[test]"

      # The gate over that declaration: SIB001-003 (an undeclared sibling
      # imported, named in INSTALLED_APPS, or hidden behind importorskip),
      # SIB004 (a declared sibling skip-guarded with no strict flag), SIB005
      # (an extra nothing uses), SIB006 (a foreign-owned key in the committed
      # docs/errors.json).
      - name: The suite declares its own siblings (stapel-sibling-lint)
        run: |
          pip install "stapel-tools>=0.55.0,<1" --quiet
          stapel-sibling-lint .

      - name: Fleet gates (stapel-verify arsenal, migrations, outbox atomicity)
        run: |
          stapel-verify .
          stapel-schema-lint . --strict
          stapel-migration-lint . --strict
          python -m stapel_core.lint.emit_check .

      - name: Tests with coverage
        # Strict siblings: a DECLARED sibling that is missing FAILS instead of
        # skipping. A quiet skip on CI means the install step above did not do
        # what it says, which is the other half of this defect class.
        env:
          STAPEL_TEST_STRICT_SIBLINGS: "1"
        run: |
          pytest tests/ \\
            --cov={{PKG}} \\
            --cov-report=term-missing \\
            --cov-report=xml \\
            --junitxml=junit.xml \\
            -o junit_family=legacy \\
            -v

      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v5
        if: ${{ !cancelled() }}
        continue-on-error: true
        with:
          files: coverage.xml
          flags: {{NAME_DASH}}
          token: ${{ secrets.CODECOV_TOKEN }}

      - name: Upload test results to Codecov
        uses: codecov/test-results-action@v1
        if: ${{ !cancelled() }}
        continue-on-error: true
        with:
          token: ${{ secrets.CODECOV_TOKEN }}

  core-main:
    # Advisory: the same suite against stapel-core's main branch.
    runs-on: ubuntu-latest
    continue-on-error: true
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - name: Install stapel-core from main
        run: pip install git+https://github.com/usestapel/stapel-core.git
      - name: Install with the test extra
        run: pip install -e ".[test]"
      - name: Tests
        env:
          STAPEL_TEST_STRICT_SIBLINGS: "1"
        run: pytest tests/ -v

  release-track:
    # Release gate: install as an end user, dependencies from PyPI by pin.
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - name: Install as an end user (deps resolved from PyPI by pin)
        run: pip install .
      - name: stapel-core resolved from PyPI satisfies the declared pin
        run: |
          cd "$RUNNER_TEMP" && python -c "
          import importlib.metadata as m, re, tomllib
          from pathlib import Path
          pyproject = tomllib.loads(Path('$GITHUB_WORKSPACE/pyproject.toml').read_text())
          dep = next(d for d in pyproject['project']['dependencies'] if d.startswith('stapel-core'))
          floor_s, ceil_s = re.search(r'>=([\\d.]+),<([\\d.]+)', dep).groups()
          floor = tuple(map(int, floor_s.split('.'))); ceil = tuple(map(int, ceil_s.split('.')))
          v = m.version('stapel-core'); got = tuple(map(int, v.split('.')[:len(floor)]))
          print(f'stapel-core {v} against {dep!r}')
          assert floor <= got < ceil, f'{v} outside declared range {dep!r}'
          "
      - name: Import smoke (installed package, from a clean dir)
        run: cd "$RUNNER_TEMP" && python -c "import {{PKG}}; print('release-track import OK')"
'''

PUBLISH_YML = '''name: Publish to PyPI
on:
  push:
    tags: ["v*"]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Build
        run: |
          pip install build --quiet
          python -m build
      - uses: actions/upload-artifact@v4
        with:
          name: dist
          path: dist/

  publish:
    needs: build
    runs-on: ubuntu-latest
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: dist
          path: dist/
      - uses: pypa/gh-action-pypi-publish@release/v1
'''

PRE_COMMIT = '''#!/usr/bin/env bash
set -e
echo "Running ruff lint check..."
ruff check . --select E,F,W --ignore E501
echo "Lint check passed."

# A Dockerfile edit is a claim; a build is the evidence — iron-auth's
# Dockerfile was unbuildable for a day because nothing rebuilt the image
# until an urgent deploy did, so any staged Dockerfile now builds here first.
#
# Order matters: the staged-Dockerfile check runs BEFORE anything touches
# docker. A commit that never staged a Dockerfile must never probe docker at
# all — on a laptop with Docker Desktop installed but its daemon unresponsive,
# `docker info` hangs indefinitely (no built-in timeout), and every commit in
# every consumer repo hung for minutes until someone killed the probe by hand.
#
# Only when a Dockerfile IS staged do we probe docker, and only under a hard
# 15s watchdog (plain bash job control — `timeout(1)` from coreutils is not on
# stock macOS, and this hook's own shebang is bash, not sh). On timeout or any
# failure the gate is skipped, one line explains why, and the commit proceeds
# — CI builds the image for real. A checkout without a live docker daemon is
# not the moment to block every commit on that fact.
dockerfiles="$(git diff --cached --name-only --diff-filter=ACMR -- '*/Dockerfile')"
if [ -n "$dockerfiles" ]; then
    docker_ready=0
    if command -v docker >/dev/null 2>&1; then
        # Both backgrounded subshells redirect THEIR OWN stdout/stderr away
        # from the hook's inherited fds, not just the commands inside them —
        # a caller that captures hook output via a pipe (a CI wrapper, an
        # IDE, a test) blocks on EOF until every process holding the write
        # end closes it. Without this, a killed-but-still-exiting watchdog
        # (or a probe that lingers a beat after SIGTERM) holds that pipe
        # open and the hook appears to hang even after it has logically
        # finished — the same class of hang this fix exists to remove.
        ( docker info >/dev/null 2>&1 ) >/dev/null 2>&1 &
        probe_pid=$!
        ( sleep 15; kill "$probe_pid" >/dev/null 2>&1 ) >/dev/null 2>&1 &
        watchdog_pid=$!
        if wait "$probe_pid" 2>/dev/null; then
            docker_ready=1
        fi
        kill "$watchdog_pid" >/dev/null 2>&1 || true
        wait "$watchdog_pid" 2>/dev/null || true
    fi
    if [ "$docker_ready" -eq 1 ]; then
        for dockerfile in $dockerfiles; do
            [ -f "$dockerfile" ] || continue
            service_dir="$(dirname "$dockerfile")"
            service_name="$(basename "$service_dir")"
            echo "Building $dockerfile (docker build $service_dir) to verify it still builds..."
            if ! docker build -f "$dockerfile" -t "precommit-check/${service_name}:latest" "$service_dir"; then
                echo "Docker build failed for $dockerfile — commit refused."
                exit 1
            fi
        done
    else
        echo "docker unavailable (timeout/failure): skipping the Dockerfile build gate — CI builds it"
    fi
fi
'''

PRE_PUSH = '''#!/usr/bin/env bash
# stapel-hooks: pre-push v3
# Scan WHAT IS BEING PUSHED, never the working tree: git names each ref on
# stdin, and the committed tree behind it is the only thing this push can
# publish. Scanning "." made two sessions sharing one worktree block each
# other — a peer's uncommitted files failed the other's push.
set -eo pipefail

zero='0000000000000000000000000000000000000000'
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# git passes the remote name as $1 and its URL as $2.
remote_name="${1:-origin}"
default_branch=''
default_sha=''
default_fetched=0

while read -r local_ref local_sha remote_ref remote_sha; do
    # nothing to push, or a deletion: no tree to judge
    if [ -z "$local_sha" ] || [ "$local_sha" = "$zero" ]; then
        continue
    fi

    # ── Stage 1 — branch-contains-default ────────────────────────────────
    # A branch cut from a base hundreds of commits old does not revert
    # anything while it sits on a laptop; it reverts everything that landed
    # on the default branch in the meantime the moment it is merged, and
    # nothing about that merge looks wrong. So the push is the last honest
    # moment to ask the question: refuse until the default branch has been
    # MERGED into the branch and the conflicts resolved by the person who
    # knows both sides. Rebasing a published branch is not the fix — it
    # rewrites history other clones already have and still drops nothing
    # into the conflict resolution.
    #
    # Skipped for tags, for deletions, and for pushes whose REMOTE ref is
    # the default branch itself (git already enforces fast-forward there).
    # There is no environment-variable escape hatch, by design.
    #
    # POSIX sh only in this stage (no bashisms, no GNU-only flags): it is
    # copied by hand into hooks that run under Git for Windows' sh.
    check_contains=1
    case "$local_ref" in
        refs/tags/*) check_contains=0 ;;
    esac
    if [ "$check_contains" -eq 1 ] && [ -z "$default_branch" ]; then
        default_branch="$(git symbolic-ref --short "refs/remotes/$remote_name/HEAD" 2>/dev/null || true)"
        default_branch="${default_branch#$remote_name/}"
        if [ -z "$default_branch" ]; then
            # origin/HEAD is unset in plenty of real clones. Fall back to
            # main, then master, rather than guessing from the current branch.
            if git rev-parse --verify --quiet "refs/remotes/$remote_name/main" >/dev/null 2>&1 \\
               || git rev-parse --verify --quiet refs/heads/main >/dev/null 2>&1; then
                default_branch='main'
            elif git rev-parse --verify --quiet "refs/remotes/$remote_name/master" >/dev/null 2>&1 \\
                 || git rev-parse --verify --quiet refs/heads/master >/dev/null 2>&1; then
                default_branch='master'
            else
                default_branch='main'
            fi
        fi
    fi
    if [ "$check_contains" -eq 1 ] && [ "$remote_ref" = "refs/heads/$default_branch" ]; then
        check_contains=0
    fi
    if [ "$check_contains" -eq 1 ]; then
        if [ "$default_fetched" -eq 0 ]; then
            default_fetched=1
            # Hard 20s watchdog. `timeout(1)` is coreutils and is on neither
            # stock macOS nor Git for Windows, so this is plain job control:
            # both subshells redirect their own fds so a caller capturing the
            # hook's output through a pipe cannot block on a lingering child,
            # and </dev/null keeps the fetch from eating the ref list this
            # loop is reading from stdin.
            ( git fetch --quiet "$remote_name" "$default_branch" </dev/null >/dev/null 2>&1 ) >/dev/null 2>&1 &
            fetch_pid=$!
            ( sleep 20; kill "$fetch_pid" >/dev/null 2>&1 ) >/dev/null 2>&1 &
            fetch_watchdog=$!
            if wait "$fetch_pid" 2>/dev/null; then
                default_sha="$(git rev-parse --verify --quiet FETCH_HEAD 2>/dev/null || true)"
                if [ -z "$default_sha" ]; then
                    default_sha="$(git rev-parse --verify --quiet "refs/remotes/$remote_name/$default_branch" 2>/dev/null || true)"
                fi
            fi
            kill "$fetch_watchdog" >/dev/null 2>&1 || true
            wait "$fetch_watchdog" 2>/dev/null || true
        fi
        if [ -z "$default_sha" ]; then
            echo ""
            echo "REFUSING to push $local_ref: the freshness of"
            echo "$remote_name/$default_branch could not be verified —"
            echo "'git fetch $remote_name $default_branch' failed or timed out (20s)."
            echo "This gate fails closed on purpose: an unchecked branch is not"
            echo "pushable, and a push would not work without that network anyway."
            exit 1
        fi
        if ! git merge-base --is-ancestor "$default_sha" "$local_sha"; then
            behind="$(git rev-list --count "$local_sha..$default_sha" 2>/dev/null || echo '?')"
            echo ""
            echo "REFUSING to push $local_ref: this branch does not contain"
            echo "$remote_name/$default_branch — it is $behind commit(s) behind it."
            echo "Merging it as it stands would silently revert those commits."
            echo ""
            echo "Merge the default branch into your branch, here, now:"
            echo "  git fetch $remote_name"
            echo "  git merge $remote_name/$default_branch"
            echo "  # resolve the conflicts, then: git add <files> && git commit"
            echo "  git push"
            echo ""
            echo "Rebasing a published branch is NOT the fix, and neither is"
            echo "--no-verify: both hide the revert instead of resolving it."
            exit 1
        fi
        echo "Branch contains $remote_name/$default_branch."
    fi

    echo "Running ruff lint check on ${local_sha:0:12}..."
    dest="$tmp/${local_sha:0:12}"
    mkdir -p "$dest"
    git archive "$local_sha" | tar -x -C "$dest"
    ruff check "$dest" --select E,F,W --ignore E501
    rm -rf "$dest"
    echo "Lint check passed."

    # A private client name must not leave this machine in a public tree or a
    # commit message (stapel-exposure-lint EXP001/EXP002; the list is
    # ~/.stapel/private-names, outside every repo). A missing tool, a list
    # that resolves to zero names (EXP000, --strict) or a tree the lint cannot
    # classify (EXP003) refuses the push — a new machine once pushed through
    # this stage having checked nothing. --ref: the name a NEW ref will have on
    # the remote; that of an existing one is public already and stays updatable.
    if ! command -v stapel-exposure-lint >/dev/null 2>&1; then
        echo "REFUSING to push: stapel-exposure-lint is not on PATH (pip install stapel-tools)" >&2
        exit 1
    fi
    if [ -z "$remote_sha" ] || [ "$remote_sha" = "$zero" ]; then
        stapel-exposure-lint --strict --pushed "$local_sha" --ref "$remote_ref"
    else
        stapel-exposure-lint --strict --pushed "$local_sha" --remote "$remote_sha"
    fi

    # A RELEASE TAG may not be cut over stale contract artifacts.
    #
    # CI already refuses to publish one — the drift tests fail and the
    # publish workflow's ci-gate waits on a green CI run for the tagged
    # commit, which is what stopped stapel-gdpr 0.7.3 and stapel-profiles
    # 0.20.5 from ever reaching PyPI. That half works. What it does not do is
    # stop the TAG, so the tag lands, CI goes red, and the version number is
    # burned: two were burned in one night that way, each needing a re-cut
    # under a new number with a changelog entry explaining the hole.
    #
    # This is the cheap half — it costs a `make contract-check` on a tag push
    # and nothing at all on a branch push. The expensive half stays in CI,
    # because only CI can prove the artifacts regenerate on a clean checkout
    # with the pinned toolchain rather than on whatever this laptop has.
    case "$local_ref" in
        refs/tags/v*)
            # `make contract-check` regenerates into a temp dir and compares
            # with the artifacts ON DISK. That is only a check of the TAG when
            # the disk matches the tag. Twice in one night it did not: the
            # disk was right, `make contract` had just run, and the COMMIT was
            # stale because the pathspec `git add` named one file and `make
            # contract` writes four. Both tags went out green here, went red
            # in CI on drift, and burned a version number each.
            #
            # So ask the cheap question first. Tracked content only —
            # scratch files are not drift, and an untracked file that would
            # change what the artifacts emit is not in the tag either.
            if ! git diff --quiet "$local_sha" --; then
                echo ""
                echo "REFUSING to push ${local_ref#refs/tags/}: the working tree"
                echo "does not match the commit this tag points at, so nothing"
                echo "checked here would be a check of the TAG. Files that differ:"
                git diff --name-only "$local_sha" -- | sed 's/^/  /'
                echo ""
                echo "Commit them (or stash them), move the tag, and push again."
                exit 1
            fi
            if [ -f Makefile ] && grep -q '^contract-check:' Makefile; then
                # The project's interpreter, not whatever `python3` PATH
                # offers: the check imports the package, and a bare system
                # interpreter refuses every tag for a reason that is not drift.
                # First that imports the package wins: $STAPEL_PYTHON, the
                # active venv, ./.venv, ./venv, then python3 on PATH.
                package="$(sed -n 's/^name *= *"//p' pyproject.toml 2>/dev/null | head -n 1 | sed 's/".*//' | tr '-' '_' || true)"
                project_python=''
                for candidate in "${STAPEL_PYTHON:-}" "${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}" .venv/bin/python venv/bin/python python3; do
                    [ -n "$candidate" ] || continue
                    command -v "$candidate" >/dev/null 2>&1 || continue
                    if [ -z "$package" ] || "$candidate" -c "import $package" >/dev/null 2>&1; then
                        project_python="$candidate"
                        break
                    fi
                done
                if [ -z "$project_python" ]; then
                    echo ""
                    echo "REFUSING to push ${local_ref#refs/tags/}: no interpreter here"
                    echo "imports '$package', so the contract check cannot run."
                    echo "Activate the project's venv, or point STAPEL_PYTHON at its python:"
                    echo "  STAPEL_PYTHON=/path/to/venv/bin/python git push origin ${local_ref#refs/tags/}"
                    exit 1
                fi
                echo "Release tag ${local_ref#refs/tags/}: checking contract artifacts with $project_python..."
                if ! make contract-check PYTHON="$project_python"; then
                    echo ""
                    echo "REFUSING to push ${local_ref#refs/tags/}: the committed"
                    echo "contract artifacts do not match what this code emits."
                    echo "CI would fail this tag and the version number would be"
                    echo "burned. Run 'make contract', commit the result, move the"
                    echo "tag, and push again."
                    exit 1
                fi
            fi
            ;;
    esac
done
'''

# Run this in EVERY clone: core.hooksPath lives in .git/config, which is not
# versioned, so a repository that carries hooks in .githooks/ still has none
# until somebody points git at them — and nothing says so.
SETUP_HOOKS = '''#!/bin/sh
set -eu
git config core.hooksPath .githooks
chmod +x .githooks/* 2>/dev/null || true
configured="$(git config --get core.hooksPath || true)"
if [ "$configured" != ".githooks" ]; then
    echo "FAILED: core.hooksPath reads back as '${configured:-<unset>}'." >&2
    exit 1
fi
echo "Git hooks active: core.hooksPath=.githooks"
echo "  pre-push refuses a branch that does not contain origin/<default>."
echo "  Audit any time with: stapel-hooks doctor"
'''

# README-canon pre-commit hooks (§57 owner directive item 5) — the standard
# `pre-commit` framework, not the bespoke .githooks/ mechanism above. Runs
# stapel-verify (R/SWAP/CFG/URL/ADO/MIG/DOC codes) — the same real gate a
# generated project's own .pre-commit-config.yaml runs, not a generic linter.
PRE_COMMIT_CONFIG = '''# Install: pip install pre-commit && pre-commit install
# Run on demand: pre-commit run --all-files
repos:
  - repo: local
    hooks:
      - id: stapel-verify
        name: stapel-verify (R/SWAP/CFG/URL/ADO/MIG/DOC codes)
        entry: stapel-verify .
        language: system
        pass_filenames: false
        always_run: true
'''

# A hook checked out with CRLF line endings fails under Git for Windows' sh
# with a bare "not found" on the shebang line — the hook is simply absent for
# that teammate, and nothing says so. Pin the endings of everything the shell
# executes; the hooks are written with LF here, and this keeps the checkout
# from undoing that on Windows.
GITATTRIBUTES = '''*.sh text eol=lf
.githooks/* text eol=lf
scripts/* text eol=lf
'''

GITIGNORE = '''__pycache__/
*.py[cod]
*.egg-info/
dist/
build/
.venv/
.env
*.sqlite3
.coverage
coverage.xml
htmlcov/
junit.xml
.pytest_cache/
.ruff_cache/
.mypy_cache/

# editor / OS cruft
.DS_Store

# build/test stderr scratch
*.err
'''
