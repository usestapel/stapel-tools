"""stapel-new-library scaffold tests: file plan, rendering hygiene, kinds."""
import compileall
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from stapel_tools.new_library import build_context, file_plan, scaffold_library

REQUIRED_EVERYWHERE = [
    "pyproject.toml",
    "__init__.py",
    "conf.py",
    "conftest.py",
    "py.typed",
    "MODULE.md",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "codecov.yml",
    ".github/workflows/ci.yml",
    ".github/workflows/publish.yml",
    ".githooks/pre-commit",
    ".githooks/pre-push",
    "setup-hooks.sh",
    ".gitignore",
    "tests/test_public_api.py",
]

MODULE_ONLY = [
    "apps.py",
    "models.py",
    "migrations/__init__.py",
    "dto.py",
    "serializers.py",
    "views.py",
    "urls.py",
    "errors.py",
    "checks.py",
    "functions.py",
    "schemas/functions/search.ping.json",
    "tests/urls.py",
    "tests/test_ping.py",
]


class TestFilePlan:
    def test_module_kind_has_full_inventory(self):
        plan = file_plan("module", build_context("search", "Search"))
        for rel in REQUIRED_EVERYWHERE + MODULE_ONLY:
            assert rel in plan, rel

    def test_library_kind_drops_service_files(self):
        plan = file_plan("library", build_context("attributes", "Attributes"))
        for rel in REQUIRED_EVERYWHERE:
            assert rel in plan, rel
        for rel in MODULE_ONLY:
            assert rel not in plan, rel

    def test_no_unrendered_placeholders(self):
        for kind, slug in (("module", "search"), ("library", "attributes")):
            for rel, content in file_plan(kind, build_context(slug, "T")).items():
                for token in (
                    "{{SLUG}}", "{{SLUG_U}}", "{{PKG}}", "{{NAME_DASH}}",
                    "{{NAMESPACE}}", "{{TITLE}}", "{{CAMEL}}", "{{YEAR}}",
                    "{{PACKAGES}}", "{{PACKAGE_DATA_EXTRA}}", "{{GREETING_NOQA}}",
                ):
                    assert token not in content, f"{kind}:{rel} leaks {token}"

    def test_github_actions_expressions_survive_rendering(self):
        ci = file_plan("module", build_context("search", "Search"))[
            ".github/workflows/ci.yml"
        ]
        assert "${{ matrix.python-version }}" in ci
        assert "${{ secrets.CODECOV_TOKEN }}" in ci

    def test_ci_matches_the_fleet_library_workflow(self):
        """Same jobs as a current library: 3.11-3.14, fleet gates, core from
        PyPI by range with git-main only in the advisory job."""
        ci = file_plan("module", build_context("search", "Search"))[
            ".github/workflows/ci.yml"
        ]
        assert 'python-version: ["3.11", "3.12", "3.13", "3.14"]' in ci
        for gate in (
            "stapel-verify .", "stapel-schema-lint . --strict",
            "stapel-migration-lint . --strict", "python -m stapel_core.lint.emit_check .",
        ):
            assert gate in ci
        test_job = ci.split("\n  core-main:")[0]
        assert "git+https://github.com/usestapel/stapel-core" not in test_job
        assert "continue-on-error: true\n" in ci.split("\n  core-main:")[1]
        assert "\n  release-track:" in ci
        assert r"([\d.]+)" in ci and r"([\\d.]+)" not in ci

    def test_example_knob_escape_only_where_nothing_reads_it(self):
        """A library has no presenter reading GREETING; CFG006 would fail its
        own CI. A module reads it, so an escape there would be stale."""
        lib = file_plan("library", build_context("attributes", "A"))["conf.py"]
        mod = file_plan("module", build_context("search", "S"))["conf.py"]
        assert '"GREETING": "pong",  # noqa: CFG006' in lib
        assert "noqa" not in mod

    def test_dashed_slug_naming(self):
        ctx = build_context("support-chat", "Support chat")
        assert ctx["PKG"] == "stapel_support_chat"
        assert ctx["NAME_DASH"] == "stapel-support-chat"
        assert ctx["NAMESPACE"] == "STAPEL_SUPPORT_CHAT"
        assert ctx["CAMEL"] == "SupportChat"


