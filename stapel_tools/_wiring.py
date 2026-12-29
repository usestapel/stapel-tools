"""Settings, middleware, schedules and the ASGI router a selection implies.

Everything here is DERIVED from ``STAPEL_LIBS`` (the registry keys
``composite``, ``middleware``, ``beat`` and the ``realtime`` entry) and
rendered into the generated settings at one point, the ``{{STAPEL_WIRING}}``
token at the end of the base settings, after every ``STAPEL_<MOD>`` block the
scaffold writes. One renderer serves the monolith service tier and the
minimal single-file settings, so the two cannot wire a selection differently.

What a selection gets (AUDIT-BRICKS-2, 2026-10-22):

* the ``preset.SETTINGS_DEFAULTS`` of every selected composite, and of every
  selected companion whose ``companion_of`` target is selected too (promotions
  next to orders), imported from the installed package at settings time and
  merged two levels deep UNDER any explicit value (SO-1: social's reviews
  ``TARGET_TYPES`` reached no generated app; companions were hand-pasted);
* stapel-realtime's host wiring whenever a socket-serving module selected it
  (CH-8): the ``channels`` signal transport, ``CHANNEL_LAYERS``, the origin
  allowlist, ``ASGI_APPLICATION`` and a ``config/asgi.py`` built by
  ``build_websocket_application``;
* ``CELERY_BEAT_SCHEDULE`` from every selected module's beat helper (MD-1);
* each selected module's ``middleware`` appended to ``MIDDLEWARE`` (GD-3).
"""
from __future__ import annotations


def _libs():
    from .create_project import STAPEL_LIBS

    return STAPEL_LIBS


def keys_for_apps(apps: list[str]) -> list[str]:
    """Registry keys for a list of Django app/dir names (unknown names dropped)."""
    by_dir = {info["dir"]: key for key, info in _libs().items()}
    return [by_dir[app] for app in apps if app in by_dir]


def composites(libs: list[str]) -> list[str]:
    reg = _libs()
    return [k for k in reg if k in libs and reg[k].get("composite")]


def companions_wired(libs: list[str]) -> list[str]:
    """Selected companions with a selected ``companion_of`` target, registry order."""
    reg = _libs()
    return [
        k for k in reg
        if k in libs and any(t in libs for t in reg[k].get("companion_of", ()))
    ]


def preset_modules(libs: list[str]) -> list[str]:
    """Registry keys whose ``preset.SETTINGS_DEFAULTS`` the settings merge.

    One list for composites and companions, in registry order, so the merge
    order (later refines earlier) is fixed by the registry, not the caller."""
    wired = set(composites(libs)) | set(companions_wired(libs))
    return [k for k in _libs() if k in wired]


def realtime_selected(libs: list[str]) -> bool:
    return "realtime" in libs


def beat_sources(libs: list[str]) -> list[tuple[str, str]]:
    reg = _libs()
    return [tuple(reg[k]["beat"]) for k in reg if k in libs and reg[k].get("beat")]


def middleware(libs: list[str]) -> list[str]:
    reg = _libs()
    out: list[str] = []
    for key in reg:
        if key in libs:
            out.extend(m for m in reg[key].get("middleware", []) if m not in out)
    return out


_PRESET_MERGE = '''
# ─── Composite and companion defaults ───────────────────────────────────────
# Each selected composite's preset.SETTINGS_DEFAULTS, and each companion's
# whose target is selected, imported from the installed package so these
# values cannot drift from the release this project pins. Merged two levels
# deep (STAPEL_<MOD> -> key -> registry entry) UNDER anything set above: an
# explicit STAPEL_<MOD> key, or one entry of a registry such as
# STAPEL_ORDERS["ADJUSTERS"], wins over the preset's; an explicit None entry
# stays None, which the owning library's merge registry reads as "removed".
# Later presets refine earlier ones ({composites_doc}). A fragment for a
# module this project does not install is skipped (social's moderation targets
# without stapel-moderation, booking's bookable without stapel-reservations).
def _stapel_merge_preset_defaults(namespace, preset_modules):
    from importlib import import_module

    def merge(base, over):
        merged = dict(base)
        for key, value in over.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = {{**merged[key], **value}}
            else:
                merged[key] = value
        return merged

    unselected = namespace.get("_STAPEL_PRESET_UNSELECTED", ())
    combined = {{}}
    for module in preset_modules:
        for name, defaults in import_module(module).SETTINGS_DEFAULTS.items():
            if name in unselected:
                continue
            combined[name] = merge(combined.get(name, {{}}), defaults)
    for name, defaults in combined.items():
        namespace[name] = merge(defaults, namespace.get(name) or {{}})


_stapel_merge_preset_defaults(globals(), [{modules}])
'''

