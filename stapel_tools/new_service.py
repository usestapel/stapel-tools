"""
stapel-new-service — scaffold a new Stapel/Django microservice.

Creates the full directory structure for a service and wires it into
compose files, nginx, prometheus, and VSCode if those files are found.

Usage:
    stapel-new-service auth
    stapel-new-service auth --title "Auth Service" --prefix iron
    stapel-new-service auth --celery
    stapel-new-service auth --project-root /path/to/monorepo
"""

import argparse
import json
import keyword
import re
import sys
from pathlib import Path
from typing import Optional

from ._boot_templates import SCHEMA_HEALTH_PY
from ._templates import (
    ADMIN_PY,
    APP_PY,
    ASGI_PY,
    BASE_SETTINGS,
    BOOT_SMOKE_SETTINGS,
    BOOTSTRAP_SH,
    CELERY_APP_PY,
    CONFIG_INIT_PY,
    DEV_SETTINGS,
    DOCKERFILE,
    LOCAL_SETTINGS,
    MANAGE_PY,
    MODELS_PY,
    PG_MARKER_CONFTEST,
    PROD_SETTINGS,
    PYTEST_INI,
    REQUIREMENTS_TXT,
    SERVICE_YML,
    SVC_MAKEFILE,
    SVC_PYPROJECT,
    TEST_MODELS_PY,
    TEST_PG_PROFILE_PY,
    TEST_SETTINGS,
    URLS_PY,
    VERSION_TXT,
    WSGI_PY,
)

# ---------------------------------------------------------------------------
# Root detection
# ---------------------------------------------------------------------------


def find_project_root(start: Path) -> Optional[Path]:
    markers = {"docker-compose.yml", "docker-compose.base.yml", "services.conf"}
    current = start.resolve()
    for _ in range(6):
        if any((current / m).exists() for m in markers):
            return current
        if current.parent == current:
            break
        current = current.parent
    return None


# ---------------------------------------------------------------------------
# Template rendering
# ---------------------------------------------------------------------------


def render(template: str, ctx: dict) -> str:
    result = template
    for key, value in ctx.items():
        result = result.replace(f"{{{{{key}}}}}", value)
    return result