class TestScaffold:
    def test_scaffold_module_compiles_and_is_wired(self, tmp_path):
        target = scaffold_library("search", "Search", tmp_path, git=False)

        assert (target / "views.py").exists()
        # every generated .py is syntactically valid
        assert compileall.compile_dir(str(target), quiet=2, force=True)
        # schema is valid JSON
        schema = json.loads(
            (target / "schemas/functions/search.ping.json").read_text()
        )
        assert schema["title"] == "search.ping"
        # packaging maps the flat layout
        py = (target / "pyproject.toml").read_text()
        assert 'package-dir = {"stapel_search" = "."}' in py
        assert '"stapel_search.migrations"' in py
        # hooks are executable
        assert (target / ".githooks/pre-push").stat().st_mode & 0o100

    def test_generated_views_inherit_the_core_seam_instead_of_copying_it(self, tmp_path):
        """stapel-core 0.37.0 extracted `SerializerSeamMixin` / `StapelAPIView`
        precisely because twenty-three modules plus this template had each
        hand-written the same four-line mixin. A scaffold that still embeds a
        copy is not a leftover — it is the machine that mints the next one, so
        the absence of a local definition is the thing worth asserting."""
        target = scaffold_library("search", "Search", tmp_path, git=False)
        views = (target / "views.py").read_text()

        assert "from stapel_core.django.api.views import StapelAPIView" in views
        assert "class PingView(StapelAPIView):" in views
        assert "class SerializerSeamMixin" not in views
        # the seam is inherited, so the view still names its serializer the
        # same way a host project overrides it
        assert "response_serializer_class = PingResponseSerializer" in views

        # a library that inherits the core primitive must pin the release that
        # ships it, or the scaffold generates an ImportError against core 0.36
        py = (target / "pyproject.toml").read_text()
        assert '"stapel-core>=0.37.0,<1.0"' in py

        module_md = (target / "MODULE.md").read_text()
        assert "StapelAPIView" in module_md

    def test_scaffold_library_kind(self, tmp_path):
        target = scaffold_library("attributes", "Attributes", tmp_path,
                                  kind="library", git=False)
        assert not (target / "views.py").exists()
        assert not (target / "schemas").exists()
        py = (target / "pyproject.toml").read_text()
        assert '"stapel_attributes.migrations"' not in py
        assert compileall.compile_dir(str(target), quiet=2, force=True)

    def test_refuses_existing_target(self, tmp_path):
        scaffold_library("search", "Search", tmp_path, git=False)
        import pytest

        with pytest.raises(SystemExit):
            scaffold_library("search", "Search", tmp_path, git=False)


class TestGeneratedRepoEndToEnd:
    """The generated repo must be green out of the box: its own pytest
    suite passes and ruff (hook flags) is clean. Skipped where the test
    environment lacks the runtime deps (tools CI installs none)."""

    def _run_suite(self, target):
        import os
        import subprocess
        import sys

        env_probe = subprocess.run(
            [sys.executable, "-c", "import django, rest_framework, stapel_core"],
            capture_output=True,
        )
        if env_probe.returncode != 0:
            import pytest

            pytest.skip("django/DRF/stapel-core not installed in this env")

        # Flat layout: the repo dir is the package content but carries the
        # dashed repo name. Instead of pip-installing into the shared env,
        # expose the package via a symlink on PYTHONPATH.
        pkg_name = target.name.replace("-", "_")
        pypath = target.parent / "pypath"
        pypath.mkdir(exist_ok=True)
        (pypath / pkg_name).symlink_to(target)

        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-q", "-p", "no:cacheprovider"],
            cwd=target,
            capture_output=True,
            text=True,
            env={
                "PYTHONPATH": str(pypath),
                "PATH": os.environ["PATH"],
                "HOME": os.environ.get("HOME", "/tmp"),
            },
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_module_kind_suite_is_green(self, tmp_path):
        self._run_suite(scaffold_library("demo", "Demo", tmp_path, git=False))

    def test_library_kind_suite_is_green(self, tmp_path):
        self._run_suite(
            scaffold_library("attrs-demo", "Attrs", tmp_path,
                             kind="library", git=False)
        )


