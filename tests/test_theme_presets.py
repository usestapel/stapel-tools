"""--theme: every preset (and the default) passes @stapel/tokens' own
contrast gate, and the embedded default is the package's theme.default.json."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from stapel_tools._theme_presets import (
    DEFAULT_THEME,
    THEME_PRESETS,
    TOKENS_VERSION,
    render_theme_json,
)
from stapel_tools.create_project import create_project

# The sibling stapel-react checkout: `${SIBLING_ROOT:-..}`, the convention the
# nav gate uses. CI checks it out under SIBLING_ROOT; when that variable is
# set, a missing checkout is a failure, not a skip.
_SIBLING_ROOT = os.environ.get("SIBLING_ROOT")
_REACT = Path(_SIBLING_ROOT or Path(__file__).resolve().parents[2]) / "stapel-react"
_TOKENS = _REACT / "packages" / "tokens"
_BIN = _TOKENS / "bin" / "stapel-tokens.mjs"


def _need_sibling():
    if (_TOKENS / "theme.default.json").exists():
        return
    if _SIBLING_ROOT:
        pytest.fail(f"SIBLING_ROOT={_SIBLING_ROOT} has no stapel-react checkout")
    pytest.skip("no sibling stapel-react checkout")


def test_default_theme_is_the_packages_own():
    """Compared with the file at the PINNED release's tag, not the moving head:
    an unreleased edit on stapel-react main is not what a project installs."""
    _need_sibling()
    tag = f"@stapel/tokens@{TOKENS_VERSION}"
    out = subprocess.run(
        ["git", "-C", str(_REACT), "show", f"{tag}:packages/tokens/theme.default.json"],
        capture_output=True, text=True,
    )
    assert out.returncode == 0, f"{tag} not readable in {_REACT}: {out.stderr}"
    shipped = json.loads(out.stdout)
    shipped.pop("_comment", None)
    assert DEFAULT_THEME == shipped


@pytest.mark.parametrize("preset", list(THEME_PRESETS))
def test_preset_passes_the_tokens_contrast_gate(preset, tmp_path):
    if not _BIN.exists() or shutil.which("node") is None:
        pytest.skip("needs node and the sibling @stapel/tokens bin")
    theme = tmp_path / "stapel.theme.json"
    theme.write_text(render_theme_json("App", preset))
    out = subprocess.run(
        ["node", str(_BIN), "--theme", str(theme), "--out", str(tmp_path / "out"),
         "--targets", "core"],
        capture_output=True, text=True,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "validation error" not in out.stdout + out.stderr


def test_preset_swaps_only_the_brand_ramp():
    default = json.loads(render_theme_json("App"))
    ocean = json.loads(render_theme_json("App", "ocean"))
    assert ocean["ramps"]["brand"] == THEME_PRESETS["ocean"]
    assert ocean["core"] == default["core"]
    assert "ocean" in ocean["_comment"]


def test_theme_path_is_copied(tmp_path):
    host = tmp_path / "mine.json"
    host.write_text(json.dumps({"ramps": {"brand": THEME_PRESETS["forest"]}}))
    assert json.loads(render_theme_json("App", str(host))) == {
        "ramps": {"brand": THEME_PRESETS["forest"]},
    }


def test_unknown_theme_refused():
    with pytest.raises(ValueError):
        render_theme_json("App", "neon")


def test_generated_project_writes_the_chosen_preset(tmp_path):
    create_project(
        name="app", project_type="monolith", title="App", url="https://app.example",
        company_name="Acme", company_email="hi@app.example", modules=["core"],
        output_dir=tmp_path, use_submodules=False, init_git=False, theme="crimson",
    )
    theme = json.loads((tmp_path / "app" / "frontend" / "stapel.theme.json").read_text())
    assert theme["ramps"]["brand"] == THEME_PRESETS["crimson"]
