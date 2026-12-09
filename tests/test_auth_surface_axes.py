"""stapel-auth 0.55 mounts a route block only while its axis is on, and its
guest door, admin API and service keys are off by default. The scaffold opens
exactly what its own consumers call: the admin screens the generated SPA
routes, and the guest door where a selected module admits guest-keyed writes.
Nothing else, and an explicit --module-config value wins."""
import json
import sys

import pytest

from stapel_tools import new_service
from stapel_tools._auth_model import (
    ADMIN_SCREEN_AXES,
    SPLIT_AUTH_SERVICE_AXES,
    merge_surface_axes,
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