def make_context(
    slug: str,
    title: str,
    prefix: str,
    stapel_apps: list[str] | None = None,
    action_transport: str = "inprocess",
    function_transport: str = "inprocess",
    task_dispatch: str = "action",
    module_config: dict[str, dict] | None = None,
    auth_composition=None,
) -> dict:
    from ._auth_model import (
        merge_auth_axes,
        render_base_posture,
        render_local_posture,
        resolve,
    )
    from ._module_config import (
        inject_instance_workspace,
        inject_recordings_ownership,
        render_settings_block,
    )

    module = slug.replace("-", "_")
    module_cap = "".join(p.capitalize() for p in module.split("_"))
    dir_name = f"{prefix}{slug}" if prefix else slug
    apps = stapel_apps or []
    stapel_apps_block = "".join(f'\n    "{app}",' for app in apps)

    def _url_include(app: str) -> str:
        # Per-lib mount (mismount fix, 2026-07-20): each Stapel feature lib
        # mounts at its OWN canonical prefix (stapel_tools._url_mounts,
        # derived from create_project.STAPEL_LIBS — cross-checked against
        # each lib's own urls.py) — NOT this service's shared
        # {url_prefix}api/. Mounting every lib at the shared prefix collided
        # every lib's routes onto the same path the instant a service (e.g.
        # a monolith) hosted more than one — cdn used to be the one
        # hand-special-cased exception; it is now just one entry in the same
        # map, nothing special about it anymore.
        from ._url_mounts import known_apps, url_mount_for

        if app in known_apps():
            mount = url_mount_for(app)
            if mount is None:
                return ""  # headless lib (composite glue / pure-pip dep): no url row
            return f'\n    path("{mount}", include("{app}.urls")),'
        # Not a registered Stapel lib (a project-local/custom app passed via
        # --stapel-apps): legacy behavior — mount under the service's own
        # shared prefix at Django runtime, since we have no data to derive
        # anything more precise for it.
        return f'\n    path(f"{{url_prefix}}api/", include("{app}.urls")),'

    url_includes = "".join(_url_include(app) for app in apps)
    # Identity trust, decided from the service's ROLE rather than left to
    # whatever stapel-core defaults to this month (#349). A service that
    # installs stapel_auth IS the issuer: it mints the tokens and owns the user
    # table, so an unknown subject in one of its own tokens is stale and must
    # never materialise a row. Every other service is a consumer of a
    # neighbouring auth service's tokens and keeps a shadow row per subject —
    # refusing to create it answers 401 to everyone who signed up since.
    # Rendered as a Python literal into settings/base.py, never omitted.
    is_token_issuer = "stapel_auth" in apps
    # The deployment posture (stapel-core presets) replaces per-service mock
    # flags: base.py declares the composition's posture, dev.py re-declares
    # it at the prototype stage so stapel-auth mocks OTP on this machine only.
    comp = auth_composition
    if comp is None and "stapel_auth" in apps:
        comp = resolve(None, auth_selected=True)
    if "stapel_auth" not in apps:
        comp = None
    module_config = merge_auth_axes(module_config, comp)
    dev_mock_providers = render_local_posture(comp)
    from ._wiring import (
        boot_smoke_extra,
        instance_workspace_selected,
        keys_for_apps,
        moderation_selected,
        realtime_selected,
        render_bootstrap_cdn_claims,
        render_bootstrap_seed,
        render_bootstrap_starter,
        render_dev_wiring,
        render_pytest_plugins,
        render_wiring,
        scopes_py,
    )

    selected_keys = keys_for_apps(apps)
    module_config = inject_instance_workspace(module_config, selected_keys, comp)
    module_config = inject_recordings_ownership(module_config, selected_keys)
    return {
        "TITLE": title,
        "SLUG": slug,
        "SLUG_UPPER": slug.upper().replace("-", "_"),
        "MODULE": module,
        "MODULE_CAP": module_cap,
        "PREFIX": prefix,
        "DIR": dir_name,
        "DB_NAME": f"stapel_{module}",
        "URL_PREFIX": f"{slug}/",
        "STAPEL_APPS": stapel_apps_block,
        "STAPEL_URL_INCLUDES": url_includes,
        "STAPEL_MODULE_CONFIG": render_settings_block(module_config) + render_base_posture(comp),
        "JWT_CREATE_USERS_FROM_TOKEN": "False" if is_token_issuer else "True",
        "IDENTITY_ROLE": "token ISSUER" if is_token_issuer else "token CONSUMER",
        # Not a render() token (no template spells "{{HAS_CDN}}") — a plain
        # string flag generate_service_files() branches on to pick the
        # libvips-enabled Dockerfile variant (cdn-scaffold-autowire.md).
        # String, not bool: render() blindly .replace()s every ctx value
        # against every template it's called on; a bool would TypeError the
        # instant it reached a template with no matching placeholder to
        # short-circuit on.
        "HAS_CDN": "true" if "stapel_cdn" in apps else "",
        # ffmpeg/ffprobe for the media pipelines (stapel_recordings.E006:
        # the recordings convert stage refuses to boot without them).
        "MEDIA_APT": " ffmpeg" if {"stapel_recordings", "stapel_video"} & set(apps) else "",
        "ACTION_TRANSPORT": action_transport,
        "FUNCTION_TRANSPORT": function_transport,
        "TASK_DISPATCH": task_dispatch,
        "DEV_MOCK_PROVIDERS": dev_mock_providers,
        # Selection-derived wiring (_wiring): composite defaults, realtime,
        # beat schedule, required middleware — at the end of base.py.
        "STAPEL_WIRING": render_wiring(selected_keys, flavor="monolith"),
        "STAPEL_DEV_WIRING": render_dev_wiring(
            selected_keys, prototype=comp is not None and comp.has_posture),
        # Plain string flag (see HAS_CDN): the realtime config/asgi.py.
        "HAS_REALTIME": "true" if realtime_selected(selected_keys) else "",
        # Plain string flag (see HAS_CDN): the moderation lead bootstrap command.
        "HAS_MODERATION": "true" if moderation_selected(selected_keys) else "",
        "BOOT_SMOKE_EXTRA": boot_smoke_extra(selected_keys),
        "BOOTSTRAP_SEED": render_bootstrap_seed(
            selected_keys, instance_workspace=instance_workspace_selected(selected_keys, comp)),
        "BOOTSTRAP_STARTER": render_bootstrap_starter(selected_keys),
        "BOOTSTRAP_CDN_CLAIMS": render_bootstrap_cdn_claims(selected_keys),
        # Plain string (see HAS_CDN): appended to the service conftest.
        "PYTEST_PLUGINS": render_pytest_plugins(selected_keys),
        # Raw file body, not a template (see generate_service_files).
        "SCOPES_PY": scopes_py(selected_keys) or "",
    }




def _read_project_env(root: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for candidate in (".env", ".env.example"):
        f = root / candidate
        if not f.exists():
            continue
        for line in f.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env.setdefault(key.strip(), value.strip())
    return env


def _detect_transports(root: Path) -> tuple[str, str, str]:
    """Infer comm transports from the project's declared broker.

    Reads STAPEL_BUS_BACKEND / STAPEL_TASK_DISPATCH / STAPEL_BUS_ROUTES from
    .env / .env.example so that services added later match the choice made at
    project creation. Returns (action_transport, function_transport,
    task_dispatch).
    """
    env = _read_project_env(root)
    broker = env.get("STAPEL_BUS_BACKEND", "")
    if env.get("STAPEL_TASK_DISPATCH", "") == "bus":
        # The broker is dedicated to Tasks — Actions stay in-process.
        return "inprocess", "inprocess", "bus"
    if broker == "nats":
        return "bus", "nats", "action"
    if broker == "kafka":
        return "bus", "http", "action"
    if broker == "routing":
        # Functions follow the DEFAULT event route ("" prefix).
        import json

        default = ""
        try:
            default = json.loads(env.get("STAPEL_BUS_ROUTES", "") or "{}").get("", "")
        except ValueError:
            pass
        return "bus", ("nats" if default == "nats" else "http"), "action"
    return "inprocess", "inprocess", "action"


# ---------------------------------------------------------------------------
# File generation
# ---------------------------------------------------------------------------


def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"{path} already exists")
    path.write_text(content, encoding="utf-8")


