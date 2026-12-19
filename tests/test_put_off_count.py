"""The put-off count: how often an item's Start Date changed, and how far.

Purpose: POC-M1 and POC-M2 -- the two columns arrive on a new and on an
         upgrading database, past moves are filled in from reschedule_history,
         and every later Start Date change is counted in the one save path.
Spec:    docs/spec_2026-12-18_put_off_count.md
Tests:   this file

Every DatabaseManager here takes an explicit tmp_path database. The default
path resolves to the user's real application database.
"""

from __future__ import annotations

import ast
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pytest

from src.getmoredone import database as database_module
from src.getmoredone.db_manager import DatabaseManager
from src.getmoredone.models import ActionItem
from tests.test_weekly_tactic_completion import _complete_at, _filed_item
from tests.weekly_tactic_fixtures import make_vps, make_week_item, seed_ape

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def db(tmp_path):
    manager = DatabaseManager(str(tmp_path / "poc.db"))
    yield manager
    manager.close()


def _item(manager, start, title="Task"):
    item = ActionItem(who="me", title=title, start_date=start, due_date=start)
    manager.create_action_item(item, apply_defaults=False)
    return item.id


def _read(manager, item_id):
    """(times, days, first start) as the app reads them."""
    item = manager.get_action_item(item_id)
    return item.put_off_count, item.put_off_days, item.first_start_date


def _history(manager, item_id, from_start, to_start, reason, created_at):
    manager.db.conn.execute(
        "INSERT INTO reschedule_history (id, item_id, from_start, from_due,"
        " to_start, to_due, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (str(uuid4()), item_id, from_start, from_start, to_start, to_start,
         reason, created_at),
    )
    manager.db.conn.commit()


def _as_before_the_feature(path):
    """Take the two columns off, leaving a database from before POC."""
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE action_items DROP COLUMN put_off_count")
    conn.execute("ALTER TABLE action_items DROP COLUMN first_start_date")
    conn.commit()
    conn.close()


def _upgrading(tmp_path, build):
    """Build a database, strip the columns, and reopen it through the migration."""
    path = str(tmp_path / "upgrade.db")
    manager = DatabaseManager(path)
    made = build(manager)
    manager.close()
    _as_before_the_feature(path)
    return DatabaseManager(path), made, path


# --- POC-M1 : columns and migration ------------------------------------------

def test_pocm11_new_database_has_both_columns(db):
    columns = {
        row[1]: (row[2], row[3], row[4])
        for row in db.db.conn.execute("PRAGMA table_info(action_items)")
    }
    assert columns["put_off_count"] == ("INTEGER", 1, "0")
    assert columns["first_start_date"] == ("TEXT", 0, None)


def test_pocm12_migration_adds_columns_and_leaves_rows_alone(tmp_path):
    snapshot = {}

    def build(manager):
        item_id = _item(manager, "2026-12-17", title="Keep me")
        row = manager.db.conn.execute(
            "SELECT * FROM action_items WHERE id = ?", (item_id,)).fetchone()
        snapshot.update({k: row[k] for k in row.keys()
                         if k not in ("put_off_count", "first_start_date")})
        return item_id

    manager, item_id, _ = _upgrading(tmp_path, build)
    try:
        row = manager.db.conn.execute(
            "SELECT * FROM action_items WHERE id = ?", (item_id,)).fetchone()
        assert {"put_off_count", "first_start_date"} <= set(row.keys())
        assert {k: row[k] for k in snapshot} == snapshot
    finally:
        manager.close()


def test_pocm13_backfill_counts_history_and_takes_the_earliest_start(tmp_path):
    def build(manager):
        item_id = _item(manager, "2026-12-31")
        # Inserted out of order: the earliest is found by created_at.
        _history(manager, item_id, "2026-12-21", "2026-12-26", None, "2026-12-02T09:00:00")
        _history(manager, item_id, "2026-12-17", "2026-12-21", "inline_start_edit", "2026-12-01T09:00:00")
        _history(manager, item_id, "2026-12-26", "2026-12-31", "Drag-and-drop schedule", "2026-12-03T09:00:00")
        return item_id

    manager, item_id, _ = _upgrading(tmp_path, build)
    try:
        assert _read(manager, item_id) == (3, 14, "2026-12-17")
    finally:
        manager.close()