# The registry modules this project does not install, read by the merge above.
_UNSELECTED = '''
_STAPEL_PRESET_UNSELECTED = (
{unselected})
'''


def unselected_namespaces(libs: list[str]) -> list[str]:
    """``STAPEL_<MOD>`` names of the registry's Django-app modules outside
    *libs*: a preset fragment written for one of them is not merged."""
    reg = _libs()
    return [
        f"STAPEL_{key.upper()}" for key, info in reg.items()
        if key not in libs and key != "core" and info.get("django_app", True)
        and not info.get("composite")
    ]


def render_preset_defaults(libs: list[str]) -> str:
    keys = preset_modules(libs)
    if not keys:
        return ""
    reg = _libs()
    modules = ", ".join(f'"{reg[k]["dir"]}.preset"' for k in keys)
    unselected = "".join(f'    "{name}",\n' for name in unselected_namespaces(libs))
    return _UNSELECTED.format(unselected=unselected) + _PRESET_MERGE.format(
        modules=modules, composites_doc=" -> ".join(keys))


_REALTIME_MONOLITH = '''
# ─── WebSocket substrate (stapel-realtime) ──────────────────────────────────
# Selected because a module here serves a socket (chat, video). Chat refuses to
# boot without each piece (stapel_chat.E010-E014): the app above, a channel
# layer, the "channels" signal transport, an origin allowlist, and the ASGI
# router in config/asgi.py (build_websocket_application, which discovers every
# installed module's routing.websocket_urlpatterns behind core's JWT stack).
ASGI_APPLICATION = "config.asgi.application"
STAPEL_COMM = {**STAPEL_COMM, "SIGNAL_TRANSPORT": "channels"}  # noqa: F405
# The socket origin guard compares WITH the port; the same list core's cookie
# handshake reads (STAPEL_WS_ALLOWED_ORIGINS, from the env). dev.py re-syncs it
# after its own local default.
STAPEL_REALTIME = {
    # Socket routes live under /ws/<module>/ (chat: ws/chat/...). Stated, not
    # left to the bare URL_PREFIX above, which is this service's HTTP mount
    # (realtime.W004 judges routes against this value, W007 asks for it).
    "URL_PREFIX": "ws",
    "ALLOWED_ORIGINS": list(STAPEL_WS_ALLOWED_ORIGINS),  # noqa: F405
    **(globals().get("STAPEL_REALTIME") or {}),
}
# One layer for every process: fan-out crosses gunicorn/daphne workers only
# through redis. socket_timeout None keeps a consumer parked in BZPOPMIN alive
# (realtime.E002).
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [{
                "address": os.getenv("CHANNEL_LAYER_URL", os.getenv("REDIS_URL", "redis://redis:6379/0")),
                "socket_timeout": None,
            }],
        },
    },
}
'''

_REALTIME_MINIMAL = '''
# ─── WebSocket substrate (stapel-realtime) ──────────────────────────────────
# Selected because a module here serves a socket (chat, video); chat refuses to
# boot without each piece (stapel_chat.E010-E014). This preset is one process,
# so the in-memory layer is enough (realtime.E001 refuses it under several
# workers). Serve config/asgi.py (`daphne config.asgi:application`) for the
# sockets; runserver serves HTTP only.
ASGI_APPLICATION = "config.asgi.application"
STAPEL_COMM = {**STAPEL_COMM, "SIGNAL_TRANSPORT": "channels"}
STAPEL_REALTIME = {
    # Socket routes live under /ws/<module>/ (chat: ws/chat/...). Stated, not
    # left to the bare URL_PREFIX above, which is this service's HTTP mount
    # (realtime.W004 judges routes against this value, W007 asks for it).
    "URL_PREFIX": "ws",
    "ALLOWED_ORIGINS": [
        o.strip()
        for o in os.getenv(
            "STAPEL_WS_ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:8000"
        ).split(",")
        if o.strip()
    ],
    **(globals().get("STAPEL_REALTIME") or {}),
}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
'''

#: dev.py tail: the local origin default dev.py sets AFTER base.py built
#: STAPEL_REALTIME, plus daphne so `runserver` serves the ASGI app (sockets
#: included) instead of WSGI.
REALTIME_DEV = '''
# The socket origin guard follows the local default set above, and daphne
# turns `runserver` into the ASGI server so the chat socket answers locally.
STAPEL_REALTIME = {**STAPEL_REALTIME, "ALLOWED_ORIGINS": list(STAPEL_WS_ALLOWED_ORIGINS)}  # noqa: F405
INSTALLED_APPS = ["daphne", *INSTALLED_APPS]  # noqa: F405
'''