def _project_fleet_tag(root: Path, exclude: str) -> str | None:
    """The stapel-runtime tag the project's existing services build FROM
    (``--image-base fleet``), so a new service joins the same base date."""
    pattern = re.compile(r"^FROM \S*/stapel-images/stapel-runtime:(\d{8}-[0-9a-f]{7,40})\s*$", re.M)
    for dockerfile in sorted(root.glob("*/Dockerfile")):
        if dockerfile.parent.name == exclude:
            continue
        match = pattern.search(dockerfile.read_text(encoding="utf-8"))
        if match:
            return match.group(1)
    return None


def generate_service_files(root: Path, ctx: dict) -> dict[Path, str]:
    from ._harness_templates import HARNESS_CONFTEST_FIXTURES, harness_files
    from ._templates import DOCKERFILE_CDN
    from ._wiring import ASGI_REALTIME_PY

    d = ctx["DIR"]
    m = ctx["MODULE"]
    # cdn auto-wiring (cdn-scaffold-autowire.md): a service that installs
    # stapel_cdn needs pyvips (stapel-cdn's [images] extra) importable at
    # runtime, which needs the SYSTEM libvips built somewhere — the
    # multi-stage vips-builder Dockerfile mirrors svc-stapel-studio's own
    # precedent. DOCKERFILE_CDN is the ONLY place in this package that spells
    # an apt line for libvips; the decoder set behind
    # ALLOWED_IMAGE_EXTENSIONS is settled there, once, for every generated
    # project. Every other service keeps the exact prior single-stage
    # Dockerfile (regression: no cdn -> byte-identical).
    dockerfile_template = DOCKERFILE_CDN if ctx.get("HAS_CDN") else DOCKERFILE
    # Service conftest = shared outbox/mailtrap harness fixtures + api_client.
    service_conftest = HARNESS_CONFTEST_FIXTURES + (
        "\n\n@pytest.fixture\n"
        "def api_client():\n"
        "    from rest_framework.test import APIClient\n\n"
        "    return APIClient()\n"
    ) + PG_MARKER_CONFTEST + ctx.get("PYTEST_PLUGINS", "")
    files = {
        root / d / "manage.py": render(MANAGE_PY, ctx),
        root / d / "version.txt": VERSION_TXT,
        root / d / "requirements.txt": REQUIREMENTS_TXT,
        root / d / "bootstrap.sh": render(BOOTSTRAP_SH, ctx),
        root / d / "Dockerfile": render(dockerfile_template, ctx),
        root / d / "config" / "__init__.py": CONFIG_INIT_PY,
        root / d / "config" / "celery.py": render(CELERY_APP_PY, ctx),
        root / d / "config" / "asgi.py": (
            ASGI_REALTIME_PY.format(settings="config.settings.base")
            if ctx.get("HAS_REALTIME") else render(ASGI_PY, ctx)
        ),
        root / d / "config" / "wsgi.py": render(WSGI_PY, ctx),
        root / d / "config" / "urls.py": render(URLS_PY, ctx),
        # Byte-identical to scripts/service_schema_health.py; the boot-contract
        # gate compares them. The copy is the delivery — it has to import in
        # the image, under a local bind mount, and in a native test run.
        root / d / "config" / "schema_health.py": SCHEMA_HEALTH_PY,
        root / d / "config" / "settings" / "__init__.py": "",
        root / d / "config" / "settings" / "base.py": render(BASE_SETTINGS, ctx),
        root / d / "config" / "settings" / "dev.py": render(DEV_SETTINGS, ctx),
        root / d / "config" / "settings" / "local.py": render(LOCAL_SETTINGS, ctx),
        root / d / "config" / "settings" / "prod.py": render(PROD_SETTINGS, ctx),
        # Tests run on this one (pytest.ini): hermetic, over base.
        root / d / "config" / "settings" / "test.py": render(TEST_SETTINGS, ctx),
        # Boot-smoke gate (R3/§44, `make boot-smoke` — part of `make
        # controls`): the service-dir counterpart of the minimal preset's
        # config/settings_boot_smoke.py.
        root / d / "config" / "settings" / "boot_smoke.py": BOOT_SMOKE_SETTINGS + ctx.get("BOOT_SMOKE_EXTRA", ""),
        # Ruff config (this service's own controls surface — svc-<slug>/Makefile
        # below, delegated into from the project root Makefile for monolith).
        root / d / "pyproject.toml": SVC_PYPROJECT,
        root / d / "Makefile": render(SVC_MAKEFILE, ctx),
        # The service's own app lives under apps/ (regular package) just like
        # every stapel-new-module app, so INSTALLED_APPS carries "apps.<module>"
        # uniformly (Django ticket #24801).
        root / d / "apps" / "__init__.py": "",
        root / d / "apps" / m / "__init__.py": "",
        root / d / "apps" / m / "apps.py": render(APP_PY, ctx),
        root / d / "apps" / m / "models.py": render(MODELS_PY, ctx),
        root / d / "apps" / m / "admin.py": render(ADMIN_PY, ctx),
        root / d / "apps" / m / "tests" / "__init__.py": "",
        root / d / "apps" / m / "tests" / "test_models.py": render(TEST_MODELS_PY, ctx),
        root / d / "pytest.ini": render(PYTEST_INI, ctx),
        root / d / "conftest.py": service_conftest,
        root / d / "tests" / "test_pg_profile.py": TEST_PG_PROFILE_PY,
        root / d / "var" / "mailtrap" / ".gitkeep": "",
        root / f"{d}.yml": render(SERVICE_YML, ctx),
    }
    if ctx.get("HAS_MODERATION"):
        from ._wiring import ENSURE_MODERATION_LEAD_PY

        commands = root / d / "apps" / m / "management"
        files[commands / "__init__.py"] = ""
        files[commands / "commands" / "__init__.py"] = ""
        files[commands / "commands" / "ensure_moderation_lead.py"] = ENSURE_MODERATION_LEAD_PY
    if ctx.get("SCOPES_PY"):
        # Workspace scope providers (_wiring.WORKSPACE_SCOPED): project code.
        files[root / d / "config" / "scopes.py"] = ctx["SCOPES_PY"]
    # Outbox/mailtrap integration harness (G7, system-design §7.12.3 / §7.21).
    files.update(harness_files(root / d / "tests"))
    return files


