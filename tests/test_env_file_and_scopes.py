"""The env file a container reads, and workspace scope providers.

1. ``--env-file X`` only sets compose interpolation; a service's own
   ``env_file`` decides what the container sees. A service file pinned to
   ``.env`` made ``deploy.sh .env.stage`` check one file and run on another,
   and a clean clone's local stack fail on a missing ``.env``.
2. chat/tasks/video beside workspaces refuse to boot on their shipped
   single-scope providers; the scaffold emits ``config/scopes.py``.
"""
import ast
import os
import shutil
import subprocess

import pytest
import yaml

from stapel_tools._wiring import render_wiring, scopes_py, workspace_scoped
from stapel_tools.create_project import create_project


def _create(tmp_path, modules=("core",)):
    create_project(
        name="app", project_type="monolith", title="App",
        url="https://x.dev", company_name="X", company_email="x@x.dev",
        modules=list(modules), output_dir=tmp_path,
        use_submodules=False, init_git=False,
    )
    return tmp_path / "app"


def _config(proj, compose_file, env_file, export=None):
    env = {k: v for k, v in os.environ.items() if k != "STAPEL_ENV_FILE"}
    if export:
        env["STAPEL_ENV_FILE"] = export
    return subprocess.run(
        ["docker", "compose", "-f", compose_file, "--env-file", env_file, "config"],
        cwd=proj, capture_output=True, text=True, env=env,
    )


def test_every_service_env_file_follows_stapel_env_file(tmp_path):
    proj = _create(tmp_path)
    svc = yaml.safe_load((proj / "svc-app.yml").read_text())["services"]["svc-app"]
    assert svc["env_file"].startswith("${STAPEL_ENV_FILE:?")
    assert "env_file" not in (proj / "docker-compose.local.yml").read_text()
    assert "STAPEL_ENV_FILE=.env.local" in (proj / ".env.local").read_text()
    deploy = (proj / "deploy" / "deploy.sh").read_text()
    assert deploy.index('export STAPEL_ENV_FILE="$ENV_FILE"') < deploy.index('sh "$SCRIPT_DIR/check-env.sh"')
    assert 'export STAPEL_ENV_FILE="$ENV_FILE"' in (proj / "deploy" / "verify-stand-state.sh").read_text()


@pytest.mark.skipif(shutil.which("docker") is None, reason="needs the docker CLI")
def test_the_container_reads_the_env_file_that_was_chosen(tmp_path):
    proj = _create(tmp_path)
    (proj / ".env").unlink(missing_ok=True)
    # A clean clone: no .env, the committed .env.local alone runs the stack.
    local = _config(proj, "docker-compose.local.yml", ".env.local")
    assert local.returncode == 0, local.stderr
    env = yaml.safe_load(local.stdout)["services"]["svc-app"]["environment"]
    assert env["STAPEL_LOCAL_ENV"] == "1"

    (proj / ".env").write_text("REVIEW_MARKER=from-default-env\n")
    (proj / ".env.stage").write_text("REVIEW_MARKER=from-stage\n")
    stage = _config(proj, "docker-compose.yml", ".env.stage", export=".env.stage")
    assert stage.returncode == 0, stage.stderr
    env = yaml.safe_load(stage.stdout)["services"]["svc-app"]["environment"]
    assert env["REVIEW_MARKER"] == "from-stage"

    # Without the export a stand run fails loudly instead of reading .env.
    bare = _config(proj, "docker-compose.yml", ".env.stage")
    assert bare.returncode != 0 and "STAPEL_ENV_FILE" in bare.stderr


def test_deploy_refuses_a_service_file_with_a_pinned_env_file(tmp_path):
    proj = _create(tmp_path)
    svc = proj / "svc-app.yml"
    svc.write_text(svc.read_text().replace(
        'env_file: "${STAPEL_ENV_FILE:?set STAPEL_ENV_FILE to the env file passed as --env-file}"',
        'env_file: ".env"'))
    (proj / ".env.stage").write_text("X=1\n")
    r = subprocess.run(["sh", "deploy/deploy.sh", ".env.stage"], cwd=proj,
                       capture_output=True, text=True)
    assert r.returncode == 1 and "pin env_file" in r.stderr


@pytest.mark.parametrize("libs, expected", [
    (["workspaces", "chat"], ["chat"]),
    (["workspaces", "chat", "tasks", "video"], ["chat", "tasks", "video"]),
    (["chat", "tasks"], []),
    (["workspaces"], []),
])
def test_providers_only_beside_workspaces(libs, expected):
    assert workspace_scoped(libs) == expected
    body = scopes_py(libs)
    assert (body is None) == (not expected)
    wiring = render_wiring(libs, flavor="monolith")
    for key, ns, cls in (("chat", "STAPEL_CHAT", "ChatScopeProvider"),
                         ("tasks", "STAPEL_TASKS", "TasksScopeProvider"),
                         ("video", "STAPEL_VIDEO", "VideoScopeProvider")):
        line = f'{ns} = {{"SCOPE_PROVIDER": "config.scopes.{cls}"'
        assert (line in wiring) == (key in expected)
        if body is not None:
            assert (f"class {cls}(" in body) == (key in expected)
    if body is not None:
        ast.parse(body)


def test_monolith_writes_config_scopes(tmp_path):
    proj = _create(tmp_path, modules=["core", "auth", "workspaces", "chat"])
    scopes = proj / "svc-app" / "config" / "scopes.py"
    assert "class ChatScopeProvider(WorkspaceScope, _ChatScope)" in scopes.read_text()
    base = (proj / "svc-app" / "config" / "settings" / "base.py").read_text()
    assert '"SCOPE_PROVIDER": "config.scopes.ChatScopeProvider"' in base


