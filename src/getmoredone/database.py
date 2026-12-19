"""
Database module for GetMoreDone application.
Handles SQLite schema creation and connection management.
"""

import logging
import re
import sqlite3
from pathlib import Path
from typing import Optional

from .models import PriorityFactors
from .paths import resolve_db_path
from .vps_schema import VPSSchema
from .link_integrity import run_link_integrity_migrations
from .weekly_tactic_migrations import run_weekly_tactic_migrations
from .weekly_tactic_logging import get_weekly_tactic_logger

logger = logging.getLogger(__name__)

# POC-M1.4 — reschedule_history reasons for moves the app made itself. A row
# with one of these is not a put-off.
PUT_OFF_SYSTEM_REASONS = ("completion_refile", "inv_repair")

# POC-M1.3 to M1.5 — one statement, so every item is filled or none is. A
# counted row is a real Start Date change the user made; the first Start Date
# is the from_start of the earliest one, or the current start when there is
# none.
PUT_OFF_BACKFILL_SQL = """
    WITH counted AS (
        SELECT item_id, from_start, created_at, rowid AS rid
        FROM reschedule_history
        WHERE from_start IS NOT NULL
          AND to_start IS NOT NULL
          AND from_start <> to_start
          AND (reason IS NULL OR reason NOT IN (?, ?))
    )
    UPDATE action_items SET
        put_off_count = (
            SELECT COUNT(*) FROM counted c WHERE c.item_id = action_items.id
        ),
        first_start_date = COALESCE(
            (SELECT c.from_start FROM counted c
              WHERE c.item_id = action_items.id
              ORDER BY c.created_at, c.rid LIMIT 1),
            start_date
        )
"""


class _DeferredCommitConnection:
    """A connection whose ``commit()`` is suppressed inside a transaction.

    Purpose: WT-M4.D — make the scaffolding cascade genuinely all-or-nothing.
    Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m4d
    Tests:   tests/test_weekly_tactic_cascade.py::test_wt_m4d1_cascade_runs_in_one_transaction

    Roughly thirty places call ``self.db.conn.commit()`` directly, and the
    cascade nests four creators deep. Threading a ``commit=False`` argument
    through all of them is possible but not *checkable*: one missed site
    silently defeats the rollback, and the failure only shows up as half a
    lineage committed on an error path nobody exercises.

    A gate on the connection cannot be missed. Every commit on this connection
    goes through here, whoever makes it and however deep — including ``with
    conn:``, whose ``__exit__`` is overridden below rather than delegated,
    because sqlite3's own would commit the raw connection.

    One consequence worth knowing: ``isinstance(db.conn, sqlite3.Connection)``
    is False. Nothing in this codebase tests for it, and everything else passes
    through by ``__getattr__``.
    """

    __slots__ = ("_conn", "_defer_depth")

    def __init__(self, conn: sqlite3.Connection):
        object.__setattr__(self, "_conn", conn)
        object.__setattr__(self, "_defer_depth", 0)

    # -- the gate ---------------------------------------------------------

    def defer_commits(self) -> None:
        object.__setattr__(self, "_defer_depth", self._defer_depth + 1)

    def resume_commits(self) -> None:
        object.__setattr__(self, "_defer_depth", max(0, self._defer_depth - 1))

    @property
    def commits_deferred(self) -> bool:
        return self._defer_depth > 0

    def commit(self):
        if self._defer_depth > 0:
            return None
        return self._conn.commit()

    def force_commit(self):
        """Commit regardless of the gate — for the owner of the transaction."""
        return self._conn.commit()

    # -- everything else passes straight through --------------------------

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __setattr__(self, name, value):
        if name in self.__slots__:
            object.__setattr__(self, name, value)
        else:
            setattr(self._conn, name, value)

    def __enter__(self):
        # Deliberately not delegated: sqlite3's own context manager commits on
        # the raw connection, which would step straight past the gate the class
        # docstring promises. Yielding self keeps every commit inside the block
        # going through commit() above.
        self._conn.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.commit()
            return False
        self._conn.rollback()
        return False


