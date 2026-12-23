"""stapel-verify tests — the aggregator gate that runs the whole lint arsenal.

Builds one fixture project with a deliberate violation for each composed
linter (stapel-lint R006, stapel-adoption-lint ADO001/ADO002/ADO004,
stapel-url-lint URL001, stapel-config-lint CFG001, stapel-migration-lint
MIG001, stapel-surface-lint SUR001, stapel-nginx-cache-lint NGX001/NGX003) and asserts every linter
contributes to the summed report, the exit codes, and the ``--json`` shape.
"""
import json

import pytest

from stapel_tools import catalog
from stapel_tools.verify import LinterReport, main, verify_project


@pytest.fixture(autouse=True)
def no_installed_surface(monkeypatch):
    """Source the surface index from the fixture workspace only.

    ``stapel-surface-lint`` reads the INSTALLED distributions by design — that
    is what makes it a function of the lockfile in a real project. In a
    developer's workspace venv every fleet module is an editable install, so
    without this the composition tests would assert against whatever happens to
    be checked out next door and pass or fail by accident.
    """
    monkeypatch.setattr(catalog, "discover_installed", lambda **kw: [])

# ---------------------------------------------------------------------------
# fixture builder — one project with a violation for every composed linter
# ---------------------------------------------------------------------------