def test_pocm14_backfill_skips_system_null_and_unchanged_rows(tmp_path):
    def build(manager):
        item_id = _item(manager, "2026-12-21")
        _history(manager, item_id, "2026-11-01", "2026-11-08", "completion_refile", "2026-11-01T09:00:00")
        _history(manager, item_id, "2026-11-02", "2026-11-09", "inv_repair", "2026-11-02T09:00:00")
        _history(manager, item_id, None, "2026-11-10", "inline_start_edit", "2026-11-03T09:00:00")
        _history(manager, item_id, "2026-11-04", None, "inline_start_edit", "2026-11-04T09:00:00")
        _history(manager, item_id, "2026-11-05", "2026-11-05", "inline_due_edit", "2026-11-05T09:00:00")
        _history(manager, item_id, "2026-12-17", "2026-12-21", "inline_start_edit", "2026-12-01T09:00:00")
        return item_id

    manager, item_id, _ = _upgrading(tmp_path, build)
    try:
        # One counted row, and the first date is its from_start -- not the
        # earlier from_start of a row that was skipped.
        assert _read(manager, item_id) == (1, 4, "2026-12-17")
    finally:
        manager.close()


def test_pocm15_backfill_without_history_uses_the_current_start(tmp_path):
    def build(manager):
        dated = _item(manager, "2026-12-17")
        undated = _item(manager, None)
        return dated, undated

    manager, (dated, undated), _ = _upgrading(tmp_path, build)
    try:
        assert _read(manager, dated) == (0, 0, "2026-12-17")
        assert _read(manager, undated) == (0, 0, None)
    finally:
        manager.close()


def test_pocm16_reopening_does_not_backfill_again(tmp_path):
    def build(manager):
        item_id = _item(manager, "2026-12-21")
        _history(manager, item_id, "2026-12-17", "2026-12-21", None, "2026-12-01T09:00:00")
        return item_id

    manager, item_id, path = _upgrading(tmp_path, build)
    manager.db.conn.execute(
        "UPDATE action_items SET put_off_count = 7 WHERE id = ?", (item_id,))
    manager.db.conn.commit()
    manager.close()

    reopened = DatabaseManager(path)
    try:
        assert _read(reopened, item_id) == (7, 4, "2026-12-17")
        assert reopened.db.put_off_backfill_report is None
    finally:
        reopened.close()


def test_pocm16_a_failed_backfill_is_retried_on_the_next_open(tmp_path, monkeypatch):
    """A backfill that fails must not leave the column behind as if it had run."""
    def build(manager):
        item_id = _item(manager, "2026-12-21")
        _history(manager, item_id, "2026-12-17", "2026-12-21", None, "2026-12-01T09:00:00")
        return item_id

    path = str(tmp_path / "upgrade.db")
    first = DatabaseManager(path)
    item_id = build(first)
    first.close()
    _as_before_the_feature(path)

    monkeypatch.setattr(
        database_module, "PUT_OFF_BACKFILL_SQL", "UPDATE no_such_table SET x = 1")
    broken = database_module.Database(path)
    with pytest.raises(sqlite3.OperationalError, match="no_such_table"):
        broken.initialize_schema()
    # Asked on the failing connection itself, before it closes: the column
    # must already be gone, or a later commit on it would keep the column
    # without the backfill.
    columns = [row[1] for row in broken.conn.execute("PRAGMA table_info(action_items)")]
    broken.close()
    monkeypatch.undo()
    assert "first_start_date" not in columns

    retried = DatabaseManager(path)
    try:
        assert _read(retried, item_id) == (1, 4, "2026-12-17")
    finally:
        retried.close()


def test_pocm17_backfill_logs_n_of_m(tmp_path):
    """The line reaches the migration log the app writes to a file.

    Listened for on that logger itself, as test_wt_m7a5 does: the module
    logger it used first had no handler in the app, so INFO was dropped.
    """
    from src.getmoredone.weekly_tactic_logging import get_weekly_tactic_logger

    def build(manager):
        moved = _item(manager, "2026-12-21")
        _item(manager, "2026-12-17")
        _history(manager, moved, "2026-12-17", "2026-12-21", None, "2026-12-01T09:00:00")
        _history(manager, moved, "2026-12-17", "2026-12-17", "inline_due_edit", "2026-12-02T09:00:00")
        _history(manager, moved, "2026-11-01", "2026-11-08", "inv_repair", "2026-11-01T09:00:00")
        return moved

    live = get_weekly_tactic_logger()
    assert any(isinstance(h, logging.FileHandler) for h in live.handlers)
    records = []

    class _Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    probe = _Capture(level=logging.INFO)
    live.addHandler(probe)
    try:
        manager, _, _ = _upgrading(tmp_path, build)
    finally:
        live.removeHandler(probe)
    try:
        assert manager.db.put_off_backfill_report == {
            "items": 2, "items_with_moves": 1,
            "history_rows": 3, "history_counted": 1,
        }
        assert ("[put_off] filled 1 of 2 items from 1 of 3 history rows"
                " (2 skipped)") in records
    finally:
        manager.close()


# --- POC-M2 : counting --------------------------------------------------------

