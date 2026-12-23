"""EXP001/EXP002 — a private client name must not reach a public tree.

Pinned after the 2026-08-22 sweep: ten public repos carried a client's name
in changelogs, docstrings, tests and one published schema.json, plus sixteen
commit messages that cannot be scrubbed without rewriting history. The
previous scrub (a legacy product name, 2026-07-09) had already rewritten
history once. A gate, not a reminder.
"""
import json
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from stapel_tools import exposure_lint
from stapel_tools.exposure_lint import (
    LIST_ENV,
    NO_LIST_ENV,
    PRIVATE,
    UNRECOGNISED,
    is_public_project,
    lint_project,
    lint_pushed,
    load_private_names,
    main,
    project_scope,
    stale_hook_note,
    tree_scope,
)


@pytest.fixture(autouse=True)
def _a_terminal(monkeypatch):
    """CI changes both the exit code and the output; tests that want it set it."""
    for name in ("CI", "GITHUB_ACTIONS", NO_LIST_ENV, "STAPEL_PRIVATE_NAMES_EXTRA_FILE"):
        monkeypatch.delenv(name, raising=False)


def _names_file(tmp_path, *names) -> Path:
    p = tmp_path / "private-names"
    p.write_text("# clients\n" + "\n".join(names) + "\n", encoding="utf-8")
    return p


def _lib(tmp_path, name="stapel-thing", body="x = 1\n") -> Path:
    root = tmp_path / name
    root.mkdir()
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    (root / "thing.py").write_text(body, encoding="utf-8")
    return root