class Database:
    """Manages SQLite database connection and schema."""

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize database connection.

        Args:
            db_path: Path to SQLite database file. If None, uses default data/getmoredone.db
        """
        resolved_db_path = resolve_db_path(db_path)
        self.db_uri = False

        if isinstance(resolved_db_path, Path):
            # Ensure parent directory exists for file-backed databases.
            resolved_db_path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = str(resolved_db_path)
        else:
            # Keep SQLite memory targets / URIs untouched.
            self.db_path = resolved_db_path
            self.db_uri = resolved_db_path.startswith("file:")
        self.conn: Optional[sqlite3.Connection] = None
        # Report from the last run of the Weekly Tactic migrations. Read by
        # tests and by the app so a large data change is never silent (P2).
        # Spec: docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1
        self.weekly_tactic_migration_report: Optional[dict] = None
        # RN-M1. Same once-per-Database guard: two managers share one
        # Database, and an unguarded call runs the backfill twice per
        # launch, overwriting the first (real) report with a no-op one.
        self.link_integrity_report: Optional[dict] = None
        # POC-M1.7. Set only by the open that ran the put-off backfill.
        self.put_off_backfill_report: Optional[dict] = None

    def connect(self) -> sqlite3.Connection:
        """Open database connection and enable foreign keys."""
        if self.conn is None:
            raw = sqlite3.connect(self.db_path, uri=self.db_uri)
            raw.row_factory = sqlite3.Row
            raw.execute("PRAGMA foreign_keys = ON")
            # Wrapped so a transaction can suppress every commit on this
            # connection at once, however deep the caller (WT-M4.D).
            self.conn = _DeferredCommitConnection(raw)
        return self.conn

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None

    def initialize_schema(self):
        """Create all tables and indexes if they don't exist."""
        conn = self.connect()

        # Contacts table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                name            TEXT NOT NULL UNIQUE,
                contact_type    TEXT CHECK(contact_type IN ('Client', 'Contact', 'Personal')) DEFAULT 'Contact',
                email           TEXT,
                phone           TEXT,
                notes           TEXT,
                is_active       INTEGER DEFAULT 1,
                created_at      TEXT NOT NULL,
                updated_at      TEXT NOT NULL
            )
        """)

        # Action items table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS action_items (
                id               TEXT PRIMARY KEY,
                who              TEXT,
                contact_id       INTEGER REFERENCES contacts(id),
                parent_id        TEXT REFERENCES action_items(id) ON DELETE SET NULL,
                title            TEXT NOT NULL,
                description      TEXT,
                next_action      TEXT,

                start_date        TEXT,
                due_date          TEXT,
                original_due_date TEXT,
                is_meeting        INTEGER DEFAULT 0,
                meeting_start_time TEXT,

                importance        INTEGER,
                urgency           INTEGER,
                size              INTEGER,
                value             INTEGER,
                priority_score    INTEGER NOT NULL DEFAULT 0,

                "group"           TEXT,
                category          TEXT,

                planned_minutes   INTEGER,
                -- Depth and Work Block: advisory focus/time-box scheduling hints.
                depth             TEXT,
                work_block        INTEGER,
                -- RP-2.1: the crisp "done = ..." definition of this task. A
                -- checkable artifact, not a time-box.
                deliverable       TEXT,
                status            TEXT NOT NULL DEFAULT 'open',
                completed_at      TEXT,
                item_type         TEXT NOT NULL DEFAULT 'daily',
                annual_plan_element_id TEXT,
                today_pin_rank    INTEGER,
                -- POC-M1: times the Start Date changed, and the first Start
                -- Date the item held. Days is derived from the dates, not
                -- stored. Written only by DatabaseManager._count_put_off and
                -- the migration.
                put_off_count     INTEGER NOT NULL DEFAULT 0,
                first_start_date  TEXT,

                created_at        TEXT NOT NULL,
                updated_at        TEXT NOT NULL
            )
        """)

        # Links/attachments table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS item_links (
                id           TEXT PRIMARY KEY,
                item_id      TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                label        TEXT,
                url          TEXT NOT NULL,
                link_type    TEXT DEFAULT 'url',
                created_at   TEXT NOT NULL
            )
        """)

        # Contact links table (for Obsidian notes, etc.)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contact_links (
                id           TEXT PRIMARY KEY,
                contact_id   INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
                label        TEXT,
                url          TEXT NOT NULL,
                link_type    TEXT DEFAULT 'url',
                created_at   TEXT NOT NULL
            )
        """)

        # Defaults table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS defaults (
                scope_type        TEXT NOT NULL,
                scope_key         TEXT,
                contact_id        INTEGER REFERENCES contacts(id),

                who               TEXT,
                importance        INTEGER,
                urgency           INTEGER,
                size              INTEGER,
                value             INTEGER,

                "group"           TEXT,
                category          TEXT,
                planned_minutes   INTEGER,

                start_offset_days INTEGER,
                due_offset_days   INTEGER,
                near_term_offset_days INTEGER,
                long_term_offset_days INTEGER,
                next_month_offset_days INTEGER,
                next_quarter_offset_days INTEGER,

                PRIMARY KEY (scope_type, scope_key)
            )
        """)

        # Reschedule history table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reschedule_history (
                id           TEXT PRIMARY KEY,
                item_id      TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                from_start   TEXT,
                from_due     TEXT,
                to_start     TEXT,
                to_due       TEXT,
                reason       TEXT,
                created_at   TEXT NOT NULL
            )
        """)

        # Time blocks table
        #
        # TB-M1/TG-M4: block_type, slot_index and position. A block is one of
        # 'item' | 'buffer' | 'break'; `slot_index` is which half-hour box of
        # the day it sits in, counted from Day Start, and `position` orders the
        # tasks that share one box.
        #
        # The clock columns are still written, and they are still the block's
        # own start and end -- but they are a record, not the truth. The truth
        # is the box, and the times are re-derived from it on read, which is
        # what lets a Day Start change re-time every day with no write at all
        # (TG-M6.4).
        #
        # `slot_index` is nullable with no default on purpose. NULL means
        # "never placed on the grid", which is a different fact from "the first
        # box of the day": a NOT NULL DEFAULT 0 would have piled every
        # unmigrated block onto Day Start. The data back-fill is deliberately
        # not here -- mapping a stored 09:30 to a box needs the user's Day
        # Start, which this module knows nothing about and should not.
        # DatabaseManager.adopt_legacy_day does it, on the first load of a day.
        # Spec:  docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m4
        # Tests: tests/test_time_block_schema.py::test_tgm41_migration_adds_slot_index_idempotently
        conn.execute("""
            CREATE TABLE IF NOT EXISTS time_blocks (
                id           TEXT PRIMARY KEY,
                item_id      TEXT REFERENCES action_items(id),
                block_date   TEXT NOT NULL,
                start_time   TEXT NOT NULL,
                end_time     TEXT NOT NULL,
                planned_minutes INTEGER NOT NULL,
                label        TEXT,
                block_type   TEXT NOT NULL DEFAULT 'item',
                slot_index   INTEGER,
                position     INTEGER NOT NULL DEFAULT 0,
                calendar_event_id TEXT,
                calendar_event_calendar_id TEXT,
                created_at   TEXT NOT NULL,
                updated_at   TEXT NOT NULL
            )
        """)

        # CIP-M1.1 / M1.3 -- what Google Calendar said each date holds, and
        # when each date was last read. Two tables because "never read",
        # "read and empty" and "read and failed" are three different answers,
        # and a date with no rows in the first table cannot say which.
        # Spec:  docs/spec_2026-11-08_calendar_into_the_plan.md#4-m1--the-commitment-store
        # Tests: tests/test_calendar_commitments.py::test_cipm11_the_table_exists_fresh_and_migrated
        ensure_calendar_commitment_tables(conn)

        # Work logs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS work_logs (
                id           TEXT PRIMARY KEY,
                item_id      TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                started_at   TEXT NOT NULL,
                ended_at     TEXT,
                minutes      INTEGER NOT NULL,
                note         TEXT,
                -- RP-2.2: the reward-protocol audit trail. deliverable_snapshot
                -- is the deliverable as it stood at session start, so editing
                -- the action's deliverable afterwards cannot rewrite history.
                deliverable_snapshot  TEXT,
                deliverable_completed INTEGER NOT NULL DEFAULT 0,
                savor_delivered       INTEGER NOT NULL DEFAULT 0,
                celebration_type      TEXT,
                phase                 TEXT,
                created_at   TEXT NOT NULL
            )
        """)

        # Create indexes
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_contacts_name
            ON contacts(name)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_contacts_active
            ON contacts(is_active)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_items_status_due
            ON action_items(status, due_date)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_items_who
            ON action_items(who)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_blocks_date
            ON time_blocks(block_date)
        """)

        # TB-M1's idx_blocks_date_position is created by the migration, not
        # here. Index creation runs *before* _run_migrations, and on an
        # upgrading database time_blocks.position does not exist yet at this
        # point — indexing it here failed the whole schema init with
        # "no such column: position" before the migration could add it.

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_logs_item
            ON work_logs(item_id)
        """)

        # Run migrations for existing databases
        self._run_migrations(conn)

        # Create indexes for migrated columns (must happen after migrations)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_items_contact
            ON action_items(contact_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_items_parent
            ON action_items(parent_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_contact_links_contact
            ON contact_links(contact_id)
        """)

        # Initialize VSP (Vision Strategy Plan) schema
        VPSSchema.initialize_vps_schema(conn)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS project_boards (
                id                     TEXT PRIMARY KEY,
                title                  TEXT NOT NULL,
                annual_plan_element_id TEXT REFERENCES annual_plan_elements(id) ON DELETE RESTRICT,
                importance             INTEGER,
                next_step              TEXT,
                notes                  TEXT,
                display_order          INTEGER,
                -- RP-2.3: cumulative completed deliverables on this board. The
                -- phase is derived from it (reward_protocol.phase_for) rather
                -- than stored, so the two can never disagree.
                savor_count            INTEGER NOT NULL DEFAULT 0,
                status                 TEXT NOT NULL DEFAULT 'active'
                                        CHECK(status IN ('active', 'pending', 'canceled', 'completed')),
                completed_at           TEXT,
                created_at             TEXT NOT NULL,
                updated_at             TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS project_board_items (
                project_board_id       TEXT NOT NULL REFERENCES project_boards(id) ON DELETE CASCADE,
                item_id                TEXT NOT NULL REFERENCES action_items(id) ON DELETE CASCADE,
                created_at             TEXT NOT NULL,
                PRIMARY KEY (project_board_id, item_id)
            )
        """)

        # M1.A.2 — project_board_links includes a `status` column (open/completed)
        # so a linked Obsidian note carries a per-project status.
        # Spec: docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M1.A.2
        # Tests: tests/test_project_notes.py::test_project_board_links_table_has_status_column
        conn.execute("""
            CREATE TABLE IF NOT EXISTS project_board_links (
                id                     TEXT PRIMARY KEY,
                project_board_id       TEXT NOT NULL REFERENCES project_boards(id) ON DELETE CASCADE,
                label                  TEXT,
                url                    TEXT NOT NULL,
                link_type              TEXT DEFAULT 'url',
                status                 TEXT NOT NULL DEFAULT 'open',
                created_at             TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_project_boards_status
            ON project_boards(status, updated_at)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_project_boards_ape
            ON project_boards(annual_plan_element_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_project_board_items_board
            ON project_board_items(project_board_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_project_board_items_item
            ON project_board_items(item_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_project_board_links_board
            ON project_board_links(project_board_id)
        """)

        # NOTE: project_boards.annual_plan_element_id is intentionally NOT unique.
        # Multiple projects may share one APE (e.g. a catch-all "Contribution -
        # Projects - Projects" default), so only the regular lookup index above
        # (idx_project_boards_ape) is used. Older DBs that created a UNIQUE index
        # are relaxed in _run_migrations (drop idx_project_boards_unique_ape).

        # Weekly Tactic scheduling migrations. Must run last: they are scoped by
        # annual_plan_element_id (VSP schema) and touch project_boards, both of
        # which are only guaranteed to exist by this point.
        # Spec: docs/spec_2026-08-18_weekly_tactic_scheduling.md#8-implementation-order
        # Once per Database, not once per manager. VPSManager and
        # DatabaseManager now share one Database and both call
        # initialize_schema(), so this ran twice per launch — doubling the
        # repair's history rows and overwriting the first (real) report with a
        # second, no-op one.
        if self.weekly_tactic_migration_report is None:
            self.weekly_tactic_migration_report = run_weekly_tactic_migrations(conn)

        # RN-M1. After the weekly-tactic migrations on purpose: the backfill
        # reads annual_plan_elements, which the VSP schema above creates.
        # Guarded the same way and for the same reason — two managers share one
        # Database, so an unguarded call runs twice per launch.
        if self.link_integrity_report is None:
            self.link_integrity_report = run_link_integrity_migrations(conn)

        conn.commit()

    def _add_first_start_date_and_backfill(self, conn: sqlite3.Connection):
        """Add ``first_start_date`` and fill both put-off columns from history.

        Purpose: POC-M1 -- an upgrading database starts with the moves it
                 already recorded, not at zero.
        Spec:    docs/spec_2026-12-18_put_off_count.md
        Tests:   tests/test_put_off_count.py::test_pocm13_backfill_counts_history_and_takes_the_earliest_start

        Moves made through the Item Editor's Save or the bulk edit before this
        version wrote no history row, so a filled count can be low.
        """
        conn.execute("SAVEPOINT put_off_backfill")
        try:
            conn.execute("ALTER TABLE action_items ADD COLUMN first_start_date TEXT")
            conn.execute(PUT_OFF_BACKFILL_SQL, PUT_OFF_SYSTEM_REASONS)
            report = {
                "items": conn.execute(
                    "SELECT COUNT(*) FROM action_items").fetchone()[0],
                "items_with_moves": conn.execute(
                    "SELECT COUNT(*) FROM action_items WHERE put_off_count > 0"
                ).fetchone()[0],
                "history_rows": conn.execute(
                    "SELECT COUNT(*) FROM reschedule_history").fetchone()[0],
                "history_counted": conn.execute(
                    "SELECT COALESCE(SUM(put_off_count), 0) FROM action_items"
                ).fetchone()[0],
            }
        except Exception:
            conn.execute("ROLLBACK TO put_off_backfill")
            conn.execute("RELEASE put_off_backfill")
            raise
        conn.execute("RELEASE put_off_backfill")
        self.put_off_backfill_report = report
        # The migration log with a file handler: this module's own logger has
        # none in the app, so an INFO line there is dropped (POC-M1.7).
        get_weekly_tactic_logger().info(
            "[put_off] filled %d of %d items from %d of %d history rows (%d skipped)",
            report["items_with_moves"], report["items"],
            report["history_counted"], report["history_rows"],
            report["history_rows"] - report["history_counted"],
        )

    def _run_migrations(self, conn: sqlite3.Connection):
        """Run migrations for existing databases."""
        # Check if contact_id column exists in action_items
        cursor = conn.execute("PRAGMA table_info(action_items)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'contact_id' not in columns:
            # Add contact_id column to action_items
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN contact_id INTEGER REFERENCES contacts(id)
            """)

        if 'item_type' not in columns:
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN item_type TEXT NOT NULL DEFAULT 'daily'
            """)

        if 'annual_plan_element_id' not in columns:
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN annual_plan_element_id TEXT
            """)
            # Make who nullable for existing items
            # (SQLite doesn't support ALTER COLUMN, handled by new schema)

        if 'parent_id' not in columns:
            # Add parent_id column to action_items for hierarchical relationships
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN parent_id TEXT REFERENCES action_items(id) ON DELETE SET NULL
            """)

        # PRC-M1 (PBG-A10): a score stored before the cap (PRI-M2) is the raw
        # product, up to 102400. Recomputing it now gives the cap, so the
        # stored value is set to what the app would compute. Idempotent.
        capped = conn.execute(
            "UPDATE action_items SET priority_score = ? WHERE priority_score > ?",
            (PriorityFactors.MAX_SCORE, PriorityFactors.MAX_SCORE),
        ).rowcount
        if capped:
            logger.info(
                "Capped %d stored priority score(s) at %d",
                capped, PriorityFactors.MAX_SCORE,
            )

        # Keep weekly tactics grouped consistently for filtering/reporting.
        conn.execute("""
            UPDATE action_items
            SET "group" = 'Weekly Tactic'
            WHERE item_type = 'week'
              AND COALESCE("group", '') <> 'Weekly Tactic'
        """)

        # Check if contact_id column exists in defaults
        cursor = conn.execute("PRAGMA table_info(defaults)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'contact_id' not in columns:
            # Add contact_id column to defaults
            conn.execute("""
                ALTER TABLE defaults
                ADD COLUMN contact_id INTEGER REFERENCES contacts(id)
            """)

        if 'who' not in columns:
            # Add who column to defaults
            conn.execute("""
                ALTER TABLE defaults
                ADD COLUMN who TEXT
            """)

        # Add future date option columns to defaults
        if 'near_term_offset_days' not in columns:
            conn.execute("""
                ALTER TABLE defaults
                ADD COLUMN near_term_offset_days INTEGER
            """)
        if 'long_term_offset_days' not in columns:
            conn.execute("""
                ALTER TABLE defaults
                ADD COLUMN long_term_offset_days INTEGER
            """)
        if 'next_month_offset_days' not in columns:
            conn.execute("""
                ALTER TABLE defaults
                ADD COLUMN next_month_offset_days INTEGER
            """)
        if 'next_quarter_offset_days' not in columns:
            conn.execute("""
                ALTER TABLE defaults
                ADD COLUMN next_quarter_offset_days INTEGER
            """)

        # Check if link_type column exists in item_links
        cursor = conn.execute("PRAGMA table_info(item_links)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'link_type' not in columns:
            # Add link_type column to item_links
            conn.execute("""
                ALTER TABLE item_links
                ADD COLUMN link_type TEXT DEFAULT 'url'
            """)

        # Check if is_meeting and original_due_date columns exist in action_items
        cursor = conn.execute("PRAGMA table_info(action_items)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'is_meeting' not in columns:
            # Add is_meeting column to action_items
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN is_meeting INTEGER DEFAULT 0
            """)

        if 'original_due_date' not in columns:
            # Add original_due_date column to action_items
            # Populate it with current due_date for existing items
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN original_due_date TEXT
            """)
            # Set original_due_date to due_date for existing items that have a due date
            conn.execute("""
                UPDATE action_items
                SET original_due_date = due_date
                WHERE due_date IS NOT NULL AND original_due_date IS NULL
            """)

        if 'meeting_start_time' not in columns:
            # Add meeting_start_time column to action_items
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN meeting_start_time TEXT
            """)

        if 'next_action' not in columns:
            # Add next_action column to action_items
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN next_action TEXT
            """)

        if 'today_pin_rank' not in columns:
            # Add today_pin_rank column to action_items. Nullable manual pin used
            # by the Today list: higher rank sorts nearer the top; NULL = unpinned.
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN today_pin_rank INTEGER
            """)

        # RP-2.1a — the reward protocol's deliverable. Nullable: an item that
        # never runs the reward path does not need one, and back-filling a
        # guess would be inventing the very thing the user is meant to write.
        # Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#21-action_items--add-deliverable
        # Tests: tests/test_reward_protocol_schema.py::test_rp21a_migration_adds_deliverable_to_legacy_db_and_is_idempotent
        if 'deliverable' not in columns:
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN deliverable TEXT
            """)

        # Depth and Work Block: advisory scheduling hints set on the Priority
        # tab. Nullable — an item that predates the fields simply has no hint.
        if 'depth' not in columns:
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN depth TEXT
            """)

        if 'work_block' not in columns:
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN work_block INTEGER
            """)

        # POC-M1 — the put-off count. first_start_date is added last and in
        # one savepoint with the backfill, so its presence means the backfill
        # ran: a failure takes the column back out and the next open retries.
        # Spec:  docs/spec_2026-12-18_put_off_count.md
        # Tests: tests/test_put_off_count.py::test_pocm16_a_failed_backfill_is_retried_on_the_next_open
        if 'put_off_count' not in columns:
            conn.execute("""
                ALTER TABLE action_items
                ADD COLUMN put_off_count INTEGER NOT NULL DEFAULT 0
            """)
        if 'first_start_date' not in columns:
            self._add_first_start_date_and_backfill(conn)

        # RP-2.2a — the work_logs audit trail. Each ALTER is guarded
        # individually rather than as a block: a DB half-migrated by an
        # interrupted earlier run has some of these and not others, and an
        # all-or-nothing guard would skip the rest of them forever.
        # Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#22-work_logs--add-reward-protocol-audit-columns
        # Tests: tests/test_reward_protocol_schema.py::test_rp22a_migration_backfills_work_log_defaults_on_existing_rows
        work_log_columns = [row[1] for row in conn.execute("PRAGMA table_info(work_logs)").fetchall()]
        for column, definition in (
            ('deliverable_snapshot', 'TEXT'),
            ('deliverable_completed', 'INTEGER NOT NULL DEFAULT 0'),
            ('savor_delivered', 'INTEGER NOT NULL DEFAULT 0'),
            ('celebration_type', 'TEXT'),
            ('phase', 'TEXT'),
        ):
            if column not in work_log_columns:
                conn.execute(f"ALTER TABLE work_logs ADD COLUMN {column} {definition}")

        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'project_boards'"
        )
        if cursor.fetchone():
            columns = [row[1] for row in conn.execute("PRAGMA table_info(project_boards)").fetchall()]

            if 'importance' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN importance INTEGER
                """)

            if 'next_step' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN next_step TEXT
                """)

            if 'notes' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN notes TEXT
                """)

            if 'status' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN status TEXT NOT NULL DEFAULT 'active'
                """)

            if 'display_order' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN display_order INTEGER
                """)

            if 'completed_at' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN completed_at TEXT
                """)

            # RP-2.3 — the phase counter. DEFAULT 0 rather than a back-fill from
            # existing work_logs: those rows pre-date the protocol and none of
            # them recorded a savored completion, so counting them would start
            # every existing project part-way through Phase 1 on a fiction.
            # Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#23-project_boards--add-the-phase-counter
            # Tests: tests/test_reward_protocol_schema.py::test_rp23_savor_count_column_and_migration
            if 'savor_count' not in columns:
                conn.execute("""
                    ALTER TABLE project_boards
                    ADD COLUMN savor_count INTEGER NOT NULL DEFAULT 0
                """)

        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'project_board_links'")
        if not cursor.fetchone():
            # First-time create on an upgrading DB — include `status` from day one.
            # Spec: docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M1.A.3
            conn.execute("""
                CREATE TABLE IF NOT EXISTS project_board_links (
                    id                     TEXT PRIMARY KEY,
                    project_board_id       TEXT NOT NULL REFERENCES project_boards(id) ON DELETE CASCADE,
                    label                  TEXT,
                    url                    TEXT NOT NULL,
                    link_type              TEXT DEFAULT 'url',
                    status                 TEXT NOT NULL DEFAULT 'open',
                    created_at             TEXT NOT NULL
                )
            """)
        else:
            # M1.A.3 — Existing project_board_links from an older DB might not
            # have the `status` column yet. Add it idempotently with default 'open'
            # so existing rows are non-null.
            # Spec: docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M1.A.3
            # Tests: tests/test_project_notes.py::test_migration_adds_status_to_existing_db
            cursor = conn.execute("PRAGMA table_info(project_board_links)")
            link_columns = [row[1] for row in cursor.fetchall()]
            if 'status' not in link_columns:
                conn.execute("""
                    ALTER TABLE project_board_links
                    ADD COLUMN status TEXT NOT NULL DEFAULT 'open'
                """)

        # Relax the old 1:1 APE<->project constraint. Earlier schema versions
        # created UNIQUE INDEX idx_project_boards_unique_ape, which blocked
        # linking more than one project to the same Annual Plan Element (and made
        # the project editor's Save silently fail with a UNIQUE constraint error).
        # Multiple projects may now share one APE; drop the unique index if present.
        # The regular idx_project_boards_ape lookup index is retained.
        conn.execute("DROP INDEX IF EXISTS idx_project_boards_unique_ape")

        # TB-M1 — time_blocks gains block_type and position. Guarded one column
        # at a time, not as a block: a database half-migrated by an interrupted
        # earlier run has one of these and not the other, and an all-or-nothing
        # guard would skip the remainder forever.
        #
        # block_type and position are NOT NULL DEFAULT, so existing rows are
        # back-filled by SQLite itself -- every pre-migration block becomes an
        # 'item' at position 0. Position 0 for all of them is deliberate: their
        # real order is already recorded in their start_time, and
        # get_time_blocks orders by (slot_index, position, start_time), so a
        # legacy day still comes out chronological until adopt_legacy_day gives
        # each block its box.
        #
        # slot_index takes no default, for the reason given with the CREATE
        # TABLE above, so SQLite back-fills it with NULL and every legacy row
        # arrives honestly marked as not yet placed.
        # Spec:  docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m4
        # Tests: tests/test_time_block_schema.py::test_tgm41_migration_adds_slot_index_idempotently
        time_block_columns = [
            row[1] for row in conn.execute("PRAGMA table_info(time_blocks)").fetchall()
        ]
        for column, definition in (
            ('block_type', "TEXT NOT NULL DEFAULT 'item'"),
            ('position', 'INTEGER NOT NULL DEFAULT 0'),
            # TG-M4 -- which half-hour box of the day the block sits in.
            # Deliberately NULLable and with no default: NULL means "never
            # placed on the grid", which is a real and distinct state from
            # "the first box of the day". Back-filling it to 0 here would pile
            # every day's blocks onto 08:00 and call it a migration.
            #
            # The data back-fill is NOT done here. A stored 09:30 is box 3
            # under an 08:00 day and box 1 under a 09:00 one, so mapping a
            # time to a box needs the user's Day Start -- which this module,
            # correctly, knows nothing about. DatabaseManager.adopt_legacy_day
            # does it per day, with the real bounds, the first time that day
            # is opened.
            # Spec:  docs/unused-docs/implementation_plan_2026-11-05_time_grid.md#tg-m4
            # Tests: tests/test_time_block_schema.py::test_tgm41_migration_adds_slot_index_idempotently
            ('slot_index', 'INTEGER'),
            # CE-M1.1 -- the Google Calendar event this block owns. NULLable
            # with no default on purpose: NULL means "never exported", which
            # is a different fact from holding an id, and a back-filled empty
            # string would read as an event that exists and can be updated.
            # Spec:  docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m11
            # Tests: tests/test_time_block_schema.py::test_cem11_migration_adds_calendar_event_id_idempotently
            ('calendar_event_id', 'TEXT'),
            # CE-M1.1 -- which calendar that event id is on. An id is only
            # meaningful against the calendar it was created in, and the
            # calendar is a setting the user can change: without this column a
            # change left every exported event unreachable, since the next
            # export looked for them on the new calendar, found none, and
            # created duplicates while the originals stayed behind with nothing
            # able to name them (found by a cold review pass).
            #
            # NULLable, and NULL is read as the default calendar: rows written
            # before this column existed were all written by an export whose
            # only possible target was ``primary``.
            # Spec:  docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m11
            # Tests: tests/test_time_block_schema.py::test_cem11b_migration_adds_the_event_calendar_idempotently
            ('calendar_event_calendar_id', 'TEXT'),
        ):
            if column not in time_block_columns:
                conn.execute(f"ALTER TABLE time_blocks ADD COLUMN {column} {definition}")

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_blocks_date_position
            ON time_blocks(block_date, position)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_blocks_date_slot
            ON time_blocks(block_date, slot_index, position)
        """)

        self._widen_board_status_check(conn)

    @staticmethod
    def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
        """Whether ``table`` is in this database already.

        Purpose: SVU-M2 -- ``_run_migrations`` is called from the middle of
                 ``initialize_schema``, before the project tables below it are
                 created, so on a brand-new database ``project_boards`` does
                 not exist yet. It needs no rewriting then: the CREATE TABLE
                 statement above already carries the widened constraint.
        """
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
        return row is not None

    def _widen_board_status_check(self, conn: sqlite3.Connection):
        """Let ``project_boards.status`` hold 'canceled'.

        Purpose: SVU-M2 -- a project board may now be canceled (SVU-M1), which
                 the old CHECK constraint did not allow. Action items are not
                 touched: their vocabulary is unchanged.
        Spec:    docs/spec_2026-11-16_status_vocabulary.md
        Tests:   tests/test_status_vocabulary.py::test_svum2_board_check_accepts_canceled
                 tests/test_status_vocabulary.py::test_svum2_rebuild_keeps_existing_boards
                 tests/test_status_vocabulary.py::test_svum2_migration_is_idempotent
                 tests/test_status_vocabulary.py::test_svum2_a_failed_rebuild_leaves_foreign_keys_on
        """
        # The early return also guards the `DROP TABLE IF EXISTS
        # project_boards_svu` below: a leftover scratch table is only ever
        # dropped on a launch where the real table is present, so it can never
        # be the last copy of the data.
        if not self._table_exists(conn, "project_boards"):
            return

        # The rebuild needs `PRAGMA foreign_keys = OFF`, which SQLite ignores
        # while a transaction is open -- so it rests on a commit it does not
        # own, and inside `DatabaseManager.transaction()` it must not make one.
        # Committing there would make the caller's partial work durable, which
        # is the all-or-nothing guarantee `_DeferredCommitConnection` exists to
        # give; going ahead without committing would leave enforcement ON and
        # let `DROP TABLE project_boards` cascade its items and notes away.
        # Neither is acceptable, so the rebuild declines the connection.
        #
        # No caller reaches it today: all three `initialize_schema` callers
        # (`db_manager.py`, `vps_manager.py`, `selftest.py`) run at
        # construction, on a connection nobody has deferred. The third is
        # worth knowing about -- `selftest.check_database()` runs this rebuild
        # against the user's real default database.
        if getattr(conn, "commits_deferred", False):
            logger.warning(
                "SVU-M2: project_boards status CHECK not widened -- commits "
                "are deferred, so foreign keys cannot be turned off safely.")
            return

        # The CHECK constraint cannot be altered in place, so the table is
        # rebuilt -- but only when it is actually carrying the old one, so a
        # launch on an already-migrated database does no write at all.
        sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' "
            "AND name = 'project_boards'"
        ).fetchone()
        create_source = (sql[0] if sql else "") or ""
        if not create_source:
            return

        # P4: the replacement table is the existing one with its status CHECK
        # widened, not a second copy of the CREATE TABLE above. A database old
        # enough to need this may carry columns a later migration added, and
        # re-declaring the table by hand would silently drop them.
        #
        # The constraint is located first and the "already migrated?" question
        # answered from the matched text, not from the whole CREATE TABLE: a
        # comment anywhere in the schema that happened to mention 'canceled'
        # would otherwise make an un-migrated database skip the rebuild.
        match = re.search(
            r"CHECK\s*\(\s*[\"'`\[]?status[\"'`\]]?\s+IN\s*\([^)]*\)\s*\)",
            create_source,
            re.IGNORECASE,
        )
        if match is None:
            # Anchored on `status` being compared, not merely appearing
            # inside a CHECK. `CHECK(length(status) > 0)` is not a vocabulary
            # constraint and warning about it would be the every-launch log
            # line the branch below exists to avoid; `CHECK(status='active'
            # OR ...)` and a status IN behind another condition both are, and
            # requiring `status` to come first in the CHECK lost them.
            compared = re.search(
                r"(?<![\w.])[\"'`\[]?status[\"'`\]]?\s*"
                r"(?:IN\b|NOT\s+IN\b|=|<>|!=)",
                create_source, re.IGNORECASE)
            if compared and re.search(r"\bCHECK\b", create_source,
                                      re.IGNORECASE):
                # There is a status CHECK, and this could not rewrite it.
                logger.warning(
                    "SVU-M2: project_boards has no status CHECK to widen; "
                    "leaving the table as it is."
                )
            else:
                # An older database added `status` with
                # `ALTER TABLE ... ADD COLUMN`, which carries no CHECK at all.
                # Nothing to widen and 'canceled' is already storable, so this
                # is a normal state and must not log on every launch for the
                # rest of that database's life.
                logger.debug(
                    "SVU-M2: project_boards has no status CHECK; "
                    "nothing to widen.")
            return
        if "'canceled'" in match.group(0):
            return

        create_sql = (
            create_source[:match.start()]
            + "CHECK(status IN ('active', 'pending', 'canceled', 'completed'))"
            + create_source[match.end():]
        )
        create_sql = create_sql.replace("project_boards", "project_boards_svu", 1)

        columns = [row[1] for row in
                   conn.execute("PRAGMA table_info(project_boards)").fetchall()]
        # Quoted: `action_items` already carries a column named `group`, so a
        # reserved word arriving on this table would otherwise break the copy.
        column_list = ", ".join(f'"{name}"' for name in columns)

        # P5/P9: foreign keys are ON for this connection (PRAGMA at connect),
        # and project_board_items and project_board_links both reference this
        # table ON DELETE CASCADE -- dropping it with enforcement on would
        # cascade the children away. The pragma is a no-op inside a
        # transaction, so the copy runs outside one and is restored in a
        # finally, leaving enforcement on even if the rebuild raises.
        #
        # Plain `commit`, deliberately, not `force_commit`: the refusal above
        # is what makes this safe, and should it ever be removed, a gated
        # commit leaves the transaction open and the pragma read-back below
        # declines the rebuild. `force_commit` would instead commit the
        # caller's partial work and then destroy the children. The weaker call
        # is the safer one here.
        conn.commit()
        conn.execute("PRAGMA foreign_keys = OFF")
        if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 0:
            # P6: the pragma is applied silently or not at all, so the
            # precondition is read back rather than assumed. Stopping here
            # costs a database that cannot store 'canceled'; carrying on with
            # enforcement still ON would cost every item and note on every
            # board, at the DROP below.
            #
            # This branch carries no test, deliberately: the reachable way in
            # is a connection that swallows the commit above, and the only one
            # of those (`_DeferredCommitConnection`) is refused earlier. Any
            # other would still roll back in the `finally`, which undoes the
            # damage the check exists to prevent -- so a guard for it could
            # only ever pass. It is kept as a precondition check, not as
            # covered behaviour.
            conn.execute("PRAGMA foreign_keys = ON")
            logger.warning(
                "SVU-M2: project_boards status CHECK not widened -- foreign "
                "keys could not be turned off.")
            return
        try:
            # P1: `CREATE TABLE` is DDL in autocommit, durable the moment it
            # runs, and the rollback below cannot undo it. A rebuild that
            # failed after it -- a write lock held by the packaged app on the
            # INSERT, say -- would leave project_boards_svu on disk, and
            # sqlite_master stores a CREATE with `IF NOT EXISTS` stripped, so
            # every later launch would raise "table project_boards_svu already
            # exists" out of `DatabaseManager.__init__` and that database
            # could never be opened again. Dropping a leftover first makes the
            # rebuild re-entrant, which turns one transient lock back into a
            # transient failure.
            conn.execute("DROP TABLE IF EXISTS project_boards_svu")
            conn.execute(create_sql)
            conn.execute(
                f"INSERT INTO project_boards_svu ({column_list}) "
                f"SELECT {column_list} FROM project_boards"
            )
            conn.execute("DROP TABLE project_boards")
            conn.execute("ALTER TABLE project_boards_svu RENAME TO project_boards")
            conn.commit()
        finally:
            # The INSERT opens a transaction, and `PRAGMA foreign_keys` is
            # silently ignored while one is open -- so without this rollback a
            # failure part-way through would leave enforcement OFF for the
            # life of the connection, and the next board delete would orphan
            # its items and notes instead of cascading them.
            if conn.in_transaction:
                conn.rollback()
            conn.execute("PRAGMA foreign_keys = ON")

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
        self.close()


