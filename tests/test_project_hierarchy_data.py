"""SubSegment and Category boards: the data layer.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

import sqlite3
from datetime import date

import pytest

from src.getmoredone.models import (
    ActionItem, ProjectBoard, ProjectBoardLink, ProjectBoardStatus)
from src.getmoredone.rank_order import moved_to
from src.getmoredone.vps_manager import (
    ProjectBoardsAttachedError, VPSManager)
from src.getmoredone.vps_manager_groups import GroupHasDependentsError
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


# ------------------------------------------------------------------- M2

def _plan(vps, subsegment, category, year=2026, segment=None):
    """An Annual Plan Element, with no starter project."""
    segment = segment or _two_segments(vps)[0]
    vps.create_vision_subsegment(segment, subsegment)
    element = vps.create_or_get_vision_element(segment, subsegment, category)
    return vps.create_annual_records_from_vision_element(
        year, element, ensure_project_board=False)["annual_plan_element_id"]


def _project(vps, title, ape_id, status=ProjectBoardStatus.ACTIVE):
    board_id = vps.db_manager.create_project_board(
        ProjectBoard(title=title, annual_plan_element_id=ape_id))
    if status != ProjectBoardStatus.ACTIVE:
        vps.db_manager.set_project_board_status(board_id, status)
    return board_id


def _item(vps, title, ape_id=None):
    item = ActionItem(who="Self", title=title, annual_plan_element_id=ape_id)
    vps.db_manager.create_action_item(item, apply_defaults=False)
    return item.id


def _by_name(groups):
    return {g["name"]: g for g in groups}


def test_phb_m2a_group_fields_and_counts(manager):
    segment = _two_segments(manager)[0]
    ape = _plan(manager, "Health", "Fitness")
    sub = _by_name(manager.get_subsegment_groups())["Health"]
    cat = _by_name(manager.get_category_groups())["Fitness"]
    manager.update_vision_subsegment(
        sub["id"], "Health", "#112233", "sub description", "sub vision")
    manager.update_vision_category(
        cat["id"], "Fitness", "#445566", "cat description", "cat vision")
    for status in (ProjectBoardStatus.ACTIVE, ProjectBoardStatus.PENDING,
                   ProjectBoardStatus.COMPLETED, ProjectBoardStatus.CANCELED):
        board = _project(manager, status, ape, status)
        # Two items each: a count of joined rows would come out doubled.
        for n in range(2):
            manager.db_manager.link_action_item_to_project_board(
                board, _item(manager, f"{status} {n}", ape))

    sub = _by_name(manager.get_subsegment_groups())["Health"]
    assert (sub["segment_name"], sub["color_hex"], sub["description"],
            sub["vision_text"]) == (
        segment, "#112233", "sub description", "sub vision")
    cat = _by_name(manager.get_category_groups())["Fitness"]
    assert (cat["segment_name"], cat["subsegment_name"], cat["subsegment_id"],
            cat["color_hex"], cat["description"], cat["vision_text"]) == (
        segment, "Health", sub["id"], "#445566", "cat description",
        "cat vision")

    for read in (manager.get_subsegment_groups, manager.get_category_groups):
        for ticked, expected in (
            ({}, 1),
            ({"show_pending": True}, 2),
            ({"show_completed": True}, 2),
            ({"show_canceled": True}, 2),
            ({"show_pending": True, "show_completed": True,
              "show_canceled": True}, 4),
        ):
            group = read(**ticked)[0]
            assert (group["project_count"],
                    group["active_project_count"]) == (expected, 1), ticked


def test_phb_m2a_groups_come_in_rank_order(manager):
    _seed_groups(manager)
    groups = manager.get_category_groups()
    manager.set_category_order([g["id"] for g in reversed(groups)])
    assert [g["id"] for g in manager.get_category_groups()] == [
        g["id"] for g in reversed(groups)]
    subs = manager.get_subsegment_groups()
    manager.set_subsegment_order([g["id"] for g in reversed(subs)])
    assert [g["id"] for g in manager.get_subsegment_groups()] == [
        g["id"] for g in reversed(subs)]


def test_phb_m2b_same_name_stays_separate(manager):
    home = _project(manager, "Home admin", _plan(manager, "Home", "Admin"))
    _project(manager, "Work admin 1", _plan(manager, "Work", "Admin"))
    _project(manager, "Work admin 2", _plan(manager, "Work", "Admin"))

    groups = [g for g in manager.get_category_groups() if g["name"] == "Admin"]
    assert {g["subsegment_name"]: g["project_count"] for g in groups} == {
        "Home": 1, "Work": 2}

    by_sub = _by_name(manager.get_subsegment_groups())
    only_home = manager.get_category_groups(subsegment_id=by_sub["Home"]["id"])
    assert [g["subsegment_name"] for g in only_home] == ["Home"]
    row = next(r for r in manager.db_manager.get_project_boards()
               if r["id"] == home)
    assert (row["subsegment_id"], row["category_id"]) == (
        by_sub["Home"]["id"], only_home[0]["id"])


def test_phb_m2c_years_together(manager):
    _project(manager, "this year", _plan(manager, "Health", "Fitness", 2026))
    _project(manager, "next year", _plan(manager, "Health", "Fitness", 2027))

    for groups in (manager.get_subsegment_groups(), manager.get_category_groups()):
        assert [g["project_count"] for g in groups] == [2]
    rows = manager.db_manager.get_project_boards()
    assert {r["ape_year"] for r in rows} == {2026, 2027}
    assert len({r["category_id"] for r in rows}) == 1


def test_phb_m2d_empty_groups_returned(manager):
    segment = _two_segments(manager)[0]
    _plan(manager, "Planned", "No project")
    manager.create_vision_subsegment(segment, "Bare")
    manager.create_vision_subsegment(segment, "Unplanned")
    manager.create_vision_category(segment, "Unplanned", "No APE")

    subs = manager.get_subsegment_groups()
    cats = manager.get_category_groups()
    assert {g["name"] for g in subs} == {"Planned", "Bare", "Unplanned"}
    assert {g["name"] for g in cats} == {"No project", "No APE"}
    assert {g["project_count"] for g in subs + cats} == {0}
    assert {g["active_project_count"] for g in subs + cats} == {0}


def test_phb_m2e_loose_items(manager):
    fitness = _plan(manager, "Health", "Fitness", 2026)
    fitness_next = _plan(manager, "Health", "Fitness", 2027)
    diet = _plan(manager, "Health", "Diet")
    admin = _plan(manager, "Work", "Admin")
    _item(manager, "loose fitness", fitness)
    _item(manager, "loose fitness 2027", fitness_next)
    _item(manager, "loose diet", diet)
    _item(manager, "loose admin", admin)
    _item(manager, "no plan element")
    manager.db_manager.link_action_item_to_project_board(
        _project(manager, "P", fitness), _item(manager, "in a project", fitness))
    done = _item(manager, "loose done", fitness)
    manager.db_manager.complete_action_item(done)

    def titles(**group):
        return {i.title for i in manager.get_group_loose_items(**group)}

    cats = _by_name(manager.get_category_groups())
    subs = _by_name(manager.get_subsegment_groups())
    in_fitness = {"loose fitness", "loose fitness 2027", "loose done"}
    assert titles(category_id=cats["Fitness"]["id"]) == in_fitness
    assert titles(category_id=cats["Diet"]["id"]) == {"loose diet"}
    assert titles(subsegment_id=subs["Health"]["id"]) == in_fitness | {"loose diet"}
    assert titles(subsegment_id=subs["Work"]["id"]) == {"loose admin"}
    with pytest.raises(ValueError):
        manager.get_group_loose_items()


@pytest.mark.parametrize("status", [
    ProjectBoardStatus.ACTIVE, ProjectBoardStatus.COMPLETED,
    ProjectBoardStatus.CANCELED])
def test_phb_m2f_no_second_year_starter(manager, status):
    dbm = manager.db_manager
    existing = _project(manager, "Real work", _plan(manager, "Health", "Fitness", 2026), status)
    next_year = _plan(manager, "Health", "Fitness", 2027)
    diet = _plan(manager, "Health", "Diet", 2027)

    assert dbm.ensure_project_board_for_ape(next_year) == existing
    assert dbm.ensure_project_boards_for_all_apes() == 1

    owners = [r["annual_plan_element_id"] for r in dbm.db.conn.execute(
        "SELECT annual_plan_element_id FROM project_boards")]
    assert next_year not in owners
    assert owners.count(diet) == 1
    assert len(owners) == 2


def test_phb_m2f_two_empty_years_get_one_starter(manager):
    _plan(manager, "Health", "Fitness", 2026)
    _plan(manager, "Health", "Fitness", 2027)
    dbm = manager.db_manager
    assert dbm.ensure_project_boards_for_all_apes() == 1
    assert dbm.ensure_project_boards_for_all_apes() == 0
    assert len(dbm.get_project_boards()) == 1


def test_phb_m2f_annual_delete_keeps_a_lone_real_project(manager):
    """With no starter for the second year, a lone project can be real work."""
    _project(manager, "Marathon 2026", _plan(manager, "Health", "Fitness", 2026))
    lone = _project(manager, "Marathon 2027",
                    _plan(manager, "Health", "Fitness", 2027))
    element = manager.db.conn.execute("SELECT id FROM vision_elements").fetchone()["id"]

    with pytest.raises(ProjectBoardsAttachedError, match="Marathon 2027"):
        manager.delete_annual_records_for_vision_element(2027, element)
    assert manager.db_manager.get_project_board(lone) is not None


# ------------------------------------------------------------------- M3

TREE = ("vision_subsegments", "vision_categories", "vision_elements",
        "annual_vision_elements", "annual_plan_elements", "project_boards")


def _tree(vps):
    """Every row of the plan tree, to compare before and after."""
    return {t: sorted(tuple(r) for r in vps.db.conn.execute(
        f"SELECT * FROM {t}")) for t in TREE}


def _delete_both_ways(vps, category, subsegment):
    """The two deletes that must refuse alike."""
    cat = _by_name(vps.get_category_groups())[category]["id"]
    sub = _by_name(vps.get_subsegment_groups())[subsegment]["id"]
    return ((vps.delete_vision_category, cat), (vps.delete_vision_subsegment, sub))


@pytest.mark.parametrize("status", ProjectBoardStatus.ALL)
def test_phb_m3a_delete_refused_for_project(manager, status):
    _project(manager, "Marathon", _plan(manager, "Health", "Fitness", 2025), status)
    before = _tree(manager)
    for delete, group_id in _delete_both_ways(manager, "Fitness", "Health"):
        with pytest.raises(GroupHasDependentsError, match="1 project.*Marathon"):
            delete(group_id)
    assert _tree(manager) == before


@pytest.mark.parametrize("status", ["open", "completed", "canceled"])
def test_phb_m3b_delete_refused_for_item(manager, status):
    ape = _plan(manager, "Health", "Fitness", 2025)
    for n in range(12):
        _item(manager, f"task {n:02d}", ape)
    manager.db.conn.execute("UPDATE action_items SET status = ?", (status,))
    manager.db.conn.commit()
    before = _tree(manager)
    for delete, group_id in _delete_both_ways(manager, "Fitness", "Health"):
        with pytest.raises(GroupHasDependentsError) as refused:
            delete(group_id)
        message = str(refused.value)
        assert "12 action items" in message
        assert "task 09" in message and "task 10" not in message
        assert "and 2 more" in message
    assert _tree(manager) == before


def _starter(vps):
    """A Category whose only project is the one the app made for it."""
    ape = _plan(vps, "Health", "Fitness")
    return vps.db_manager.ensure_project_board_for_ape(ape)


def test_phb_m3c_starter_rule(manager):
    """An untouched starter goes with its Category."""
    _starter(manager)
    cat = _by_name(manager.get_category_groups())["Fitness"]["id"]
    plan = manager.get_group_delete_plan(category_id=cat)
    assert [s["title"] for s in plan["starters"]] == [
        f"{_two_segments(manager)[0]}|Health|Fitness"]
    assert manager.delete_vision_category(cat) is True
    assert _tree(manager)["project_boards"] == []


def test_phb_m3c_a_renamed_groups_starter_still_goes_with_it(manager):
    """The starter's title follows a rename; a title the user typed does not."""
    board_id = _starter(manager)
    dbm = manager.db_manager
    mine = _project(manager, "My own title",
                    dbm.get_project_board(board_id).annual_plan_element_id)
    category = _by_name(manager.get_category_groups())["Fitness"]
    manager.update_vision_category(category["id"], "Strength", "", "", "")
    assert dbm.get_project_board(board_id).title == (
        f"{_two_segments(manager)[0]}|Health|Strength")
    assert dbm.get_project_board(mine).title == "My own title"

    dbm.delete_project_board(mine)
    assert manager.delete_vision_category(category["id"]) is True
    assert dbm.get_project_board(board_id) is None