def test_scaffolded_pyproject_ships_the_contract_documents_in_the_wheel():
    """A module whose contract documents stay repo-only publishes code no
    installed-environment reader can see (`stapel-catalog --from-installed`).
    The scaffold must not be able to produce such a module."""
    import tomllib

    for kind in ("module", "library"):
        ctx = build_context("demo", "Demo")
        plan = file_plan(kind, ctx)
        data = tomllib.loads(plan["pyproject.toml"])
        package_data = data["tool"]["setuptools"]["package-data"]["stapel_demo"]
        for entry in ("docs/capabilities.json", "docs/flows.json",
                      "docs/errors.json", "CONFIG.MD"):
            assert entry in package_data, f"{kind}: {entry} missing"


# ---------------------------------------------------------------------------
# the pre-push hook scans the pushed commits, never the working tree
# ---------------------------------------------------------------------------


def _git(root, *args):
    return subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=root, capture_output=True, text=True,
    )


def _repo_with_hook(tmp_path, visibility="private"):
    """A scratch repo whose pre-push hook is the generated template, wired to
    a local bare remote so a real `git push` runs it.

    The hook's exposure stage runs --strict and refuses a tree it cannot
    classify (EXP003), so the repo declares itself in a first commit unless
    the test brings its own manifest (``visibility=None``)."""
    from stapel_tools._library_templates import PRE_PUSH

    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    root = tmp_path / "work"
    root.mkdir()
    assert _git(root, "init", "-q", "-b", "main").returncode == 0
    hooks = root / ".githooks"
    hooks.mkdir()
    hook = hooks / "pre-push"
    hook.write_text(PRE_PUSH, encoding="utf-8")
    hook.chmod(0o755)
    _git(root, "config", "core.hooksPath", ".githooks")
    _git(root, "remote", "add", "origin", str(remote))
    if visibility is not None:
        (root / ".stapel-visibility").write_text(f"{visibility}\n", encoding="utf-8")
        _git(root, "add", ".stapel-visibility")
        _git(root, "commit", "-q", "-m", "declare visibility")
    return root


def _configured_names(tmp_path, monkeypatch, *names):
    """Point the hook's exposure gate at a list of our own.

    Two reasons, and the second is why an absent path will not do: the
    owner's real `~/.stapel/private-names` must never decide a test, and a
    list that resolves to zero names makes the gate fail closed (EXP000) on
    a runner, failing tests for a reason they are not about.
    `TestPrePushGateWithNoNamesConfigured` is where that state belongs."""
    path = tmp_path / "private-names"
    path.write_text("".join(f"{n}\n" for n in names or ("acme",)),
                    encoding="utf-8")
    monkeypatch.setenv("STAPEL_PRIVATE_NAMES_FILE", str(path))
    return path


def _skip_unless_push_tools(*, exposure=False):
    import pytest

    needed = ["ruff", "git"] + (["stapel-exposure-lint"] if exposure else [])
    missing = [n for n in needed if not shutil.which(n)]
    if missing:
        pytest.skip(f"{'/'.join(missing)} unavailable")


