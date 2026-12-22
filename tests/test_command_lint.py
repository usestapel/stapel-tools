"""CMD001/CMD002: one management command name shipped by two apps."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from stapel_tools import command_lint, escape_lint

PLAIN = "class Command:\n    pass\n"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _command(app_dir: Path, name: str, text: str = PLAIN) -> Path:
    return _write(app_dir / "management" / "commands" / f"{name}.py", text)


def _library(workspace: Path, short: str, *commands: str) -> Path:
    """A sibling checkout in the fleet's flat layout. The names are made up so
    no installed package can stand in for it."""
    repo = workspace / f"stapel-{short}"
    _write(repo / "__init__.py", "")
    _write(repo / "pyproject.toml", f'[project]\nname = "stapel-{short}"\n')
    for name in commands:
        _command(repo, name)
    return repo


def _host(workspace: Path, *packages: str) -> Path:
    project = workspace / "host"
    _write(project / "manage.py", "")
    apps = ", ".join(f'"stapel_{p}"' for p in packages)
    _write(project / "config" / "settings.py", f'INSTALLED_APPS = [{apps}, "shop"]\n')
    return project


def _rules(findings) -> list[str]:
    return [f.rule for f in findings]


# -- CMD002: library against host app ----------------------------------------


def test_host_command_shadowed_by_a_library_is_reported_with_both_sides(tmp_path):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path, "zzalpha")
    mine = _command(project / "shop", "provision_thing")

    [finding] = command_lint.lint_project(project)

    assert finding.rule == "CMD002"
    assert finding.level == "warning"
    assert finding.path == str(mine)
    assert "shop.management.commands.provision_thing (app 'shop')" in finding.message
    assert (
        "stapel_zzalpha.management.commands.provision_thing (app 'stapel_zzalpha')"
        in finding.message
    )


def test_inversion_renaming_the_library_command_silences_it(tmp_path):
    repo = _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path, "zzalpha")
    _command(project / "shop", "provision_thing")
    assert _rules(command_lint.lint_project(project)) == ["CMD002"]

    commands = repo / "management" / "commands"
    (commands / "provision_thing.py").rename(commands / "zzalpha_provision_thing.py")

    assert command_lint.lint_project(project) == []


def test_a_package_the_project_does_not_install_is_not_compared(tmp_path):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path)
    _command(project / "shop", "provision_thing")

    assert command_lint.lint_project(project) == []


def test_a_requirements_pin_installs_the_package_too(tmp_path):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path)
    _write(project / "requirements.txt", "stapel-zzalpha>=1,<2\n")
    _command(project / "shop", "provision_thing")

    assert _rules(command_lint.lint_project(project)) == ["CMD002"]


def test_suite_commands_and_vendored_checkouts_are_not_host_apps(tmp_path):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path, "zzalpha")
    _command(project / "tests" / "app", "provision_thing")
    _command(project / "stapel-zzalpha", "provision_thing")
    _command(project / "shop", "_provision_thing")

    assert command_lint.lint_project(project) == []


def test_a_nested_worktree_is_neither_a_service_nor_an_install(tmp_path):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path)
    copy = project / ".worktrees" / "old"
    _write(copy / "manage.py", "")
    _write(copy / "config" / "settings.py", 'INSTALLED_APPS = ["stapel_zzalpha"]\n')
    _command(copy / "shop", "provision_thing")
    _command(project / "shop", "provision_thing")

    assert command_lint.lint_project(project) == []


def test_two_services_are_two_namespaces(tmp_path):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = tmp_path / "fleet"
    _write(project / "svc-a" / "manage.py", "")
    _write(project / "svc-a" / "requirements.txt", "stapel-zzalpha>=1\n")
    _write(project / "svc-b" / "manage.py", "")
    _command(project / "svc-b" / "shop", "provision_thing")

    assert command_lint.lint_project(project, search_roots=[tmp_path]) == []

    _command(project / "svc-a" / "shop", "provision_thing")
    [finding] = command_lint.lint_project(project, search_roots=[tmp_path])
    assert "svc-a" in finding.path


@pytest.mark.parametrize(
    "text",
    [
        "class Command:  # noqa: CMD002 - replaces the library one on purpose\n    pass\n",
        "from x import Command  # noqa: CMD002 - re-export\n",
    ],
)
def test_a_deliberate_override_says_so(tmp_path, text):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path, "zzalpha")
    _command(project / "shop", "provision_thing", text)

    assert command_lint.lint_project(project) == []
    assert escape_lint.lint_project(
        project, composed=[lambda: command_lint.lint_project(project)]
    ) == []


# -- CMD001: library against library -----------------------------------------


def test_two_libraries_sharing_a_name_in_a_host(tmp_path):
    _library(tmp_path, "zzalpha", "sweep")
    beta = _library(tmp_path, "zzbeta", "sweep")
    project = _host(tmp_path, "zzalpha", "zzbeta")

    [finding] = command_lint.lint_project(project)
    assert finding.rule == "CMD001"
    assert "app 'stapel_zzalpha'" in finding.message
    assert "app 'stapel_zzbeta'" in finding.message

    (beta / "management" / "commands" / "sweep.py").unlink()
    assert command_lint.lint_project(project) == []


def test_a_library_repo_is_compared_with_its_siblings(tmp_path):
    alpha = _library(tmp_path, "zzalpha", "sweep")
    beta = _library(tmp_path, "zzbeta", "sweep")

    [finding] = command_lint.lint_project(alpha)
    assert finding.rule == "CMD001"
    assert finding.path.startswith(str(alpha))

    (beta / "management" / "commands" / "sweep.py").unlink()
    assert command_lint.lint_project(alpha) == []


def test_fleet_mode_compares_packages_the_project_does_not_install(tmp_path):
    _library(tmp_path, "zzalpha", "zz_sweep_everything")
    _library(tmp_path, "zzbeta", "zz_sweep_everything")
    project = _host(tmp_path)

    assert command_lint.lint_project(project) == []
    found = command_lint.lint_project(project, fleet=True)
    assert "zz_sweep_everything" in " ".join(f.message for f in found)


# -- the deferring-alias declaration -----------------------------------------

ALIAS = '__stapel_defers_to_host__ = "zzalpha_provision_thing"\n' + PLAIN


def _aliased(tmp_path: Path, alias_text: str = ALIAS) -> tuple[Path, Path]:
    repo = _library(tmp_path, "zzalpha", "zzalpha_provision_thing")
    _command(repo, "provision_thing", alias_text)
    project = _host(tmp_path, "zzalpha")
    _command(project / "shop", "provision_thing")
    return repo, project


def test_a_declared_alias_is_not_a_collision(tmp_path):
    _, project = _aliased(tmp_path)
    assert command_lint.lint_project(project) == []


def test_inversion_without_the_declaration_the_alias_is_a_collision(tmp_path):
    _, project = _aliased(tmp_path, PLAIN)
    assert _rules(command_lint.lint_project(project)) == ["CMD002"]


def test_inversion_a_declaration_without_the_canonical_command_is_ignored(tmp_path):
    repo, project = _aliased(tmp_path)
    (repo / "management" / "commands" / "zzalpha_provision_thing.py").unlink()
    assert _rules(command_lint.lint_project(project)) == ["CMD002"]


def test_a_declaration_naming_itself_is_ignored(tmp_path):
    _, project = _aliased(
        tmp_path, '__stapel_defers_to_host__ = "provision_thing"\n' + PLAIN
    )
    assert _rules(command_lint.lint_project(project)) == ["CMD002"]


def test_two_aliases_have_nobody_to_hand_over_to(tmp_path):
    for short in ("zzalpha", "zzbeta"):
        repo = _library(tmp_path, short, f"{short}_provision_thing")
        _command(
            repo,
            "provision_thing",
            f'__stapel_defers_to_host__ = "{short}_provision_thing"\n' + PLAIN,
        )
    project = _host(tmp_path, "zzalpha", "zzbeta")
    assert _rules(command_lint.lint_project(project)) == ["CMD001"]


# -- CLI ----------------------------------------------------------------------


def test_cli_warns_without_blocking_and_strict_blocks(tmp_path, capsys):
    _library(tmp_path, "zzalpha", "provision_thing")
    project = _host(tmp_path, "zzalpha")
    _command(project / "shop", "provision_thing")

    assert command_lint.main([str(project)]) == 0
    assert "CMD002" in capsys.readouterr().out
    assert command_lint.main([str(project), "--strict"]) == 1
    capsys.readouterr()
    assert command_lint.main([str(project), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["warnings"] == 1 and payload["errors"] == 0


# -- the real fleet, as far as this environment installs it -------------------


def test_installed_stapel_packages_share_no_command_name(tmp_path):
    project = tmp_path / "empty"
    project.mkdir()
    findings = command_lint.lint_project(project, search_roots=[tmp_path], fleet=True)
    assert findings == [], "\n".join(str(f) for f in findings)
