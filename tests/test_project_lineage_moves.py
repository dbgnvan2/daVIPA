"""Moving a Category to another SubSegment, and a project to another Category.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md#M8
"""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from src.getmoredone.models import ActionItem, ProjectBoard
from src.getmoredone.vps_manager import VPSManager

#: A week inside this year, whatever year the suite runs in: a task is filed
#: to the plan element of its week's year, and the fixtures make this year's.
MONDAY = date(date.today().year, 6, 15)
MONDAY -= timedelta(days=MONDAY.weekday())


@pytest.fixture
def world(tmp_path):
    """Health holds Fitness and Diet; Work holds Admin. All in one Segment."""
    vps = VPSManager(str(tmp_path / "moves.db"))
    names = [s["name"] for s in vps.get_vision_segments_admin()]
    w = SimpleNamespace(vps=vps, dbm=vps.db_manager, conn=vps.db.conn,
                        segment=names[0], other_segment=names[1],
                        sub={}, cat={}, ape={})
    for name in ("Health", "Work"):
        w.sub[name] = vps.add_subsegment(w.segment, name)
    for sub, name in (("Health", "Fitness"), ("Health", "Diet"), ("Work", "Admin")):
        w.cat[name] = vps.add_category(w.segment, sub, name)
        w.ape[name] = w.dbm.get_default_ape_for_category(w.cat[name])
    yield w
    vps.close()


def _move(w, category, subsegment_id, name=None):
    return w.vps.update_vision_category(
        w.cat[category], name or category, "#123456", "what", "why",
        subsegment_id=subsegment_id)


def _dump(conn):
    """Every table a move writes to."""
    return {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY id")]
            for t in ("vision_categories", "vision_elements",
                      "annual_vision_elements", "annual_plan_elements",
                      "annual_initiatives", "project_boards", "action_items")}


# --------------------------------------------------------- M8.A, M8.B: Category

def test_phb_m8a_move_keeps_everything_attached(world):
    w = world
    w.vps.create_annual_records_from_vision_element(
        date.today().year + 1,
        w.conn.execute("SELECT id FROM vision_elements WHERE category_id = ?",
                       (w.cat["Fitness"],)).fetchone()["id"])
    run = w.dbm.create_project_board(ProjectBoard(
        title="Run", annual_plan_element_id=w.ape["Fitness"]))
    task = w.dbm.create_action_item(ActionItem(
        who="me", title="Shoes", annual_plan_element_id=w.ape["Fitness"]))

    assert _move(w, "Fitness", w.sub["Work"], name="Exercise") is True

    [group] = [g for g in w.vps.get_category_groups(w.sub["Work"])
               if g["id"] == w.cat["Fitness"]]
    assert (group["name"], group["subsegment_name"], group["color_hex"],
            group["description"], group["vision_text"]) == (
        "Exercise", "Work", "#123456", "what", "why")
    key = f"{w.segment}|Work|Exercise"
    for table in ("annual_plan_elements", "annual_vision_elements"):
        rows = [tuple(r) for r in w.conn.execute(
            f"SELECT a.subsegment_name, a.category_name, a.key_field "
            f"FROM {table} a JOIN vision_elements ve ON ve.id = a.vision_element_id "
            "WHERE ve.category_id = ?", (w.cat["Fitness"],))]
        assert rows == [("Work", "Exercise", key)] * 2, table
    element = w.conn.execute(
        "SELECT subsegment_id, key_field FROM vision_elements WHERE category_id = ?",
        (w.cat["Fitness"],)).fetchone()
    assert tuple(element) == (w.sub["Work"], key)

    boards = {b["id"]: b for b in w.dbm.get_project_boards()}
    assert boards[run]["subsegment_id"] == w.sub["Work"]
    assert boards[run]["title"] == "Run"
    # The untouched starter keeps its derived title, so it is still a starter.
    assert key in {b["title"] for b in boards.values()}
    assert w.dbm.get_action_item(task).annual_plan_element_id == w.ape["Fitness"]
    assert w.conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_phb_m8b_a_taken_name_is_refused(world):
    w = world
    w.vps.add_category(w.segment, "Work", "fitness")
    before = _dump(w.conn)
    with pytest.raises(ValueError, match="already exists in Work"):
        _move(w, "Fitness", w.sub["Work"])
    assert _dump(w.conn) == before


def test_phb_m8b_another_segment_is_refused(world):
    w = world
    away = w.vps.add_subsegment(w.other_segment, "Away")
    before = _dump(w.conn)
    for target in (away, "no-such-id"):
        with pytest.raises(ValueError):
            _move(w, "Fitness", target)
    assert _dump(w.conn) == before


def test_phb_m8b_a_failure_changes_nothing(world, monkeypatch):
    w = world
    before = _dump(w.conn)
    real = w.vps._sync_vision_element_derived_fields

    def fail_after_writing(element_id, *args, **kwargs):
        real(element_id, *args, **kwargs)
        raise RuntimeError("disk full")
    monkeypatch.setattr(
        w.vps, "_sync_vision_element_derived_fields", fail_after_writing)
    with pytest.raises(RuntimeError):
        _move(w, "Fitness", w.sub["Work"])
    assert _dump(w.conn) == before


# ------------------------------------------------------------- M8.G: projects