_REALTIME_TEST = '''
# The socket origin guard needs an allowlist here too: without one `check` and
# `migrate` refuse to run (stapel_chat.E014, stapel_core.jwt.E001).
STAPEL_WS_ALLOWED_ORIGINS = ["http://localhost"]
STAPEL_REALTIME = {**STAPEL_REALTIME, "ALLOWED_ORIGINS": list(STAPEL_WS_ALLOWED_ORIGINS)}  # noqa: F405
'''

_SEARCH_TEST = '''
# The configured search backend is PostgreSQL's (stapel_search.E003 refuses it
# on sqlite); a run without STAPEL_TEST_DB uses the one that works on both.
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    STAPEL_SEARCH = {**globals().get("STAPEL_SEARCH", {}),
                     "BACKEND": "stapel_search.backends.naive.NaiveSearchBackend"}
'''


def render_test_wiring(libs: list[str]) -> str:
    """The hermetic test settings' selection wiring."""
    return ((_REALTIME_TEST if realtime_selected(libs) else "")
            + (_SEARCH_TEST if "search" in libs else ""))


ASGI_REALTIME_PY = """\
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "{settings}")
# Django first: the router below imports consumers, which need the app registry.
http_application = get_asgi_application()

from stapel_realtime.asgi import build_websocket_application  # noqa: E402

# Origin guard over core's JWT stack over every installed module's
# routing.websocket_urlpatterns (stapel-realtime). Never hand-write this stack.
application = build_websocket_application(http_application=http_application)
"""


#: stapel-core's own beat entry (the comm Task sweep). A process that runs a
#: beat schedule without it trips stapel_taskstore.W001, so it joins every
#: schedule the service tier writes (the minimal preset does not install the
#: taskstore app and runs no beat).
TASKSTORE_BEAT = ("stapel_core.django.taskstore.beat", "get_taskstore_beat_schedule")


#: Registry keys whose installed apps store CDN refs in a claiming field
#: (stapel-core 0.105.0 ``CdnRef*`` + ``cdn_claim``). Composites are listed
#: for their members. A selection holding any of them gets the claim
#: reconcile: two bootstrap steps and the beat entries below.
CDN_CLAIM_HOLDERS = frozenset({
    "categories", "chat", "cms", "courses", "feed", "listings", "moderation",
    "orders", "profiles", "reservations",
    "booking", "classified", "shop", "social",
})

#: stapel-core's claim reconcile (daily ``--since 72h`` + weekly full scan).
#: A beat process with claim models and without both entries trips
#: ``stapel_core.cdn.W001``.
CDN_CLAIMS_BEAT = ("stapel_core.django.cdn.tasks", "get_cdn_claims_beat_schedule")


def cdn_claims_selected(libs: list[str]) -> bool:
    return bool(CDN_CLAIM_HOLDERS & set(libs))


#: ``optional``, not ``require``: a failed reconcile degrades the boot and is
#: named in the log; it does not take the API down. The audit after it reports
#: refs held outside a claiming field (exit 1 on a hit, which degrades too).
CDN_CLAIMS_BOOTSTRAP = """
# optional: re-assert every CDN claim this service's models hold (additive and
# idempotent: it never releases), then report refs stored outside a claiming
# field. Unclaimed media is reaped 48 h after upload; a lost publish is
# repaired here and by the daily beat entry.
optional "cdn-claims" python manage.py cdn_claims_sync
optional "cdn-claims-audit" python manage.py cdn_claims_audit
"""


def render_bootstrap_cdn_claims(libs: list[str]) -> str:
    return CDN_CLAIMS_BOOTSTRAP if cdn_claims_selected(libs) else ""


def render_beat_schedule(libs: list[str], *, flavor: str = "monolith") -> str:
    sources = beat_sources(libs)
    # The service tier runs beat; a minimal project runs it only when some
    # module already brought a schedule (and celery with it).
    if cdn_claims_selected(libs) and (sources or flavor == "monolith"):
        sources = [*sources, CDN_CLAIMS_BEAT]
    if not sources:
        return ""
    if flavor == "monolith":
        sources = [TASKSTORE_BEAT, *sources]
    sources = sorted(sources)  # one import block, in the order ruff's isort keeps
    imports = "\n".join(f"from {mod} import {func}  # noqa: E402" for mod, func in sources)
    spreads = "\n".join(f"    **{func}()," for _mod, func in sources)
    return f'''
# ─── Scheduled jobs (celery beat) ───────────────────────────────────────────
# Every selected module's own beat helper, written HERE so `manage.py check`
# reads what beat will run (stapel_moderation.W004, stapel_search.W003 fire on
# an absent schedule). Each helper imports settings and nothing else. Run beat
# (`celery -A config beat`) next to a worker; a cron deployment schedules the
# same task names and silences the two warnings instead.
{imports}

CELERY_BEAT_SCHEDULE = {{
    **(globals().get("CELERY_BEAT_SCHEDULE") or {{}}),
{spreads}
}}
'''