def test_phb_m3c_plan_lists_vision_elements_with_text(manager):
    _starter(manager)
    category = _by_name(manager.get_category_groups())["Fitness"]["id"]
    assert manager.get_group_delete_plan(category_id=category)["vision_texts"] == []
    manager.db.conn.execute(
        "UPDATE vision_elements SET vision_text = 'run a marathon'")
    manager.db.conn.commit()
    assert manager.get_group_delete_plan(category_id=category)["vision_texts"] == [
        f"{_two_segments(manager)[0]}|Health|Fitness"]


@pytest.mark.parametrize("field, value", [
    ("title", "Renamed"), ("status", "pending"), ("status", "completed"),
    ("status", "canceled"), ("notes", "a note"),
    ("next_step", "call"), ("start_date", "2026-01-01"),
    ("end_date", "2026-01-01"), ("importance", 5), ("savor_count", 1),
    ("link", None), ("item", None)])
def test_phb_m3c_a_touched_starter_blocks(manager, field, value):
    board_id = _starter(manager)
    dbm = manager.db_manager
    if field == "link":
        dbm.add_project_board_link(
            ProjectBoardLink(project_board_id=board_id, url="https://example.com"))
    elif field == "item":
        dbm.link_action_item_to_project_board(board_id, _item(manager, "no APE"))
    else:
        dbm.db.conn.execute(
            f"UPDATE project_boards SET {field} = ? WHERE id = ?", (value, board_id))
        dbm.db.conn.commit()
    before = _tree(manager)
    for delete, group_id in _delete_both_ways(manager, "Fitness", "Health"):
        with pytest.raises(GroupHasDependentsError):
            delete(group_id)
    assert _tree(manager) == before


