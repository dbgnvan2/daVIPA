"""
Database manager for GetMoreDone application.
Provides CRUD operations and business logic for all entities.
"""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any, Tuple
import logging
import sqlite3
import re

from .database import Database
from .link_integrity import resolve_segment_id_exact
from .db_manager_project_boards import DBManagerProjectBoardsMixin
from .db_manager_commitments import DBManagerCommitmentsMixin
from .weekly_tactic import LINK_PREDICATE_SQL, parent_of, tactic_of
from .models import (
    ActionItem, ItemLink, ContactLink, Defaults, RescheduleHistory,
    TimeBlock, WorkLog, Status, Contact, ProjectBoard, ProjectBoardStatus, ProjectBoardLink,
    BlockType, apply_priority_floor
)
from .app_settings import AppSettings
from . import week_calendar
from .weekly_tactic_logging import get_weekly_tactic_logger

logger = get_weekly_tactic_logger()

# WT-INV5's partial unique index, as SQLite names it in the IntegrityError it
# raises: action_items(annual_plan_element_id, start_date) WHERE item_type =
# 'week'. The collision handler matches on this so it cannot mistake another
# constraint for an occupied week (WAS-F5).
# Spec:  docs/spec_2026-12-07_week_action_date_sync.md#was-m2
# Tests: tests/test_week_action_date_sync.py
WEEK_UNIQUE_CONSTRAINT = (
    "UNIQUE constraint failed: action_items.annual_plan_element_id, "
    "action_items.start_date"
)


class SiblingWeekRefused(sqlite3.IntegrityError):
    """The sibling cascade, not the item's own row, is what the index refused.

    Purpose: the collision notice has to name the right plan element, and the
             two writes that can be refused live one call apart.
    Spec:    docs/spec_2026-12-07_week_action_date_sync.md#was-m2
    Tests:   tests/test_week_action_date_sync.py

    A subclass of ``IntegrityError``, so every ``except sqlite3.IntegrityError``
    on the save path keeps catching it. This carries the fact on the exception
    rather than on the manager, because the manager is built once for the
    session: a flag set by one refusal was still set at the next one, and the
    second refusal -- in the user's own plan element -- was then described as
    somebody else's. The sync is also not entered at all when the item's own
    write is what failed, so there was no reliable moment to clear it
    (WAS-F8, found by the second cold pass).
    """



class DayStartStepError(ValueError):
    """PD-M14.4 -- Day Start moved by part of a box while blocks are planned."""


class SettingsNotWrittenError(RuntimeError):
    """PD-M14.4 -- the settings write failed, so the renumber was rolled back."""


@dataclass
class SlotRepair:
    """PD-M14.7 -- what ``repair_slots_from_times`` did to one date.

    ``mismatched`` blocks had a box their recorded time did not name;
    ``moved`` are the ids put back, empty when ``refused`` says why none were.
    ``misaligned`` blocks were recorded at a time no box starts at, and stay.
    """

    moved: List[str]
    refused: Optional[str]
    mismatched: int
    unreadable: int
    misaligned: int = 0


