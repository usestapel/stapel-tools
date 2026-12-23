"""``scripts/check_registry_index.py``: every registry pin resolves on its index.

The network run is ``make index-check``; here the indexes are fakes."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_registry_index as gate  # noqa: E402

from stapel_tools.create_project import FRONTEND_REACT_LIBS, STAPEL_LIBS  # noqa: E402

HELD = {k for k, v in FRONTEND_REACT_LIBS.items() if v.get("released", True) is False}


@pytest.fixture
def indexes(monkeypatch):
    """Both indexes serve everything, except what a test removes."""
    absent: set[str] = set()
    pins = {gate.distribution(i): i["pin"] for i in STAPEL_LIBS.values() if i.get("pin")}
    monkeypatch.setattr(gate, "_released_versions",
                        lambda name: [] if name in absent else [pins[name]])
    monkeypatch.setattr(gate, "_yank_reason", lambda name, version: None)
    monkeypatch.setattr(gate, "npm_versions",
                        lambda package, spec: [] if package in absent else ["1.0.0"])
    return absent


def test_all_present(indexes, capsys):
    assert gate.main() == 0
    out = capsys.readouterr().out
    assert "0 do not resolve" in out
    for key in HELD:
        assert f"held back: {FRONTEND_REACT_LIBS[key]['package']}" in out


@pytest.mark.parametrize(("name", "code"), [
    ("stapel-chat", "IDX001"), ("stapel-feed", "IDX001"),
    ("@stapel/chat-react", "IDX002"), ("vite", "IDX002")])
def test_one_missing_pin_fails(indexes, capsys, name, code):
    indexes.add(name)
    assert gate.main() == 1
    out = capsys.readouterr().out
    assert f"{code} " in out and "yanked" not in out


@pytest.mark.parametrize(("reason", "shown"), [("broken wheel", "broken wheel"),
                                               ("", "no reason given")])
def test_a_yanked_pin_is_called_yanked(indexes, monkeypatch, capsys, reason, shown):
    indexes.add("stapel-chat")
    monkeypatch.setattr(gate, "_yank_reason", lambda name, version: reason)
    assert gate.main() == 1
    assert f"is yanked on PyPI ({shown})" in capsys.readouterr().out


@pytest.mark.parametrize("empty", ["pypi", "npm"])
def test_no_pins_is_not_a_pass(indexes, monkeypatch, capsys, empty):
    if empty == "npm":
        monkeypatch.setattr(gate, "pinned_specs", lambda declared: {})
    else:
        monkeypatch.setattr("stapel_tools.create_project.STAPEL_LIBS", {})
    assert gate.main() == 2
    assert "yielded no pins" in capsys.readouterr().err


def test_no_answer_is_not_a_pass(indexes, monkeypatch):
    def down(name):
        raise ConnectionError("down")

    monkeypatch.setattr(gate, "_released_versions", down)
    assert gate.main() == 2


def test_an_answer_that_is_not_json_is_no_answer(indexes, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(gate, "_released_versions", lambda name: json.loads("<html>"))
    assert gate.main() == 2


@pytest.fixture
def pauses(monkeypatch):
    seen: list[int] = []
    monkeypatch.setattr(gate.time, "sleep", seen.append)
    return seen


@pytest.mark.parametrize(("code", "stdout", "stderr", "expected"), [
    (0, '"1.2.3"', "", ["1.2.3"]), (0, '["1.2.3", "1.2.4"]', "", ["1.2.3", "1.2.4"]),
    (0, "", "", []), (1, "", "npm error code E404", []), (1, "", "npm error code ENOTFOUND", None),
    (0, "<html>", "", None), (0, '{"error": {}}', "", None)])
def test_what_npm_answers(monkeypatch, pauses, code, stdout, stderr, expected):
    monkeypatch.setattr(gate.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, code, stdout, stderr))
    if expected is None:
        with pytest.raises(ConnectionError):
            gate.npm_versions("@stapel/x", "^1.0.0")
        assert pauses == [2, 4]
    else:
        assert gate.npm_versions("@stapel/x", "^1.0.0") == expected
        assert pauses == []


def test_npm_is_asked_again(monkeypatch, pauses):
    answers = iter([(1, ""), (0, "<html>"), (0, '"1.2.3"')])
    monkeypatch.setattr(gate.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, *next(answers), ""))
    assert gate.npm_versions("@stapel/x", "^1.0.0") == ["1.2.3"]
    assert pauses == [2, 4]


def test_a_held_pair_is_never_an_npm_dependency():
    """Until npm serves them, no project gets a dependency on these two."""
    assert {"feed", "reservations"} <= HELD
    held = {FRONTEND_REACT_LIBS[k]["package"] for k in HELD}
    assert not held & {package for package, _, _ in gate.declarations()}


def test_ci_runs_it():
    assert "make -C \"$GITHUB_WORKSPACE\" index-check" in (
        ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