@pytest.mark.parametrize("which", [0, 1])
def test_phb_m3d_delete_is_all_or_nothing(manager, which):
    _starter(manager)
    _plan(manager, "Health", "Fitness", 2027)
    _project(manager, "Other", _plan(manager, "Work", "Admin"))
    delete, group_id = _delete_both_ways(manager, "Fitness", "Health")[which]
    table = ("vision_categories", "vision_subsegments")[which]
    before = _tree(manager)

    manager.db.conn.execute(
        f"CREATE TRIGGER fail BEFORE DELETE ON {table} "
        "BEGIN SELECT RAISE(ABORT, 'step failed'); END")
    manager.db.conn.commit()
    with pytest.raises(sqlite3.Error, match="step failed"):
        delete(group_id)
    assert _tree(manager) == before
    manager.db.conn.execute("DROP TRIGGER fail")
    manager.db.conn.commit()

    assert delete(group_id) is True
    after = _tree(manager)
    assert {t: len(rows) for t, rows in after.items()} == {
        "vision_subsegments": 1 + (which == 0), "vision_categories": 1,
        "vision_elements": 1, "annual_vision_elements": 1,
        "annual_plan_elements": 1, "project_boards": 1}
    assert delete(group_id) is False


def test_phb_m3f_add_category_creates_plan(manager):
    segment = _two_segments(manager)[0]
    manager.add_subsegment(segment, "Health", "#112233", "sub desc", "sub vision")
    sub = _by_name(manager.get_subsegment_groups())["Health"]
    assert (sub["color_hex"], sub["description"], sub["vision_text"]) == (
        "#112233", "sub desc", "sub vision")

    before = _tree(manager)
    manager.db.conn.execute(
        "CREATE TRIGGER fail BEFORE INSERT ON project_boards "
        "BEGIN SELECT RAISE(ABORT, 'step failed'); END")
    manager.db.conn.commit()
    with pytest.raises(sqlite3.Error, match="step failed"):
        manager.add_category(segment, "Health", "Fitness")
    assert _tree(manager) == before
    manager.db.conn.execute("DROP TRIGGER fail")
    manager.db.conn.commit()

    cat_id = manager.add_category(
        segment, "Health", "Fitness", "#445566", "cat desc", "cat vision")
    cat = _by_name(manager.get_category_groups())["Fitness"]
    assert (cat["id"], cat["color_hex"], cat["description"],
            cat["vision_text"]) == (cat_id, "#445566", "cat desc", "cat vision")
    year = date.today().year
    assert [p["year"] for p in manager.get_group_delete_plan(
        category_id=cat_id)["plan_elements"]] == [year]
    rows = _tree(manager)
    assert len(rows["annual_vision_elements"]) == 1
    # The starter is there already, so opening the board adds nothing.
    assert manager.db_manager.ensure_project_boards_for_all_apes() == 0


