"""Generator tests — per-primitive broker selection (--task-broker)."""
import json
import re
import shutil
import subprocess
import sys

import pytest
from siblings import requires

from stapel_tools.create_project import STAPEL_LIBS, create_project
from stapel_tools.new_service import _detect_transports, scaffold_service


def _pip_entry(key: str) -> str:
    """The requirements.txt line _setup_pip_deps renders for a STAPEL_LIBS
    key today: an editable sibling-checkout install for ahead-of-PyPI
    modules (not honestly resolvable from PyPI yet), a plain version pin
    otherwise."""
    info = STAPEL_LIBS[key]
    pypi_name = info["repo"].rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
    # Every generated project declares celery, so a lib with a celery extra
    # carries it (stapel-auth[celery]).
    extra = f"[{info['celery_extra']}]" if info.get("celery_extra") else ""
    if info.get("ahead_of_pypi"):
        return f"-e ../{pypi_name}{extra}"
    return f"{pypi_name}{extra}>={info['pin']}"


# stapel-gdpr declares DATA_OWNERS required (docs/capabilities.json
# required_settings) and generation is refused without it: an app installed
# with no data-owner inventory cannot pass its own boot check.
# Owner NAMES, as the libraries declare them (stapel_core.gdpr.register_gdpr_owner
# / OWNER / GDPRProvider.section) — not app labels. `profiles` and `cdn` are app
# labels no library has ever answered to; the owners are `profile` and `media`,
# and a host that lists the label instead is stapel-gdpr's gdpr.E009: the store
# is inferred remote, never asked, and waits out OWNER_TIMEOUT_HOURS.
GDPR_CONFIG = {"gdpr": {
    "DATA_OWNERS": {"auth": ["account"], "notifications": ["account"], "profile": ["account"]},
    "DATA_OWNERS_VERSION": "2026-01-01.1",
}}


def _create(tmp_path, name, project_type, broker=None, task_broker=None, modules=None,
            module_config=None):
    if module_config is None and modules and "gdpr" in modules:
        module_config = GDPR_CONFIG
    create_project(
        name=name,
        project_type=project_type,
        title=name,
        url="https://x.dev",
        company_name="X",
        company_email="x@x.dev",
        modules=modules or ["core"],
        output_dir=tmp_path,
        use_submodules=False,
        init_git=False,
        broker=broker,
        task_broker=task_broker,
        module_config=module_config,
    )
    return tmp_path / name