# ---------------------------------------------------------------------------
# Config file updates
# ---------------------------------------------------------------------------


def _ensure_boot_contract_files(root: Path):
    """Root-level boot-contract files every service depends on.

    Written if absent rather than overwritten: the step runner is baked into
    images by ``COPY scripts/bootstrap_lib.sh``, so a service added to a
    project generated before this contract existed would otherwise produce a
    Dockerfile that cannot build.
    """
    from ._boot_templates import (
        BOOTSTRAP_LIB_SH,
        SCHEMA_HEALTH_PY,
        VERIFY_BOOT_CONTRACT_SH,
    )

    scripts = {
        "bootstrap_lib.sh": (BOOTSTRAP_LIB_SH, False),
        "service_schema_health.py": (SCHEMA_HEALTH_PY, False),
        "verify_boot_contract.sh": (VERIFY_BOOT_CONTRACT_SH, True),
    }
    for name, (content, executable) in scripts.items():
        path = root / "scripts" / name
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        if executable:
            path.chmod(0o755)
        print(f"  created scripts/{name}")


def _update_services_conf(root: Path, slug: str):
    conf = root / "services.conf"
    if not conf.exists():
        return
    lines = conf.read_text().splitlines()
    if slug not in lines:
        lines.append(slug)
        conf.write_text("\n".join(lines) + "\n")
        print("  updated services.conf")


def _update_stapel_services(root: Path, slug: str, title: str):
    """Append this service to the STAPEL_SERVICES env-JSON (admin-suite AS-4).

    The service navigation registry moved out of framework code into a
    deploy-config env-JSON (12-factor, read by both Python and the non-Django
    agent service). stapel-create-project seeds ``STAPEL_SERVICES=[]`` in the
    project ``.env`` / ``.env.example``; each new service appends a row — the
    same discipline as ``STAPEL_BUS_ROUTES``. Idempotent: a service already
    present (by prefix) is left untouched.
    """
    svc_name = title or "".join(
        p.capitalize() for p in slug.replace("-", "_").split("_")
    )
    for filename in (".env", ".env.example"):
        path = root / filename
        if not path.exists():
            continue
        lines = path.read_text().splitlines()
        for i, line in enumerate(lines):
            if not line.lstrip().startswith("STAPEL_SERVICES="):
                continue
            _, _, raw = line.partition("=")
            try:
                services = json.loads(raw) if raw.strip() else []
            except json.JSONDecodeError:
                break  # malformed — leave for the operator, don't clobber
            if not isinstance(services, list):
                break
            if any(
                isinstance(s, dict) and s.get("prefix") == slug for s in services
            ):
                break  # already registered — idempotent
            services.append({"name": svc_name, "prefix": slug})
            lines[i] = f"STAPEL_SERVICES={json.dumps(services)}"
            path.write_text("\n".join(lines) + "\n")
            print(f"  updated {filename} (STAPEL_SERVICES)")
            break


def _add_db_to_compose(path: Path, db_name: str) -> bool:
    """Append *db_name* to POSTGRES_MULTIPLE_DATABASES in one compose file
    (keeping the value one quoted scalar). Returns True when changed."""
    if not path.exists():
        return False
    lines = path.read_text().splitlines()
    for i, line in enumerate(lines):
        if "POSTGRES_MULTIPLE_DATABASES" in line and db_name not in line:
            prefix, value = line.split(":", 1)
            value = value.strip().strip('"').strip("'")
            value = f"{value},{db_name}" if value else db_name
            lines[i] = f'{prefix}: "{value}"'
            path.write_text("\n".join(lines) + "\n")
            return True
    return False


