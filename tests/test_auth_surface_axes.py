"""stapel-auth 0.55 mounts a route block only while its axis is on, and its
guest door, admin API and service keys are off by default. The scaffold opens
exactly what its own consumers call: the admin screens the generated SPA
routes, and the guest door where a selected module admits guest-keyed writes.
Nothing else, and an explicit --module-config value wins.

From 0.55.1 the Security page's password panel no longer depends on password
sign-in (``AUTH_PASSWORD_MANAGEMENT``, on by default), and ``capabilities()``
reports every axis; the live test asks a generated project both."""
import importlib.util
import json
import os
import subprocess
import sys

import pytest

from stapel_tools import new_service
from stapel_tools._auth_model import (
    ADMIN_SCREEN_AXES,
    SPLIT_AUTH_SERVICE_AXES,
    SURFACE_CAPABILITY_KEYS,
    merge_surface_axes,
    resolve,
    surface_axes,
)
from stapel_tools.composition.bricks import BRICK_UI
from stapel_tools.create_project import create_project

pytest.importorskip("stapel_core")

_SURFACE = ("AUTH_SERVICE_API_KEYS", "AUTH_ADMIN_API",
            "AUTH_TOKEN_INTROSPECTION", "AUTH_OPENID_DISCOVERY")


def _settings(tmp_path, project_type, modules, **kw):
    create_project(
        name="app", project_type=project_type, title="App",
        url="https://app.example", company_name="Acme",
        company_email="hi@app.example", modules=["core", *modules],
        output_dir=tmp_path, use_submodules=False, init_git=False, **kw,
    )
    proj = tmp_path / "app"
    if project_type == "minimal":
        return (proj / "config" / "settings.py").read_text()
    return (proj / "svc-app" / "config" / "settings" / "base.py").read_text()


def test_every_mapped_screen_is_an_auth_nav_entry():
    auth_ids = {e.id for e in BRICK_UI["auth"].nav}
    assert set(ADMIN_SCREEN_AXES) <= auth_ids


def test_surface_axes_from_screens_and_guests():
    assert surface_axes() == {}
    assert surface_axes(screens={"admin.service_keys", "auth.login"}) == {
        "AUTH_SERVICE_API_KEYS": True}
    assert surface_axes(screens={"admin.staff_roles"}, guests=True) == {
        "AUTH_ADMIN_API": True, "AUTH_ANONYMOUS": True}


def test_explicit_value_wins_over_a_surface_axis():
    merged = merge_surface_axes({"auth": {"AUTH_ADMIN_API": False}}, {"AUTH_ADMIN_API": True})
    assert merged == {"auth": {"AUTH_ADMIN_API": False}}
    assert merge_surface_axes(None, {}) is None


def test_monolith_with_admin_screens_opens_their_axes(tmp_path):
    base = _settings(tmp_path, "monolith", ["auth"])
    assert '"AUTH_SERVICE_API_KEYS": True' in base
    assert '"AUTH_ADMIN_API": True' in base
    # No generated service calls introspection or discovery.
    assert "AUTH_TOKEN_INTROSPECTION" not in base
    assert "AUTH_OPENID_DISCOVERY" not in base
    # Nothing in it admits a guest-keyed write: the guest door stays shut.
    assert "AUTH_ANONYMOUS" not in base


def test_no_sign_in_route_no_admin_screens_no_surface(tmp_path):
    """Inversion: the anonymous model routes no auth screen, so it opens no
    admin axis (its guest door comes from the model itself)."""
    base = _settings(tmp_path, "monolith", ["auth", "orders"], auth_model="anonymous")
    for axis in _SURFACE:
        assert axis not in base, axis
    assert '"AUTH_ANONYMOUS": True' in base


def test_minimal_without_frontend_opens_no_admin_axis(tmp_path):
    settings = _settings(tmp_path, "minimal", ["auth"])
    for axis in _SURFACE:
        assert axis not in settings, axis
    assert "AUTH_ANONYMOUS" not in settings


def test_guest_keyed_write_opens_the_guest_door(tmp_path):
    settings = _settings(tmp_path, "minimal", ["auth", "orders"])
    assert '"AUTH_ANONYMOUS": True' in settings