def render_middleware(libs: list[str]) -> str:
    entries = middleware(libs)
    if not entries:
        return ""
    lines = "".join(f'    "{m}",\n' for m in entries)
    return f'''
# ─── Middleware the selected modules require ────────────────────────────────
# After authentication, so request.user is resolved. stapel-gdpr's closure
# guard refuses every request of an account in its deletion grace period or
# being erased, not only the gdpr endpoints (gdpr.W015).
MIDDLEWARE = [
    *MIDDLEWARE,  # noqa: F405
{lines}]
'''


#: stapel-moderation screens a case's photos through ``cdn.describe``, which
#: answers relative variant URLs; with no origin to resolve them against every
#: case with photos parks as ``MediaUnavailable`` (moderation.W007). The site
#: origin is the one that serves ``/media/`` (this project's nginx).
MODERATION_MEDIA_BASE = '''
# ─── Moderation media origin (stapel-moderation + stapel-cdn) ───────────────
# cdn.describe answers relative variant URLs (/media/<slug>/...). Screening
# resolves them against MEDIA_BASE_URL; with none, every case with photos parks
# as MediaUnavailable and never reaches a decision (stapel_moderation.W007).
# This site's own origin serves /media/ (SITE_URL, written into .env at project
# creation). An explicit STAPEL_MODERATION["MEDIA_BASE_URL"] above wins.
STAPEL_MODERATION = {
    "MEDIA_BASE_URL": os.getenv("SITE_URL", ""),
    **(globals().get("STAPEL_MODERATION") or {}),
}
'''


def moderation_media_selected(libs: list[str]) -> bool:
    return "moderation" in libs and "cdn" in libs


#: stapel-moderation's automatic stage calls the ``llm.complete`` Function,
#: which stapel-agent provides. Without it every screening raised
#: ScreeningUnavailable and the case sat in "screening" (retries need a worker
#: and beat the local stack does not run). SCREEN_ENABLED=False is the module's
#: documented configuration with no model: every case goes to a person.
MODERATION_WITHOUT_LLM = '''
# ─── Moderation without a model (no stapel-agent selected) ──────────────────
# The automatic screening stage calls llm.complete, which stapel-agent
# provides; this selection has none, so every screening would fail and the case
# would never reach a moderator. With the stage off every case goes straight to
# a person (stapel-moderation CONFIG.MD, SCREEN_ENABLED). Select agent and set
# this back to True to screen automatically. An explicit value above wins.
STAPEL_MODERATION = {
    "SCREEN_ENABLED": False,
    **(globals().get("STAPEL_MODERATION") or {}),
}
'''


def moderation_without_llm(libs: list[str]) -> bool:
    return "moderation" in libs and "agent" not in libs


#: stapel-listings refuses to publish a listing with no coordinates by default
#: (REQUIRE_LOCATION_ON_PUBLISH). Coordinates come from stapel-geo's location
#: field; a selection without geo has no way to ask for them, so every publish
#: answered 400 listing_location_required.
LISTINGS_WITHOUT_GEO = '''
# ─── Listings without a location source (no stapel-geo selected) ────────────
# stapel-listings refuses to publish a listing with no coordinates by default;
# this selection has no geo module to ask for them, so every publish would
# answer 400 listing_location_required. Select geo (and set this back to True)
# to make location part of a listing. An explicit value above wins.
STAPEL_LISTINGS = {
    "REQUIRE_LOCATION_ON_PUBLISH": False,
    **(globals().get("STAPEL_LISTINGS") or {}),
}
'''


def listings_without_geo(libs: list[str]) -> bool:
    return "listings" in libs and "geo" not in libs


