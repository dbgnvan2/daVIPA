"""One way to move a Weekly Tactic's week (WAS).

Purpose: a week item that carries a ``week_action_id`` had two writers that
         disagreed. ``reschedule_item`` held a raw-SQL branch for it;
         ``update_action_item`` -- what the Item Editor's Save calls -- never
         touched ``week_actions`` at all. The branch is gone now and both
         surfaces reach one helper.
Spec:    docs/spec_2026-12-07_week_action_date_sync.md
Tests:   this file

Every test here needs a week item *with* a ``week_action_id``. That is the
shape no test had, which is how four defects lived in that branch: every
existing week-item fixture leaves the column unset, so every existing test
took the other path and the branch was never executed by the suite.

Almost all database. Two tests reach a screen module -- the collision
notice's wording, and the Item Editor's save driven through a stub -- so
the imports touch customtkinter, but nothing here maps a window.
"""

import ast
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

# Everything below imports through ``src.getmoredone``, the path
# ``tests/weekly_tactic_fixtures`` uses. Both spellings import, and they build
# *different* class objects: ``patch.object`` against the other spelling
# patches a class no fixture ever instantiates, which fails loudly here only
# because the stand-in was meant to raise. Found by the second cold pass's
# autospec change.

import pytest  # noqa: E402

from src.getmoredone.db_manager import DatabaseManager  # noqa: E402
from src.getmoredone.models import ActionItem, Contact  # noqa: E402

from tests.weekly_tactic_fixtures import (  # noqa: E402
    make_linked_week_item,
    make_vps,
    make_week_item,
    seed_ape,
    seed_second_ape,
)

# Mondays and their Sundays, so nothing here depends on the snapper to be legal.
W1S, W1E = "2026-01-19", "2026-01-25"
W2S, W2E = "2026-01-26", "2026-02-01"
W3S, W3E = "2026-02-09", "2026-02-15"



def _entry(value=""):
    return SimpleNamespace(get=lambda *a, **k: value)


def _editor_stub(manager, item, texts, start, due):
    """``ItemEditorDialog.save_item`` with the real method, no window.

    The same construction as ``tests/test_item_editor_missing_row.py::_stub``:
    the collaborators ``save_item`` reads are stand-ins, the methods it calls
    are the real unbound ones. Kept here rather than imported from that file
    because a test module is not a library, and this one needs the two date
    fields filled.
    """
    from src.getmoredone.screens.item_editor import ItemEditorDialog

    stub = SimpleNamespace(
        db_manager=manager, item=item, item_id=item.id,
        who_var=_entry(item.who or "Self"), selected_contact_id=None,
        title_entry=_entry(item.title), description_text=_entry(""),
        next_action_text=_entry(""), deliverable_entry=_entry(""),
        tracked_after=lambda ms, fn: None,
        start_date_entry=_entry(start), due_date_entry=_entry(due),
        is_meeting_var=SimpleNamespace(get=lambda: False),
        importance_var=_entry(""), urgency_var=_entry(""), size_var=_entry(""),
        value_var=_entry(""), group_var=_entry(""), category_var=_entry(""),
        planned_minutes_entry=_entry(""), depth_var=_entry(""),
        work_block_var=_entry(""), weekly_tactic_start_var=_entry(""),
        week_action_id=item.week_action_id, pending_weekly_tactic_id=None,
        segment_description_id=None, _follow_chosen_tactic=False,
        _project_choice_made=False, _selected_project_id=None,
        _loaded_project_id=None, _extra_project_links=0,
        _loaded_extra_project_links=0,
        NO_PROJECT_TEXT=ItemEditorDialog.NO_PROJECT_TEXT,
        project_label=SimpleNamespace(configure=lambda **kw: None),
        notes_frame=SimpleNamespace(winfo_children=lambda: []),
        error_label=SimpleNamespace(
            configure=lambda **kw: texts.append(kw.get("text"))),
        after=lambda *a, **k: None,
        logger=SimpleNamespace(warning=lambda *a, **k: None,
                               info=lambda *a, **k: None),
        title=lambda *a, **k: None, load_notes=lambda: None,
    )
    for name in ("build_item_from_form", "apply_new_item_fields",
                 "validate_item_for_save", "insert_new_item", "_warn",
                 "extract_factor_value", "_apply_project_link",
                 "refresh_project_display", "save_item", "sync_text_popouts"):
        method = getattr(ItemEditorDialog, name)
        setattr(stub, name, (lambda m: lambda *a, **kw: m(stub, *a, **kw))(method))
    stub._canonical_weekly_tactic_title = lambda *a: a[0]
    return stub