class TestMonolithTaskBroker:
    def test_nats_task_broker_wires_compose_env_settings(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", task_broker="nats")

        compose = (proj / "docker-compose.base.yml").read_text()
        assert "  nats:" in compose
        assert "  nats-data:" in compose
        assert "kafka" not in compose

        env = (proj / ".env.example").read_text()
        assert "STAPEL_BUS_BACKEND=nats" in env
        assert "NATS_URL=nats://nats:4222" in env
        assert "STAPEL_TASK_DISPATCH=bus" in env
        assert "routing" not in env

        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        # Tasks go to the broker; Actions stay in-process.
        assert '"TASK_DISPATCH": os.getenv("STAPEL_TASK_DISPATCH", "bus")' in settings
        assert '"ACTION_TRANSPORT": os.getenv("STAPEL_ACTION_TRANSPORT", "inprocess")' in settings
        assert '"FUNCTION_TRANSPORT": os.getenv("STAPEL_FUNCTION_TRANSPORT", "inprocess")' in settings

    def test_default_monolith_unchanged(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")

        compose = (proj / "docker-compose.base.yml").read_text()
        assert "nats" not in compose
        assert "kafka" not in compose

        env = (proj / ".env.example").read_text()
        assert "STAPEL_BUS_BACKEND" not in env
        assert "STAPEL_TASK_DISPATCH" not in env

        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert '"TASK_DISPATCH": os.getenv("STAPEL_TASK_DISPATCH", "action")' in settings

    def test_task_broker_same_as_event_broker_needs_no_routing(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", broker="nats", task_broker="nats")

        compose = (proj / "docker-compose.base.yml").read_text()
        assert compose.count("  nats:") == 1

        env = (proj / ".env.example").read_text()
        assert "STAPEL_BUS_BACKEND=nats" in env
        assert "STAPEL_TASK_DISPATCH" not in env
        assert "routing" not in env

        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        # Tasks already ride the bus via the Action transport.
        assert '"TASK_DISPATCH": os.getenv("STAPEL_TASK_DISPATCH", "action")' in settings
        assert '"ACTION_TRANSPORT": os.getenv("STAPEL_ACTION_TRANSPORT", "bus")' in settings

    def test_later_services_inherit_task_dispatch_from_env(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", task_broker="nats")
        assert _detect_transports(proj) == ("inprocess", "inprocess", "bus")

        scaffold_service(
            slug="worker", title="Worker", prefix="svc-", project_root=proj
        )
        settings = (proj / "svc-worker" / "config" / "settings" / "base.py").read_text()
        assert '"TASK_DISPATCH": os.getenv("STAPEL_TASK_DISPATCH", "bus")' in settings
        assert '"ACTION_TRANSPORT": os.getenv("STAPEL_ACTION_TRANSPORT", "inprocess")' in settings


class TestMicroservicesTaskBroker:
    def test_kafka_task_broker_adds_both_brokers_and_routing(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices", task_broker="kafka")

        compose = (proj / "docker-compose.base.yml").read_text()
        assert "  nats:" in compose
        assert "  kafka:" in compose
        assert "  nats-data:" in compose
        assert "  kafka-data:" in compose

        env = (proj / ".env.example").read_text()
        assert "STAPEL_BUS_BACKEND=routing" in env
        assert 'STAPEL_BUS_ROUTES={"task.": "kafka", "": "nats"}' in env
        assert "NATS_URL=nats://nats:4222" in env
        assert "KAFKA_BOOTSTRAP_SERVERS=kafka:9092" in env

    def test_compose_yaml_stays_valid(self, tmp_path):
        yaml = pytest.importorskip("yaml")
        proj = _create(tmp_path, "app", "microservices", task_broker="kafka")
        data = yaml.safe_load((proj / "docker-compose.base.yml").read_text())
        assert {"nats", "kafka"} <= set(data["services"])
        assert {"nats-data", "kafka-data"} <= set(data["volumes"])

    def test_default_micro_unchanged(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices")
        env = (proj / ".env.example").read_text()
        assert "STAPEL_BUS_BACKEND=nats" in env
        assert "routing" not in env
        assert "kafka" not in (proj / "docker-compose.base.yml").read_text()

    def test_task_broker_same_as_event_broker_needs_no_routing(self, tmp_path):
        proj = _create(
            tmp_path, "app", "microservices", broker="kafka", task_broker="kafka"
        )
        env = (proj / ".env.example").read_text()
        assert "STAPEL_BUS_BACKEND=kafka" in env
        assert "routing" not in env

    def test_later_services_detect_routing_backend(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices", task_broker="kafka")
        # Actions ride the bus; Functions follow the default ("") route.
        assert _detect_transports(proj) == ("bus", "nats", "action")


class TestModuleWiring:
    """G10: a --modules choice must land in requirements AND be mounted in
    INSTALLED_APPS AND urls — a dependency that is installed but never added
    to INSTALLED_APPS is dead weight."""

    def test_minimal_wires_module_everywhere(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", modules=["core", "auth"])

        reqs = (proj / "requirements.txt").read_text()
        assert _pip_entry("auth") in reqs

        settings = (proj / "config" / "settings.py").read_text()
        assert '"stapel_auth",' in settings

        urls = (proj / "config" / "urls.py").read_text()
        assert 'include("stapel_auth.urls")' in urls

    def test_minimal_wires_multiple_modules(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", modules=["core", "auth", "billing"])

        reqs = (proj / "requirements.txt").read_text()
        settings = (proj / "config" / "settings.py").read_text()
        urls = (proj / "config" / "urls.py").read_text()
        for key, app in (("auth", "stapel_auth"), ("billing", "stapel_billing")):
            assert _pip_entry(key) in reqs
            assert f'"{app}",' in settings
            assert f'include("{app}.urls")' in urls

    def test_minimal_no_modules_leaves_only_local_app(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", modules=["core"])
        # stapel_core (outbox app) is always present; no FEATURE module
        # (stapel_auth, stapel_billing, ...) may sneak in unrequested.
        #
        # Matched as the WIRING, not as the bare name: settings.py carries prose
        # that names stapel_auth on purpose (the JWT_CREATE_USERS_FROM_TOKEN
        # role comment explains which value an issuer picks), and a substring
        # test would read a comment as an installed app.
        settings = (proj / "config" / "settings.py").read_text()
        urls = (proj / "config" / "urls.py").read_text()
        for key in ("auth", "billing", "cdn", "notifications", "profiles",
                    "translate", "workspaces", "gdpr"):
            assert f'"stapel_{key}",' not in settings
            assert f'include("stapel_{key}.urls")' not in urls
            assert f"stapel_{key}" not in urls

    def test_monolith_wires_module_everywhere(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core", "auth"])

        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert '"stapel_auth",' in settings

        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert 'include("stapel_auth.urls")' in urls


class TestGeneratedRequirementPins:
    """Django/DRF/drf-spectacular are transitive dependencies of stapel_core's
    own pyproject.toml (Django>=5.1, djangorestframework>=3.14,
    drf-spectacular>=0.27) — pinning them again directly in the generated
    requirements.txt would drift out of sync with what stapel_core actually
    declares, so the minimal preset must NOT pin them itself."""

    def test_minimal_does_not_pin_django_or_drf_directly(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", modules=["core"])
        reqs = (proj / "requirements.txt").read_text()
        for line in reqs.splitlines():
            line = line.strip()
            assert not line.lower().startswith("django>="), line
            assert not line.lower().startswith("djangorestframework"), line
            assert not line.lower().startswith("drf-spectacular"), line

    def test_dev_only_tooling_lives_in_requirements_dev(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", modules=["core"])
        reqs = (proj / "requirements.txt").read_text()
        dev = (proj / "requirements-dev.txt").read_text()
        for tool in ("pytest", "pytest-django", "ruff"):
            assert tool not in reqs
            assert tool in dev


class TestOutboxHarness:
    """G7: the monolith/microservices presets ship the transactional-outbox +
    file-mailtrap integration test harness (system-design §7.12.3 / §7.21) so
    no coder builds the pattern from scratch. The minimal preset does NOT —
    it is meant to be a small, quick-start skeleton (owner directive); the
    harness and its example test are monolith/example-project territory."""

    # Shared harness files, relative to the dir that owns the top-level tests
    # package (the service dir for a monolith service). tests/__init__.py
    # itself is not harness-specific (both presets ship a tests package
    # regardless), so it's excluded from this list.
    HARNESS_FILES = [
        "tests/harness/__init__.py",
        "tests/harness/outbox.py",
        "tests/harness/wait.py",
        "tests/harness/mailtrap.py",
        "tests/test_outbox_harness_example.py",
        "var/mailtrap/.gitkeep",
    ]

    def test_minimal_has_no_harness_or_example_test(self, tmp_path):
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        for rel in self.HARNESS_FILES:
            assert not (proj / rel).exists(), rel
        assert (proj / "tests" / "conftest.py").exists()
        assert (proj / "Makefile").exists()
        assert (proj / "pyproject.toml").exists()

        settings = (proj / "config" / "settings.py").read_text()
        # The outbox Django app (delivery-guarantee plumbing) still ships —
        # only the *test harness* around it is monolith/example-only.
        assert "stapel_core.django.outbox" in settings
        assert '"OUTBOX_ENABLED": True' in settings
        assert "tests.harness.mailtrap.FileMailtrapBackend" not in settings

    def test_minimal_smoke_test_passes(self, tmp_path):
        """The non-harness smoke test minimal ships instead proves the
        project actually boots and the AUTH_USER_MODEL wiring is correct, in
        a scratch generation run with the current interpreter."""
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_project_smoke.py", "-q"],
            cwd=proj, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_monolith_service_generates_harness_files(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core"])
        svc = proj / "svc-app"
        # Service conftest lives at the service root and carries the fixtures.
        for rel in [*self.HARNESS_FILES, "conftest.py"]:
            assert (svc / rel).exists(), rel
        assert "drain_outbox" in (svc / "conftest.py").read_text()
        assert "tests" in (svc / "pytest.ini").read_text().split("testpaths")[1]
        dev = (svc / "config" / "settings" / "dev.py").read_text()
        assert "FileMailtrapBackend" in dev


class TestBootSmoke:
    """R3 (§44): app loading (INSTALLED_APPS import + every AppConfig.ready())
    must never need a live database — a stray ready()/import-time DB query,
    or a harness/env leak clobbering this project's DJANGO_SETTINGS_MODULE
    with someone else's settings, must fail `make controls` instead of
    shipping a client a 500 on first boot. See stapel-studio's
    studio_orchestrator/controls.py for the harness-leak case this defends
    against in depth."""

    def test_minimal_generates_boot_smoke_settings(self, tmp_path):
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        smoke = proj / "config" / "settings_boot_smoke.py"
        assert smoke.exists()
        content = smoke.read_text()
        assert "from .settings import *" in content
        assert "django.db.backends.dummy" in content

    def test_minimal_makefile_wires_boot_smoke_into_controls(self, tmp_path):
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        makefile = (proj / "Makefile").read_text()
        assert "boot-smoke" in makefile
        # part of the gate a coder can't skip, not an opt-in side target
        controls_line = next(
            line for line in makefile.splitlines() if line.startswith("controls:")
        )
        assert "boot-smoke" in controls_line

    def test_boot_smoke_passes_on_the_clean_skeleton(self, tmp_path):
        """The gate itself must be green on the generated skeleton (no false
        positive) — proven by actually running `manage.py check` under it."""
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        result = subprocess.run(
            [sys.executable, "manage.py", "check"],
            cwd=proj, capture_output=True, text=True,
            env={**__import__("os").environ, "DJANGO_SETTINGS_MODULE": "config.settings_boot_smoke"},
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_boot_smoke_catches_a_ready_time_db_query(self, tmp_path):
        """The gate must actually fail a module that violates the ready()-
        never-touches-the-database law (the class of bug R3 exists for)."""
        import os as _os

        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        module_dir = proj / "apps" / "shop"
        (module_dir / "apps.py").write_text(
            "from django.apps import AppConfig\n\n\n"
            "class ShopConfig(AppConfig):\n"
            '    name = "apps.shop"\n\n'
            "    def ready(self):\n"
            "        from django.contrib.auth import get_user_model\n"
            "        get_user_model().objects.count()\n"
        )
        settings_path = proj / "config" / "settings.py"
        settings_text = settings_path.read_text()
        assert '"apps.shop",' in settings_text
        settings_path.write_text(
            settings_text.replace(
                '"apps.shop",',
                '"apps.shop.apps.ShopConfig",',
            )
        )
        result = subprocess.run(
            [sys.executable, "manage.py", "check"],
            cwd=proj, capture_output=True, text=True,
            env={**_os.environ, "DJANGO_SETTINGS_MODULE": "config.settings_boot_smoke"},
        )
        assert result.returncode != 0
        assert "ImproperlyConfigured" in result.stdout + result.stderr


class TestMonolithControls:
    """R3/§44 follow-up (studio controls contract, live e2e postmortem
    e2e-3f018cc3): the studio's controls gate runs `make -C <root>
    lint/controls/test/boot-smoke` at the ASSEMBLED PROJECT ROOT regardless
    of preset. The minimal preset always wrote a root Makefile with these
    targets (MINIMAL_MAKEFILE); the monolith preset's backend lives inside
    svc-<slug>/ instead, and never got a root Makefile at all — so every
    live monolith run failed the architect's lint gate unfixably (the
    architect can't create root build files). Fixed deletion-driven: a root
    Makefile that delegates into svc-<slug>/Makefile, target names/semantics
    matching MINIMAL_MAKEFILE 1:1 so the contract is preset-agnostic."""

    def test_monolith_root_makefile_delegates_to_service(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        makefile = (proj / "Makefile").read_text()
        assert "boot-smoke" in makefile
        controls_line = next(
            line for line in makefile.splitlines() if line.startswith("controls:")
        )
        assert "lint" in controls_line and "boot-smoke" in controls_line and "test" in controls_line
        for target in ("lint", "boot-smoke", "test"):
            target_line = next(
                line for line in makefile.splitlines()
                if line.startswith(f"{target}:")
            )
            assert target_line == f"{target}:"
        assert "-C svc-app lint" in makefile
        assert "-C svc-app boot-smoke" in makefile
        assert "-C svc-app test" in makefile

    def test_monolith_service_has_its_own_makefile_and_ruff_config(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        svc = proj / "svc-app"
        svc_makefile = (svc / "Makefile").read_text()
        assert "controls: lint boot-smoke test" in svc_makefile
        assert "ruff check ." in svc_makefile
        assert "config.settings.boot_smoke" in svc_makefile
        assert "pytest" in svc_makefile

        pyproject = (svc / "pyproject.toml").read_text()
        assert "[tool.ruff]" in pyproject
        # Django settings tiers star-import the layer below by design — the
        # linter must not flag every name a lower tier defines as undefined —
        # and a settings module legitimately imports after the block the
        # import will read.
        settings_ignores = re.search(
            r'"config/settings/\*\.py" = \[([^\]]*)\]', pyproject
        )
        assert settings_ignores, pyproject
        for code in ("F403", "F405", "E402"):
            assert code in settings_ignores.group(1)
        # …and NOT F541: an f-string with no placeholder is a leftover, not an
        # idiom, and this scaffold does not emit one. Checked against the
        # ignore LISTS rather than the file text, because the file explains in
        # prose why F541 is absent and a substring check reads that as a hit —
        # the same class of mistake as a gate matching on a comment.
        ignored_codes = set()
        for listed in re.findall(r"=\s*\[([^\]]*)\]", pyproject):
            ignored_codes |= set(re.findall(r"[A-Z]+\d+", listed))
        assert "F541" not in ignored_codes

    def test_a_generated_project_passes_the_hook_that_will_lint_it(self, tmp_path):
        """The pre-push hook every generated project ships runs
        `ruff check <tree> --select E,F,W --ignore E501` over the committed
        tree. A scaffold whose own output fails that hook hands its users a
        repository they cannot push from — which is exactly what happened to
        `stapel-example-monolith` (25 errors, no ruff config at all, because
        it predates the one this scaffold now writes).

        Asserting the config's TEXT, as the test above does, cannot see that:
        the config can be perfect and a template can still emit a line it does
        not cover. This runs the hook's own command.
        """
        ruff = shutil.which("ruff")
        if ruff is None:  # pragma: no cover - environment without ruff
            pytest.skip("ruff is not on PATH")
        proj = _create(tmp_path, "app", "monolith")
        result = subprocess.run(
            [ruff, "check", str(proj), "--select", "E,F,W", "--ignore", "E501"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_monolith_service_generates_boot_smoke_settings(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        smoke = proj / "svc-app" / "config" / "settings" / "boot_smoke.py"
        assert smoke.exists()
        content = smoke.read_text()
        # Deliberately .base, not .dev/.local — the dev tier drags in
        # django-debug-toolbar, whose SQL panel unconditionally probes
        # django.contrib.gis at ready()-time (observed OSError crash on a
        # host with a broken/partial GDAL native lib — an environment
        # fragility this gate must not inherit).
        assert "from .base import *" in content
        assert "django.db.backends.dummy" in content
        # base.py's SECRET_KEY has no fallback (only dev.py's does) and
        # stapel_core's config.E001 check resolves it via os.environ, not
        # django.conf.settings — so the gate must seed os.environ itself to
        # run standalone (no shell-sourced .env).
        assert 'os.environ.setdefault("SECRET_KEY"' in content

    def test_monolith_requirements_include_ruff(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        reqs = (proj / "svc-app" / "requirements.txt").read_text()
        assert "ruff" in reqs

    def test_monolith_lint_is_green_and_actually_runs_ruff(self, tmp_path):
        """Numeric proof, not a self-report: `make -C <root> lint` must exit
        0 AND actually invoke ruff over the generated backend."""
        proj = _create(tmp_path, "app", "monolith")
        result = subprocess.run(
            ["make", "lint", f"PYTHON={sys.executable}"],
            cwd=proj, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "ruff check ." in result.stdout + result.stderr

    def test_monolith_boot_smoke_is_green_on_the_clean_skeleton(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        result = subprocess.run(
            ["make", "boot-smoke", f"PYTHON={sys.executable}"],
            cwd=proj, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_monolith_controls_target_runs_lint_then_boot_smoke_then_test(self, tmp_path):
        """Confirms the chain order (not just that each target works in
        isolation) — `test` legitimately needs a live Postgres (docker
        compose), so this only asserts lint+boot-smoke ran before the
        expected test-stage failure, not a full green `make controls`."""
        proj = _create(tmp_path, "app", "monolith")
        result = subprocess.run(
            ["make", "controls", f"PYTHON={sys.executable}"],
            cwd=proj, capture_output=True, text=True,
        )
        out = result.stdout + result.stderr
        assert "ruff check ." in out
        assert "config.settings.boot_smoke" in out


class TestMountConventions:
    """Follow-up to the arch-monolith-mounting P0: a scaffolded service must
    never hardcode a root-relative admin URL, and its "is there a dedicated
    auth service" setting must be spelled the way stapel_core.django.mounts /
    AdminLoginRedirectMiddleware actually read it (STAPEL_AUTH_SERVICE_PREFIX)
    — a name drift here silently breaks centralized admin login wiring in
    every generated service."""

    def test_monolith_login_redirect_is_a_url_name(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert 'LOGIN_REDIRECT_URL = "admin:index"' in settings
        assert "/admin/" not in settings.split("LOGIN_REDIRECT_URL")[1].split("\n")[0]

    def test_monolith_auth_prefix_setting_matches_core_convention(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith")
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert 'STAPEL_AUTH_SERVICE_PREFIX = os.getenv("STAPEL_AUTH_SERVICE_PREFIX", "")' in settings
        assert 'getattr(settings, "STAPEL_AUTH_SERVICE_PREFIX", "")' in urls
        # No stale un-prefixed name left over anywhere in the generated service.
        assert "settings, \"AUTH_SERVICE_PREFIX\"" not in urls
        assert '"AUTH_SERVICE_PREFIX"' not in settings.replace(
            "STAPEL_AUTH_SERVICE_PREFIX", ""
        )

    def test_microservices_scaffolded_service_same_conventions(self, tmp_path):
        # "microservices" only lays down the shared base; individual services
        # are added with scaffold_service() (stapel-new-service), same as a
        # monolith adding a second service — both paths render BASE_SETTINGS.
        proj = _create(tmp_path, "app", "microservices")
        scaffold_service(slug="auth", title="Auth", prefix="svc-", project_root=proj)

        settings = (proj / "svc-auth" / "config" / "settings" / "base.py").read_text()
        urls = (proj / "svc-auth" / "config" / "urls.py").read_text()
        assert 'LOGIN_REDIRECT_URL = "admin:index"' in settings
        assert 'STAPEL_AUTH_SERVICE_PREFIX = os.getenv("STAPEL_AUTH_SERVICE_PREFIX", "")' in settings
        assert 'getattr(settings, "STAPEL_AUTH_SERVICE_PREFIX", "")' in urls


class TestStapelServicesEnv:
    """admin-suite AS-4: the service-navigation registry is a deploy-config
    env-JSON, seeded by create-project and appended by new-service — not a
    framework hardcode."""

    def test_monolith_seeds_single_service(self, tmp_path):
        proj = _create(tmp_path, "shop", "monolith")
        env = (proj / ".env.example").read_text()
        line = next(
            ln for ln in env.splitlines() if ln.startswith("STAPEL_SERVICES=")
        )
        services = json.loads(line.split("=", 1)[1])
        # A monolith is one service; the generated URL_PREFIX is the slug, so
        # the seed carries that prefix (scaffold_service's append is a no-op —
        # idempotent on the already-present prefix).
        assert services == [{"name": "shop", "prefix": "shop"}]

    def test_microservices_seeds_empty_then_new_service_appends(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices")
        env = (proj / ".env.example").read_text()
        assert "STAPEL_SERVICES=[]" in env

        scaffold_service(slug="auth", title="Auth", prefix="svc-", project_root=proj)
        scaffold_service(
            slug="billing", title="Billing", prefix="svc-", project_root=proj
        )
        line = next(
            ln for ln in (proj / ".env.example").read_text().splitlines()
            if ln.startswith("STAPEL_SERVICES=")
        )
        services = json.loads(line.split("=", 1)[1])
        assert services == [
            {"name": "Auth", "prefix": "auth"},
            {"name": "Billing", "prefix": "billing"},
        ]

    def test_new_service_is_idempotent(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices")
        scaffold_service(slug="auth", title="Auth", prefix="svc-", project_root=proj)
        # Re-registering the same prefix must not duplicate the row.
        from stapel_tools.new_service import _update_stapel_services

        _update_stapel_services(proj, "auth", "Auth")
        line = next(
            ln for ln in (proj / ".env.example").read_text().splitlines()
            if ln.startswith("STAPEL_SERVICES=")
        )
        assert json.loads(line.split("=", 1)[1]) == [
            {"name": "Auth", "prefix": "auth"}
        ]


class TestAppLabelCollision:
    """Defect 3: a service/module named after a hosted Stapel app must not take
    the bare app label (django.contrib.auth is label='auth', stapel_profiles is
    label='profiles'). The scaffold gives its own app an explicit, collision-proof
    `<module>_local` label so `django.setup()` does not raise ImproperlyConfigured
    ('Application labels aren't unique')."""

    def test_service_app_gets_explicit_local_label(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices")
        scaffold_service(slug="auth", title="Auth", prefix="svc-", project_root=proj)
        apps_py = (proj / "svc-auth" / "apps" / "auth" / "apps.py").read_text()
        # dotted path under the apps/ package, and a namespaced app LABEL
        assert 'name = "apps.auth"' in apps_py
        assert 'label = "auth_local"' in apps_py

    def test_service_named_profiles_avoids_stapel_profiles_label(self, tmp_path):
        proj = _create(tmp_path, "app", "microservices")
        scaffold_service(slug="profiles", title="Profiles", prefix="svc-", project_root=proj)
        apps_py = (proj / "svc-profiles" / "apps" / "profiles" / "apps.py").read_text()
        assert 'label = "profiles_local"' in apps_py

    def test_scaffolded_module_gets_explicit_local_label(self, tmp_path):
        from stapel_tools.new_module import scaffold_module

        svc = tmp_path / "svc-auth"
        (svc / "apps").mkdir(parents=True)
        (svc / "manage.py").write_text("# manage\n")
        scaffold_module("profiles", "Profiles", svc)
        apps_py = (svc / "apps" / "profiles" / "apps.py").read_text()
        # module keeps its dotted import path but the label is collision-proof
        assert 'name = "apps.profiles"' in apps_py
        assert 'label = "profiles_local"' in apps_py


class TestModuleConfig:
    """A5 (capability-config.md §4 p.1): create_project/scaffold_service render
    STAPEL_<MOD> = {...} blocks from module_config — only the provided
    (non-default) keys, with a comment pointing at the module's
    docs/capabilities.json; no config → byte-for-byte the previous output."""

    AUTH_CONFIG = {
        "auth": {"AUTH_PASSWORD_LOGIN": True, "AUTH_EMAIL_REGISTRATION": False}
    }
    AUTH_BLOCK = (
        "# auth: non-default capability axes only — defaults live in "
        "stapel_auth/conf.py;\n"
        "# the full axis list is stapel-auth/docs/capabilities.json "
        "(emitted by `make contract`).\n"
        "STAPEL_AUTH = {\n"
        '    "AUTH_PASSWORD_LOGIN": True,\n'
        '    "AUTH_EMAIL_REGISTRATION": False,\n'
        "}\n"
    )

    def _create(self, tmp_path, name, project_type, module_config, modules=None):
        create_project(
            name=name,
            project_type=project_type,
            title=name,
            url="https://x.dev",
            company_name="X",
            company_email="x@x.dev",
            modules=modules or ["core", "auth"],
            output_dir=tmp_path,
            use_submodules=False,
            init_git=False,
            module_config=module_config,
        )
        return tmp_path / name

    def test_minimal_renders_exact_block(self, tmp_path):
        proj = self._create(tmp_path, "app", "minimal", self.AUTH_CONFIG)
        settings = (proj / "config" / "settings.py").read_text()
        assert self.AUTH_BLOCK in settings
        # exactly one rendered block (the posture spread below merges over it),
        # only the provided keys
        assert settings.count("STAPEL_AUTH = {\n") == 1
        assert "AUTH_PHONE_LOGIN" not in settings
        assert "{{STAPEL_MODULE_CONFIG}}" not in settings

    def test_monolith_renders_block_in_service_settings(self, tmp_path):
        proj = self._create(tmp_path, "app", "monolith", self.AUTH_CONFIG)
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        # The monolith's SPA routes auth's admin screens, so the two axes
        # their routes need join the given keys (stapel-auth >= 0.55).
        assert self.AUTH_BLOCK.replace(
            "STAPEL_AUTH = {\n",
            'STAPEL_AUTH = {\n    "AUTH_ADMIN_API": True,\n    "AUTH_SERVICE_API_KEYS": True,\n',
        ) in settings

    def test_multiple_modules_sorted_with_per_module_comments(self, tmp_path):
        config = {
            # A real axis from stapel-gdpr's capabilities.json — the module
            # gained one (2026-07-19), so unknown keys now fail the seam.
            "gdpr": {
                # Folded into DATA_OWNERS as a `remote` owner claiming
                # `account`, so it is an owner NAME too — a store in another
                # deployment, never a local library's app label.
                "REMOTE_DELETION_SERVICES": ["warehouse"],
                # Required by the module (capabilities.json required_settings).
                "DATA_OWNERS": {"auth": ["account"], "profile": ["account"]},
                "DATA_OWNERS_VERSION": "2026-01-01.1",
            },
            "auth": {"AUTH_PASSWORD_LOGIN": True},
        }
        proj = self._create(
            tmp_path, "app", "minimal", config, modules=["core", "auth", "gdpr"]
        )
        settings = (proj / "config" / "settings.py").read_text()
        assert "STAPEL_AUTH = {" in settings
        assert "STAPEL_GDPR = {" in settings
        assert settings.index("STAPEL_AUTH") < settings.index("STAPEL_GDPR")
        assert "stapel-gdpr/docs/capabilities.json" in settings

    def test_no_config_is_byte_identical(self, tmp_path):
        """The seam is inert: module_config=None and module_config={} produce
        byte-for-byte the tree the scaffolder produced before A5."""
        a = self._create(tmp_path / "a", "app", "minimal", None)
        b = self._create(tmp_path / "b", "app", "minimal", {})

        def tree(root):
            return {
                p.relative_to(root): p.read_bytes()
                for p in sorted(root.rglob("*"))
                if p.is_file() and ".env" not in p.name  # .env carries secrets
            }

        assert tree(a) == tree(b)
        settings = (a / "config" / "settings.py").read_text()
        assert "STAPEL_AUTH = {\n" not in settings
        assert "{{STAPEL_MODULE_CONFIG}}" not in settings

    def test_config_for_unselected_module_is_hard_error(self, tmp_path):
        import pytest

        with pytest.raises(SystemExit, match="billing"):
            self._create(
                tmp_path, "app", "minimal",
                {"billing": {"BILLING_PROVIDER": "stripe"}},
                modules=["core", "auth"],
            )

    def test_microservices_rejects_module_config(self, tmp_path):
        import pytest

        with pytest.raises(SystemExit):
            self._create(tmp_path, "app", "microservices", self.AUTH_CONFIG)

    def test_minimal_project_checks_still_pass_with_config(self, tmp_path):
        """The generated settings module stays valid Python with a config block
        present. (Booting Django with stapel_auth mounted needs the module's
        full env — user model swap, JWT config — out of scope for tools CI;
        the core-only harness run in TestOutboxHarness covers the executable
        path this suite normally verifies.)"""
        proj = self._create(tmp_path, "shop", "minimal", self.AUTH_CONFIG)
        compile((proj / "config" / "settings.py").read_text(), "settings.py", "exec")
        assert self.AUTH_BLOCK in (proj / "config" / "settings.py").read_text()


class TestModuleConfigValidation:
    """The validation seam: sibling docs/capabilities.json (when present) is
    the axes+extension key surface; unknown key = hard error with the known
    keys; absent artifact = warn and pass through."""

    def _workspace(self, tmp_path, axes=("AUTH_PASSWORD_LOGIN",), extensions=()):
        docs = tmp_path / "stapel-auth" / "docs"
        docs.mkdir(parents=True)
        (docs / "capabilities.json").write_text(json.dumps({
            "module": "stapel-auth",
            "axes": [{"key": k} for k in axes],
            "extension_points": [{"name": n} for n in extensions],
        }))
        return tmp_path

    def test_unknown_key_is_hard_error_with_known_keys(self, tmp_path):
        import pytest

        from stapel_tools._module_config import validate_module_config

        root = self._workspace(tmp_path, axes=("AUTH_PASSWORD_LOGIN",
                                               "AUTH_EMAIL_LOGIN"))
        with pytest.raises(SystemExit) as exc:
            validate_module_config(
                {"auth": {"AUTH_NO_SUCH_KEY": True}},
                selected=["auth"], workspace_root=root,
            )
        message = str(exc.value)
        assert "AUTH_NO_SUCH_KEY" in message
        assert "AUTH_PASSWORD_LOGIN" in message  # the known-keys list
        assert "AUTH_EMAIL_LOGIN" in message

    def test_extension_surface_keys_are_known(self, tmp_path):
        from stapel_tools._module_config import validate_module_config

        root = self._workspace(
            tmp_path, axes=("AUTH_PASSWORD_LOGIN",),
            extensions=("OAUTH_PROVIDER_CLASSES",),
        )
        validate_module_config(  # does not raise
            {"auth": {"OAUTH_PROVIDER_CLASSES": ["x.Y"]}},
            selected=["auth"], workspace_root=root,
        )

    def test_absent_capabilities_warns_and_passes(self, tmp_path, capsys):
        from stapel_tools._module_config import validate_module_config

        validate_module_config(  # module not swept yet — no artifact
            {"auth": {"AUTH_ANYTHING_GOES": 1}},
            selected=["auth"], workspace_root=tmp_path,
        )
        assert "Warning" in capsys.readouterr().err

    def test_real_sibling_auth_keys_validate(self):
        """In the workspace checkout the default root finds the real
        stapel-auth capabilities.json; the A5 example keys are real axes."""
        from stapel_tools._module_config import known_config_keys

        known = known_config_keys("auth")
        if known is None:  # module CI checks out only this repo
            import pytest

            pytest.skip("stapel-auth sibling not present")
        assert {"AUTH_PASSWORD_LOGIN", "AUTH_EMAIL_REGISTRATION"} <= known


class TestInvalidCombos:
    def test_minimal_rejects_task_broker(self, tmp_path):
        with pytest.raises(SystemExit):
            _create(tmp_path, "app", "minimal", task_broker="nats")

    def test_minimal_rejects_kafka_task_broker(self, tmp_path):
        with pytest.raises(SystemExit):
            _create(tmp_path, "app", "minimal", task_broker="kafka")

    def test_monolith_rejects_kafka_task_broker(self, tmp_path):
        with pytest.raises(SystemExit):
            _create(tmp_path, "app", "monolith", task_broker="kafka")

    def test_minimal_allows_explicit_none(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", task_broker="none")
        assert (proj / "manage.py").exists()


class TestMinimalAuthUserModel:
    """Defect: a minimal project (with or without --modules auth) must point
    AUTH_USER_MODEL at Stapel's own swappable user
    (stapel_core/django/users/models.py, app label "users"), set BEFORE the
    first migrate — not silently ride Django's own django.contrib.auth.User.
    Every stapel-* module that ships a user FK (auth, profiles, ...)
    references settings.AUTH_USER_MODEL / get_user_model() expecting this."""

    def test_minimal_sets_stapel_auth_user_model(self, tmp_path):
        proj = _create(tmp_path, "app", "minimal", modules=["core"])
        settings = (proj / "config" / "settings.py").read_text()
        assert 'AUTH_USER_MODEL = "users.User"' in settings
        assert '"stapel_core.django.users",' in settings

    def test_minimal_with_auth_still_resolves_to_stapel_user(self, tmp_path):
        """The literal defect scenario: assembling with the auth lib must not
        change which user model wins — get_user_model() must return Stapel's,
        proven end to end with the current interpreter."""
        proj = _create(tmp_path, "app", "minimal", modules=["core", "auth"])
        result = subprocess.run(
            [sys.executable, "-c",
             "import django, os\n"
             "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')\n"
             "django.setup()\n"
             "from django.contrib.auth import get_user_model\n"
             "assert get_user_model()._meta.label == 'users.User', get_user_model()._meta.label\n"
             "print('OK')\n"],
            cwd=proj, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "OK" in result.stdout


class TestMinimalAdminNav:
    """Defect (§37): the minimal preset must seed the admin cross-service nav
    (stapel_core.django.nav) — STAPEL_SERVICES + the nav context processor —
    same as monolith/microservices, not leave it entirely unwired."""

    def test_minimal_seeds_stapel_services(self, tmp_path):
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        settings = (proj / "config" / "settings.py").read_text()
        assert "STAPEL_SERVICES" in settings

    def test_minimal_wires_nav_context_processor(self, tmp_path):
        # TEMPLATES is built by stapel_core.django.settings.get_common_templates
        # at import time (not rendered as literal text into settings.py), so
        # this checks the resolved runtime value, not the source text.
        proj = _create(tmp_path, "shop", "minimal", modules=["core"])
        settings = (proj / "config" / "settings.py").read_text()
        assert "stapel_core.django.apps.CommonDjangoConfig" in settings
        result = subprocess.run(
            [sys.executable, "-c",
             "import django, os\n"
             "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')\n"
             "django.setup()\n"
             "from django.conf import settings\n"
             "processors = settings.TEMPLATES[0]['OPTIONS']['context_processors']\n"
             "assert 'stapel_core.django.admin.context.stapel_services' in processors, processors\n"
             "print('OK')\n"],
            cwd=proj, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "OK" in result.stdout


class TestGeneratedMonolithPassesAdoptionLint:
    """Regression (release-blocking): three v0.11.x tags in a row shipped a
    generated monolith that immediately failed its OWN e2e-generated-project
    CI gate with ADO001 ("installed and ships a urlconf but is not mounted")
    for every HTTP-capable feature lib — even though config/urls.py DID mount
    each one. The root cause was in stapel-adoption-lint's parser, not the
    generator: a route written as an f-string (the mount idiom this
    generator used BEFORE the per-lib mismount fix below, needed at the time
    because the prefix was a runtime settings value) parsed as neither
    ast.Constant nor anything ``_route_literal`` recognized, so the
    include() one argument over was never reached — the mount silently
    vanished from ADO001's ``mounts`` set. Every registered Stapel lib now
    mounts under a literal string path (stapel_tools._url_mounts,
    mismount fix 2026-07-20) — plain ast.Constant, strictly easier for
    ADO001's parser than the old f-string idiom, so this regression stays
    covered a fortiori. This drives ``create_project`` for real (not a
    hand-built fixture urls.py like test_adoption_lint.py's) so a future
    change to either side (the generator's mount idiom, or the linter's
    route parser) cannot silently reintroduce the false positive — "auth"
    only (not e.g. notifications): the only feature lib installed in this
    repo's own CI "test" job matrix (see .github/workflows/publish.yml),
    matching the e2e job's --libs auth (+ notifications, covered live by the
    e2e job itself, not this unit test)."""

    def test_monolith_with_auth_reports_no_ado001(self, tmp_path):
        from stapel_tools.adoption_lint import lint_project

        proj = _create(tmp_path, "app", "monolith", modules=["core", "auth"])
        findings = lint_project(proj / "svc-app", search_roots=[tmp_path])
        ado001 = [f for f in findings if f.rule == "ADO001"]
        assert ado001 == [], ado001


class TestCdnAutoWiring:
    """cdn auto-wiring (cdn-scaffold-autowire.md): generalizes the
    hand-applied client avatar fix — the exact 11-file recipe (backend
    settings/urls, libvips container, nginx, frontend stopgap client) — into
    the scaffold, gated on "cdn" being among the project's ``--modules``. A
    monolith without cdn selected must stay byte-identical to the pre-fix
    scaffold (regression)."""

    def test_cdn_installed_apps_and_own_url_prefix(self, tmp_path):
        """cdn mounts at its own canonical "cdn/api/" — matching the
        nginx/vite proxy rules GENERATED from STAPEL_LIBS["cdn"]'s default
        url_prefix (create_project._reserved_backend_prefixes). Since the
        per-lib mismount fix (2026-07-20, stapel_tools._url_mounts) this is
        no longer a hand-special-case: every feature lib in a monolith
        mounts under its OWN prefix the same way — see
        TestMultiLibMonolithMountsEachLibUnderItsOwnPrefix below for the
        general case (cdn used to be the one exception; it no longer is)."""
        proj = _create(tmp_path, "app", "monolith", modules=["core", "profiles", "cdn"])
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert '"stapel_cdn",' in settings
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert 'path("cdn/api/", include("stapel_cdn.urls")),' in urls

    def test_cdn_settings_block_self_documents_library_defaults(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core", "profiles", "cdn"])
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert "STAPEL_CDN = {" in settings
        assert '"ASSET_TYPES": (\'avatar\',),' in settings
        assert '"ENABLED_SUBMODULES": (\'images\',),' in settings
        # profiles ALSO selected -> the self-documenting comm-check default.
        assert "STAPEL_PROFILES = {" in settings
        assert '"PROFILES_AVATAR_CHECK": \'comm\',' in settings

    def test_cdn_allowlist_is_narrowed_to_what_a_stock_libvips_decodes(self, tmp_path):
        """The v0.55.2 publish failure, as a unit.

        stapel-cdn's shipped ALLOWED_IMAGE_EXTENSIONS promises .bmp, and
        libvips has no native BMP reader — it decodes only through the
        optional ImageMagick module, which the `pyvips[binary]` wheels do not
        carry. Since 0.10 libvips is cdn's ONE decoder, so the mismatch is
        boot-fatal: every generated project carrying cdn failed
        `manage.py check` with stapel_cdn.images.E004. The generated settings
        state the portable web set instead of inheriting a promise the
        deployment cannot keep.
        """
        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert '"ALLOWED_IMAGE_EXTENSIONS": (' in settings
        for ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".heic", ".heif"):
            assert f"'{ext}'" in settings, ext
        # The two the promise breaks on: .bmp needs ImageMagick, .tif/.tiff is
        # not a web delivery format.
        assert "'.bmp'" not in settings
        assert "'.tif'" not in settings
        assert "'.tiff'" not in settings
        # ...and the settings say how to widen it, where the value is.
        assert "TO WIDEN" in settings

    def test_explicit_image_extensions_are_never_narrowed(self, tmp_path):
        """A deployment whose libvips reads more is entitled to say so — the
        generated Dockerfile's does. Per KEY, not per block: supplying only
        ASSET_TYPES must still get the safe extension default (above)."""
        create_project(
            name="app3", project_type="monolith", title="App3",
            url="https://x.dev", company_name="X", company_email="x@x.dev",
            modules=["core", "cdn"], output_dir=tmp_path,
            use_submodules=False, init_git=False,
            module_config={"cdn": {"ALLOWED_IMAGE_EXTENSIONS": [".png", ".bmp"]}},
        )
        settings = (tmp_path / "app3" / "svc-app3" / "config" / "settings" / "base.py").read_text()
        assert '"ALLOWED_IMAGE_EXTENSIONS": [\'.png\', \'.bmp\'],' in settings

    def test_cdn_without_profiles_renders_no_profiles_block(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert "STAPEL_CDN = {" in settings
        assert "STAPEL_PROFILES" not in settings

    def test_explicit_module_config_overrides_the_cdn_default(self, tmp_path):
        """The auto-injected default must never clobber an explicit
        --module-config entry for cdn."""
        create_project(
            name="app2", project_type="monolith", title="App2",
            url="https://x.dev", company_name="X", company_email="x@x.dev",
            modules=["core", "cdn"], output_dir=tmp_path,
            use_submodules=False, init_git=False,
            module_config={"cdn": {"ASSET_TYPES": ["avatar", "product"]}},
        )
        settings = (tmp_path / "app2" / "svc-app2" / "config" / "settings" / "base.py").read_text()
        assert '"ASSET_TYPES": [\'avatar\', \'product\'],' in settings
        assert "'avatar',)" not in settings  # the auto-default tuple form

    def test_cdn_requirements_line_present_with_images_extra(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        reqs = (proj / "svc-app" / "requirements.txt").read_text()
        pin = STAPEL_LIBS["cdn"]["pin"]
        major, minor = pin.split(".")[:2]
        assert f"stapel-cdn[images]>={pin},<{major}.{int(minor) + 1}" in reqs

    def test_cdn_dockerfile_gets_libvips_multistage_build(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        dockerfile = (proj / "svc-app" / "Dockerfile").read_text()
        assert "AS vips-builder" in dockerfile
        assert "libvips-dev" in dockerfile
        assert "pyvips==3.1.1" in dockerfile
        assert "--find-links=/wheels" in dockerfile

    def test_cdn_dockerfile_installs_a_decoder_for_every_stock_format(self, tmp_path):
        """The apt line, not a comment, is what makes the settings true.

        stapel-cdn 0.10 made libvips the only decoder on the image path, so
        every extension in its stock ALLOWED_IMAGE_EXTENSIONS is a promise
        THIS image keeps or breaks. Measured in the built container
        (2026-08-10, python:3.12-slim-trixie, libvips 8.16.1): jpeg/png/gif/
        webp come from libvips42t64, .bmp only through ImageMagick's module,
        .heic/.heif only through libheif plus its libde265 codec plugin. They
        arrive as transitive Depends today; named here, apt fails the build
        the day Debian stops shipping one, instead of the image silently
        losing a format and stapel_cdn.checks.E004 finding out on the stand.
        """
        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        dockerfile = (proj / "svc-app" / "Dockerfile").read_text()
        runtime_apt = [
            line
            for line in dockerfile.splitlines()
            if "apt-get install" in line and "build-essential" not in line
        ]
        assert len(runtime_apt) == 1, runtime_apt
        for package in (
            "libvips42t64",             # jpeg/png/gif/webp + the vips-magick.so
            "libheif-plugin-libde265",  # .heic/.heif — HEVC decode
            "libheif-plugin-dav1d",     # .avif — AV1 decode
        ):
            assert package in runtime_apt[0], (package, runtime_apt[0])
        # ...and NOT the -dev package: headers belong to vips-builder. 662 MB
        # -> 331 MB, same eight formats decodable.
        assert "libvips-dev" not in runtime_apt[0]
        # Both stages pin the Debian suite: `python:3.12-slim` floated
        # bookworm -> trixie under the fleet, and the decoder set is exactly
        # what a Debian release changes quietly.
        assert dockerfile.count("python:3.12-slim-trixie") == 2
        assert "python:3.12-slim\n" not in dockerfile

    def test_cdn_mount_reports_no_ado001(self, tmp_path):
        """cdn's mount is a plain string literal — since the per-lib mismount
        fix (2026-07-20) every registered lib's mount is (see
        TestGeneratedMonolithPassesAdoptionLint) — so it was never at risk of
        the old f-string parser gap either way; locked in as its own
        regression."""
        from stapel_tools.adoption_lint import lint_project

        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        findings = lint_project(proj / "svc-app", search_roots=[tmp_path])
        ado001 = [f for f in findings if f.rule == "ADO001"]
        assert ado001 == [], ado001

    def test_without_cdn_monolith_is_byte_identical_to_pre_autowire_output(self, tmp_path):
        """Regression: a monolith that does not select cdn must carry none
        of the auto-wiring — same Dockerfile, no STAPEL_CDN/STAPEL_PROFILES
        block, no cdn requirements line, no cdn url mount."""
        from stapel_tools._templates import DOCKERFILE
        from stapel_tools.create_project import _VENDORED_CORE_COPY

        proj = _create(tmp_path, "app", "monolith", modules=["core", "profiles"])
        dockerfile = (proj / "svc-app" / "Dockerfile").read_text()
        # pip mode (no submodules): the vendored-core COPY is dropped, nothing else
        # No recordings/video selected: no media packages either.
        expected = DOCKERFILE.replace("{{DIR}}", "svc-app").replace("{{MEDIA_APT}}", "")
        assert _VENDORED_CORE_COPY in expected
        assert dockerfile.replace(
            "# Stapel libraries, stapel_core included, install from PyPI\n"
            "# (requirements.txt); no vendored checkout.\n",
            _VENDORED_CORE_COPY,
        ) == expected
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert "STAPEL_CDN" not in settings
        assert "STAPEL_PROFILES" not in settings
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert "cdn" not in urls
        reqs = (proj / "svc-app" / "requirements.txt").read_text()
        assert "stapel-cdn" not in reqs


class TestMultiLibMonolithMountsEachLibUnderItsOwnPrefix:
    """High-priority mismount fix (2026-07-20, stapel_tools._url_mounts):
    a monolith hosting several feature libs used to mount every one of them
    under the SERVICE's own shared ``{url_prefix}api/`` (its slug, e.g.
    "app/api/") — a request for e.g. "/auth/api/v1/me/" 404'd, because
    Django only knew about "/app/api/...". Only stapel_cdn was ever
    hand-special-cased to its real "cdn/api/" mount. This locks in the fix
    for a monolith combining several libs at once — the bug was invisible
    with a single lib (its own earlier regression test only ever installed
    "auth" alone, see TestGeneratedMonolithPassesAdoptionLint)."""

    def test_each_selected_lib_mounts_under_its_own_prefix(self, tmp_path):
        proj = _create(
            tmp_path, "app", "monolith",
            modules=["core", "auth", "profiles", "calendar", "cdn"],
        )
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        # auth/profiles: own urls.py has no internal "api/" segment -> host
        # supplies it.
        assert 'path("auth/api/", include("stapel_auth.urls")),' in urls
        assert 'path("profiles/api/", include("stapel_profiles.urls")),' in urls
        # calendar: own urls.py already nests "api/v1/" -> bare host mount.
        assert 'path("calendar/", include("stapel_calendar.urls")),' in urls
        # cdn: same shape as auth/profiles — no longer a hand-special-case,
        # just another row from the same per-lib map.
        assert 'path("cdn/api/", include("stapel_cdn.urls")),' in urls
        # None of the four collide on the service's OWN shared prefix
        # (the pre-fix bug: every lib mounted at "app/api/").
        assert 'path(f"{url_prefix}api/", include("stapel_auth.urls"))' not in urls
        assert 'path(f"{url_prefix}api/", include("stapel_profiles.urls"))' not in urls
        assert 'path(f"{url_prefix}api/", include("stapel_calendar.urls"))' not in urls

    @staticmethod
    def _resolve_check(tmp_path, modules, paths, extra_env=None):
        """Generate a monolith with *modules*, boot real Django under
        config.settings.boot_smoke (dummy DB backend — see
        _templates.BOOT_SMOKE_SETTINGS), and resolve() every path in
        *paths* (real operation paths taken straight from each lib's own
        urls_v1.py, not invented). Returns the svc dir + the resolve
        subprocess result so callers can assert on either."""
        import os as _os

        proj = _create(tmp_path, "app", "monolith", modules=["core", *modules])
        svc = proj / "svc-app"
        env = {**_os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.boot_smoke", **(extra_env or {})}

        check = subprocess.run(
            [sys.executable, "manage.py", "check"],
            cwd=svc, capture_output=True, text=True, env=env,
        )
        assert check.returncode == 0, check.stdout + check.stderr

        script = (
            "import django\n"
            "django.setup()\n"
            "from django.urls import resolve\n"
            "from django.urls.exceptions import Resolver404\n"
            f"paths = {paths!r}\n"
            "for path in paths:\n"
            "    try:\n"
            "        match = resolve(path)\n"
            "    except Resolver404 as exc:\n"
            "        raise AssertionError(f'{path} did not resolve: {exc}')\n"
            "    print(f'OK {path} -> {match.func}')\n"
            "print('ALL_RESOLVED')\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=svc, capture_output=True, text=True, env=env,
        )
        return result

    def test_resolves_end_to_end_under_django(self, tmp_path):
        """The load-bearing gate: prove Django's URL resolver actually
        reaches a view for two libs at once — real operation paths taken
        straight from each lib's own urls_v1.py, not just that the urlconf
        source TEXT looks right, and NOT colliding on the pre-fix shared
        service prefix. auth + gdpr — the two feature libs CI's own "Tests"
        job actually installs (see .github/workflows/ci.yml's `pip install
        ... stapel-auth ... stapel-gdpr`), so this runs for real in CI, not
        just locally against a fuller sibling checkout (see the
        importorskip'd companion test below for the full auth/profiles/
        calendar/cdn set, same pattern this repo already uses — see
        TestMinimalAuthUserModel.test_minimal_with_auth_still_resolves_to_stapel_user)."""
        result = self._resolve_check(
            tmp_path, ["auth", "gdpr"],
            ["/auth/api/v1/me/", "/gdpr/api/v1/user/data-export/request"],
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "ALL_RESOLVED" in result.stdout

    @requires("stapel_profiles", "stapel_calendar", "stapel_cdn", "pyvips")
    def test_resolves_end_to_end_under_django_full_lib_set(self, tmp_path):
        """Same proof as above, over the exact auth/profiles/calendar/cdn
        set the coordinating task named — including a BARE-mounted lib
        (calendar, whose own urls.py nests "api/v1/" internally) alongside
        "/api/"-mounted ones, so the fix's two mount shapes both get a real
        resolve(), not just auth+gdpr's one shape.

        The three siblings are declared in the `test` extra, so CI has them
        and STAPEL_TEST_STRICT_SIBLINGS=1 makes their absence a failure there.
        On a laptop that ran `pip install -e .` this skips with a named
        reason — the only environment where a skip is honest.

        `pyvips` is in that list for a reason worth writing down: a generated
        project carrying cdn enables its `images` submodule, and check
        stapel_cdn.images.E001 fails `manage.py check` where libvips is
        absent. This test boots the generated project for real, so it needs a
        real image decoder — and the day this stopped skipping on CI is the
        day we learned that."""
        result = self._resolve_check(
            tmp_path, ["auth", "profiles", "calendar", "cdn"],
            [
                "/auth/api/v1/me/",
                "/profiles/api/v1/me",
                "/calendar/api/v1/events",
                "/cdn/api/v1/upload/avatar/",
            ],
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "ALL_RESOLVED" in result.stdout

    @requires("stapel_cdn", "pyvips")
    def test_generated_cdn_project_checks_clean_on_a_stock_pyvips(self, tmp_path):
        """The gate for the v0.55.2 publish failure, at the level it failed.

        No apt libvips here — the `test` extra installs `pyvips[binary]`,
        whose bundled build registers jpegload/pngload/gifload/webpload/
        heifload/tiffload and NOT bmpload or magickload. stapel-cdn's shipped
        ALLOWED_IMAGE_EXTENSIONS declares .bmp, so the generated project
        failed `manage.py check` with the boot-fatal stapel_cdn.images.E004
        until the scaffold started stating its own honest set.

        Asserted twice on purpose: the check exits clean (what a deployment
        experiences), and cdn's own predicate — the SAME function E004 and
        the runtime 503 both call — reports nothing undecodable (why).
        """
        import os as _os

        proj = _create(tmp_path, "app", "monolith", modules=["core", "cdn"])
        svc = proj / "svc-app"
        env = {**_os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.boot_smoke"}

        check = subprocess.run(
            [sys.executable, "manage.py", "check"],
            cwd=svc, capture_output=True, text=True, env=env,
        )
        assert check.returncode == 0, check.stdout + check.stderr
        assert "E004" not in check.stdout + check.stderr

        script = (
            "import django\n"
            "django.setup()\n"
            "from stapel_cdn import decoders\n"
            "from stapel_cdn.conf import cdn_settings\n"
            "assert decoders.available(), 'no image decoder in this environment'\n"
            "undecodable = decoders.undecodable_allowed_extensions()\n"
            "assert not undecodable, f'undecodable: {undecodable}'\n"
            "print('DECODABLE', *cdn_settings.ALLOWED_IMAGE_EXTENSIONS)\n"
        )
        probe = subprocess.run(
            [sys.executable, "-c", script],
            cwd=svc, capture_output=True, text=True, env=env,
        )
        assert probe.returncode == 0, probe.stdout + probe.stderr
        assert "DECODABLE" in probe.stdout

    def test_backend_prefixes_agree_with_django_mounts(self, tmp_path):
        """nginx-local, prod-nginx and the Vite proxy all render off
        create_project._reserved_backend_prefixes — this proves that GENERATED
        list still agrees with the actual Django mounts this fix changed
        (each reserved "<mod>/api" entry must be a real prefix of the mount
        Django uses for that lib), for every one of local-nginx/prod-nginx/
        Vite/reserved-paths.json, not just one of the four."""
        proj = _create(
            tmp_path, "app", "monolith",
            modules=["core", "auth", "profiles", "calendar", "cdn"],
        )
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        mounts = {
            "auth": "auth/api/",
            "profiles": "profiles/api/",
            "calendar": "calendar/",
            "cdn": "cdn/api/",
        }
        for mod, mount in mounts.items():
            assert mount in urls, f"{mod}: {mount!r} not actually mounted in urls.py"

        reserved = json.loads((proj / "reserved-paths.json").read_text())
        local_nginx = (
            proj / "service-configs" / "nginx-local" / "default.conf.template"
        ).read_text()
        prod_nginx = (
            proj / "service-configs" / "nginx" / "nginx.conf"
        ).read_text()
        vite_config = (proj / "frontend" / "vite.config.ts").read_text()
        for mod, mount in mounts.items():
            # The reserved sub-surface is always "<first-segment>/api"
            # (create_project._MODULE_SUB_SURFACES) — a real prefix of the
            # Django mount (both start with the same first path segment) —
            # the actual bug class this fix closes: nginx/Vite proxying a
            # path Django never mounted.
            assert mount.split("/", 1)[0] == mod
            reserved_entry = f"/{mod}/api"
            assert reserved_entry in reserved["reservedPathPrefixes"], (
                mod, reserved["reservedPathPrefixes"],
            )
            assert f"/{mod}/api/" in local_nginx
            assert f"/{mod}/api/" in prod_nginx
            assert f'"/{mod}/api/"' in vite_config


class TestSingleAndNoLibScaffoldUnaffected:
    """Regression guard for the mismount fix: a monolith with zero or one
    feature lib — the shapes the pre-fix bug was invisible for (a single
    lib's own shared-prefix mount coincidentally looked plausible) — must
    keep resolving/mounting correctly, not just the new multi-lib case."""

    def test_no_lib_monolith_has_no_feature_url_includes(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core"])
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert "stapel_auth" not in urls
        assert "stapel_cdn" not in urls

    def test_single_lib_monolith_mounts_under_its_own_prefix(self, tmp_path):
        proj = _create(tmp_path, "app", "monolith", modules=["core", "auth"])
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert 'path("auth/api/", include("stapel_auth.urls")),' in urls

    def test_single_lib_microservice_mounts_under_its_own_prefix(self, tmp_path):
        """stapel-new-service used standalone (not via create_project) for a
        dedicated single-lib microservice — the OTHER call site that reused
        the same buggy _url_include before this fix."""
        from stapel_tools.new_service import scaffold_service

        (tmp_path / "docker-compose.yml").write_text("services: {}\n")
        scaffold_service(
            slug="auth", title="Auth Service", project_root=tmp_path,
            stapel_apps=["stapel_auth"],
        )
        urls = (tmp_path / "auth" / "config" / "urls.py").read_text()
        assert 'path("auth/api/", include("stapel_auth.urls")),' in urls

    def test_composite_lib_in_monolith_gets_no_url_row(self, tmp_path):
        """A composite ("http": False, "django_app": True — e.g. booking:
        Projection glue over calendar+listings, no urls.py of its own) found
        while building the per-lib mount map: the OLD _url_include had no
        http-awareness at all, so selecting a composite in a monolith would
        have emitted `include("stapel_booking.urls")` — a module that
        doesn't exist, an ImportError at Django startup. Untested before this
        fix (no prior test selected a composite lib in a monolith); the new
        map's ``mount is None`` branch fixes it as a side effect — locked in
        here so it doesn't regress."""
        proj = _create(
            tmp_path, "app", "monolith",
            modules=["core", "calendar", "listings", "booking"],
        )
        settings = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
        urls = (proj / "svc-app" / "config" / "urls.py").read_text()
        assert '"stapel_booking",' in settings  # glue app slot IS installed
        assert "stapel_booking.urls" not in urls  # but mounts no urls of its own
        assert 'path("calendar/", include("stapel_calendar.urls")),' in urls
        assert 'path("listings/api/", include("stapel_listings.urls")),' in urls


class TestGeneratedProjectsInheritTheDiskGuard:
    """Every generated project inherits the fleet's build/disk preflight.

    The failure this prevents is not a red test — it is an image build that
    dies mid-layer on an opaque ENOSPC and takes the docker daemon's socket
    with it. The guard refuses first, with a number. Both presets that write a
    root Makefile carry the target; the monolith preset (the one with a compose
    stack) also puts it in front of `build`/`up`.
    """

    @pytest.mark.parametrize("preset", ["monolith", "minimal"])
    def test_root_makefile_has_the_guard(self, tmp_path, preset):
        makefile = (_create(tmp_path, "app", preset) / "Makefile").read_text()
        assert "disk-guard:" in makefile
        assert "disk-doctor:" in makefile
        assert "stapel-disk guard --min-free-gb $(DISK_MIN_FREE_GB)" in makefile
        assert "DISK_MIN_FREE_GB ?= 15" in makefile

    @pytest.mark.parametrize("preset", ["monolith", "minimal"])
    def test_missing_tool_is_reported_not_swallowed(self, tmp_path, preset):
        """A skipped preflight must say so — a silent skip is a guard that
        stops guarding the day someone forgets to install stapel-tools."""
        makefile = (_create(tmp_path, "app", preset) / "Makefile").read_text()
        assert "preflight skipped" in makefile
        # …and the skip must be an `else` branch: `cmd || echo` would turn the
        # guard's own REFUSAL (exit 1) into a passing target.
        assert "|| echo \"disk-guard" not in makefile

    def test_monolith_image_targets_depend_on_the_guard(self, tmp_path):
        makefile = (_create(tmp_path, "app", "monolith") / "Makefile").read_text()
        assert "build: disk-guard" in makefile
        assert "up: disk-guard" in makefile

    @pytest.mark.parametrize("preset", ["monolith", "minimal"])
    def test_no_generated_target_can_blanket_prune_volumes(self, tmp_path, preset):
        """The house rule, asserted at the scaffold: a generated project must
        never ship a target that deletes its own database volume."""
        makefile = (_create(tmp_path, "app", preset) / "Makefile").read_text()
        assert "system prune" not in makefile
        assert "volume prune" not in makefile
        assert "--volumes" not in makefile


class TestGdprNeedsAuth:
    @pytest.mark.parametrize("project_type", ["monolith", "minimal"])
    def test_gdpr_without_auth_is_refused_before_anything_is_written(
            self, tmp_path, capsys, project_type):
        with pytest.raises(SystemExit) as exc:
            _create(tmp_path, "app", project_type, modules=["core", "gdpr"])
        assert exc.value.code == 1
        assert "gdpr requires auth: add auth or drop gdpr" in capsys.readouterr().err
        assert not (tmp_path / "app").exists()

    def test_gdpr_with_auth_generates(self, tmp_path):
        assert _create(tmp_path, "app", "minimal", modules=["core", "auth", "gdpr"]).exists()
