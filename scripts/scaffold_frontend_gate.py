#!/usr/bin/env python3
"""A generated project's front end installs from the registry and builds.

``check_npm_peer_graph.py`` reads the pins; this runs them, the way a client
does: generate a project, ``pnpm install`` against the registry with the
``package.json`` exactly as written (no version rewriting), then ``pnpm peers
check``, ``pnpm run build`` and ``pnpm run test``. A pin set can agree on paper
and still not compile (a missing export subpath, a changed type).

Projects: auth alone; auth + notifications + profiles; every released module
the generator offers.

    python scripts/scaffold_frontend_gate.py [--out DIR] [CASE ...]

Needs node, pnpm and the registry, so it is part of ``make release-check`` and
not of ``make check``. Exit codes: 0 every step of every case passed, 1 one did
not, 2 pnpm is not there to run it.
"""
from __future__ import annotations

import argparse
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
    ("build", ["pnpm", "run", "build"]),
    ("test", ["pnpm", "run", "test"]),
)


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
    if shutil.which("pnpm") is None:
        print("scaffold-frontend-gate: pnpm is not on PATH — nothing was checked", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as tmp:
        out = (args.out or Path(tmp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        failed = []
        for name in args.case or list(table):
            frontend = generate(name, table[name], out)
            for step, command in STEPS:
                print(f"scaffold-frontend-gate: {name}: {step}", flush=True)
                if subprocess.run(command, cwd=frontend, check=False).returncode:
                    failed.append(f"{name}: {step}")
                    break
    if failed:
        print(f"scaffold-frontend-gate: FAILED — {'; '.join(failed)}")
        return 1
    print("scaffold-frontend-gate: every generated front end installed, built and tested")
    return 0


if __name__ == "__main__":
    sys.exit(main())
