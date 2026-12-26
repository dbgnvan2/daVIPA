"""SubSegment and Category boards: the data layer.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

import sqlite3

import pytest

from src.getmoredone.models import ProjectBoard, ProjectBoardStatus
from src.getmoredone.vps_manager import VPSManager
from src.getmoredone.vps_schema import VPSSchema

GROUP_TABLES = ("vision_subsegments", "vision_categories")


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "hierarchy.db")


@pytest.fixture
def manager(db_path):
    vps = VPSManager(db_path)
    yield vps
    vps.close()


def _two_segments(vps):
    """Two segment names in alphabetical order."""
    names = sorted((s["name"] for s in vps.get_all_segments(active_only=False)),
                   key=str.lower)
    return names[0], names[1]


def _names(conn, table):
    return [r["name"] for r in conn.execute(
        f"SELECT name FROM {table} ORDER BY display_order")]


def _ranks(conn, table):
    return [r["display_order"] for r in conn.execute(
        f"SELECT display_order FROM {table} ORDER BY display_order")]


def _seed_groups(vps):
    """Three SubSegments and three Categories, created out of order."""
    first, second = _two_segments(vps)
    vps.create_vision_subsegment(second, "Alpha")
    vps.create_vision_subsegment(first, "zeta")
    vps.create_vision_subsegment(first, "Beta")
    vps.create_vision_category(second, "Alpha", "Aa")
    vps.create_vision_category(first, "zeta", "Bb")
    vps.create_vision_category(first, "Beta", "Cc")
    vps.db.conn.commit()


# ------------------------------------------------------------- M1.A, M1.B

def test_phb_m1a_migration_keeps_rows_and_repeats(manager):
    """A database from before the columns gains them and loses nothing."""
    _seed_groups(manager)
    conn = manager.db.conn
    before = {}
    for table in GROUP_TABLES:
        conn.execute(f"ALTER TABLE {table} DROP COLUMN display_order")
        before[table] = [tuple(r) for r in conn.execute(
            f"SELECT id, name, color_hex FROM {table} ORDER BY id")]
    conn.commit()

    VPSSchema.initialize_vps_schema(conn)
    first_run = {t: _names(conn, t) for t in GROUP_TABLES}
    VPSSchema.initialize_vps_schema(conn)

    for table in GROUP_TABLES:
        after = [tuple(r) for r in conn.execute(
            f"SELECT id, name, color_hex FROM {table} ORDER BY id")]
        assert after == before[table]
        assert _ranks(conn, table) == [0, 1, 2]
        assert _names(conn, table) == first_run[table]


def test_phb_m1b_initial_and_new_order(manager):
    """Existing groups rank by segment then name; a new group goes last."""
    _seed_groups(manager)
    conn = manager.db.conn
    for table in GROUP_TABLES:
        conn.execute(f"UPDATE {table} SET display_order = NULL")
    conn.commit()

    VPSSchema.initialize_vps_schema(conn)
    assert _names(conn, "vision_subsegments") == ["Beta", "zeta", "Alpha"]
    assert _names(conn, "vision_categories") == ["Cc", "Bb", "Aa"]

    first, _ = _two_segments(manager)
    manager.create_vision_subsegment(first, "Aardvark")
    manager.create_vision_category(first, "Beta", "AAA")
    assert _names(conn, "vision_subsegments")[-1] == "Aardvark"
    assert _names(conn, "vision_categories")[-1] == "AAA"
    assert _ranks(conn, "vision_subsegments") == [0, 1, 2, 3]
    assert _ranks(conn, "vision_categories") == [0, 1, 2, 3]


# ------------------------------------------------------------------- M1.C

def _project_ranks(conn):
    return {r["title"]: r["display_order"] for r in conn.execute(
        "SELECT title, display_order FROM project_boards")}


def test_phb_m1c_hidden_projects_keep_rank(manager):
    """Visible projects trade places; hidden ones stay where they were."""
    dbm = manager.db_manager
    ids = {}
    for title in ("A", "hidden1", "B", "hidden2", "C"):
        ids[title] = dbm.create_project_board(ProjectBoard(title=title))
    for title in ("hidden1", "hidden2"):
        dbm.set_project_board_status(ids[title], ProjectBoardStatus.COMPLETED)

    visible = [row["title"] for row in dbm.get_project_boards()]
    assert visible == ["A", "B", "C"]

    dbm.set_project_board_order([ids["C"], ids["A"], ids["B"]])

    expected = {"C": 0, "hidden1": 1, "A": 2, "hidden2": 3, "B": 4}
    assert _project_ranks(manager.db.conn) == expected
    # Reading the board tidies ranks, so it must find nothing to tidy.
    assert [r["title"] for r in dbm.get_project_boards()] == ["C", "A", "B"]
    assert _project_ranks(manager.db.conn) == expected


def test_phb_m1c_reading_tidy_ranks_takes_no_lock(manager):
    """Reading a board already in order must not hold off other writers."""
    dbm = manager.db_manager
    dbm.create_project_board(ProjectBoard(title="A"))
    dbm.get_project_boards()
    manager.db.conn.commit()

    dbm.get_project_boards()

    assert manager.db.conn.in_transaction is False


def test_phb_m1c_unranked_and_unknown_ids(manager):
    """A never-ranked row gets a place; an id that is gone is ignored."""
    dbm = manager.db_manager
    a, b, c = (dbm.create_project_board(ProjectBoard(title=t)) for t in "ABC")
    manager.db.conn.execute(
        "UPDATE project_boards SET display_order = NULL WHERE id = ?", (a,))
    manager.db.conn.commit()

    dbm.set_project_board_order([a, "deleted-elsewhere", c])

    # Unranked A sorts last (B, C, A); then A and C trade the places they hold.
    assert _project_ranks(manager.db.conn) == {"B": 0, "A": 1, "C": 2}


# ------------------------------------------------------------------- M1.D

@pytest.mark.parametrize("table, setter", [
    ("vision_subsegments", "set_subsegment_order"),
    ("vision_categories", "set_category_order"),
])
def test_phb_m1d_group_order_persists(db_path, table, setter):
    """Groups reorder by the same rule, and reopening keeps the order."""
    vps = VPSManager(db_path)
    try:
        _seed_groups(vps)
        conn = vps.db.conn
        ids = [r["id"] for r in conn.execute(
            f"SELECT id FROM {table} ORDER BY display_order")]
        names = _names(conn, table)
        # The middle one is not passed: it is hidden, and must not move.
        getattr(vps, setter)([ids[2], ids[0]])
    finally:
        vps.close()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        assert _names(conn, table) == [names[2], names[1], names[0]]
    finally:
        conn.close()

    reopened = VPSManager(db_path)
    try:
        assert _names(reopened.db.conn, table) == [names[2], names[1], names[0]]
    finally:
        reopened.close()
