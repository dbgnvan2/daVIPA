"""The Item Editor's Set Parent dialog: it renders, and its search box filters.

Purpose: SPD -- ``SetParentDialog`` never set ``self.palette``, so the
         ``refresh`` its constructor ends with raised ``AttributeError`` after
         ``create_ui`` had already drawn the header and Cancel. The dialog
         stood on screen with an empty list and no visible error. Plus the
         search box the fixed list needs to be usable.
Spec:    docs/spec_2026-12-05_set_parent_dialog_empty.md
Tests:   this file

Every ``DatabaseManager`` here is built on ``tmp_path``, so no test touches the
user's real application database. The windows are built withdrawn through
``conftest.withdrawn_root``, so none takes the ``mapped_windows`` fixture and
the count asserted by ``tests/test_ci_contract.py`` does not move.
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
from src.getmoredone.models import ActionItem  # noqa: E402
from src.getmoredone.screens.item_editor_dialogs import (  # noqa: E402
    SetParentDialog,
    matches_parent_search,
)

NO_PARENT_ROW = "[No Parent - Make this a root item]"


# --------------------------------------------------------------- helpers ----


def _db(tmp_path) -> DatabaseManager:
    return DatabaseManager(str(tmp_path / "set_parent.db"))


def _item(db: DatabaseManager, title: str, who: str = "Me") -> ActionItem:
    """Create an item and return it as stored.

    ``apply_defaults=False`` so the title and who are exactly what the search
    assertions below type.
    """
    item = ActionItem(who=who, title=title)
    item_id = db.create_action_item(item, apply_defaults=False)
    return db.get_action_item(item_id)


def _labels(widget) -> list:
    """Every label text drawn anywhere under ``widget``."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkLabel):
            found.append(child.cget("text"))
        found.extend(_labels(child))
    return found


def _select_buttons(widget) -> list:
    """Every "Select" button anywhere under ``widget``."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton) and child.cget("text") == "Select":
            found.append(child)
        found.extend(_select_buttons(child))
    return found


def _row_titles(dialog) -> list:
    """The candidate rows' ``info_text``, in render order.

    A candidate row is identified by its Select button -- the header row, the
    No Parent row (whose button says "Clear Parent") and the empty-state label
    have none -- and its ``info_text`` is the first label in that same frame.
    Reading it that way rather than by excluding known furniture keeps the
    Priority, Due Date and Status cells out of the count.
    """
    titles = []
    for button in _select_buttons(dialog.scroll_frame):
        titles.append(_labels(button.master)[0])
    return titles


# ----------------------------------------------------------- SPD-M2 pure ----


@pytest.mark.parametrize("query, expected", [
    ("", True),
    ("   ", True),
    ("quarterly", True),
    ("QUARTERLY", True),
    ("arter", True),
    ("dave", True),
    ("DAVE", True),
    ("nothing like it", False),
])
def test_spdm2_the_search_rule_is_substring_over_title_and_who(query, expected):
    """SPD-M2 -- case-insensitive substring over ``title`` and ``who``.

    Pure, so the rule is pinned without a window. A blank or whitespace-only
    query matches everything, which is what makes the unfiltered list the same
    code path as a filtered one.
    """
    item = ActionItem(who="Dave", title="Quarterly review")

    assert matches_parent_search(item, query) is expected


def test_spdm2_a_blank_who_does_not_break_the_match():
    """SPD-M2 -- ``who`` is Optional on the model, so None must not raise."""
    item = ActionItem(who=None, title="Quarterly review")

    assert matches_parent_search(item, "quarterly") is True
    assert matches_parent_search(item, "dave") is False


# ------------------------------------------------------- SPD-M1 the crash ----


def test_spdm1_the_dialog_constructs_and_renders_its_rows(tmp_path):
    """SPD-M1 -- construction raises nothing and the list is drawn.

    This is the reported bug: ``refresh`` reads
    ``self.palette["surface_subtle"]`` before it draws anything, and the
    attribute did not exist. Constructing the real dialog is the only check
    that catches it -- a stub that supplies ``palette`` cannot.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        candidate = _item(db, "A possible parent")

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        texts = _labels(dialog.scroll_frame)
        assert NO_PARENT_ROW in texts
        assert any(candidate.title in text for text in texts)
        assert "No available parent items found" not in texts
    finally:
        root.destroy()
        db.db.close()