def make_dirty_project(tmp_path):
    """A project + sibling ``stapel-verifyfixture`` module repo with:

    - R006 (stapel-lint): ``StapelResponse({...})`` raw dict in a views file.
    - ADO001 (adoption-lint): ``stapel_verifyfixture`` installed but never mounted.
    - ADO002 (adoption-lint): a hand-written route shadowing stapel_verifyfixture's
      ``/verifyfixture/ping`` operation.
    - ADO004 (adoption-lint, warning): a dead ``PyJWT`` pin never imported.
    - URL001 (url-lint): a bare ``models.URLField()`` with no max_length.
    - AUTHZ001 + AUTHZ002 (authz-lint): a ``LoginView`` subclass whose
      ``form_valid`` logs a user in and mints a token pair with no
      authorization read anywhere on that path — stapel-core 0.38.0's bypass,
      in miniature.
    - CFG001 (config-lint): an ``os.environ.get`` read outside settings.
    - MIG001 (migration-lint): a destructive ``RemoveField`` without the
      contract-phase marker.
    - SUR001 (surface-lint): a local permission class re-declared under a name
      stapel_verifyfixture already publishes in its surface.
    - NGX001 + NGX003 (nginx-cache-lint): the client-stand SPA cache
      defect — an entry document carrying BOTH ``expires 1d`` AND an explicit
      ``add_header Cache-Control``.
    - SIB001 (sibling-lint): a test module importing ``stapel_verifyfixture``
      while the project's pyproject declares it in neither ``dependencies`` nor
      the ``test`` extra — added by the caller that writes a pyproject, since
      without one there is no declaration to check against.
    - SCHEMA001 (api-lint, warning): an emitted ``docs/schema.json`` that
      writes the package version into ``info.version`` instead of the fleet
      convention (the drf defaults the monolith aggregate emits). API001-003
      need a git baseline, which a tmp_path fixture has no business faking —
      they have their own suite.
    """
    workspace = tmp_path
    module = workspace / "stapel-verifyfixture"
    (module / "docs").mkdir(parents=True)
    (module / "urls.py").write_text("urlpatterns = []\n")
    (module / "docs" / "schema.json").write_text(json.dumps({
        "openapi": "3.0.3",
        "paths": {"/verifyfixture/ping": {"post": {"operationId": "verifyfixture_op"}}},
    }))
    (module / "docs" / "capabilities.json").write_text(json.dumps({
        "module": "stapel-verifyfixture",
        "version": "1.0.0",
        "provides": "fixture",
        "axes": [],
        "extension_points": [],
        "surface": [{
            "name": "IsFixtureUser",
            "kind": "permission_class",
            "path": "stapel_verifyfixture.permissions.IsFixtureUser",
            "intent": "The fixture's published permission class.",
        }],
        "requires": [],
    }))

    proj = workspace / "proj"
    (proj / "config").mkdir(parents=True)
    (proj / "config" / "__init__.py").write_text("")
    (proj / "config" / "settings.py").write_text(
        "import os\n\n"
        "ROOT_URLCONF = \"config.urls\"\n"
        "INSTALLED_APPS = [\n"
        "    \"stapel_verifyfixture\",\n"
        "]\n"
        "SECRET_KEY = os.environ.get(\"SECRET_KEY\")\n"
    )
    (proj / "config" / "urls.py").write_text(
        "from django.urls import path\n\n"
        "def login_view(request):\n"
        "    pass\n\n"
        "urlpatterns = [\n"
        "    path(\"verifyfixture/ping\", login_view),\n"
        "]\n"
    )
    (proj / "docs").mkdir()
    (proj / "docs" / "schema.json").write_text(json.dumps({
        "openapi": "3.0.3",
        # SCHEMA001: the package version written into the emitted contract —
        # the divergence from the fleet convention (drf defaults: "0.0.0" with
        # an empty title, byte-identical to the monolith aggregate's slice).
        "info": {"title": "", "version": "0.0.1"},
        "paths": {"/proj/api/v1/ping": {"get": {"responses": {"200": {}}}}},
    }))
    (proj / "requirements.txt").write_text("stapel_verifyfixture\nPyJWT\n")
    (proj / "permissions.py").write_text(
        "from rest_framework import permissions\n\n\n"
        "class IsFixtureUser(permissions.BasePermission):\n"
        "    def has_permission(self, request, view):\n"
        "        return True\n"
    )

    (proj / "app").mkdir()
    (proj / "app" / "__init__.py").write_text("")
    (proj / "app" / "utils.py").write_text(
        "import os\n\n"
        "def get_flag():\n"
        "    return os.environ.get(\"SOME_FLAG\")\n"
    )
    (proj / "app" / "models.py").write_text(
        "from django.db import models\n\n\n"
        "class Thing(models.Model):\n"
        "    avatar = models.URLField(blank=True, null=True)\n"
    )
    (proj / "app" / "views.py").write_text(
        "from stapel_core.http import StapelResponse\n\n\n"
        "def thing_view(request):\n"
        "    return StapelResponse({\"ok\": True})\n"
    )
    (proj / "app" / "login_views.py").write_text(
        "from django.contrib.auth.views import LoginView\n"
        "from django.contrib.auth import login\n\n\n"
        "class CookieLoginView(LoginView):\n"
        "    def form_valid(self, form):\n"
        "        user = form.get_user()\n"
        "        login(self.request, user)\n"
        "        access, refresh = provider.create_tokens(user)\n"
        "        return super().form_valid(form)\n"
    )

    migrations = proj / "app" / "migrations"
    migrations.mkdir()
    (migrations / "__init__.py").write_text("")
    (migrations / "0001_initial.py").write_text(
        "from django.db import migrations, models\n\n\n"
        "class Migration(migrations.Migration):\n\n"
        "    dependencies = []\n\n"
        "    operations = [\n"
        "        migrations.RemoveField(model_name='thing', name='legacy_field'),\n"
        "    ]\n"
    )

    nginx = proj / "service-configs" / "nginx"
    nginx.mkdir(parents=True)
    (nginx / "nginx.conf").write_text(
        "server {\n"
        "  location / {\n"
        "    root /frontend-react;\n"
        "    try_files $uri $uri/ /index.html =404;\n"
        "    expires 1d;\n"
        "    add_header Cache-Control \"public, must-revalidate\";\n"
        "  }\n"
        "}\n"
    )
    return proj


def make_clean_project(tmp_path):
    proj = tmp_path / "clean"
    (proj / "config").mkdir(parents=True)
    (proj / "config" / "__init__.py").write_text("")
    (proj / "config" / "settings.py").write_text(
        "ROOT_URLCONF = \"config.urls\"\nINSTALLED_APPS = []\n"
    )
    (proj / "config" / "urls.py").write_text("urlpatterns = []\n")
    return proj


# ---------------------------------------------------------------------------
# verify_project — every linter contributes
# ---------------------------------------------------------------------------


