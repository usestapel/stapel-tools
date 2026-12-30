"""First sign-in of a generated project, and generation with stapel-tools alone."""
from __future__ import annotations

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

from stapel_tools import _gdpr_owners, _signin_delivery
from stapel_tools.create_project import STAPEL_LIBS, create_project, superuser_command
from stapel_tools._signin_delivery import env_example_block

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULES = sorted(k for k in STAPEL_LIBS if k != "core")


def _generate(out: Path, modules: list[str], project_type: str = "monolith", **kwargs) -> Path:
    create_project(
        name="p", project_type=project_type, title="P", url="https://p.example",
        company_name="Acme", company_email="hi@p.example", modules=list(modules),
        output_dir=out, use_submodules=False, init_git=False, **kwargs,
    )
    return out / "p"


def _settings(project: Path, tier: str) -> str:
    path = project / "svc-p" / "config" / "settings" / f"{tier}.py"
    return path.read_text(encoding="utf-8")


# ── the shipped GDPR owner list ──────────────────────────────────────────────

def test_shipped_owner_list_covers_every_registry_pin():
    shipped = _gdpr_owners.shipped_owners()
    stale = {
        key: (shipped.get(key, {}).get("version"), info["pin"])
        for key, info in STAPEL_LIBS.items()
        if key != _gdpr_owners.GDPR_HOST and shipped.get(key, {}).get("version") != info["pin"]
    }
    assert not stale, f"run python scripts/export_gdpr_owners.py: {stale}"


def test_shipped_owner_list_equals_the_installed_libraries():
    """The list against what the released libraries themselves declare."""
    from importlib import metadata

    compared = []
    for key, row in _gdpr_owners.shipped_owners().items():
        name = STAPEL_LIBS[key]["repo"].rstrip("/").split("/")[-1].removesuffix(".git")
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
        module_dir = _gdpr_owners._module_dir(key, None)
        if installed != row["version"] or module_dir is None:
            continue
        read = _gdpr_owners._declarations_in(key, module_dir)
        assert [(d.owner, list(d.subject_types), d.via) for d in read] == [
            (o["owner"], o["subject_types"], o["via"]) for o in row["owners"]
        ], key
        compared.append(key)
    if not compared:
        pytest.skip("no library is installed at its registry pin")


def test_a_module_nobody_can_answer_for_is_refused(monkeypatch):
    monkeypatch.setattr(_gdpr_owners, "shipped_owners", dict)
    monkeypatch.setattr(_gdpr_owners, "_module_dir", lambda *a: None)
    with pytest.raises(SystemExit, match="cannot know which personal data"):
        _gdpr_owners.read_owner_declarations("billing")


def test_gdpr_selection_has_owners_with_no_library_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(_gdpr_owners, "_module_dir", lambda *a: None)
    project = _generate(tmp_path, ["auth", "gdpr", "billing"])
    base = _settings(project, "base")
    for owner in ("auth", "billing", "notifications"):
        assert f"'{owner}'" in base.split('"DATA_OWNERS":')[1]


# ── the wheel alone, every selection ─────────────────────────────────────────

_PROBE = """
import importlib.util, sys
from pathlib import Path
from stapel_tools.create_project import STAPEL_LIBS, create_project, unreleased

out = Path(sys.argv[1])
core_only = {k for k in STAPEL_LIBS if k != "core" and not unreleased([k])}
assert importlib.util.find_spec("stapel_core") is None, "stapel-core is importable"
selections = [[m] for m in sorted(core_only - {"gdpr"})]
selections += [["gdpr", "auth", m] for m in sorted(core_only)]
selections += [sorted(core_only)]
for index, modules in enumerate(selections):
    name = f"p{index}"
    create_project(name=name, project_type="monolith", title=name, url="https://p.example",
                   company_name="Acme", company_email="hi@p.example", modules=modules,
                   output_dir=out, use_submodules=False, init_git=False)
    base = (out / name / f"svc-{name}" / "config" / "settings" / "base.py").read_text()
    if '"stapel_gdpr"' in base:
        assert '"DATA_OWNERS":' in base, modules
print("generated", len(selections))
"""