def test_spdm1_the_select_button_passes_its_own_items_id(tmp_path):
    """SPD-M1 -- each row's Select button carries that row's id.

    The command is a lambda closing over ``item.id`` and resolving
    ``self.select_parent`` when it fires, so the recorder is installed on the
    instance and the button invoked. Asserted with ``==``: the id is a string
    the dialog re-reads, not an object identity.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        candidate = _item(db, "A possible parent")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        fired = []
        dialog.select_parent = lambda parent_id: fired.append(parent_id)

        buttons = _select_buttons(dialog.scroll_frame)
        assert len(buttons) == 1
        buttons[0].invoke()

        assert fired == [candidate.id]
    finally:
        root.destroy()
        db.db.close()


def test_spdm1_select_parent_writes_the_parent_to_the_row(tmp_path):
    """SPD-M1 -- the chosen parent persists, so reopening shows it.

    Driven unbound against a stub, because the bound method tears the editor
    behind the dialog down and builds a fresh ``ItemEditorDialog``. What is
    asserted is the database row, re-read (P6 -- a status is only believed
    after the artifact it claims is checked).
    """
    db = _db(tmp_path)
    try:
        subject = _item(db, "The item being edited")
        candidate = _item(db, "A possible parent")
        stub = SimpleNamespace(
            db_manager=db,
            current_item_id=subject.id,
            destroy=lambda: None,
            _reopen_parent_editor=lambda: None,
        )

        SetParentDialog.select_parent(stub, candidate.id)

        assert db.get_action_item(subject.id).parent_id == candidate.id
    finally:
        db.db.close()


# ---------------------------------------------------- SPD-M2 / M3 the box ----


def test_spdm2_typing_narrows_the_list_and_clearing_restores_it(tmp_path):
    """SPD-M2 -- the StringVar trace refreshes the list on every keystroke.

    Writing to ``search_var`` is what a keystroke does; nothing here calls
    ``refresh`` by hand, so the trace itself is under test.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        wanted = _item(db, "Quarterly review", who="Dave")
        other = _item(db, "Fix the roof", who="Sam")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        assert len(_row_titles(dialog)) == 2

        dialog.search_var.set("quarter")

        narrowed = _row_titles(dialog)
        assert len(narrowed) == 1
        assert wanted.title in narrowed[0]
        assert NO_PARENT_ROW in _labels(dialog.scroll_frame)

        dialog.search_var.set("")

        restored = _row_titles(dialog)
        assert len(restored) == 2
        assert any(other.title in text for text in restored)
    finally:
        root.destroy()
        db.db.close()


def test_spdm2_the_search_matches_the_who_field_too(tmp_path):
    """SPD-M2 -- ``who`` is the row's other rendered field, so it is searched."""
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        wanted = _item(db, "Quarterly review", who="Priya")
        _item(db, "Fix the roof", who="Sam")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        dialog.search_var.set("priya")

        narrowed = _row_titles(dialog)
        assert len(narrowed) == 1
        assert wanted.title in narrowed[0]
    finally:
        root.destroy()
        db.db.close()


def test_spdm3_a_search_with_no_match_says_so_and_keeps_no_parent(tmp_path):
    """SPD-M3 -- "no match" is a different message from "no items".

    And the No Parent row survives it: clearing the parent is an action, not a
    record anyone searches for, so a search must never hide it.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        _item(db, "Quarterly review")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        dialog.search_var.set("zzz nothing")

        texts = _labels(dialog.scroll_frame)
        assert "No items match 'zzz nothing'" in texts
        assert "No available parent items found" not in texts
        assert NO_PARENT_ROW in texts
        assert _select_buttons(dialog.scroll_frame) == []
    finally:
        root.destroy()
        db.db.close()


def test_spdm3_an_empty_database_still_says_there_are_no_items(tmp_path):
    """SPD-M3 -- the other empty state, with nothing typed, is unchanged."""
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The only item there is")

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        texts = _labels(dialog.scroll_frame)
        assert "No available parent items found" in texts
        assert NO_PARENT_ROW in texts
    finally:
        root.destroy()
        db.db.close()