@pytest.fixture
def vps(tmp_path):
    manager = make_vps(tmp_path, "week_action_sync.db")
    try:
        yield manager
    finally:
        manager.close()


def _week_action_range(db, week_action_id):
    row = db.db.conn.execute(
        "SELECT week_start_date, week_end_date FROM week_actions WHERE id = ?",
        (week_action_id,),
    ).fetchone()
    return (row["week_start_date"], row["week_end_date"]) if row else None


def _dates(db, item_id):
    item = db.get_action_item(item_id)
    return (item.start_date, item.due_date)


def _updated_at(db, week_action_id):
    return db.db.conn.execute(
        "SELECT updated_at FROM week_actions WHERE id = ?", (week_action_id,)
    ).fetchone()["updated_at"]


def _save_dates(db, item_id, start, due):
    """Move an item's dates the way the Item Editor's Save does."""
    item = db.get_action_item(item_id)
    item.start_date, item.due_date = start, due
    return db.update_action_item(item)


# ------------------------------------------------------------- WAS-M1 ------


def test_wasm11_the_editors_save_moves_the_week_action(vps):
    """WAS-M1.1 — ESD-A2 itself: the editor's Save must move the week.

    Measured before the fix: the item moved to W2 and the ``week_actions`` row
    stayed on W1. The VPS planning screens query ``week_start_date``, so the
    tactic kept showing in the week it had left.
    """
    db = vps.db_manager
    item = make_linked_week_item(vps, seed_ape(vps), start=W1S, due=W1E)

    assert _save_dates(db, item.id, W2S, W2E) is True

    assert _week_action_range(db, item.week_action_id) == (W2S, W2E), (
        "the item moved and its week action did not: the planning screens read "
        "week_actions.week_start_date, so the tactic still shows in the old week"
    )


def test_wasm12_the_siblings_move_too(vps):
    """WAS-M1.2 — the other week items on that week action move with it.

    They have to be on different APEs: the unique index is
    ``(annual_plan_element_id, start_date)`` for week rows, so one APE cannot
    hold two week items in one week.
    """
    db = vps.db_manager
    first = make_linked_week_item(vps, seed_ape(vps), start=W1S, due=W1E,
                                 title="First")
    second = make_linked_week_item(vps, seed_second_ape(vps), start=W1S, due=W1E,
                                   title="Second",
                                   week_action_id=first.week_action_id)

    assert _save_dates(db, first.id, W2S, W2E) is True

    assert _dates(db, second.id) == (W2S, W2E), (
        "a sibling week item was left in the old week, so two items on one "
        "week action now disagree about which week it is")