def test_every_selection_generates_with_stapel_tools_alone(tmp_path):
    """stapel-tools in its own venv, no Stapel library beside it: what an
    operator who pip-installed the generator has."""
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    python = venv / ("Scripts" if os.name == "nt" else "bin") / "python"
    site = subprocess.run(
        [str(python), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    # The package by path and nothing else: no index is asked for.
    (Path(site) / "stapel_tools_alone.pth").write_text(f"{REPO_ROOT}\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "STAPEL_"))}
    result = subprocess.run(
        [str(python), "-c", _PROBE, str(tmp_path / "out")],
        capture_output=True, text=True, cwd=tmp_path, env=env, timeout=600,
    )
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]


# ── sign-in codes ────────────────────────────────────────────────────────────

def test_auth_alone_gets_notifications_and_a_delivery_gate(tmp_path, capsys):
    project = _generate(tmp_path, ["auth"])
    assert '"stapel_notifications"' in _settings(project, "base")
    assert "config.signin_delivery.SignInBus" in _settings(project, "prod")
    assert "EMAIL_HOST = os.getenv" in _settings(project, "prod")
    assert "the code is %s" in _settings(project, "dev")
    env_example = (project / ".env.example").read_text()
    assert "EMAIL_PROVIDER=unconfigured" in env_example
    # Without it the first real provider stops the boot (notifications.E007).
    assert "\nCOMPANY_NAME=Acme\n" in env_example
    out = capsys.readouterr().out
    assert "Added notifications" in out
    assert superuser_command("svc-p") in out


def test_no_code_door_adds_nothing(tmp_path):
    project = _generate(tmp_path, ["auth"], auth_model="public", auth_kinds="oauth")
    assert '"stapel_notifications"' not in _settings(project, "base")
    assert not (project / "svc-p" / "config" / "signin_delivery.py").exists()


def test_minimal_preset_gets_the_gate_outside_debug(tmp_path):
    project = _generate(tmp_path, ["auth"], project_type="minimal")
    settings = (project / "config" / "settings.py").read_text()
    assert 'STAPEL_BUS_BACKEND = "config.signin_delivery.SignInBus"' in settings
    assert (project / "config" / "signin_delivery.py").is_file()
    compile(settings, "settings.py", "exec")


@pytest.mark.parametrize("provider,extra,refused", [
    ("unconfigured", {}, True),
    ("mock", {}, True),
    ("smtp", {"EMAIL_HOST": "smtp.example.com"}, True),
    ("smtp", {"EMAIL_HOST": "mail.internal"}, False),
    ("resend", {"RESEND_API_KEY": ""}, True),
    ("resend", {"RESEND_API_KEY": "k"}, False),
    ("my.project.Provider", {}, False),
])
def test_the_bus_refuses_what_cannot_be_delivered(monkeypatch, provider, extra, refused):
    carried = []

    class Bus:
        def publish(self, topic, event):
            carried.append(event)

    conf = types.SimpleNamespace(EMAIL_PROVIDER=provider, RESEND_API_KEY="", **{})
    for key, value in extra.items():
        setattr(conf, key, value)
    for name, module in {
        "django": types.ModuleType("django"),
        "django.conf": types.SimpleNamespace(
            settings=types.SimpleNamespace(EMAIL_HOST=extra.get("EMAIL_HOST", ""))),
        "stapel_core.bus.backends.memory": types.SimpleNamespace(MemoryBus=Bus),
        "stapel_notifications.conf": types.SimpleNamespace(notifications_settings=conf),
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    scope: dict = {}
    exec(_signin_delivery.SIGNIN_DELIVERY_PY, scope)
    event = types.SimpleNamespace(payload={"notification_type": "otp_code", "email": "a@b.co"})
    if refused:
        with pytest.raises(RuntimeError, match="Sign-in code not sent"):
            scope["SignInBus"]().publish("notification.requested", event)
        assert not carried
    else:
        scope["SignInBus"]().publish("notification.requested", event)
        assert carried == [event]


def test_a_broker_project_is_told_nothing_refuses():
    plain = env_example_block("Acme")
    brokered = env_example_block("Acme", brokered=True)
    assert "a code request is refused" in plain
    assert "is refused" not in brokered and "NOT refused" in brokered
    assert "consume_notifications" in brokered
    for text in (plain, brokered):
        assert "{{" not in text and "\nCOMPANY_NAME=Acme\n" in text
