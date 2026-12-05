"""The Item Editor opens the shared Edit Start Date modal.

Purpose: ESD-M2 -- one date editor for Start, wherever Start is edited. Today,
         Upcoming and All Items open ``InlineDateDialog`` from a row's Start
         Date label; the editor had no modal at all.
Spec:    docs/spec_2026-12-05_editor_start_date_modal.md#esd-m2
Tests:   this file

The modal itself is not built here -- it is patched out, because a real one
would sit in ``wait_window`` until something closed it. What is under test is
the editor's half: the button, the seeding, and what it does with each of the
three results the modal can return.

Every window is built withdrawn and the editor's final map is skipped, so no
test here takes the ``mapped_windows`` fixture or the user's keyboard.
"""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

import customtkinter as ctk  # noqa: E402

from conftest import withdrawn_root  # noqa: E402
from src.getmoredone.models import ActionItem  # noqa: E402
from src.getmoredone.screens import item_editor as editor_module  # noqa: E402
from src.getmoredone.screens.item_editor import ItemEditorDialog  # noqa: E402

CALENDAR_GLYPH = "\U0001F4C5"


def _db(item=None):
    db = MagicMock()
    db.get_defaults.return_value = None
    db.get_all_contacts.return_value = []
    db.get_distinct_groups.return_value = []
    db.get_distinct_categories.return_value = []
    db.get_item_links.return_value = []
    db.get_action_item.return_value = item
    return db


@pytest.fixture(autouse=True)
def _editor_is_never_mapped(monkeypatch):
    """Build the editor without the deiconify its construction ends with.

    Same reason as ``tests/test_item_editor_text_panels.py``: the map itself
    activates the process on macOS. Nothing here reads a pixel.
    """
    monkeypatch.setattr(ItemEditorDialog, "_finalize_dialog_window",
                        lambda self: self.update_idletasks())


def _editor(item=None):
    """A real editor on a withdrawn root, with wait_window neutralised.

    ``wait_window`` is replaced on the instance because the modal is patched
    out for a plain object, and ``wait_window`` demands a real window.
    """
    root = withdrawn_root()
    db = _db(item)
    dialog = ItemEditorDialog(root, db, item_id=item.id if item else None,
                              vps_manager=MagicMock())
    dialog.update_idletasks()
    dialog.wait_window = lambda _dialog=None: None
    return dialog, db


def _start_row_buttons(dialog) -> list:
    """The button texts in the Start field's own row, in packing order."""
    return [child.cget("text")
            for child in dialog.start_date_entry.master.winfo_children()
            if isinstance(child, ctk.CTkButton)]


def _stub_modal(result, seen=None):
    """Stand in for InlineDateDialog, recording how it was constructed."""
    def _factory(parent, title, initial_date):
        if seen is not None:
            seen.append((title, initial_date))
        return SimpleNamespace(result=result)
    return _factory


def _set(entry, value):
    entry.delete(0, "end")
    if value:
        entry.insert(0, value)


# ------------------------------------------------------------- ESD-M2.1 ----


def test_esdm21_the_start_row_gains_a_button_and_loses_none():
    """ESD-M2.1 -- the new button is there and the old controls still are.

    The `-`, `+` and `T` buttons and the typable entry are existing
    user-visible controls, so they are a contract
    (docs/AGENT_UI_REGRESSION_POLICY.md). Asserted as the exact row, in order:
    a list that merely *contains* the glyph would pass while `T` had been
    replaced by it, which is the regression worth catching.
    """
    dialog, _db_mock = _editor()

    assert _start_row_buttons(dialog) == ["-", "+", "T", CALENDAR_GLYPH]
    assert dialog.start_date_entry.winfo_exists()
    assert dialog.start_date_entry.cget("state") == "normal", (
        "the Start field must still be typable")


def test_esdm21_the_due_row_is_left_alone():
    """ESD-M2.1 -- only Start was asked for, so Due must be untouched.

    Recorded as a test rather than as a note, because "we only changed Start"
    is exactly the claim that rots when the next batch copies the row.
    """
    dialog, _db_mock = _editor()

    due_buttons = [child.cget("text")
                   for child in dialog.due_date_entry.master.winfo_children()
                   if isinstance(child, ctk.CTkButton)]

    assert due_buttons == ["-", "+", "T"]