def test_wasm13_an_unlinked_item_syncs_nothing(vps):
    """WAS-M1.3 — the sync is for linked week items and nothing else.

    Two negatives, and they are not equally testable. **The unlinked week item
    is unfalsifiable and recorded as such**: with the ``week_action_id`` half of
    the guard deleted, the sync still changes nothing for it, because SQL
    ``WHERE id = NULL`` and ``WHERE week_action_id = NULL`` each match no row.
    That half is defensive and no assertion here can redden for it (the second
    cold pass's finding; the first version of this docstring claimed both
    negatives were covered). The ordinary item below is the half that can fail,
    and it does.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    linked = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Linked")
    before = _week_action_range(db, linked.week_action_id)

    bare = make_week_item(vps, seed_second_ape(vps), start=W1S, due=W1E,
                          title="Bare")
    assert bare.week_action_id is None, "fixture no longer builds an unlinked item"
    assert _save_dates(db, bare.id, W2S, W2E) is True

    assert _week_action_range(db, linked.week_action_id) == before, (
        "a week item with no week_action_id moved somebody else's week action")

    # The half of the guard that can fail. An ordinary item carrying a
    # week_action_id is not hypothetical: every item
    # vps_manager_planning.auto_create_action_items_from_steps makes gets one,
    # and it is item_type 'daily' on a single day. Deleting the item_type half
    # of the guard used to leave this test green while that rename collapsed
    # the whole week onto that day (WAS-F7, found by the cold pass).
    step = ActionItem(who="Me", title="Step 1", start_date="2026-01-22",
                      due_date="2026-01-22",
                      week_action_id=linked.week_action_id)
    step_id = db.create_action_item(step)
    saved_step = db.get_action_item(step_id)
    assert saved_step.item_type != "week", "fixture built a week item, not a daily one"
    assert saved_step.week_action_id == linked.week_action_id

    # It has to *move*, or the changed-dates gate returns before the guard is
    # reached and the mutation stays green.
    saved_step.start_date = "2026-01-23"
    saved_step.due_date = "2026-01-23"
    assert db.update_action_item(saved_step) is True
    assert _week_action_range(db, linked.week_action_id) == before, (
        "rescheduling an ordinary item that carries a week_action_id moved the week")
    assert _dates(db, linked.id) == (W1S, W1E), (
        "rescheduling an ordinary item dragged the Weekly Tactic onto its day")


def test_wasm14_an_unchanged_week_is_left_alone(vps):
    """WAS-M1.4 — a save that does not move the week must not rewrite the row.

    Otherwise every Save on a Weekly Tactic churns ``week_actions.updated_at``,
    which is the column anything watching for real edits would read.
    """
    db = vps.db_manager
    item = make_linked_week_item(vps, seed_ape(vps), start=W1S, due=W1E)
    before = _updated_at(db, item.week_action_id)

    saved = db.get_action_item(item.id)
    saved.title = "Renamed, same week"
    assert db.update_action_item(saved) is True

    assert _updated_at(db, item.week_action_id) == before, (
        "a save that left the dates alone still rewrote the week action")


# ------------------------------------------------------------- WAS-M2 ------


def test_wasm21_a_taken_week_is_refused_not_raised(vps):
    """WAS-M2.1 — a collision is a False, not an exception.

    Measured before the fix: ``sqlite3.IntegrityError`` straight out of
    ``reschedule_item``, uncaught, from an ordinary gesture. The function's
    docstring promised this False all along — it was true only on the branch
    the old tests happened to take, because none of them set a week_action_id.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    make_week_item(vps, ape, start=W3S, due=W3E, title="Occupant")
    mover = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Mover")

    try:
        moved = db.reschedule_item(mover.id, W3S, W3E, reason="test")
    except sqlite3.IntegrityError as exc:  # pragma: no cover - the old behaviour
        pytest.fail(f"a taken week raised instead of refusing: {exc}")

    assert moved is False, "the caller was not told the week did not move"
    assert db.last_week_collision is not None, (
        "last_week_collision must say which week refused the move")