def test_phb_m3g_duplicate_refused(manager):
    first, second = _two_segments(manager)
    manager.add_subsegment(first, "Health", "#112233", "keep me", "")
    manager.add_category(first, "Health", "Fitness", "#445566", "keep me", "")
    before = _tree(manager)

    with pytest.raises(ValueError, match="already exists"):
        manager.add_subsegment(first, " health ", "#000000", "overwrites", "")
    with pytest.raises(ValueError, match="already exists"):
        manager.add_category(first, "Health", "FITNESS", "#000000", "overwrites", "")
    for blank in ("", "  "):
        with pytest.raises(ValueError, match="name is required"):
            manager.add_subsegment(first, blank)
        with pytest.raises(ValueError, match="name is required"):
            manager.add_category(first, "Health", blank)
    with pytest.raises(ValueError, match="Invalid color"):
        manager.add_subsegment(first, "Bad", "not a color")
    with pytest.raises(ValueError, match="Invalid color"):
        manager.add_category(first, "Health", "Bad", "not a color")
    assert _tree(manager) == before

    # The same names under another parent are different groups.
    manager.add_subsegment(second, "Health")
    manager.add_category(second, "Health", "Fitness")
    assert len(manager.get_category_groups()) == 2


@pytest.mark.parametrize("source, target, expected", [
    ("a", "c", "bca"), ("a", "b", "bac"), ("c", "a", "cab"), ("b", "a", "bac")])
def test_phb_m5g_drop_position(source, target, expected):
    """The dropped card takes the target's place, the last one included."""
    assert "".join(moved_to(list("abc"), source, target)) == expected
