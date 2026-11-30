"""``scripts/check_nav_manifest_sync.py`` — the drift gate over the nav mirror
(storefront spec §3.8).

Why this file exists at all: the script had been in the repo since the
scripted-navigation wave and was wired into NOTHING — no Makefile, no CI, no
pre-commit hook. The mirror it guards drifted five minors of `@stapel/auth-react`
(pinned 0.10.1 against a published 0.16.0) and lost an entry (`auth.qr_confirm`)
without a word, and every scaffolded project inherited the stale menu. So the
gate now has tests, a `make check` target and a CI step.
"""
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_nav_manifest_sync.py"


@pytest.fixture
def gate():
    spec = importlib.util.spec_from_file_location("check_nav_manifest_sync", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pair(root: Path, key: str, package: str, version: str, entries: list) -> None:
    pkg_dir = root / "stapel-react" / "packages" / f"{key}-react"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "nav-manifest.json").write_text(
        json.dumps({"package": package, "version": version, "entries": entries}, indent=2)
        + "\n"
    )


ENTRY = {
    "id": "demo.screen",
    "labelKey": "demo.nav.screen",
    "icon": "AppstoreOutlined",
    "route": {"path": "demo"},
    "component": {"export": "DemoScreen", "subpath": "default"},
    "placement": {"level": "top"},
    "menuVisibleDefault": True,
    "requiresAuth": True,
    "order": 10,
}


def _registry(monkeypatch, mapping):
    import stapel_tools.create_project as cp

    monkeypatch.setattr(cp, "FRONTEND_REACT_LIBS", mapping)


def test_matching_mirror_passes(gate, tmp_path, monkeypatch):
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.2.3", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 0


def test_version_drift_fails(gate, tmp_path, monkeypatch):
    """A version drift the gate can act on: the registry claims a version the
    workspace has never built. That is the stale-mirror direction — the one
    this gate exists for — and it is told apart from the unpublished-bump
    direction below by which side is newer, nothing else.
    """
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.0.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 1


def test_a_checkout_bumped_ahead_with_identical_entries_is_not_drift(
    gate, tmp_path, monkeypatch, capsys
):
    """The registry pins what npm SERVES. Between a workspace bump and its
    publish the checkout is ahead, and the mirror may not follow — pinning an
    unpublished version is a 404 on `npm install` for every generated
    project. Nothing a container mounts differs, so this is a printed line,
    not a failure."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.3.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 0
    out = capsys.readouterr().out
    assert "UNPUBLISHED BUMP" in out
    assert "demo" in out


def test_a_bump_npm_ALREADY_SERVES_is_a_stale_pin_not_a_pending_publish(
    gate, tmp_path, monkeypatch, capsys
):
    """The hole the forgiving branch above had: it assumed the publish was
    still pending and never asked. Measured 2026-09-14 — all fourteen pairs it
    was reporting had shipped weeks earlier (search pinned 0.15.0 against a
    published 0.48.1). When npm SERVES the checkout's version there is nothing
    to wait for: the pin is stale and every generated project installs a
    version the fleet left behind."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.3.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    asked: list = []

    def served(package, version):
        asked.append((package, version))
        return True

    assert gate.check(
        tmp_path, ask_registry=True, published=served, latest=lambda *_: None,
    ) == 1
    assert asked == [("@stapel/demo-react", "1.3.0")]
    out = capsys.readouterr().out
    assert "STALE PIN" in out
    assert "UNPUBLISHED BUMP" not in out


def test_a_bump_npm_does_NOT_serve_stays_the_benign_unpublished_bump(
    gate, tmp_path, monkeypatch, capsys
):
    """The window the exemption was written for is still real: asked, npm says
    no, and the mirror is as correct as it is allowed to be."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.3.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(
        tmp_path, ask_registry=True, published=lambda *_: False, latest=lambda *_: None,
    ) == 0
    assert "UNPUBLISHED BUMP" in capsys.readouterr().out


def test_an_UNASKABLE_registry_never_becomes_a_verdict(
    gate, tmp_path, monkeypatch, capsys
):
    """No node, no network, a registry 500 — `npm_published` returns None and
    the benign branch stands. A gate that fails on a question it could not ask
    is a gate somebody turns off; one that PASSES on it would be worse still,
    so the unasked case keeps printing the loud line."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.3.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(
        tmp_path, ask_registry=True, published=lambda *_: None, latest=lambda *_: None,
    ) == 0
    assert "UNPUBLISHED BUMP" in capsys.readouterr().out