def test_wasm22_a_refused_move_writes_nothing(vps):
    """WAS-M2.2 — the partial write is gone.

    This is the worst of the four. Measured before the fix: the
    ``week_actions`` row had moved to the target week while every item stayed
    behind, and nothing rolled it back — so the week action named a week none
    of its items occupied, with no error the user could see.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    make_week_item(vps, ape, start=W3S, due=W3E, title="Occupant")
    mover = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Mover")

    try:
        db.reschedule_item(mover.id, W3S, W3E, reason="test")
    except sqlite3.IntegrityError:  # pragma: no cover - the old behaviour
        pass  # WAS-M2.1 owns the raising; this test owns what was left behind

    assert _week_action_range(db, mover.week_action_id) == (W1S, W1E), (
        "the week action moved while its items did not: it now names a week "
        "with nothing in it")
    assert _dates(db, mover.id) == (W1S, W1E), "the item moved into a taken week"


def test_wasm23_a_sibling_collision_rolls_the_save_back(vps):
    """WAS-M2.3 — a sibling's own collision refuses the whole save.

    The mover's week is free; the sibling's target week is not. Moving the
    week action means moving the sibling too, so the save has to fail as one
    unit rather than leave the two items in different weeks.
    """
    db = vps.db_manager
    ape_one, ape_two = seed_ape(vps), seed_second_ape(vps)
    first = make_linked_week_item(vps, ape_one, start=W1S, due=W1E, title="First")
    make_linked_week_item(vps, ape_two, start=W1S, due=W1E, title="Second",
                          week_action_id=first.week_action_id)
    # Only ape_two is blocked at W2, so the mover itself can legally move.
    make_week_item(vps, ape_two, start=W2S, due=W2E, title="Blocker")

    moved = db.reschedule_item(first.id, W2S, W2E, reason="test")

    assert moved is False, "a sibling could not move and the caller was told True"
    assert _dates(db, first.id) == (W1S, W1E), "the mover moved without its sibling"
    assert _week_action_range(db, first.week_action_id) == (W1S, W1E), (
        "the week action moved while a sibling could not follow it")


def test_wasm24_the_linked_item_honours_the_documented_contract(vps):
    """WAS-M2.4 — the two existing assertions, now for a *linked* item.

    ``test_weekly_tactic_schema.py::test_wt_m1c5_reschedule_reports_a_refused_move``
    asserts this for a week item with no week_action_id and has always passed.
    The same claims are made here for the shape that used to take the other
    branch, because that is the whole of why the defects were invisible.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    make_week_item(vps, ape, start="2026-02-16", due="2026-02-22", title="Earlier")
    mover = make_linked_week_item(vps, ape, start="2026-02-23", due="2026-03-01",
                                 title="Later")

    moved = db.reschedule_item(mover.id, "2026-02-18", "2026-02-20", reason="test")

    assert moved is False
    assert db.last_week_collision is not None
    assert _dates(db, mover.id) == ("2026-02-23", "2026-03-01")

    row = db.db.conn.execute(
        "SELECT to_start FROM reschedule_history WHERE item_id = ? "
        "ORDER BY created_at DESC LIMIT 1", (mover.id,)).fetchone()
    assert row["to_start"] == "2026-02-23", (
        "history recorded a move that was refused")


