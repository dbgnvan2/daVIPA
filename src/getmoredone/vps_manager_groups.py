"""SubSegment and Category boards: data support for `VPSManager`.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import rank_order
from .models import ActionItem


class VPSGroupsMixin:
    """The SubSegment and Category levels of the Project Board."""

    def set_subsegment_order(self, ordered_ids: List[str]) -> None:
        """Rank the visible SubSegments in this order.

        Purpose: Save a drag on the SubSegment board.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M1.D
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m1d_group_order_persists
        """
        with self.db_manager.transaction():
            rank_order.reorder_visible(
                self.db.conn, "vision_subsegments",
                rank_order.SUBSEGMENT_TIE_BREAK, ordered_ids)

    def set_category_order(self, ordered_ids: List[str]) -> None:
        """Rank the visible Categories in this order.

        Purpose: Save a drag on the Category board.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M1.D
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m1d_group_order_persists
        """
        with self.db_manager.transaction():
            rank_order.reorder_visible(
                self.db.conn, "vision_categories",
                rank_order.CATEGORY_TIE_BREAK, ordered_ids)

    def get_subsegment_groups(self, show_pending: bool = False,
                              show_completed: bool = False,
                              show_canceled: bool = False) -> List[Dict[str, Any]]:
        """Every SubSegment in rank order, with its project counts.

        Purpose: The cards of the SubSegment board, empty ones included. Active
                 projects always count; each flag adds its status, as in
                 ``get_project_boards``.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M2.A
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m2a_group_fields_and_counts
                 tests/test_project_hierarchy_data.py::test_phb_m2d_empty_groups_returned
        """
        statuses = self.db_manager.visible_project_statuses(
            show_pending, show_completed, show_canceled)
        rows = self.db.conn.execute(f"""
            SELECT vision_subsegments.*, seg.name AS segment_name,
                   {self._count_columns(statuses)}
            FROM vision_subsegments
            JOIN vision_segments seg ON seg.id = vision_subsegments.segment_id
            LEFT JOIN vision_categories cat
              ON cat.subsegment_id = vision_subsegments.id
            {self._PROJECT_JOINS}
            GROUP BY vision_subsegments.id
            ORDER BY vision_subsegments.display_order IS NULL,
                     vision_subsegments.display_order,
                     seg.name COLLATE NOCASE,
                     vision_subsegments.name COLLATE NOCASE
        """, statuses).fetchall()
        return [dict(row) for row in rows]

    def get_category_groups(self, subsegment_id: Optional[str] = None,
                            show_pending: bool = False,
                            show_completed: bool = False,
                            show_canceled: bool = False) -> List[Dict[str, Any]]:
        """Every Category in rank order, or one SubSegment's, with counts.

        Purpose: The cards of the Category board. Categories are told apart by
                 id, so two with the same name stay separate.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M2.B
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m2b_same_name_stays_separate
        """
        statuses = self.db_manager.visible_project_statuses(
            show_pending, show_completed, show_canceled)
        where = "WHERE cat.subsegment_id = ?" if subsegment_id else ""
        params = statuses + ([subsegment_id] if subsegment_id else [])
        rows = self.db.conn.execute(f"""
            SELECT cat.*, sub.name AS subsegment_name, seg.name AS segment_name,
                   {self._count_columns(statuses)}
            FROM vision_categories cat
            JOIN vision_subsegments sub ON sub.id = cat.subsegment_id
            JOIN vision_segments seg ON seg.id = sub.segment_id
            {self._PROJECT_JOINS}
            {where}
            GROUP BY cat.id
            ORDER BY cat.display_order IS NULL, cat.display_order,
                     seg.name COLLATE NOCASE, sub.name COLLATE NOCASE,
                     cat.name COLLATE NOCASE
        """, params).fetchall()
        return [dict(row) for row in rows]

    def get_group_loose_items(self, subsegment_id: Optional[str] = None,
                              category_id: Optional[str] = None) -> List[ActionItem]:
        """A group's action items that have a plan element but no project.

        Purpose: The panel's "No project" section. All statuses and all plan
                 years are returned; the panel's checkboxes choose among them.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M2.E
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m2e_loose_items
        """
        if bool(subsegment_id) == bool(category_id):
            raise ValueError("Give one of subsegment_id or category_id.")
        column = "cat.id" if category_id else "cat.subsegment_id"
        rows = self.db.conn.execute(f"""
            SELECT ai.*
            FROM action_items ai
            JOIN annual_plan_elements ape ON ape.id = ai.annual_plan_element_id
            JOIN vision_elements ve ON ve.id = ape.vision_element_id
            JOIN vision_categories cat ON cat.id = ve.category_id
            WHERE {column} = ?
              AND NOT EXISTS (SELECT 1 FROM project_board_items pbi
                               WHERE pbi.item_id = ai.id)
            ORDER BY CASE ai.status WHEN 'open' THEN 0
                                    WHEN 'completed' THEN 1 ELSE 2 END,
                     COALESCE(ai.start_date, ai.due_date, ''),
                     ai.priority_score DESC, ai.title COLLATE NOCASE
        """, (category_id or subsegment_id,)).fetchall()
        return [self.db_manager._row_to_action_item(row) for row in rows]

    #: Category ``cat`` to its projects, across every plan year.
    _PROJECT_JOINS = """
            LEFT JOIN vision_elements ve ON ve.category_id = cat.id
            LEFT JOIN annual_plan_elements ape ON ape.vision_element_id = ve.id
            LEFT JOIN project_boards pb ON pb.annual_plan_element_id = ape.id
    """

    @staticmethod
    def _count_columns(statuses: List[str]) -> str:
        marks = ",".join("?" for _ in statuses)
        return (f"COUNT(DISTINCT CASE WHEN pb.status IN ({marks}) THEN pb.id END)"
                " AS project_count,"
                " COUNT(DISTINCT CASE WHEN pb.status = 'active' THEN pb.id END)"
                " AS active_project_count")