def test_module_config_closing_the_guest_door_wins(tmp_path):
    settings = _settings(tmp_path, "minimal", ["auth", "orders"],
                         module_config={"auth": {"AUTH_ANONYMOUS": False}})
    assert '"AUTH_ANONYMOUS": False' in settings
    assert '"AUTH_ANONYMOUS": True' not in settings


@pytest.mark.parametrize(("apps", "expected"), [
    (["stapel_auth"], {axis: True for axis in SPLIT_AUTH_SERVICE_AXES}),
    (["stapel_gdpr"], None),
])
def test_split_auth_service_opens_its_admin_surface(monkeypatch, apps, expected):
    seen = {}
    monkeypatch.setattr(new_service, "scaffold_service",
                        lambda **kw: seen.update(kw))
    monkeypatch.setattr(sys, "argv", ["stapel-new-service", "svc", "--stapel-apps", *apps])
    new_service.main()
    got = (seen["module_config"] or {}).get("auth")
    assert got == expected, json.dumps(seen["module_config"])


_HAVE = all(importlib.util.find_spec(m) for m in ("stapel_auth", "celery"))
_needs_auth = pytest.mark.skipif(
    not _HAVE, reason="stapel-auth/celery not importable (CI's test extra installs both)",
)


@_needs_auth
def test_every_axis_named_here_is_a_library_axis():
    import stapel_auth

    doc = os.path.join(os.path.dirname(stapel_auth.__file__), "docs", "capabilities.json")
    with open(doc) as fh:
        axes = {a["key"]: a for a in json.load(fh)["axes"]}
    named = {*ADMIN_SCREEN_AXES.values(), *SPLIT_AUTH_SERVICE_AXES, *SURFACE_CAPABILITY_KEYS}
    assert named <= set(axes), sorted(named - set(axes))
    # The scaffold leaves password management to the library default.
    assert axes["AUTH_PASSWORD_MANAGEMENT"]["default"] is True


_PROBE = r"""
import json
import django
django.setup()
from django.test import Client
from django.urls import NoReverseMatch, reverse
def mounted(name):
    try:
        reverse(name)
    except NoReverseMatch:
        return False
    return True
cap = Client(HTTP_HOST="localhost").get(reverse("capabilities")).json()
print(json.dumps({
    "cap": cap,
    "routes": {n: mounted(n) for n in (
        "password_methods", "password_change", "password_change_otp_request",
        "password_forced_change", "password_login", "password_reset_email_request",
        "staff-roles", "sso_orgs", "oauth2_introspect", "openid-configuration",
        "me", "logout", "verify_token", "sessions", "security_status", "security_audit",
        "verification_preferences", "email_delayed_status", "phone_delayed_status",
        "totp_delayed_status", "passkey_list", "oauth_links", "qr_generate",
    )},
}))
"""


def _probe(tmp_path, kinds="email", **kw) -> dict:
    create_project(
        name="sec", project_type="minimal", title="Sec", url="https://sec.example",
        company_name="X", company_email="x@sec.example", modules=["core", "auth"],
        output_dir=tmp_path, use_submodules=False, init_git=False,
        auth_model="internal", auth_kinds=kinds, posture="prototype", **kw,
    )
    project = tmp_path / "sec"
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings",
           "PYTHONPATH": str(project)}
    env.pop("CELERY_BROKER_URL", None)
    result = subprocess.run(
        [sys.executable, "-c", _PROBE], cwd=project, env=env,
        capture_output=True, text=True, timeout=300,
    )
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-4000:]
    return json.loads(result.stdout.strip().splitlines()[-1])


@_needs_auth
def test_security_page_routes_live_without_password_sign_in(tmp_path):
    """An in-house tool that signs in by e-mail code: password login and
    registration are off, the admin screens' axes are on. The Security page's
    password panel is served (0.55.0 answered 404 here), forgot-password is
    not, and capabilities() says exactly that."""
    axes = surface_axes(screens=set(ADMIN_SCREEN_AXES))
    got = _probe(tmp_path, module_config={"auth": axes})
    cap, routes = got["cap"], got["routes"]
    assert cap["login"]["password"] is False
    for route in ("password_methods", "password_change", "password_change_otp_request",
                  "password_forced_change"):
        assert routes[route] is True, route
    assert routes["password_login"] is False
    assert routes["password_reset_email_request"] is False
    assert cap["password"] == {"management": True, "reset": False}
    assert cap["admin"] == {"api": True, "service_api_keys": True}
    assert cap["openid"] == {"discovery": False, "introspection": False}
    assert routes["staff-roles"] is True
    assert routes["sso_orgs"] is False
    assert routes["oauth2_introspect"] is False
    assert routes["openid-configuration"] is False
    # Every axis the scaffold reasons about has its key, and it follows the axis.
    for axis, (group, key) in SURFACE_CAPABILITY_KEYS.items():
        expected = axes.get(axis, axis == "AUTH_PASSWORD_MANAGEMENT")
        assert cap[group][key] is expected, axis