def test_without_the_flag_npm_is_never_asked(gate, tmp_path, monkeypatch):
    """`make check` runs this on a laptop with no node and must not reach for
    the network at all — the flag is the whole switch."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.3.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })

    def boom(*_):  # pragma: no cover - the point is that it never runs
        raise AssertionError("npm was asked without --registry")

    assert gate.check(tmp_path, published=boom, latest=boom) == 0


def test_npm_published_reports_None_when_npm_is_absent(gate, monkeypatch):
    """The seam itself: an OSError from `npm` missing is 'not asked', never
    'not published'."""
    def missing(*_a, **_k):
        raise FileNotFoundError("npm")

    monkeypatch.setattr(gate.subprocess, "run", missing)
    assert gate.npm_published("@stapel/demo-react", "1.3.0") is None


def test_npm_latest_reports_None_when_npm_is_absent(gate, monkeypatch):
    """Same seam, same contract, for the pin-table walk's own registry
    question: no node is 'not asked', never 'nothing published'."""
    def missing(*_a, **_k):
        raise FileNotFoundError("npm")

    monkeypatch.setattr(gate.subprocess, "run", missing)
    assert gate.npm_latest("@stapel/demo-react") is None


def test_a_NAV_LESS_pair_with_a_stale_pin_FAILS_under_registry(
    gate, tmp_path, monkeypatch
):
    """attributes, cdn, currencies, reviews and vocabularies publish no nav
    manifest at all, so the nav-mirror walk above never reaches them and
    never asks the registry about them either — the exact blind spot that let
    two pairs sit below another pair's declared peer floor. The pin table is
    the WHOLE `FRONTEND_REACT_LIBS`, mirrored or not, and this pair (no "nav"
    key, same shape as attributes/cdn/etc.) is pinned behind what npm serves."""
    (tmp_path / "stapel-react" / "packages").mkdir(parents=True)
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3"},
    })
    assert gate.check(
        tmp_path, ask_registry=True,
        published=lambda *_: None,
        latest=lambda pkg: {"@stapel/demo-react": "1.5.0"}.get(pkg),
    ) == 1


def test_a_SUBSTRATE_pin_with_a_stale_pin_FAILS_under_registry(
    gate, tmp_path, monkeypatch, capsys
):
    """The substrate every nav-wired project also installs — core,
    shell-react, tokens-antd, tokens, image, eslint-plugin — never went
    through the nav-mirror walk at all (they are not `FRONTEND_REACT_LIBS`
    entries), so a raised peer floor in any of them was invisible to
    `--registry` too. `full_pin_table()` walks them by name."""
    (tmp_path / "stapel-react" / "packages").mkdir(parents=True)
    _registry(monkeypatch, {})

    def latest(pkg):
        return {"@stapel/core": "9.9.9"}.get(pkg)

    assert gate.check(
        tmp_path, ask_registry=True,
        published=lambda *_: None,
        latest=latest,
    ) == 1
    out = capsys.readouterr().out
    assert "STALE PIN" in out
    assert "@stapel/core" in out


def test_pin_table_walk_stays_benign_when_npm_cannot_be_asked(
    gate, tmp_path, monkeypatch
):
    """Missing npm/network on any one package must not become a verdict —
    the same `None`-is-not-a-verdict contract `npm_published` already keeps,
    now over the whole pin table."""
    (tmp_path / "stapel-react" / "packages").mkdir(parents=True)
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3"},
    })
    assert gate.check(
        tmp_path, ask_registry=True,
        published=lambda *_: None,
        latest=lambda *_: None,
    ) == 0


def test_full_pin_table_covers_the_substrate_and_every_registered_pair(gate):
    """`full_pin_table()` itself: every FRONTEND_REACT_LIBS key is in it
    (nav-bearing or not — the real registry is not monkeypatched here), plus
    the six named substrate packages."""
    table = gate.full_pin_table()
    packages = {pkg for _src, pkg, _v in table}
    import stapel_tools.create_project as cp

    for info in cp.FRONTEND_REACT_LIBS.values():
        # An unreleased pair is packed from the workspace, never pinned on npm.
        assert (info["package"] in packages) is info.get("released", True)
    for expected in (
        "@stapel/core", "@stapel/shell-react", "@stapel/tokens-antd",
        "@stapel/tokens", "@stapel/image", "@stapel/eslint-plugin",
    ):
        assert expected in packages, expected


def test_a_checkout_bumped_ahead_with_DIFFERENT_entries_still_fails(
    gate, tmp_path, monkeypatch
):
    """The narrow exemption is for a version and nothing else. The moment the
    entries disagree, the checkout and the registry disagree about what a
    container mounts and only a person can say which is right."""
    moved = {**ENTRY, "order": 99}
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.3.0", [moved])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 1


def test_entry_drift_fails(gate, tmp_path, monkeypatch):
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.2.3", [ENTRY])
    stale = [{**ENTRY, "order": 99}]
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": stale}
    })
    assert gate.check(tmp_path) == 1


def test_a_mirrored_pair_with_no_real_manifest_now_FAILS(gate, tmp_path, monkeypatch):
    """This used to be a silent skip, and a silent skip is the exact shape of
    the bug the gate exists for: the mirror claims a nav surface the package no
    longer publishes, and every scaffolded project keeps mounting routes for
    screens that are not there."""
    (tmp_path / "stapel-react" / "packages").mkdir(parents=True)
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 1


def test_a_mirrored_pair_whose_real_manifest_went_empty_FAILS(gate, tmp_path, monkeypatch):
    """An `entries: []` file is the same claim as a missing one — the pair
    publishes no nav surface — so it gets the same verdict. Treating "the file
    parses" as "the surface is there" is how a retired screen keeps a route."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.2.3", [])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 1


