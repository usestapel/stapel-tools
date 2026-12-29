"""What a generated project pins: our npm packages exactly, billing below the
skipped release."""
import json
import re
from pathlib import Path

import pytest

from stapel_tools.create_project import STAPEL_LIBS, create_project

_EXACT = re.compile(r"^\d+\.\d+\.\d+$")

EVERY_MODULE = [k for k, v in STAPEL_LIBS.items()
                if not v["required"] and v.get("released", True)]


def _generate(tmp_path, modules):
    create_project(name="pins", project_type="monolith", title="Pins",
                   url="https://x.example", company_name="Acme",
                   company_email="a@acme.example", modules=modules,
                   output_dir=tmp_path, use_submodules=False, init_git=False)
    return tmp_path / "pins"


@pytest.mark.parametrize("modules", [[], ["auth"], EVERY_MODULE],
                         ids=["core", "auth", "every-module"])
def test_our_npm_packages_are_exact(tmp_path, modules):
    """A caret on 0.x floats over patches, and a patch may raise its core peer
    floor past the pinned minor: the generated front end stops building."""
    manifest = json.loads(
        (_generate(tmp_path, modules) / "frontend" / "package.json").read_text())
    ours = {name: spec
            for section in ("dependencies", "devDependencies")
            for name, spec in manifest.get(section, {}).items()
            if name.startswith("@stapel/")}
    assert ours
    assert {n: s for n, s in ours.items() if not _EXACT.match(s)} == {}


def test_billing_stays_below_the_skipped_release(tmp_path):
    project = _generate(tmp_path, ["auth", "billing"])
    lines = [line for path in project.rglob("requirements*.txt")
             for line in path.read_text().splitlines()
             if line.startswith("stapel-billing")]
    assert lines
    assert all(line.endswith(",<0.30") for line in lines), lines


def test_the_front_end_gate_tells_a_network_failure_from_a_red_build(tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import scaffold_frontend_gate as gate

    def step(name: str, output: str) -> str:
        code = f"import sys; print({output!r}); sys.exit(1)"
        return gate.run_step(name, [sys.executable, "-c", code], tmp_path)

    assert step("install", "ERR_PNPM_META_FETCH_FAIL  GET https://r/x: ECONNRESET") == "network"
    assert step("npm install", "npm error code ENOTFOUND") == "network"
    assert step("install", "ERR_PNPM_NO_MATCHING_VERSION  No matching version") == "red"
    # A build that merely prints such a word is still a red build.
    assert step("build", "src/x.ts: error TS2307: ETIMEDOUT") == "red"