# ------------------------------------------------------------- ESD-M2.2 ----


def test_esdm22_the_button_opens_the_named_modal_seeded_from_the_field():
    """ESD-M2.2 -- the title is exact and the seed is the field's own text."""
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "2026-03-04")
    seen = []

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal("2026-03-04", seen)):
        dialog.btn_start_date_modal.invoke()

    assert seen == [("Edit Start Date", "2026-03-04")]


def test_esdm22_an_empty_field_seeds_the_modal_with_nothing():
    """ESD-M2.2 -- a blank field passes None, not "".

    ``InlineDateDialog`` takes ``Optional[str]`` and the list screens pass
    ``item.start_date``, which is None when unset. Passing "" instead would
    work by accident today and is not what the signature asks for.
    """
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "")
    seen = []

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal(None, seen)):
        dialog.btn_start_date_modal.invoke()

    assert seen == [("Edit Start Date", None)]


# ------------------------------------------------------------- ESD-M2.3 ----


def test_esdm23_a_saved_date_reaches_the_field_and_not_the_database():
    """ESD-M2.3 -- the modal writes to the entry; the editor's Save writes rows.

    This is the one real difference from the list screens, which call
    ``reschedule_item`` straight away because there is no Save behind them.
    Here a write would make the editor's Cancel a lie.
    """
    item = ActionItem(who="Me", title="A task", start_date="2026-03-01")
    item.id = "item-1"
    dialog, db = _editor(item)
    _set(dialog.start_date_entry, "2026-03-01")

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal("2026-06-15")):
        dialog.btn_start_date_modal.invoke()

    assert dialog.start_date_entry.get() == "2026-06-15"
    db.update_action_item.assert_not_called()
    db.reschedule_item.assert_not_called()


# ------------------------------------------------------------- ESD-M2.4 ----


def test_esdm24_cancel_changes_nothing():
    """ESD-M2.4 -- "__cancel__" leaves Start and Due exactly as they were."""
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "2026-03-04")
    _set(dialog.due_date_entry, "2026-03-09")

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal("__cancel__")):
        dialog.btn_start_date_modal.invoke()

    assert dialog.start_date_entry.get() == "2026-03-04"
    assert dialog.due_date_entry.get() == "2026-03-09"


# ------------------------------------------------------------- ESD-M2.5 ----


def test_esdm25_clear_empties_the_field():
    """ESD-M2.5 -- None is Clear, and is not Cancel.

    The modal returns None for a cleared date and the string "__cancel__" for
    a cancelled one. Collapsing the two -- a falsiness check -- would make
    Clear unreachable from the editor.
    """
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "2026-03-04")

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal(None)):
        dialog.btn_start_date_modal.invoke()

    assert dialog.start_date_entry.get() == ""


# ------------------------------------------------------------- ESD-M2.6 ----


def test_esdm26_the_due_date_rule_runs_after_the_modal():
    """ESD-M2.6 -- a Due earlier than the new Start is pulled up to it.

    The same ``validate_and_adjust_due_date`` that ``<FocusOut>`` and
    ``set_date`` already run. Asserted through the button, not by calling the
    rule, so the wiring is what is under test.
    """
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "2026-03-04")
    _set(dialog.due_date_entry, "2026-03-05")

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal("2026-06-15")):
        dialog.btn_start_date_modal.invoke()

    assert dialog.start_date_entry.get() == "2026-06-15"
    assert dialog.due_date_entry.get() == "2026-06-15"


def test_esdm26_a_blank_due_takes_the_new_start():
    """ESD-M2.6 -- the rule's other branch: a blank Due is filled in."""
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "")
    _set(dialog.due_date_entry, "")

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal("2026-06-15")):
        dialog.btn_start_date_modal.invoke()

    assert dialog.due_date_entry.get() == "2026-06-15"


def test_esdm26_a_later_due_is_left_where_it_is():
    """ESD-M2.6 -- the rule must not drag a valid Due back to Start."""
    dialog, _db_mock = _editor()
    _set(dialog.start_date_entry, "2026-03-04")
    _set(dialog.due_date_entry, "2026-12-31")

    with patch.object(editor_module, "InlineDateDialog",
                      _stub_modal("2026-06-15")):
        dialog.btn_start_date_modal.invoke()

    assert dialog.due_date_entry.get() == "2026-12-31"