def test_a_pair_with_no_mirror_AND_no_real_manifest_is_in_sync(gate, tmp_path, monkeypatch):
    """A pair that claims nothing against a pair that publishes nothing — cdn,
    reviews and attributes each ship that way for a reason recorded in the pair
    itself. This is the ONLY shape a mirror-less pair may have."""
    (tmp_path / "stapel-react" / "packages").mkdir(parents=True)
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3"}
    })
    assert gate.check(tmp_path) == 0


def test_a_registered_pair_that_publishes_entries_with_NO_mirror_FAILS(
    gate, tmp_path, monkeypatch
):
    """The blind spot: the gate used to iterate the MIRRORS, so a registered
    pair that grew a nav surface nobody mirrored was compared against nothing
    and the gate printed a green line. Five pairs (billing, calendar, forms,
    recordings, workspaces) sat that way with 15 published entries no
    scaffolded container mounted."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.2.3", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3"}
    })
    assert gate.check(tmp_path) == 1


def test_an_EMPTY_mirror_against_a_publishing_pair_FAILS(gate, tmp_path, monkeypatch):
    """`"nav": []` is not a way to opt out of the walk: it says "this pair has
    no screens", which is a claim, and it is false here."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.2.3", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": []}
    })
    assert gate.check(tmp_path) == 1


def test_every_registered_pair_is_walked_not_only_the_mirrored_ones(
    gate, tmp_path, monkeypatch, capsys
):
    """The count the gate prints is over the WHOLE registry, so a reader can
    tell the walk covered the pairs that carry no mirror rather than skipping
    them."""
    _pair(tmp_path, "demo", "@stapel/demo-react", "1.2.3", [ENTRY])
    (tmp_path / "stapel-react" / "packages" / "quiet-react").mkdir()
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]},
        "quiet": {"package": "@stapel/quiet-react", "version": "0.1.0"},
    })
    assert gate.check(tmp_path) == 0
    assert "walked all 2" in capsys.readouterr().out


def test_absent_checkout_skips_rather_than_fails(gate, tmp_path, monkeypatch):
    """A checkout that does not carry stapel-react has nothing to compare
    against, which is not itself a defect."""
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check(tmp_path) == 0


def test_sibling_root_env_overrides_the_default(gate, tmp_path, monkeypatch):
    """The workspace convention every generated `gen:*` invocation already
    uses (`${SIBLING_ROOT:-..}`) — and what lets CI point the gate at a
    checkout that is not literally this repo's sibling."""
    monkeypatch.setenv("SIBLING_ROOT", str(tmp_path))
    assert gate.packages_root() == tmp_path / "stapel-react" / "packages"
    monkeypatch.delenv("SIBLING_ROOT")
    assert gate.packages_root() == SCRIPT.parents[1].parent / "stapel-react" / "packages"


def test_the_live_mirror_is_in_sync(gate):
    """The real one. Skips when the sibling checkout is absent (that is the
    script's own contract), so this is a gate on a developer machine and in CI
    — where the workflow fetches the checkout — and inert elsewhere."""
    assert gate.check() == 0


EMBED = {
    "id": "demo.bell",
    "slot": "topbar.end",
    "component": {"export": "DemoBell", "subpath": "default"},
    "order": 20,
    "surface": "member",
    "opens": "demo.screen",
}


def _pair_with_embeds(root: Path, embeds: list | None) -> None:
    pkg_dir = root / "stapel-react" / "packages" / "demo-react"
    pkg_dir.mkdir(parents=True)
    data = {"package": "@stapel/demo-react", "version": "1.2.3", "entries": [ENTRY]}
    if embeds is not None:
        data["embeds"] = embeds
    (pkg_dir / "nav-manifest.json").write_text(json.dumps(data, indent=2) + "\n")


def _demo_registry(monkeypatch, embeds: list | None) -> None:
    info = {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    if embeds is not None:
        info["embeds"] = embeds
    _registry(monkeypatch, {"demo": info})


def test_mirrored_embeds_the_real_manifest_lacks_FAIL(gate, tmp_path, monkeypatch, capsys):
    _pair_with_embeds(tmp_path, None)
    _demo_registry(monkeypatch, [EMBED])
    assert gate.check(tmp_path) == 1
    assert '"embeds" differ' in capsys.readouterr().out


def test_equal_embeds_pass(gate, tmp_path, monkeypatch):
    _pair_with_embeds(tmp_path, [EMBED])
    _demo_registry(monkeypatch, [dict(reversed(list(EMBED.items())))])
    assert gate.check(tmp_path) == 0


def test_real_embeds_the_mirror_lacks_FAIL(gate, tmp_path, monkeypatch, capsys):
    """Inversion check 6 (composition spec §5): a pair offering an embed the
    registry never mirrored is a slot no generated shell fills."""
    _pair_with_embeds(tmp_path, [EMBED])
    _demo_registry(monkeypatch, None)
    assert gate.check(tmp_path) == 1
    out = capsys.readouterr().out
    assert "demo.bell" in out and '"embeds" differ' in out


def test_differing_embeds_FAIL(gate, tmp_path, monkeypatch):
    _pair_with_embeds(tmp_path, [EMBED])
    _demo_registry(monkeypatch, [{**EMBED, "order": 30}])
    assert gate.check(tmp_path) == 1


def test_every_mirrored_embed_targets_a_shell_slot():
    from stapel_tools._shell_templates import SHELL_SLOT_IDS
    from stapel_tools.create_project import FRONTEND_REACT_LIBS

    embeds = [e for info in FRONTEND_REACT_LIBS.values() for e in info.get("embeds", ())]
    assert embeds
    for embed in embeds:
        assert embed["slot"] in SHELL_SLOT_IDS, embed["id"]
        assert isinstance(embed["component"]["export"], str), embed["id"]
        assert embed["component"]["export"], embed["id"]


# --- the pinned commit is the reference; the sibling's moving head is a notice ----------


def _git(cwd: Path, *args: str) -> str:
    import subprocess

    return subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _react_repo(root: Path, version: str, entries: list) -> Path:
    """A stapel-react git checkout whose ``@stapel/demo-react@<version>`` tag
    carries *entries*."""
    _pair(root, "demo", "@stapel/demo-react", version, entries)
    repo = root / "stapel-react"
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", f"demo {version}")
    _git(repo, "tag", f"@stapel/demo-react@{version}")
    return repo


def _bump_head(repo: Path, version: str, entries: list) -> None:
    manifest = repo / "packages" / "demo-react" / "nav-manifest.json"
    manifest.write_text(json.dumps(
        {"package": "@stapel/demo-react", "version": version, "entries": entries}, indent=2) + "\n")
    _git(repo, "commit", "-q", "-am", f"demo {version}")


SECOND = {**ENTRY, "id": "demo.second", "route": {"path": "demo/second"}, "order": 20}


def test_the_siblings_head_moving_on_is_a_notice_not_a_failure(gate, tmp_path, monkeypatch, capsys):
    """The two burned tags' class: a commit whose mirror equals its pin turned
    red because stapel-react's main moved after it. The pin is the reference."""
    repo = _react_repo(tmp_path, "1.2.3", [ENTRY])
    _bump_head(repo, "1.3.0", [ENTRY, SECOND])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check_react(tmp_path) == 0
    out = capsys.readouterr().out
    assert "pin is behind the sibling's head — demo: pinned 1.2.3" in out
    assert "with different entries/embeds" in out


def test_a_mirror_that_differs_from_its_pinned_tag_fails_even_when_head_agrees(
    gate, tmp_path, monkeypatch
):
    repo = _react_repo(tmp_path, "1.2.3", [ENTRY])
    _bump_head(repo, "1.2.3", [ENTRY, SECOND])  # the head happens to equal the mirror
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY, SECOND]}
    })
    assert gate.check_react(tmp_path) == 1


def test_a_pin_without_its_tag_fails(gate, tmp_path, monkeypatch, capsys):
    _react_repo(tmp_path, "1.2.3", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.4", "nav": [ENTRY]}
    })
    assert gate.check_react(tmp_path) == 1
    assert "has no tag '@stapel/demo-react@1.2.4'" in capsys.readouterr().out


def test_a_head_npm_already_serves_is_still_a_stale_pin_under_registry(gate, tmp_path, monkeypatch):
    repo = _react_repo(tmp_path, "1.2.3", [ENTRY])
    _bump_head(repo, "1.3.0", [ENTRY])
    _registry(monkeypatch, {
        "demo": {"package": "@stapel/demo-react", "version": "1.2.3", "nav": [ENTRY]}
    })
    assert gate.check_react(tmp_path, ask_registry=True, published=lambda *_: True,
                            latest=lambda *_: None) == 1
    assert gate.check_react(tmp_path, ask_registry=True, published=lambda *_: False,
                            latest=lambda *_: None) == 0


@pytest.fixture
def kmp_repo(tmp_path, monkeypatch):
    """A stapel-kmp git checkout laid out from the vendored copy, and the pin
    pointed at its commit."""
    from stapel_tools.composition.kmp import vendor

    pin = vendor.load_pin()
    repo = tmp_path / "stapel-kmp"
    for rel, meta in pin["files"].items():
        dest = repo / meta["source"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((vendor.VENDORED / rel).read_bytes())
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "pinned")
    pinned = {**pin, "commit": _git(repo, "rev-parse", "HEAD")}
    monkeypatch.setattr(vendor, "load_pin", lambda: pinned)
    return repo


def _touch_auth_manifest(repo: Path) -> None:
    path = repo / "bricks" / "auth" / "ui" / "nav-manifest.json"
    data = json.loads(path.read_text())
    data["destinations"] = data.get("destinations", []) + [{"id": "auth.later"}]
    path.write_text(json.dumps(data, indent=2) + "\n")
    _git(repo, "commit", "-q", "-am", "auth moves on")


def test_kmp_head_moving_past_the_pin_is_a_notice(gate, tmp_path, kmp_repo, capsys):
    _touch_auth_manifest(kmp_repo)
    assert gate.check_kmp(tmp_path) == 0
    out = capsys.readouterr().out
    assert "is behind the sibling's head: nav-manifests/auth.json" in out


def test_kmp_vendored_copy_that_is_not_its_pinned_commit_fails(gate, tmp_path, kmp_repo, monkeypatch):
    from stapel_tools.composition.kmp import vendor

    _touch_auth_manifest(kmp_repo)
    moved = {**vendor.load_pin(), "commit": _git(kmp_repo, "rev-parse", "HEAD")}
    monkeypatch.setattr(vendor, "load_pin", lambda: moved)
    assert gate.check_kmp(tmp_path) == 1


def test_kmp_pin_missing_from_the_checkout_fails(gate, tmp_path, kmp_repo, monkeypatch, capsys):
    from stapel_tools.composition.kmp import vendor

    pin = vendor.load_pin()
    monkeypatch.setattr(vendor, "load_pin", lambda: {**pin, "commit": "0" * 40})
    assert gate.check_kmp(tmp_path) == 1
    assert "cannot be confirmed" in capsys.readouterr().out


# ── Unreleased pairs: pinned to the stapel-react commit their mirror came from ──

def _unreleased_repo(root: Path, entries: list) -> tuple[Path, str]:
    """A stapel-react checkout carrying an unreleased ``demo-react`` (no tag);
    returns the repo and the commit that carries *entries*."""
    _pair(root, "demo", "@stapel/demo-react", "0.0.0", entries)
    repo = root / "stapel-react"
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "demo unreleased")
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    return repo, commit


def _unreleased(mirror: list, commit: str | None) -> dict:
    info = {"package": "@stapel/demo-react", "version": "0.1.0", "released": False, "nav": mirror}
    if commit is not None:
        info["commit"] = commit
    return {"demo": info}


def test_an_unreleased_mirror_is_compared_with_its_pinned_commit_not_the_head(
    gate, tmp_path, monkeypatch, capsys
):
    """The head moving on after the pin is a notice, exactly as for a tag."""
    repo, commit = _unreleased_repo(tmp_path, [ENTRY])
    _bump_head(repo, "0.0.0", [ENTRY, SECOND])
    _registry(monkeypatch, _unreleased([ENTRY], commit))
    assert gate.check_react(tmp_path) == 0
    assert f"demo: pinned {commit[:12]}" in capsys.readouterr().out


def test_an_unreleased_mirror_that_differs_from_its_pinned_commit_fails_when_the_head_agrees(
    gate, tmp_path, monkeypatch
):
    repo, commit = _unreleased_repo(tmp_path, [ENTRY])
    _bump_head(repo, "0.0.0", [ENTRY, SECOND])
    _registry(monkeypatch, _unreleased([ENTRY, SECOND], commit))
    assert gate.check_react(tmp_path) == 1


def test_an_unreleased_pair_the_checkout_carries_with_no_pinned_commit_fails(
    gate, tmp_path, monkeypatch, capsys
):
    _unreleased_repo(tmp_path, [ENTRY])
    _registry(monkeypatch, _unreleased([ENTRY], None))
    assert gate.check_react(tmp_path) == 1
    assert "pins no source commit" in capsys.readouterr().out


def test_an_unreleased_pin_the_checkout_does_not_have_fails(gate, tmp_path, monkeypatch, capsys):
    _unreleased_repo(tmp_path, [ENTRY])
    _registry(monkeypatch, _unreleased([ENTRY], "0" * 40))
    assert gate.check_react(tmp_path) == 1
    assert "is not in" in capsys.readouterr().out


def test_every_unreleased_binding_a_published_commit_carries_is_pinned_by_full_sha():
    """An unreleased binding names its stapel-react commit by full sha (or none,
    while no published commit carries it); a released one names none."""
    import re

    from stapel_tools.composition.react.bindings import REACT_BINDINGS

    for key, binding in REACT_BINDINGS.items():
        if not binding.released and binding.source_commit is not None:
            assert re.fullmatch(r"[0-9a-f]{40}", binding.source_commit), key
    for key, binding in REACT_BINDINGS.items():
        if binding.released:
            assert binding.source_commit is None, key
