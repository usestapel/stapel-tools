#!/usr/bin/env python3
"""Regenerate ``data/gdpr-owners.json`` from the released libraries.

``STAPEL_GDPR["DATA_OWNERS"]`` is read from what each selected library declares.
A generator installed on its own has no library to read, so the answer ships
with stapel-tools: for every registry pin that is on PyPI, the owners its wheel
declares (an empty list is a library that owns no personal data; a library with
no row is one the generator refuses to guess about). Run after moving a pin:

    python scripts/export_gdpr_owners.py            # rewrite the file
    python scripts/export_gdpr_owners.py --check    # 1 when it is out of date
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _get(url: str, attempts: int = 4) -> bytes:
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, OSError):
            if attempt == attempts:
                raise
            time.sleep(attempt * 2)
    raise AssertionError("unreachable")


def _wheel(name: str, version: str) -> bytes | None:
    """The released wheel of *name*, or None when PyPI has no such release."""
    try:
        document = json.loads(_get(f"https://pypi.org/pypi/{name}/{version}/json"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    urls = [f["url"] for f in document["urls"] if f["filename"].endswith(".whl")]
    return _get(urls[0]) if urls else None


def build() -> dict:
    from stapel_tools import _gdpr_owners as owners
    from stapel_tools.create_project import STAPEL_LIBS

    modules: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key, info in sorted(STAPEL_LIBS.items()):
            if key == owners.GDPR_HOST:
                continue
            name = info["repo"].rstrip("/").split("/")[-1].removesuffix(".git")
            wheel = _wheel(name, info["pin"])
            if wheel is None:
                continue
            unpacked = root / "unpacked" / key
            zipfile.ZipFile(io.BytesIO(wheel)).extractall(unpacked)
            (unpacked / owners._package_name(key)).rename(root / f"stapel-{key}")
            modules[key] = {"version": info["pin"], "owners": [
                {"owner": d.owner, "subject_types": list(d.subject_types),
                 "via": d.via, "decl": d.decl}
                for d in owners.read_owner_declarations(key, root)
            ]}
    return {"modules": modules}


def render(data: dict) -> str:
    return json.dumps(data, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="compare, do not write")
    args = parser.parse_args(argv)
    from stapel_tools._gdpr_owners import SHIPPED

    text = render(build())
    if args.check:
        if SHIPPED.is_file() and SHIPPED.read_text(encoding="utf-8") == text:
            print("gdpr-owners: the shipped list equals the released libraries")
            return 0
        print("gdpr-owners: data/gdpr-owners.json is out of date — run "
              "python scripts/export_gdpr_owners.py")
        return 1
    SHIPPED.write_text(text, encoding="utf-8")
    print(f"gdpr-owners: wrote {SHIPPED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
