"""CONFIG.MD parse -> render keeps a well-formed row byte-for-byte.

The cell parser used to strip backticks off both ends of every cell, so a
Purpose that opens with a code span (`` `prod.py` — ... ``) came back without
its opening backtick, and a Default written as a code span came back bare.
"""
import subprocess
import sys

import pytest

from stapel_tools.config_manifest import (
    parse_config_md,
    regenerate_config_md,
    render_config_md,
)

_PREAMBLE = """\
# CONFIG.MD — {title}

Generated config registry (static-scaffold-and-config.md §2): one row
per key, its source (`env` = process environment; `vault` = the
`stapel_core.secrets` provider seam; `settings` = a declared, non-secret
constant that belongs in code, e.g. a rate card), purpose, whether it is
required, and its default. `get_config(key)` routes reads here; the
`config-lint` gate (CFG000-CFG007) keeps this file and the settings in sync.

"""
_HEAD = "| Key | Source | Purpose | Required | Default |\n|-----|--------|---------|----------|---------|\n"

ROWS = [
    # the reported shapes: Purpose opens with a code span
    '| STAPEL_ACTION_TRANSPORT | env | `STAPEL_COMM["ACTION_TRANSPORT"]` — where actions travel | no | bus |',
    "| DEBUG_FLAG | env | `prod.py` — set in production only | no |  |",
    "| DEBUG_DEV | env | `dev.py` — set in development only | no |  |",
    '| CHAT_LIMIT | env | `STAPEL_CHAT["LIMIT"]` — message cap | no | 10 |',
    # Purpose that is entirely one code span, and ones that end in a span
    "| ONLY_SPAN | env | `STAPEL_X[\"Y\"]` | no |  |",
    "| ENDS_SPAN | env | read from `os.environ` | no |  |",
    "| BOTH_ENDS | env | `a` and then `b` | no |  |",
    "| MID_SPANS | env | the `a` and `b` knobs | no |  |",
    # escaped pipes in Purpose and Default
    "| PIPE_PURPOSE | env | one \\| the other, or `a \\| b` | no | x \\| y |",
    # Default decorated or spelled as a placeholder
    "| DEFAULT_SPAN | settings | a tuple | no | `(\"avatar\",)` |",
    "| DEFAULT_NUM | env | a number | no | `4096` |",
    "| DEFAULT_TWO_SPANS | env | pair | no | `a` / `b` |",
    "| DEFAULT_DASH | env | no default | no | — |",
    "| DEFAULT_EMPTY_WORD | env | no default | no | (empty) |",
    # decorated Key / Source / Required
    "| `KEY_SPAN` | `env` | decorated cells | `yes` |  |",
    "| REQUIRED_TRUE | env | spelled out | true |  |",
    "| REQUIRED_YES | vault | needed | yes |  |",
]


def _doc(rows, owner="project", title="svc-example"):
    return _PREAMBLE.format(title=title) + f"## {owner}\n\n" + _HEAD + "\n".join(rows) + "\n"


@pytest.mark.parametrize("row", ROWS)
def test_row_survives_parse_render(row):
    # The renderer's own heading/preamble is irrelevant: only the row matters.
    source = _doc([row])
    entries = parse_config_md(source)
    assert render_config_md(entries, title="CONFIG.MD — svc-example") == source


def test_all_rows_survive_together():
    source = _doc(ROWS)
    assert render_config_md(parse_config_md(source), title="CONFIG.MD — svc-example") == source


def test_purpose_keeps_both_backticks_in_the_parsed_value():
    (entry,) = parse_config_md(_doc([ROWS[0]]))
    assert entry.purpose.startswith('`STAPEL_COMM["ACTION_TRANSPORT"]` — ')
    (entry,) = parse_config_md(_doc([ROWS[4]]))
    assert entry.purpose == '`STAPEL_X["Y"]`'


def test_parsed_values_still_drop_decoration():
    by_key = {e.key: e for e in parse_config_md(_doc(ROWS))}
    assert by_key["KEY_SPAN"].source == "env"
    assert by_key["KEY_SPAN"].required is True
    assert by_key["DEFAULT_NUM"].default == "4096"
    assert by_key["DEFAULT_DASH"].default is None
    assert by_key["DEFAULT_TWO_SPANS"].default == "`a` / `b`"


def test_edited_entry_is_rendered_from_its_new_value():
    (entry,) = parse_config_md(_doc(["| KEY_SPAN | env | p | no | `1` |"]))
    entry.default = "2"
    entry.required = True
    out = render_config_md([entry])
    assert "| KEY_SPAN | env | p | yes | 2 |" in out


def _lib_workspace(tmp_path, rows):
    ws = tmp_path / "ws"
    lib = ws / "stapel-example"
    lib.mkdir(parents=True)
    (lib / "CONFIG.MD").write_text(
        "# CONFIG.MD\n\n## stapel-example\n\n" + _HEAD + "\n".join(rows) + "\n",
        encoding="utf-8",
    )
    return ws


def test_regeneration_keeps_lib_and_project_rows(tmp_path):
    lib_rows = [ROWS[0], ROWS[9], ROWS[12]]
    ws = _lib_workspace(tmp_path, lib_rows)
    proj = tmp_path / "svc-example"
    proj.mkdir()
    source = (
        _PREAMBLE.format(title="svc-example")
        + "## stapel-example\n\n" + _HEAD + "\n".join(lib_rows) + "\n\n"
        + "## project\n\n" + _HEAD + "\n".join([ROWS[1], ROWS[4], ROWS[13]]) + "\n"
    )
    (proj / "CONFIG.MD").write_text(source, encoding="utf-8")
    text, missing = regenerate_config_md(proj, workspace_root=ws)
    assert missing == []
    assert text == source
    # a second pass over the output changes nothing
    (proj / "CONFIG.MD").write_text(text, encoding="utf-8")
    assert regenerate_config_md(proj, workspace_root=ws)[0] == text


def test_cli_is_idempotent_and_check_passes_on_a_correct_file(tmp_path):
    proj = tmp_path / "svc-example"
    proj.mkdir()
    source = _doc([ROWS[0], ROWS[1], ROWS[2], ROWS[3], ROWS[4]])
    path = proj / "CONFIG.MD"
    path.write_text(source, encoding="utf-8")

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "stapel_tools.config_manifest", str(proj), "--libs", *args],
            capture_output=True, text=True,
        )

    check = run("--check")
    assert check.returncode == 0, check.stderr
    for _ in range(2):
        assert run().returncode == 0
        assert path.read_text(encoding="utf-8") == source