def test_every_linter_contributes_a_finding(tmp_path, monkeypatch):
    proj = make_dirty_project(tmp_path)
    # exposure lint: a public distribution carrying a private name
    names = tmp_path / "private-names"
    names.write_text("acme\n", encoding="utf-8")
    monkeypatch.setenv("STAPEL_PRIVATE_NAMES_FILE", str(names))
    (proj / "pyproject.toml").write_text(
        '[project]\nname = "stapel-dirty"\nversion = "0.0.1"\n', encoding="utf-8"
    )
    tests_dir = proj / "tests"
    tests_dir.mkdir(exist_ok=True)
    (tests_dir / "test_seam.py").write_text(
        "def test_seam():\n"
        "    from stapel_verifyfixture.registry import reset\n"
        "    assert reset\n",
        encoding="utf-8",
    )
    (proj / "NOTES.md").write_text("found on the acme fleet\n", encoding="utf-8")
    # image lint: a service Dockerfile building its own base layer — the shape
    # all 17 fleet services were in when IMG001 shipped.
    (proj / "Dockerfile").write_text(
        "FROM python:3.12-slim\n"
        "COPY requirements.txt .\n"
        "RUN pip install --no-cache-dir -r requirements.txt\n"
        'CMD ["gunicorn", "config.wsgi:application"]\n',
        encoding="utf-8",
    )
    reports = verify_project(proj)

    by_name = {r.name: r for r in reports}
    assert set(by_name) == {
        "stapel-lint",
        "stapel-adoption-lint",
        "stapel-url-lint",
        "stapel-authz-lint",
        "stapel-sibling-lint",
        "stapel-api-lint",
        "stapel-schema-lint",
        "stapel-bounds-lint",
        "stapel-config-lint",
        "stapel-migration-lint",
        "stapel-swap-lint",
        "stapel-doc-lint",
        "stapel-surface-lint",
        "stapel-index-lint",
        "stapel-cdn-lint",
        "stapel-command-lint",
        "stapel-nginx-cache-lint",
        "stapel-env-address-lint",
        "stapel-image-lint",
        "stapel-frontend-delivery-lint",
        "stapel-po-lint",
        "stapel-exposure-lint",
        "stapel-escape-lint",
    }

    # IMG001 (builds its own base) and IMG004 (on a Python older than the
    # base's 3.14) — the fixture is a pre-migration service, so it trips both.
    assert {f["rule"] for f in by_name["stapel-image-lint"].findings} == {"IMG001", "IMG004"}
    assert by_name["stapel-image-lint"].warnings == 2
    assert by_name["stapel-image-lint"].errors == 0  # warning while the fleets migrate

    assert by_name["stapel-exposure-lint"].errors >= 1
    assert {f["rule"] for f in by_name["stapel-exposure-lint"].findings} == {"EXP001"}

    assert by_name["stapel-lint"].errors >= 1
    rules = {f["rule"] for f in by_name["stapel-lint"].findings}
    assert "R006" in rules

    ado_rules = {f["rule"] for f in by_name["stapel-adoption-lint"].findings}
    assert {"ADO001", "ADO002", "ADO004"} <= ado_rules
    assert by_name["stapel-adoption-lint"].errors == 2   # ADO001 + ADO002
    assert by_name["stapel-adoption-lint"].warnings == 1  # ADO004

    url_rules = {f["rule"] for f in by_name["stapel-url-lint"].findings}
    assert "URL001" in url_rules

    authz_rules = {f["rule"] for f in by_name["stapel-authz-lint"].findings}
    assert authz_rules == {"AUTHZ001", "AUTHZ002"}
    assert by_name["stapel-authz-lint"].errors == 2

    sibling_rules = {f["rule"] for f in by_name["stapel-sibling-lint"].findings}
    assert sibling_rules == {"SIB001"}
    assert by_name["stapel-sibling-lint"].errors == 1

    api_rules = {f["rule"] for f in by_name["stapel-api-lint"].findings}
    assert api_rules == {"SCHEMA001"}
    assert by_name["stapel-api-lint"].warnings == 1
    assert by_name["stapel-api-lint"].errors == 0

    cfg_rules = {f["rule"] for f in by_name["stapel-config-lint"].findings}
    assert "CFG001" in cfg_rules

    mig_rules = {f["rule"] for f in by_name["stapel-migration-lint"].findings}
    assert "MIG001" in mig_rules

    # DOC001 (warning): app/models.py's Thing.avatar has no help_text and no
    # preceding comment.
    doc_rules = {f["rule"] for f in by_name["stapel-doc-lint"].findings}
    assert "DOC001" in doc_rules
    assert by_name["stapel-doc-lint"].errors == 0
    assert by_name["stapel-doc-lint"].warnings >= 1

    # no get_model/get_presenter or dto.py in this fixture -> swap-lint is clean
    assert by_name["stapel-swap-lint"].errors == 0
    assert by_name["stapel-swap-lint"].warnings == 0

    # NGX001 (entry document cacheable for a day) + NGX003 (`expires` AND an
    # explicit add_header Cache-Control -> two conflicting headers on the wire)
    sur_rules = {f["rule"] for f in by_name["stapel-surface-lint"].findings}
    assert sur_rules == {"SUR001"}
    assert by_name["stapel-surface-lint"].errors == 1

    ngx_rules = {f["rule"] for f in by_name["stapel-nginx-cache-lint"].findings}
    assert {"NGX001", "NGX003"} <= ngx_rules
    assert by_name["stapel-nginx-cache-lint"].errors == 2

    # FED001: the fixture's nginx serves `/frontend-react` and the fixture has
    # no compose file at all — nothing describes what fills that directory.
    # That is the client-stand shape in miniature, and it is a real finding, not
    # fixture noise.
    fed_rules = {f["rule"] for f in by_name["stapel-frontend-delivery-lint"].findings}
    assert fed_rules == {"FED001"}
    assert by_name["stapel-frontend-delivery-lint"].errors == 1

    # index-lint is SILENT here, and that is the assertion: the fixture ships
    # no docs/index.json, so it declares no search index, and a linter that
    # complained about a missing artifact nobody promised is a linter people
    # disable.
    assert by_name["stapel-index-lint"].errors == 0
    assert by_name["stapel-index-lint"].findings == []

    total_errors = sum(r.errors for r in reports)
    # R006, ADO001, ADO002, URL001, AUTHZ001, AUTHZ002, SIB001, CFG001,
    # MIG001, SUR001, NGX001, NGX003, FED001, EXP001
    assert total_errors == 14