def test_pocm21_a_new_item_starts_at_zero(db):
    assert _read(db, _item(db, "2026-12-17")) == (0, 0, "2026-12-17")


def test_pocm22_the_requested_example(db):
    item_id = _item(db, "2026-12-17")
    seen = []
    for day in ("2026-12-21", "2026-12-26", "2026-12-31"):
        db.reschedule_item(item_id, day, day, reason="inline_start_edit")
        seen.append(_read(db, item_id)[:2])
    assert seen == [(1, 4), (2, 9), (3, 14)]


def test_pocm23_editor_and_bulk_paths_count_too(db):
    item_id = _item(db, "2026-12-17")

    edited = db.get_action_item(item_id)
    edited.start_date = edited.due_date = "2026-12-21"
    db.update_action_item(edited)
    assert _read(db, item_id)[:2] == (1, 4)
    # The object the editor holds is brought up to date by the save.
    assert (edited.put_off_count, edited.first_start_date) == (1, "2026-12-17")

    db.bulk_update_action_items([item_id], start_date="2026-12-26")
    assert _read(db, item_id)[:2] == (2, 9)


def test_pocm24_an_unrelated_save_counts_nothing(db):
    item_id = _item(db, "2026-12-17")
    item = db.get_action_item(item_id)
    item.title = "Renamed"
    item.due_date = "2026-12-20"
    db.update_action_item(item)
    assert db.get_action_item(item_id).due_date == "2026-12-20"
    assert _read(db, item_id) == (0, 0, "2026-12-17")


def test_pocm25_first_date_and_clear_are_not_changes(db):
    item_id = _item(db, None)
    db.reschedule_item(item_id, "2026-12-17", "2026-12-17")
    assert _read(db, item_id) == (0, 0, "2026-12-17")

    db.reschedule_item(item_id, "2026-12-21", "2026-12-21")
    cleared = db.get_action_item(item_id)
    cleared.start_date = None
    db.update_action_item(cleared)
    assert db.get_action_item(item_id).start_date is None
    assert _read(db, item_id) == (1, 0, "2026-12-17")


def test_pocm26_an_earlier_move_counts_and_shortens_days(db):
    item_id = _item(db, "2026-12-17")
    db.reschedule_item(item_id, "2026-12-21", "2026-12-21")
    db.reschedule_item(item_id, "2026-12-19", "2026-12-19")
    assert _read(db, item_id)[:2] == (2, 2)
    db.reschedule_item(item_id, "2026-12-15", "2026-12-15")
    assert _read(db, item_id)[:2] == (3, -2)


def test_pocm27_a_stale_copy_cannot_reset_the_counter(db):
    item_id = _item(db, "2026-12-17")
    stale = db.get_action_item(item_id)
    db.reschedule_item(item_id, "2026-12-21", "2026-12-21")
    db.reschedule_item(item_id, "2026-12-26", "2026-12-26")

    # The copy still says "never moved". It saves the date the row now holds,
    # so this save is not itself a move.
    assert stale.put_off_count == 0
    stale.first_start_date = "2030-01-01"
    stale.start_date = stale.due_date = "2026-12-26"
    stale.title = "Edited from an old copy"
    db.update_action_item(stale)

    assert db.get_action_item(item_id).title == "Edited from an old copy"
    assert _read(db, item_id) == (2, 9, "2026-12-17")


def test_pocm28_a_snap_back_or_refused_week_counts_nothing(tmp_path):
    vps = make_vps(tmp_path)
    try:
        manager = vps.db_manager
        ape_id = seed_ape(vps)
        tactic = make_week_item(vps, ape_id, start="2026-02-23", due="2026-03-01")
        make_week_item(vps, ape_id, start="2026-03-02", due="2026-03-08", title="Next")

        # A Wednesday in its own week snaps back to the Monday it is on.
        manager.reschedule_item(tactic.id, "2026-02-25", "2026-03-01")
        assert manager.get_action_item(tactic.id).start_date == "2026-02-23"
        assert _read(manager, tactic.id)[0] == 0

        # The next week is taken, so the move is refused.
        assert manager.reschedule_item(tactic.id, "2026-03-02", "2026-03-08") is False
        assert manager.get_action_item(tactic.id).start_date == "2026-02-23"
        assert _read(manager, tactic.id)[0] == 0

        # A free week is a real move, and is counted.
        assert manager.reschedule_item(tactic.id, "2026-03-09", "2026-03-15") is True
        assert _read(manager, tactic.id)[:2] == (1, 14)
    finally:
        vps.close()