@_needs_auth
def test_inversion_password_management_off_closes_the_panel_routes(tmp_path):
    got = _probe(tmp_path, module_config={"auth": {"AUTH_PASSWORD_MANAGEMENT": False}})
    assert got["cap"]["password"]["management"] is False
    assert got["routes"]["password_methods"] is False
    assert got["routes"]["password_change"] is False
    assert got["cap"]["admin"] == {"api": False, "service_api_keys": False}


#: Security page widget -> (route it reads when it mounts, the capabilities
#: verdict @stapel/auth-react (>= 0.32) mounts it on). A widget whose verdict
#: is open must find its route mounted, or the page shows a 404.
_SECURITY_WIDGETS = {
    "account": ("me", lambda c: True),
    "sessions": ("sessions", lambda c: True),
    "status": ("security_status", lambda c: True),
    "audit": ("security_audit", lambda c: True),
    "verification": ("verification_preferences", lambda c: True),
    "email_change": ("email_delayed_status",
                     lambda c: c["login"]["email"] or c["registration"]["email"]),
    "phone_change": ("phone_delayed_status",
                     lambda c: c["login"]["phone"] or c["registration"]["phone"]),
    "password": ("password_methods", lambda c: c["password"]["management"]),
    "totp": ("totp_delayed_status", lambda c: c["mfa"]["totp"]),
    "passkeys": ("passkey_list", lambda c: c["login"]["passkey"]),
    "oauth_links": ("oauth_links", lambda c: bool(c["registration"]["oauth"])),
    "qr_device_link": ("qr_generate", lambda c: c["login"]["qr"]),
}


@_needs_auth
@pytest.mark.parametrize("kinds", ["password", "email"])
def test_security_page_reads_no_unmounted_route(tmp_path, kinds):
    """Every widget the generated Security page mounts finds its route; the
    account plumbing (me, logout, verify) is there whatever the door. On
    stapel-auth 0.55.0-0.55.1 a password-only project had neither me/ nor
    logout/."""
    got = _probe(tmp_path, kinds=kinds)
    cap, routes = got["cap"], got["routes"]
    for route in ("me", "logout", "verify_token"):
        assert routes[route] is True, (kinds, route)
    dead = [w for w, (route, opens) in _SECURITY_WIDGETS.items()
            if opens(cap) and not routes[route]]
    assert dead == [], (kinds, dead)
    if kinds == "password":
        # Product limit, not a 404: a password-only account has no e-mail or
        # phone channel, so the Security page offers no contact change.
        assert routes["email_delayed_status"] is False
        assert routes["password_reset_email_request"] is True


@pytest.mark.parametrize(("model", "kinds"), [
    ("internal", "qr"),
    ("internal", "passkey"),
    ("internal", "qr,passkey"),
    ("public", "qr,passkey"),
    # A magic link signs in an existing account only; a public project is
    # for self-registration, so magic alone lets nobody join.
    ("public", "magic"),
    ("public", "magic,qr,passkey"),
])
def test_kinds_that_cannot_start_a_first_session_are_refused(model, kinds):
    with pytest.raises(ValueError, match="sign anybody in"):
        resolve(model, kinds, None, auth_selected=True)


@pytest.mark.parametrize("kinds", ["magic", "magic,qr,passkey"])
def test_internal_magic_link_starts_a_first_session(kinds):
    """An in-house passwordless tool: admins create the accounts, a magic
    link signs an existing active account in (stapel-auth's
    magic_link/views.py looks the address up among active users)."""
    comp = resolve("internal", kinds, None, auth_selected=True)
    assert comp.kinds == tuple(kinds.split(","))


def test_inversion_a_first_session_kind_admits_the_rest():
    assert resolve("public", "email,qr,passkey,magic", None, auth_selected=True).kinds == (
        "email", "qr", "passkey", "magic")