class TestPrePushScansWhatIsPushed:
    """A shared worktree turned the old `ruff check .` / `stapel-exposure-lint
    . --commits` hook into a cross-session blocker: a peer's uncommitted files
    failed someone else's push. The hook must read stdin and judge the
    committed trees named there."""

    def test_template_no_longer_scans_the_working_tree(self):
        from stapel_tools._library_templates import PRE_PUSH

        assert "ruff check ." not in PRE_PUSH
        assert "stapel-exposure-lint . --commits" not in PRE_PUSH
        # reads the standard pre-push stdin lines
        assert "read -r local_ref local_sha remote_ref remote_sha" in PRE_PUSH
        assert "git archive" in PRE_PUSH
        assert "--pushed" in PRE_PUSH

    def test_a_missing_linter_refuses_the_push(self, tmp_path, monkeypatch):
        """It used to be skipped in silence, and the push looked checked."""
        _skip_unless_push_tools()
        root = _repo_with_hook(tmp_path)
        tools = tmp_path / "bin"
        tools.mkdir()
        (tools / "ruff").symlink_to(shutil.which("ruff"))
        monkeypatch.setenv("PATH", f"{tools}:{Path(shutil.which('git')).parent}:/usr/bin:/bin")
        if shutil.which("stapel-exposure-lint"):
            pytest.skip("stapel-exposure-lint is installed next to git")
        refused = _git(root, "push", "-q", "origin", "main")
        assert refused.returncode != 0
        assert "stapel-exposure-lint is not on PATH" in refused.stdout + refused.stderr

    def test_the_name_the_remote_will_show_is_checked(self, tmp_path, monkeypatch):
        """EXP004: `git push origin clean:named`. A remote branch that already has
        such a name stays updatable: refusing would hide nothing."""
        _skip_unless_push_tools(exposure=True)
        _configured_names(tmp_path, monkeypatch, "zyxcorp")
        root = _repo_with_hook(tmp_path, visibility="public")
        assert _git(root, "push", "-q", "origin", "main").returncode == 0
        refused = _git(root, "push", "-q", "origin", "main:refs/heads/zyxcorp-fix")
        assert refused.returncode != 0
        assert "EXP004" in refused.stdout + refused.stderr
        # the local name is not what is published
        _git(root, "branch", "zyxcorp-local")
        ok = _git(root, "push", "-q", "origin", "zyxcorp-local:refs/heads/fix")
        assert ok.returncode == 0, ok.stdout + ok.stderr

        bypass = _git(root, "push", "-q", "--no-verify", "origin", "main:refs/heads/zyxcorp-old")
        assert bypass.returncode == 0, bypass.stderr
        _git(root, "commit", "-q", "--allow-empty", "-m", "next")
        ok = _git(root, "push", "-q", "origin", "main:refs/heads/zyxcorp-old")
        assert ok.returncode == 0, ok.stdout + ok.stderr

    def test_dirty_worktree_does_not_fail_a_clean_push(self, tmp_path, monkeypatch):
        _skip_unless_push_tools(exposure=True)
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "clean.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "clean.py")
        _git(root, "commit", "-q", "-m", "feat: a clean file")
        # a peer's uncommitted, untracked file with a real ruff error
        (root / "peer_wip.py").write_text(
            "import os\nimport sys\n", encoding="utf-8"
        )

        pushed = _git(root, "push", "-q", "origin", "main")
        assert pushed.returncode == 0, pushed.stdout + pushed.stderr

    def test_a_committed_ruff_error_still_fails_the_push(self, tmp_path, monkeypatch):
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "broken.py").write_text("def f(:\n", encoding="utf-8")
        _git(root, "add", "broken.py")
        _git(root, "commit", "-q", "-m", "feat: a syntax error")

        pushed = _git(root, "push", "-q", "origin", "main")
        assert pushed.returncode != 0

    def test_exposure_lint_judges_the_pushed_tree_only(self, tmp_path, monkeypatch):
        """EXP001 through the hook: committed hit blocks, uncommitted does not."""
        _skip_unless_push_tools(exposure=True)
        _configured_names(tmp_path, monkeypatch, "acme")

        root = _repo_with_hook(tmp_path, visibility=None)
        (root / "pyproject.toml").write_text(
            '[project]\nname = "stapel-thing"\nversion = "0.1.0"\n', encoding="utf-8"
        )
        (root / "clean.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "feat: a clean file")
        # a peer's untracked note naming a client must not block this push
        (root / "peer_notes.md").write_text("acme.example\n", encoding="utf-8")
        ok = _git(root, "push", "-q", "origin", "main")
        assert ok.returncode == 0, ok.stdout + ok.stderr

        # the same name, committed, does block it
        (root / "clean.py").write_text(
            "VALUE = 1  # seen on acme.example\n", encoding="utf-8"
        )
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "chore: a note")
        blocked = _git(root, "push", "-q", "origin", "main")
        assert blocked.returncode != 0
        assert "EXP001" in blocked.stdout + blocked.stderr