def test_pocm29_app_made_moves_are_not_counted(tmp_path):
    vps = make_vps(tmp_path)
    try:
        manager = vps.db_manager
        _, _, item = _filed_item(vps)  # starts 2026-02-25
        _complete_at(manager, item.id, datetime(2026, 3, 12, 9, 0))
        completed = manager.get_action_item(item.id)
        assert completed.start_date != "2026-02-25", "the re-file must move it"
        assert completed.put_off_count == 0

        # What the Calendar importer does to an imported event that moved.
        completed.start_date = completed.due_date = "2026-06-10"
        manager.update_action_item(completed, refile=False, count_put_off=False)
        assert manager.get_action_item(item.id).start_date == "2026-06-10"
        assert manager.get_action_item(item.id).put_off_count == 0
    finally:
        vps.close()


def test_pocm29_the_importer_passes_the_opt_out():
    """The opt-out is only real if the importer passes it.

    Read from the syntax tree: the importer's one update call needs a fetched
    Google event to reach, and this asks only which keywords it passes.
    """
    tree = ast.parse(
        (REPO / "src/getmoredone/calendar_importer.py").read_text(encoding="utf-8"))
    updates = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and getattr(node.func, "attr", None) == "update_action_item"
    ]
    assert len(updates) == 1
    passed = {kw.arg: kw.value.value for kw in updates[0].keywords}
    assert passed == {"refile": False, "count_put_off": False}


def test_pocm210_a_duplicate_starts_at_zero(db):
    item_id = _item(db, "2026-12-17")
    for day in ("2026-12-21", "2026-12-26", "2026-12-31"):
        db.reschedule_item(item_id, day, day)
    assert _read(db, item_id)[0] == 3

    copy_id = db.duplicate_action_item(item_id)
    assert _read(db, copy_id) == (0, 0, db.get_action_item(copy_id).start_date)

    # Built from an object that still carries a count, as a copy made by hand
    # from a loaded item would.
    carried = ActionItem(who="me", title="Copy", start_date="2026-12-20",
                         put_off_count=3, first_start_date="2026-01-01")
    db.create_action_item(carried, apply_defaults=False)
    assert _read(db, carried.id) == (0, 0, "2026-12-20")


@pytest.mark.parametrize("start, first, days", [
    ("2026-12-31", "2026-12-17", 14),
    ("2026-12-15", "2026-12-17", -2),
    ("2026-12-17", "2026-12-17", 0),
    (None, "2026-12-17", 0),
    ("2026-12-17", None, 0),
])
def test_pocm211_days_is_derived_from_the_two_dates(start, first, days):
    item = ActionItem(who="me", title="t", start_date=start, first_start_date=first)
    assert item.put_off_days == days


def test_pocm24_a_save_that_only_snaps_a_week_item_counts_nothing(tmp_path):
    """A week item left mid-week (a changed first day of week, or a startup
    snap that collided) is snapped by any later save. That snap is the app's
    doing, not a put-off: only a date the caller asked for counts."""
    vps = make_vps(tmp_path)
    try:
        manager = vps.db_manager
        ape_id = seed_ape(vps)
        tactic = make_week_item(vps, ape_id, start="2026-02-23", due="2026-03-01")
        manager.db.conn.execute(
            "UPDATE action_items SET start_date = '2026-02-25' WHERE id = ?",
            (tactic.id,))
        manager.db.conn.commit()

        renamed = manager.get_action_item(tactic.id)
        renamed.title = "Renamed week"
        manager.update_action_item(renamed)

        assert manager.get_action_item(tactic.id).start_date == "2026-02-23"
        assert _read(manager, tactic.id)[0] == 0
    finally:
        vps.close()


def test_pocm23_a_week_chosen_in_the_picker_counts(tmp_path):
    """Set Wk Tactic changes only the link; the save moves the date into the
    chosen week. That is the user's move, so it counts."""
    from tests.weekly_tactic_fixtures import make_daily_item

    vps = make_vps(tmp_path)
    try:
        manager = vps.db_manager
        ape_id = seed_ape(vps)
        here = make_week_item(vps, ape_id, start="2026-02-23", due="2026-03-01")
        there = make_week_item(vps, ape_id, start="2026-03-30", due="2026-04-05",
                               title="Chosen")
        item = make_daily_item(vps, "Task", start="2026-02-25", due="2026-02-25")
        filed = manager.get_action_item(item.id)
        filed.weekly_tactic_id = here.id
        manager.update_action_item(filed)
        assert _read(manager, item.id)[0] == 0

        chosen = manager.get_action_item(item.id)
        chosen.weekly_tactic_id = there.id
        manager.update_action_item(chosen, follow_tactic=True)

        assert manager.get_action_item(item.id).start_date == "2026-04-01"
        assert _read(manager, item.id)[:2] == (1, 35)
    finally:
        vps.close()