#: CIP-M1.1 -- the commitment table's columns after ``id``, in the order the
#: spec lists them. A database created by a build that had fewer gains the rest
#: here, one guarded ``ALTER`` per column, which is how ``time_blocks`` grows.
CALENDAR_COMMITMENT_COLUMNS = (
    ("event_id", "TEXT NOT NULL DEFAULT ''"),
    ("calendar_id", "TEXT NOT NULL DEFAULT 'primary'"),
    ("commitment_date", "TEXT NOT NULL DEFAULT ''"),
    ("start_time", "TEXT NOT NULL DEFAULT ''"),
    ("end_time", "TEXT NOT NULL DEFAULT ''"),
    ("start_minutes", "INTEGER NOT NULL DEFAULT 0"),
    ("end_minutes", "INTEGER NOT NULL DEFAULT 0"),
    ("title", "TEXT NOT NULL DEFAULT ''"),
    ("is_all_day", "INTEGER NOT NULL DEFAULT 0"),
    ("response_status", "TEXT"),
    ("transparency", "TEXT"),
    ("can_edit", "INTEGER NOT NULL DEFAULT 0"),
    ("is_recurring_instance", "INTEGER NOT NULL DEFAULT 0"),
    ("dismissed", "INTEGER NOT NULL DEFAULT 0"),
    ("fetched_at", "TEXT"),
    ("created_at", "TEXT NOT NULL DEFAULT ''"),
    ("updated_at", "TEXT NOT NULL DEFAULT ''"),
    # CIP-E1 (batch 2) -- other guests, so the Plan can ask whether to email
    # them during the gesture, without a network call before the dialog.
    ("guest_count", "INTEGER NOT NULL DEFAULT 0"),
)


