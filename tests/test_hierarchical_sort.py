"""HSD -- the Hierarchical tree is ordered by date, earliest first.

Purpose: the screen drew its roots in ``priority_score`` order, so an item
         dated today or earlier sat wherever its score put it among 109 roots
         and read as missing. Nothing filtered it out; nothing surfaced it
         either. One key orders the roots, the children and the flat search
         results alike.
Spec:    docs/spec_2026-12-07_hierarchy_sort_by_date.md
Tests:   this file

Every ``DatabaseManager`` here is built on ``tmp_path``, so no test touches the
user's real application database. The one window is built withdrawn through
``conftest.withdrawn_root``, so it does not take the ``mapped_windows``
fixture and the count asserted by ``tests/test_ci_contract.py`` does not move.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

import customtkinter as ctk  # noqa: E402

from conftest import withdrawn_root  # noqa: E402
from src.getmoredone.db_manager import DatabaseManager  # noqa: E402
from src.getmoredone.models import (  # noqa: E402
    ActionItem,
    PriorityFactors,
    Status,
)
from src.getmoredone.screens.hierarchical import (  # noqa: E402
    HierarchicalScreen,
    hierarchy_sort_key,
)


# --------------------------------------------------------------- helpers ----


def _db(tmp_path) -> DatabaseManager:
    return DatabaseManager(str(tmp_path / "hierarchy_sort.db"))


HIGH = PriorityFactors.IMPORTANCE["Critical"]
LOW = PriorityFactors.IMPORTANCE["Low"]


def _item(db: DatabaseManager, title: str, start_date=None, due_date=None,
          importance: int = LOW, parent_id=None,
          status: str = Status.OPEN) -> ActionItem:
    """Create an item and return it as stored.

    The score is set through ``importance`` rather than ``priority_score``:
    ``create_action_item`` recomputes the score from the four factors, so a
    score passed in directly is overwritten before the row is written.
    """
    item = ActionItem(who="Me", title=title, start_date=start_date,
                      due_date=due_date, importance=importance,
                      parent_id=parent_id, status=status)
    return db.get_action_item(db.create_action_item(item, apply_defaults=False))


def _app():
    """The two segment-colour calls ``refresh`` makes on the app object."""
    return SimpleNamespace(vps_manager=SimpleNamespace(
        get_segment_colors_by_id=lambda: {},
        get_segment_color_map=lambda: {},
    ))


def _titles(screen) -> list:
    """The rendered rows' title strings, in grid order.

    The title is column 0 of each row frame; ``create_item_row`` puts the
    indent in that cell's padding, not in the frame, so the frame order is the
    draw order.
    """
    frames = [c for c in screen.scroll_frame.winfo_children() if c.grid_info()]
    frames.sort(key=lambda c: int(c.grid_info()["row"]))
    out = []
    for frame in frames:
        title = next(c for c in frame.winfo_children()
                     if c.grid_info() and str(c.grid_info()["column"]) == "0")
        # A child's title carries a "\u2514\u2500 " tree glyph; the order is
        # what these tests are about, not the decoration.
        out.append(title.cget("text").lstrip("\u2514\u2500 "))
    return out


# ------------------------------------------------------------- the key ------


def test_hsdm1_the_key_puts_earlier_dates_first():
    """HSD-M1 -- an item dated today or earlier sorts above a later one.

    This is the whole complaint: the past-dated item was last by score.
    """
    items = [
        ActionItem(who="Me", title="Next week", start_date="2026-12-14"),
        ActionItem(who="Me", title="Overdue", start_date="2026-11-30"),
        ActionItem(who="Me", title="Today", start_date="2026-12-07"),
    ]
    assert [i.title for i in sorted(items, key=hierarchy_sort_key)] == [
        "Overdue", "Today", "Next week"]


@pytest.mark.parametrize("start_date, due_date, expected", [
    ("2026-12-01", "2026-12-20", "2026-12-01"),   # start wins
    (None, "2026-12-20", "2026-12-20"),           # due stands in
    ("", "2026-12-20", "2026-12-20"),             # blank is absent
    ("   ", "2026-12-20", "2026-12-20"),          # whitespace is absent
])
def test_hsdm2_the_date_read_is_start_then_due(start_date, due_date, expected):
    """HSD-M2 -- the key reads ``start_date``, falling back to ``due_date``.

    A blank string is stored by some paths where ``NULL`` is stored by others,
    and both mean the field is unset.
    """
    item = ActionItem(who="Me", title="X", start_date=start_date,
                      due_date=due_date)
    # The key's third element is the date itself; the two before it are the
    # "not open" and "no date" flags (HSD-M9, HSD-M3).
    assert hierarchy_sort_key(item)[2] == expected


def test_hsdm3_dateless_items_sort_after_every_dated_one():
    """HSD-M3 -- an item with no date goes last, not first.

    An empty string sorts below every real date in string order, so the key
    carries a leading flag rather than relying on the date alone.
    """
    items = [
        ActionItem(who="Me", title="No date"),
        ActionItem(who="Me", title="Dated", start_date="2026-12-14"),
    ]
    assert [i.title for i in sorted(items, key=hierarchy_sort_key)] == [
        "Dated", "No date"]


def test_hsdm1b_the_tie_break_is_priority_then_creation():
    """HSD-M1 -- items sharing a date keep today's order between them.

    Score descending, then ``created_at`` ascending -- what ``get_root_items``
    ordered by before this change.
    """
    low = ActionItem(who="Me", title="Low", start_date="2026-12-07",
                     priority_score=10, created_at="2026-01-01T00:00:00")
    high = ActionItem(who="Me", title="High", start_date="2026-12-07",
                      priority_score=90, created_at="2026-06-01T00:00:00")
    older = ActionItem(who="Me", title="Older", start_date="2026-12-07",
                       priority_score=90, created_at="2026-02-01T00:00:00")
    ordered = sorted([low, high, older], key=hierarchy_sort_key)
    assert [i.title for i in ordered] == ["Older", "High", "Low"]


# ------------------------------------------------------------ the screen ----


def test_hsdm4_hsdm5_the_tree_draws_roots_and_children_by_date(tmp_path):
    """HSD-M4, HSD-M5 -- the drawn tree is in date order at both levels.

    The roots come back from ``get_root_items`` by score and the children from
    ``get_children`` by score, so this fails on both counts before the key is
    applied.
    """
    db = _db(tmp_path)
    root = None
    try:
        _item(db, "Root later", start_date="2026-12-20", importance=HIGH)
        earlier = _item(db, "Root earlier", start_date="2026-11-30",
                        importance=LOW)
        _item(db, "Child later", start_date="2026-12-05",
              importance=HIGH, parent_id=earlier.id)
        _item(db, "Child earlier", start_date="2026-12-01",
              importance=LOW, parent_id=earlier.id)

        root = withdrawn_root()
        screen = HierarchicalScreen(root, db, _app())
        screen.update_idletasks()

        assert _titles(screen) == [
            "Root earlier", "Child earlier", "Child later", "Root later"]
    finally:
        if root is not None:
            root.destroy()
        db.db.close()


def test_hsdm6_search_results_take_the_same_order(tmp_path):
    """HSD-M6 -- the flat search list is dated too, not left on score order.

    The search path draws ``search_items`` directly, bypassing the root
    reader, so it needs the key applied at its own site.
    """
    db = _db(tmp_path)
    root = None
    try:
        _item(db, "Hunt later", start_date="2026-12-20", importance=HIGH)
        _item(db, "Hunt earlier", start_date="2026-11-30", importance=LOW)

        root = withdrawn_root()
        screen = HierarchicalScreen(root, db, _app())
        screen.search_entry.insert(0, "Hunt")
        screen.perform_search()
        screen.update_idletasks()

        assert _titles(screen) == ["Hunt earlier", "Hunt later"]
    finally:
        if root is not None:
            root.destroy()
        db.db.close()


def test_hsdm7_the_shared_readers_keep_their_own_order(tmp_path):
    """HSD-M7 -- the sort lives in the screen, not in the two readers.

    ``get_children`` has seven callers in ``src/`` and ``get_root_items`` is
    read by this screen alone; re-ordering the SQL would drag the other six
    along silently. This pins the readers' documented order so a later change
    cannot quietly move the sort down into them.
    """
    db = _db(tmp_path)
    try:
        parent = _item(db, "Parent")
        _item(db, "Low child", start_date="2026-11-30", importance=LOW,
              parent_id=parent.id)
        _item(db, "High child", start_date="2026-12-20", importance=HIGH,
              parent_id=parent.id)
        _item(db, "Low root", start_date="2026-11-30", importance=LOW)

        assert [i.title for i in db.get_children(parent.id)] == [
            "High child", "Low child"]
        assert [i.title for i in db.get_root_items(status_filter="open")] == [
            "Parent", "Low root"]
    finally:
        db.db.close()


def test_hsdm8_the_header_controls_all_survive(tmp_path):
    """HSD-M8 -- the change touches ordering only, not the header.

    Search box, Search button, the status filter and + New Item are the
    screen's contract (``docs/AGENT_UI_REGRESSION_POLICY.md``).
    """
    db = _db(tmp_path)
    root = None
    try:
        root = withdrawn_root()
        screen = HierarchicalScreen(root, db, _app())
        screen.update_idletasks()

        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)

        buttons = {w.cget("text") for w in walk(screen)
                   if isinstance(w, ctk.CTkButton)}
        assert {"Search", "+ New Item"} <= buttons
        assert screen.status_combo.cget("values") == ["open", "completed", "all"]
        assert screen.search_entry.winfo_exists()
    finally:
        if root is not None:
            root.destroy()
        db.db.close()


def test_hsdm9_open_work_leads_whatever_the_dates_say(tmp_path):
    """HSD-M9 -- a completed item never outranks an open one on ``all``.

    Completed items keep the dates they had, and a finished item's dates are
    in the past almost by definition: 740 of the 742 completed roots in the
    live database are dated before today. A key that read the date alone put
    every open item below every completed one -- the complaint this batch was
    written to fix, re-created on the ``all`` filter. Found by the cold pass;
    no test in the first draft set the Status box.
    """
    db = _db(tmp_path)
    root = None
    try:
        _item(db, "Done long ago", start_date="2026-01-05",
              status=Status.COMPLETED)
        _item(db, "Canceled long ago", start_date="2026-01-06",
              status=Status.CANCELED)
        _item(db, "Open and later", start_date="2026-12-20")

        root = withdrawn_root()
        screen = HierarchicalScreen(root, db, _app())
        screen.status_var.set("all")
        screen.refresh()
        screen.update_idletasks()

        assert _titles(screen) == [
            "Open and later", "Done long ago", "Canceled long ago"]
    finally:
        if root is not None:
            root.destroy()
        db.db.close()


def test_hsdm9_a_completed_child_sits_below_its_open_siblings(tmp_path):
    """HSD-M9 -- and it reaches the default ``open`` filter.

    ``get_children`` takes no status filter, so a parent's child list mixes
    statuses whatever the Status box says: 157 of the 176 children in the live
    database are completed. A date-only key drew those above the open ones.
    """
    db = _db(tmp_path)
    root = None
    try:
        parent = _item(db, "Parent", start_date="2026-12-10")
        _item(db, "Done child", start_date="2026-01-05",
              status=Status.COMPLETED, parent_id=parent.id)
        _item(db, "Open child", start_date="2026-12-20", parent_id=parent.id)

        root = withdrawn_root()
        screen = HierarchicalScreen(root, db, _app())
        screen.update_idletasks()

        assert _titles(screen) == ["Parent", "Open child", "Done child"]
    finally:
        if root is not None:
            root.destroy()
        db.db.close()


@pytest.mark.parametrize("bad", ["12/07/2026", "Dec 7", "2026-13-01", "next week"])
def test_hsdm10_an_unusable_date_sorts_with_the_undated(bad):
    """HSD-M10 -- a date that is not ISO does not pin itself to the top.

    Nothing on the write path enforces the format: ``item_editor.py`` catches
    the parse error and stores the raw entry text. ``"12/07/2026"`` sorts above
    every ``"2026-..."`` string, so one mistyped date would have led the whole
    tree in silence. Found by the cold pass.
    """
    bad_item = ActionItem(who="Me", title="Mistyped", start_date=bad)
    dated = ActionItem(who="Me", title="Real", start_date="2026-12-20")
    ordered = sorted([bad_item, dated], key=hierarchy_sort_key)
    assert [i.title for i in ordered] == ["Real", "Mistyped"]


def test_hsdm10_an_unusable_date_is_logged_not_swallowed(caplog):
    """HSD-M10 -- and it says so, naming the item (P2/P9).

    A row quietly sorted somewhere other than where its date says is exactly
    the silent drop the standards forbid.
    """
    item = ActionItem(who="Me", title="Mistyped", start_date="12/07/2026")
    item.id = "ITEM-42"
    with caplog.at_level("WARNING"):
        hierarchy_sort_key(item)
    assert "ITEM-42" in caplog.text
    assert "12/07/2026" in caplog.text