def _update_compose_base(root: Path, slug: str, dir_name: str):
    db_name = f"stapel_{slug.replace('-', '_')}"
    # The local stack has its OWN db service (self-contained file) — keep its
    # database list in step with the base's.
    if _add_db_to_compose(root / "docker-compose.local.yml", db_name):
        print("  updated docker-compose.local.yml (databases)")

    path = root / "docker-compose.base.yml"
    if not path.exists():
        return
    lines = path.read_text().splitlines()

    # Update POSTGRES_MULTIPLE_DATABASES, keeping the value one quoted scalar
    for i, line in enumerate(lines):
        if "POSTGRES_MULTIPLE_DATABASES" in line and db_name not in line:
            prefix, value = line.split(":", 1)
            value = value.strip().strip('"').strip("'")
            value = f"{value},{db_name}" if value else db_name
            lines[i] = f'{prefix}: "{value}"'
            break

    # Update nginx depends_on.
    #
    # Two shapes exist in the wild and mixing them is a YAML parse error, not a
    # soft warning: `depends_on:` is EITHER a list of names OR a map of
    # name -> {condition}. Since the frontend-delivery renderer started gating
    # nginx on the one-shot writer (`frontend-build: {condition:
    # service_completed_successfully}` — see _compose_templates.
    # _frontend_nginx_depends), a freshly generated base carries the MAP form,
    # and blindly appending `- svc-app` under it produced
    # "did not find expected '-' indicator" and a compose file that would not
    # parse at all. So: detect the existing shape and speak it.
    for i, line in enumerate(lines):
        if line.strip().startswith("nginx:"):
            j = i
            while j < len(lines) and "depends_on:" not in lines[j]:
                j += 1
            if j < len(lines):
                indent = len(lines[j]) - len(lines[j].lstrip())
                pad = " " * (indent + 2)
                k = j + 1
                exists = any(
                    lines[x].strip().rstrip(":").lstrip("- ") == dir_name
                    for x in range(k, min(k + 30, len(lines)))
                )
                if lines[j].strip() in ("depends_on: []", "depends_on: [ ]"):
                    # Empty: start the map form — the one the generator emits.
                    lines[j] = " " * indent + "depends_on:"
                    lines.insert(j + 1, f"{pad}{dir_name}:")
                    lines.insert(j + 2, f"{pad}  condition: service_started")
                elif not exists:
                    nxt = lines[j + 1].strip() if j + 1 < len(lines) else ""
                    if nxt.startswith("- "):
                        lines.insert(j + 1, f"{pad}- {dir_name}")  # legacy list form
                    else:
                        lines.insert(j + 1, f"{pad}{dir_name}:")
                        lines.insert(j + 2, f"{pad}  condition: service_started")
            break

    path.write_text("\n".join(lines) + "\n")
    print("  updated docker-compose.base.yml")


def _update_compose_file(
    root: Path, filename: str, slug: str, dir_name: str, debug_port: int = 0,
    dev_mode: bool = False,
):
    path = root / filename
    if not path.exists():
        return
    text = path.read_text()
    # A real service key line, not a substring match — the monolith/micro
    # compose templates ship a COMMENTED example ("  # svc-app:") that a bare
    # `f"{dir_name}:" in text` check false-positives against for a project's
    # first/default service (e.g. "app" -> "svc-app"), silently leaving the
    # backend never actually wired into docker-compose.yml/docker-compose.local.yml
    # (found live, §57 dev-compose audit: a fresh "app" monolith's dev/prod
    # compose never started the backend at all).
    if re.search(rf"^  {re.escape(dir_name)}:\s*$", text, re.MULTILINE):
        return
    if dev_mode:
        # Dev canon (§57 items 1/7): the backend's baked image defaults to
        # config.settings.prod (see _templates.DOCKERFILE) — that boots with
        # DEBUG=False and SECURE_SSL_REDIRECT on, which breaks plain-HTTP
        # local dev outright. Override to config.settings.dev (DEBUG=True,
        # file-mailtrap, debug toolbar, dev-only mock providers), bind-mount
        # the source for hot reload. The env file is the base service's
        # ${STAPEL_ENV_FILE}: .env.local names itself, so `--env-file
        # .env.local` is the one file the container reads (an override here
        # would be MERGED with the base list by extends, not replace it).
        # depends_on is repeated here because compose `extends` deliberately
        # does NOT inherit it — and docker-compose.local.yml is self-contained
        # (its own db/redis), so the refs resolve inside the same file.
        block = (
            f"\n  {dir_name}:\n"
            f"    extends:\n"
            f"      file: {dir_name}.yml\n"
            f"      service: {dir_name}\n"
            f"    environment:\n"
            f"      DJANGO_SETTINGS_MODULE: config.settings.dev\n"
            f"    volumes:\n"
            f"      - ./{dir_name}:/app\n"
            f"      - ./stapel_core:/app/stapel_core:ro\n"
            f"    depends_on:\n"
            f"      db:\n"
            f"        condition: service_healthy\n"
            f"      redis:\n"
            f"        condition: service_started\n"
        )
    elif debug_port:
        block = (
            f"\n  {dir_name}:\n"
            f"    extends:\n"
            f"      file: {dir_name}.yml\n"
            f"      service: {dir_name}\n"
            f"    ports:\n"
            f'      - "{debug_port}:5678"\n'
            f"    volumes:\n"
            f"      - ./{dir_name}:/app\n"
            f"      - ./stapel_core:/app/stapel_core\n"
        )
    else:
        block = (
            f"\n  {dir_name}:\n"
            f"    extends:\n"
            f"      file: {dir_name}.yml\n"
            f"      service: {dir_name}\n"
        )
    path.write_text(text.rstrip() + "\n" + block + "\n")
    print(f"  updated {filename}")


