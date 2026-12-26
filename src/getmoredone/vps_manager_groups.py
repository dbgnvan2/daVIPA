"""SubSegment and Category boards: data support for `VPSManager`.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from . import rank_order
from .color_contrast import normalize_hex_color
from .models import ActionItem


#: How many blocking titles a refusal lists before it says "and N more".
REFUSAL_TITLE_CAP = 10


#: True for a project ``pb`` on plan element ``ape`` that is still exactly as
#: the app made it (PHB-D1). Anything else is the user's work: never delete it
#: along with the plan.
UNTOUCHED_STARTER_SQL = """
    (pb.title = TRIM(ape.key_field) AND pb.status = 'active'
     AND COALESCE(TRIM(pb.notes), '') = ''
     AND COALESCE(TRIM(pb.next_step), '') = ''
     AND COALESCE(pb.start_date, '') = ''
     AND COALESCE(pb.end_date, '') = ''
     AND pb.importance IS NULL
     AND COALESCE(pb.savor_count, 0) = 0
     AND NOT EXISTS (SELECT 1 FROM project_board_items pbi
                      WHERE pbi.project_board_id = pb.id)
     AND NOT EXISTS (SELECT 1 FROM project_board_links pbl
                      WHERE pbl.project_board_id = pb.id))
"""


def _counted_titles(noun: str, titles: List[str]) -> str:
    shown = ", ".join(titles[:REFUSAL_TITLE_CAP])
    if len(titles) > REFUSAL_TITLE_CAP:
        shown += f", and {len(titles) - REFUSAL_TITLE_CAP} more"
    return f"{len(titles)} {noun}{'' if len(titles) == 1 else 's'}: {shown}"


class GroupHasDependentsError(Exception):
    """A SubSegment or Category still has projects or action items.

    Purpose: Say what blocks the delete, so the user can move or delete it.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.A
    Tests:   tests/test_project_hierarchy_data.py::test_phb_m3a_delete_refused_for_project
             tests/test_project_hierarchy_data.py::test_phb_m3b_delete_refused_for_item
    """

    def __init__(self, name: str, project_titles: List[str], item_titles: List[str]):
        blockers = []
        if project_titles:
            blockers.append(_counted_titles("project", project_titles))
        if item_titles:
            blockers.append(_counted_titles("action item", item_titles))
        super().__init__(
            f"Cannot delete {name}. It has {'; and '.join(blockers)}. "
            "Move or delete them first.")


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
        column = self._group_column(subsegment_id, category_id)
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

    def get_group_delete_plan(self, subsegment_id: Optional[str] = None,
                              category_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """What deleting a group would remove, and what blocks it.

        Purpose: One check behind both deletes and the confirmation. A project
                 of any status blocks, except an untouched starter (PHB-D1).
                 So does an action item of any status.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.C
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m3c_starter_rule
                 tests/test_project_hierarchy_data.py::test_phb_m3c_a_touched_starter_blocks
        Returns: None if the group no longer exists. Otherwise ``name``;
                 ``categories`` and ``plan_elements``, removed with it;
                 ``starters`` and ``vision_texts`` (Vision Elements the user
                 has written text on), removed too; and ``project_titles`` and
                 ``item_titles``, which block.
        """
        column = self._group_column(subsegment_id, category_id)
        group_id = category_id or subsegment_id
        table = "vision_categories" if category_id else "vision_subsegments"
        conn = self.db.conn
        group = conn.execute(
            f"SELECT name FROM {table} WHERE id = ?", (group_id,)).fetchone()
        if not group:
            return None
        categories = [] if category_id else [row["name"] for row in conn.execute(
            "SELECT name FROM vision_categories WHERE subsegment_id = ? "
            "ORDER BY name COLLATE NOCASE", (group_id,))]
        elements = [dict(row) for row in conn.execute(f"""
            SELECT ape.id, ape.year, ape.key_field
            FROM annual_plan_elements ape
            JOIN vision_elements ve ON ve.id = ape.vision_element_id
            JOIN vision_categories cat ON cat.id = ve.category_id
            WHERE {column} = ?
            ORDER BY ape.year, ape.key_field COLLATE NOCASE
        """, (group_id,))]
        written = conn.execute(f"""
            SELECT ve.key_field
            FROM vision_elements ve
            JOIN vision_categories cat ON cat.id = ve.category_id
            WHERE {column} = ? AND COALESCE(TRIM(ve.vision_text), '') <> ''
            ORDER BY ve.key_field COLLATE NOCASE
        """, (group_id,)).fetchall()
        projects = conn.execute(f"""
            SELECT pb.id, pb.title,
                   {UNTOUCHED_STARTER_SQL} AS untouched
            FROM project_boards pb
            JOIN annual_plan_elements ape ON ape.id = pb.annual_plan_element_id
            JOIN vision_elements ve ON ve.id = ape.vision_element_id
            JOIN vision_categories cat ON cat.id = ve.category_id
            WHERE {column} = ?
            ORDER BY pb.title COLLATE NOCASE
        """, (group_id,)).fetchall()
        items = conn.execute(f"""
            SELECT ai.title
            FROM action_items ai
            JOIN annual_plan_elements ape ON ape.id = ai.annual_plan_element_id
            JOIN vision_elements ve ON ve.id = ape.vision_element_id
            JOIN vision_categories cat ON cat.id = ve.category_id
            WHERE {column} = ?
            ORDER BY ai.title COLLATE NOCASE
        """, (group_id,)).fetchall()
        return {
            "name": group["name"],
            "categories": categories,
            "plan_elements": elements,
            "vision_texts": [row["key_field"] for row in written],
            "starters": [{"id": p["id"], "title": p["title"]}
                         for p in projects if p["untouched"]],
            "project_titles": [p["title"] for p in projects if not p["untouched"]],
            "item_titles": [row["title"] for row in items],
        }

    def _delete_group(self, subsegment_id: Optional[str] = None,
                      category_id: Optional[str] = None) -> bool:
        """Delete a group with its plan elements and starters, or refuse.

        Purpose: Both taxonomy deletes. The check runs inside the transaction,
                 so what it saw is what gets deleted.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.D
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m3d_delete_is_all_or_nothing
        """
        with self.db_manager.transaction() as conn:
            plan = self.get_group_delete_plan(subsegment_id, category_id)
            if plan is None:
                return False
            if plan["project_titles"] or plan["item_titles"]:
                raise GroupHasDependentsError(
                    plan["name"], plan["project_titles"], plan["item_titles"])
            conn.executemany("DELETE FROM project_boards WHERE id = ?",
                             [(s["id"],) for s in plan["starters"]])
            # Categories, Vision Elements and annual records follow by cascade.
            table = "vision_categories" if category_id else "vision_subsegments"
            conn.execute(f"DELETE FROM {table} WHERE id = ?",
                         (category_id or subsegment_id,))
        return True

    def add_subsegment(self, segment_name: str, name: str, color_hex: str = "",
                       description: str = "", vision_text: str = "") -> str:
        """Add a SubSegment; refuse a name its Segment already has.

        Purpose: ``create_vision_subsegment`` hands back the existing record
                 for a duplicate name, and the dialog then wrote over it.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.G
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m3g_duplicate_refused
        """
        name, color = self._checked_group_input("SubSegment", name, color_hex)
        with self.db_manager.transaction():
            segment_id = self._create_or_get_vision_segment(segment_name)
            if self._resolve_vision_subsegment_id(segment_id, name):
                raise ValueError(
                    f"SubSegment '{name}' already exists in {segment_name}.")
            return self._create_or_get_vision_subsegment(
                segment_id, name, color, description, vision_text)

    def add_category(self, segment_name: str, subsegment_name: str, name: str,
                     color_hex: str = "", description: str = "",
                     vision_text: str = "", create_plan: bool = True) -> str:
        """Add a Category and, by default, this year's plan elements for it.

        Purpose: A Category added on the board can take projects at once. Its
                 starter project is made here too, since the board would make
                 it on the next refresh anyway.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.F
        Tests:   tests/test_project_hierarchy_data.py::test_phb_m3f_add_category_creates_plan
                 tests/test_project_hierarchy_data.py::test_phb_m3g_duplicate_refused
        """
        name, color = self._checked_group_input("Category", name, color_hex)
        with self.db_manager.transaction() as conn:
            segment_id = self._create_or_get_vision_segment(segment_name)
            subsegment_id = self._resolve_vision_subsegment_id(
                segment_id, subsegment_name)
            if not subsegment_id:
                raise ValueError(f"SubSegment '{subsegment_name}' does not "
                                 f"exist under '{segment_name}'.")
            if conn.execute(
                    "SELECT 1 FROM vision_categories "
                    "WHERE subsegment_id = ? AND LOWER(name) = LOWER(?)",
                    (subsegment_id, name)).fetchone():
                raise ValueError(
                    f"Category '{name}' already exists in {subsegment_name}.")
            category_id = self._create_or_get_vision_category(
                subsegment_id, name, color, description, vision_text)
            if create_plan:
                element_id = self.create_or_get_vision_element(
                    segment_name, subsegment_name, name)
                records = self.create_annual_records_from_vision_element(
                    date.today().year, element_id, commit=False,
                    ensure_project_board=False)
                self.db_manager.ensure_project_board_for_ape(
                    records["annual_plan_element_id"])
            return category_id

    @staticmethod
    def _checked_group_input(kind: str, name: str, color_hex: str):
        """The trimmed name and stored color, or ValueError."""
        name = (name or "").strip()
        if not name:
            raise ValueError(f"{kind} name is required.")
        color = normalize_hex_color(color_hex) if color_hex else None
        if color_hex and color is None:
            raise ValueError("Invalid color. Use #RRGGBB.")
        return name, color

    @staticmethod
    def _group_column(subsegment_id: Optional[str], category_id: Optional[str]) -> str:
        """The column that picks out one group in a query joined to ``cat``."""
        if bool(subsegment_id) == bool(category_id):
            raise ValueError("Give one of subsegment_id or category_id.")
        return "cat.id" if category_id else "cat.subsegment_id"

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