def test_chat_provider_answers_capability_questions_from_the_workspace(monkeypatch):
    """chat 0.15 asks ``holds_capability`` (room access policies) and
    ``can_moderate`` (hide/move); both are closed on chat's base class, so a
    provider that does not answer them admits no capability holder and no
    moderator. The generated provider answers from the workspace role."""
    import sys
    import types

    asked = []

    class WorkspaceScope:
        def grants(self, user, workspace_id, capability):
            asked.append((user, workspace_id, capability))
            return capability != "denied"

    class ChatBase:
        def holds_capability(self, user, scope_key, capability):
            return False

        def can_moderate(self, user, scope_key):
            return False

    ws = types.ModuleType("stapel_workspaces.scope")
    ws.WorkspaceScope = WorkspaceScope
    chat = types.ModuleType("stapel_chat.scope")
    chat.ScopeProvider = ChatBase
    monkeypatch.setitem(sys.modules, "stapel_workspaces.scope", ws)
    monkeypatch.setitem(sys.modules, "stapel_chat.scope", chat)

    namespace = {}
    exec(compile(scopes_py(["workspaces", "chat"]), "scopes.py", "exec"), namespace)
    provider = namespace["ChatScopeProvider"]()

    assert provider.holds_capability("u1", "w1", "chat.read") is True
    assert provider.holds_capability("u1", "w1", "denied") is False
    assert provider.can_moderate("u2", "w2") is True
    assert asked == [("u1", "w1", "chat.read"), ("u1", "w1", "denied"),
                     ("u2", "w2", "chat.moderate")]


def test_chat_provider_answers_fan_out_in_one_batch(monkeypatch):
    """chat asks ``scope_members`` / ``capability_holders`` when a message
    fans out; chat's base loops the single questions (a query per user). The
    generated provider hands the whole id set to the workspace's batch forms
    (stapel-workspaces 0.42 ``members_among`` / ``holders_among``)."""
    import sys
    import types

    asked = []

    class WorkspaceScope:
        def members_among(self, user_ids, workspace_id):
            asked.append(("members", list(user_ids), workspace_id))
            return {u for u in user_ids if u != "out"}

        def holders_among(self, user_ids, workspace_id, capability):
            asked.append(("holders", list(user_ids), workspace_id, capability))
            return {u for u in user_ids if u == "mod"}

    class ChatBase:
        def scope_members(self, user_ids, scope_key):
            raise AssertionError("the looping base must not be reached")

        def capability_holders(self, user_ids, scope_key, capability):
            raise AssertionError("the looping base must not be reached")

    ws = types.ModuleType("stapel_workspaces.scope")
    ws.WorkspaceScope = WorkspaceScope
    chat = types.ModuleType("stapel_chat.scope")
    chat.ScopeProvider = ChatBase
    monkeypatch.setitem(sys.modules, "stapel_workspaces.scope", ws)
    monkeypatch.setitem(sys.modules, "stapel_chat.scope", chat)

    namespace = {}
    exec(compile(scopes_py(["workspaces", "chat"]), "scopes.py", "exec"), namespace)
    provider = namespace["ChatScopeProvider"]()

    assert provider.scope_members(["a", "out", "b"], "w1") == {"a", "b"}
    assert provider.capability_holders(["a", "mod"], "w1", "chat.moderate") == {"mod"}
    assert asked == [("members", ["a", "out", "b"], "w1"),
                     ("holders", ["a", "mod"], "w1", "chat.moderate")]


@pytest.mark.parametrize("libs",[["chat"], ["tasks"], ["chat", "tasks", "video"]])
def test_config_scopes_passes_the_projects_own_ruff(tmp_path, libs):
    """The generated service runs `ruff check .` (isort included) as a gate:
    scopes.py has to pass it under the service's own ruff config."""
    if shutil.which("ruff") is None:
        pytest.skip("ruff unavailable")
    proj = _create(tmp_path, modules=["core", "auth"])
    svc = proj / "svc-app"
    (svc / "config" / "scopes.py").write_text(scopes_py(["workspaces", *libs]), encoding="utf-8")
    proc = subprocess.run(["ruff", "check", "--preview", "config/scopes.py"], cwd=svc,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_kmp_local_repo_has_a_reproducible_bootstrap(tmp_path):
    """`stapel.repo=local` resolved stapel-kmp from whoever's ~/.m2 had it; the
    project now publishes the pinned train there itself (`make stapel-local`)."""
    from stapel_tools.composition.kmp.vendor import load_pin

    create_project(
        name="app", project_type="monolith", title="App", url="https://x.dev",
        company_name="X", company_email="x@x.dev", modules=["core", "auth"],
        output_dir=tmp_path, use_submodules=False, init_git=False,
        mobile="kmp", mobile_maven_repo="local", mobile_id="dev.x.app", mobile_offline=True,
    )
    mobile = next(p.parent for p in tmp_path.rglob("stapel.composition.json")
                  if (p.parent / "settings.gradle.kts").exists())
    make = (mobile / "Makefile").read_text()
    pin = load_pin()
    assert f"STAPEL_KMP_REF ?= {pin['commit']}" in make
    assert "publishToMavenLocal" in make and "stapel-local:" in make
    assert "make stapel-local" in (mobile / "README.md").read_text()
