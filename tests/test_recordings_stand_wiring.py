"""A scaffolded recordings project accepts an upload out of the box.

Found on a freshly generated internal stand (auth + agent + recordings, 2026-11-29),
four gaps on one path, each invisible alone:

* recordings files every recording under a workspace and asks the workspaces
  module for membership (fails closed) — without workspaces selected every
  upload was refused;
* under ``--auth-model internal`` the instance owner IS the owner of
  ``DEFAULT_WORKSPACE_ID``, which nothing set or created, so the bootstrap
  admin was a guest with no workspace;
* the image had no ffmpeg (``stapel_recordings.E006``);
* ``createsuperuser --noinput`` dropped ``DJANGO_SUPERUSER_EMAIL`` (the user
  model requires no email), so the SPA's email sign-in could not reach the admin;
* the list was mounted bare: no uploader, no way into a recording.
"""
import re
from types import SimpleNamespace
from unittest import mock

import pytest

from stapel_tools._boot_templates import BOOTSTRAP_LIB_SH
from stapel_tools.create_project import STAPEL_LIBS, create_project


def _project(tmp_path, modules, **kw):
    create_project(
        name="app", project_type="monolith", title="App", url="https://x.dev",
        company_name="X", company_email="x@x.dev", modules=modules,
        output_dir=tmp_path, use_submodules=False, init_git=False, **kw,
    )
    return tmp_path / "app"


def test_recordings_does_not_require_workspaces():
    assert "workspaces" not in STAPEL_LIBS["recordings"]["requires"]


def test_without_workspaces_recordings_belong_to_their_owner(tmp_path):
    svc = _project(tmp_path, ["auth", "recordings"], auth_model="internal",
                   auth_kinds="password", posture="prototype") / "svc-app"
    base = (svc / "config" / "settings" / "base.py").read_text()
    assert '"stapel_workspaces",' not in base
    assert re.search(r'"OWNERSHIP": [\'"]user[\'"]', base)
    assert "provision_space" not in (svc / "bootstrap.sh").read_text()


def test_internal_recordings_stand_is_wired_end_to_end(tmp_path):
    proj = _project(tmp_path, ["auth", "workspaces", "recordings"], auth_model="internal",
                    auth_kinds="email,password", posture="prototype")
    svc = proj / "svc-app"
    base = (svc / "config" / "settings" / "base.py").read_text()
    assert '"stapel_workspaces",' in base
    assert "OWNERSHIP" not in base
    ws_id = re.search(r'"DEFAULT_WORKSPACE_ID": [\'"]([0-9a-f-]{36})[\'"]', base)
    assert ws_id, "the instance names its own workspace"

    boot = (svc / "bootstrap.sh").read_text()
    superuser_at = boot.index('optional "superuser" ensure_superuser')
    ws_at = boot.index('optional "instance-workspace" python manage.py workspaces_provision_space')
    assert superuser_at < ws_at
    assert '--owner "${DJANGO_SUPERUSER_USERNAME:-}"' in boot

    dockerfile = (svc / "Dockerfile").read_text()
    assert re.search(r"apt-get install [^\n]* ffmpeg ", dockerfile)

    lib = (proj / "scripts" / "bootstrap_lib.sh").read_text()
    assert "DJANGO_SUPERUSER_EMAIL" in lib and "save(update_fields=['email'] + v)" in lib


def test_a_public_project_names_no_instance_workspace(tmp_path):
    svc = _project(tmp_path, ["auth", "workspaces"], auth_model="public") / "svc-app"
    assert "DEFAULT_WORKSPACE_ID" not in (svc / "config" / "settings" / "base.py").read_text()
    assert "provision_space" not in (svc / "bootstrap.sh").read_text()


def test_no_media_module_no_ffmpeg(tmp_path):
    svc = _project(tmp_path, ["auth"]) / "svc-app"
    assert "ffmpeg" not in (svc / "Dockerfile").read_text()


def test_the_recordings_page_joins_uploader_list_and_workspace():
    from stapel_tools import _frontend_templates as F

    src = F.render_recordings_page_tsx(("recordings", "workspaces"))
    assert "useOptionalWorkspaceSelection" in src
    assert "<RecordingUploader" in src and "<RecordingsList" in src
    assert "onOpen={(recording) => navigate(recording.id)}" in src
    assert "renderCreateAction={false}" in src


def test_the_recordings_page_without_workspaces_imports_none():
    from stapel_tools import _frontend_templates as F

    src = F.render_recordings_page_tsx(("recordings",))
    assert "workspaces-react" not in src and "workspaceId" not in src
    assert "<RecordingUploader" in src


@pytest.mark.parametrize("fields,saved", [
    (["email", "is_email_verified"], ["email", "is_email_verified"]),
    (["email"], ["email"]),
])
def test_the_bootstrap_email_is_saved_with_its_verified_flag(monkeypatch, fields, saved):
    """The e-mail line of bootstrap_lib.sh, run against a user model with and
    without the flag."""
    line = next(ln for ln in BOOTSTRAP_LIB_SH.splitlines() if "manage.py shell -c" in ln)
    code = line.split('shell -c "', 1)[1].split('" ||', 1)[0]
    user = mock.Mock(email="", pk=1)
    model = mock.Mock(USERNAME_FIELD="username")
    model._meta.concrete_fields = [SimpleNamespace(name=name) for name in fields]
    model.objects.filter.return_value.first.return_value = user
    model.objects.filter.return_value.exclude.return_value.exists.return_value = False
    monkeypatch.setattr("django.contrib.auth.get_user_model", lambda: model)
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", "a@x.dev")
    exec(code, {})  # noqa: S102
    assert user.email == "a@x.dev"
    user.save.assert_called_once_with(update_fields=saved)
    assert (user.is_email_verified is True) == ("is_email_verified" in fields)