@pytest.fixture
def filed(world):
    """A project in Fitness, and an Annual Plan Element in another Segment."""
    w = world
    w.vps.add_subsegment(w.other_segment, "Away")
    w.ape["Trip"] = w.dbm.get_default_ape_for_category(
        w.vps.add_category(w.other_segment, "Away", "Trip"))
    w.project = w.dbm.create_project_board(ProjectBoard(
        title="Run", annual_plan_element_id=w.ape["Fitness"]))
    w.item = {}

    def add(title, ape, linked=True, **fields):
        w.item[title] = w.dbm.create_action_item(ActionItem(
            who="me", title=title, annual_plan_element_id=ape, **fields))
        if linked:
            w.dbm.link_action_item_to_project_board(w.project, w.item[title])
    add("same", w.ape["Fitness"])
    add("done", w.ape["Fitness"], status="completed")
    add("elsewhere", w.ape["Admin"])
    add("nowhere", None)
    add("not linked", w.ape["Fitness"], linked=False)
    add("week", w.ape["Fitness"], item_type="week",
        start_date=MONDAY.isoformat(),
        due_date=(MONDAY + timedelta(days=6)).isoformat())
    return w


def _places(w):
    names = {v: k for k, v in w.ape.items()}
    items = {t: w.dbm.get_action_item(i) for t, i in w.item.items()}
    return {t: names.get(i.annual_plan_element_id) for t, i in items.items()}


def test_phb_m8g_tasks_follow_their_project(filed):
    w = filed
    segment_ids = {s["name"]: s["settings_segment_id"]
                   for s in w.vps.get_vision_segments_admin()}
    before = w.dbm.get_action_item(w.item["same"])
    assert before.segment_description_id == segment_ids[w.segment]

    board = w.dbm.get_project_board(w.project)
    board.annual_plan_element_id = w.ape["Trip"]
    w.dbm.update_project_board(board)

    assert _places(w) == {
        "same": "Trip", "done": "Trip", "elsewhere": "Admin", "nowhere": None,
        "not linked": "Fitness", "week": "Fitness"}
    assert w.dbm.get_action_item(
        w.item["same"]).segment_description_id == segment_ids[w.other_segment]
    assert w.dbm.get_action_item(
        w.item["elsewhere"]).segment_description_id == segment_ids[w.segment]


def test_phb_m8g_other_edits_leave_tasks_alone(filed):
    w = filed
    before = _dump(w.conn)["action_items"]
    board = w.dbm.get_project_board(w.project)
    board.title = "Jog"
    w.dbm.update_project_board(board)
    assert w.dbm.get_project_board(w.project).title == "Jog"
    assert _dump(w.conn)["action_items"] == before


def test_phb_m8g_all_or_nothing(filed, monkeypatch):
    w = filed
    before = _dump(w.conn)
    real = w.dbm._move_project_tasks

    def fail_after_writing(*args):
        real(*args)
        raise RuntimeError("disk full")
    monkeypatch.setattr(w.dbm, "_move_project_tasks", fail_after_writing)
    board = w.dbm.get_project_board(w.project)
    board.annual_plan_element_id = w.ape["Trip"]
    with pytest.raises(RuntimeError):
        w.dbm.update_project_board(board)
    assert _dump(w.conn) == before


def test_phb_m8g_week_filed_tasks_stay(filed):
    """A save re-files a task to its tactic's plan element, so moving one that
    is under a tactic would be silently undone. It stays, and is counted."""
    w = filed
    task = w.dbm.get_action_item(w.item["done"])
    task.weekly_tactic_id = w.item["week"]
    task.start_date = (MONDAY + timedelta(days=1)).isoformat()
    w.dbm.update_action_item(task)

    board = w.dbm.get_project_board(w.project)
    board.annual_plan_element_id = w.ape["Trip"]
    assert w.dbm.update_project_board(board) == 1
    assert w.dbm.update_project_board(board) == 0, "nothing moved this time"

    for title in ("same", "done"):  # an ordinary edit afterwards changes neither
        item = w.dbm.get_action_item(w.item[title])
        item.title += "!"
        w.dbm.update_action_item(item)
    places = _places(w)
    assert (places["same"], places["done"]) == ("Trip", "Fitness")


def test_phb_m8g_week_filed_tasks_are_counted_in_any_year(filed):
    """Re-dating a task into next year files it to next year's plan element of
    the same Category. It stays too, so it belongs in the count."""
    w = filed
    for title, start in (("same", MONDAY), ("done", MONDAY + timedelta(weeks=52))):
        task = w.dbm.get_action_item(w.item[title])
        task.weekly_tactic_id = w.item["week"]
        task.start_date = start.isoformat()
        w.dbm.update_action_item(task)
    next_year = w.dbm.get_action_item(w.item["done"]).annual_plan_element_id
    assert next_year not in w.ape.values(), "filed to a new year's plan element"

    board = w.dbm.get_project_board(w.project)
    board.annual_plan_element_id = w.ape["Trip"]
    assert w.dbm.update_project_board(board) == 2

    # Moving to the very plan element a task is on leaves nothing behind.
    board.annual_plan_element_id = w.ape["Fitness"]
    w.dbm.update_project_board(board)
    board.annual_plan_element_id = next_year
    assert w.dbm.update_project_board(board) == 1