def ensure_calendar_commitment_tables(conn: sqlite3.Connection) -> None:
    """Create the commitment cache and its per-date read record, idempotently.

    Purpose: CIP-M1.1, CIP-M1.3.
    Spec:    docs/spec_2026-11-08_calendar_into_the_plan.md#4-m1--the-commitment-store
    Tests:   tests/test_calendar_commitments.py::test_cipm11_the_migration_runs_twice_safely

    ``calendar_commitment_fetches`` holds one row per date ever read.
    ``fetched_at`` is the last read that **succeeded**; a failed read sets
    ``last_error`` and leaves ``fetched_at`` alone (D6), so the screen can say
    both "it failed" and "this is what we knew, as of then".
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS calendar_commitments (
            id TEXT PRIMARY KEY
        )
    """)
    present = {row[1] for row in conn.execute("PRAGMA table_info(calendar_commitments)")}
    for column, definition in CALENDAR_COMMITMENT_COLUMNS:
        if column not in present:
            conn.execute(
                f"ALTER TABLE calendar_commitments ADD COLUMN {column} {definition}"
            )
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_commitments_date
        ON calendar_commitments(commitment_date, start_minutes)
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS calendar_commitment_fetches (
            commitment_date TEXT PRIMARY KEY,
            fetched_at      TEXT,
            last_error      TEXT,
            attempted_at    TEXT NOT NULL
        )
    """)
    # A read that worked but skipped a calendar or an event says so (D6).
    fetch_columns = {row[1] for row in conn.execute("PRAGMA table_info(calendar_commitment_fetches)")}
    if "warning" not in fetch_columns:
        conn.execute("ALTER TABLE calendar_commitment_fetches ADD COLUMN warning TEXT")
