#!/usr/bin/env python3
"""Every version the registry pins exists on its index: PyPI and npm.

``check_pypi_pins.py`` asks whether a PyPI pin is current and
``check_npm_peer_graph.py`` whether the npm pins agree. This asks the plain
question for ALL of them at once: does each pin resolve? A pin that does not
is a generated project that cannot install.

* IDX001: a PyPI pin (``STAPEL_LIBS``) is not on PyPI, or is yanked. Rows
  marked ``released: False`` and ``ahead_of_pypi`` are asked too.
* IDX002: an npm range the scaffold writes matches nothing on npm.

A React pair marked ``released: False`` has no npm version: the scaffold
installs nothing from npm for it. Such pairs are listed as held back, never
counted as checked; ``check_unreleased_pairs.py`` fails once npm serves one.

Network and npm required, so this is a target of its own (``make index-check``)
and not part of ``make check``. It never skips: an index that cannot be asked
is exit 2.

Exit codes: 0 every pin resolves, 1 at least one does not, 2 no answer.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]

from check_npm_peer_graph import declarations, pinned_specs  # noqa: E402
from check_pypi_pins import _released_versions, _yank_reason, distribution  # noqa: E402


def npm_versions(package: str, spec: str, attempts: int = 3) -> list[str]:
    """The published versions of *package* that *spec* admits. An index that
    does not answer is asked again, as for PyPI."""
    for attempt in range(1, attempts + 1):
        try:
            return _ask_npm(package, spec)
        except ConnectionError:
            if attempt == attempts:
                raise
        time.sleep(2 * attempt)
    raise ValueError("attempts must be positive")


def _ask_npm(package: str, spec: str) -> list[str]:
    try:
        proc = subprocess.run(["npm", "view", f"{package}@{spec}", "version", "--json"],
                              capture_output=True, text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ConnectionError(f"npm view {package}: {type(exc).__name__}") from exc
    if proc.returncode:
        if "E404" in proc.stdout + proc.stderr:
            return []
        raise ConnectionError(f"npm view {package}: exit {proc.returncode}")
    try:
        found = json.loads(proc.stdout) if proc.stdout.strip() else []
    except ValueError:
        raise ConnectionError(f"npm view {package}: the answer is not JSON") from None
    found = [found] if isinstance(found, str) else found
    if not isinstance(found, list):
        raise ConnectionError(f"npm view {package}: the answer is not a list of versions")
    return found


def main() -> int:
    from stapel_tools.create_project import FRONTEND_REACT_LIBS, STAPEL_LIBS

    errors, pypi, npm = [], 0, 0
    try:
        for key, info in STAPEL_LIBS.items():
            if not info.get("pin"):
                continue
            pypi += 1
            name = distribution(info)
            if info["pin"] not in _released_versions(name):
                reason = _yank_reason(name, info["pin"])
                state = "not on PyPI" if reason is None else (
                    f"yanked on PyPI ({reason or 'no reason given'})")
                errors.append(f"IDX001 {key}: {name}=={info['pin']} is {state}")
        for package, specs in sorted(pinned_specs(declarations()).items()):
            for spec, sources in sorted(specs.items()):
                npm += 1
                if not npm_versions(package, spec):
                    errors.append(f"IDX002 {package}@{spec} is not on npm ({', '.join(sources)})")
    except (ConnectionError, json.JSONDecodeError) as exc:
        print(f"check-registry-index: no answer, nothing is proven ({exc})", file=sys.stderr)
        return 2
    for key, row in FRONTEND_REACT_LIBS.items():
        if row.get("released", True) is False:
            print(f"held back: {row['package']} (pair {key!r}) is not installed from npm")
    for line in errors:
        print(line)
    print(f"check-registry-index: {pypi} PyPI pins and {npm} npm pins asked, "
          f"{len(errors)} do not resolve")
    if not pypi or not npm:
        print("check-registry-index: the registry yielded no pins", file=sys.stderr)
        return 2
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
