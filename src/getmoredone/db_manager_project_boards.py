"""Project board support mixin for `DatabaseManager`."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from . import rank_order
from .models import ProjectBoard, ProjectBoardLink, ProjectBoardStatus, Status


class DBManagerProjectBoardsMixin:
    def create_project_board(self, board: ProjectBoard) -> str:
        """Create a new project board."""
        board.updated_at = datetime.now().isoformat()
        if board.display_order is None:
            board.display_order = self._next_project_board_order()
        self.db.conn.execute("""
            INSERT INTO project_boards (
                id, title, annual_plan_element_id, start_date, end_date, importance, next_step, notes,
                display_order, status, completed_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            board.id, board.title, board.annual_plan_element_id, board.start_date, board.end_date,
            board.importance,
            board.next_step, board.notes, board.display_order, board.status, board.completed_at,
            board.created_at, board.updated_at
        ))
        self.db.conn.commit()
        return board.id

    def get_default_ape_for_category(self, category_id: str) -> Optional[str]:
        """The Category's plan element for this year, else its latest.

        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M6.B
        Tests:   tests/test_project_board_levels.py::test_phb_m6b_new_project_default
        """
        row = self.db.conn.execute("""
            SELECT ape.id FROM annual_plan_elements ape
            JOIN vision_elements ve ON ve.id = ape.vision_element_id
            WHERE ve.category_id = ?
            ORDER BY ape.year = ? DESC, ape.year DESC, ape.created_at
            LIMIT 1
        """, (category_id, date.today().year)).fetchone()
        return row["id"] if row else None

    def get_project_board(self, board_id: str) -> Optional[ProjectBoard]:
        """Fetch a single project board by ID."""
        row = self.db.conn.execute(
            "SELECT * FROM project_boards WHERE id = ?",
            (board_id,),
        ).fetchone()
        if not row:
            return None
        return self._row_to_project_board(row)

    def update_project_board(self, board: ProjectBoard) -> int:
        """Persist project board changes, taking its tasks along if it moved.

        Returns: How many tasks did not follow; see ``_move_project_tasks``.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M8.G
        Tests:   tests/test_project_lineage_moves.py::test_phb_m8g_tasks_follow_their_project
        """
        board.updated_at = datetime.now().isoformat()
        with self.transaction() as conn:
            stored = conn.execute(
                "SELECT annual_plan_element_id FROM project_boards WHERE id = ?",
                (board.id,)).fetchone()
            conn.execute("""
                UPDATE project_boards SET
                    title = ?, annual_plan_element_id = ?, start_date = ?, end_date = ?,
                    importance = ?, next_step = ?,
                    notes = ?, display_order = ?, status = ?, completed_at = ?, updated_at = ?
                WHERE id = ?
            """, (
                board.title, board.annual_plan_element_id, board.start_date, board.end_date,
                board.importance, board.next_step,
                board.notes, board.display_order, board.status, board.completed_at, board.updated_at, board.id
            ))
            if stored and stored["annual_plan_element_id"] != board.annual_plan_element_id:
                return self._move_project_tasks(
                    board.id, stored["annual_plan_element_id"],
                    board.annual_plan_element_id)
        return 0

    def _move_project_tasks(self, board_id: str, old_ape: Optional[str],
                            new_ape: Optional[str]) -> int:
        """Give a moved project's tasks its new plan element.

        Purpose: Only tasks that had the project's old one. A task filed
                 elsewhere in the plan, or nowhere, was put there separately,
                 and a Weekly Tactic is part of the plan, not of the project.
                 A stored Segment that matched the old plan element follows.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M8.G
        Tests:   tests/test_project_lineage_moves.py::test_phb_m8g_tasks_follow_their_project
                 tests/test_project_lineage_moves.py::test_phb_m8g_all_or_nothing
                 tests/test_project_lineage_moves.py::test_phb_m8g_week_filed_tasks_stay
                 tests/test_project_lineage_moves.py::test_phb_m8g_week_filed_tasks_are_counted_in_any_year
        Returns: How many stayed because they are filed under a Weekly Tactic,
                 in any plan year of the Category the project left.
                 Saving such a task takes the plan element from its tactic, so
                 moving one would last only until its next save.
        """
        if not old_ape or not new_ape:
            return 0
        self.db.conn.execute("""
            UPDATE action_items
               SET annual_plan_element_id = :new_ape,
                   segment_description_id = CASE
                       WHEN segment_description_id = :old_segment
                       THEN COALESCE(:new_segment, segment_description_id)
                       ELSE segment_description_id END,
                   updated_at = :now
             WHERE annual_plan_element_id = :old_ape
               AND COALESCE(item_type, '') != 'week'
               AND weekly_tactic_id IS NULL
               AND id IN (SELECT item_id FROM project_board_items
                           WHERE project_board_id = :board)
        """, {"new_ape": new_ape, "old_ape": old_ape, "board": board_id,
              "old_segment": self._segment_from_annual_plan(old_ape),
              "new_segment": self._segment_from_annual_plan(new_ape),
              "now": datetime.now().isoformat()})
        return self.db.conn.execute("""
            SELECT COUNT(*) AS n
              FROM project_board_items pbi
              JOIN action_items ai ON ai.id = pbi.item_id
              JOIN annual_plan_elements ape ON ape.id = ai.annual_plan_element_id
              JOIN annual_plan_elements old ON old.id = :old_ape
             WHERE pbi.project_board_id = :board
               AND ai.weekly_tactic_id IS NOT NULL
               AND COALESCE(ai.item_type, '') != 'week'
               AND ape.vision_element_id = old.vision_element_id
               AND ape.id != :new_ape
        """, {"board": board_id, "old_ape": old_ape,
              "new_ape": new_ape}).fetchone()["n"]

    def get_project_delete_plan(self, board_id: str) -> Optional[Dict[str, Any]]:
        """What deleting a project would affect, or None if it is gone.

        Purpose: One reading behind both the question and the delete. An item
                 that is also in another project, or is a Weekly Tactic (part
                 of the plan, not of the project), is kept.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M7.B
        Tests:   tests/test_project_delete.py::test_phb_m7b_plan_counts
        """
        conn = self.db.conn
        board = conn.execute(
            "SELECT title FROM project_boards WHERE id = ?", (board_id,)).fetchone()
        if not board:
            return None
        rows = conn.execute("""
            SELECT ai.id, ai.status,
                   COALESCE(ai.item_type, '') = 'week' OR EXISTS (
                       SELECT 1 FROM project_board_items other
                        WHERE other.item_id = ai.id
                          AND other.project_board_id != pbi.project_board_id) AS kept
              FROM project_board_items pbi
              JOIN action_items ai ON ai.id = pbi.item_id
             WHERE pbi.project_board_id = ?
        """, (board_id,)).fetchall()
        return {
            "title": board["title"],
            "open": sum(r["status"] == Status.OPEN for r in rows),
            "finished": sum(r["status"] != Status.OPEN for r in rows),
            "kept": sum(bool(r["kept"]) for r in rows),
            "deletable_ids": [r["id"] for r in rows if not r["kept"]],
        }

    def delete_project_board(self, board_id: str, delete_items: bool = False) -> bool:
        """Delete a project with its notes and links; False if it was gone.

        Purpose: Its action items are deleted too, or detached. A detached
                 item with no Annual Plan Element takes the project's, so it
                 stays in the Category it was listed under. All or nothing.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M7.C
        Tests:   tests/test_project_delete.py::test_phb_m7c_delete_items
                 tests/test_project_delete.py::test_phb_m7d_detach_items
                 tests/test_project_delete.py::test_phb_m7e_all_or_nothing
        """
        with self.transaction() as conn:
            plan = self.get_project_delete_plan(board_id)
            if plan is None:
                return False
            for item_id in plan["deletable_ids"]:
                if delete_items:
                    self.delete_action_item(item_id)
                    continue
                conn.execute("""
                    UPDATE action_items
                       SET annual_plan_element_id = (
                               SELECT annual_plan_element_id FROM project_boards
                                WHERE id = ?),
                           updated_at = ?
                     WHERE id = ? AND annual_plan_element_id IS NULL
                """, (board_id, datetime.now().isoformat(), item_id))
            conn.execute("DELETE FROM project_boards WHERE id = ?", (board_id,))
        return True

    def set_project_board_status(self, board_id: str, status: str) -> bool:
        """Update project board status.

        Purpose: SVU-M3 -- reads ``ProjectBoardStatus.ALL`` rather than naming
                 the statuses here, which is how this gate came to reject
                 `canceled` after the vocabulary gained it (global rule 8).
        Spec:    docs/spec_2026-11-16_status_vocabulary.md
        Tests:   tests/test_status_vocabulary.py::test_svum3_every_board_status_can_be_set
                 tests/test_status_vocabulary.py::test_svum3_an_unknown_board_status_is_refused
        """
        if status not in ProjectBoardStatus.ALL:
            return False

        completed_at = datetime.now().isoformat() if status == ProjectBoardStatus.COMPLETED else None
        cursor = self.db.conn.execute("""
            UPDATE project_boards
            SET status = ?, completed_at = ?, updated_at = ?
            WHERE id = ?
        """, (status, completed_at, datetime.now().isoformat(), board_id))
        self.db.conn.commit()
        # P6/P42: the return value is the screen's evidence that the write
        # landed, so it reports the row count rather than the fact that a
        # statement ran. A board deleted on another screen leaves a card whose
        # button still carries its id; that used to report success.
        return cursor.rowcount == 1

    @staticmethod
    def visible_project_statuses(
        show_pending: bool = False,
        show_completed: bool = False,
        show_canceled: bool = False,
    ) -> List[str]:
        """The project statuses the board's Show checkboxes let through.

        Purpose: One answer for the project list and the group counts.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M2.A
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m2a_group_fields_and_counts
        """
        # Active boards are ALWAYS shown; show_pending / show_completed each
        # ADD their status on top of active (they don't replace it). Previously
        # passing show_pending=True returned *only* pending boards, so callers
        # like the Scheduler's Projects tab saw zero boards when none were
        # pending.
        statuses = [ProjectBoardStatus.ACTIVE]
        if show_pending:
            statuses.append(ProjectBoardStatus.PENDING)
        if show_completed:
            statuses.append(ProjectBoardStatus.COMPLETED)
        # SVU-M3: `canceled` needs a way back into the list of its own. Without
        # one, a project canceled in the editor left the Projects screen and
        # there was no setting that brought it back -- the row was still there,
        # but nothing could reach it.
        if show_canceled:
            statuses.append(ProjectBoardStatus.CANCELED)
        return statuses

    def get_project_boards(
        self,
        show_pending: bool = False,
        show_completed: bool = False,
        show_canceled: bool = False,
    ) -> List[Dict[str, Any]]:
        """Project boards with APE metadata, linked-item counts and time totals.

        ``session_count`` and ``total_minutes`` (PT1) are derived here rather
        than stored on the row: a counter column is a status field that can
        disagree with the work logs it summarises (P6). ``savor_count`` on the
        board is a different quantity entirely — completed deliverables, for the
        reward phase — and carries no time.

        Tests: tests/test_project_time_totals.py::test_pt11_a_board_reports_its_sessions_and_minutes
               tests/test_project_time_totals.py::test_pt14_the_existing_counts_survive_multiple_sessions_per_item
        """
        self._normalize_project_board_order()

        statuses = self.visible_project_statuses(
            show_pending, show_completed, show_canceled)
        placeholders = ",".join("?" for _ in statuses)
        query = f"""
            SELECT
                pb.*,
                ape.year AS ape_year,
                ape.segment_name,
                ape.subsegment_name,
                ape.category_name,
                ape.key_field,
                gc.id AS category_id,
                gc.subsegment_id AS subsegment_id,
                vc.color_hex AS category_color_hex,
                COUNT(DISTINCT pbi.item_id) AS linked_item_count,
                SUM(CASE WHEN ai.status = 'open' THEN 1 ELSE 0 END) AS open_item_count,
                SUM(CASE WHEN ai.status = 'completed' THEN 1 ELSE 0 END) AS completed_item_count,
                -- PT1: how many timer sessions have been logged against this
                -- project, and how long they came to.
                --
                -- Correlated subqueries, deliberately NOT another LEFT JOIN.
                -- This query is grouped per board and already joins
                -- project_board_items and action_items; joining work_logs as
                -- well would produce one row per session per item, and while
                -- COUNT(DISTINCT pbi.item_id) survives that, the two SUM(CASE
                -- ...) counts above do not — every open item would be counted
                -- once per session logged against it. Invisible on any board
                -- whose items have at most one session each, which is why
                -- test_pt14 uses an item with three.
                (SELECT COUNT(*)
                   FROM work_logs wl
                   JOIN project_board_items wpbi ON wpbi.item_id = wl.item_id
                  WHERE wpbi.project_board_id = pb.id) AS session_count,
                COALESCE((SELECT SUM(wl.minutes)
                   FROM work_logs wl
                   JOIN project_board_items wpbi ON wpbi.item_id = wl.item_id
                  WHERE wpbi.project_board_id = pb.id), 0) AS total_minutes
            FROM project_boards pb
            LEFT JOIN annual_plan_elements ape
              ON ape.id = pb.annual_plan_element_id
            LEFT JOIN vision_elements ve
              ON ve.id = ape.vision_element_id
            LEFT JOIN vision_categories gc
              ON gc.id = ve.category_id
            LEFT JOIN vision_categories vc
              ON LOWER(vc.name) = LOWER(ape.category_name)
             AND vc.subsegment_id = (
                SELECT ss.id
                FROM vision_subsegments ss
                JOIN vision_segments s ON s.id = ss.segment_id
                WHERE LOWER(ss.name) = LOWER(ape.subsegment_name)
                  AND LOWER(s.name) = LOWER(ape.segment_name)
                LIMIT 1
             )
            LEFT JOIN project_board_items pbi
              ON pbi.project_board_id = pb.id
            LEFT JOIN action_items ai
              ON ai.id = pbi.item_id
            WHERE pb.status IN ({placeholders})
            GROUP BY 
                pb.id, pb.title, pb.annual_plan_element_id, pb.importance, pb.next_step, pb.notes, pb.display_order, pb.status, pb.completed_at, pb.created_at, pb.updated_at,
                ape.year, ape.segment_name, ape.subsegment_name, ape.category_name, ape.key_field, vc.color_hex
            ORDER BY
                CASE pb.status
                    WHEN 'active' THEN 0
                    WHEN 'pending' THEN 1
                    ELSE 2
                END,
                COALESCE(pb.display_order, 999999) ASC,
                COALESCE(pb.title, '') COLLATE NOCASE ASC
        """
        rows = self.db.conn.execute(query, statuses).fetchall()
        return [dict(row) for row in rows]

    def get_project_time_totals(self, board_id: str) -> Dict[str, int]:
        """Sessions and minutes for one board. Same numbers as get_project_boards.

        Purpose: PT1 — the detail pane has a fallback path that fetches a board
                 with ``SELECT *``, which has neither aggregate. Rendering zero
                 there was a fabricated number on a line that promises a real
                 one (P6); this lets that path ask instead.
        Tests:   tests/test_project_time_totals.py::test_pt41_the_single_board_totals_agree_with_the_grouped_query

        Two ways to compute one quantity is how they drift, so the agreement is
        pinned by a test rather than by both being read carefully (P5).
        """
        row = self.db.conn.execute(
            """
            SELECT COUNT(*) AS session_count,
                   COALESCE(SUM(wl.minutes), 0) AS total_minutes
              FROM work_logs wl
              JOIN project_board_items pbi ON pbi.item_id = wl.item_id
             WHERE pbi.project_board_id = ?
            """,
            (board_id,),
        ).fetchone()
        return {"session_count": row["session_count"],
                "total_minutes": row["total_minutes"]}

    def get_project_board_items(self, board_id: str) -> List[ActionItem]:
        """Return linked action items for one project board."""
        rows = self.db.conn.execute("""
            SELECT ai.*
            FROM action_items ai
            JOIN project_board_items pbi ON pbi.item_id = ai.id
            WHERE pbi.project_board_id = ?
            ORDER BY
                CASE ai.status
                    WHEN 'open' THEN 0
                    WHEN 'completed' THEN 1
                    ELSE 2
                END,
                COALESCE(ai.start_date, ai.due_date, '') ASC,
                ai.priority_score DESC,
                ai.title COLLATE NOCASE ASC
        """, (board_id,)).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    def link_action_item_to_project_board(self, board_id: str, item_id: str):
        """Link an action item to a project board."""
        self.db.conn.execute("""
            INSERT OR IGNORE INTO project_board_items (project_board_id, item_id, created_at)
            VALUES (?, ?, ?)
        """, (board_id, item_id, datetime.now().isoformat()))
        self.db.conn.execute(
            "UPDATE project_boards SET updated_at = ? WHERE id = ?",
            (datetime.now().isoformat(), board_id),
        )
        self.db.conn.commit()

    def link_item_to_project_exclusive(self, board_id: str, item_id: str):
        """Link an action item to exactly one project board, clearing previous project links and syncing APE."""
        self._refuse_if_weekly_tactic(item_id)
        now = datetime.now().isoformat()

        # One transaction: step 1 destroys rows and step 2 recreates them, so a
        # failure between the two would leave the item filed under nothing at
        # all. `with conn` commits on success and rolls back on any exception.
        with self.db.conn:
            # 1. Clear existing project links for this item
            self.db.conn.execute(
                "DELETE FROM project_board_items WHERE item_id = ?",
                (item_id,)
            )

            # 2. Add the new link
            self.db.conn.execute("""
                INSERT INTO project_board_items (project_board_id, item_id, created_at)
                VALUES (?, ?, ?)
            """, (board_id, item_id, now))

            # 3. The board decides the item's Annual Plan Element — including
            # when the board has none. The guard used to be
            # `if board and board.annual_plan_element_id:` with no else, so
            # moving an item onto a board with no APE left the *previous*
            # board's APE on the row: the item claimed a place in the plan
            # belonging to a project it was no longer on, and every reader
            # downstream (the lineage columns, the Scheduler's segment filter,
            # `inherit_project_links`) took that as ground truth. One rule, no
            # stale halves — and `confirm_exclusive_relink` asks first whenever
            # this write would change the item's APE.
            # Tests: tests/test_project_multi_link.py::test_c3_a_board_with_no_plan_element_clears_the_items
            board = self.get_project_board(board_id)
            if board:
                self.db.conn.execute(
                    "UPDATE action_items SET annual_plan_element_id = ?, updated_at = ? WHERE id = ?",
                    (board.annual_plan_element_id, now, item_id)
                )

            # 4. Touch the project board
            self.db.conn.execute(
                "UPDATE project_boards SET updated_at = ? WHERE id = ?",
                (now, board_id),
            )

    def unlink_action_item_from_project_board(self, board_id: str, item_id: str):
        """Unlink an action item from a project board."""
        self.db.conn.execute(
            "DELETE FROM project_board_items WHERE project_board_id = ? AND item_id = ?",
            (board_id, item_id),
        )
        self.db.conn.execute(
            "UPDATE project_boards SET updated_at = ? WHERE id = ?",
            (datetime.now().isoformat(), board_id),
        )
        self.db.conn.commit()

    def clear_item_project_links(self, item_id: str):
        """Remove an item from every project. Its Annual Plan Element stays.

        Purpose: taking an item off a project is one action, not two. Removing
                 the link used to null ``annual_plan_element_id`` as well, so
                 an item detached on the way to a *different* project lost its
                 place in the plan in between — and the Projects screen's own
                 "Unlink" button never did that, so the two paths disagreed
                 about what unlinking means.
        Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md#bp1
        Tests:   tests/test_project_multi_link.py::test_unlinking_keeps_the_plan_element

        Filing under a project still stamps that project's Annual Plan Element
        onto the item — the board decides while the item is on it. Detaching
        simply stops that, and leaves what was there.
        """
        self.db.conn.execute("DELETE FROM project_board_items WHERE item_id = ?", (item_id,))
        self.db.conn.commit()

    def is_weekly_tactic(self, item_id: str) -> bool:
        """Is this row a Weekly Tactic (``item_type='week'``)?

        The one predicate behind PL6, so the writer that refuses the operation
        and the dialog that describes it cannot disagree about which rows the
        rule covers.
        """
        row = self.db.conn.execute(
            "SELECT item_type FROM action_items WHERE id = ?", (item_id,)
        ).fetchone()
        return bool(row and row["item_type"] == "week")

    def _refuse_if_weekly_tactic(self, item_id: str) -> None:
        """A Weekly Tactic cannot be filed under a Project (PL6).

        Purpose: a tactic's Annual Plan Element is what its canonical title is
                 derived from, and filing re-stamps that APE — so the link is
                 forbidden outright, not merely when it would null the APE.
                 Guarding only the null write closed the loud half of the class
                 (a row ``update_action_item`` then refuses to save) and left
                 the quiet half open: filing a tactic under a board with a
                 *different* plan element silently re-parented it to another
                 lineage, and the result looked perfectly valid (P5, P13).
        Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1
        Tests:   tests/test_project_multi_link.py::test_f2_filing_never_strips_a_weekly_tactics_plan_element

        Raises ValueError, the way ``update_action_item`` already does for the
        same invariant, so a surface that has not filtered tactics out fails
        loudly rather than corrupting the plan.
        """
        if self.is_weekly_tactic(item_id):
            raise ValueError(
                "A Weekly Tactic cannot be filed under a Project: its Annual "
                "Plan Element is what its title is derived from."
            )

    def inherit_project_links(self, source_id: str, new_id: str) -> int:
        """Copy an item's project links onto an item derived from it.

        Purpose: PL12 — a follow-up (or a complete-and-create) of a project task
                 used to land with no project at all, because both copy paths
                 build the new row through a constructor that never mentions
                 project_board_items.
        Spec:    docs/unused-docs/implementation_plan_2026-08-19_item_editor_project_link.md#pl12
        Tests:   tests/test_item_editor_project_link.py::test_pl12_followup_inherits_project_link

        Exactly **one** link is copied — the source's first. Sweep F2: copying
        every link meant a follow-up of a legacy multi-filed row was itself a
        new multi-filed row, so the count BP2 reports could go *up* while the
        notice beside it promised the number only ever falls. An Action Item
        belongs to exactly one Project, and a copy is an Action Item.

        Returns the number of links copied (0 or 1).
        """
        board_ids = self.get_project_board_ids_for_item(source_id)
        if not board_ids:
            return 0

        if len(board_ids) > 1:
            logging.getLogger(__name__).warning(
                "[project] %s was filed under %d projects; its copy %s inherits "
                "only %s", source_id, len(board_ids), new_id, board_ids[0],
            )
        board_ids = board_ids[:1]
        now = datetime.now().isoformat()
        with self.db.conn:
            for board_id in board_ids:
                self.db.conn.execute("""
                    INSERT OR IGNORE INTO project_board_items (project_board_id, item_id, created_at)
                    VALUES (?, ?, ?)
                """, (board_id, new_id, now))
                self.db.conn.execute(
                    "UPDATE project_boards SET updated_at = ? WHERE id = ?",
                    (now, board_id),
                )

        # Keep the copy's Annual Plan Element consistent with the board it now
        # sits on — but only when nothing else has already set one, so this
        # never overwrites the weekly lineage a follow-up just inherited.
            copy_row = self.db.conn.execute(
                "SELECT annual_plan_element_id FROM action_items WHERE id = ?",
                (new_id,),
            ).fetchone()
            if copy_row is not None and not copy_row["annual_plan_element_id"]:
                board = self.get_project_board(board_ids[0])
                if board and board.annual_plan_element_id:
                    self.db.conn.execute(
                        "UPDATE action_items SET annual_plan_element_id = ?, updated_at = ? WHERE id = ?",
                        (board.annual_plan_element_id, now, new_id),
                    )

        return len(board_ids)

    def get_project_board_ids_for_item(self, item_id: str) -> List[str]:
        """Return all project boards linked to an action item."""
        rows = self.db.conn.execute(
            "SELECT project_board_id FROM project_board_items WHERE item_id = ? ORDER BY created_at",
            (item_id,),
        ).fetchall()
        return [row["project_board_id"] for row in rows]

    def get_project_boards_for_item(self, item_id: str) -> List[ProjectBoard]:
        """The boards an action item is filed under, oldest link first.

        Purpose: RP-5.3 — the reward protocol needs the board itself (for its
                 savor_count), not just its id, and it needs a defined order
                 because ``project_board_items`` is many-to-many.
        Spec:    docs/spec_2026-08-23_dopamine_reward_protocol.md#7-open-decisions
        Tests:   tests/test_reward_protocol_schema.py::test_rp63_first_linked_board_by_created_at_wins

        Filing became exclusive on every surface, so in practice this returns
        zero or one board. Rows created before that can still sit on several,
        which is why it returns a list and the caller takes the first (spec §7.1
        MVP rule) rather than this silently picking one.
        """
        rows = self.db.conn.execute(
            """
            SELECT pb.*
            FROM project_boards pb
            JOIN project_board_items pbi ON pbi.project_board_id = pb.id
            WHERE pbi.item_id = ?
            ORDER BY pbi.created_at, pb.id
            """,
            (item_id,),
        ).fetchall()
        return [self._row_to_project_board(row) for row in rows]

    def increment_project_savor_count(self, board_id: str) -> Optional[int]:
        """Advance a board's completed-deliverable counter by one.

        Purpose: RP-2.3 / RP-4.5c — the counter moves on every "Done", whether
                 or not the savor prompt was shown. The prompt is phase-gated;
                 the counter is not.
        Spec:    docs/spec_2026-08-23_dopamine_reward_protocol.md#3-config--decision-logic
        Tests:   tests/test_reward_protocol_schema.py::test_rp23_savor_count_column_and_migration
                 tests/test_reward_protocol_timer.py::test_rp45c_counter_advances_even_when_savor_is_not_shown

        Returns the new count, or None when no such board exists — a caller that
        was handed a stale board id learns about it rather than believing a
        completion was recorded (P2: the drop is surfaced, not silent).

        The increment is computed by SQL rather than read-modify-written in
        Python, so it cannot be based on a stale in-memory ``savor_count``.
        ``updated_at`` is deliberately left alone: a completion is not an edit
        of the project, and moving it would reorder the board lists.
        """
        cursor = self.db.conn.execute(
            "UPDATE project_boards SET savor_count = savor_count + 1 WHERE id = ?",
            (board_id,),
        )
        if cursor.rowcount == 0:
            self.db.conn.commit()
            logging.getLogger(__name__).warning(
                "[reward_protocol] cannot advance savor_count: no project board %s", board_id
            )
            return None
        self.db.conn.commit()
        row = self.db.conn.execute(
            "SELECT savor_count FROM project_boards WHERE id = ?", (board_id,)
        ).fetchone()
        return row["savor_count"] if row else None

    def get_items_on_multiple_project_boards(self) -> List[dict]:
        """Action items filed under more than one Project, worst first.

        Purpose: BP2 — filing became exclusive on every surface, but rows
                 created before that can still sit on several boards. They are
                 reported rather than cleaned up behind the user's back: an
                 exclusive re-link deletes the extras, so a silent migration
                 would destroy data nobody was asked about (P2).
        Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md#bp2
        Tests:   tests/test_project_multi_link.py

        Returns one dict per item: ``id``, ``title`` and ``board_count``.
        """
        rows = self.db.conn.execute("""
            SELECT ai.id AS id,
                   ai.title AS title,
                   COUNT(pbi.project_board_id) AS board_count
            FROM action_items ai
            JOIN project_board_items pbi ON pbi.item_id = ai.id
            GROUP BY ai.id
            HAVING COUNT(pbi.project_board_id) > 1
            ORDER BY board_count DESC, ai.title COLLATE NOCASE ASC
        """).fetchall()
        return [
            {"id": row["id"], "title": row["title"], "board_count": row["board_count"]}
            for row in rows
        ]

    # BP5 — the Scheduler's "Unlinked (No Project)" list. A default cap rather
    # than none: the box shows a handful of rows, and the query behind it used
    # to load every open unlinked item in the database to fill it.
    UNLINKED_ITEMS_DEFAULT_LIMIT = 500

    _UNLINKED_FROM = """
            FROM action_items ai
            LEFT JOIN project_board_items pbi ON pbi.item_id = ai.id
            WHERE pbi.project_board_id IS NULL
    """

    def get_unlinked_action_items(
        self,
        status_filter: str = "open",
        limit: Optional[int] = UNLINKED_ITEMS_DEFAULT_LIMIT,
        who_filter: Optional[str] = None,
    ) -> List[ActionItem]:
        """Return action items that are NOT linked to any project board.

        Purpose: BP5 — capped, because the Scheduler renders a fixed number of
                 rows from this list and the uncapped query loaded the whole
                 table to build them.
        Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md#bp5
        Tests:   tests/test_db_project_drag.py::test_bp5_unlinked_items_are_capped_and_the_drop_is_countable

        ``limit=None`` restores the uncapped behaviour. What the cap dropped is
        not silent: :meth:`count_unlinked_action_items` returns the true total,
        and the Scheduler labels the box "showing N of M" (P9).

        ``who_filter`` is here rather than left to the caller because a cap
        applied before a filter drops rows the filter would have kept, and then
        the "showing N of M" describes a different set than the one on screen
        (sweep F3). The count takes the same argument for the same reason.
        """
        query = "SELECT ai.*" + self._UNLINKED_FROM
        params: List[object] = []
        query, params = self._apply_unlinked_filters(query, params, status_filter, who_filter)

        query += " ORDER BY ai.priority_score DESC, ai.title COLLATE NOCASE ASC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))

        rows = self.db.conn.execute(query, params).fetchall()
        return [self._row_to_action_item(row) for row in rows]

    def _apply_unlinked_filters(self, query, params, status_filter, who_filter):
        """The WHERE clauses the list and the count must share.

        Two queries with two hand-written filter blocks is exactly how a count
        and a list come to disagree (P19), so there is one block.
        """
        if status_filter:
            query += " AND ai.status = ?"
            params.append(status_filter)
        if who_filter is not None:
            # The owner is resolved in Python and matched by exact value,
            # rather than compared with SQL string functions. The gate is
            # ``is not None``, not truthiness: an empty-string filter used to
            # fall past it and drop the filter altogether, so the unlinked list
            # returned *everything* while the project-board branch's
            # ``_matches_who`` returned nothing for the same value (sweep pass
            # 5, P5).
            #
            # ``LOWER(TRIM(ai.who)) = ?`` looked equivalent to the Python
            # predicate this replaced and was not: SQLite's LOWER is ASCII-only
            # and its TRIM strips only U+0020, so a stored "JOSÉ" or a trailing
            # tab stopped matching and the "No Project" box read zero with no
            # signal (P2). Doing it symmetrically in SQL fixes the asymmetry but
            # still cannot fold "JOSÉ" onto "josé" — the comparison has to
            # happen where Python's casing rules apply.
            matches = self._who_values_matching(who_filter)
            if not matches:
                query += " AND 0"
            else:
                query += " AND ai.who IN (%s)" % ",".join("?" for _ in matches)
                params.extend(matches)
        return query, params

    def _who_values_matching(self, who_filter: str) -> List[str]:
        """Stored ``who`` values equal to ``who_filter`` ignoring case and space.

        ``.strip().lower()`` on both sides — exactly the predicate the Scheduler
        applied in Python before the filter moved into the query, so moving it
        changed *when* rows are dropped (before the cap, not after) and not
        *which* ones — with one deliberate exception. The Python form was
        ``item.who and item.who.strip().lower() == ...``, which excluded a row
        with no owner but *did* match a whitespace-only owner against a
        whitespace-only filter. A blank filter matches nothing here instead,
        because "filter by nobody" returning a set of rows is a worse answer
        than returning none; ``DragScheduleScreen._matches_who`` applies the
        same rule on the project-board branch so those two branches cannot
        disagree (sweep pass 4/5).

        Parity is with that branch, not with the whole screen, and the two
        blank forms do not even agree with each other elsewhere:
        ``get_all_items`` / ``get_upcoming_items`` gate on ``if who_filter:``,
        so ``"   "`` reaches their ``LOWER(TRIM(COALESCE(who,'')))`` and
        matches owner-less rows, while ``""`` is falsy and drops the filter
        entirely, returning everything. They are shared with other screens and
        are recorded in BACKLOG.md rather than changed from here.
        """
        target = who_filter.strip().lower()
        if not target:
            return []
        rows = self.db.conn.execute(
            "SELECT DISTINCT who FROM action_items WHERE who IS NOT NULL"
        ).fetchall()
        return [row["who"] for row in rows
                if (row["who"] or "").strip().lower() == target]

    def count_unlinked_action_items(
        self,
        status_filter: str = "open",
        who_filter: Optional[str] = None,
    ) -> int:
        """How many action items are not linked to any project board.

        Purpose: BP5 — the Scheduler wanted the number, not the rows, and was
                 calling ``len(get_unlinked_action_items(...))`` to get it.
        Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md#bp5
        Tests:   tests/test_db_project_drag.py::test_bp5_count_matches_the_uncapped_list
        """
        query = "SELECT COUNT(*) AS n" + self._UNLINKED_FROM
        params: List[object] = []
        query, params = self._apply_unlinked_filters(query, params, status_filter, who_filter)
        row = self.db.conn.execute(query, params).fetchone()
        return int(row["n"]) if row else 0

    def add_project_board_link(self, link: ProjectBoardLink):
        """Add a link to a project board.

        Purpose: Persist a new project-board link (a Project Note), including
                 its initial status.
        Spec:    docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M1.A.4
        Tests:   tests/test_project_notes.py::test_link_status_roundtrip
        """
        self.db.conn.execute("""
            INSERT INTO project_board_links (id, project_board_id, label, url, link_type, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (link.id, link.project_board_id, link.label, link.url, link.link_type, link.status, link.created_at))
        self.db.conn.commit()

    def get_project_board_links(
        self,
        board_id: str,
        include_completed: bool = True,
    ) -> List[ProjectBoardLink]:
        """Get links for a project board, newest first.

        Purpose: Fetch Project Notes for display. include_completed defaults to
                 True so existing callers (Open Notes dialog, count display)
                 don't change behavior; the new UI passes False when the shared
                 Show Completed toggle is off.
        Spec:    docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M2.A.3
        Tests:   tests/test_project_notes.py::test_get_links_filters_by_status
                 tests/test_project_notes.py::test_link_status_roundtrip
        """
        if include_completed:
            rows = self.db.conn.execute(
                "SELECT * FROM project_board_links WHERE project_board_id = ? ORDER BY created_at DESC",
                (board_id,),
            ).fetchall()
        else:
            rows = self.db.conn.execute(
                "SELECT * FROM project_board_links "
                "WHERE project_board_id = ? AND status = 'open' "
                "ORDER BY created_at DESC",
                (board_id,),
            ).fetchall()
        return [self._row_to_project_board_link(row) for row in rows]

    def complete_project_note(self, link_id: str) -> bool:
        """Mark a project-board link (Project Note) as completed.

        Purpose: Status change handler for the Project Notes list.
        Spec:    docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M2.A.1
        Tests:   tests/test_project_notes.py::test_complete_project_note
        Returns: True if a row was updated, False if link_id was unknown.
        """
        cursor = self.db.conn.execute(
            "UPDATE project_board_links SET status = 'completed' WHERE id = ?",
            (link_id,),
        )
        self.db.conn.commit()
        return cursor.rowcount > 0

    def reopen_project_note(self, link_id: str) -> bool:
        """Mark a project-board link (Project Note) as open.

        Purpose: Inverse of complete_project_note — used by the Reopen button.
        Spec:    docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M2.A.2
        Tests:   tests/test_project_notes.py::test_reopen_project_note
        Returns: True if a row was updated, False if link_id was unknown.
        """
        cursor = self.db.conn.execute(
            "UPDATE project_board_links SET status = 'open' WHERE id = ?",
            (link_id,),
        )
        self.db.conn.commit()
        return cursor.rowcount > 0

    def delete_project_board_link(self, link_id: str):
        """Delete a project board link."""
        self.db.conn.execute("DELETE FROM project_board_links WHERE id = ?", (link_id,))
        self.db.conn.commit()

    def list_annual_plan_element_catalog(self) -> List[Dict[str, Any]]:
        """Return Annual Plan Elements for pickers."""
        rows = self.db.conn.execute("""
            SELECT
                ape.id,
                ape.year,
                ape.segment_name,
                ape.subsegment_name,
                ape.category_name,
                ape.key_field,
                ve.category_id,
                vc.color_hex AS category_color_hex
            FROM annual_plan_elements ape
            LEFT JOIN vision_elements ve ON ve.id = ape.vision_element_id
            LEFT JOIN vision_categories vc
              ON LOWER(vc.name) = LOWER(ape.category_name)
             AND vc.subsegment_id = (
                SELECT ss.id
                FROM vision_subsegments ss
                JOIN vision_segments s ON s.id = ss.segment_id
                WHERE LOWER(ss.name) = LOWER(ape.subsegment_name)
                  AND LOWER(s.name) = LOWER(ape.segment_name)
                LIMIT 1
             )
            ORDER BY ape.year DESC, ape.segment_name COLLATE NOCASE, ape.subsegment_name COLLATE NOCASE, ape.category_name COLLATE NOCASE
        """).fetchall()
        return [dict(row) for row in rows]

    def list_category_catalog(self) -> List[Dict[str, Any]]:
        """Every SubSegment with its Categories, for the project editor.

        Purpose: Unlike the plan element catalog, this includes a Category
                 with no plan element, and a SubSegment with no Category (its
                 ``id`` and ``name`` are None), so neither goes missing.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M8.F
        Tests:   tests/test_project_board_levels.py::test_phb_m8f_a_category_without_a_plan_is_refused
        """
        rows = self.db.conn.execute("""
            SELECT c.id, c.name, ss.id AS subsegment_id,
                   ss.name AS subsegment_name, s.name AS segment_name
            FROM vision_subsegments ss
            JOIN vision_segments s ON s.id = ss.segment_id
            LEFT JOIN vision_categories c ON c.subsegment_id = ss.id
            ORDER BY s.name COLLATE NOCASE, ss.name COLLATE NOCASE,
                     c.name COLLATE NOCASE
        """).fetchall()
        return [dict(row) for row in rows]

    def _project_for_plan_lineage(self, annual_plan_element_id: str) -> Optional[str]:
        """A project on this APE, or on the same Category's APE in any year."""
        row = self.db.conn.execute("""
            SELECT pb.id
            FROM project_boards pb
            LEFT JOIN annual_plan_elements ape ON ape.id = pb.annual_plan_element_id
            LEFT JOIN vision_elements ve ON ve.id = ape.vision_element_id
            WHERE pb.annual_plan_element_id = :ape
               OR ve.category_id = (
                    SELECT own.category_id
                    FROM annual_plan_elements a
                    JOIN vision_elements own ON own.id = a.vision_element_id
                    WHERE a.id = :ape)
            ORDER BY pb.annual_plan_element_id = :ape DESC, ape.year DESC,
                     pb.created_at ASC
            LIMIT 1
        """, {"ape": annual_plan_element_id}).fetchone()
        return row["id"] if row else None

    def ensure_project_board_for_ape(self, annual_plan_element_id: str) -> Optional[str]:
        """Create a starter project for an APE whose Category has no project.

        Purpose: A project runs across plan years, so a project of any status
                 in any year is enough; its id is returned and nothing is made.
                 Called when a plan element is created, never when the board is
                 drawn: that brought deleted projects straight back (M7.A).
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M2.F
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m2f_no_second_year_starter
        """
        existing = self._project_for_plan_lineage(annual_plan_element_id)
        if existing:
            return existing

        row = self.db.conn.execute("""
            SELECT key_field, category_name
            FROM annual_plan_elements
            WHERE id = ?
        """, (annual_plan_element_id,)).fetchone()
        if not row:
            return None

        board = ProjectBoard(
            title=(row["key_field"] or row["category_name"] or "Project").strip(),
            annual_plan_element_id=annual_plan_element_id,
            display_order=self._next_project_board_order(),
        )
        return self.create_project_board(board)

    def set_project_board_order(self, ordered_ids: List[str]):
        """Persist a left-to-right, top-to-bottom project note order.

        Purpose: Save a drag. Projects not in the list are hidden by a filter,
                 and keep the rank they have.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M1.C
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m1c_hidden_projects_keep_rank
        """
        with self.transaction():
            rank_order.reorder_visible(
                self.db.conn, "project_boards",
                rank_order.PROJECT_TIE_BREAK, ordered_ids)

    def _next_project_board_order(self) -> int:
        row = self.db.conn.execute(
            "SELECT COALESCE(MAX(display_order), -1) AS max_order FROM project_boards"
        ).fetchone()
        return int(row["max_order"]) + 1 if row else 0

    def _normalize_project_board_order(self):
        if rank_order.renumber(self.db.conn, "project_boards",
                               rank_order.PROJECT_TIE_BREAK):
            self.db.conn.commit()

    # The two row mappers that used to live here — _row_to_project_board and
    # _row_to_project_board_link — were shadowed by identically named methods on
    # DatabaseManager and never ran. They had drifted: the copy here did not
    # hydrate start_date/end_date, so a reader following this file would have
    # concluded a project's dates are lost on load. They are not; the live copy
    # in db_manager.py reads them. Removed rather than fixed, because two
    # definitions of the same mapping is the defect.