class DatabaseManager(DBManagerProjectBoardsMixin, DBManagerCommitmentsMixin):
    """Manages database operations for GetMoreDone."""

    # Allowed sort columns (security: prevent SQL injection)
    ALLOWED_SORT_COLUMNS = {
        "start_date", "due_date", "priority_score", "importance", "urgency",
        "size", "value", "planned_minutes", "created_at", "updated_at"
    }

    #: WT-M1.C.5 — the last week-boundary collision seen on a save, or None.
    #: Read by callers that want to tell the user why a week did not move.
    last_week_collision: Optional[Dict[str, Any]] = None

    #: WT-M4/WT-M6 — the report from the last re-file, or None. Read by the
    #: surfaces so the user sees what the cascade created (WT-M6.B.5).
    last_cascade_report: Optional[Any] = None

    #: True while a ``transaction()`` block is open. Every commit inside one is
    #: suppressed so the block is genuinely all-or-nothing (WT-M4.D).
    _in_transaction: bool = False

    _weekly_tactic_engine: Optional[Any] = None
    _vps_manager: Optional[Any] = None
    _week_calendar: Optional[Any] = None
    _cascade_batch: Optional[list] = None

    def __init__(self, db_path: Optional[str] = None):
        """Initialize database manager.

        DB selection priority:
        1) explicit `db_path`
        2) env var GETMOREDONE_DB
        3) default per-OS app data dir
        """
        self.db = Database(db_path)
        self.db.connect()
        self.db.initialize_schema()

    @contextmanager
    def transaction(self):
        """WT-M4.D — run a block of writes as one all-or-nothing unit.

        Purpose: the scaffolding cascade creates up to eight rows across eight
                 tables. A failure part-way must leave none of them.
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m4d
        Tests:   tests/test_weekly_tactic_cascade.py::test_wt_m4d1_cascade_runs_in_one_transaction

        Every creator on the cascade path takes ``commit=False`` so its own
        ``commit()`` is suppressed inside here. Without both halves the rollback
        is unbuildable: a failure at row 6 of 8 left 5 rows committed, and
        WT-M4.C.5's idempotence then adopted that half-built chain as finished
        (WT-F11).

        Re-entrant: a nested ``with`` joins the outer transaction rather than
        committing early.
        """
        conn = self.db.conn
        if self._in_transaction:
            yield conn
            return

        self._in_transaction = True
        conn.defer_commits()
        try:
            yield conn
        except BaseException:
            # BaseException, not Exception: a Ctrl-C through this block used to
            # leave the commit gate closed for the life of the process while
            # _in_transaction read False. Every later save then looked fine on
            # this connection and was discarded at close() — a green session
            # that persisted nothing.
            conn.rollback()
            raise
        else:
            # force_commit, because `finally` has not reopened the gate yet and
            # this is the one commit the gate exists to let through. Guarded:
            # raised from the `else` arm it is invisible to `except` above, and
            # a locked database would otherwise leave the cascade's writes
            # uncommitted on the connection for the next save to publish.
            try:
                conn.force_commit()
            except BaseException:
                conn.rollback()
                raise
        finally:
            # Always, on every exit path. The gate is process-wide state; it
            # must never outlive the block that closed it.
            conn.resume_commits()
            self._in_transaction = False

    def close(self):
        """Close database connection."""
        self.db.close()

    # ==================== ACTION ITEMS ====================

    def create_action_item(self, item: ActionItem, apply_defaults: bool = True,
                           refile: bool = True, follow_tactic: bool = False) -> str:
        """
        Create a new action item.

        Args:
            item: ActionItem to create
            apply_defaults: Whether to apply system/who defaults
            refile: WT-M3.A — False skips the Weekly Tactic re-file. An item
                created already attached to a tactic is an *attach*, so it is
                stamped and brought into range exactly as one made by attaching
                afterwards. Found by running the real editor: every DB test had
                attached through update_action_item, so the create path was
                never exercised and an item created attached carried no
                original-week stamp at all.

        Returns:
            ID of created item

        Spec:  docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m3a
        Tests: tests/test_weekly_tactic_linking.py::test_wt_m3a1_attach_at_create_time_stamps_too
        """
        # WT-M1.C.5, the same reasoning as update_action_item's clear below:
        # the DatabaseManager lives for the session, so a flag that is only
        # ever set reads as permanently true after the first clash. The create
        # path only ever set it, and had no reader until AWA-M5.4 added one -
        # which then reported an old collision after a save that went fine.
        self.last_week_collision = None

        if apply_defaults:
            self._apply_defaults(item)

        # Stamp segment ID from linked structures when missing
        self._validate_week_item(item)
        self._validate_weekly_tactic_link(item)
        self._stamp_segment_from_relationships(item)
        self._normalize_week_item_dates(item)
        self._normalize_week_item_group(item)

        # Validate and adjust dates
        item.validate_and_adjust_dates()

        # PRI-M1: the lowest value on every factor still unset, on *every*
        # create path rather than only the ones that pass apply_defaults. One
        # rule -- no row this app creates is unscored -- so "Add Action Item"
        # on the Weekly Items screen cannot disagree with the Item Editor about
        # where a brand-new item sits in the order (D2).
        apply_priority_floor(item)

        # Update priority score
        item.update_priority_score()
        item.updated_at = datetime.now().isoformat()

        if refile and tactic_of(item) and item.item_type != "week":
            # follow_tactic: WT-D1, same as update_action_item. Without it here,
            # picking a Weekly Tactic for a *new* item was silently discarded
            # and the item filed by its own start date — the fix applied to one
            # call of a class and not its sibling (P5).
            target = item.start_date
            if follow_tactic:
                chosen = self.get_action_item(tactic_of(item))
                if chosen is not None:
                    target = chosen.start_date
            with self.transaction():
                self._refile_into_weekly_tactic(item, target)
                return self._insert_action_item(item)
        self.last_cascade_report = None
        return self._insert_action_item(item)

    def _insert_action_item(self, item: ActionItem) -> str:
        """The write half of ``create_action_item``, separated for the hook.

        Raises ``sqlite3.IntegrityError`` when a week item collides on the
        WT-INV5 index. Unlike the update path there is nothing to fall back to —
        a row that does not exist yet cannot keep its previous dates — so the
        error is annotated and re-raised rather than swallowed. Callers on the
        cascade path run inside a transaction, so the whole cascade rolls back
        (WT-M1.C.5's sibling case).
        """
        try:
            return self._write_new_action_item(item)
        except sqlite3.IntegrityError as exc:
            if item.item_type == "week":
                self.last_week_collision = {
                    "item_id": item.id,
                    "kept_start": None,
                    "rejected_start": item.start_date,
                    "error": str(exc),
                }
                logger.warning(
                    "[weekly_tactic] cannot create a Weekly Tactic for %s on %s "
                    "— one already exists for that Annual Plan Element and week",
                    item.annual_plan_element_id, item.start_date,
                )
            raise

    def _write_new_action_item(self, item: ActionItem) -> str:
        self.db.conn.execute("""
            INSERT INTO action_items (
                id, who, contact_id, parent_id, weekly_tactic_id, title, description, next_action, deliverable,
                start_date, due_date,
                original_due_date, is_meeting, meeting_start_time,
                importance, urgency, size, value, priority_score,
                "group", category, planned_minutes, depth, work_block, status, completed_at,
                week_action_id, annual_plan_element_id, item_type, segment_description_id, is_habit, percent_complete,
                today_pin_rank, weekly_tactic_start_date,
                put_off_count, first_start_date,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item.id, item.who, item.contact_id, item.parent_id, item.weekly_tactic_id, item.title, item.description,
            item.next_action, item.deliverable,
            item.start_date, item.due_date, item.original_due_date, 1 if item.is_meeting else 0,
            item.meeting_start_time,
            item.importance, item.urgency, item.size, item.value,
            item.priority_score, item.group, item.category,
            item.planned_minutes, item.depth, item.work_block, item.status, item.completed_at,
            item.week_action_id, item.annual_plan_element_id, item.item_type, item.segment_description_id, 1 if item.is_habit else 0,
            item.percent_complete,
            item.today_pin_rank, item.weekly_tactic_start_date,
            # POC-M2.1/M2.10 -- a new item, a duplicate and a next occurrence
            # all start uncounted, whatever the object they were built from
            # carries.
            0, item.start_date,
            item.created_at, item.updated_at
        ))
        item.put_off_count, item.first_start_date = 0, item.start_date

        self._commit_unless_in_transaction()
        return item.id

    def get_action_item(self, item_id: str) -> Optional[ActionItem]:
        """Get action item by ID."""
        row = self.db.conn.execute(
            "SELECT * FROM action_items WHERE id = ?",
            (item_id,)
        ).fetchone()

        if row:
            return self._row_to_action_item(row)
        return None

    def update_action_item(self, item: ActionItem, normalize_week_dates: bool = True,
                           refile: bool = True, follow_tactic: bool = False,
                           count_put_off: bool = True) -> bool:
        """Update an existing action item.

            count_put_off: POC-M2 -- False for a Start Date change the app made
                rather than the user. Only the Google Calendar importer passes
                it; the completion re-file reaches ``_save_action_item``
                directly and passes it there.

            follow_tactic: WT-D1 — True files the item into the week of the
                Weekly Tactic it now names, rather than the week its own start
                date names, and moves its dates to match. Passed only by the
                "Set Wk Tactic" picker, which is the one place the user says
                which week they want.

                Inferring this from "the in-memory tactic differs from the
                stored one" looked equivalent and was not: the item editor holds
                the ActionItem it opened with, so anything that re-filed the row
                behind an open dialog made the next Save read as a deliberate
                choice and threw away the date the user had just typed.

            refile: WT-D12 — False skips the Weekly Tactic re-file entirely.
                Only the Google Calendar importer passes it: an imported item
                updates its dates without re-filing and without creating any
                plan record, and may sit outside its tactic's week until it is
                touched by hand.

        Returns:
            True when the item was saved as given. False when it was a week item
            whose new week is already taken: the rest of the save landed, the
            week did not move, and ``last_week_collision`` says why.

        Args:
            item: Action item to persist.
            normalize_week_dates: Retained for callers that pass it, but it no
                longer suppresses week-item snapping. A Weekly Tactic's dates
                *are* its week: WT-INV5 and the WT-M1.C unique index are both
                keyed on the week start, and the start-up normaliser snaps any
                stray week item back anyway. Leaving a week item mid-week here
                only meant the migration moved it later, silently. Day-level
                dates on ordinary items are untouched either way — the snapping
                never applied to them.

        Raises:
            ValueError: the item names a Weekly Tactic that is not a week item,
                or is a week item with no Annual Plan Element.
        """
        # Get existing item to preserve original_due_date if it exists
        existing = self.get_action_item(item.id)
        # POC-M2.4 -- only a Start Date the caller asked for is a put-off.
        # Taken before the week snap and the re-file below, which can move the
        # date on a save that did not ask to (a week item left mid-week).
        # Tests: tests/test_put_off_count.py::test_pocm24_a_save_that_only_snaps_a_week_item_counts_nothing
        # follow_tactic is the user choosing a week in Set Wk Tactic: the
        # re-file moves the date for them, and that move counts.
        count_put_off = count_put_off and (
            existing is None or follow_tactic
            or item.start_date != existing.start_date)
        if existing is not None:
            # today_pin_rank is owned exclusively by pin_item_to_today_top (a
            # targeted, column-only update). A full-object save must never
            # change or wipe it — otherwise a stale in-memory copy (e.g. an item
            # editor opened before the item was pinned) would drop the pin on
            # Save. Always inherit the current DB value here.
            item.today_pin_rank = existing.today_pin_rank
        if existing and existing.original_due_date:
            # Preserve original_due_date - it's read-only once set
            item.original_due_date = existing.original_due_date
        else:
            # This is the first time due_date is being set
            item.validate_and_adjust_dates()

        # If due_date already existed, validate it
        if existing and existing.due_date:
            item.validate_and_adjust_dates()

        item.update_priority_score()
        item.updated_at = datetime.now().isoformat()

        self._validate_week_item(item)
        self._validate_weekly_tactic_link(item)
        self._stamp_segment_from_relationships(item)
        # WT-INV5: week items always snap. See the note on normalize_week_dates.
        self._normalize_week_item_dates(item)
        self._normalize_week_item_group(item)

        # WT-M4/WT-M5 — re-file before the write and inside one transaction, so
        # a cascade that fails part-way leaves neither the item nor its new plan
        # records behind (WT-M4.D). The re-file may move the item's dates, so it
        # has to run before they are written.
        # WAS-M2.2 — one transaction for every caller, not only the re-filing
        # ones. A save now writes up to three things: the item, the week action
        # it belongs to, and that week action's other week items. A failure
        # part way has to leave none of them, and the non-refile callers (the
        # Google Calendar importer) need that as much as the rest.
        # ``transaction()`` is re-entrant, so a caller that already owns one
        # joins it rather than committing early.
        # Spec:  docs/spec_2026-12-07_week_action_date_sync.md#was-m2
        # Tests: tests/test_week_action_date_sync.py
        with self.transaction():
            if refile:
                target = item.start_date
                if follow_tactic:
                    chosen = self.get_action_item(tactic_of(item))
                    if chosen is not None:
                        target = chosen.start_date
                self._refile_into_weekly_tactic(item, target)
            else:
                self.last_cascade_report = None
            return self._save_action_item(item, existing, count_put_off)

    def _save_action_item(self, item: ActionItem, existing: Optional[ActionItem],
                          count_put_off: bool = True) -> bool:
        """The write half of ``update_action_item``.

        Separated so the re-file can run inside the same transaction, ahead of
        the write it changes.
        """
        # WT-M1.C.5 — cleared on every save, so a stale collision from an
        # earlier save cannot be read as this one's result. The DatabaseManager
        # is long-lived (app.py builds one for the session), so a flag that is
        # only ever set is a flag that is permanently true after the first clash.
        self.last_week_collision = None

        original_dates = (existing.start_date, existing.due_date) if existing else None
        try:
            self._write_action_item(item)
            # WAS-M1 — inside the same try, so a week that cannot move takes
            # the collision path rather than raising, whichever of the two
            # writes the index refuses.
            self._sync_week_action_range(item, original_dates)
        except sqlite3.IntegrityError as exc:
            self._handle_week_collision(item, original_dates, exc)

        self._count_put_off(item, existing, count_put_off)
        self._commit_unless_in_transaction()
        return self.last_week_collision is None

    def _count_put_off(self, item: ActionItem, existing: Optional[ActionItem],
                       count: bool) -> None:
        """Count a Start Date change, from the date the row holds after the save.

        Purpose: POC-M2 -- one place counts every Start Date change, whichever
                 screen made it, and the only writer of the two columns
                 outside the migration.
        Spec:    docs/spec_2026-12-18_put_off_count.md
        Tests:   tests/test_put_off_count.py::test_pocm22_the_requested_example

        Read back after the write, so a week item that snapped back to the
        same week or a refused week move counts nothing. ``existing`` was read
        from the database just before the save, so a stale in-memory copy of
        the item cannot make a move out of nothing. A first date, a cleared
        date and an app-made move (``count`` False) are not counted, but a
        first date is still remembered.
        """
        row = self.db.conn.execute(
            "SELECT start_date, put_off_count, first_start_date"
            " FROM action_items WHERE id = ?",
            (item.id,),
        ).fetchone()
        if row is None:
            return
        times, first = row["put_off_count"], row["first_start_date"]
        before = existing.start_date if existing else None
        after = row["start_date"]
        new_times = times + 1 if (count and before and after and before != after) else times
        new_first = first or after
        if (new_times, new_first) != (times, first):
            self.db.conn.execute(
                "UPDATE action_items SET put_off_count = ?, first_start_date = ?"
                " WHERE id = ?",
                (new_times, new_first, item.id),
            )
        item.put_off_count, item.first_start_date = new_times, new_first

    def _sync_week_action_range(self, item: ActionItem, previous_dates) -> None:
        """WAS-M1 — carry a week item's *move* to its week action and siblings.

        Purpose: a Weekly Tactic's dates *are* its week. When one moves, the
                 ``week_actions`` row it belongs to and that row's other week
                 items have to move with it, or the planning screens (which
                 query ``week_actions.week_start_date``) go on showing the week
                 it left.
        Spec:    docs/spec_2026-12-07_week_action_date_sync.md#was-m1
        Tests:   tests/test_week_action_date_sync.py

        The only place an *item save* writes a ``week_actions`` date range,
        asserted for ``db_manager.py`` by
        ``test_wasm42_one_place_writes_a_week_actions_date_range``.
        ``vps_manager_planning.update_week_action`` is the other writer in the
        codebase: it is how the Week Action editor sets the range directly, and
        the AST guard cannot see it (a dynamic ``SET`` clause), so it is named
        here instead. ``reschedule_item`` used to hold a third copy that snapped
        nothing, caught nothing and rolled back nothing (WAS-F1 to WAS-F3); it
        now reaches this through ``update_action_item`` like every other
        surface.

        ``previous_dates`` is the ``(start_date, due_date)`` the row held before
        this save, or ``None`` for a create. **The move is what propagates, not
        the disagreement.** Syncing whenever the row merely differed from the
        item made a save that changed only the title revert a deliberate edit in
        the Week Action editor, and reported it as a clean ``True`` (WAS-F4,
        found by the cold pass). A create propagates nothing either: a new
        tactic joins the week it is filed under, it does not move it.

        Called after the item's own row is written, so ``item`` already carries
        the snapped dates and this cannot disagree with the snapper about what
        the week is.
        """
        if item.item_type != "week" or not item.week_action_id:
            # Both halves are load-bearing. An ordinary item can carry a
            # week_action_id -- vps_manager_planning.auto_create_action_items_
            # from_steps gives every step item one -- and without the item_type
            # half, renaming such a step would drag the whole week onto that
            # step's single day.
            return
        if not item.start_date or not item.due_date:
            # Clearing a week item's dates is not a week move, and writing NULL
            # into week_actions trips its NOT NULL constraint, which the
            # collision handler then reported to the user as an occupied week
            # (WAS-F5).
            return
        if previous_dates is None or (item.start_date, item.due_date) == previous_dates:
            # WAS-M1.4 — this save did not move the week, so nothing is
            # rewritten and no updated_at churns.
            return

        now = datetime.now().isoformat()
        self.db.conn.execute(
            """
            UPDATE week_actions
            SET week_start_date = ?, week_end_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (item.start_date, item.due_date, now, item.week_action_id),
        )
        # The item itself is excluded only to avoid rewriting the row written a
        # moment ago; including it would set the same dates, so no test can see
        # the difference and none asserts it. What does matter: one statement,
        # so SQLite applies it to every sibling or to none -- a sibling that
        # cannot move takes the whole save down with it. Re-raised as
        # SiblingWeekRefused so the collision handler can tell which of the two
        # writes the index refused, and name the right plan element.
        try:
            cursor = self.db.conn.execute(
                """
                UPDATE action_items
                SET start_date = ?, due_date = ?, updated_at = ?
                WHERE week_action_id = ? AND item_type = 'week' AND id <> ?
                """,
                (item.start_date, item.due_date, now, item.week_action_id, item.id),
            )
        except sqlite3.IntegrityError as exc:
            raise SiblingWeekRefused(str(exc)) from exc
        if cursor.rowcount:
            # P2 — a save that moved somebody else's tactic says so.
            logger.info(
                "[weekly_tactic] week item %s moved to %s; %d sibling week "
                "item(s) on the same week action moved with it",
                item.id, item.start_date, cursor.rowcount,
            )

    def _handle_week_collision(self, item: ActionItem, original_dates, exc):
        """WT-M1.C.5 — a re-snapped week collided with an existing tactic.

        Purpose: changing ``first_day_of_week`` moves every week item's start
                 date (``_normalize_week_item_dates``), which can land two weeks
                 on the same start and violate WT-INV5.
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1c5
        Tests:   tests/test_weekly_tactic_schema.py::test_wt_m1c5_first_day_change_collision_reported

        The collision is *reported*, not raised out of an ordinary save: the
        save proceeds with the item's original dates, and the clash is recorded
        on ``last_week_collision`` and logged so it is never silent (P2). If the
        write still fails with the original dates, the error is genuinely not
        about the week move and is re-raised.

        The caller learns what happened from the return value of
        ``update_action_item``, not only from the log. A week that quietly did
        not move, reported as a clean save, is the silent-drop shape of P2 —
        the user drags a tactic onto an occupied week and nothing says no.
        """
        if item.item_type != "week" or original_dates is None:
            raise exc

        if WEEK_UNIQUE_CONSTRAINT not in str(exc):
            # Only the week index is a week collision. Widening the save's
            # ``try`` to take in the week_actions write let other constraints
            # -- a NOT NULL among them -- be reported to the user as "that week
            # is taken", with the real error buried in the dict (WAS-F5).
            raise exc

        # Which write the index refused, read off the exception rather than off
        # the manager: see SiblingWeekRefused.
        from_sibling = isinstance(exc, SiblingWeekRefused)
        snapped = (item.start_date, item.due_date)
        if snapped == original_dates:
            # The dates did not move, so the clash is not about the week at all.
            raise exc

        item.start_date, item.due_date = original_dates
        try:
            self._write_action_item(item)
        except sqlite3.IntegrityError:
            # The original dates collide too — this was never a re-snap problem.
            item.start_date, item.due_date = snapped
            raise exc

        try:
            # WAS-M2.2 — the refused save may have moved the week action before
            # the write that failed. Re-running the sync with the dates the item
            # is keeping puts it back.
            self._sync_week_action_range(item, snapped)
        except sqlite3.IntegrityError:
            # WAS-F6 — the siblings cannot take the restored dates either,
            # because they already disagreed with the week action before this
            # save. Reported, not raised: raising here escaped through the
            # transaction with last_week_collision still None, so every surface
            # said nothing and a drag loop aborted mid-way (P2/P6).
            #
            # Swallowing it is not a rollback, and an earlier comment here
            # claimed it was. The save still commits: transaction() rolls back
            # only on an exception it sees. What commits is the consistent
            # half -- the item's own row and its week action both back on the
            # dates the item kept -- plus whichever sibling the index refused
            # left where it already was. Asserted end-to-end by
            # test_wasf6_a_sibling_that_cannot_move_back_is_reported_not_raised.
            #
            # The attribution is not changed here on purpose. It names what the
            # user's save ran into first, which is ``exc``; a failure of the
            # recovery is a second-order consequence of state that predates the
            # save.
            pass
        self.last_week_collision = {
            "item_id": item.id,
            "kept_start": original_dates[0],
            "rejected_start": snapped[0],
            "error": str(exc),
            "source": "sibling" if from_sibling else "item",
        }
        logger.warning(
            "[weekly_tactic] week item %s could not move to %s — %s; kept %s",
            item.id, snapped[0],
            "another week item sharing its week action cannot move to that week"
            if from_sibling else
            "a tactic already occupies that week for this Annual Plan Element",
            original_dates[0],
        )

    def _write_action_item(self, item: ActionItem):
        """The UPDATE itself, so the collision path can retry it."""
        self.db.conn.execute("""
            UPDATE action_items SET
                who = ?, contact_id = ?, parent_id = ?, weekly_tactic_id = ?, title = ?, description = ?, next_action = ?,
                deliverable = ?,
                start_date = ?, due_date = ?, original_due_date = ?, is_meeting = ?, meeting_start_time = ?,
                importance = ?, urgency = ?, size = ?, value = ?,
                priority_score = ?, "group" = ?, category = ?,
                planned_minutes = ?, depth = ?, work_block = ?, status = ?, completed_at = ?,
                week_action_id = ?, annual_plan_element_id = ?, item_type = ?, segment_description_id = ?, is_habit = ?, percent_complete = ?,
                today_pin_rank = ?, weekly_tactic_start_date = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            item.who, item.contact_id, item.parent_id, item.weekly_tactic_id, item.title, item.description, item.next_action,
            item.deliverable,
            item.start_date, item.due_date, item.original_due_date, 1 if item.is_meeting else 0,
            item.meeting_start_time,
            item.importance, item.urgency, item.size, item.value,
            item.priority_score, item.group, item.category,
            item.planned_minutes, item.depth, item.work_block, item.status, item.completed_at,
            item.week_action_id, item.annual_plan_element_id, item.item_type, item.segment_description_id, 1 if item.is_habit else 0,
            item.percent_complete,
            item.today_pin_rank, item.weekly_tactic_start_date,
            item.updated_at, item.id
        ))

    def attach_vps_manager(self, vps_manager) -> None:
        """Adopt an existing VPSManager for the re-filing engine (WT-M4)."""
        self._vps_manager = vps_manager
        if self._weekly_tactic_engine is not None:
            self._weekly_tactic_engine._vps = vps_manager

    @property
    def weekly_tactic_engine(self):
        """The re-filing engine, built lazily on this connection.

        Spec:  docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m6
        Tests: tests/test_weekly_tactic_cascade.py
        """
        if self._weekly_tactic_engine is None:
            from .weekly_tactic import WeeklyTacticEngine
            self._weekly_tactic_engine = WeeklyTacticEngine(
                self, self._vps_manager, calendar=self.week_calendar
            )
            return self._weekly_tactic_engine
        # Reading the property is what pushes a changed setting onto the cached
        # engine. Refreshing only when a *week item* was saved meant the first
        # ordinary save after the setting changed still used the old boundary.
        self.week_calendar
        return self._weekly_tactic_engine

    @contextmanager
    def batch_cascade(self):
        """Accumulate cascade reports across a loop into one.

        Purpose: a screen that moves N items in a loop would otherwise show only
                 the last item's report — and because the cascade is idempotent
                 the last item creates nothing.
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m6b5
        Tests:   tests/test_weekly_tactic_surfaces.py::test_wt_m6b5_a_batch_reports_every_item
        """
        from .weekly_tactic import CascadeReport

        previous, self._cascade_batch = self._cascade_batch, []
        try:
            yield
        finally:
            collected = self._cascade_batch
            self._cascade_batch = previous
            self.last_cascade_report = CascadeReport.merge(collected)

    def _refile_into_weekly_tactic(self, item: ActionItem, target_date) -> None:
        """WT-M4 — re-file ``item`` for ``target_date`` if it has a tactic.

        Purpose: the single hook. Screens are not individually wired; they all
                 reach this through update/reschedule/bulk (WT-M6).
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m6
        Tests:   tests/test_weekly_tactic_surfaces.py

        An item with no Weekly Tactic is left completely alone (WT-INV6) — the
        engine's own predicate decides that, so there is exactly one answer to
        "is this item week-filed" in the codebase.
        """
        from .weekly_tactic import tactic_of

        if item.item_type == "week" or not tactic_of(item):
            self.last_cascade_report = None
            if self._cascade_batch is not None:
                self._cascade_batch.append(None)
            return

        report = self.weekly_tactic_engine.plan_refile(item, target_date)
        self.last_cascade_report = report
        if self._cascade_batch is not None:
            self._cascade_batch.append(report)

    def _commit_unless_in_transaction(self):
        """Commit, unless a ``transaction()`` block owns the unit of work."""
        if not self._in_transaction:
            self.db.conn.commit()

    def delete_action_item(self, item_id: str):
        """Delete an action item with its links, logs and time blocks.

        Purpose: ``time_blocks.item_id`` has no delete rule, so an item on the
                 Plan could not be deleted at all.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M7.F
        Tests:   tests/test_project_delete.py::test_phb_m7f_item_with_time_blocks
        """
        with self.transaction() as conn:
            conn.execute("DELETE FROM time_blocks WHERE item_id = ?", (item_id,))
            conn.execute("DELETE FROM action_items WHERE id = ?", (item_id,))

    def complete_action_item(self, item_id: str) -> bool:
        """
        Mark action item as completed.

        Returns:
            True if the item was found and saved as given. False if it was not
            found, or if it was a week item whose week could not move — see
            ``last_week_collision``.
        """
        # Cleared first: this manager lives for the session, so a report that
        # is only ever set is a report the next save re-shows (P6). The same
        # reasoning already applied to last_week_collision.
        self.last_cascade_report = None

        item = self.get_action_item(item_id)
        if not item:
            return False

        before = self.get_action_item(item_id)
        item.status = Status.COMPLETED
        item.completed_at = datetime.now().isoformat()

        # WT-M5.A — a completed item is re-filed to the week it was completed
        # in, not the week it was planned for. completed_at is a full ISO
        # datetime (see above), so only its date part names a week.
        if tactic_of(item):
            with self.transaction():
                self._refile_into_weekly_tactic(item, item.completed_at[:10])
                # The same preamble the ordinary save runs. Calling
                # _save_action_item directly skipped all of it, so a completed
                # item's updated_at claimed the row had not been touched while
                # its status, completed_at and both dates had changed.
                self._validate_week_item(item)
                self._validate_weekly_tactic_link(item)
                self._stamp_segment_from_relationships(item)
                self._normalize_week_item_group(item)
                item.update_priority_score()
                item.updated_at = datetime.now().isoformat()
                moved = self._save_action_item(
                    item, self.get_action_item(item_id), count_put_off=False)
                self._record_completion_refile(item_id, before, item)
                return moved

        return self.update_action_item(item, normalize_week_dates=False)

    def _record_completion_refile(self, item_id: str, before: ActionItem,
                                  after: ActionItem) -> None:
        """WT-M5.A.6 — keep the planned start day recoverable after a re-file.

        Spec:  docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m5a6
        Tests: tests/test_weekly_tactic_completion.py::test_wt_m5a6_completion_refile_records_history

        Push-out is tracked at the day grain by reschedule_history (WT-F8), and
        completion re-filing moves the start date. Without this row the planned
        day is gone.
        """
        if (before.start_date, before.due_date) == (after.start_date, after.due_date):
            return
        self._record_reschedule(
            item_id, before.start_date, before.due_date,
            after.start_date, after.due_date, "completion_refile",
        )

    def uncomplete_action_item(self, item_id: str) -> bool:
        """
        Reopen a completed action item (mark as open).

        Returns:
            True if item was found and reopened
        """
        item = self.get_action_item(item_id)
        if not item:
            return False

        item.status = Status.OPEN
        # Keep completed_at for historical tracking
        self.update_action_item(item)
        return True

    def bulk_update_action_items(self, item_ids: List[str], start_date: Optional[str] = None, priority: Optional[int] = None):
        """
        Update multiple action items with the same start_date and/or priority.
        Only specified fields are updated; others are preserved.
        If start_date is provided, due_date is set to start_date + 1 day.

        Args:
            item_ids: List of action item IDs to update
            start_date: New start date (ISO format YYYY-MM-DD), or None to skip
            priority: New importance/priority value, or None to skip

        Spec:  docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m6b2
        Tests: tests/test_weekly_tactic_surfaces.py::test_wt_m6b2_bulk_edit_respects_week_bounds
        """
        with self.batch_cascade():
            self._bulk_update(item_ids, start_date, priority)

    def _bulk_update(self, item_ids, start_date, priority):
        for item_id in item_ids:
            item = self.get_action_item(item_id)
            if not item:
                continue

            # Update fields if provided
            if start_date:
                item.start_date = start_date
                # Auto-calculate due_date as start_date + 1 day, then clamp it
                # into the week when the item is week-filed. WT-M6.B.2: without
                # the clamp, a start on a week's last day guarantees a WT-INV2
                # violation on every bulk edit.
                from datetime import date as date_class
                start = date_class.fromisoformat(start_date)
                due = start + timedelta(days=1)
                if tactic_of(item):
                    week_end = self.week_calendar.end(start)
                    if week_end and due > week_end:
                        due = week_end
                item.due_date = due.isoformat()

            if priority is not None:
                item.importance = priority

            # Persist the item
            self.update_action_item(item, normalize_week_dates=False)

    def duplicate_action_item(self, item_id: str) -> Optional[str]:
        """
        Duplicate an action item (creates new item with same fields and linked notes).

        Returns:
            ID of new item, or None if original not found
        """
        original = self.get_action_item(item_id)
        if not original:
            return None

        # Create new item with same fields
        new_item = ActionItem(
            who=original.who,
            contact_id=original.contact_id,
            title=original.title,
            description=original.description,
            start_date=original.start_date,
            due_date=original.due_date,
            importance=original.importance,
            urgency=original.urgency,
            size=original.size,
            value=original.value,
            group=original.group,
            category=original.category,
            planned_minutes=original.planned_minutes
        )

        new_id = self.create_action_item(new_item, apply_defaults=False)

        # Duplicate linked notes and other links
        if new_id:
            original_links = self.get_item_links(item_id)
            for link in original_links:
                # Create a new link with the same properties but new ID and item_id
                new_link = ItemLink(
                    item_id=new_id,
                    url=link.url,
                    label=link.label,
                    link_type=link.link_type
                )
                self.add_item_link(new_link)

        return new_id

    def _inherit_weekly_lineage(self, source_id: str, new_id: str) -> None:
        """WT-M5.C.1 — carry the week lineage onto an item made from another.

        Purpose: ``create_followup_item`` builds its copy through a constructor
                 that never mentions ``weekly_tactic_id``,
                 ``annual_plan_element_id`` or ``segment_description_id``, so a
                 follow-up silently lost its place in the plan.
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m5c
        Tests:   tests/test_weekly_tactic_completion.py::test_wt_m5c1_create_followup_item_also_inherits

        The copy is then re-filed for its own start date, so it satisfies
        WT-INV1/2 for whichever week it actually lands in.
        """
        source = self.get_action_item(source_id)
        copy = self.get_action_item(new_id)
        if not source or not copy:
            return
        if not tactic_of(source):
            return

        copy.weekly_tactic_id = source.weekly_tactic_id
        copy.annual_plan_element_id = source.annual_plan_element_id
        copy.segment_description_id = source.segment_description_id
        # The stamp belongs to the original item's history, not the copy's.
        copy.weekly_tactic_start_date = None
        self.update_action_item(copy)

    def create_followup_item(self, item_id: str) -> Optional[str]:
        """
        Create a follow-up Action Item linked to the original item.
        Useful when an item isn't completed and needs to be rescheduled.

        The new item will:
        - Inherit properties from the original
        - Be linked via parent_id to the original
        - Have dates shifted forward by 1 day
        - Status set to "open"

        Returns:
            ID of new follow-up item, or None if original not found
        """
        from datetime import datetime, timedelta

        original = self.get_action_item(item_id)
        if not original:
            return None

        # Calculate new dates (shift by 1 day)
        new_start_date = None
        new_due_date = None

        if original.start_date:
            start_dt = datetime.fromisoformat(original.start_date)
            new_start_date = (start_dt + timedelta(days=1)).date().isoformat()

        if original.due_date:
            due_dt = datetime.fromisoformat(original.due_date)
            new_due_date = (due_dt + timedelta(days=1)).date().isoformat()

        # Create new item with same properties
        new_item = ActionItem(
            who=original.who,
            contact_id=original.contact_id,
            title=original.title,
            description=original.description,
            next_action=original.next_action,
            parent_id=item_id,  # Link to original item
            start_date=new_start_date,
            due_date=new_due_date,
            importance=original.importance,
            urgency=original.urgency,
            size=original.size,
            value=original.value,
            group=original.group,
            category=original.category,
            planned_minutes=original.planned_minutes,
            week_action_id=original.week_action_id,
            segment_description_id=original.segment_description_id,
            is_habit=original.is_habit,
            status="open"  # Explicitly set to open
        )

        new_id = self.create_action_item(new_item, apply_defaults=False)
        if new_id:
            self.inherit_derived_item_context(item_id, new_id)

        return new_id

    def inherit_derived_item_context(self, source_id: str, new_id: str) -> None:
        """Carry everything an item made from another one should keep.

        Purpose: B1 — there are two places that build an item out of an
                 existing one, and they disagreed about what "out of" means.
                 ``create_followup_item`` inherited the weekly lineage, the
                 project links and the item links; the timer's
                 Complete & Create Follow Up built its row inline and inherited
                 none of them, so its follow-up landed unfiled from the project
                 it continues. Time that follow-up later and the reward
                 protocol resolves no board — no phase, no counter, no signal.
        Tests:   tests/test_timer_session_endings.py::test_b11_the_followup_stays_filed_under_its_project
                 tests/test_weekly_tactic_completion.py::test_b12_the_timer_ending_also_inherits_the_weekly_lineage
                 tests/test_timer_session_endings.py::test_b13_the_followup_keeps_its_links
                 tests/test_timer_session_endings.py::test_b14_both_followup_paths_inherit_through_the_same_helper

        One piece of code rather than two lists that drift. They already had:
        ``inherit_project_links``' own docstring names the complete-and-create
        path as a case it covers, and nothing on that path ever called it.

        Deliberately not a fix by routing the timer through
        ``create_followup_item``: that always parents the copy to its source,
        while the timer makes a *sibling* when the source already has a parent.
        Sharing the inheritance keeps that difference intact.
        """
        self._inherit_weekly_lineage(source_id, new_id)
        # PL12 — a copy of a project task stays filed under that project, the
        # way it already keeps its weekly lineage.
        self.inherit_project_links(source_id, new_id)

        for link in self.get_item_links(source_id):
            self.add_item_link(ItemLink(
                item_id=new_id,
                url=link.url,
                label=link.label,
                link_type=link.link_type,
            ))

    # ==================== HIERARCHICAL OPERATIONS ====================

    def get_children(self, parent_id: str) -> List[ActionItem]:
        """WTP-M2 — the direct children of a record, Weekly Tactic links included.

        Purpose: a Weekly Tactic is the parent of the Action Items linked to
                 it, so the tree, the Hierarchy dialog, the ``(N sub)`` count
                 and the delete guard all see those items as its children.
                 Before this, the link lived in ``weekly_tactic_id`` and this
                 reader asked only about ``parent_id``, so a tactic had no
                 children and its items had no parent.
        Spec:    docs/spec_2026-11-08_weekly_tactic_as_parent.md#wtp-m2
        Tests:   tests/test_weekly_tactic_parent.py::test_wtpm21_tactic_children_by_tactic_column
                 tests/test_weekly_tactic_parent.py::test_wtpm24_sql_and_object_readers_agree

        Args:
            parent_id: ID of the parent item — an ordinary item or a Weekly
                Tactic.

        Returns:
            List of child items sorted by priority_score descending

        This is the SQL form of ``weekly_tactic.parent_of``, and
        ``test_wtpm24_sql_and_object_readers_agree`` holds the two to the same
        answer for every link shape. The predicate itself is
        ``LINK_PREDICATE_SQL`` — not a third copy of it (AWA-M2.3) — and the
        week test is ``is_weekly_tactic``, the same one PL6 uses.

        **Narrower than the panel reader, deliberately** (WTP-D4). An item
        that is both a subtask of X and week-filed to tactic T is a child of X
        only, so each item has one place in the tree and the child counts sum;
        ``get_action_items_for_weekly_tactic`` still lists it under T, because
        "what work sits under this week" is a different question from "what
        hangs directly off this record".

        A week row is never a child, in either branch — a tactic is a root
        (WTP-M1.7), its lineage being an Annual Plan Element rather than an
        Action Item.
        """
        if not parent_id:
            return []

        if self.is_weekly_tactic(parent_id):
            rows = self.db.conn.execute(f"""
                SELECT * FROM action_items
                WHERE {LINK_PREDICATE_SQL}
                  AND (COALESCE(parent_id, '') = '' OR parent_id = ?)
                ORDER BY priority_score DESC, created_at ASC
            """, (parent_id, parent_id, parent_id)).fetchall()
        else:
            rows = self.db.conn.execute("""
                SELECT * FROM action_items
                WHERE parent_id = ?
                  AND COALESCE(item_type, 'daily') != 'week'
                ORDER BY priority_score DESC, created_at ASC
            """, (parent_id,)).fetchall()

        return [self._row_to_action_item(row) for row in rows]

    def get_subtree(self, item_id: str) -> List[ActionItem]:
        """
        Get full subtree (all descendants) of an item.

        Args:
            item_id: ID of the root item

        Returns:
            List of all descendant items in breadth-first order
        """
        result = []
        queue = [item_id]

        while queue:
            current_id = queue.pop(0)
            children = self.get_children(current_id)
            result.extend(children)
            queue.extend([child.id for child in children])

        return result

    def get_root_items(self, status_filter: Optional[str] = None) -> List[ActionItem]:
        """WTP-M3 — the items that have no parent, Weekly Tactic links included.

        Purpose: the Hierarchical screen's top level. A week-filed item used to
                 appear here, as a root beside its own tactic at the same
                 indent, because this asked only about ``parent_id``.
        Spec:    docs/spec_2026-11-08_weekly_tactic_as_parent.md#wtp-m3
        Tests:   tests/test_weekly_tactic_parent.py::test_wtpm31_week_filed_items_are_not_roots
                 tests/test_weekly_tactic_parent.py::test_wtpm32_dangling_link_stays_a_root

        Args:
            status_filter: Optional status filter ('open', 'completed')

        Returns:
            List of root items sorted by priority_score descending

        Weekly Tactics themselves are still roots (WTP-M1.7).

        **The existence test is defensive** (WTP-D6/P2). The exclusion fires
        only when the ``weekly_tactic_id`` names a row that is still there, so
        an item whose link does not resolve keeps appearing here instead of
        vanishing from the only tree view. Such an item is a child of nothing —
        ``get_children`` on an id that is not a week row returns nothing — so
        it shows once, at the top level, which is where a row with a broken
        link should be found.

        How reachable that is: ``weekly_tactic_id`` is
        ``REFERENCES action_items(id) ON DELETE SET NULL`` and ``database.py``
        sets ``PRAGMA foreign_keys = ON``, so deleting a tactic through the app
        nulls this column rather than leaving a value pointing at nothing. The
        pragma is per connection, so the state is reachable from a client that
        does not set it, and not otherwise. Counted on 2026-11-08, the main
        database holds 49 items linked by ``weekly_tactic_id`` and none whose
        link fails to resolve. The guard is kept because the cost is one
        ``NOT EXISTS`` and the alternative hides a row;
        ``test_wtpm32_dangling_link_stays_a_root`` seeds the state with the
        pragma off, because with it on there is nothing to test.

        ``COALESCE(parent_id, '') = ''`` rather than ``IS NULL``, so a blank
        string counts as no parent — the same test ``parent_of`` applies.
        """
        query = """
            SELECT * FROM action_items AS child
            WHERE COALESCE(child.parent_id, '') = ''
              AND (
                COALESCE(child.weekly_tactic_id, '') = ''
                OR NOT EXISTS (
                    SELECT 1 FROM action_items AS week
                    WHERE week.id = child.weekly_tactic_id
                      AND week.item_type = 'week'
                )
              )
        """
        params = []

        if status_filter:
            query += " AND status = ?"
            params.append(status_filter)

        query += " ORDER BY priority_score DESC, created_at ASC"

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    # ==================== QUERYING ====================

    def get_upcoming_items(
        self,
        n_days: int = 7,
        who_filter: Optional[str] = None
    ) -> List[ActionItem]:
        """
        Get open items by START date within N days from now (includes ALL overdue starts).

        Shows items that are:
        - Past start date by ANY amount (all overdue starts)
        - Start date within the next N days (default 7)

        Uses start_date if available, falls back to due_date if not.

        Formula: COALESCE(start_date, due_date) <= today + N days

        This ensures NO overdue items are hidden, no matter how old.

        Args:
            n_days: Number of days ahead to look (default 7)
            who_filter: Optional who filter

        Returns:
            List of items sorted by start_date (or due_date if no start), then priority_score
        """
        query = """
            SELECT * FROM action_items
            WHERE status = 'open'
              AND (start_date IS NOT NULL OR due_date IS NOT NULL)
              AND COALESCE(start_date, due_date) <= date('now', '+' || ? || ' days')
        """
        params = [n_days]

        if who_filter:
            query += " AND LOWER(TRIM(COALESCE(who, ''))) = LOWER(TRIM(?))"
            params.append(who_filter)

        query += " ORDER BY COALESCE(start_date, due_date) ASC, priority_score DESC, created_at ASC"

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    def get_all_items(
        self,
        status_filter: Optional[str] = None,
        who_filter: Optional[str] = None,
        group_filter: Optional[str] = None,
        category_filter: Optional[str] = None,
        sort_by: str = "start_date",
        sort_desc: bool = False
    ) -> List[ActionItem]:
        """
        Get all action items with optional filtering and sorting.

        Args:
            status_filter: Filter by status (open, completed, canceled)
            who_filter: Filter by who
            group_filter: Filter by group
            category_filter: Filter by category
            sort_by: Column to sort by (must be in ALLOWED_SORT_COLUMNS), default is start_date
            sort_desc: Sort descending if True

        Returns:
            List of filtered/sorted items
        """
        # Validate sort column
        if sort_by not in self.ALLOWED_SORT_COLUMNS:
            sort_by = "start_date"

        query = "SELECT * FROM action_items WHERE 1=1"
        params = []

        if status_filter:
            query += " AND status = ?"
            params.append(status_filter)

        if who_filter:
            query += " AND LOWER(TRIM(COALESCE(who, ''))) = LOWER(TRIM(?))"
            params.append(who_filter)

        if group_filter:
            query += ' AND "group" = ?'
            params.append(group_filter)

        if category_filter:
            query += " AND category = ?"
            params.append(category_filter)

        direction = "DESC" if sort_desc else "ASC"
        query += f" ORDER BY {sort_by} {direction}"

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    def get_completed_items(
        self,
        days_back: int = 30,
        who_filter: Optional[str] = None
    ) -> List[ActionItem]:
        """Get completed items from last N days."""
        query = """
            SELECT * FROM action_items
            WHERE status = 'completed'
              AND completed_at >= datetime('now', '-' || ? || ' days')
        """
        params = [days_back]

        if who_filter:
            query += " AND LOWER(TRIM(COALESCE(who, ''))) = LOWER(TRIM(?))"
            params.append(who_filter)

        query += " ORDER BY completed_at DESC"

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    def search_items(self, search_text: str) -> List[ActionItem]:
        """Search items by title, description, next_action, or who."""
        query = """
            SELECT * FROM action_items
            WHERE title LIKE ? OR description LIKE ? OR next_action LIKE ? OR who LIKE ?
            ORDER BY priority_score DESC
        """
        pattern = f"%{search_text}%"
        rows = self.db.conn.execute(query, (pattern, pattern, pattern, pattern)).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    # ==================== PROJECT BOARDS ====================

    # ==================== DEFAULTS ====================


    def get_defaults(self, scope_type: str, scope_key: Optional[str] = None) -> Optional[Defaults]:
        """Get defaults for given scope."""
        if scope_type == "system":
            scope_key = None

        # SQLite requires special handling for NULL comparisons
        if scope_key is None:
            row = self.db.conn.execute(
                "SELECT * FROM defaults WHERE scope_type = ? AND scope_key IS NULL",
                (scope_type,)
            ).fetchone()
        else:
            row = self.db.conn.execute(
                "SELECT * FROM defaults WHERE scope_type = ? AND scope_key = ?",
                (scope_type, scope_key)
            ).fetchone()

        if row:
            return self._row_to_defaults(row)
        return None

    def save_defaults(self, defaults: Defaults):
        """Save or update defaults."""
        # SQLite treats NULL != NULL, so INSERT OR REPLACE doesn't work properly
        # with NULL in PRIMARY KEY. We need to DELETE first, then INSERT.

        # Delete any existing row with the same scope
        if defaults.scope_key is None:
            self.db.conn.execute(
                "DELETE FROM defaults WHERE scope_type = ? AND scope_key IS NULL",
                (defaults.scope_type,)
            )
        else:
            self.db.conn.execute(
                "DELETE FROM defaults WHERE scope_type = ? AND scope_key = ?",
                (defaults.scope_type, defaults.scope_key)
            )

        # Insert the new defaults
        self.db.conn.execute("""
            INSERT INTO defaults (
                scope_type, scope_key, contact_id, who, importance, urgency, size, value,
                "group", category, planned_minutes, start_offset_days, due_offset_days,
                near_term_offset_days, long_term_offset_days, next_month_offset_days, next_quarter_offset_days
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            defaults.scope_type, defaults.scope_key, defaults.contact_id, defaults.who,
            defaults.importance, defaults.urgency, defaults.size, defaults.value,
            defaults.group, defaults.category, defaults.planned_minutes,
            defaults.start_offset_days, defaults.due_offset_days,
            defaults.near_term_offset_days, defaults.long_term_offset_days,
            defaults.next_month_offset_days, defaults.next_quarter_offset_days
        ))
        self.db.conn.commit()

    def get_all_who_defaults(self) -> List[Defaults]:
        """Get all who-specific defaults."""
        rows = self.db.conn.execute(
            "SELECT * FROM defaults WHERE scope_type = 'who' ORDER BY scope_key"
        ).fetchall()
        return [self._row_to_defaults(row) for row in rows]

    def _apply_defaults(self, item: ActionItem):
        """Apply system and who defaults to an action item."""
        # Get system defaults
        system_defaults = self.get_defaults("system")

        # Apply WHO default from system defaults if item.who is empty or None
        if not item.who or not item.who.strip():
            if system_defaults and system_defaults.who:
                item.who = system_defaults.who

        # Get who-specific defaults
        who_defaults = self.get_defaults("who", item.who)

        # Apply defaults with proper precedence: who > system
        # For each field, use: item value > who default > system default

        if item.importance is None:
            if who_defaults and who_defaults.importance is not None:
                item.importance = who_defaults.importance
            elif system_defaults and system_defaults.importance is not None:
                item.importance = system_defaults.importance

        if item.urgency is None:
            if who_defaults and who_defaults.urgency is not None:
                item.urgency = who_defaults.urgency
            elif system_defaults and system_defaults.urgency is not None:
                item.urgency = system_defaults.urgency

        if item.size is None:
            if who_defaults and who_defaults.size is not None:
                item.size = who_defaults.size
            elif system_defaults and system_defaults.size is not None:
                item.size = system_defaults.size

        if item.value is None:
            if who_defaults and who_defaults.value is not None:
                item.value = who_defaults.value
            elif system_defaults and system_defaults.value is not None:
                item.value = system_defaults.value

        if item.group is None:
            if who_defaults and who_defaults.group is not None:
                item.group = who_defaults.group
            elif system_defaults and system_defaults.group is not None:
                item.group = system_defaults.group

        if item.category is None:
            if who_defaults and who_defaults.category is not None:
                item.category = who_defaults.category
            elif system_defaults and system_defaults.category is not None:
                item.category = system_defaults.category

        if item.planned_minutes is None:
            if who_defaults and who_defaults.planned_minutes is not None:
                item.planned_minutes = who_defaults.planned_minutes
            elif system_defaults and system_defaults.planned_minutes is not None:
                item.planned_minutes = system_defaults.planned_minutes

    # ==================== RESCHEDULE ====================

    def reschedule_item(
        self,
        item_id: str,
        new_start: Optional[str],
        new_due: Optional[str],
        reason: Optional[str] = None
    ) -> bool:
        """Reschedule an item and record history.

        Returns:
            True when the item now holds the requested dates. False when it does
            not — the item was a week item whose target week is already taken,
            and ``last_week_collision`` says which.

        The history row is written from the dates the item actually ends up
        with, after the save. Writing it first recorded a date the item never
        held: a week item snaps to its week boundary, so rescheduling one to a
        Wednesday used to leave ``to_start`` claiming that Wednesday while the
        item sat on the Monday.
        """
        self.last_cascade_report = None

        item = self.get_action_item(item_id)
        if not item:
            return False

        from_start, from_due = item.start_date, item.due_date

        # WAS-M2 — a linked week item used to take a branch of its own here,
        # which wrote week_actions and the sibling items directly: it snapped
        # nothing, caught no collision, rolled nothing back and returned True
        # whatever happened (WAS-F1 to WAS-F3). It is gone. A week item now goes
        # down the ordinary path like every other item, and the sync travels
        # with the save, in ``_sync_week_action_range``.
        # Spec:  docs/spec_2026-12-07_week_action_date_sync.md#was-m2
        # Tests: tests/test_week_action_date_sync.py
        #
        # One behaviour of that branch is carried across: a caller passing
        # new_start=None for a linked week item meant "keep the week action's
        # own start", not "clear the date".
        if item.item_type == "week" and item.week_action_id and (
                new_start is None or new_due is None):
            wa = self.db.conn.execute(
                "SELECT week_start_date, week_end_date FROM week_actions WHERE id = ?",
                (item.week_action_id,),
            ).fetchone()
            if wa:
                new_start = new_start or wa["week_start_date"]
                new_due = new_due or wa["week_end_date"]
            new_start = new_start or item.start_date
            new_due = new_due or item.due_date

        # Update item
        item.start_date = new_start
        item.due_date = new_due
        moved = self.update_action_item(item, normalize_week_dates=False)

        saved = self.get_action_item(item_id)
        self._record_reschedule(
            item_id, from_start, from_due,
            saved.start_date if saved else new_start,
            saved.due_date if saved else new_due,
            reason,
        )
        self._commit_unless_in_transaction()
        return moved

    def _record_reschedule(self, item_id, from_start, from_due, to_start, to_due, reason):
        """Write one reschedule_history row.

        Called with the dates the item actually holds, never the ones that were
        merely requested — an audit row that disagrees with the item is worse
        than none (P6).
        """
        history = RescheduleHistory(
            item_id=item_id,
            from_start=from_start,
            from_due=from_due,
            to_start=to_start,
            to_due=to_due,
            reason=reason,
        )
        self.db.conn.execute("""
            INSERT INTO reschedule_history (
                id, item_id, from_start, from_due, to_start, to_due, reason, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            history.id, history.item_id, history.from_start, history.from_due,
            history.to_start, history.to_due, history.reason, history.created_at
        ))

    def pin_item_to_today_top(self, item_id: str) -> bool:
        """Pin an item to the top of the Today list.

        Assigns a ``today_pin_rank`` one greater than the current maximum across
        all open items, so this item sorts above every other Today row (and above
        any previously pinned item). The pin is independent of ``priority_score``
        (which stays equal to importance x urgency x size x value) and survives
        later edits, since it is only ever changed here.

        Returns:
            True if the item was found and pinned.
        """
        row = self.db.conn.execute(
            "SELECT MAX(today_pin_rank) AS max_rank FROM action_items WHERE status = 'open'"
        ).fetchone()
        current_max = row["max_rank"] if row and row["max_rank"] is not None else 0
        new_rank = current_max + 1

        cursor = self.db.conn.execute(
            "UPDATE action_items SET today_pin_rank = ?, updated_at = ? WHERE id = ?",
            (new_rank, datetime.now().isoformat(), item_id),
        )
        self.db.conn.commit()
        return cursor.rowcount > 0

    # ==================== LINKS ====================

    def add_item_link(self, link: ItemLink):
        """Add a link to an action item."""
        self.db.conn.execute("""
            INSERT INTO item_links (id, item_id, label, url, link_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (link.id, link.item_id, link.label, link.url, link.link_type, link.created_at))
        self.db.conn.commit()

    def get_item_links(self, item_id: str) -> List[ItemLink]:
        """Get all links for an action item."""
        rows = self.db.conn.execute(
            "SELECT * FROM item_links WHERE item_id = ? ORDER BY created_at",
            (item_id,)
        ).fetchall()
        return [self._row_to_item_link(row) for row in rows]

    def delete_item_link(self, link_id: str):
        """Delete a link."""
        self.db.conn.execute("DELETE FROM item_links WHERE id = ?", (link_id,))
        self.db.conn.commit()

    # ==================== TIME BLOCKS ====================

    def create_time_block(self, block: TimeBlock) -> str:
        """Insert a block exactly as given. Not the way the screen makes one.

        Purpose: the raw insert. ``add_block_at`` is what every screen path
                 uses, because a block that is not on a box is not yet on the
                 day -- it is drawn under "Outside the day" until one is
                 chosen for it.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m6
        Tests:   tests/test_time_block_crud.py::test_tbm21_update_persists_duration

        A block whose ``position`` is still 0 -- the dataclass default -- is
        given the next position on its day, so a block created with no box has
        a stable order among the others that have none. ``_settle_block_on_slot``
        has already set a real position by the time ``add_block_at`` gets here,
        so that path keeps the position its box gave it. Position 0 stays
        reserved for rows written before TB-M1, which is what lets "0 means
        append" not collide with a caller's real intent.
        """
        if not block.position:
            block.position = self._next_block_position(block.block_date)

        self.db.conn.execute("""
            INSERT INTO time_blocks (
                id, item_id, block_date, start_time, end_time,
                planned_minutes, label, block_type, slot_index, position,
                calendar_event_id, calendar_event_calendar_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            block.id, block.item_id, block.block_date,
            block.start_time, block.end_time, block.planned_minutes,
            block.label, BlockType.normalize(block.block_type),
            block.slot_index, block.position,
            block.calendar_event_id, block.calendar_event_calendar_id,
            block.created_at, block.updated_at
        ))
        self.db.conn.commit()
        return block.id

    def _next_block_position(self, block_date: str) -> int:
        """One past the highest position on that day (1 for an empty day)."""
        row = self.db.conn.execute(
            "SELECT MAX(position) AS highest FROM time_blocks WHERE block_date = ?",
            (block_date,)
        ).fetchone()
        highest = row["highest"] if row and row["highest"] is not None else 0
        return int(highest) + 1

    def update_time_block(self, block: TimeBlock) -> None:
        """Write a changed block back.

        Purpose: TB-M2 -- the write this module did not have. Without it no
                 block could be resized, retyped, relabelled or reordered after
                 creation, which made requirements 4 and 6 unbuildable.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_blocks.md#tb-m2
        Tests:   tests/test_time_block_crud.py::test_tbm21_update_persists_duration

        ``block_date`` is deliberately *not* updated: moving a block to another
        day is a different operation from editing one, and letting an edit
        silently relocate a block is how a day loses work nobody deleted.

        ``calendar_event_id``, and the calendar it names, are deliberately not
        updated either, and for a related reason:
        ``set_block_calendar_event_id`` is their only writer (CE-M1.3). Every screen path here edits a block object the screen
        loaded earlier -- before an export, in the common case -- so writing
        this column from that object would set it back to ``None`` and orphan
        a real Google Calendar event on a resize.
        Spec:  docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m13
        Tests: tests/test_time_block_crud.py::test_cem13_an_edit_does_not_erase_the_event_id
        """
        block.updated_at = datetime.now().isoformat()
        self.db.conn.execute("""
            UPDATE time_blocks
            SET item_id = ?, start_time = ?, end_time = ?, planned_minutes = ?,
                label = ?, block_type = ?, slot_index = ?, position = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            block.item_id, block.start_time, block.end_time, block.planned_minutes,
            block.label, BlockType.normalize(block.block_type),
            block.slot_index, block.position,
            block.updated_at, block.id
        ))
        self.db.conn.commit()

    def set_block_calendar_event_id(
        self, block_id: str, event_id: Optional[str], calendar_id: Optional[str] = None
    ) -> bool:
        """Record which Google Calendar event a block owns.

        Purpose: CE-M1.3 -- the only writer of ``calendar_event_id`` and of
                 the calendar it is on, and it writes nothing else.
        Spec:    docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m13
        Tests:   tests/test_time_block_crud.py::test_cem13_recording_an_event_id_leaves_the_block_where_it_was

        Deliberately not ``update_time_block``. The exporter reads a day,
        talks to Google, and comes back to write the ids it got -- by which
        time the user may have dragged a block to another box on the screen
        the export was started from. Writing a whole block back here would
        restore the slot and position the exporter read minutes ago and move
        work nobody asked to move (P39 -- an operation whose output lands
        inside its own input).

        The calendar is written with the id, never separately: an event id
        means nothing without the calendar it is on, and the two kept apart
        could disagree. Clearing the id clears the calendar with it, so a
        ``calendar_event_calendar_id`` without an id is not a state this can
        produce.

        Returns whether a row was actually written. The block can be deleted
        while the export is talking to Google -- it is a background thread and
        the day is still clickable -- and an UPDATE matching no rows is not an
        error to SQLite. Returning None made that case indistinguishable from
        a recorded id, so the export counted a success for a block that no
        longer existed and left the event it had just made behind (P6 -- a
        status checked against the thing it claims).
        """
        cursor = self.db.conn.execute(
            """
            UPDATE time_blocks
            SET calendar_event_id = ?, calendar_event_calendar_id = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                event_id,
                calendar_id if event_id else None,
                datetime.now().isoformat(),
                block_id,
            ),
        )
        self.db.conn.commit()
        return cursor.rowcount == 1

    def get_time_blocks(self, block_date: str) -> List[TimeBlock]:
        """Blocks for one date, in the order the day runs.

        Ordered by ``slot_index`` then ``position`` then ``start_time``: which
        box, then where in the box, then a stable tie-break. The last key
        carries rows written before the grid existed -- they have no
        ``slot_index`` at all, and SQLite sorts NULL first, so they come out
        in the order their old clock times give them until
        ``adopt_legacy_day`` places them.

        Spec:  docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m6
        Tests: tests/test_time_block_crud.py::test_tgm61_two_blocks_share_a_slot
        """
        rows = self.db.conn.execute(
            """
            SELECT * FROM time_blocks
            WHERE block_date = ?
            ORDER BY slot_index, position, start_time
            """,
            (block_date,)
        ).fetchall()
        return [self._row_to_time_block(row) for row in rows]

    # =================================================================
    # The 30-minute grid (TG-M6)
    #
    # Every write is "put this block in that box". The clock times are
    # derived from the box and written alongside in the same transaction, so
    # a row never exists claiming a time its box does not give it.
    # Spec: docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m6
    # =================================================================

    def get_time_block(self, block_id: str) -> Optional[TimeBlock]:
        """One block by id, or ``None``."""
        row = self.db.conn.execute(
            "SELECT * FROM time_blocks WHERE id = ?", (block_id,)
        ).fetchone()
        return self._row_to_time_block(row) if row else None

    def _next_position_in_slot(
        self, block_date: str, slot_index: int, ignoring: Optional[str] = None
    ) -> int:
        """One past the highest position already in that box.

        ``position`` orders tasks *within* a box now. A box holds more than
        one task, so this is what settles which title is drawn first and keeps
        that answer the same between loads.
        """
        row = self.db.conn.execute(
            """
            SELECT MAX(position) AS highest FROM time_blocks
            WHERE block_date = ? AND slot_index = ? AND id IS NOT ?
            """,
            (block_date, int(slot_index), ignoring),
        ).fetchone()
        highest = row["highest"] if row and row["highest"] is not None else 0
        return int(highest) + 1

    def _settle_block_on_slot(
        self,
        block: TimeBlock,
        slot_index: int,
        bounds,
        keep_position: bool = False,
    ) -> None:
        """Give a block its box, its order in that box, and its clock times.

        One place, because a write that set the box and forgot the times would
        leave a row whose stored start is from wherever it used to be -- and
        nothing on screen reads the stored time, so it would stay wrong until
        somebody opened the database.

        ``keep_position`` is for a caller that is changing something other than
        where the block sits. A block joins the end of the box it arrives in,
        which is right for a drop and wrong for a resize: ``position`` is what
        a box's order is read from, and making a task longer is not a gesture
        about its order. The default is off, so a drop onto the box a block is
        already in still moves it to the end -- that is the only reordering
        gesture a box has, and it is what ``place_block_at`` documents.
        """
        from .time_block_layout import times_for_slot

        target = int(slot_index)
        if not keep_position:
            block.position = self._next_position_in_slot(
                block.block_date, target, ignoring=block.id
            )
        block.slot_index = target
        block.start_time, block.end_time = times_for_slot(
            slot_index, block.planned_minutes, bounds
        )

    def _refuse_unless_it_fits(
        self,
        block_date: str,
        slot_index: int,
        minutes: int,
        bounds,
        ignoring=None,
        day_span=None,
        placing_lunch: bool = False,
    ) -> None:
        """Raise ``SlotRefusedError`` unless the grid allows this placement.

        ``day_span`` is the day as it is **drawn**. Pass it from any caller
        whose box index came off the screen. Left out, ``can_place`` checks
        ``template_span(bounds)`` alone -- Day Settings' hours, with no
        stretching to this date's blocks, which is what this docstring claimed
        until 2026-11-12 and is the proximate cause of LM-6 and LMM-A1. Omit
        it only where the template is the rule on purpose: AutoLoad and the
        break button.
        """
        from .time_block_layout import SlotRefusedError, can_place, slots_for_minutes

        reason = can_place(
            self.get_time_blocks(block_date),
            bounds,
            slot_index,
            slots_for_minutes(minutes),
            ignoring=ignoring,
            day_span=day_span,
            placing_lunch=placing_lunch,
            # CIP D2 -- read here, so no caller of this writer can forget the
            # date's calendar events.
            committed=self._committed_for(block_date, bounds),
        )
        if reason:
            raise SlotRefusedError(reason)

    def add_block_at(
        self, block: TimeBlock, slot_index: int, bounds, day_span=None,
        after_block_id: Optional[str] = None,
        at_top: bool = False,
    ) -> TimeBlock:
        """Create a block in a particular box.

        Purpose: TG-M9 -- an item dropped on the 10:00 box becomes a block at
                 the 10:00 box, not one appended to the end of the day.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m6
        Tests:   tests/test_time_block_crud.py::test_tgm61_two_blocks_share_a_slot

        The fit is checked before anything is written, so a refusal leaves the
        day exactly as it was rather than rolling a write back. ``day_span``
        is as ``_refuse_unless_it_fits`` documents it -- the day as drawn.

        ``after_block_id`` and ``at_top`` are PF-M3: a box orders its blocks by
        ``position`` and a drop joins the end, which is right for an unrelated
        task and wrong for one dragged as a continuation of other work. Given a
        block, the new one goes directly behind it; given ``at_top``, it goes
        in front of everything in the box and the rest move down one.
        """
        placing_lunch = BlockType.normalize(block.block_type) == BlockType.LUNCH
        if placing_lunch and any(
            BlockType.normalize(other.block_type) == BlockType.LUNCH
            for other in self.get_time_blocks(block.block_date)
        ):
            # BSF-M6 (LMM-A2): this is the only write that inserts a block, so
            # refusing here is what keeps a date to one lunch. The screen moves
            # the lunch it has (``place_block_at``) rather than adding one.
            from .time_block_layout import SlotRefusal, SlotRefusedError

            raise SlotRefusedError(SlotRefusal.LUNCH_EXISTS)
        self._refuse_unless_it_fits(
            block.block_date,
            slot_index,
            block.planned_minutes,
            bounds,
            day_span=day_span,
            # PF-M8 -- a lunch block defines the lunch it sits on, so it cannot
            # be refused by the lunch it is replacing or moving.
            placing_lunch=placing_lunch,
        )
        with self.transaction() as conn:
            self._settle_block_on_slot(block, slot_index, bounds)
            position = 1 if at_top else None
            if after_block_id:
                position = self._position_after(conn, after_block_id)
            if position is not None:
                self._insert_at(conn, block, slot_index, position)
            self.create_time_block(block)
        return block

    def _position_after(self, conn, after_block_id: str) -> Optional[int]:
        """The position directly behind that block, or ``None`` if it is gone.

        Purpose: PF-M3 -- a caller that identified a partner from the day it
                 read is not wrong when the row has gone since; it just has no
                 partner to sit behind, and the block keeps the end-of-box
                 position ``_settle_block_on_slot`` gave it.
        Spec:    docs/unused-docs/implementation_plan_2026-11-10_plan_walk_followups.md#pf-m3
        Tests:   tests/test_plan_screen.py::test_pfm31_a_child_lands_after_its_parent
        """
        row = conn.execute(
            "SELECT position FROM time_blocks WHERE id = ?", (after_block_id,)
        ).fetchone()
        return None if row is None else int(row["position"]) + 1

    def _insert_at(
        self, conn, block: TimeBlock, slot_index: int, position: int
    ) -> None:
        """Put ``block`` at this position in its box, moving the rest down one.

        Purpose: PF-M3 -- one place decides what "here" means, so the top of a
                 box and the place behind a partner cannot disagree about the
                 order.
        Spec:    docs/unused-docs/implementation_plan_2026-11-10_plan_walk_followups.md#pf-m3
        Tests:   tests/test_plan_screen.py::test_pfm35_a_continuation_lands_on_top

        Scoped to ``(block_date, slot_index)``: positions are per box, so a
        shift that ran wider would renumber other boxes and other days.
        """
        conn.execute(
            """
            UPDATE time_blocks
            SET position = position + 1
            WHERE block_date = ? AND slot_index = ?
              AND position >= ? AND id IS NOT ?
            """,
            (block.block_date, int(slot_index), int(position), block.id),
        )
        block.position = int(position)

    def shift_all_slots(self, by: int) -> int:
        """Renumber every date's blocks so they keep their clock times when Day Start moves.

        Purpose: PD-M5.5 -- a block's ``slot_index`` is its position counted
                 from Day Start, not a time. Moving Day Start back two boxes
                 without renumbering slides every planned task an hour earlier
                 on the grid while its stored ``start_time`` still says
                 otherwise, so the day on screen and the day in the row
                 disagree and neither is marked wrong.
        Spec:    docs/unused-docs/implementation_plan_2026-11-06_plan_day_controls.md#pd-m5
        Tests:   tests/test_time_block_crud.py::test_pdm55_blocks_keep_their_times_when_the_day_grows

        Every date, not the one being looked at. ``plan_day_start`` is a single
        setting and ``DayBounds.from_settings`` reads it for whatever date is
        on screen, so there is no such thing as renumbering one day: a version
        of this that filtered on ``block_date`` left every *other* date drawn
        half an hour early with its own row still saying the old time -- the
        exact disagreement above, one date over, and the reason the method
        exists at all.

        ``start_time`` and ``end_time`` are deliberately not touched: they are
        the fact being preserved. Blocks with no slot index are left alone --
        they are already outside the grid, and giving them one here would be
        the adoption that TG-M5 gates on a confirmed day shape.
        """
        if not int(by):
            return 0
        with self.transaction() as conn:
            cursor = conn.execute(
                """
                UPDATE time_blocks
                SET slot_index = slot_index + ?, updated_at = ?
                WHERE slot_index IS NOT NULL
                """,
                (int(by), datetime.now().isoformat()),
            )
            return cursor.rowcount

    def shift_day_start(self, old_start: str, new_start: str, write_settings) -> int:
        """Move Day Start and renumber every block so each keeps its clock time.

        Purpose: PD-M14.4 -- the Day Settings hours are a template for a blank
                 day. Moving them must not move work already planned, which it
                 did when a block's box was kept and its time re-derived.
        Spec:    docs/unused-docs/implementation_plan_2026-11-13_day_start_keeps_clock_times.md
        Tests:   tests/test_time_block_crud.py::test_pdm144_changing_the_hours_keeps_clock_times
                 tests/test_time_block_crud.py::test_pdm144_a_renumber_that_fails_leaves_the_hours_alone

        ``write_settings`` saves the new hours and returns whether it did. It
        runs inside the renumber's transaction, so a False or a raise rolls the
        renumber back: the hours on disk and the boxes in the table never
        describe two different days. Returns how many blocks were renumbered.

        A move that is not a whole number of boxes is refused with
        ``DayStartStepError`` while any block has a box, because no renumber
        keeps a 09:00 block at 09:00 on a grid that starts at 08:45.
        """
        from .time_block_layout import SLOT_MINUTES, parse_hhmm

        delta = parse_hhmm(old_start) - parse_hhmm(new_start)
        by = delta // SLOT_MINUTES
        if delta % SLOT_MINUTES:
            planned = self.db.conn.execute(
                "SELECT COUNT(*) FROM time_blocks WHERE slot_index IS NOT NULL"
            ).fetchone()[0]
            if planned:
                raise DayStartStepError(
                    f"Day Start can only move in {SLOT_MINUTES}-minute steps while"
                    " Time Blocks are planned"
                )
            by = 0
        with self.transaction():
            moved = self.shift_all_slots(by)
            if not write_settings():
                raise SettingsNotWrittenError("the settings file was not written")
        return moved

    def repair_slots_from_times(self, block_date: str, bounds) -> "SlotRepair":
        """Put each block on this date back in the box its recorded time names.

        Purpose: PD-M14.7 -- before PD-M14.4, a Day Start change kept every
                 block's box and so moved it on the clock, while its row kept
                 the time it was planned at. That recorded time is the one the
                 user chose, so it is the one kept.
        Spec:    docs/unused-docs/implementation_plan_2026-11-13_day_start_keeps_clock_times.md
        Tests:   tests/test_time_block_crud.py::test_pdm147_a_block_is_put_back_on_the_time_it_was_planned_at
                 tests/test_time_block_crud.py::test_pdm147_a_day_that_agrees_is_not_touched
                 tests/test_time_block_crud.py::test_pdm147_a_repair_that_does_not_fit_writes_nothing

        Writes nothing when every box agrees with its time, so running it on
        every load is the "once": the second run finds nothing to do. Blocks
        with no box are adoption's (TG-M5), and a time that cannot be read is
        left where it is and counted in ``unreadable``. A time that is not the
        start of any box under this Day Start (09:00 on a day that starts at
        08:15) cannot be put back exactly, so it is left too and counted in
        ``misaligned``: flooring it would move the block to a time nobody
        recorded and then report it as put back.

        All or nothing per date. If any moved block would not fit the repaired
        day -- outside the date, across lunch, a full box -- nothing is written
        and ``refused`` names why, so the day is never half on one clock and
        half on another. That includes a block that does not move: a lunch
        block put back over it would push it off the grid.
        """
        from .time_block_layout import (
            SLOT_MINUTES,
            SlotRefusal,
            build_day_grid,
            can_place,
            parse_hhmm,
            slot_index_for_time,
            slot_span_of,
            span_for_blocks,
        )

        blocks = self.get_time_blocks(block_date)
        targets: dict = {}
        unreadable = 0
        misaligned = 0
        for block in blocks:
            if block.slot_index is None:
                continue
            target = slot_index_for_time(block.start_time, bounds, allow_before=True)
            if target is None:
                unreadable += 1
                continue
            # Before the same-box test: a 09:00 block in the 08:45 box of an
            # 08:15 day agrees with the floor and still is not at 09:00.
            recorded = parse_hhmm(block.start_time)
            if bounds.day_start_minutes + target * SLOT_MINUTES != recorded:
                misaligned += 1
                continue
            if target == int(block.slot_index):
                continue
            targets[block.id] = target

        def result(moved, refused):
            return SlotRepair(
                moved=moved,
                refused=refused,
                mismatched=len(targets),
                unreadable=unreadable,
                misaligned=misaligned,
            )

        if not targets:
            return result([], None)

        repaired = [
            replace(block, slot_index=targets[block.id]) if block.id in targets else block
            for block in blocks
        ]
        committed = self._committed_for(block_date, bounds)
        drawn = span_for_blocks(repaired, bounds, committed=committed)
        for block in repaired:
            if block.id not in targets:
                continue
            # CIP-M3.3 -- a block put back onto a meeting refuses the date, as
            # a full box does. Checked here rather than through ``can_place``,
            # whose D12 exemption would read the block's *new* box as one it
            # already covers.
            if committed.intersection(
                range(block.slot_index, block.slot_index + slot_span_of(block))
            ):
                return result([], SlotRefusal.SLOT_COMMITTED)
            reason = can_place(
                repaired,
                bounds,
                block.slot_index,
                slot_span_of(block),
                ignoring=block.id,
                day_span=drawn,
                placing_lunch=BlockType.normalize(block.block_type) == BlockType.LUNCH,
            )
            if reason is not None:
                return result([], reason)

        # A block that does not move is not checked above, and a lunch put
        # back over it would take it off the grid with nothing said.
        off_now = {block.id for block in build_day_grid(blocks, bounds).outside}
        off_after = {block.id for block in build_day_grid(repaired, bounds, drawn).outside}
        if off_after - off_now:
            return result([], SlotRefusal.CROSSES_LUNCH)

        now = datetime.now().isoformat()
        with self.transaction() as conn:
            for block_id, target in targets.items():
                conn.execute(
                    "UPDATE time_blocks SET slot_index = ?, updated_at = ? WHERE id = ?",
                    (int(target), now, block_id),
                )
        return result(list(targets), None)

    def place_block_at(
        self, block_id: str, slot_index: int, bounds, day_span=None
    ) -> TimeBlock:
        """Move an existing block to another box.

        Purpose: TG-M11 -- dragging a block up or down the day.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m6
        Tests:   tests/test_time_block_crud.py::test_tgm62_a_failed_move_writes_nothing

        The block does not count against the room in the box it is moving to
        if it is already there, which is what lets it be nudged inside a full
        box instead of being refused by its own presence.

        ``day_span`` is PF-M9, as ``_refuse_unless_it_fits`` documents it:
        the day as the screen has **drawn** it, which is wider than the
        template whenever blocks sit past either end. An earlier version of
        this line said "the day that will exist rather than the one on
        screen", which read as though the call could widen the day; it cannot
        (PBG-A3).
        """
        block = self.get_time_block(block_id)
        if block is None:
            raise ValueError(f"no time block {block_id!r}")

        self._refuse_unless_it_fits(
            block.block_date, slot_index, block.planned_minutes, bounds,
            ignoring=block.id,
            day_span=day_span,
            # PF-M8 -- moving the day's lunch is not a collision with it.
            placing_lunch=BlockType.normalize(block.block_type) == BlockType.LUNCH,
        )
        with self.transaction():
            self._settle_block_on_slot(block, slot_index, bounds)
            self.update_time_block(block)
        return block

    def move_block_to_date(
        self, block_id: str, to_date: str, slot_index: int, bounds, day_span=None
    ) -> Tuple[TimeBlock, Optional[str]]:
        """Move a block to a box on another date, or on its own.

        Purpose: CIP-M6.7 -- dragging a block from one day of the week to
                 another.
        Spec:    docs/unused-docs/implementation_plan_2026-11-14_week_block_drag.md
        Tests:   tests/test_time_block_crud.py::test_cipm67_a_block_moves_to_another_date

        The fit is checked on ``to_date``, with ``day_span`` as that date is
        drawn, before anything is written. The date, the box and the times
        are then written together.

        A block moved to **another** date forgets its Google Calendar event
        (B8). The event carries a marker naming the old date, and an update
        never rewrites it, so keeping the id would leave an event that no
        later export of either date could clean up. The next export of the
        new date makes a fresh one; the next export of the old date removes
        the old one as an orphan. A move within one date keeps the id.

        Returns the moved block and the event id it forgot (``None`` when it
        had none), read from the row, not from whatever the caller drew.

        Lunch does not move between dates: each date has one, set from Day
        Settings, and moving it would leave one date with two and the other
        with none (BSF-M6).
        """
        block = self.get_time_block(block_id)
        if block is None:
            raise ValueError(f"no time block {block_id!r}")
        if block.block_date == to_date:
            return self.place_block_at(block_id, slot_index, bounds, day_span=day_span), None
        if BlockType.normalize(block.block_type) == BlockType.LUNCH:
            raise ValueError("Lunch stays on its own date — move it on that day")

        forgotten = block.calendar_event_id
        self._refuse_unless_it_fits(
            to_date, slot_index, block.planned_minutes, bounds, day_span=day_span,
        )
        with self.transaction() as conn:
            block.block_date = to_date
            self._settle_block_on_slot(block, slot_index, bounds)
            conn.execute(
                "UPDATE time_blocks SET block_date = ? WHERE id = ?", (to_date, block.id)
            )
            self.update_time_block(block)
            self.set_block_calendar_event_id(block.id, None)
        block.calendar_event_id = None
        block.calendar_event_calendar_id = None
        return block, forgotten

    def set_block_length(
        self, block_id: str, minutes: int, bounds, day_span=None
    ) -> TimeBlock:
        """Change a block's length, keeping it where it is.

        Purpose: TG-M11 -- the right-click menu's lengths.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m6
        Tests:   tests/test_time_block_crud.py::test_tgm112_a_resize_that_does_not_fit_is_refused
                 tests/test_time_block_crud.py::test_pbga3_a_block_on_a_drawn_box_can_be_resized

        A length that would not fit from where the block sits is refused and
        the block does not move. Silently sliding it somewhere it does fit
        would answer a question the user did not ask.

        ``day_span`` as ``_refuse_unless_it_fits`` documents it. Without the
        parameter, which is how this shipped until 2026-11-12, every length
        was refused on a box the drawn day added -- the length the block
        already had included, so the menu was dead there (PBG-A3). With it,
        a length is still refused when it would run past the last drawn box,
        because that box is not on the day: widening the day is **Later**'s
        job, not this call's.
        """
        from .time_block_layout import clamp_block_minutes

        block = self.get_time_block(block_id)
        if block is None:
            raise ValueError(f"no time block {block_id!r}")
        if block.slot_index is None:
            raise ValueError(f"time block {block_id!r} is not on the grid")

        wanted = clamp_block_minutes(minutes)
        self._refuse_unless_it_fits(
            block.block_date, block.slot_index, wanted, bounds, ignoring=block.id,
            day_span=day_span,
            # PF-M8 -- as the move paths, for the same reason.
            placing_lunch=BlockType.normalize(block.block_type) == BlockType.LUNCH,
        )
        with self.transaction():
            block.planned_minutes = wanted
            self._settle_block_on_slot(
                block, block.slot_index, bounds, keep_position=True
            )
            self.update_time_block(block)
        return block

    def adopt_legacy_day(self, block_date: str, bounds) -> List[str]:
        """Give a box to every block on this day that has never had one.

        Purpose: TG-M5 -- the days already in the database, mapped onto the
                 grid the first time that day is opened.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m5
        Tests:   tests/test_time_block_schema.py::test_tgm51_existing_times_map_to_slots

        Done here rather than in the schema migration because a stored 09:30
        is box 3 under an 08:00 day and box 1 under a 09:00 one -- the mapping
        needs the user's Day Start, which ``database.py`` knows nothing about.

        Two cases, and the difference is whether the row holds a time the user
        can be said to have chosen:

        * **A readable start time** goes on the box that time names, or
          nowhere. If that box will not hold it -- the time is past Day End,
          before Day Start, in lunch, or the box is already full -- the block
          keeps its ``NULL`` and ``build_day_grid`` surfaces it as outside the
          day (P2). It is not quietly dropped, and it is not slid to the
          nearest free box: that would move planned work to an hour the user
          never picked and say nothing about it. The user moves it or shortens
          it.
        * **No readable start time** -- a row written between a create and its
          repack, which the old model allowed -- takes the first box that will
          hold it. There is no time to honour, so this invents nothing.
        """
        from .time_block_layout import (
            TimeFormatError,
            can_place,
            day_grid,
            parse_hhmm,
            slot_index_for_time,
            slots_for_minutes,
        )

        rows = self.db.conn.execute(
            """
            SELECT * FROM time_blocks
            WHERE block_date = ? AND slot_index IS NULL
            ORDER BY position, start_time
            """,
            (block_date,),
        ).fetchall()
        if not rows:
            return []

        every_box = range(len(day_grid(bounds)))
        # CIP D2 -- a block is never adopted onto a box a meeting holds.
        committed = self._committed_for(block_date, bounds)
        adopted: List[str] = []
        with self.transaction():
            for row in rows:
                block = self._row_to_time_block(row)
                span = slots_for_minutes(block.planned_minutes)

                try:
                    parse_hhmm(block.start_time)
                except TimeFormatError:
                    # Nothing to honour, so any box that fits will do.
                    candidates = every_box
                else:
                    # One candidate only. A readable time is the user's
                    # choice; the single box it names is the only box this
                    # block may be adopted onto.
                    named = slot_index_for_time(block.start_time, bounds)
                    candidates = [] if named is None else [named]

                for candidate in candidates:
                    if can_place(
                        self.get_time_blocks(block_date), bounds, candidate, span,
                        committed=committed,
                    ):
                        continue
                    self._settle_block_on_slot(block, candidate, bounds)
                    self.update_time_block(block)
                    adopted.append(block.id)
                    break
        return adopted

    # ``repack_day``, ``repack_all_days`` and ``reorder_time_blocks`` were
    # here. Every one of them existed to re-derive stored clock times from a
    # day's order. A block's box is stored relative to Day Start, so its times
    # follow from the box on read and a settings change writes nothing at all
    # (TG-M6.4). ``place_block_at`` above replaces the reorder.

    def get_items_for_start_date(
        self,
        start_date: str,
        status_filter: Optional[str] = "open",
    ) -> List[ActionItem]:
        """Action items whose start date *is* this date.

        Purpose: TB-M7 -- requirement 2, the list the planner blocks from.
        Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_blocks.md#tb-m2
        Tests:   tests/test_time_block_crud.py::test_tbm24_start_date_filter_is_exact

        Exactly this date, not "on or before" -- the user's decision. The
        consequence is documented where the user will meet it: an item whose
        start date is wrong does not appear on the day being planned, so start
        dates have to be right *before* time blocking, and the user guide says
        so in those words.

        Week rows (``item_type = 'week'``) are excluded: they are containers for
        other items' scheduling, not work anyone sits down and does.
        """
        query = """
            SELECT * FROM action_items
            WHERE start_date = ?
              AND COALESCE(item_type, 'daily') != 'week'
        """
        params: List[Any] = [start_date]

        if status_filter:
            query += " AND status = ?"
            params.append(status_filter)

        query += " ORDER BY priority_score DESC, title COLLATE NOCASE"

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    def get_blocked_item_ids(self, block_date: str) -> set:
        """Ids of items that already hold a block on this date.

        The item list marks these rather than hiding them: an item can genuinely
        need two blocks in a day, and silently removing it from the list would
        look like the item had vanished.
        """
        rows = self.db.conn.execute(
            "SELECT DISTINCT item_id FROM time_blocks WHERE block_date = ? AND item_id IS NOT NULL",
            (block_date,)
        ).fetchall()
        return {row["item_id"] for row in rows}

    def delete_time_block(self, block_id: str):
        """Delete a time block."""
        self.db.conn.execute("DELETE FROM time_blocks WHERE id = ?", (block_id,))
        self.db.conn.commit()

    # ==================== WORK LOGS ====================

    def create_work_log(self, log: WorkLog) -> str:
        """Create a work log entry.

        Purpose: RP-2.4 — persist the session, including the reward-protocol
                 audit trail when the session ran through the reward path.
        Spec:    docs/spec_2026-08-23_dopamine_reward_protocol.md#22-work_logs--add-reward-protocol-audit-columns
        Tests:   tests/test_reward_protocol_schema.py::test_rp24_work_log_reward_fields_round_trip
        """
        self.db.conn.execute("""
            INSERT INTO work_logs (
                id, item_id, started_at, ended_at, minutes, note,
                deliverable_snapshot, deliverable_completed, savor_delivered,
                celebration_type, phase,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            log.id, log.item_id, log.started_at, log.ended_at,
            log.minutes, log.note,
            log.deliverable_snapshot,
            1 if log.deliverable_completed else 0,
            1 if log.savor_delivered else 0,
            log.celebration_type, log.phase,
            log.created_at
        ))
        self.db.conn.commit()
        return log.id

    def get_work_logs(self, item_id: str) -> List[WorkLog]:
        """Get all work logs for an action item."""
        rows = self.db.conn.execute(
            "SELECT * FROM work_logs WHERE item_id = ? ORDER BY started_at",
            (item_id,)
        ).fetchall()
        return [self._row_to_work_log(row) for row in rows]

    def get_total_actual_minutes(self, item_id: str) -> int:
        """Get total actual minutes logged for an item."""
        result = self.db.conn.execute(
            "SELECT SUM(minutes) FROM work_logs WHERE item_id = ?",
            (item_id,)
        ).fetchone()
        return result[0] or 0

    # ==================== STATS ====================

    def get_planned_vs_actual_stats(self) -> List[Dict[str, Any]]:
        """
        Get planned vs actual statistics for all items with work logs.

        Returns:
            List of dicts with item info, planned minutes, and actual minutes
        """
        query = """
            SELECT
                ai.id,
                ai.title,
                ai.who,
                ai.category,
                ai.size,
                ai.planned_minutes,
                COALESCE(SUM(wl.minutes), 0) as actual_minutes
            FROM action_items ai
            LEFT JOIN work_logs wl ON ai.id = wl.item_id
            WHERE ai.planned_minutes IS NOT NULL
            GROUP BY ai.id
            ORDER BY ai.updated_at DESC
        """
        rows = self.db.conn.execute(query).fetchall()

        stats = []
        for row in rows:
            stats.append({
                "id": row["id"],
                "title": row["title"],
                "who": row["who"],
                "category": row["category"],
                "size": row["size"],
                "planned_minutes": row["planned_minutes"],
                "actual_minutes": row["actual_minutes"],
                "variance": row["actual_minutes"] - (row["planned_minutes"] or 0)
            })

        return stats

    # ==================== UTILITY ====================

    def get_distinct_who_values(self) -> List[str]:
        """Get all distinct 'who' values from action items."""
        rows = self.db.conn.execute(
            "SELECT DISTINCT who FROM action_items ORDER BY who"
        ).fetchall()
        return [row["who"] for row in rows]

    def get_distinct_groups(self) -> List[str]:
        """Get all distinct group values."""
        rows = self.db.conn.execute(
            'SELECT DISTINCT "group" FROM action_items WHERE "group" IS NOT NULL ORDER BY "group"'
        ).fetchall()
        return [row["group"] for row in rows]

    def get_distinct_categories(self) -> List[str]:
        """Get all distinct category values."""
        rows = self.db.conn.execute(
            "SELECT DISTINCT category FROM action_items WHERE category IS NOT NULL ORDER BY category"
        ).fetchall()
        return [row["category"] for row in rows]

    def update_organizational_factor(self, factor_type: str, old_value: str, new_value: str):
        """Update an organizational factor value across all items."""
        if factor_type == "group":
            self.db.conn.execute(
                'UPDATE action_items SET "group" = ? WHERE "group" = ?',
                (new_value, old_value)
            )
        elif factor_type == "category":
            self.db.conn.execute(
                'UPDATE action_items SET category = ? WHERE category = ?',
                (new_value, old_value)
            )
        self.db.conn.commit()

    def delete_organizational_factor(self, factor_type: str, value: str, replacement: Optional[str]):
        """Delete an organizational factor value, optionally replacing with another value."""
        if factor_type == "group":
            if replacement is None:
                # Clear the value
                self.db.conn.execute(
                    'UPDATE action_items SET "group" = NULL WHERE "group" = ?',
                    (value,)
                )
            else:
                # Replace with another value
                self.db.conn.execute(
                    'UPDATE action_items SET "group" = ? WHERE "group" = ?',
                    (replacement, value)
                )
        elif factor_type == "category":
            if replacement is None:
                # Clear the value
                self.db.conn.execute(
                    'UPDATE action_items SET category = NULL WHERE category = ?',
                    (value,)
                )
            else:
                # Replace with another value
                self.db.conn.execute(
                    'UPDATE action_items SET category = ? WHERE category = ?',
                    (replacement, value)
                )
        self.db.conn.commit()

    # ==================== CONTACTS ====================

    def create_contact(self, contact: Contact) -> int:
        """
        Create a new contact.

        Returns:
            ID of created contact
        """
        contact.updated_at = datetime.now().isoformat()

        cursor = self.db.conn.execute("""
            INSERT INTO contacts (
                name, contact_type, email, phone, notes, is_active,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            contact.name, contact.contact_type, contact.email,
            contact.phone, contact.notes, 1 if contact.is_active else 0,
            contact.created_at, contact.updated_at
        ))

        self.db.conn.commit()
        return cursor.lastrowid

    def get_contact(self, contact_id: int) -> Optional[Contact]:
        """Get contact by ID."""
        row = self.db.conn.execute(
            "SELECT * FROM contacts WHERE id = ?",
            (contact_id,)
        ).fetchone()

        if row:
            return self._row_to_contact(row)
        return None

    def get_contact_by_name(self, name: str) -> Optional[Contact]:
        """Get contact by name (case-sensitive exact match)."""
        row = self.db.conn.execute(
            "SELECT * FROM contacts WHERE name = ?",
            (name,)
        ).fetchone()

        if row:
            return self._row_to_contact(row)
        return None

    def get_all_contacts(self, active_only: bool = True) -> List[Contact]:
        """
        Get all contacts.

        Args:
            active_only: If True, only return active contacts

        Returns:
            List of contacts sorted by name
        """
        query = "SELECT * FROM contacts"
        if active_only:
            query += " WHERE is_active = 1"
        query += " ORDER BY name"

        rows = self.db.conn.execute(query).fetchall()
        return [self._row_to_contact(row) for row in rows]

    # ==================== INTERNAL HELPERS ====================

    def _validate_weekly_tactic_link(self, item: ActionItem):
        """WT-INV4 — a weekly_tactic_id must name an existing item_type='week' row.

        Purpose: keep the tactic link from pointing at an ordinary daily item,
                 which would make "which week is this filed under" unanswerable.
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1d3
        Tests:   tests/test_weekly_tactic_link_migration.py::test_wt_m1d3_tactic_must_be_week_item

        SQLite cannot express this as a CHECK on an existing table, so it is
        enforced here — on every write path, not only the editor.
        """
        if not item.weekly_tactic_id:
            return
        if item.weekly_tactic_id == item.id:
            raise ValueError("An item cannot be its own Weekly Tactic.")
        row = self.db.conn.execute(
            "SELECT item_type FROM action_items WHERE id = ?",
            (item.weekly_tactic_id,),
        ).fetchone()
        if row is None:
            raise ValueError(
                f"Weekly Tactic {item.weekly_tactic_id!r} does not exist."
            )
        if row["item_type"] != "week":
            raise ValueError(
                f"Weekly Tactic {item.weekly_tactic_id!r} is not a week item "
                f"(item_type={row['item_type']!r})."
            )

    def _validate_week_item(self, item: ActionItem):
        """WT-M1.C.4 — a week item must name an Annual Plan Element.

        Purpose: SQLite treats NULLs as distinct, so a week item with a NULL APE
                 slips straight past the WT-INV5 unique index. Requiring the APE
                 is what makes the index mean what the invariant says.
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1c4
        Tests:   tests/test_weekly_tactic_schema.py::test_wt_m1c4_week_item_requires_ape
        """
        if item.item_type == "week" and not item.annual_plan_element_id:
            raise ValueError(
                "A Weekly Tactic must belong to an Annual Plan Element "
                "(annual_plan_element_id is required for item_type='week')."
            )

    def _stamp_segment_from_relationships(self, item: ActionItem):
        """Ensure segment_description_id is set based on week action or parent links."""
        if item.segment_description_id:
            return

        # AWA-A1 — `parent_of`, so the parent branch reaches a Weekly Tactic
        # named in `weekly_tactic_id`. Both Add buttons write that column now,
        # and with `item.parent_id` the only remaining route was the item's own
        # Annual Plan Element: a tactic whose APE row has been deleted (there
        # is no foreign key, and both week panels list such a tactic on
        # purpose) left every item added under it with no segment at all, and
        # so with no segment accent on any screen.
        segment_id = self._derive_segment_id(
            item.week_action_id, parent_of(item), item.annual_plan_element_id
        )

        if segment_id:
            item.segment_description_id = segment_id

    def _normalize_week_item_dates(self, item: ActionItem):
        """Force weekly items to align with the configured first-day-of-week."""
        if item.item_type != "week":
            return

        bounds = self._compute_week_bounds(item.start_date, item.due_date, self._get_first_day_of_week())
        if not bounds:
            return

        item.start_date, item.due_date = bounds

    def _normalize_week_item_group(self, item: ActionItem):
        """Reserve group label for weekly tactics so they are easy to filter/report."""
        if item.item_type == "week":
            item.group = "Weekly Tactic"

    def _segment_from_week_action(self, week_action_id: Optional[str]) -> Optional[str]:
        if not week_action_id:
            return None
        row = self.db.conn.execute(
            "SELECT segment_description_id FROM week_actions WHERE id = ?",
            (week_action_id,),
        ).fetchone()
        segment_id = row["segment_description_id"] if row else None
        return segment_id

    def _resolve_segment_id_by_name(self, name):
        """First segment description matching this name, or None.

        Used only where nothing is persisted (see _segment_from_annual_plan).
        Link WRITES go through resolve_segment_id_exact, which refuses to guess.
        """
        text = (name or "").strip()
        if not text:
            return None
        row = self.db.conn.execute(
            "SELECT id FROM segment_descriptions WHERE LOWER(name) = LOWER(?) "
            "ORDER BY id",
            (text,),
        ).fetchone()
        return row["id"] if row else None

    def _segment_from_annual_plan(self, annual_plan_element_id: Optional[str]) -> Optional[str]:
        """The APE's segment, by id (RN-M2.B).

        Spec:  docs/spec_2026-08-19_rename_safe_links.md#rn-m2b
        Tests: tests/test_rename_safe_links.py::test_rn_item_segment_follows_the_ape_link_not_its_name

        Runs on every create_action_item, via _derive_segment_id. Its sibling
        _segment_from_week_action already read an id column; this one resolved
        the segment by matching annual_plan_elements.segment_name against
        segment_descriptions.name, so an APE carrying the CORRECT id and a
        drifted name derived None — and the item was stamped with no segment.

        The name is kept as a fallback for a row the migration could not
        resolve, and it goes through resolve_segment_id_exact so it cannot
        guess between two descriptions differing only by case.
        """
        if not annual_plan_element_id:
            return None
        row = self.db.conn.execute(
            "SELECT segment_name, segment_description_id "
            "FROM annual_plan_elements WHERE id = ?",
            (annual_plan_element_id,),
        ).fetchone()
        if not row:
            return None
        if row["segment_description_id"]:
            return row["segment_description_id"]
        exact = resolve_segment_id_exact(self.db.conn, row["segment_name"])
        if exact is not None:
            return exact
        # Nothing is persisted from here, so a by-name answer on an ambiguous
        # name is a display/derivation choice, not a written link. Stamping the
        # item with NO segment would be the worse outcome, and silent.
        return self._resolve_segment_id_by_name(row["segment_name"])

    def _get_first_day_of_week(self) -> int:
        """The configured first day of the week, from the one calendar.

        Spec:  docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m2b
        Tests: tests/test_weekly_tactic_cascade.py::test_wt_m4b_week_boundary_has_one_source

        This used to load settings itself while the re-filing engine held a
        calendar built once at startup. Changing "First day of week" mid-session
        then split them: the cascade created a week row on one boundary and the
        save immediately re-snapped it to the other, so the tactic could never
        be found again and the next move into that week hit the WT-INV5 index.
        """
        return self.week_calendar.first_day

    @property
    def week_calendar(self):
        """The week calendar, rebuilt when the setting changes.

        Cheap enough to check every call — ``AppSettings.load()`` is a small
        JSON read, and this replaces a call that already did exactly that.
        """
        from . import week_calendar as _wc

        current = _wc.WeekCalendar.from_settings()
        cached = self._week_calendar
        if (cached is None or cached.first_day != current.first_day
                or cached.rule != current.rule):
            self._week_calendar = current
            if self._weekly_tactic_engine is not None:
                self._weekly_tactic_engine.calendar = current
        return self._week_calendar

    def _derive_segment_id(
        self,
        week_action_id: Optional[str],
        parent_id: Optional[str],
        annual_plan_element_id: Optional[str],
    ) -> Optional[str]:
        segment_id = self._segment_from_week_action(week_action_id)
        if segment_id:
            return segment_id

        if parent_id:
            row = self.db.conn.execute(
                "SELECT segment_description_id, week_action_id, annual_plan_element_id FROM action_items WHERE id = ?",
                (parent_id,),
            ).fetchone()
            if row:
                if row["segment_description_id"]:
                    return row["segment_description_id"]
                segment_id = self._segment_from_week_action(row["week_action_id"])
                if segment_id:
                    return segment_id
                segment_id = self._segment_from_annual_plan(row["annual_plan_element_id"])
                if segment_id:
                    return segment_id

        return self._segment_from_annual_plan(annual_plan_element_id)

    def backfill_action_item_segments(self) -> int:
        """Populate missing segment ids and normalize weekly dates on historical action items."""
        rows = self.db.conn.execute(
            """
            SELECT id, week_action_id, parent_id, weekly_tactic_id,
                   annual_plan_element_id,
                   item_type, start_date, due_date, segment_description_id
            FROM action_items
            """
        ).fetchall()

        updated = 0
        now = datetime.now().isoformat()
        first_day = self._get_first_day_of_week()
        for row in rows:
            updates: Dict[str, Any] = {}

            if not row["segment_description_id"]:
                segment_id = self._derive_segment_id(
                    row["week_action_id"],
                    # AWA-A1 — the same relationship the stamp above reads, so
                    # the repair can reach rows whose only parent is a Weekly
                    # Tactic. `parent_id` first, as `parent_of` has it.
                    row["parent_id"] or row["weekly_tactic_id"],
                    row["annual_plan_element_id"],
                )
                if segment_id:
                    updates["segment_description_id"] = segment_id

            if row["item_type"] == "week":
                bounds = self._compute_week_bounds(row["start_date"], row["due_date"], first_day)
                if bounds:
                    start_date, due_date = bounds
                    if start_date != row["start_date"]:
                        updates["start_date"] = start_date
                    if due_date != row["due_date"]:
                        updates["due_date"] = due_date

            if updates:
                updates["updated_at"] = now
                set_clause = ", ".join(f"{key} = ?" for key in updates.keys())
                values = list(updates.values()) + [row["id"]]
                self.db.conn.execute(
                    f"UPDATE action_items SET {set_clause} WHERE id = ?",
                    values,
                )
                updated += 1

        if updated:
            self.db.conn.commit()
        return updated

    def normalize_title_who_fields(self) -> int:
        """Move trailing parenthetical who text into `who` when who is blank.

        Example: ``"Task name (Creative)"`` -> title ``"Task name"``, who ``"Creative"``.
        """
        rows = self.db.conn.execute(
            "SELECT id, title, who FROM action_items"
        ).fetchall()
        updated = 0
        now = datetime.now().isoformat()
        pattern = re.compile(r"^(?P<title>.+?)\s*\((?P<who>[^()]{2,40})\)\s*$")

        for row in rows:
            who = (row["who"] or "").strip()
            if who:
                continue
            title = (row["title"] or "").strip()
            if not title:
                continue
            match = pattern.match(title)
            if not match:
                continue

            clean_title = match.group("title").strip()
            parsed_who = match.group("who").strip()
            if not clean_title or not parsed_who:
                continue

            self.db.conn.execute(
                "UPDATE action_items SET title = ?, who = ?, updated_at = ? WHERE id = ?",
                (clean_title, parsed_who, now, row["id"]),
            )
            updated += 1

        if updated:
            self.db.conn.commit()
        return updated

    def _compute_week_bounds(
        self,
        start_date: Optional[str],
        due_date: Optional[str],
        first_day: int,
    ) -> Optional[Tuple[str, str]]:
        """WT-M2.B — delegates to the one owner of week identity.

        Spec:  docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m2b
        Tests: tests/test_week_numbering.py::test_wt_m2b1_no_direct_week_math_callers
        """
        return week_calendar.week_bounds_iso(start_date or due_date, first_day)

    def update_contact(self, contact: Contact):
        """Update an existing contact."""
        contact.updated_at = datetime.now().isoformat()

        self.db.conn.execute("""
            UPDATE contacts SET
                name = ?, contact_type = ?, email = ?, phone = ?,
                notes = ?, is_active = ?, updated_at = ?
            WHERE id = ?
        """, (
            contact.name, contact.contact_type, contact.email, contact.phone,
            contact.notes, 1 if contact.is_active else 0,
            contact.updated_at, contact.id
        ))

        self.db.conn.commit()

    def delete_contact(self, contact_id: int):
        """
        Delete a contact.

        Note: This will fail if there are action items referencing this contact
        due to foreign key constraints. Consider marking as inactive instead.
        """
        self.db.conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        self.db.conn.commit()

    def deactivate_contact(self, contact_id: int):
        """Mark a contact as inactive (soft delete)."""
        self.db.conn.execute(
            "UPDATE contacts SET is_active = 0, updated_at = ? WHERE id = ?",
            (datetime.now().isoformat(), contact_id)
        )
        self.db.conn.commit()

    def search_contacts(self, search_text: str, active_only: bool = True) -> List[Contact]:
        """Search contacts by name, email, or notes (case-insensitive)."""
        # Return empty list for empty search
        if not search_text or not search_text.strip():
            return []

        query = """
            SELECT * FROM contacts
            WHERE (name LIKE ? COLLATE NOCASE
                   OR email LIKE ? COLLATE NOCASE
                   OR notes LIKE ? COLLATE NOCASE
                   OR phone LIKE ? COLLATE NOCASE)
        """
        search_pattern = f"%{search_text}%"
        params = [search_pattern, search_pattern, search_pattern, search_pattern]

        if active_only:
            query += " AND is_active = 1"

        query += " ORDER BY name COLLATE NOCASE"

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_contact(row) for row in rows]

    # ==================== CONTACT LINKS ====================

    def add_contact_link(self, link: ContactLink):
        """Add a link to a contact."""
        self.db.conn.execute("""
            INSERT INTO contact_links (id, contact_id, label, url, link_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (link.id, link.contact_id, link.label, link.url, link.link_type, link.created_at))
        self.db.conn.commit()

    def get_contact_links(self, contact_id: int) -> List[ContactLink]:
        """Get all links for a contact."""
        rows = self.db.conn.execute(
            "SELECT * FROM contact_links WHERE contact_id = ? ORDER BY created_at",
            (contact_id,)
        ).fetchall()
        return [self._row_to_contact_link(row) for row in rows]

    def delete_contact_link(self, link_id: str):
        """Delete a contact link."""
        self.db.conn.execute("DELETE FROM contact_links WHERE id = ?", (link_id,))
        self.db.conn.commit()

    # ==================== ROW CONVERTERS ====================

    def _row_to_action_item(self, row: sqlite3.Row) -> ActionItem:
        """Convert database row to ActionItem."""
        # Handle new columns that may not exist in older databases
        try:
            original_due_date = row["original_due_date"]
        except (KeyError, IndexError):
            original_due_date = None

        try:
            is_meeting = bool(row["is_meeting"])
        except (KeyError, IndexError):
            is_meeting = False

        try:
            meeting_start_time = row["meeting_start_time"]
        except (KeyError, IndexError):
            meeting_start_time = None

        try:
            week_action_id = row["week_action_id"]
        except (KeyError, IndexError):
            week_action_id = None

        try:
            annual_plan_element_id = row["annual_plan_element_id"]
        except (KeyError, IndexError):
            annual_plan_element_id = None

        try:
            item_type = row["item_type"] or "daily"
        except (KeyError, IndexError):
            item_type = "daily"

        try:
            segment_description_id = row["segment_description_id"]
        except (KeyError, IndexError):
            segment_description_id = None

        try:
            is_habit = bool(row["is_habit"])
        except (KeyError, IndexError):
            is_habit = False

        try:
            percent_complete = row["percent_complete"]
        except (KeyError, IndexError):
            percent_complete = 0

        try:
            today_pin_rank = row["today_pin_rank"]
        except (KeyError, IndexError):
            today_pin_rank = None

        try:
            next_action = row["next_action"]
        except (KeyError, IndexError):
            next_action = None

        try:
            weekly_tactic_id = row["weekly_tactic_id"]
        except (KeyError, IndexError):
            weekly_tactic_id = None

        try:
            weekly_tactic_start_date = row["weekly_tactic_start_date"]
        except (KeyError, IndexError):
            weekly_tactic_start_date = None

        try:
            deliverable = row["deliverable"]
        except (KeyError, IndexError):
            deliverable = None

        try:
            depth = row["depth"]
        except (KeyError, IndexError):
            depth = None

        try:
            work_block = row["work_block"]
        except (KeyError, IndexError):
            work_block = None

        return ActionItem(
            id=row["id"],
            who=row["who"],
            contact_id=row["contact_id"],
            parent_id=row["parent_id"],
            weekly_tactic_id=weekly_tactic_id,
            weekly_tactic_start_date=weekly_tactic_start_date,
            title=row["title"],
            description=row["description"],
            next_action=next_action,
            deliverable=deliverable,
            start_date=row["start_date"],
            due_date=row["due_date"],
            original_due_date=original_due_date,
            is_meeting=is_meeting,
            meeting_start_time=meeting_start_time,
            importance=row["importance"],
            urgency=row["urgency"],
            size=row["size"],
            value=row["value"],
            priority_score=row["priority_score"],
            group=row["group"],
            category=row["category"],
            planned_minutes=row["planned_minutes"],
            depth=depth,
            work_block=work_block,
            status=row["status"],
            completed_at=row["completed_at"],
            week_action_id=week_action_id,
            annual_plan_element_id=annual_plan_element_id,
            item_type=item_type,
            segment_description_id=segment_description_id,
            is_habit=is_habit,
            percent_complete=percent_complete,
            today_pin_rank=today_pin_rank,
            put_off_count=row["put_off_count"] if "put_off_count" in row.keys() else 0,
            first_start_date=(
                row["first_start_date"] if "first_start_date" in row.keys() else None),
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def _row_to_defaults(self, row: sqlite3.Row) -> Defaults:
        """Convert database row to Defaults."""
        # Handle who column which may not exist in older databases
        try:
            who = row["who"]
        except (KeyError, IndexError):
            who = None
        try:
            near_term_offset_days = row["near_term_offset_days"]
        except (KeyError, IndexError):
            near_term_offset_days = None
        try:
            long_term_offset_days = row["long_term_offset_days"]
        except (KeyError, IndexError):
            long_term_offset_days = None
        try:
            next_month_offset_days = row["next_month_offset_days"]
        except (KeyError, IndexError):
            next_month_offset_days = None
        try:
            next_quarter_offset_days = row["next_quarter_offset_days"]
        except (KeyError, IndexError):
            next_quarter_offset_days = None

        return Defaults(
            scope_type=row["scope_type"],
            scope_key=row["scope_key"],
            contact_id=row["contact_id"],
            who=who,
            importance=row["importance"],
            urgency=row["urgency"],
            size=row["size"],
            value=row["value"],
            group=row["group"],
            category=row["category"],
            planned_minutes=row["planned_minutes"],
            start_offset_days=row["start_offset_days"],
            due_offset_days=row["due_offset_days"],
            near_term_offset_days=near_term_offset_days,
            long_term_offset_days=long_term_offset_days,
            next_month_offset_days=next_month_offset_days,
            next_quarter_offset_days=next_quarter_offset_days
        )

    def _row_to_item_link(self, row: sqlite3.Row) -> ItemLink:
        """Convert database row to ItemLink."""
        # Handle link_type column which may not exist in older database rows
        try:
            link_type = row["link_type"]
        except (KeyError, IndexError):
            link_type = "url"  # Default for existing rows

        return ItemLink(
            id=row["id"],
            item_id=row["item_id"],
            label=row["label"],
            url=row["url"],
            link_type=link_type,
            created_at=row["created_at"]
        )

    def _row_to_contact_link(self, row: sqlite3.Row) -> ContactLink:
        """Convert database row to ContactLink."""
        # Handle link_type column which may not exist in older database rows
        try:
            link_type = row["link_type"]
        except (KeyError, IndexError):
            link_type = "url"  # Default for existing rows

        return ContactLink(
            id=row["id"],
            contact_id=row["contact_id"],
            label=row["label"],
            url=row["url"],
            link_type=link_type,
            created_at=row["created_at"]
        )

    def _row_to_project_board(self, row: sqlite3.Row) -> ProjectBoard:
        """Convert database row to ProjectBoard."""
        try:
            importance = row["importance"]
        except (KeyError, IndexError):
            importance = None

        try:
            next_step = row["next_step"]
        except (KeyError, IndexError):
            next_step = None

        try:
            notes = row["notes"]
        except (KeyError, IndexError):
            notes = None

        try:
            completed_at = row["completed_at"]
        except (KeyError, IndexError):
            completed_at = None

        keys = row.keys()
        return ProjectBoard(
            id=row["id"],
            title=row["title"],
            annual_plan_element_id=row["annual_plan_element_id"],
            start_date=row["start_date"] if "start_date" in keys else None,
            end_date=row["end_date"] if "end_date" in keys else None,
            importance=importance,
            next_step=next_step,
            notes=notes,
            display_order=row["display_order"] if "display_order" in row.keys() else None,
            status=row["status"],
            completed_at=completed_at,
            savor_count=row["savor_count"] if "savor_count" in keys else 0,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_project_board_link(self, row: sqlite3.Row) -> ProjectBoardLink:
        """Convert database row to ProjectBoardLink.

        Purpose: Row hydration including the per-link `status` introduced in M1.
        Spec:    docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M1.A.4
        Tests:   tests/test_project_notes.py::test_link_status_roundtrip
        NOTE:    This method shadows DBManagerProjectBoardsMixin's version of
                 the same name via Python MRO. Both must be kept in sync.
                 (Adjacent issue, flagged in plan §Risks #5 — should be
                 consolidated in a follow-up.)
        """
        try:
            link_type = row["link_type"]
        except (KeyError, IndexError):
            link_type = "url"

        try:
            status = row["status"] or "open"
        except (KeyError, IndexError):
            status = "open"

        return ProjectBoardLink(
            id=row["id"],
            project_board_id=row["project_board_id"],
            label=row["label"],
            url=row["url"],
            link_type=link_type,
            status=status,
            created_at=row["created_at"],
        )

    def _row_to_time_block(self, row: sqlite3.Row) -> TimeBlock:
        """Convert database row to TimeBlock.

        ``block_type`` and ``position`` are read defensively, in the style this
        file already uses for depth/work_block: a row selected before the TB-M1
        migration ran, or by a query that does not project those columns, must
        not blow up here.

        Spec:  docs/unused-docs/implementation_plan_2026-11-05_time_blocks.md#tb-m1
        Tests: tests/test_time_block_schema.py::test_tbm13_pre_migration_row_reads_with_defaults
        """
        try:
            block_type = row["block_type"]
        except (IndexError, KeyError):
            block_type = None

        try:
            position = row["position"]
        except (IndexError, KeyError):
            position = 0

        # NULL stays None rather than becoming 0: "never placed" and "the
        # first box of the day" are different facts, and collapsing them here
        # would put every unmigrated block at 08:00.
        try:
            slot_index = row["slot_index"]
        except (IndexError, KeyError):
            slot_index = None
        if slot_index is not None:
            slot_index = int(slot_index)

        # CE-M1.2 -- read defensively for the same reason as the three above:
        # a row selected before the migration ran, or by a query that does not
        # project this column, must not raise here.
        # Spec:  docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m12
        # Tests: tests/test_time_block_crud.py::test_cem12_a_row_without_the_column_still_reads
        try:
            calendar_event_id = row["calendar_event_id"]
        except (IndexError, KeyError):
            calendar_event_id = None
        try:
            event_calendar_id = row["calendar_event_calendar_id"]
        except (IndexError, KeyError):
            event_calendar_id = None

        return TimeBlock(
            id=row["id"],
            item_id=row["item_id"],
            block_date=row["block_date"],
            start_time=row["start_time"],
            end_time=row["end_time"],
            planned_minutes=row["planned_minutes"],
            label=row["label"],
            block_type=BlockType.normalize(block_type),
            slot_index=slot_index,
            position=int(position or 0),
            calendar_event_id=calendar_event_id,
            calendar_event_calendar_id=event_calendar_id,
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def _row_to_work_log(self, row: sqlite3.Row) -> WorkLog:
        """Convert database row to WorkLog.

        The five reward columns are read defensively, in the style the rest of
        this file already uses: a row selected before the migration ran, or by
        a query that does not project them, must not blow up here.

        Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#22-work_logs--add-reward-protocol-audit-columns
        Tests: tests/test_reward_protocol_schema.py::test_rp24_work_log_reward_fields_round_trip
        """
        keys = row.keys()

        def optional(name, default=None):
            return row[name] if name in keys else default

        return WorkLog(
            id=row["id"],
            item_id=row["item_id"],
            started_at=row["started_at"],
            ended_at=row["ended_at"],
            minutes=row["minutes"],
            note=row["note"],
            deliverable_snapshot=optional("deliverable_snapshot"),
            deliverable_completed=bool(optional("deliverable_completed", 0)),
            savor_delivered=bool(optional("savor_delivered", 0)),
            celebration_type=optional("celebration_type"),
            phase=optional("phase"),
            created_at=row["created_at"]
        )

    def _row_to_contact(self, row: sqlite3.Row) -> Contact:
        """Convert database row to Contact."""
        return Contact(
            id=row["id"],
            name=row["name"],
            contact_type=row["contact_type"],
            email=row["email"],
            phone=row["phone"],
            notes=row["notes"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )
