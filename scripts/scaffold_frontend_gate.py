#!/usr/bin/env python3
"""A generated project's front end installs from the registry and builds.

``check_npm_peer_graph.py`` reads the pins; this runs them, the way a client
does: generate a project, ``pnpm install`` against the registry with the
``package.json`` exactly as written (no version rewriting), then ``pnpm peers
check``, lint, build and test; then again with npm, which a project's CI and
image may use. A pin set can agree on paper
and still not compile (a missing export subpath, a changed type).

Projects: auth alone; auth + notifications + profiles; every released module
the generator offers.

    python scripts/scaffold_frontend_gate.py [--out DIR] [CASE ...]

Needs node, pnpm and the registry, so it is part of ``make release-check`` and
not of ``make check``. Exit codes: 0 every step of every case passed, 1 one did
not, 2 nothing was measured (no pnpm or npm, or an install that never reached
the registry). A network failure is not a red build.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

#: The steps run in ``frontend/``, in order; the first red one ends its case.
STEPS = (
    ("install", ["pnpm", "install", "--no-frozen-lockfile"]),
    ("peers", ["pnpm", "peers", "check"]),
    ("lint", ["pnpm", "run", "lint"]),
    ("build", ["pnpm", "run", "build"]),
    ("test", ["pnpm", "run", "test"]),
    ("npm install", ["npm", "install", "--no-audit", "--no-fund", "--no-package-lock"]),
    ("npm build", ["npm", "run", "build"]),
)

#: What pnpm and npm print when the registry was not reached.
_NETWORK = re.compile(
    r"ERR_PNPM_(META_)?FETCH_(FAIL|5\d\d|429)|ERR_SOCKET_TIMEOUT|ECONNRESET|ECONNREFUSED"
    r"|ENOTFOUND|ETIMEDOUT|EAI_AGAIN|ERR_PNPM_TARBALL_FETCH|npm error network"
    r"|request to https?://\S+ failed|npm (error|ERR!) code E(500|502|503|504|429)\b")


def run_step(step: str, command: list[str], cwd: Path) -> str:
    """"ok", "red", or "network" for an install the registry never answered."""
    if step == "npm install":
        shutil.rmtree(cwd / "node_modules", ignore_errors=True)
    result = subprocess.run(command, cwd=cwd, check=False, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout, flush=True)
    if not result.returncode:
        return "ok"
    if step.endswith("install") and _NETWORK.search(result.stdout):
        return "network"
    return "red"


def cases() -> dict[str, list[str]]:
    from stapel_tools.create_project import STAPEL_LIBS

    every = [k for k, v in STAPEL_LIBS.items()
             if not v["required"] and v.get("released", True)]
    return {
        "auth": ["auth"],
        "accounts": ["auth", "notifications", "profiles"],
        "every-module": every,
    }


def generate(name: str, modules: list[str], out: Path) -> Path:
    from stapel_tools.create_project import create_project

    slug = f"gate-{name}"
    shutil.rmtree(out / slug, ignore_errors=True)
    create_project(name=slug, project_type="monolith", title=slug,
                   url="https://gate.example", company_name="Acme",
                   company_email="hi@gate.example", modules=modules,
                   output_dir=out, use_submodules=False, init_git=False)
    return out / slug / "frontend"


def main(argv: list[str] | None = None) -> int:
    table = cases()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("case", nargs="*", help=f"default: all of {', '.join(table)}")
    parser.add_argument("--out", type=Path, help="keep the generated projects here")
    args = parser.parse_args(argv)
    unknown = [c for c in args.case if c not in table]
    if unknown:
        parser.error(f"unknown case(s): {', '.join(unknown)}")
    for tool in ("pnpm", "npm"):
        if shutil.which(tool) is None:
            print(f"scaffold-frontend-gate: {tool} is not on PATH — nothing was checked",
                  file=sys.stderr)
            return 2

    with tempfile.TemporaryDirectory() as tmp:
        out = (args.out or Path(tmp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        failed, unmeasured = [], []
        for name in args.case or list(table):
            frontend = generate(name, table[name], out)
            for step, command in STEPS:
                print(f"scaffold-frontend-gate: {name}: {step}", flush=True)
                outcome = run_step(step, command, frontend)
                if outcome != "ok":
                    (failed if outcome == "red" else unmeasured).append(f"{name}: {step}")
                    break
    if failed:
        print(f"scaffold-frontend-gate: FAILED — {'; '.join(failed)}")
        return 1
    if unmeasured:
        print("scaffold-frontend-gate: NOT MEASURED, the registry was not reached — "
              + "; ".join(unmeasured))
        return 2
    print("scaffold-frontend-gate: every generated front end installed, built and tested")
    return 0


if __name__ == "__main__":
    sys.exit(main())