def _get_next_debug_port(root: Path) -> int:
    path = root / "docker-compose.yml"
    if not path.exists():
        return 5684
    text = path.read_text()
    used = {int(m) for m in re.findall(r'"(\d+):5678"', text)}
    port = 5679
    while port in used:
        port += 1
    return port


def _update_nginx(root: Path, slug: str, dir_name: str):
    nginx_dir = root / "service-configs" / "nginx"
    if not nginx_dir.exists():
        return
    block = (
        f"\n  location /{slug} {{\n"
        f"    set $upstream_{slug.replace('-', '_')} {dir_name}:8000;\n"
        f"    proxy_pass http://$upstream_{slug.replace('-', '_')};\n"
        f"    proxy_set_header Host $http_host;\n"
        f"    proxy_set_header X-Real-IP $remote_addr;\n"
        f"    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n"
        f"    proxy_set_header X-Forwarded-Proto $scheme;\n"
        f"    proxy_redirect off;\n"
        f"  }}\n"
    )
    for conf_name in ("nginx.conf", "nginx.ssl.conf"):
        conf = nginx_dir / conf_name
        if not conf.exists():
            continue
        text = conf.read_text()
        if f"location /{slug} " in text:
            continue
        insert_pos = text.rfind("}")
        if insert_pos == -1:
            continue
        conf.write_text(text[:insert_pos] + block + text[insert_pos:])
        print(f"  updated service-configs/nginx/{conf_name}")


def _update_prometheus(root: Path, slug: str, dir_name: str):
    path = root / "service-configs" / "prometheus" / "prometheus.yml"
    if not path.exists():
        return
    text = path.read_text()
    if f"job_name: '{dir_name}'" in text:
        return
    job = (
        f"\n  - job_name: '{dir_name}'\n"
        f"    static_configs:\n"
        f"      - targets: ['{dir_name}:8000']\n"
        f"        labels:\n"
        f"          service: '{slug}'\n"
        f"    metrics_path: '/{slug}/api/metrics/'\n"
        f"    scrape_interval: 30s\n"
    )
    # Insert before Redis/PostgreSQL comments or at end
    for marker in ("  # Redis", "  # PostgreSQL"):
        pos = text.find(marker)
        if pos != -1:
            text = text[:pos] + job + "\n" + text[pos:]
            break
    else:
        text = text.rstrip() + job
    path.write_text(text)
    print("  updated prometheus.yml")


_QUEUE_KEYS_RE = re.compile(r'^(\s*REDIS_EXPORTER_CHECK_SINGLE_KEYS:\s*")([^"]*)(")', re.MULTILINE)


def _update_monitoring_queue_keys(root: Path, slug: str):
    """Add this service's default Celery queue (CELERY_TASK_DEFAULT_QUEUE =
    the slug, a Redis list in the broker database) to redis-exporter's key
    checks, so its depth is on the Service dashboard and behind the Task
    Queue Growing alert. An overlay from before 0.93 has no such line: left
    alone (the upgrade note in CHANGELOG says what to copy)."""
    path = root / "docker-compose.monitoring.yml"
    if not path.exists():
        return
    text = path.read_text()
    m = _QUEUE_KEYS_RE.search(text)
    if not m:
        return
    keys = [k for k in m.group(2).split(",") if k]
    entry = f"db0={slug}"
    if entry in keys:
        return
    keys.append(entry)
    path.write_text(text[:m.start(2)] + ",".join(keys) + text[m.end(2):])
    print("  updated docker-compose.monitoring.yml (queue keys)")


def _update_vscode(root: Path, slug: str, dir_name: str, title: str, debug_port: int):
    settings_path = root / ".vscode" / "settings.json"
    launch_path = root / ".vscode" / "launch.json"
    service_path = f"${{workspaceFolder}}/{dir_name}"

    if settings_path.exists():
        data = json.loads(settings_path.read_text())
        changed = False
        for key in ("cursorpyright.analysis.extraPaths", "python.analysis.extraPaths"):
            paths = data.get(key, [])
            if service_path not in paths:
                paths.append(service_path)
                data[key] = paths
                changed = True
        if changed:
            settings_path.write_text(json.dumps(data, indent=2) + "\n")
            print("  updated .vscode/settings.json")

    if launch_path.exists():
        data = json.loads(launch_path.read_text())
        configs = data.get("configurations", [])
        name = f"{title} - Debug"
        if not any(c.get("name") == name for c in configs):
            configs.append({
                "name": name,
                "type": "debugpy",
                "request": "attach",
                "connect": {"host": "localhost", "port": debug_port},
                "pathMappings": [
                    {"localRoot": f"${{workspaceFolder}}/{dir_name}", "remoteRoot": "/app"},
                ],
            })
            data["configurations"] = configs
            launch_path.write_text(json.dumps(data, indent=4))
            print("  updated .vscode/launch.json")