#: The moderation roles stapel-moderation documents (MODULE.md "Rights"): a
#: moderator reads the queue (Case view = MID), a lead also claims and decides
#: (Case change = HIGH). Defined so an admin can assign them; the local
#: bootstrap admin gets the lead role (``ensure_moderation_lead``).
MODERATION_ROLES = '''
# ─── Moderation roles (stapel-moderation, MODULE.md "Rights") ───────────────
# Rights are stapel-auth staff roles over the stapel_core.access mandate. A
# moderator reads the queue and case cards (MID in the moderation app only), a
# lead also claims and decides (HIGH there). Assign them to staff accounts in
# the admin; the local bootstrap admin gets "moderation_lead" at boot
# (bootstrap.sh, ensure_moderation_lead). An explicit role entry above wins.
STAPEL_ACCESS = {
    **(globals().get("STAPEL_ACCESS") or {}),
    "ROLES": {
        "moderator": {"clearance": "low", "apps": {"moderation": "mid"}},
        "moderation_lead": {"clearance": "low", "apps": {"moderation": "high"}},
        **((globals().get("STAPEL_ACCESS") or {}).get("ROLES") or {}),
    },
}
# The roles act only through the mandate backend (stapel_core.access.W001):
# it computes has_perm from role clearance x model declaration at call time.
# Django's ModelBackend becomes core's AuditedModelBackend, the drop-in that
# audits a manual grant used above the mandate (stapel_core.access.W002).
AUTHENTICATION_BACKENDS = [
    "stapel_core.access.backend.MandateBackend",
    *[
        "stapel_core.access.backend.AuditedModelBackend"
        if b == "django.contrib.auth.backends.ModelBackend" else b
        for b in (globals().get("AUTHENTICATION_BACKENDS") or ["django.contrib.auth.backends.ModelBackend"])
        if b != "stapel_core.access.backend.MandateBackend"
    ],
]
'''

#: bootstrap.sh step: the local bootstrap admin can sign in to the SPA (email)
#: and reach the moderation queue (role). Arguments come from the same
#: DJANGO_SUPERUSER_* env the superuser step reads; unset, the step is a no-op.
MODERATION_LEAD_BOOTSTRAP = '''
# optional: the bootstrap admin (DJANGO_SUPERUSER_*, local env only) gets the
# email the SPA signs in with and the moderation lead role, at the prototype
# posture stage only; without those variables it does nothing.
optional "moderation-lead" python manage.py ensure_moderation_lead --username "${DJANGO_SUPERUSER_USERNAME:-}" --email "${DJANGO_SUPERUSER_EMAIL:-}"
'''

ENSURE_MODERATION_LEAD_PY = '''"""Give the local bootstrap admin a way into the moderation queue.

``createsuperuser --noinput`` (bootstrap.sh's superuser step) sets no email on
this user model, and the SPA signs in by email or phone code only, so the one
staff account could not open the moderation console without a shell. This
command, run by bootstrap.sh right after it, sets the admin's email (when no
other account holds it) and assigns the ``moderation_lead`` staff role
(settings STAPEL_ACCESS["ROLES"]).

Prototype posture stage only: a launched deployment provisions its staff on
purpose, never from a demo env. Idempotent.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

ROLE = "moderation_lead"


class Command(BaseCommand):
    help = "Bootstrap admin: SPA email + the moderation lead role (prototype stage only)."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="")
        parser.add_argument("--email", default="")

    def handle(self, *args, username="", email="", **options):
        if not username:
            self.stdout.write("moderation-lead: no bootstrap admin configured, nothing to do")
            return
        from stapel_core.django.presets import stage as posture_stage

        stage = posture_stage()
        if stage != "prototype":
            self.stdout.write(f"moderation-lead: posture stage is {stage!r}, not prototype; skipped")
            return
        User = get_user_model()
        user = User.objects.filter(username=username).first()
        if user is None:
            self.stdout.write(f"moderation-lead: no user {username!r} yet; skipped")
            return
        if email and not user.email:
            if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
                self.stderr.write(f"moderation-lead: {email} belongs to another account; email not set")
            else:
                user.email = email
                fields = ["email"]
                # The operator who sets the bootstrap admin address asserts it.
                if any(f.name == "is_email_verified" for f in User._meta.concrete_fields):
                    user.is_email_verified = True
                    fields.append("is_email_verified")
                user.save(update_fields=fields)
        from stapel_auth.staff_roles import assign_staff_role

        _assignment, created = assign_staff_role(user, ROLE)
        self.stdout.write(
            f"moderation-lead: {username} <{user.email or 'no email'}> "
            f"{'now holds' if created else 'holds'} {ROLE}"
        )
'''


#: Modules whose shipped ScopeProvider is single-scope and refuses to boot
#: beside workspaces (stapel_chat.E005, stapel_tasks.E007, stapel_video.E009).
#: With workspaces selected, the project gets config/scopes.py built on
#: stapel_workspaces.scope and the settings point at it.
WORKSPACE_SCOPED = {
    "chat": ("STAPEL_CHAT", "ChatScopeProvider"),
    "tasks": ("STAPEL_TASKS", "TasksScopeProvider"),
    "video": ("STAPEL_VIDEO", "VideoScopeProvider"),
}

_SCOPES_HEAD = '''\
"""Scope providers: chat, tasks and video see one workspace at a time.

The request's workspace is stapel_workspaces.scope.active_workspace_id: the
X-Workspace-Id header when the caller is a member there, else the preferred
workspace, else STAPEL_WORKSPACES["DEFAULT_WORKSPACE_ID"], else the only one.
Without one a provider lists nothing and refuses writes.

Project code: rename the capabilities to the project's roles
(STAPEL_WORKSPACES["ROLES"]); the owner role holds every capability.
"""
'''

#: The imports each provider needs; scopes_py emits them as one sorted block.
_SCOPES_IMPORTS = {
    "chat": ("from stapel_chat.scope import ScopeProvider as _ChatScope",),
    "tasks": ("from stapel_tasks.scope import ADMIN",
              "from stapel_tasks.scope import ScopeProvider as _TasksScope"),
    "video": ("from stapel_video.scope import ScopeProvider as _VideoScope",),
}

_SCOPES = {
    "chat": '''

class ChatScopeProvider(WorkspaceScope, _ChatScope):
    def resolve(self, request):
        return self.workspace_of(request)

    def filter(self, queryset, request):
        return self.only_workspace(queryset, request)

    def can_operate(self, request, conversation=None):
        key = conversation.scope_key if conversation is not None else self.workspace_of(request)
        return self.grants(request.user, key, "chat.support.operate")

    def is_scope_member(self, user, scope_key):
        return self.member_of(user, scope_key)

    def can_manage_rooms(self, request, scope_key):
        return self.grants(request.user, scope_key, "chat.rooms.create")

    def holds_capability(self, user, scope_key, capability):
        return self.grants(user, scope_key, capability)

    def can_moderate(self, user, scope_key):
        return self.grants(user, scope_key, "chat.moderate")

    def scope_members(self, user_ids, scope_key):
        return self.members_among(user_ids, scope_key)

    def capability_holders(self, user_ids, scope_key, capability):
        return self.holders_among(user_ids, scope_key, capability)
''',
    "tasks": '''

class TasksScopeProvider(WorkspaceScope, _TasksScope):
    def resolve(self, request):
        return self.workspace_of(request) or None

    def filter(self, queryset, request):
        field = "workspace_id" if any(
            f.name == "workspace_id" for f in queryset.model._meta.fields) else "board__workspace_id"
        return self.only_workspace(queryset, request, field=field)

    def can(self, request, action, board=None):
        if board is not None and board.workspace_id:
            key = str(board.workspace_id)
        else:
            key = self.workspace_of(request)
        if action == ADMIN:
            return self.grants(request.user, key, "tasks.admin")
        return self.member_of(request.user, key)
''',
    "video": '''

class VideoScopeProvider(WorkspaceScope, _VideoScope):
    def resolve(self, request):
        return self.workspace_of(request)

    def filter(self, queryset, request):
        return self.only_workspace(queryset, request)

    def is_member(self, request, scope_key):
        return self.member_of(request.user, scope_key)
''',
}

_SCOPES_SETTINGS = '''
# ─── Workspace scope providers (config/scopes.py) ───────────────────────────
# The shipped providers are single-scope and refuse to boot beside workspaces
# ({checks}). An explicit SCOPE_PROVIDER set above wins.
{assignments}'''


def workspace_scoped(libs: list[str]) -> list[str]:
    """Selected modules that need a workspace scope provider."""
    if "workspaces" not in libs:
        return []
    return [k for k in WORKSPACE_SCOPED if k in libs]


def scopes_py(libs: list[str]) -> str | None:
    """``config/scopes.py`` for the selection, or None."""
    keys = workspace_scoped(libs)
    if not keys:
        return None
    imports = sorted({"from stapel_workspaces.scope import WorkspaceScope",
                      *(line for k in keys for line in _SCOPES_IMPORTS[k])})
    return _SCOPES_HEAD + "\n".join(imports) + "\n" + "".join(_SCOPES[k] for k in keys)


def render_workspace_scopes(libs: list[str]) -> str:
    keys = workspace_scoped(libs)
    if not keys:
        return ""
    checks = {"chat": "stapel_chat.E005", "tasks": "stapel_tasks.E007", "video": "stapel_video.E009"}
    lines = []
    for k in keys:
        ns, cls = WORKSPACE_SCOPED[k]
        lines.append(
            f'{ns} = {{"SCOPE_PROVIDER": "config.scopes.{cls}", '
            f'**(globals().get("{ns}") or {{}})}}\n')
    return _SCOPES_SETTINGS.format(
        checks=", ".join(checks[k] for k in keys), assignments="".join(lines))


def moderation_selected(libs: list[str]) -> bool:
    return "moderation" in libs and "auth" in libs


def render_wiring(libs: list[str], *, flavor: str) -> str:
    """The ``{{STAPEL_WIRING}}`` fragment for a selection. ``flavor`` is
    ``"monolith"`` (service settings tier) or ``"minimal"`` (one file)."""
    parts = [render_preset_defaults(libs)]
    if moderation_media_selected(libs):
        parts.append(MODERATION_MEDIA_BASE)
    if moderation_without_llm(libs):
        parts.append(MODERATION_WITHOUT_LLM)
    if listings_without_geo(libs):
        parts.append(LISTINGS_WITHOUT_GEO)
    if moderation_selected(libs):
        parts.append(MODERATION_ROLES)
    parts.append(render_workspace_scopes(libs))
    if realtime_selected(libs):
        parts.append(_REALTIME_MONOLITH if flavor == "monolith" else _REALTIME_MINIMAL)
    parts.append(render_beat_schedule(libs, flavor=flavor))
    parts.append(render_middleware(libs))
    return "".join(p for p in parts if p)


_PROTOTYPE_DEV = '''
# {namespace}: the demo strategy {key} declares for a prototype-stage machine
# (this file's posture). An explicit value set above wins.
{namespace} = {{**{values!r}, **(globals().get("{namespace}") or {{}})}}
'''


def render_prototype_dev(libs: list[str]) -> str:
    """Each selected module's ``prototype_dev`` values (a mock carrier, a mock
    payment) for the local settings. The library refuses a mock outside the
    prototype stage, so only a settings module that declares that stage may
    carry this."""
    reg = _libs()
    out = []
    for key in reg:
        values = reg[key].get("prototype_dev")
        if key in libs and values:
            out.append(_PROTOTYPE_DEV.format(
                namespace=f"STAPEL_{key.upper()}", key=f"stapel-{key}", values=dict(values)))
    return "".join(out)


def render_dev_wiring(libs: list[str], *, prototype: bool = False) -> str:
    """The local settings' selection wiring. ``prototype``: the local settings
    module declares the prototype posture stage."""
    parts = [REALTIME_DEV if realtime_selected(libs) else ""]
    if prototype:
        parts.append(render_prototype_dev(libs))
    return "".join(parts)


#: Appended to the service tier's boot_smoke.py when stapel-search is
#: selected. The gate swaps DATABASES for Django's `dummy` backend, and
#: stapel_search.E003 compares the configured Postgres backend with the
#: connection's vendor, which a no-database gate cannot have. `check` under
#: base.py still runs E003 against the real database settings.
BOOT_SMOKE_SEARCH = """
# stapel_search.E003 compares the Postgres search backend with the database
# vendor; this gate has no database by design (see above). The plain `check`
# gate runs it against the real DATABASES.
SILENCED_SYSTEM_CHECKS = [*globals().get("SILENCED_SYSTEM_CHECKS", []), "stapel_search.E003"]
"""


#: Appended to boot_smoke.py when stapel-realtime is selected. base.py reads
#: the socket origin allowlist from the env (STAPEL_WS_ALLOWED_ORIGINS), which
#: this gate runs without, and an empty list is an error by design
#: (stapel_core.jwt.E001, stapel_chat.E014). The gate supplies the local
#: stack's origins the way it supplies FRONTEND_URL: an assignment in this
#: gate-only layer, never a default in base.py, and only when the env gave none.
BOOT_SMOKE_REALTIME = """
# Socket origins (stapel_core.jwt.E001, stapel_chat.E014): base.py reads them
# from the env, which this gate runs without; an empty allowlist is an error,
# so the gate states the local stack's origins (gate-only, as FRONTEND_URL).
if not STAPEL_WS_ALLOWED_ORIGINS:  # noqa: F405
    STAPEL_WS_ALLOWED_ORIGINS = ["http://localhost", "http://localhost:5173"]
STAPEL_REALTIME = {  # noqa: F405
    **STAPEL_REALTIME,  # noqa: F405
    "ALLOWED_ORIGINS": list(STAPEL_REALTIME.get("ALLOWED_ORIGINS") or STAPEL_WS_ALLOWED_ORIGINS),  # noqa: F405
}
"""


def boot_smoke_extra(libs: list[str]) -> str:
    parts = [BOOT_SMOKE_SEARCH if "search" in libs else ""]
    if realtime_selected(libs):
        parts.append(BOOT_SMOKE_REALTIME)
    return "".join(parts)


def asgi_py(libs: list[str], *, settings_module: str) -> str | None:
    """A realtime ``config/asgi.py`` for the selection, or None (keep default)."""
    if not realtime_selected(libs):
        return None
    return ASGI_REALTIME_PY.format(settings=settings_module)


def seed_commands(libs: list[str]) -> list[str]:
    """Reference-data seeds (currencies): before the project's own seeds,
    which may read them."""
    reg = _libs()
    return [cmd for k in reg if k in libs for cmd in reg[k].get("seed", [])]


