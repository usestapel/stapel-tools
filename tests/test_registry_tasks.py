"""The ``tasks`` brick: the board list and one board, delivered by
``@stapel/tasks-react``."""
import json

from stapel_tools import _frontend_templates as F
from stapel_tools.composition.react.registry import FRONTEND_REACT_LIBS
from stapel_tools.create_project import STAPEL_LIBS, create_project

TASKS_VERSION_FLOOR = (0, 4, 0)


def _v(text):
    return tuple(int(p) for p in text.split("."))


def test_the_pair_is_registered_with_its_published_nav():
    pair = FRONTEND_REACT_LIBS["tasks"]
    assert pair["package"] == "@stapel/tasks-react"
    assert _v(pair["version"]) >= TASKS_VERSION_FLOOR
    assert "embeds" not in pair
    boards, board = pair["nav"]
    assert (boards["id"], boards["labelKey"], boards["icon"], boards["route"]["path"],
            boards["menuVisibleDefault"], boards["order"]) == (
        "tasks.boards", "tasks.nav.boards", "ProfileOutlined", "tasks", True, 30)
    assert (board["id"], board["labelKey"], board["icon"], board["route"]["path"],
            board["menuVisibleDefault"], board["order"]) == (
        "tasks.board", "tasks.nav.board", "AppstoreOutlined", "tasks/:boardId", False, 31)
    for entry in (boards, board):
        assert entry["placement"] == {"level": "top"}
        assert entry["requiresAuth"] is True
        assert entry["surface"] == "member"
    assert STAPEL_LIBS["tasks"]["pin"].startswith("0.5.")  # the pair's contract


def test_a_generated_project_mounts_both_screens(tmp_path):
    create_project(
        name="app", project_type="monolith", title="App", url="https://x.dev",
        company_name="X", company_email="x@x.dev", modules=["auth", "tasks"],
        output_dir=tmp_path, use_submodules=False, init_git=False,
    )
    frontend = tmp_path / "app" / "frontend"
    deps = json.loads((frontend / "package.json").read_text())["dependencies"]
    assert deps["@stapel/tasks-react"] == f"^{FRONTEND_REACT_LIBS['tasks']['version']}"
    assert "antd" in deps
    pages = frontend / "src" / "pages"
    assert "onOpenBoard={(id) => navigate(id)}" in (pages / "TaskBoardsPage.tsx").read_text()
    sources = "".join(p.read_text() for p in sorted((frontend / "src").rglob("*.tsx")))
    assert "<TaskBoardsPage />" in sources
    assert "<KanbanBoard boardId={" in sources
    assert F.NAV_ENTRY_MOUNTS["tasks.board"] == {"route_params": {"boardId": "string"}}