def _update_pyrightconfig(root: Path, dir_name: str):
    path = root / "pyrightconfig.json"
    if not path.exists():
        return
    data = json.loads(path.read_text())
    extra = data.get("extraPaths", [])
    if dir_name not in extra:
        extra.append(dir_name)
        data["extraPaths"] = extra
        path.write_text(json.dumps(data, indent=2) + "\n")
        print("  updated pyrightconfig.json")


def _update_run_tests(root: Path, slug: str):
    path = root / "run_tests.sh"
    if not path.exists():
        return
    text = path.read_text()
    if slug in text:
        return
    pattern = r'(PYTHON_SERVICES=")([^"]*)'
    m = re.search(pattern, text)
    if m:
        path.write_text(re.sub(pattern, f"\\g<1>{m.group(2)} {slug}", text))
        print("  updated run_tests.sh")


def _add_celery_to_service_yml(root: Path, slug: str, dir_name: str):
    path = root / f"{dir_name}.yml"
    if not path.exists():
        return
    text = path.read_text()
    db_name = f"stapel_{slug.replace('-', '_')}"
    slug_upper = slug.upper().replace("-", "_")
    block = f"""
  {dir_name}-celery:
    env_file: "${{STAPEL_ENV_FILE:?}}"
    image: ${{IMAGE_TAG_{slug_upper}}}
    build:
      context: .
      dockerfile: {dir_name}/Dockerfile
    command: >
      sh -c "celery -A config worker --loglevel=info ${{CELERY_WORKER_OPTS:-}}"
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
    environment:
      POSTGRES_DB: "{db_name}"
    depends_on:
      redis:
        condition: service_started
      {dir_name}:
        condition: service_started

  {dir_name}-celery-beat:
    env_file: "${{STAPEL_ENV_FILE:?}}"
    image: ${{IMAGE_TAG_{slug_upper}}}
    build:
      context: .
      dockerfile: {dir_name}/Dockerfile
    command: >
      sh -c "celery -A config beat --loglevel=info"
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
    environment:
      POSTGRES_DB: "{db_name}"
    depends_on:
      redis:
        condition: service_started
      {dir_name}-celery:
        condition: service_started
"""
    path.write_text(text.rstrip() + "\n" + block + "\n")
    print(f"  added celery to {dir_name}.yml")


# ---------------------------------------------------------------------------
# Main scaffold function
# ---------------------------------------------------------------------------


