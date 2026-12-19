"""The Item Editor shows the put-off count.

Purpose: POC-M3 -- a read-only Put off row at the foot of the Action Plan
         block, and no other row of that block moved or lost.
Spec:    docs/spec_2026-12-18_put_off_count.md
Tests:   this file

Built the way ``tests/test_editor_start_date_modal.py`` builds the editor: on
a withdrawn root, with the final map skipped, so nothing takes the keyboard.
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

import customtkinter as ctk  # noqa: E402

from src.getmoredone.models import ActionItem  # noqa: E402
from src.getmoredone.screens.item_editor import put_off_text  # noqa: E402
from tests.test_editor_start_date_modal import (  # noqa: E402,F401
    _editor,
    _editor_is_never_mapped,
)

PLAN_ROWS = {1: "Project:", 2: "Wk Tactic:", 3: "Orig. Week:", 4: "Depth:",
             5: "Work Block:", 6: "Put off:"}


def _moved_item():
    return ActionItem(who="me", title="Task", start_date="2026-12-31",
                      due_date="2026-12-31", put_off_count=3,
                      first_start_date="2026-12-17")


def _column_zero_labels(frame):
    found = {}
    for child in frame.winfo_children():
        info = child.grid_info()
        if isinstance(child, ctk.CTkLabel) and info and int(info["column"]) == 0:
            found[int(info["row"])] = child.cget("text")
    return found


def test_pocm31_the_plan_panel_gains_a_row_and_loses_none():
    dialog, _ = _editor(_moved_item())
    try:
        frame = dialog.put_off_label.master
        labels = _column_zero_labels(frame)
        assert {row: labels.get(row) for row in PLAN_ROWS} == PLAN_ROWS
        assert max(labels) == 6, "Put off must be the last row"
        assert int(dialog.put_off_label.grid_info()["row"]) == 6
    finally:
        dialog.destroy()


@pytest.mark.parametrize("times, days, text", [
    (3, 14, "3 times, 14 days"),
    (1, 1, "1 time, 1 day"),
    (2, -2, "2 times, -2 days"),
    (1, 0, "1 time, 0 days"),
    (0, 0, "Never"),
])
def test_pocm32_the_row_wording(times, days, text):
    assert put_off_text(times, days) == text


def test_pocm32_the_editor_shows_the_items_count():
    dialog, _ = _editor(_moved_item())
    try:
        assert dialog.put_off_label.cget("text") == "3 times, 14 days"
    finally:
        dialog.destroy()


def test_pocm32_a_new_item_reads_never():
    dialog, _ = _editor(None)
    try:
        assert dialog.put_off_label.cget("text") == "Never"
    finally:
        dialog.destroy()


def test_pocm33_the_row_is_read_only():
    dialog, _ = _editor(_moved_item())
    try:
        frame = dialog.put_off_label.master
        assert isinstance(dialog.put_off_label, ctk.CTkLabel)
        on_row = [child for child in frame.winfo_children()
                  if child.grid_info() and int(child.grid_info()["row"]) == 6]
        assert not [child for child in on_row if isinstance(child, ctk.CTkEntry)]
    finally:
        dialog.destroy()


def test_pocm32_save_refreshes_the_row(tmp_path):
    """A Start Date changed in the editor and saved shows at once, on the
    editor's real save path against a real database."""
    from conftest import withdrawn_root
    from src.getmoredone.screens.item_editor import ItemEditorDialog
    from tests.weekly_tactic_fixtures import make_vps

    vps = make_vps(tmp_path)
    try:
        manager = vps.db_manager
        item = ActionItem(who="Self", title="Task", start_date="2026-12-17",
                          due_date="2026-12-17")
        manager.create_action_item(item, apply_defaults=False)
        dialog = ItemEditorDialog(withdrawn_root(), manager, vps_manager=vps,
                                  item_id=item.id)
        try:
            assert dialog.put_off_label.cget("text") == "Never"
            dialog.start_date_entry.delete(0, "end")
            dialog.start_date_entry.insert(0, "2026-12-21")
            dialog.due_date_entry.delete(0, "end")
            dialog.due_date_entry.insert(0, "2026-12-21")

            assert dialog.save_item() is True, dialog.error_label.cget("text")
            assert manager.get_action_item(item.id).put_off_count == 1
            assert dialog.put_off_label.cget("text") == "1 time, 4 days"
        finally:
            dialog.destroy()
    finally:
        vps.close()
