"""Deleting a project: what happens to its items, and that it stays deleted.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md#M7
"""

import sqlite3
from datetime import date
from types import SimpleNamespace

import pytest

ctk = pytest.importorskip("customtkinter")

from src.getmoredone.app_settings import AppSettings  # noqa: E402
from src.getmoredone.models import (  # noqa: E402
    ActionItem, ProjectBoard, Status, TimeBlock)
from src.getmoredone.screens import project_delete_dialog  # noqa: E402
from src.getmoredone.screens.project_boards import ProjectBoardsScreen  # noqa: E402
from src.getmoredone.screens.project_delete_dialog import (  # noqa: E402
    delete_question)
from src.getmoredone.vps_manager import VPSManager  # noqa: E402


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Fitness: Run, with five items. Diet: an untouched starter.

    Only "Old race" is finished; "Shared" is in Other too, "Week" is a Weekly
    Tactic, and "Laces" is a sub-item of "Shoes" that is not in the project.
    """
    monkeypatch.setattr(AppSettings, "get_settings_path",
                        classmethod(lambda cls: tmp_path / "settings.json"))
    vps = VPSManager(str(tmp_path / "delete.db"))
    dbm = vps.db_manager
    segment = vps.get_vision_segments_admin()[0]["name"]
    w = SimpleNamespace(vps=vps, dbm=dbm, conn=vps.db.conn, item={}, project={},
                        ape={}, cat={})
    vps.add_subsegment(segment, "Health", "#FFEE88", "", "")
    for name in ("Fitness", "Diet"):
        w.cat[name] = vps.add_category(segment, "Health", name)
        w.ape[name] = dbm.get_default_ape_for_category(w.cat[name])
    [w.starter] = [r["id"] for r in w.conn.execute(
        "SELECT id FROM project_boards WHERE annual_plan_element_id = ?",
        (w.ape["Diet"],))]
    w.conn.execute("DELETE FROM project_boards WHERE id != ?", (w.starter,))
    w.conn.commit()
    for title in ("Run", "Other"):
        w.project[title] = dbm.create_project_board(ProjectBoard(
            title=title, annual_plan_element_id=w.ape["Fitness"]))
    for title, status, kind in (
            ("Shoes", Status.OPEN, None), ("Old race", Status.COMPLETED, None),
            ("Shared", Status.OPEN, None), ("Week", Status.OPEN, "week"),
            ("Planned", Status.OPEN, None)):
        w.item[title] = dbm.create_action_item(
            ActionItem(who="me", title=title, status=status))
        if kind:
            w.conn.execute("UPDATE action_items SET item_type = ? WHERE id = ?",
                           (kind, w.item[title]))
        dbm.link_action_item_to_project_board(w.project["Run"], w.item[title])
    w.conn.execute("UPDATE action_items SET annual_plan_element_id = ? WHERE id = ?",
                   (w.ape["Diet"], w.item["Planned"]))
    dbm.link_action_item_to_project_board(w.project["Other"], w.item["Shared"])
    w.item["Laces"] = dbm.create_action_item(
        ActionItem(who="me", title="Laces", parent_id=w.item["Shoes"]))
    w.block = _block(w, "Shoes")
    yield w
    vps.close()


def _block(w, title):
    return w.dbm.create_time_block(TimeBlock(
        block_date=date.today().isoformat(), start_time="09:00",
        end_time="09:30", planned_minutes=30, item_id=w.item[title]))


def _titles(w, table="action_items"):
    return {r["title"] for r in w.conn.execute(f"SELECT title FROM {table}")}


def _blocks(w):
    return w.conn.execute("SELECT COUNT(*) FROM time_blocks").fetchone()[0]


# --------------------------------------------------------------------- data

def test_phb_m7b_plan_counts(world):
    plan = world.dbm.get_project_delete_plan(world.project["Run"])
    assert (plan["open"], plan["finished"], plan["kept"]) == (4, 1, 2)
    assert set(plan["deletable_ids"]) == {
        world.item[t] for t in ("Shoes", "Old race", "Planned")}
    assert world.dbm.get_project_delete_plan("gone") is None


def test_phb_m7c_delete_items(world):
    assert world.dbm.delete_project_board(world.project["Run"], delete_items=True)
    assert _titles(world) == {"Shared", "Week", "Laces"}
    assert world.dbm.get_action_item(world.item["Laces"]).parent_id is None
    assert "Run" not in _titles(world, "project_boards")
    assert [i.title for i in world.dbm.get_project_board_items(
        world.project["Other"])] == ["Shared"]


def test_phb_m7d_detach_items(world):
    before = _titles(world)
    assert world.dbm.delete_project_board(world.project["Run"])
    assert _titles(world) == before
    assert _blocks(world) == 1
    loose = {name: {i.title for i in world.vps.get_group_loose_items(
        category_id=world.cat[name])} for name in ("Fitness", "Diet")}
    assert loose == {"Fitness": {"Shoes", "Old race"}, "Diet": {"Planned"}}


@pytest.mark.parametrize("delete_items", [True, False])
def test_phb_m7e_all_or_nothing(world, delete_items):
    before = _titles(world)
    world.conn.execute(
        "CREATE TRIGGER refuse BEFORE DELETE ON project_boards "
        "BEGIN SELECT RAISE(ABORT, 'refused'); END")
    with pytest.raises(sqlite3.IntegrityError, match="refused"):
        world.dbm.delete_project_board(world.project["Run"], delete_items)
    assert _titles(world) == before
    assert _blocks(world) == 1
    assert len(world.dbm.get_project_board_items(world.project["Run"])) == 5
    assert world.dbm.get_action_item(
        world.item["Shoes"]).annual_plan_element_id is None


def test_phb_m7f_item_with_time_blocks(world):
    _block(world, "Planned")
    world.dbm.delete_action_item(world.item["Shoes"])
    assert "Shoes" not in _titles(world)
    assert _blocks(world) == 1, "only the deleted item's block goes"


# ------------------------------------------------------------------- screen

@pytest.fixture
def screen(world):
    try:
        root = ctk.CTk()
    except Exception as exc:  # pragma: no cover - headless CI guard
        pytest.skip(f"No GUI display available: {exc}")
    root.withdraw()
    made = ProjectBoardsScreen(root, world.dbm, SimpleNamespace(vps_manager=world.vps))
    root.update_idletasks()
    yield made
    root.destroy()


def _buttons(widget):
    found = {}
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton):
            found[child.cget("text")] = child
        found.update(_buttons(child))
    return found


def _trash(screen, board_id):
    _buttons(screen._card_frames[board_id])[screen.ICON_DELETE].invoke()


def _answer(monkeypatch, screen, text):
    """Press a button on the dialog instead of waiting for the user."""
    monkeypatch.setattr(
        screen, "wait_window", lambda dialog: _buttons(dialog)[text].invoke())


def test_phb_m7a_deleted_project_stays_deleted(screen, world, monkeypatch):
    asked = []
    answers = iter([False, True])
    monkeypatch.setattr(
        project_delete_dialog.messagebox, "askyesno",
        lambda _title, text, **_kw: asked.append(text) or next(answers))
    _trash(screen, world.starter)
    assert world.starter in screen._card_frames, "No changes nothing"
    _trash(screen, world.starter)
    screen.refresh()
    assert {r["title"] for r in screen.board_rows} == {"Run", "Other"}
    assert "no action items" in asked[0]
    assert screen.status_label.cget("text").startswith("Deleted ")


@pytest.mark.parametrize("button, left, notice", [
    ("Delete project and items", {"Shared", "Week", "Laces"},
     "Deleted Run. 3 action items deleted. 2 action items kept."),
    ("Detach items, then delete project",
     {"Shoes", "Old race", "Shared", "Week", "Planned", "Laces"},
     "Deleted Run. 5 action items kept."),
    ("Cancel", None, ""),
])
def test_phb_m7b_dialog_choices(screen, world, monkeypatch, button, left, notice):
    before = _titles(world)
    _answer(monkeypatch, screen, button)
    _trash(screen, world.project["Run"])
    assert _titles(world) == (left or before)
    assert (world.project["Run"] in screen._card_frames) == (button == "Cancel")
    assert screen.status_label.cget("text") == notice


def test_phb_m7b_question_states_the_counts(world):
    text = delete_question(world.dbm.get_project_delete_plan(world.project["Run"]))
    for fact in ("5 action items", "4 open, 1 finished", "2 items will be kept"):
        assert fact in text


def test_phb_m7e_failure_is_reported(screen, world, monkeypatch):
    _answer(monkeypatch, screen, "Delete project and items")
    world.conn.execute(
        "CREATE TRIGGER refuse BEFORE DELETE ON project_boards "
        "BEGIN SELECT RAISE(ABORT, 'refused'); END")
    _trash(screen, world.project["Run"])
    assert "nothing was changed: refused" in screen.status_label.cget("text")
    assert world.project["Run"] in screen._card_frames
    assert "Shoes" in _titles(world)