class TestTheList:
    def test_missing_list_is_a_note_not_a_pass(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        notes = []
        assert lint_project(_lib(tmp_path, body="acme\n"), notes=notes) == []
        assert any("checked 0 private names" in n for n in notes)

    def test_empty_list_file_is_the_same_note_as_missing(self, tmp_path, monkeypatch):
        """A present-but-empty file must not silently 'pass' either."""
        empty = tmp_path / "private-names"
        empty.write_text("# nothing configured yet\n", encoding="utf-8")
        monkeypatch.setenv(LIST_ENV, str(empty))
        notes = []
        assert lint_project(_lib(tmp_path, body="acme\n"), notes=notes) == []
        assert any("checked 0 private names" in n for n in notes)

    def test_list_is_lowercased_commented_deduped(self, tmp_path):
        p = _names_file(tmp_path, "Acme", "acme  # again", "acme.example")
        assert load_private_names(p) == ["acme", "acme.example"]


class TestExp000EmptyGate:
    """A gate fed nothing must not report success — EXP000, the defect fixed
    2026-09-07: CI ran with $STAPEL_PRIVATE_NAMES unset, checked zero names,
    and every OSS repo went green having verified nothing."""

    def test_locally_empty_list_stays_exit_zero(self, tmp_path, monkeypatch):
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = _lib(tmp_path, body="acme\n")
        assert main([str(root)]) == 0

    def test_ci_true_with_empty_list_is_exp000_and_nonzero(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("CI", "true")
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = _lib(tmp_path, body="acme\n")
        assert main([str(root)]) == 1
        out = capsys.readouterr()
        assert "EXP000" in out.out
        assert "gate verified nothing" in out.out

    def test_github_actions_true_with_empty_list_is_exp000(self, tmp_path, monkeypatch):
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = _lib(tmp_path, body="acme\n")
        assert main([str(root)]) == 1

    def test_require_names_forces_it_outside_ci(self, tmp_path, monkeypatch):
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = _lib(tmp_path, body="acme\n")
        assert main([str(root), "--require-names"]) == 1

    def test_allow_empty_overrides_ci_default(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CI", "true")
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = _lib(tmp_path, body="acme\n")
        assert main([str(root), "--allow-empty"]) == 0

    def test_require_names_and_allow_empty_are_mutually_exclusive(self, tmp_path):
        with pytest.raises(SystemExit):
            main([str(tmp_path), "--require-names", "--allow-empty"])

    def test_a_real_list_is_unaffected_by_ci(self, tmp_path, monkeypatch):
        """EXP000 only fires on zero names — a configured gate stays itself."""
        monkeypatch.setenv("CI", "true")
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        assert main([str(_lib(tmp_path, name="stapel-clean"))]) == 0
        assert main([str(_lib(tmp_path, body="acme\n"))]) == 1


class TestScope:
    def test_stapel_distribution_is_public(self, tmp_path):
        assert is_public_project(_lib(tmp_path))

    def test_other_distribution_is_private(self, tmp_path):
        assert not is_public_project(_lib(tmp_path, name="acme-fleet"))

    def test_public_npm_package_and_monorepo(self, tmp_path):
        root = tmp_path / "mono"
        (root / "packages" / "x").mkdir(parents=True)
        (root / "packages" / "x" / "package.json").write_text(
            json.dumps({"name": "@stapel/x-react"}), encoding="utf-8"
        )
        assert is_public_project(root)
        (root / "packages" / "x" / "package.json").write_text(
            json.dumps({"name": "@stapel/x-react", "private": True}), encoding="utf-8"
        )
        assert not is_public_project(root)

    def test_private_project_is_not_applicable(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        notes = []
        root = _lib(tmp_path, name="acme-fleet", body="# acme lives here\n")
        assert lint_project(root, notes=notes) == []
        assert any("not applicable" in n for n in notes)


class TestExp001:
    def test_hit_in_tree_is_an_error(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _lib(tmp_path, body="# found on the Acme.example NATS deploy\n")
        found = lint_project(root)
        assert [f.rule for f in found] == ["EXP001"]
        assert found[0].path.endswith("thing.py") and found[0].line == 1

    def test_excepted_token_is_not_a_hit(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme", "!acme-widget")))
        root = _lib(tmp_path, body='OPTION = "acme-widget"  # a public dataset code\n')
        assert lint_project(root) == []

    def test_exception_covers_only_its_own_token(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme", "!acme-widget")))
        root = _lib(tmp_path, body='X = "acme-widget"\nY = "acme"\nZ = "acme-widgets"\n')
        found = lint_project(root)
        assert [f.line for f in found] == [2, 3]

    def test_generated_schema_is_not_skipped(self, tmp_path, monkeypatch):
        """docs/schema.json ships in the wheel — the hit that matters most."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _lib(tmp_path)
        (root / "docs").mkdir()
        (root / "docs" / "schema.json").write_text(
            '{"description": "per acme-storefront-design.md"}', encoding="utf-8"
        )
        assert [f.rule for f in lint_project(root)] == ["EXP001"]

    def test_node_modules_and_binaries_are_skipped(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _lib(tmp_path)
        (root / "node_modules" / "dep").mkdir(parents=True)
        (root / "node_modules" / "dep" / "index.js").write_text("acme", encoding="utf-8")
        (root / "logo.png").write_bytes(b"acme")
        assert lint_project(root) == []


class TestExp002:
    def _git(self, root, *args):
        return subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=True
        ).stdout

    def test_unpushed_commit_message_is_caught_only_with_commits(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _lib(tmp_path)
        self._git(root, "init", "-q")
        self._git(root, "-c", "user.email=t@t", "-c", "user.name=t",
                  "commit", "-q", "--allow-empty", "-m", "fix: found on the acme fleet")
        assert lint_project(root) == []
        found = lint_project(root, commits=True)
        assert [f.rule for f in found] == ["EXP002"]
        assert found[0].path.startswith("commit ")

    def test_cli_exit_codes(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _lib(tmp_path, body="acme\n")
        assert main([str(root)]) == 1
        assert main([str(_lib(tmp_path, name="stapel-clean"))]) == 0


# ---------------------------------------------------------------------------
# --pushed: scan the commits being pushed, never the working tree
# ---------------------------------------------------------------------------


def _git(root, *args) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=root, capture_output=True, text=True, check=True,
    ).stdout.strip()


def _repo(tmp_path, name="stapel-thing", body="x = 1\n") -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    (root / "thing.py").write_text(body, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    return root


class TestPushedMode:
    """A pre-push hook must judge what is being pushed. A shared worktree made
    the old `.` scan block a push on a PEER's uncommitted files."""

    def test_committed_hit_is_exp001(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path, body="# found on the Acme.example deploy\n")
        found = lint_pushed(root, _git(root, "rev-parse", "HEAD"))
        assert [f.rule for f in found] == ["EXP001"]
        assert found[0].path == "thing.py" and found[0].line == 1

    def test_untracked_file_is_invisible(self, tmp_path, monkeypatch):
        """THE regression: a peer's uncommitted file must not fail my push."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        (root / "peer_wip.py").write_text("# acme.example\n", encoding="utf-8")
        (root / "thing.py").write_text("# acme in my dirty tree\n", encoding="utf-8")
        assert lint_pushed(root, _git(root, "rev-parse", "HEAD")) == []
        # and the old working-tree mode would have flagged both
        assert len(lint_project(root)) == 2

    def test_committed_hit_survives_a_clean_working_tree(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path, body="# acme.example\n")
        sha = _git(root, "rev-parse", "HEAD")
        (root / "thing.py").write_text("x = 1\n", encoding="utf-8")
        assert lint_project(root) == []
        assert [f.rule for f in lint_pushed(root, sha)] == ["EXP001"]

    def test_scope_is_read_from_the_tree_not_from_disk(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path, name="acme-fleet", body="# acme.example\n")
        sha = _git(root, "rev-parse", "HEAD")
        # disk claims a public distribution; the pushed tree does not
        (root / "pyproject.toml").write_text(
            '[project]\nname = "stapel-thing"\n', encoding="utf-8"
        )
        notes = []
        assert lint_pushed(root, sha, notes=notes) == []
        assert any("not applicable" in n for n in notes)

    def test_binaries_and_vendor_dirs_are_skipped_in_the_tree(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        (root / "node_modules" / "dep").mkdir(parents=True)
        (root / "node_modules" / "dep" / "index.js").write_text("acme", encoding="utf-8")
        (root / "logo.png").write_bytes(b"acme")
        _git(root, "add", "-Af")
        _git(root, "commit", "-q", "-m", "vendor")
        assert lint_pushed(root, _git(root, "rev-parse", "HEAD")) == []

    def test_exp002_range_excludes_commits_behind_the_remote_sha(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        _git(root, "commit", "-q", "--allow-empty", "-m", "chore: acme is already out")
        base = _git(root, "rev-parse", "HEAD")
        _git(root, "commit", "-q", "--allow-empty", "-m", "fix: found on the acme fleet")
        head = _git(root, "rev-parse", "HEAD")

        found = lint_pushed(root, head, base)
        assert [f.rule for f in found] == ["EXP002"]
        assert found[0].path.startswith("commit ")
        assert lint_pushed(root, base, base) == []

    def test_exp002_without_remote_uses_the_unpushed_set(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        _git(root, "commit", "-q", "--allow-empty", "-m", "fix: the acme fleet")
        head = _git(root, "rev-parse", "HEAD")
        assert [f.rule for f in lint_pushed(root, head)] == ["EXP002"]
        # the zero sha of a brand-new branch means the same thing
        assert [f.rule for f in lint_pushed(root, head, "0" * 40)] == ["EXP002"]

    def test_cli(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path, body="# acme.example\n")
        head = _git(root, "rev-parse", "HEAD")
        assert main([str(root), "--pushed", head]) == 1
        assert "EXP001" in capsys.readouterr().out

        clean = _repo(tmp_path / "clean")
        assert main([str(clean), "--pushed", _git(clean, "rev-parse", "HEAD")]) == 0

    def test_cli_refuses_an_unreadable_sha(self, tmp_path, monkeypatch):
        """A gate that cannot read the commit must not report a pass."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        assert main([str(_repo(tmp_path)), "--pushed", "deadbeef"]) == 2

    def test_cli_rejects_remote_without_pushed(self, tmp_path):
        with pytest.raises(SystemExit):
            main([str(tmp_path), "--remote", "0" * 40])

    def test_unknown_remote_sha_falls_back_to_the_unpushed_set(self, tmp_path, monkeypatch):
        """A stale remote ref must not silently check nothing."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        _git(root, "commit", "-q", "--allow-empty", "-m", "fix: the acme fleet")
        head = _git(root, "rev-parse", "HEAD")
        assert [f.rule for f in lint_pushed(root, head, "b" * 40)] == ["EXP002"]


class TestTheHookScansWhatIsPushed:
    """A pre-push hook judges the commits being pushed, never the checkout.

    Two sessions sharing one worktree once had a peer's UNCOMMITTED scratch
    file fail the other's push, which is how a hook teaches people to reach
    for ``--no-verify``. The behaviour is pinned here from both ends: the
    committed name still fails, the untracked one is invisible.
    """

    def _hook(self, root: Path, body: str) -> Path:
        hooks = root / ".githooks"
        hooks.mkdir(exist_ok=True)
        hook = hooks / "pre-push"
        hook.write_text(body, encoding="utf-8")
        return hook

    def test_untracked_name_does_not_fail_the_push_but_a_committed_one_does(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        # a peer's work in progress, and my own dirty edit: neither is pushed
        (root / "peer_wip.py").write_text("# acme.example\n", encoding="utf-8")
        (root / "thing.py").write_text("# acme in my dirty tree\n", encoding="utf-8")
        head = _git(root, "rev-parse", "HEAD")
        assert lint_pushed(root, head) == [], "an untracked file blocked a push"

        # …and the same name, committed, still fails
        _git(root, "add", "thing.py")
        _git(root, "commit", "-q", "-m", "wip")
        assert [f.rule for f in lint_pushed(root, _git(root, "rev-parse", "HEAD"))] == [
            "EXP001"
        ]

    def test_a_worktree_hook_is_noted(self, tmp_path):
        root = _repo(tmp_path)
        self._hook(root, "#!/usr/bin/env bash\nstapel-exposure-lint . --commits\n")
        note = stale_hook_note(root)
        assert note is not None and "WORKING TREE" in note

    def test_a_pushed_hook_is_not_noted(self, tmp_path):
        root = _repo(tmp_path)
        self._hook(
            root,
            "#!/usr/bin/env bash\n"
            'command -v stapel-exposure-lint >/dev/null 2>&1 || exit 0\n'
            'stapel-exposure-lint --pushed "$local_sha" --remote "$remote_sha"\n',
        )
        assert stale_hook_note(root) is None

    def test_no_hook_is_not_noted(self, tmp_path):
        assert stale_hook_note(_repo(tmp_path)) is None

    def test_the_note_never_changes_the_exit_code(self, tmp_path, monkeypatch, capsys):
        """A note is a note: the stale hook must not fail anybody's push."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _repo(tmp_path)
        self._hook(root, "#!/usr/bin/env bash\nstapel-exposure-lint . --commits\n")
        assert main([str(root), "--pushed", _git(root, "rev-parse", "HEAD")]) == 0
        assert "WORKING TREE" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Gradle recognition, the unrecognised state, --strict (0.81.3)
# ---------------------------------------------------------------------------


def _gradle(tmp_path, name="stapel-kmp", kts=True, body="val x = 1\n") -> Path:
    root = tmp_path / name
    root.mkdir()
    settings = "settings.gradle.kts" if kts else "settings.gradle"
    quote = '"' if kts else "'"
    (root / settings).write_text(
        f"pluginManagement {{}}\nrootProject.name = {quote}{name}{quote}\n",
        encoding="utf-8",
    )
    (root / "Thing.kt").write_text(body, encoding="utf-8")
    return root


class TestGradleScope:
    """The public stapel-kmp repository is a Gradle build with no pyproject
    or package.json; before 0.81.3 the lint answered "not applicable" there
    and its hook had to plant a synthetic pyproject to get checked at all."""

    def test_stapel_gradle_build_is_public_kts_and_groovy(self, tmp_path):
        assert is_public_project(_gradle(tmp_path))
        assert is_public_project(_gradle(tmp_path, name="stapel-other", kts=False))

    def test_other_gradle_build_is_private_not_unrecognised(self, tmp_path):
        scope = project_scope(_gradle(tmp_path, name="acme-app"))
        assert scope.kind == PRIVATE and scope.source == "settings.gradle.kts"

    def test_hit_in_a_gradle_repo_is_exp001(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = _gradle(tmp_path, body='val host = "acme.example"\n')
        assert [f.rule for f in lint_project(root)] == ["EXP001"]

    def test_pushed_mode_reads_gradle_scope_from_the_tree(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = tmp_path / "repo"
        root.mkdir()
        _git(root, "init", "-q", "-b", "main")
        (root / "settings.gradle.kts").write_text(
            'rootProject.name = "stapel-kmp"\n', encoding="utf-8")
        (root / "Thing.kt").write_text("// acme\n", encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "seen at acme")
        sha = _git(root, "rev-parse", "HEAD")
        rules = sorted(f.rule for f in lint_pushed(root, sha))
        assert rules == ["EXP001", "EXP002"]
        assert tree_scope(root.resolve(), sha).source == "settings.gradle.kts"

    def test_visibility_file_declares_and_wins(self, tmp_path):
        root = tmp_path / "example"
        root.mkdir()
        assert project_scope(root).kind == UNRECOGNISED
        (root / ".stapel-visibility").write_text("public  # an example app\n", encoding="utf-8")
        assert is_public_project(root)
        lib = _lib(tmp_path)
        (lib / ".stapel-visibility").write_text("private\n", encoding="utf-8")
        assert not is_public_project(lib)

    def test_a_garbage_visibility_word_is_ignored(self, tmp_path):
        root = tmp_path / "x"
        root.mkdir()
        (root / ".stapel-visibility").write_text("maybe\n", encoding="utf-8")
        assert project_scope(root).kind == UNRECOGNISED


class TestStrict:
    def test_unrecognised_is_a_loud_note_and_exit_zero_without_strict(
        self, tmp_path, monkeypatch, capsys
    ):
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = tmp_path / "bare"
        root.mkdir()
        assert main([str(root)]) == 0
        err = capsys.readouterr().err
        assert "NOT RECOGNISED" in err
        assert "not applicable" not in err

    def test_strict_refuses_unrecognised_with_exp003(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = tmp_path / "bare"
        root.mkdir()
        assert main([str(root), "--strict"]) == 1
        assert "EXP003" in capsys.readouterr().out

    def test_strict_passes_a_private_project(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        assert main([str(_lib(tmp_path, name="acme-fleet", body="acme\n")), "--strict"]) == 0

    def test_strict_passes_a_clean_public_project(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        assert main([str(_gradle(tmp_path)), "--strict"]) == 0

    def test_strict_implies_require_names_outside_ci(self, tmp_path, monkeypatch, capsys):
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        assert main([str(_lib(tmp_path)), "--strict"]) == 1
        out = capsys.readouterr()
        assert "EXP000" in out.out
        assert "missing list" in out.out

    def test_strict_reports_both_an_empty_list_and_an_unrecognised_tree(
        self, tmp_path, monkeypatch, capsys
    ):
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = tmp_path / "bare"
        root.mkdir()
        assert main([str(root), "--strict"]) == 1
        out = capsys.readouterr().out
        assert "EXP000" in out and "EXP003" in out

    def test_strict_and_allow_empty_are_mutually_exclusive(self, tmp_path):
        with pytest.raises(SystemExit):
            main([str(tmp_path), "--strict", "--allow-empty"])

    def test_strict_in_pushed_mode(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "acme")))
        root = tmp_path / "repo"
        root.mkdir()
        _git(root, "init", "-q", "-b", "main")
        (root / "notes.txt").write_text("hi\n", encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "init")
        sha = _git(root, "rev-parse", "HEAD")
        assert main([str(root), "--pushed", sha]) == 0
        assert main([str(root), "--pushed", sha, "--strict"]) == 1


class TestTheEmptyBanner:
    """It once checked zero names on a new machine and nobody saw the
    one-line note. The banner names the path and why it yielded nothing."""

    @pytest.mark.parametrize("content,why", [
        (None, "does not exist"),
        ("# nothing yet\n", "holds no names"),
        ("!acme-widget\n", "only !exceptions"),
    ])
    def test_banner_names_the_reason(self, tmp_path, monkeypatch, content, why):
        path = tmp_path / "private-names"
        if content is not None:
            path.write_text(content, encoding="utf-8")
        monkeypatch.setenv(LIST_ENV, str(path))
        notes = []
        assert lint_project(_lib(tmp_path, body="acme\n"), notes=notes) == []
        banner = "\n".join(notes)
        assert ("outside contributors without the list: set "
                "STAPEL_EXPOSURE_LINT_NO_LIST=contributor") in banner
        assert "NOTHING VERIFIED" in banner
        assert why in banner
        assert str(path) in banner

    def test_exceptions_only_list_is_zero_names_for_exp000(self, tmp_path, monkeypatch):
        path = tmp_path / "private-names"
        path.write_text("!acme-widget\n", encoding="utf-8")
        monkeypatch.setenv(LIST_ENV, str(path))
        assert main([str(_lib(tmp_path)), "--strict"]) == 1


# ---------------------------------------------------------------------------
# 0.92.4: nothing private in the output
# ---------------------------------------------------------------------------


class TestTheOutputHoldsNoName:
    """The finding used to print the name it was hiding, into a public CI log."""

    def _leaky(self, tmp_path) -> Path:
        root = _repo(tmp_path, body="ok = 1\n# seen at Zyx-Corp, room 9\n")
        (root / "zyxcorp").mkdir()
        (root / "zyxcorp" / "vexo_plim.txt").write_text("plain\nzyxcorp\n", encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "fix: as\n\nseen at vexo plim")
        _git(root, "branch", "zyxcorp-hotfix")
        _git(root, "tag", "-a", "v1-vexoplim", "-m", "for zyxcorp")
        return root

    def _run(self, capsys, *argv) -> str:
        assert main([str(a) for a in argv]) == 1
        out = capsys.readouterr()
        return out.out + out.err

    @pytest.fixture
    def leaky(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp", "vexo plim")))
        return self._leaky(tmp_path)

    @pytest.mark.parametrize("mode", [
        ["--commits"], ["--pushed", "HEAD"], ["--pushed", "v1-vexoplim"],
        ["--commits", "--json"], ["--pushed", "HEAD", "--json"],
    ])
    @pytest.mark.parametrize("ci", [False, True])
    def test_no_mode_prints_it(self, leaky, monkeypatch, capsys, mode, ci):
        if ci:
            monkeypatch.setenv("CI", "true")
        text = self._run(capsys, leaky, *mode)
        assert not exposure_lint._matcher(("zyxcorp", "vexo plim")).hit(text)
        assert "room 9" not in text and "hotfix" not in text
        assert "EXP001" in text and "EXP002" in text

    def test_a_finding_locates_kind_and_entry(self, leaky):
        found = lint_pushed(leaky, _git(leaky, "rev-parse", "HEAD"))
        seen = {(f.rule, f.kind) for f in found}
        assert seen == {("EXP001", "file content"), ("EXP001", "file name"),
                        ("EXP002", "commit message"), ("EXP004", "branch or tag name")}
        assert ("thing.py", 2, exposure_lint.entry_hash("ZYXCORP")) in {
            (f.path, f.line, f.entry) for f in found}
        # the leaking path is a hash wherever it is a location, its content included
        assert {f.path for f in found if f.kind == "file name"} == {
            f.path for f in found if f.kind == "file content"} - {"thing.py"}

    def test_the_message_of_an_annotated_tag(self, leaky):
        found = lint_pushed(leaky, _git(leaky, "rev-parse", "v1-vexoplim"))
        assert "tag message" in {f.kind for f in found}

    def test_ci_gets_one_line_of_counts(self, leaky, monkeypatch, capsys):
        monkeypatch.setenv("CI", "1")
        assert main([str(leaky), "--pushed", "HEAD"]) == 1
        out = capsys.readouterr()
        assert out.err == "" and len(out.out.splitlines()) == 1
        assert "thing.py" not in out.out and "EXP001 2 in file content" in out.out
        assert exposure_lint.entry_hash("zyxcorp") not in out.out

    def test_ci_json_has_no_locations(self, leaky, monkeypatch, capsys):
        monkeypatch.setenv("CI", "true")
        assert main([str(leaky), "--json"]) == 1
        report = json.loads(capsys.readouterr().out)
        assert report["errors"] == 3 and {f["path"] for f in report["findings"]} == {"<withheld>"}
        assert not any(f["entry"] for f in report["findings"])

    def test_verify_in_ci_has_no_locations(self, leaky, monkeypatch):
        from stapel_tools.verify import run_exposure_lint
        assert "thing.py" in {f["path"] for f in run_exposure_lint(leaky).findings}
        monkeypatch.setenv("CI", "true")
        report = run_exposure_lint(leaky)
        assert report.errors == 3 and {f["path"] for f in report.findings} == {"<withheld>"}

    def test_local_detail_is_for_a_terminal_only(self, leaky, monkeypatch, capsys):
        text = self._run(capsys, leaky, "--local-detail")
        assert "seen at Zyx-Corp, room 9" in text and "entry 1 of the list" in text
        for name in ("CI", "GITHUB_ACTIONS"):
            with monkeypatch.context() as ci:
                ci.setenv(name, "1")
                with pytest.raises(SystemExit) as refused:
                    main([str(leaky), "--local-detail"])
                assert refused.value.code == 2

    def test_a_client_named_package_is_not_in_the_scope_note(self, tmp_path):
        package = tmp_path / "mono" / "packages" / "zyxcorp-web"
        package.mkdir(parents=True)
        (package / "package.json").write_text('{"name": "zyxcorp-web"}', encoding="utf-8")
        note = exposure_lint.scope_note(project_scope(tmp_path / "mono"))
        assert "not applicable" in note and "zyxcorp" not in note


class TestTheScanSurface:
    @pytest.fixture(autouse=True)
    def _list(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))

    def test_the_name_of_a_binary_file_is_checked(self, tmp_path):
        root = _lib(tmp_path)
        (root / "zyxcorp-logo.png").write_bytes(b"\x89PNG\0")
        assert [f.kind for f in lint_project(root)] == ["file name"]

    def test_committed_vendored_files_are_checked_by_name(self, tmp_path):
        root = _repo(tmp_path)
        (root / "dist").mkdir()
        (root / "dist" / "zyxcorp.js").write_text("x", encoding="utf-8")
        _git(root, "add", "-Af")
        _git(root, "commit", "-q", "-m", "dist")
        found = lint_pushed(root, _git(root, "rev-parse", "HEAD"))
        assert [f.kind for f in found] == ["file name"]

    @pytest.mark.parametrize(("raw", "hit"), [
        (b"\0\1 zyxcorp", False),                          # a NUL byte: binary
        ("zyxcorp".encode("utf-16"), True),                 # NULs, but a BOM
        ("caf\u00e9 zyxcorp".encode("latin-1"), True),       # not UTF-8, still text
        (b"x\n" * 4_000_000 + b"zyxcorp\n", True),          # 8 MB: no size limit
    ])
    def test_which_files_are_text(self, tmp_path, raw, hit):
        root = _lib(tmp_path)
        (root / "blob").write_bytes(raw)
        assert bool(lint_project(root)) is hit

    def test_lock_files_are_text(self, tmp_path):
        root = _lib(tmp_path)
        (root / "uv.lock").write_text('url = "https://pypi.zyxcorp.example"\n', encoding="utf-8")
        assert [f.path for f in lint_project(root)] == ["uv.lock"]

    def test_skipped_files_are_counted(self, tmp_path, capsys):
        root = _lib(tmp_path)
        (root / "logo.png").write_bytes(b"\x89PNG")
        assert main([str(root)]) == 0
        assert "OK — 0 exposures [2 files, 1 binary files skipped]" in capsys.readouterr().err

    def test_ref_names_only_for_a_new_ref_or_as_named(self, tmp_path):
        root = _repo(tmp_path)
        _git(root, "tag", "zyxcorp-1")
        head = _git(root, "rev-parse", "HEAD")
        assert [f.rule for f in lint_pushed(root, head)] == ["EXP004"]
        assert [f.rule for f in lint_pushed(root, head, "0" * 40)] == ["EXP004"]
        assert lint_pushed(root, head, head) == []
        assert lint_pushed(root, head, refs=["refs/heads/main"]) == []
        assert [f.rule for f in lint_pushed(root, head, head, refs=["refs/heads/zyx-corp"])] == [
            "EXP004"]

    def test_an_unreadable_tree_is_not_a_pass(self, tmp_path, monkeypatch, capsys):
        root = _repo(tmp_path)
        real = exposure_lint._git
        monkeypatch.setattr(exposure_lint, "_git", lambda project, args, **kw: (
            None if args[0] == "cat-file" and "--batch" in args else real(project, args, **kw)))
        assert main([str(root), "--pushed", "HEAD"]) == 2
        assert "nothing was verified" in capsys.readouterr().err


#: Every command line found in the hooks, workflows and scripts of the workspace.
#: %s stands for the pushed commit; the working directory is the repository.
HOOK_FORMS = [
    '--strict --pushed "%s"',
    '--strict --pushed "%s" --remote "BASE"',
    '--pushed "%s"',
    '--pushed "%s" --remote "BASE"',
    '"$(git rev-parse --show-toplevel)" --strict --pushed "%s" --remote "ZERO"',
    "--require-names --pushed %s --remote BASE .",
    ". --commits",
    ". --require-names",
    '--strict "$PWD"',
]


class TestTheHooksNeedNoChange:
    def _call(self, root: Path, form: str, head: str, base: str) -> subprocess.CompletedProcess:
        line = form.replace("%s", head).replace("BASE", base).replace("ZERO", "0" * 40)
        repo = Path(exposure_lint.__file__).parents[1]
        return subprocess.run(
            ["bash", "-eo", "pipefail", "-c",
             f'"{sys.executable}" -m stapel_tools.exposure_lint {line}'],
            cwd=root, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(repo)},
        )

    @pytest.mark.parametrize("form", HOOK_FORMS)
    def test_clean_leaking_and_without_a_list(self, tmp_path, monkeypatch, form):
        root = _repo(tmp_path)
        base = _git(root, "rev-parse", "HEAD")
        _git(root, "commit", "-q", "--allow-empty", "-m", "next")
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        clean = self._call(root, form, "HEAD", base)
        assert clean.returncode == 0, clean.stderr

        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        blind = self._call(root, form, "HEAD", base)
        assert blind.returncode == 1 and "EXP000" in blind.stdout
        assert "NOTHING VERIFIED" in blind.stderr

        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        (root / "thing.py").write_text("# ZYX CORP\n", encoding="utf-8")
        _git(root, "commit", "-qam", "wip")
        assert self._call(root, form, "HEAD", base).returncode == 1

    def test_the_probe_for_strict(self, tmp_path):
        """Hooks ask `--help | grep -q -- '--strict'` under pipefail: the text
        must fit a pipe's buffer, or python dies of EPIPE and the hook refuses."""
        done = self._call(tmp_path, "--help | grep -q -- '--strict'", "", "")
        assert done.returncode == 0
        assert len(self._call(tmp_path, "--help", "", "").stdout) < 8192


class TestWithoutTheList:
    """Hook mode fails; one opt-out, which our own clones cannot use."""

    @pytest.fixture
    def root(self, tmp_path, monkeypatch):
        monkeypatch.delenv(LIST_ENV, raising=False)
        monkeypatch.setattr(exposure_lint, "DEFAULT_LIST", tmp_path / "home" / "private-names")
        return _repo(tmp_path)

    @pytest.mark.parametrize("mode", [["--pushed", "HEAD"], ["--pushed", "HEAD", "--strict"],
                                      ["--commits"], ["--pushed", "HEAD", "--allow-empty"]])
    def test_fails(self, root, capsys, mode):
        assert main([str(root), *mode]) == 1
        assert "EXP000" in capsys.readouterr().out

    def test_the_opt_out(self, root, monkeypatch, capsys):
        monkeypatch.setenv(NO_LIST_ENV, "contributor")
        assert main([str(root), "--strict", "--pushed", "HEAD"]) == 0
        err = capsys.readouterr().err
        assert "NOTHING VERIFIED" in err and "NOT CHECKED" in err

    def test_the_opt_out_wants_its_word(self, root, monkeypatch):
        monkeypatch.setenv(NO_LIST_ENV, "1")
        assert main([str(root), "--pushed", "HEAD"]) == 1

    def test_the_opt_out_is_ignored_where_it_could_let_a_name_through(
        self, root, tmp_path, monkeypatch
    ):
        monkeypatch.setenv(NO_LIST_ENV, "contributor")
        push = [str(root), "--strict", "--pushed", "HEAD"]
        assert main([*push, "--require-names"]) == 1
        with monkeypatch.context() as ci:
            ci.setenv("CI", "true")
            assert main(push) == 1
        with monkeypatch.context() as named:
            named.setenv(LIST_ENV, str(tmp_path / "absent"))
            assert main(push) == 1
        for url, code in (("git@github.com:usestapel/stapel-thing.git", 1),
                          ("https://github.com/usestapel/stapel-thing", 1),
                          ("git@github.com:someone/stapel-thing.git", 0)):
            _git(root, "config", "remote.origin.url", url)
            assert main(push) == code
        _git(root, "remote", "remove", "origin")
        assert main(push) == 0
        exposure_lint.DEFAULT_LIST.parent.mkdir()
        exposure_lint.DEFAULT_LIST.write_text("# empty\n", encoding="utf-8")
        assert main(push) == 1
        exposure_lint.DEFAULT_LIST.write_text("zyxcorp\n", encoding="utf-8")
        assert main(push) == 0
        _git(root, "commit", "-q", "--allow-empty", "-m", "at zyxcorp")
        assert main(push) == 1

    @pytest.mark.parametrize("url", ["git@github.com:usestapel/stapel-thing.git",
                                     "https://github.com/UseStapel/stapel-thing"])
    def test_the_opt_out_asks_every_remote(self, root, monkeypatch, url):
        """An organisation remote counts under any name, and by its PUSH url."""
        monkeypatch.setenv(NO_LIST_ENV, "contributor")
        push = [str(root), "--pushed", "HEAD"]
        _git(root, "remote", "add", "gh", url)
        assert main(push) == 1, "no origin, the organisation under another name"
        _git(root, "remote", "add", "origin", "git@github.com:someone/stapel-thing.git")
        assert main(push) == 1, "origin is a fork, a second remote is not"
        _git(root, "remote", "set-url", "--push", "gh", "no-push")
        assert main(push) == 0
        _git(root, "remote", "set-url", "--push", "origin", url)
        assert main(push) == 1, "fetches from the fork, pushes to the organisation"

    @pytest.mark.parametrize("fails", ["remote", "get-url"])
    def test_the_opt_out_is_refused_when_git_cannot_name_the_remotes(
        self, root, monkeypatch, fails
    ):
        monkeypatch.setenv(NO_LIST_ENV, "contributor")
        _git(root, "remote", "add", "origin", "git@github.com:someone/x.git")
        _no_git(monkeypatch, lambda args: args[-1] == fails or fails in args[1:2])
        assert main([str(root), "--pushed", "HEAD"]) == 1

    def test_the_opt_out_is_ignored_while_a_list_of_variants_is_set(
        self, root, tmp_path, monkeypatch
    ):
        monkeypatch.setenv(NO_LIST_ENV, "contributor")
        variants = tmp_path / "variants"
        variants.write_text("zyxcorp\n", encoding="utf-8")
        monkeypatch.setenv("STAPEL_PRIVATE_NAMES_EXTRA_FILE", str(variants))
        assert main([str(root), "--pushed", "HEAD"]) == 1

    @pytest.mark.parametrize("mode", [["--pushed", "HEAD"], ["--commits"]])
    def test_a_private_project_is_not_blocked(self, root, monkeypatch, capsys, mode):
        """The names belong there; a machine without the list can still commit."""
        (root / ".stapel-visibility").write_text("private\n", encoding="utf-8")
        _git(root, "add", ".stapel-visibility")
        _git(root, "commit", "-q", "-m", "private")
        assert main([str(root), *mode]) == 0
        assert "NOTHING VERIFIED" in capsys.readouterr().err
        # as before, an explicit demand and CI still fail
        assert main([str(root), *mode, "--strict"]) == 1
        assert main([str(root), *mode, "--require-names"]) == 1
        monkeypatch.setenv("CI", "true")
        assert main([str(root), *mode]) == 1
        assert main([str(root), *mode, "--allow-empty"]) == 0

    def test_an_unrecognised_project_is_blocked(self, root):
        _git(root, "rm", "-q", "pyproject.toml")
        _git(root, "commit", "-q", "-m", "bare")
        assert main([str(root), "--pushed", "HEAD"]) == 1

    def test_ci_output_has_no_path_of_the_list(self, root, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("CI", "true")
        for mode in ([], ["--json"], ["--pushed", "HEAD"]):
            assert main([str(root), *mode]) == 1
            out = capsys.readouterr()
            assert "EXP000" in out.out and str(tmp_path) not in out.out + out.err
        assert main([str(root), "--json"]) == 1
        assert json.loads(capsys.readouterr().out)["notes"] == []

    def test_an_unusable_list_of_variants_always_fails(self, root, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        extra = tmp_path / "variants"
        monkeypatch.setenv("STAPEL_PRIVATE_NAMES_EXTRA_FILE", str(extra))
        assert main([str(root), "--allow-empty"]) == 1
        assert "variants" in capsys.readouterr().err
        extra.write_text("зикскорп\n", encoding="utf-8")
        assert main([str(root)]) == 0
        (root / "thing.py").write_text("# Зикскорп\n", encoding="utf-8")
        assert main([str(root)]) == 1

    def test_an_entry_that_cannot_match_is_a_failure(self, root, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp", "---")))
        assert main([str(root)]) == 1
        assert "can never match" in capsys.readouterr().out


class TestSelftest:
    """A green run proves nothing about an incomplete list; this does."""

    FIXTURES = Path(__file__).parent / "fixtures" / "exposure_selftest"

    def test_the_shipped_example(self, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(self.FIXTURES / "private-names"))
        assert main(["--selftest", str(self.FIXTURES / "fixtures.txt")]) == 0
        assert "2 fixture(s), 0 failure(s)" in capsys.readouterr().out

    def test_an_incomplete_list_fails(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        assert main(["--selftest", str(self.FIXTURES / "fixtures.txt")]) == 1
        out = capsys.readouterr().out
        assert "line 3: NOT FLAGGED" in out and "second" not in out

    @pytest.mark.parametrize("content", ["# nothing\n", "no-such-file.txt\n", "stapel-gone@1.0.0\n",
                                         "broken.zip\n"])
    def test_what_was_not_checked_fails(self, tmp_path, monkeypatch, content):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        (tmp_path / "broken.zip").write_bytes(b"not an archive")
        (tmp_path / "f").write_text(content, encoding="utf-8")
        assert main([str(tmp_path), "--selftest", str(tmp_path / "f")]) == 1

    def _archive(self, tmp_path, monkeypatch, patch) -> Path:
        """A zip whose only member is named after a list entry, then damaged."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        archive = tmp_path / "a.zip"
        with zipfile.ZipFile(archive, "w") as out:
            out.writestr("zyxcorp.txt", "zyxcorp")
        raw = bytearray(archive.read_bytes())
        for signature, offset in ((b"PK\3\4", 6), (b"PK\1\2", 8)):
            patch(raw, raw.index(signature) + offset)
        archive.write_bytes(raw)
        (tmp_path / "f").write_text("a.zip\n", encoding="utf-8")
        return tmp_path / "f"

    @pytest.mark.parametrize("ci", [False, True])
    @pytest.mark.parametrize(("field", "value"), [(0, 1), (2, 99)])
    def test_a_member_that_cannot_be_read_is_not_named(
        self, tmp_path, monkeypatch, capsys, field, value, ci
    ):
        """Encrypted (flag bit 0) and an unknown compression method (99)."""
        def patch(raw, at):
            raw[at + field] = value

        fixtures = self._archive(tmp_path, monkeypatch, patch)
        if ci:
            monkeypatch.setenv("CI", "true")
        assert main([str(tmp_path), "--selftest", str(fixtures)]) == 1
        out = capsys.readouterr()
        assert "zyxcorp" not in out.out + out.err
        assert ("line 1: NOT CHECKED, cannot be read" in out.out) is not ci

    def test_ci_gets_no_failure_lines(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        monkeypatch.setenv("CI", "true")
        assert main(["--selftest", str(self.FIXTURES / "fixtures.txt")]) == 1
        out = capsys.readouterr()
        assert len(out.out.splitlines()) == 1 and "line 3" not in out.out + out.err
        assert "2 fixture(s), 1 failure(s)" in out.out

    def test_no_list_or_no_file_fails(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        assert main(["--selftest", str(self.FIXTURES / "fixtures.txt")]) == 1
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        assert main(["--selftest", str(tmp_path / "absent")]) == 1

    def test_releases_and_archives(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        lib = _repo(tmp_path / "a", body="# zyxcorp\n").rename(tmp_path / "stapel-thing")
        _git(lib, "tag", "v1.2.3")
        (lib / "thing.py").write_text("x = 1\n", encoding="utf-8")
        _git(lib, "commit", "-qam", "clean")
        _git(lib, "tag", "v1.2.4")
        react = _repo(tmp_path / "b").rename(tmp_path / "stapel-react")
        for name, body in (("one-react", "zyxcorp"), ("two-react", "clean")):
            (react / "packages" / name).mkdir(parents=True)
            (react / "packages" / name / "package.json").write_text(
                json.dumps({"name": f"@stapel/{name}"}), encoding="utf-8")
            (react / "packages" / name / "index.ts").write_text(body, encoding="utf-8")
        _git(react, "add", "-A")
        _git(react, "commit", "-q", "-m", "packages")
        for name in ("one-react", "two-react"):
            _git(react, "tag", f"@stapel/{name}@0.1.0")
        with zipfile.ZipFile(tmp_path / "thing.whl", "w") as wheel:
            wheel.writestr("thing.py", "# zyxcorp")
        with tarfile.open(tmp_path / "thing.tar.gz", "w:gz") as sdist:
            sdist.add(tmp_path / "private-names", "thing/notes.txt")
        (tmp_path / "f").write_text(
            "stapel-thing@1.2.3\nstapel-thing==1.2.4\n@stapel/one-react@0.1.0\n"
            "@stapel/two-react@0.1.0\nthing.whl\nthing.tar.gz\nstapel-thing\n", encoding="utf-8")
        monkeypatch.setenv("SIBLING_ROOT", str(tmp_path))
        assert main(["--selftest", str(tmp_path / "f")]) == 1
        out = capsys.readouterr().out
        assert [line.split(":")[0] for line in out.splitlines()[:-1]] == [
            "fixture on line 2", "fixture on line 4", "fixture on line 7"]


# ---------------------------------------------------------------------------
# 0.92.4: what was not read is not a pass
# ---------------------------------------------------------------------------


def _no_git(monkeypatch, fails) -> None:
    """git gives no answer to the calls whose arguments *fails* picks."""
    real = exposure_lint._git
    monkeypatch.setattr(exposure_lint, "_git", lambda project, args, **kw: (
        None if fails(args) else real(project, args, **kw)))


class TestWhatCannotBeRead:
    @pytest.fixture(autouse=True)
    def _list(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))

    @pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0,
                        reason="root reads everything")
    @pytest.mark.parametrize("what", ["file", "directory"])
    @pytest.mark.parametrize(("argv", "ci", "code"), [
        ([], False, 0), (["--strict"], False, 2), (["--require-names"], False, 2),
        (["--commits"], False, 2), ([], True, 2), (["--require-names"], True, 2),
        (["--strict", "--json"], False, 2),
    ])
    def test_no_permission(self, tmp_path, monkeypatch, capsys, what, argv, ci, code):
        root = _repo(tmp_path)
        (root / "sub").mkdir()
        (root / "sub" / "a.txt").write_text("zyxcorp\n", encoding="utf-8")
        closed = root / "sub" if what == "directory" else root / "sub" / "a.txt"
        if ci:
            monkeypatch.setenv("CI", "1")
        closed.chmod(0)
        try:
            assert main([str(root), *argv]) == code
        finally:
            closed.chmod(0o700)
        out = capsys.readouterr()
        if "--json" in argv:
            report = json.loads(out.out)
            assert report["ok"] is False and report["counts"]["unreadable"] == 1
        else:
            assert "1 files or directories UNREADABLE" in out.out + out.err
            assert ("FAIL" in out.out + out.err) is bool(code)

    @pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0,
                        reason="root reads everything")
    def test_an_unreadable_manifest_does_not_make_a_project_private(self, tmp_path):
        root = _repo(tmp_path, body="zyxcorp\n")
        (root / "package.json").write_text('{"name": "x"}', encoding="utf-8")
        (root / "pyproject.toml").chmod(0)
        try:
            assert main([str(root), "--strict"]) == 2
        finally:
            (root / "pyproject.toml").chmod(0o600)

    def test_a_manifest_that_is_not_utf8_still_decides(self, tmp_path):
        root = _repo(tmp_path, body="zyxcorp\n")
        with open(root / "pyproject.toml", "ab") as manifest:
            manifest.write(b"# caf\xe9\n")
        _git(root, "commit", "-qam", "latin-1")
        assert main([str(root)]) == 1
        assert main([str(root), "--pushed", "HEAD"]) == 1

    def test_symbolic_links_are_read_not_followed(self, tmp_path):
        root = _lib(tmp_path)
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "notes.txt").write_text("zyxcorp\n", encoding="utf-8")
        (root / "a-dir").symlink_to(outside)
        (root / "a-file").symlink_to(outside / "notes.txt")
        (root / "broken").symlink_to("nowhere")
        assert main([str(root), "--strict"]) == 0
        (root / "target").symlink_to("/srv/zyxcorp/x")
        (root / "zyxcorp-dir").symlink_to(outside)
        assert sorted((f.path[:10], f.kind) for f in lint_project(root)) == [
            ("<file name", "file name"), ("target", "file content")]

    @pytest.mark.parametrize(("argv", "fails"), [
        (["--pushed", "HEAD"], lambda a: a[0] == "ls-tree"),
        (["--pushed", "HEAD"], lambda a: a[:2] == ["cat-file", "--batch"]),
        (["--pushed", "HEAD"], lambda a: a[:2] == ["cat-file", "blob"]),
        (["--pushed", "HEAD"], lambda a: a[0] == "log"),
        (["--pushed", "HEAD", "--remote", "b" * 40], lambda a: a[0] == "log"),
        (["--pushed", "HEAD"], lambda a: a[0] == "for-each-ref"),
        (["--pushed", "HEAD"], lambda a: a[:2] == ["cat-file", "-t"]),
        (["--commits"], lambda a: a[0] == "log"),
    ])
    def test_a_git_that_does_not_answer(self, tmp_path, monkeypatch, capsys, argv, fails):
        root = _repo(tmp_path)
        assert main([str(root), *argv]) == 0
        _no_git(monkeypatch, fails)
        assert main([str(root), *argv]) == 2
        assert "nothing was verified" in capsys.readouterr().err

    def test_a_missing_blob(self, tmp_path, capsys):
        """The object is gone: `cat-file --batch` answers "<id> missing", exit 0."""
        root = _repo(tmp_path)
        oid = _git(root, "rev-parse", "HEAD:thing.py")
        (root / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
        assert main([str(root), "--pushed", "HEAD"]) == 2
        assert "a pushed file cannot be read" in capsys.readouterr().err

    def test_commits_without_a_working_git(self, tmp_path, monkeypatch):
        root = _repo(tmp_path)
        argv = [str(root), "--commits"]
        assert main(argv) == 0
        with monkeypatch.context() as refused:
            refused.setenv("GIT_TEST_ASSUME_DIFFERENT_OWNER", "1")
            refused.setenv("GIT_CONFIG_GLOBAL", os.devnull)
            refused.setenv("GIT_CONFIG_NOSYSTEM", "1")
            assert main(argv) == 2
        with monkeypatch.context() as absent:
            absent.setenv("PATH", str(tmp_path))
            assert main(argv) == 2
        (root / ".git" / "refs" / "heads" / "main").write_text("garbage\n", encoding="utf-8")
        assert main(argv) == 2

    def test_commits_before_the_first_commit_and_outside_git(self, tmp_path):
        root = _lib(tmp_path)
        assert main([str(root), "--commits"]) == 2  # there is no repository to ask
        _git(root, "init", "-q")
        assert main([str(root), "--commits"]) == 0

    def test_an_empty_sha_is_a_usage_error(self, tmp_path):
        for sha in ("", " "):
            with pytest.raises(SystemExit) as refused:
                main([str(_repo(tmp_path / f"r{len(sha)}")), "--pushed", sha])
            assert refused.value.code == 2

    def test_a_replaced_object_is_not_what_is_pushed(self, tmp_path):
        root = _repo(tmp_path, body="zyxcorp\n")
        bad = _git(root, "rev-parse", "HEAD")
        (root / "thing.py").write_text("x = 1\n", encoding="utf-8")
        _git(root, "commit", "-q", "-a", "--amend", "-m", "clean")
        _git(root, "replace", bad, "HEAD")
        assert main([str(root), "--pushed", bad]) == 1

    @pytest.mark.parametrize("argv", [["--commits"], ["--pushed", "HEAD"]])
    def test_a_separator_byte_in_a_message_hides_nothing(self, tmp_path, argv):
        root = _repo(tmp_path)
        _git(root, "commit", "-q", "--allow-empty", "-m", "ok\n\x1eseen at zyxcorp")
        _git(root, "commit", "-q", "--allow-empty", "-m", "next")
        assert main([str(root), *argv]) == 1

    @pytest.mark.parametrize("ci", [False, True])
    def test_an_unexpected_error_shows_its_type_only(self, tmp_path, monkeypatch, capsys, ci):
        def broken(self, text):
            raise ValueError("while reading zyxcorp")

        monkeypatch.setattr(exposure_lint.Names, "find", broken)
        if ci:
            monkeypatch.setenv("CI", "true")
        assert main([str(_lib(tmp_path))]) == 2
        out = capsys.readouterr()
        assert "zyxcorp" not in out.out + out.err
        assert "internal error (ValueError)" in out.err and "Traceback" not in out.err

    def test_a_selftest_fixture_read_in_part_is_a_failure(self, tmp_path, monkeypatch, capsys):
        root = _lib(tmp_path, body="zyxcorp\n")
        (tmp_path / "f").write_text("stapel-thing\n", encoding="utf-8")
        assert main([str(root), "--selftest", str(tmp_path / "f")]) == 0
        real = Path.read_bytes

        def read(path):
            if path.name == "pyproject.toml":
                raise PermissionError
            return real(path)

        monkeypatch.setattr(Path, "read_bytes", read)
        assert main([str(root), "--selftest", str(tmp_path / "f")]) == 1
        assert "line 1: NOT CHECKED, part of it" in capsys.readouterr().out

    def test_verify_says_so(self, tmp_path, monkeypatch):
        from stapel_tools.verify import run_exposure_lint
        root = _lib(tmp_path)
        real = Path.read_bytes

        def denied(name):
            def read(path):
                if path.name == name:
                    raise PermissionError
                return real(path)
            return read

        monkeypatch.setattr(Path, "read_bytes", denied("thing.py"))
        report = run_exposure_lint(root)
        assert report.errors == 0 and any("NOT CHECKED" in n for n in report.notes)
        monkeypatch.setattr(Path, "read_bytes", denied("pyproject.toml"))
        assert run_exposure_lint(root).errors == 1

    def test_a_ref_to_a_lost_commit_is_not_an_empty_repository(self, tmp_path):
        """Packed, so that no file of the ref's name is there to give it away."""
        root = _repo(tmp_path)
        sha = _git(root, "rev-parse", "HEAD")
        _git(root, "pack-refs", "--all")
        assert not (root / ".git" / "refs" / "heads" / "main").exists()
        (root / ".git" / "objects" / sha[:2] / sha[2:]).unlink()
        assert main([str(root), "--commits"]) == 2

    @pytest.mark.parametrize("out", [b"not-a-sha\0body\0\n", b"a" * 40 + b"\0body\0\nrest"])
    def test_a_log_that_makes_no_sense(self, out):
        with pytest.raises(exposure_lint.ScanError):
            exposure_lint._parse_log(out)
        assert exposure_lint._parse_log(b"a" * 40 + b"\0body\0\n") == [("a" * 40, "body")]

    def test_the_name_of_an_unreadable_file_is_checked(self, tmp_path, monkeypatch):
        root = _lib(tmp_path)
        (root / "zyxcorp.txt").write_text("x", encoding="utf-8")
        real = Path.read_bytes

        def read(path):
            if path.name == "zyxcorp.txt":
                raise PermissionError
            return real(path)

        monkeypatch.setattr(Path, "read_bytes", read)
        assert [f.kind for f in lint_project(root)] == ["file name"]

    @pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes")
    def test_a_pipe_is_not_opened(self, tmp_path):
        root = _lib(tmp_path)
        os.mkfifo(root / "zyxcorp-pipe")
        os.mkfifo(root / "pipe")
        repo = Path(exposure_lint.__file__).parents[1]

        def lint():
            return subprocess.run(
                [sys.executable, "-m", "stapel_tools.exposure_lint", str(root), "--strict"],
                capture_output=True, text=True, timeout=30,
                env={**os.environ, "PYTHONPATH": str(repo)})

        done = lint()
        assert done.returncode == 1 and "EXP001 1 in file name" in done.stderr
        (root / "zyxcorp-pipe").unlink()
        done = lint()
        assert done.returncode == 0 and "1 pipes, sockets or devices skipped" in done.stderr
        (root / "pyproject.toml").unlink()
        os.mkfifo(root / "pyproject.toml")
        assert lint().returncode == 2

    def test_a_hook_that_is_not_utf8(self, tmp_path):
        root = _repo(tmp_path)
        (root / ".githooks").mkdir()
        (root / ".githooks" / "pre-push").write_bytes(b"# caf\xe9\nstapel-exposure-lint .\n")
        assert "WORKING TREE" in stale_hook_note(root)
        assert main([str(root)]) == 0

    @pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0,
                        reason="root reads everything")
    @pytest.mark.parametrize("closed", ["packages", "packages/zyxcorp-web"])
    @pytest.mark.parametrize("ci", [False, True])
    def test_an_unreadable_package_directory(self, tmp_path, monkeypatch, capsys, closed, ci):
        """Python 3.14's `is_file()` says False there, 3.12's raises with the path."""
        from stapel_tools.verify import run_exposure_lint
        root = tmp_path / "mono"
        package = root / "packages" / "zyxcorp-web"
        package.mkdir(parents=True)
        (package / "package.json").write_text('{"name": "@stapel/x"}', encoding="utf-8")
        (root / "package.json").write_text('{"name": "root", "private": true}', encoding="utf-8")
        if ci:
            monkeypatch.setenv("CI", "true")
        (root / closed).chmod(0)
        try:
            assert main([str(root), "--strict"]) == 2
            report = run_exposure_lint(root)
        finally:
            (root / closed).chmod(0o700)
        out = capsys.readouterr()
        assert report.errors == 1
        assert "zyxcorp" not in out.out + out.err + str(report.findings) + str(report.notes)

    def test_verify_shows_no_text_of_an_unexpected_error(self, tmp_path, monkeypatch):
        from stapel_tools.verify import run_exposure_lint

        def broken(*args, **kwargs):
            raise PermissionError(13, "denied", "/srv/zyxcorp")

        monkeypatch.setattr(exposure_lint, "lint_project", broken)
        report = run_exposure_lint(_lib(tmp_path))
        assert report.errors == 1 and "zyxcorp" not in str(report.findings)
        assert "PermissionError" in str(report.findings)


#: Files that make a public library read as private, or as nothing at all.
MISLEADING = {
    "an earlier table": {"pyproject.toml": b'[tool.x]\nname = "x"\n[project]\nname = "stapel-x"\n'},
    "a quoted key": {"pyproject.toml": b'[project]\n"name" = "stapel-x"\n'},
    "a triple-quoted value": {"pyproject.toml": b'[project]\nname = """stapel-x"""\n'},
    "another spelling": {"pyproject.toml": b'[project]\nname = "Stapel_x"\n'},
    "a dynamic name": {"pyproject.toml": b'[project]\ndynamic = ["name"]\n'},
    "broken TOML": {"pyproject.toml": b"[project\n"},
    "UTF-16": {"pyproject.toml": '[project]\nname = "stapel-x"\n'.encode("utf-16")},
    "JSON with a BOM": {"package.json": b'\xef\xbb\xbf{"name": "@stapel/x"}'},
    "a trailing comma": {"package.json": b'{"name": "@stapel/x",}'},
    "private npm root": {"package.json": b'{"name": "@stapel/x", "private": true}'},
    "nested packages": {"package.json": b"{}", "libs/a/package.json": b'{"name": "@stapel/x"}'},
    "declared private": {"pyproject.toml": b'[project]\nname = "stapel-x"\n',
                         ".stapel-visibility": b"private\n"},
    "no manifest": {"README": b"x\n"},
}


class TestTheRemoteDecides:
    """A repository of the organisation is public whatever its files say."""

    GATES = [["--pushed", "HEAD"], ["--commits"], ["--strict"], ["--require-names"],
             ["--strict", "--pushed", "HEAD"], []]

    def _of_the_org(self, tmp_path, files, remote="git@github.com:usestapel/x.git") -> Path:
        root = tmp_path / "x"
        root.mkdir()
        for name, raw in {**files, "notes.txt": b"at zyxcorp\n"}.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(raw)
        _git(root, "init", "-q", "-b", "main")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "init")
        if remote:
            _git(root, "remote", "add", "upstream", remote)
        return root

    @pytest.mark.parametrize("shape", MISLEADING)
    def test_with_a_list_it_is_scanned(self, tmp_path, monkeypatch, capsys, shape):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        root = self._of_the_org(tmp_path, MISLEADING[shape])
        for mode in self.GATES:
            assert main([str(root), *mode]) == 1, mode
            assert "EXP001" in capsys.readouterr().out
        _git(root, "remote", "remove", "upstream")
        assert main([str(root), "--pushed", "HEAD"]) == 0, "the shape no longer misleads"

    @pytest.mark.parametrize("shape", MISLEADING)
    def test_without_a_list_it_is_refused(self, tmp_path, monkeypatch, capsys, shape):
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        root = self._of_the_org(tmp_path, MISLEADING[shape])
        for mode in (["--pushed", "HEAD"], ["--commits"]):
            assert main([str(root), *mode]) == 1
            assert "EXP000" in capsys.readouterr().out

    def test_a_fork_or_a_client_is_judged_by_its_files(self, tmp_path, monkeypatch):
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        root = self._of_the_org(tmp_path, MISLEADING["declared private"],
                                "git@example.com:zyxcorp/x.git")
        for mode in self.GATES:
            assert main([str(root), *mode]) == 0
        assert project_scope(root).kind == PRIVATE

    @pytest.mark.parametrize("listed", [False, True])
    def test_no_leniency_when_git_cannot_name_the_remotes(self, tmp_path, monkeypatch, listed):
        monkeypatch.setenv(LIST_ENV, str(
            _names_file(tmp_path, "zyxcorp") if listed else tmp_path / "absent"))
        root = self._of_the_org(tmp_path, MISLEADING["declared private"])
        _no_git(monkeypatch, lambda args: args[0] == "remote")
        for mode in self.GATES[:-1]:
            assert main([str(root), *mode]) == 2, mode
        assert main([str(root)]) == 0

    def test_verify_scans_it_too(self, tmp_path, monkeypatch):
        from stapel_tools.verify import run_exposure_lint
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        root = self._of_the_org(tmp_path, MISLEADING["declared private"])
        assert run_exposure_lint(root).errors == 1

    def test_a_remote_that_only_fetches_counts_for_the_scope(self, tmp_path, monkeypatch):
        """... and not for the contributor opt-out: `no-push` keeps working there."""
        root = self._of_the_org(tmp_path, MISLEADING["declared private"])
        _git(root, "remote", "set-url", "--push", "upstream", "no-push")
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        assert project_scope(root).public
        assert main([str(root), "--pushed", "HEAD"]) == 1
        monkeypatch.delenv(LIST_ENV)
        monkeypatch.setattr(exposure_lint, "DEFAULT_LIST", tmp_path / "home" / "names")
        assert main([str(root), "--pushed", "HEAD"]) == 1
        monkeypatch.setenv(NO_LIST_ENV, "contributor")
        assert main([str(root), "--pushed", "HEAD"]) == 0
        _git(root, "remote", "set-url", "--push", "upstream", "git@github.com:usestapel/x.git")
        assert main([str(root), "--pushed", "HEAD"]) == 1

    NOTE = "scope: private by local git config stapel.visibility"

    @pytest.fixture
    def mirror(self, tmp_path, monkeypatch) -> Path:
        """A client's private repository with a copy in the organisation."""
        monkeypatch.setenv(LIST_ENV, str(_names_file(tmp_path, "zyxcorp")))
        monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
        monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
        return self._of_the_org(tmp_path, MISLEADING["declared private"])

    def test_a_private_mirror_says_so_in_its_own_config(
        self, mirror, tmp_path, monkeypatch, capsys
    ):
        assert main([str(mirror), "--commits"]) == 1
        _git(mirror, "config", "--local", "stapel.visibility", "private")
        for listed in (True, False):
            if not listed:
                monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
            for mode in (["--commits"], ["--pushed", "HEAD"], []):
                capsys.readouterr()
                assert main([str(mirror), *mode]) == 0, mode
                assert capsys.readouterr().err.splitlines().count(self.NOTE) == 1
                assert main([str(mirror), *mode, "--json"]) == 0
                assert self.NOTE in json.loads(capsys.readouterr().out)["notes"]
        assert main([str(mirror), "--commits", "--strict"]) == 1  # asks for the list

    def test_the_key_does_not_make_a_public_manifest_private(self, mirror, capsys):
        _git(mirror, "config", "--local", "stapel.visibility", "private")
        (mirror / ".stapel-visibility").unlink()
        _git(mirror, "commit", "-qam", "public by pyproject.toml")
        capsys.readouterr()
        for mode in ([], ["--commits"], ["--pushed", "HEAD"]):
            assert main([str(mirror), *mode]) == 1
            assert self.NOTE not in capsys.readouterr().err

    @pytest.mark.parametrize("name", ["CI", "GITHUB_ACTIONS"])
    def test_ci_ignores_the_key(self, mirror, monkeypatch, name):
        _git(mirror, "config", "--local", "stapel.visibility", "private")
        monkeypatch.setenv(name, "true")
        assert main([str(mirror), "--pushed", "HEAD"]) == 1

    @pytest.mark.parametrize("where", ["global", "included", "worktree", "environment", "public"])
    def test_only_the_clones_own_config_counts(self, mirror, tmp_path, monkeypatch, where):
        if where == "global":
            _git(mirror, "config", "--global", "stapel.visibility", "private")
        elif where == "included":
            (mirror / "tracked.cfg").write_text("[stapel]\n\tvisibility = private\n")
            _git(mirror, "add", "tracked.cfg")
            _git(mirror, "commit", "-q", "-m", "config")
            _git(mirror, "config", "--local", "include.path", "../tracked.cfg")
            assert _git(mirror, "config", "stapel.visibility") == "private"
        elif where == "worktree":
            _git(mirror, "config", "--local", "extensions.worktreeConfig", "true")
            _git(mirror, "config", "--worktree", "stapel.visibility", "private")
        elif where == "environment":
            (tmp_path / "gitconfig").write_text("[stapel]\n\tvisibility = private\n")
            for key, value in {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "stapel.visibility",
                               "GIT_CONFIG_VALUE_0": "private",
                               "GIT_CONFIG": str(tmp_path / "gitconfig")}.items():
                monkeypatch.setenv(key, value)
        else:
            _git(mirror, "config", "--local", "stapel.visibility", "public")
        assert main([str(mirror), "--commits"]) == 1

    def test_ci_alone_asks_for_the_remotes(self, mirror, monkeypatch):
        _no_git(monkeypatch, lambda args: args[0] == "remote")
        assert main([str(mirror)]) == 0
        monkeypatch.setenv("CI", "true")
        assert main([str(mirror)]) == 2

    def test_a_directory_inside_a_repository_is_in_it(self, mirror, monkeypatch):
        (mirror / "sub").mkdir()
        (mirror / "sub" / "package.json").write_text('{"name": "x"}', encoding="utf-8")
        _no_git(monkeypatch, lambda args: args[0] == "remote")
        assert main([str(mirror / "sub"), "--strict"]) == 2

    def test_no_leniency_outside_a_repository(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(LIST_ENV, str(tmp_path / "absent"))
        assert main([str(_lib(tmp_path, name="acme-fleet")), "--commits"]) == 1
        assert "EXP000" in capsys.readouterr().out

    def test_a_package_directory_without_a_manifest_recognises_nothing(self, tmp_path):
        (tmp_path / "mono" / "packages" / "x").mkdir(parents=True)
        assert project_scope(tmp_path / "mono").kind == UNRECOGNISED

    @pytest.mark.parametrize("old_git", [False, True])
    def test_a_garbage_ref_is_not_an_empty_repository(self, mirror, monkeypatch, old_git):
        """Newer git refuses `symbolic-ref` there; one that answers must not pass."""
        if old_git:
            real = exposure_lint._git
            monkeypatch.setattr(exposure_lint, "_git", lambda project, args, **kw: (
                b"refs/heads/main\n" if args[0] == "symbolic-ref" else real(project, args, **kw)))
        assert exposure_lint._no_commits_yet(mirror) is False
        (mirror / ".git" / "refs" / "heads" / "main").write_text("garbage\n", encoding="utf-8")
        assert exposure_lint._no_commits_yet(mirror) is False
        with pytest.raises(exposure_lint.ScanError):
            exposure_lint._unpushed_commits(mirror)