def scaffold_service(
    slug: str,
    title: str,
    prefix: str = "",
    project_root: Optional[Path] = None,
    celery: bool = False,
    dry_run: bool = False,
    stapel_apps: Optional[list[str]] = None,
    action_transport: Optional[str] = None,
    function_transport: Optional[str] = None,
    task_dispatch: Optional[str] = None,
    module_config: Optional[dict[str, dict]] = None,
    auth_composition=None,
):
    """Scaffold a service. stapel_apps — Django app names of Stapel feature
    modules (e.g. ["stapel_auth"]) to wire into INSTALLED_APPS and urls;
    their packages are expected inside the service dir (git submodule).
    module_config — {module: {SETTING_KEY: value}} rendered as STAPEL_<MOD>
    blocks into settings/base.py (non-default capability axes only; validated
    against the module's docs/capabilities.json when the sibling checkout has
    one). Transports default to whatever broker the project's .env declares."""
    from ._gdpr_owners import inject_derived_data_owners
    from ._module_config import (
        inject_decodable_image_extensions,
        inject_unbilled_workspaces,
        validate_module_config,
    )

    selected_modules = [app.removeprefix("stapel_") for app in (stapel_apps or [])]
    validate_module_config(module_config, selected=selected_modules)
    # A service that installs stapel_cdn must not advertise a format its own
    # image cannot decode: libvips is the one decoder on that path, and
    # stapel_cdn.images.E004 is boot-fatal about the gap. The library default
    # offers .bmp (ImageMagick module only) — narrowed here for every service
    # this scaffolds, create_project's monolith included.
    module_config = inject_decodable_image_extensions(module_config, selected_modules)
    # Same law as create_project: a service that installs stapel_gdpr needs the
    # inventory of stores its erasures are certified against, and every owner
    # library in the service publishes its own name and subjects. Derived, not
    # asked for — a store missing from the map is silent retention.
    module_config = inject_derived_data_owners(module_config, selected_modules)
    module_config = inject_unbilled_workspaces(module_config, selected_modules)
    cwd = Path.cwd()
    root = project_root or find_project_root(cwd) or cwd
    if action_transport is None or function_transport is None or task_dispatch is None:
        detected_action, detected_function, detected_dispatch = _detect_transports(root)
        action_transport = action_transport or detected_action
        function_transport = function_transport or detected_function
        task_dispatch = task_dispatch or detected_dispatch
    ctx = make_context(
        slug, title, prefix,
        stapel_apps=stapel_apps,
        action_transport=action_transport,
        function_transport=function_transport,
        task_dispatch=task_dispatch,
        module_config=module_config,
        auth_composition=auth_composition,
    )
    dir_name = ctx["DIR"]

    if (root / dir_name).exists():
        print(f"Error: {root / dir_name} already exists", file=sys.stderr)
        sys.exit(1)

    files = generate_service_files(root, ctx)

    if dry_run:
        print(f"[dry-run] Would create {len(files)} files in {root / dir_name}/")
        for path in sorted(files):
            print(f"  {path.relative_to(root)}")
        return

    print(f"Creating {dir_name} in {root}/")
    for path, content in files.items():
        write_file(path, content)
        print(f"  created {path.relative_to(root)}")
    fleet_tag = _project_fleet_tag(root, exclude=dir_name)
    if fleet_tag:
        from .runtime_image import apply_image_base

        apply_image_base(root / dir_name, "fleet", fleet_tag)
        print(f"  {dir_name}/Dockerfile: FROM stapel-runtime:{fleet_tag}, like the project's services")

    print("\nUpdating project configs...")
    _ensure_boot_contract_files(root)
    _update_services_conf(root, slug)
    _update_stapel_services(root, slug, title)
    _update_compose_base(root, slug, dir_name)

    debug_port = _get_next_debug_port(root)
    _update_compose_file(root, "docker-compose.yml", slug, dir_name, debug_port)
    _update_compose_file(root, "docker-compose.local.yml", slug, dir_name, dev_mode=True)
    _update_nginx(root, slug, dir_name)
    _update_prometheus(root, slug, dir_name)
    _update_monitoring_queue_keys(root, slug)
    _update_vscode(root, slug, dir_name, title, debug_port)
    _update_pyrightconfig(root, dir_name)
    _update_run_tests(root, slug)

    if celery:
        _add_celery_to_service_yml(root, slug, dir_name)

    print(f"\nService {dir_name} created. Next steps:")
    print("  1. Add secrets to .env")
    print(f"  2. Add {dir_name} submodule deps if needed")
    print(f"  3. Run migrations: docker compose run --rm {dir_name} python manage.py migrate")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="Service slug, e.g. 'auth' or 'my-service'")
    parser.add_argument("--title", help="Display name, e.g. 'Auth Service'")
    parser.add_argument(
        "--prefix", default="",
        help="Directory prefix including dash, e.g. 'iron-' creates 'iron-{name}/' (default: none)",
    )
    parser.add_argument("--celery", action="store_true", help="Add Celery worker and beat containers")
    parser.add_argument("--project-root", type=Path, help="Explicit project root (default: auto-detect)")
    parser.add_argument("--dry-run", action="store_true", help="Preview what would be created")
    parser.add_argument(
        "--stapel-apps", nargs="*", default=[], metavar="APP",
        help="Stapel feature apps to wire in (e.g. stapel_auth stapel_gdpr); "
             "add each as a git submodule inside the service dir afterwards",
    )
    parser.add_argument(
        "--module-config", type=Path, metavar="PATH",
        help="JSON file {module: {SETTING_KEY: value}} rendered as "
             "STAPEL_<MOD> = {...} blocks in settings/base.py (non-default "
             "capability axes only; keys validated against the module's "
             "docs/capabilities.json when a sibling checkout has one)",
    )
    args = parser.parse_args()

    slug = args.name
    if not re.fullmatch(r"[a-z0-9\-]+", slug):
        print("Error: name must be lowercase alphanumeric with optional dashes", file=sys.stderr)
        sys.exit(1)
    module = slug.replace("-", "_")
    if not module.isidentifier() or keyword.iskeyword(module):
        print(
            f"Error: '{slug}' maps to Python module '{module}', which is not a valid module name "
            "(must not start with a digit or be a keyword)",
            file=sys.stderr,
        )
        sys.exit(1)
    if args.prefix and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*-", args.prefix):
        print("Error: prefix must be lowercase alphanumeric ending with a dash, e.g. 'svc-'", file=sys.stderr)
        sys.exit(1)

    title = args.title or " ".join(p.capitalize() for p in slug.replace("-", " ").split())
    if not title.endswith("Service") and not args.title:
        title = f"{title} Service"

    module_config = None
    if args.module_config:
        from ._module_config import load_module_config_file

        module_config = load_module_config_file(args.module_config)
    if "stapel_auth" in (args.stapel_apps or []):
        # The auth service of a split deployment: its frontend repository
        # mounts auth's admin screens, which call routes stapel-auth (>= 0.55)
        # mounts only with these axes on. An explicit value still wins.
        from ._auth_model import SPLIT_AUTH_SERVICE_AXES, merge_surface_axes

        module_config = merge_surface_axes(
            module_config, {axis: True for axis in SPLIT_AUTH_SERVICE_AXES})

    scaffold_service(
        slug=slug,
        title=title,
        prefix=args.prefix,
        project_root=args.project_root,
        celery=args.celery,
        dry_run=args.dry_run,
        stapel_apps=args.stapel_apps,
        module_config=module_config,
    )


if __name__ == "__main__":
    main()