def test_wasm25_a_save_that_fails_part_way_leaves_the_week_action_alone(vps):
    """WAS-M2.5 — the save's three writes land together or not at all.

    Added during the build, not in the approved plan: the mutation check found
    that reverting ``update_action_item`` to its old per-branch transaction
    (one around the re-filing branch only) left all 13 tests green, so the
    decision to wrap *every* caller had nothing asserting it. The Google
    Calendar importer is that other caller -- it saves with ``refile=False``.

    Without the wrapper the two UPDATEs sit in SQLite's implicit transaction
    after the failure, uncommitted but not rolled back, and the next commit
    from anywhere flushes them. The unrelated write below is that next commit.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    item = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Importer item")

    def fail_after_the_week_action_moves(self, target, previous_dates):
        self.db.conn.execute(
            "UPDATE week_actions SET week_start_date = ?, week_end_date = ? WHERE id = ?",
            (W2S, W2E, target.week_action_id),
        )
        raise RuntimeError("the sibling write failed")

    item.start_date, item.due_date = W2S, W2E
    # autospec, so the stand-in is bound to the real signature: an argument
    # added to _sync_week_action_range reddens this test instead of being
    # silently absorbed. It already drifted once during the build.
    with patch.object(DatabaseManager, "_sync_week_action_range", autospec=True,
                      side_effect=fail_after_the_week_action_moves):
        with pytest.raises(RuntimeError):
            db.update_action_item(item, refile=False)

    # An unrelated committed write, which is what used to flush the orphans.
    db.create_contact(Contact(name="Someone Else"))

    assert _week_action_range(db, item.week_action_id) == (W1S, W1E), (
        "a failed save left the week action in the week it was moving to")
    assert _dates(db, item.id) == (W1S, W1E), (
        "a failed save left the item in the week it was moving to")


def test_wasf4_a_title_only_save_does_not_revert_a_week_action_edit(vps):
    """WAS-M2.6 — the *move* propagates, not the disagreement.

    Found by the cold pass (WAS-F4). The Week Action editor writes
    ``week_start_date``/``week_end_date`` straight to the row through
    ``VPSManager.update_week_action`` and touches no week item, so the row and
    its items legitimately disagree until the next save. Syncing on
    disagreement meant the next save of *anything* on that item -- a title --
    reverted the user's edit and returned a clean True.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    item = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Tactic")

    vps.update_week_action(item.week_action_id,
                           week_start_date=W2S, week_end_date=W2E)
    assert _week_action_range(db, item.week_action_id) == (W2S, W2E)

    fresh = db.get_action_item(item.id)
    fresh.title = "Tactic, renamed"
    assert db.update_action_item(fresh) is True

    assert _week_action_range(db, item.week_action_id) == (W2S, W2E), (
        "a save that changed only the title reverted the week action's own edit")