def test_clean_project_reports_all_zero(tmp_path):
    proj = make_clean_project(tmp_path)
    reports = verify_project(proj)
    for r in reports:
        assert isinstance(r, LinterReport)
        assert r.errors == 0
        assert r.findings == []


# ---------------------------------------------------------------------------
# CLI — exit codes and --json
# ---------------------------------------------------------------------------


def test_cli_exit_code_1_on_dirty_project(tmp_path, capsys):
    proj = make_dirty_project(tmp_path)
    code = main([str(proj)])
    out = capsys.readouterr().out
    assert code == 1
    assert "stapel-lint" in out
    assert "stapel-migration-lint" in out
    assert "errors" in out


def test_cli_exit_code_0_on_clean_project(tmp_path, capsys):
    proj = make_clean_project(tmp_path)
    code = main([str(proj)])
    out = capsys.readouterr().out
    assert code == 0
    assert "All clean across 23 linters." in out


def test_cli_json_shape_and_exit_code(tmp_path, capsys):
    proj = make_dirty_project(tmp_path)
    code = main([str(proj), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["ok"] is False
    assert payload["errors"] == 12
    assert len(payload["linters"]) == 23
    names = {entry["name"] for entry in payload["linters"]}
    assert names == {
        "stapel-lint",
        "stapel-adoption-lint",
        "stapel-url-lint",
        "stapel-authz-lint",
        "stapel-sibling-lint",
        "stapel-api-lint",
        "stapel-schema-lint",
        "stapel-bounds-lint",
        "stapel-config-lint",
        "stapel-migration-lint",
        "stapel-swap-lint",
        "stapel-doc-lint",
        "stapel-surface-lint",
        "stapel-index-lint",
        "stapel-cdn-lint",
        "stapel-command-lint",
        "stapel-nginx-cache-lint",
        "stapel-env-address-lint",
        "stapel-image-lint",
        "stapel-frontend-delivery-lint",
        "stapel-po-lint",
        "stapel-exposure-lint",
        "stapel-escape-lint",
    }
    for entry in payload["linters"]:
        assert "errors" in entry
        assert "warnings" in entry
        assert "findings" in entry


def test_cli_json_clean_ok_true(tmp_path, capsys):
    proj = make_clean_project(tmp_path)
    code = main([str(proj), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    assert payload["errors"] == 0


def test_cli_errors_on_missing_directory(tmp_path, capsys):
    missing = tmp_path / "does-not-exist"
    code = main([str(missing)])
    err = capsys.readouterr().err
    assert code == 2
    assert "not a directory" in err


def test_cli_forwards_workspace_flag_to_adoption_lint(tmp_path, capsys):
    # Project lives alone (no sibling stapel-verifyfixture repo in its parent, so the
    # default search root finds nothing); the module repo sits in a separate
    # "elsewhere" directory only discoverable via an explicit --workspace.
    lonely = tmp_path / "lonely"
    lonely.mkdir()
    proj = lonely / "proj"
    (proj / "config").mkdir(parents=True)
    (proj / "config" / "__init__.py").write_text("")
    (proj / "config" / "settings.py").write_text(
        "ROOT_URLCONF = \"config.urls\"\nINSTALLED_APPS = [\"stapel_verifyfixture\"]\n"
    )
    (proj / "config" / "urls.py").write_text("urlpatterns = []\n")

    elsewhere = tmp_path / "elsewhere"
    module = elsewhere / "stapel-verifyfixture"
    (module / "docs").mkdir(parents=True)
    (module / "urls.py").write_text("urlpatterns = []\n")
    (module / "docs" / "schema.json").write_text(json.dumps({"paths": {}}))

    # without --workspace, the module isn't discoverable -> no ADO001
    code_without = main([str(proj)])
    out_without = capsys.readouterr().out
    assert code_without == 0
    assert "ADO001" not in out_without

    # with --workspace pointing at "elsewhere", adoption-lint finds the
    # module's urls.py and flags it as installed-but-unmounted
    code_with = main([str(proj), "--workspace", str(elsewhere)])
    out_with = capsys.readouterr().out
    assert code_with == 1
    assert "ADO001" in out_with


# ---------------------------------------------------------------------------
# stapel-escape-lint — composed last, audits every OTHER linter's markers
# ---------------------------------------------------------------------------


def test_verify_composes_escape_lint_end_to_end(tmp_path):
    """ESC001 (unknown rule, known-but-not-noqa-aware rule) and ESC002 (a
    noqa-aware rule that never fired here) both wired through
    ``verify_project`` — not just the standalone module."""
    proj = make_clean_project(tmp_path)
    (proj / "app").mkdir()
    (proj / "app" / "__init__.py").write_text("")
    (proj / "app" / "notes.py").write_text(
        "# a decision to keep, once made\n"
        "UNKNOWN = 1  # noqa: SUR099\n"
        "NEVER_READ = 2  # noqa: ADO001\n"
        "STALE = 3  # noqa: SUR002\n"
    )
    reports = verify_project(proj)
    by_name = {r.name: r for r in reports}
    esc = by_name["stapel-escape-lint"]
    by_line = {f["line"]: f for f in esc.findings}

    assert by_line[2]["rule"] == "ESC001"
    assert by_line[2]["level"] == "error"
    assert "SUR099" in by_line[2]["message"]
    assert "suppresses nothing" in by_line[2]["message"]

    assert by_line[3]["rule"] == "ESC001"
    assert "ADO001" in by_line[3]["message"]
    assert "stapel-adoption-lint" in by_line[3]["message"]

    assert by_line[4]["rule"] == "ESC002"
    assert by_line[4]["level"] == "warning"
    assert "did not fire" in by_line[4]["message"]

    assert esc.errors == 2
    assert esc.warnings == 1


def test_verify_escape_lint_quiet_when_a_real_suppression_happened(tmp_path):
    """The other half of the incident fix: a noqa that DOES suppress a real,
    currently-firing finding must not be reported as stale."""
    core = tmp_path / "stapel-core"
    (core / "docs").mkdir(parents=True)
    (core / "docs" / "capabilities.json").write_text(json.dumps({
        "module": "stapel-core",
        "version": "1.0.0",
        "provides": "fixture",
        "axes": [],
        "extension_points": [],
        "requires": [],
        "surface": [{
            "name": "IsNotAnonymousUser",
            "kind": "permission_class",
            "path": "stapel_core.django.api.permissions.IsNotAnonymousUser",
            "intent": "The write-gate for any endpoint that needs a real account.",
        }],
    }))
    proj = tmp_path / "proj"
    (proj / "config").mkdir(parents=True)
    (proj / "config" / "__init__.py").write_text("")
    (proj / "config" / "settings.py").write_text(
        "ROOT_URLCONF = \"config.urls\"\nINSTALLED_APPS = []\n"
    )
    (proj / "config" / "urls.py").write_text("urlpatterns = []\n")
    (proj / "permissions.py").write_text(
        "from rest_framework import permissions\n\n\n"
        "class IsNotAnonymousUser(permissions.BasePermission):  # noqa: SUR001\n"
        "    def has_permission(self, request, view):\n"
        "        return True\n"
    )
    reports = verify_project(proj)
    by_name = {r.name: r for r in reports}
    assert by_name["stapel-surface-lint"].errors == 0  # genuinely suppressed
    assert by_name["stapel-escape-lint"].findings == []  # not stale, not inert
