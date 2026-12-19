"""The Dates tab's priority slider, calendar line and Done line (2026-12-19).

Purpose: the slider's four stops set Importance and Urgency together; a factor
         changed on the Priority tab moves the slider; the Manage Calendar
         Event button and the meeting time share a line; Done shows only on a
         completed item.
Tests:   this file

Built the way ``tests/test_put_off_count_editor.py`` builds the editor: on a
withdrawn root, with the final map skipped, so nothing takes the keyboard.
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

import customtkinter as ctk  # noqa: E402

from src.getmoredone.models import ActionItem, Status  # noqa: E402
from tests.test_editor_start_date_modal import (  # noqa: E402,F401
    _editor,
    _editor_is_never_mapped,
)


def _item(**kwargs):
    return ActionItem(who="me", title="Task", start_date="2026-12-31",
                      due_date="2026-12-31", **kwargs)


@pytest.mark.parametrize("stop, word, number", [
    (0, "Low", 1), (1, "Medium", 5), (2, "High", 10), (3, "Critical", 20),
])
def test_each_stop_sets_importance_and_urgency(stop, word, number):
    dialog, _ = _editor(_item(size=4, value=8))
    try:
        dialog._on_priority_slider(stop)
        assert dialog.importance_var.get() == f"{word} ({number})"
        assert dialog.urgency_var.get() == f"{word} ({number})"
        # Effort and Value are the user's, untouched.
        assert dialog.extract_factor_value(dialog.size_var.get()) == 4
        assert dialog.extract_factor_value(dialog.value_var.get()) == 8
        assert dialog.dates_priority_label.cget("text") == (
            f"Score: {dialog.priority_label.cget('text')}")
    finally:
        dialog.destroy()


def test_the_slider_follows_the_higher_factor():
    dialog, _ = _editor(_item(importance=5, urgency=10))
    try:
        assert dialog.priority_slider.get() == 2  # High, from urgency
        dialog.importance_var.set("Critical (20)")
        dialog.update_priority_display()
        assert dialog.priority_slider.get() == 3
    finally:
        dialog.destroy()


def test_an_unset_item_rests_left_with_no_word_chosen():
    dialog, _ = _editor(_item())
    try:
        assert dialog.priority_slider.get() == 0
        assert dialog.importance_var.get() == ""
    finally:
        dialog.destroy()


def test_the_calendar_button_and_meeting_time_share_a_line():
    dialog, _ = _editor(_item())
    try:
        line = dialog.btn_manage_calendar.master
        assert dialog.meeting_time_label.master is line
        texts = [child.cget("text") for child in line.winfo_children()]
        assert texts == ["📅 Manage Calendar Event", "Meeting:", "Not scheduled"]
    finally:
        dialog.destroy()


def test_done_is_hidden_on_an_open_item():
    dialog, _ = _editor(_item())
    try:
        assert not dialog.completed_at_label.grid_info()
        assert not dialog.completed_at_caption.grid_info()
    finally:
        dialog.destroy()


def test_done_shows_on_a_completed_item():
    dialog, _ = _editor(_item(status=Status.COMPLETED,
                              completed_at="2026-12-18T10:00:00"))
    try:
        assert dialog.completed_at_label.grid_info()
        assert dialog.completed_at_caption.grid_info()
        assert dialog.completed_at_label.cget("text") == "2026-12-18 10:00:00"
    finally:
        dialog.destroy()