def test_wasf5_clearing_the_dates_is_not_reported_as_an_occupied_week(vps):
    """WAS-M2.7 — only the week index means "that week is taken".

    Found by the cold pass (WAS-F5). An empty Start field reaches the save as
    ``None`` -- ``item_editor_form.py`` maps it that way and no validator
    requires a start date -- and a NULL into ``week_actions`` trips its NOT
    NULL constraint. Inside the widened ``try`` that landed in the collision
    handler, which told the user their week was occupied and named the week it
    was "moving to" as None.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    item = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Tactic")

    fresh = db.get_action_item(item.id)
    fresh.start_date = None
    fresh.due_date = None
    saved = db.update_action_item(fresh)

    assert db.last_week_collision is None, (
        "clearing the dates was reported as an occupied week")
    assert saved is True
    assert _week_action_range(db, item.week_action_id) == (W1S, W1E), (
        "clearing a week item's dates wrote them to its week action")


def test_wasf6_a_sibling_that_cannot_move_back_is_reported_not_raised(vps):
    """WAS-M2.8 — the recovery path's own failure is still a report.

    Found by the cold pass (WAS-F6). When the siblings already disagree with
    their week action, the handler's re-sync fails too: it tries to put the
    siblings on the dates the item is keeping, and a sibling's plan element can
    hold a tactic there. That raised out through the transaction with
    ``last_week_collision`` still None -- the rollback kept the database
    consistent, but every surface said nothing, and the drag loop in
    ``screens/drag_schedule.py`` has no ``try`` around it, so the remaining
    dragged items were abandoned and the refresh skipped.

    What the save commits instead is asserted below, because reporting rather
    than raising means there is no rollback: the item and its week action are
    both back on the dates the item kept, and the sibling the index refused is
    left where it already was.
    """
    db = vps.db_manager
    ape1 = seed_ape(vps)
    ape2 = seed_second_ape(vps)
    mover = make_linked_week_item(vps, ape1, start=W1S, due=W1E, title="Mover")
    sibling = make_linked_week_item(vps, ape2, start=W1S, due=W1E,
                                    title="Sibling",
                                    week_action_id=mover.week_action_id)
    # The disagreement the Week Action editor and the startup normaliser can
    # both leave behind: the sibling is not on its week action's week.
    db.db.conn.execute(
        "UPDATE action_items SET start_date = ?, due_date = ? WHERE id = ?",
        (W2S, W2E, sibling.id))
    db.db.conn.commit()
    # Both weeks the sibling would be asked to take are occupied in its own
    # plan element, so the move and the move back are both refused.
    make_week_item(vps, ape2, start=W3S, due=W3E, title="Blocks W3")
    make_week_item(vps, ape2, start=W1S, due=W1E, title="Blocks W1")

    fresh = db.get_action_item(mover.id)
    fresh.start_date, fresh.due_date = W3S, W3E
    moved = db.update_action_item(fresh)

    assert moved is False, "a refused move was reported as a clean save"
    assert db.last_week_collision is not None, (
        "the refusal was silent — nothing for a surface to show")
    assert db.last_week_collision["source"] == "sibling"
    assert (fresh.start_date, fresh.due_date) == (W1S, W1E), (
        "the in-memory item kept dates the row does not hold")
    assert _week_action_range(db, mover.week_action_id) == (W1S, W1E)
    assert _dates(db, mover.id) == (W1S, W1E)
    assert _dates(db, sibling.id) == (W2S, W2E), (
        "a refused move wrote to the sibling anyway")


def test_wasf5_another_constraint_is_not_dressed_up_as_an_occupied_week(vps):
    """WAS-M2.10 — the handler reports the week index and nothing else.

    The empty-dates guard above stops the one NOT NULL that was reachable, so
    this drives the handler directly: an ``IntegrityError`` naming a different
    constraint must come back out, not arrive at the user as "that week
    already has a Weekly Tactic" with the real error buried in a dict field
    nothing displays.
    """
    db = vps.db_manager
    ape = seed_ape(vps)
    item = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Tactic")

    def raise_another_constraint(self, target, previous_dates):
        raise sqlite3.IntegrityError(
            "NOT NULL constraint failed: week_actions.week_start_date")

    fresh = db.get_action_item(item.id)
    fresh.start_date, fresh.due_date = W3S, W3E
    with patch.object(DatabaseManager, "_sync_week_action_range", autospec=True,
                      side_effect=raise_another_constraint):
        with pytest.raises(sqlite3.IntegrityError) as caught:
            db.update_action_item(fresh)

    assert "NOT NULL" in str(caught.value)
    assert db.last_week_collision is None, (
        "a NOT NULL violation was reported to the user as an occupied week")


def test_wasf8_a_sibling_refusal_does_not_relabel_the_next_one(vps):
    """WAS-M2.11 — the attribution comes from the refusal, not from the last one.

    The second cold pass's finding. The fact "a sibling is what the index
    refused" was kept on the manager, which ``app.py`` builds once per session,
    and the sync is not even entered when the item's *own* write is what
    failed — so there was no moment at which it was cleared. One sibling clash
    relabelled every later clash in the user's own plan element as somebody
    else's, which is exactly the misdirection the two wordings exist to remove,
    inverted. Both refusals here run on one manager, in that order.
    """
    db = vps.db_manager
    ape1 = seed_ape(vps)
    ape2 = seed_second_ape(vps)

    # 1. a sibling refusal, to leave the old flag set.
    mover = make_linked_week_item(vps, ape1, start=W1S, due=W1E, title="Mover")
    make_linked_week_item(vps, ape2, start=W1S, due=W1E, title="Sibling",
                          week_action_id=mover.week_action_id)
    make_week_item(vps, ape2, start=W3S, due=W3E, title="Blocks the sibling")
    fresh = db.get_action_item(mover.id)
    fresh.start_date, fresh.due_date = W3S, W3E
    assert db.update_action_item(fresh) is False
    assert db.last_week_collision["source"] == "sibling", "setup did not refuse"

    # 2. an ordinary refusal in the user's own plan element, same manager.
    own = make_linked_week_item(vps, ape1, start="2026-03-02", due="2026-03-08",
                                title="Own element")
    make_week_item(vps, ape1, start="2026-03-09", due="2026-03-15",
                   title="Blocks the user's own week")
    fresh = db.get_action_item(own.id)
    fresh.start_date, fresh.due_date = "2026-03-09", "2026-03-15"
    assert db.update_action_item(fresh) is False
    assert db.last_week_collision["source"] == "item", (
        "a clash in the user's own plan element was blamed on a sibling")


def test_wasf3_the_editor_does_not_write_saved_over_a_refused_week(vps):
    """WAS-M2.12 — the surface ESD-A2 named can say no.

    The second cold pass's finding. ``save_item`` discarded
    ``update_action_item``'s return, wrote "✓ Saved" and returned True, so
    ``save_and_close`` — the primary button — tore down the status line the
    refusal had just been written to. The user saw nothing (P6). This batch is
    what made a refusal reachable from this surface for a linked Weekly
    Tactic, so the surface is in scope.

    Driven through the stub pattern of
    ``tests/test_item_editor_missing_row.py``, which is how this repo exercises
    ``save_item`` without mapping a window.
    """
    from src.getmoredone.screens.item_editor import ItemEditorDialog

    db = vps.db_manager
    ape = seed_ape(vps)
    mover = make_linked_week_item(vps, ape, start=W1S, due=W1E, title="Mover")
    make_week_item(vps, ape, start=W3S, due=W3E, title="Already there")

    texts = []
    item = db.get_action_item(mover.id)
    stub = _editor_stub(db, item, texts, start=W3S, due=W3E)

    saved = stub.save_item()

    assert saved is False, (
        "the editor reported a successful save for a week that was refused")
    assert texts and "✓ Saved" not in texts[0], texts
    assert "stayed on" in texts[0], texts
    assert _dates(db, mover.id) == (W1S, W1E)


def test_wasf5_the_notice_names_the_right_plan_element(vps):
    """WAS-M2.9 — the sentence a sibling clash produces is its own.

    One element cannot hold two week items in the same week, so a sibling
    clash is always in a *different* element. The single wording sent the user
    to check their own element's week, where they found it free.
    """
    from src.getmoredone.screens.week_collision_notice import (
        describe_week_collision)

    own = describe_week_collision({"kept_start": W1S, "rejected_start": W3S,
                                   "source": "item"})
    sibling = describe_week_collision({"kept_start": W1S, "rejected_start": W3S,
                                       "source": "sibling"})

    assert "for this Annual Plan Element" in own
    assert "for this Annual Plan Element" not in sibling, (
        "a clash in another plan element was blamed on this one")
    assert "sharing this week" in sibling
    assert W1S in sibling and W3S in sibling
    assert describe_week_collision(None) is None


# ------------------------------------------------------------- WAS-M3 ------


def test_wasm31_a_linked_week_item_snaps_like_any_other(vps):
    """WAS-M3.1 — a Wednesday request lands on the week start.

    Measured before the fix: the linked item stored ``2026-03-04..2026-03-06``
    as its "week", where the unlinked path snaps to the Monday. WT-INV5 says a
    week item's dates *are* its week; the branch wrote whatever it was handed.
    """
    db = vps.db_manager
    item = make_linked_week_item(vps, seed_ape(vps), start="2026-02-23",
                                due="2026-03-01")

    assert db.reschedule_item(item.id, "2026-03-04", "2026-03-06",
                              reason="test") is True

    start, _due = _dates(db, item.id)
    assert start == "2026-03-02", (
        f"a linked week item stored {start} as a week start; the unlinked path "
        "snaps the same request to 2026-03-02")


def test_wasm32_the_week_action_takes_the_snapped_dates(vps):
    """WAS-M3.2 — and the week action gets the snapped pair, not the request."""
    db = vps.db_manager
    item = make_linked_week_item(vps, seed_ape(vps), start="2026-02-23",
                                due="2026-03-01")

    assert db.reschedule_item(item.id, "2026-03-04", "2026-03-06",
                              reason="test") is True

    assert _week_action_range(db, item.week_action_id) == _dates(db, item.id), (
        "the week action and its item disagree about which week it is")


def test_wasm33_history_records_where_a_linked_item_landed(vps):
    """WAS-M3.3 — the audit row names the week the item actually holds."""
    db = vps.db_manager
    item = make_linked_week_item(vps, seed_ape(vps), start="2026-02-23",
                                due="2026-03-01")

    assert db.reschedule_item(item.id, "2026-03-04", "2026-03-06",
                              reason="test") is True

    start, due = _dates(db, item.id)
    row = db.db.conn.execute(
        "SELECT from_start, to_start, to_due FROM reschedule_history "
        "WHERE item_id = ? ORDER BY created_at DESC LIMIT 1", (item.id,)).fetchone()
    assert row["from_start"] == "2026-02-23"
    assert (row["to_start"], row["to_due"]) == (start, due), (
        "history recorded a date the item never held")


def test_wasm34_a_none_start_keeps_the_week_actions_own_start(vps):
    """WAS-M3.4 — a None date means "keep it", not "clear it".

    The deleted branch read the ``week_actions`` row to fill a missing date.
    That behaviour is carried over deliberately: a caller passing None is not
    asking for a week item with no week.
    """
    db = vps.db_manager
    item = make_linked_week_item(vps, seed_ape(vps), start=W1S, due=W1E)

    assert db.reschedule_item(item.id, None, None, reason="test") is True

    assert _dates(db, item.id) == (W1S, W1E), (
        "a None reschedule cleared a week item's dates instead of keeping them")
    assert _week_action_range(db, item.week_action_id) == (W1S, W1E)


# ------------------------------------------------------------- WAS-M4 ------


def test_wasm42_one_place_writes_a_week_actions_date_range():
    """WAS-M4.2 — exactly one function writes a week action's date range.

    The defect was a second implementation of this write. An exact count, from
    the AST, rather than a floor: a floor passes while a third copy appears,
    which is the thing worth catching.

    **Scope, stated so it is not read as more than it is.** Every module that
    composes ``DatabaseManager`` is parsed, not only ``db_manager.py`` -- the
    class is ``DatabaseManager(DBManagerProjectBoardsMixin,
    DBManagerCommitmentsMixin)``, so a second writer added as a method of
    either mixin would be exactly the defect this guard exists to catch and
    the first version of it could not see (the second cold pass's finding).
    Two things remain outside its reach, and no assertion can close them from
    the AST: SQL built as an f-string (which is how
    ``vps_manager_planning.update_week_action`` writes the same columns -- the
    Week Action editor's own path, a different surface, named here because the
    guard cannot name it), and a statement that sets only ``week_end_date``.
    """
    modules = ("db_manager.py", "db_manager_project_boards.py",
               "db_manager_commitments.py")
    writers = set()
    for name in modules:
        path = _ROOT / "src" / "getmoredone" / name
        assert path.exists(), f"{name} has moved; the guard's scope is stale"
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.FunctionDef):
                continue
            for inner in ast.walk(node):
                if not isinstance(inner, ast.Constant) or not isinstance(inner.value, str):
                    continue
                sql = " ".join(inner.value.split()).upper()
                if "UPDATE WEEK_ACTIONS" in sql and "WEEK_START_DATE" in sql:
                    writers.add(node.name)

    assert writers == {"_sync_week_action_range"}, (
        f"week_actions date ranges are written from {sorted(writers)}; the "
        "point of WAS was that exactly one function does this")
