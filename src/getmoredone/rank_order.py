"""Hand-ranked rows: one rule for projects, SubSegments and Categories.

Each ranked table has an integer ``display_order``. Neither function commits;
the caller owns the transaction. ``table`` and ``tie_break_sql`` are constants
from the calling module, never user input.
"""

import sqlite3
from datetime import datetime
from typing import Iterable, List

PROJECT_TIE_BREAK = "created_at ASC, title COLLATE NOCASE ASC"

#: SubSegments and Categories that have never been ranked go in this order.
SUBSEGMENT_TIE_BREAK = """
    (SELECT s.name FROM vision_segments s
      WHERE s.id = vision_subsegments.segment_id) COLLATE NOCASE ASC,
    name COLLATE NOCASE ASC
"""
CATEGORY_TIE_BREAK = """
    (SELECT s.name FROM vision_subsegments ss
       JOIN vision_segments s ON s.id = ss.segment_id
      WHERE ss.id = vision_categories.subsegment_id) COLLATE NOCASE ASC,
    (SELECT ss.name FROM vision_subsegments ss
      WHERE ss.id = vision_categories.subsegment_id) COLLATE NOCASE ASC,
    name COLLATE NOCASE ASC
"""


def renumber(conn: sqlite3.Connection, table: str, tie_break_sql: str) -> bool:
    """Rank every row 0..n-1, keeping the current order.

    Purpose: Give unranked rows a place at the end, and remove gaps and ties.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M1.B
    Tests:   tests/test_project_hierarchy_data.py::test_phb_m1b_initial_and_new_order
    Returns: True if any rank changed.
    """
    rows = conn.execute(f"""
        SELECT id, display_order FROM {table}
        ORDER BY CASE WHEN display_order IS NULL THEN 1 ELSE 0 END,
                 display_order ASC, {tie_break_sql}
    """).fetchall()
    return _write_ranks(
        conn, table,
        [(rank, row[0]) for rank, row in enumerate(rows) if row[1] != rank])


def reorder_visible(conn: sqlite3.Connection, table: str, tie_break_sql: str,
                    ordered_ids: Iterable[str]) -> bool:
    """Put the given rows in this order without moving any other row.

    Purpose: The given rows share out the ranks they already hold, so a row the
             screen is hiding keeps its own. Ids no longer in the table are
             ignored.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M1.C
    Tests:   tests/test_project_hierarchy_data.py::test_phb_m1c_hidden_projects_keep_rank
    Returns: True if any rank changed.
    """
    changed = renumber(conn, table, tie_break_sql)
    current = {row[0]: row[1] for row in conn.execute(
        f"SELECT id, display_order FROM {table}")}
    ids = [i for i in dict.fromkeys(ordered_ids) if i in current]
    slots = sorted(current[i] for i in ids)
    moves = [(rank, i) for rank, i in zip(slots, ids) if current[i] != rank]
    return _write_ranks(conn, table, moves) or changed


def moved_to(ordered_ids: List[str], source_id: str, target_id: str) -> List[str]:
    """The order after dropping one card on another.

    Purpose: The dropped card takes the target's place. Dragged forward it
             lands after the target, so it can reach the last place.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M5.G
    Tests:   tests/test_project_hierarchy_data.py::test_phb_m5g_drop_position
    """
    place = ordered_ids.index(target_id)
    moved = [i for i in ordered_ids if i != source_id]
    moved.insert(place, source_id)
    return moved


def _write_ranks(conn: sqlite3.Connection, table: str, moves: List[tuple]) -> bool:
    if not moves:
        # executemany opens a transaction even for an empty list, and a caller
        # that sees no change does not commit: the lock would stay held.
        return False
    now = datetime.now().isoformat()
    conn.executemany(
        f"UPDATE {table} SET display_order = ?, updated_at = ? WHERE id = ?",
        [(rank, now, row_id) for rank, row_id in moves])
    return True
