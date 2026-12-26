"""SubSegment and Category boards: data support for `VPSManager`.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

from __future__ import annotations

from typing import List

from . import rank_order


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