def starter_seed_commands(libs: list[str]) -> list[str]:
    """Starter-content seeds (the demo category tree): after the project's own
    seeds, and each a no-op when the project already made that content."""
    reg = _libs()
    return [cmd for k in reg if k in libs for cmd in reg[k].get("starter_seed", [])]


def _seed_step(cmd: str) -> str:
    return f'optional "seed-{cmd.split()[2].replace("_", "-")}" {cmd}'


def testing_plugins(libs: list[str]) -> list[str]:
    """The ``<brick>.testing`` plugin modules the selected modules ship."""
    reg = _libs()
    return [reg[k]["pytest_plugin"] for k in reg if k in libs and reg[k].get("pytest_plugin")]


def render_pytest_plugins(libs: list[str]) -> str:
    """The service conftest's ``pytest_plugins`` header (empty for none).

    Explicit registration: a brick's test helpers enter a project's suite only
    through this line, never through a ``pytest11`` entry point.
    """
    plugins = testing_plugins(libs)
    if not plugins:
        return ""
    names = ", ".join(f'"{p}"' for p in plugins)
    return (
        "\n\n# Test helpers the installed modules ship (their `testing` modules).\n"
        f"pytest_plugins = [{names}]\n"
    )


def instance_workspace_selected(libs: list[str], comp) -> bool:
    """Workspaces under an internal posture: the instance's own workspace is
    named in settings (``inject_instance_workspace``) and made at boot."""
    return "workspaces" in libs and comp is not None and comp.model == "internal"


INSTANCE_WORKSPACE_BOOTSTRAP = '''
# optional: the instance's own workspace (STAPEL_WORKSPACES["DEFAULT_WORKSPACE_ID"]),
# owned by the bootstrap admin, who thereby owns the instance. Idempotent;
# without DJANGO_SUPERUSER_USERNAME it does nothing.
optional "instance-workspace" python manage.py workspaces_provision_space --owner "${DJANGO_SUPERUSER_USERNAME:-}"
'''


def render_bootstrap_seed(libs: list[str], *, instance_workspace: bool = False) -> str:
    """``optional`` bootstrap steps for each selected module's idempotent seed
    (reference data a fresh app needs: currencies, a starter category tree)."""
    lines = [_seed_step(cmd) for cmd in seed_commands(libs)]
    out = ("\n" + "\n".join(lines) + "\n") if lines else ""
    if instance_workspace:
        out += INSTANCE_WORKSPACE_BOOTSTRAP
    if moderation_selected(libs):
        out += MODERATION_LEAD_BOOTSTRAP
    return out


def render_bootstrap_starter(libs: list[str]) -> str:
    """``optional`` steps loading starter content after the project's seeds
    (``--seed-if-empty``: skipped once the project seeded its own)."""
    lines = [_seed_step(cmd) for cmd in starter_seed_commands(libs)]
    if not lines:
        return ""
    return (
        "\n# optional: starter content (a demo category tree) for a project that\n"
        "# seeded none of its own. After the project's seeds on purpose: each step\n"
        "# loads only into an empty table, so a project's own categories stand alone.\n"
        + "\n".join(lines) + "\n"
    )


#: Starter category trees, one per composite (a generic one otherwise). No
#: features: a category with none publishes without attribute answers, and a
#: project adds its own fields through the admin or its fixtures.
_STARTER_TREES: dict[str, list[tuple[str, str | None, str]]] = {
    "booking": [
        ("spaces", None, "Spaces"), ("meeting-rooms", "spaces", "Meeting rooms"),
        ("desks", "spaces", "Desks"), ("equipment", None, "Equipment"),
        ("services", None, "Services"),
    ],
    "classified": [
        ("electronics", None, "Electronics"), ("phones", "electronics", "Phones"),
        ("computers", "electronics", "Computers"), ("home", None, "Home and garden"),
        ("vehicles", None, "Vehicles"), ("other", None, "Other"),
    ],
}
_STARTER_GENERIC = [
    ("electronics", None, "Electronics"), ("phones", "electronics", "Phones"),
    ("computers", "electronics", "Computers"), ("home", None, "Home"),
    ("clothing", None, "Clothing"), ("other", None, "Other"),
]


def starter_catalog(libs: list[str]) -> dict[str, list] | None:
    """``{"features.json": [], "categories.json": [...]}`` for the selection,
    or None when categories is not selected."""
    if "categories" not in libs:
        return None
    tree = next((_STARTER_TREES[k] for k in composites(libs)[::-1] if k in _STARTER_TREES), _STARTER_GENERIC)
    cats = [
        {"slug": slug, "parent_slug": parent, "name": name, "active": True, "features": []}
        for slug, parent, name in tree
    ]
    return {"features.json": [], "categories.json": cats}