class TestPrePushGateWithNoNamesConfigured:
    """What the generated hook does when the private-names list resolves to
    zero names. The tests above configure a list precisely so that they judge
    the worktree rule and nothing else; this is where the unconfigured state
    is judged on purpose.

    The hook passes `--strict`: a list that resolves to zero names refuses
    the push everywhere, a developer machine included. Before that the hook
    inherited the tool's local default (exit 0 with a one-line note), and a
    new machine without the owner's list pushed having checked nothing."""

    def test_no_list_on_a_developer_machine_refuses_the_push(
        self, tmp_path, monkeypatch
    ):
        _skip_unless_push_tools(exposure=True)
        monkeypatch.setenv("STAPEL_PRIVATE_NAMES_FILE", str(tmp_path / "absent"))
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        root = _repo_with_hook(tmp_path)
        (root / "clean.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "clean.py")
        _git(root, "commit", "-q", "-m", "feat: a clean file")

        blocked = _git(root, "push", "-q", "origin", "main")
        text = blocked.stdout + blocked.stderr
        assert blocked.returncode != 0, text
        assert "EXP000" in text
        assert "NOTHING VERIFIED" in text
        assert "does not exist" in text

    def test_no_list_in_an_automated_context_refuses_the_push(
        self, tmp_path, monkeypatch
    ):
        _skip_unless_push_tools(exposure=True)
        monkeypatch.setenv("STAPEL_PRIVATE_NAMES_FILE", str(tmp_path / "absent"))
        monkeypatch.setenv("CI", "true")
        root = _repo_with_hook(tmp_path)
        (root / "clean.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "clean.py")
        _git(root, "commit", "-q", "-m", "feat: a clean file")

        blocked = _git(root, "push", "-q", "origin", "main")
        assert blocked.returncode != 0
        assert "EXP000" in blocked.stdout + blocked.stderr


class TestPrePushGateOnAGradleRepository:
    """A public Gradle repository (stapel-kmp) used to be "not applicable":
    the hook's exposure stage checked nothing on every push."""

    def test_a_committed_name_in_a_gradle_repo_is_refused(self, tmp_path, monkeypatch):
        _skip_unless_push_tools(exposure=True)
        _configured_names(tmp_path, monkeypatch, "acme")
        root = _repo_with_hook(tmp_path, visibility=None)
        (root / "settings.gradle.kts").write_text(
            'rootProject.name = "stapel-thing"\n', encoding="utf-8"
        )
        (root / "Build.kt").write_text("val host = \"acme.example\"\n", encoding="utf-8")
        _git(root, "add", "settings.gradle.kts", "Build.kt")
        _git(root, "commit", "-q", "-m", "feat: gradle")

        blocked = _git(root, "push", "-q", "origin", "main")
        assert blocked.returncode != 0
        assert "EXP001" in blocked.stdout + blocked.stderr

    def test_an_unrecognised_tree_is_refused_not_passed(self, tmp_path, monkeypatch):
        _skip_unless_push_tools(exposure=True)
        _configured_names(tmp_path, monkeypatch, "acme")
        root = _repo_with_hook(tmp_path, visibility=None)
        (root / "notes.txt").write_text("hello\n", encoding="utf-8")
        _git(root, "add", "notes.txt")
        _git(root, "commit", "-q", "-m", "docs: notes")

        blocked = _git(root, "push", "-q", "origin", "main")
        assert blocked.returncode != 0
        assert "EXP003" in blocked.stdout + blocked.stderr


class TestATagIsRefusedOverStaleContractArtifacts:
    """CI already refuses to PUBLISH a release cut over stale artifacts — the
    drift tests fail and the publish workflow's ci-gate waits on a green CI
    run for the tagged commit. That is what stopped stapel-gdpr 0.7.3 and
    stapel-profiles 0.20.5 from ever reaching PyPI.

    What nothing stopped was the TAG. So the tag landed, CI went red, and the
    version number was burned — twice in one night, each needing a re-cut
    under a new number and a changelog entry explaining the hole. This closes
    the cheap half, before the tag leaves the machine.
    """

    def test_the_template_gates_tag_pushes_only(self):
        from stapel_tools._library_templates import PRE_PUSH

        assert "refs/tags/v*)" in PRE_PUSH
        assert "make contract-check" in PRE_PUSH
        # and says what it would have cost, rather than just failing
        assert "burned" in PRE_PUSH

    def _repo_with_contract_target(self, tmp_path, *, dirty: bool):
        root = _repo_with_hook(tmp_path)
        # A Makefile whose contract-check passes or fails on demand — the
        # hook must not care HOW a repo checks its own artifacts, only that
        # the target exists and what it answers.
        (root / "Makefile").write_text(
            "contract-check:\n\t@exit %d\n" % (1 if dirty else 0),
            encoding="utf-8",
        )
        (root / "thing.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "Makefile", "thing.py")
        _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
        return root

    def test_a_branch_push_is_not_gated(self, tmp_path, monkeypatch):
        """It costs nothing on the ordinary path."""
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = self._repo_with_contract_target(tmp_path, dirty=True)
        pushed = _git(root, "push", "origin", "main")
        assert pushed.returncode == 0, pushed.stderr

    def test_a_tag_push_is_refused_when_the_artifacts_are_stale(
        self, tmp_path, monkeypatch
    ):
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = self._repo_with_contract_target(tmp_path, dirty=True)
        _git(root, "push", "-q", "origin", "main")
        _git(root, "tag", "-a", "v1.0.0", "-m", "rel")
        pushed = _git(root, "push", "origin", "v1.0.0")
        assert pushed.returncode != 0
        assert "REFUSING to push v1.0.0" in pushed.stderr + pushed.stdout

    def test_a_tag_push_succeeds_when_they_are_fresh(self, tmp_path, monkeypatch):
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = self._repo_with_contract_target(tmp_path, dirty=False)
        _git(root, "push", "-q", "origin", "main")
        _git(root, "tag", "-a", "v1.0.0", "-m", "rel")
        pushed = _git(root, "push", "origin", "v1.0.0")
        assert pushed.returncode == 0, pushed.stderr + pushed.stdout

    def test_a_repo_without_the_target_is_not_blocked(self, tmp_path, monkeypatch):
        """Not every repo emits a contract; absence is not a failure."""
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "thing.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "thing.py")
        _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
        _git(root, "push", "-q", "origin", "main")
        _git(root, "tag", "-a", "v1.0.0", "-m", "rel")
        pushed = _git(root, "push", "origin", "v1.0.0")
        assert pushed.returncode == 0, pushed.stderr + pushed.stdout


class TestATagIsCheckedAgainstTheCommitNotTheTree:
    """`make contract-check` validated the wrong tree, and burned two versions.

    The gate regenerates the contract artifacts into a temp dir and compares
    them with the ones ON DISK. On both releases the disk was right — `make
    contract` had just been run — and the COMMIT was not, because the pathspec
    `git add` named `docs/capabilities.json` and `make contract` writes four
    files. The tag went out over stale artifacts, CI went red on drift, and
    stapel-core 0.82.0 and 0.82.1 were both burned; 0.82.2 exists only to
    carry their content.

    Checking the tree is a valid proxy for checking the commit exactly when
    the tree matches the commit. So the gate asks that first, and a tag cut
    from a tree that has drifted from it is refused with the diff named.

    The fix deliberately is NOT "make the contract target stage what it
    writes". A build target that runs `git add` is a target that commits work
    nobody read — the same hazard that put another agent's files, and then
    another agent's edits, into two of tonight's commits, with a nicer label
    on it.
    """

    def test_a_tag_over_a_drifted_tree_is_refused(self, tmp_path, monkeypatch):
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "Makefile").write_text(
            "contract-check:\n\t@exit 0\n", encoding="utf-8"
        )
        (root / "docs.json").write_text('{"version": "1.0.0"}\n', encoding="utf-8")
        _git(root, "add", "Makefile", "docs.json")
        _git(root, "commit", "-qm", "v1")
        _git(root, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
        # What `make contract` writes and a pathspec commit forgets.
        (root / "docs.json").write_text('{"version": "1.0.1"}\n', encoding="utf-8")

        out = _git(root, "push", "origin", "refs/tags/v1.0.0")
        combined = out.stdout + out.stderr
        assert out.returncode != 0, combined
        assert "docs.json" in combined, combined

    def test_a_tag_from_a_matching_tree_is_pushed(self, tmp_path, monkeypatch):
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "Makefile").write_text(
            "contract-check:\n\t@exit 0\n", encoding="utf-8"
        )
        (root / "docs.json").write_text('{"version": "1.0.0"}\n', encoding="utf-8")
        _git(root, "add", "Makefile", "docs.json")
        _git(root, "commit", "-qm", "v1")
        _git(root, "tag", "-a", "v1.0.0", "-m", "v1.0.0")

        out = _git(root, "push", "origin", "refs/tags/v1.0.0")
        assert out.returncode == 0, out.stdout + out.stderr

    def test_an_untracked_file_does_not_block_a_tag(self, tmp_path, monkeypatch):
        """Scratch files are not drift. Only tracked content decides."""
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "Makefile").write_text(
            "contract-check:\n\t@exit 0\n", encoding="utf-8"
        )
        (root / "docs.json").write_text('{"version": "1.0.0"}\n', encoding="utf-8")
        _git(root, "add", "Makefile", "docs.json")
        _git(root, "commit", "-qm", "v1")
        _git(root, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
        (root / "scratch.txt").write_text("notes\n", encoding="utf-8")

        out = _git(root, "push", "origin", "refs/tags/v1.0.0")
        assert out.returncode == 0, out.stdout + out.stderr

    def test_a_branch_push_over_a_drifted_tree_is_untouched(self, tmp_path, monkeypatch):
        """The tree-match rule is a RELEASE rule. Ordinary work is not a release."""
        _skip_unless_push_tools()
        _configured_names(tmp_path, monkeypatch)
        root = _repo_with_hook(tmp_path)
        (root / "Makefile").write_text(
            "contract-check:\n\t@exit 1\n", encoding="utf-8"
        )
        (root / "docs.json").write_text('{"version": "1.0.0"}\n', encoding="utf-8")
        _git(root, "add", "Makefile", "docs.json")
        _git(root, "commit", "-qm", "v1")
        (root / "docs.json").write_text('{"version": "1.0.1"}\n', encoding="utf-8")

        out = _git(root, "push", "origin", "main")
        assert out.returncode == 0, out.stdout + out.stderr
