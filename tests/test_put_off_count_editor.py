"""The Item Editor shows the put-off count.

Purpose: POC-M3 -- a read-only Put off line on the Dates tab under Orig Due
         (2026-12-19), and the Action Plan block's cells where the user put them.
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
from src.getmoredone.color_contrast import pick_text_color  # noqa: E402
from src.getmoredone.screens.item_editor import (  # noqa: E402
    put_off_level,
    put_off_text,
)
from src.getmoredone.theme import status_text_color  # noqa: E402
from tests.test_editor_start_date_modal import (  # noqa: E402,F401
    _editor,
    _editor_is_never_mapped,
)

# (row, column) of each label in the Action Plan block.
PLAN_LABELS = {(0, 0): "Depth:", (0, 2): "Work Block:",
               (1, 0): "Project:", (2, 0): "Wk Tactic:"}


def _moved_item():
    return ActionItem(who="me", title="Task", start_date="2026-12-31",
                      due_date="2026-12-31", put_off_count=3,
                      first_start_date="2026-12-17")


def _cell(widget):
    info = widget.grid_info()
    return int(info["row"]), int(info["column"])


def _field_labels(frame):
    return {_cell(child): child.cget("text") for child in frame.winfo_children()
            if isinstance(child, ctk.CTkLabel) and child.grid_info()
            and _cell(child)[1] in (0, 2)}


def test_pocm31_the_plan_panel_layout():
    dialog, _ = _editor(_moved_item())
    try:
        assert _field_labels(dialog.action_plan_frame) == PLAN_LABELS
        # Each value sits just right of its label.
        assert _cell(dialog.plan_depth_combo) == (0, 1)
        assert _cell(dialog.plan_work_block_combo) == (0, 3)
        assert _cell(dialog.project_label) == (1, 1)
        assert _cell(dialog.weekly_tactic_label) == (2, 1)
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
        assert isinstance(dialog.put_off_label, ctk.CTkLabel)
        row, column = _cell(dialog.put_off_label)
        in_row = [child for child in dialog.tab_dates.winfo_children()
                  if child.grid_info() and _cell(child)[0] == row]
        assert not [child for child in in_row if isinstance(child, ctk.CTkEntry)]
    finally:
        dialog.destroy()


def test_put_off_sits_under_orig_week_on_the_dates_tab():
    dialog, _ = _editor(_moved_item())
    try:
        assert dialog.put_off_label.master is dialog.tab_dates
        put_off_row, column = _cell(dialog.put_off_label)
        assert column == 1
        assert put_off_row == _cell(dialog.orig_week_label)[0] + 1
        caption = [child for child in dialog.tab_dates.winfo_children()
                   if isinstance(child, ctk.CTkLabel) and child.grid_info()
                   and _cell(child) == (put_off_row, 0)]
        assert [c.cget("text") for c in caption] == ["Put off:"]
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


def test_orig_week_is_a_read_only_dates_line():
    """Orig. Week sits between Orig Due and Put off, as a label showing the
    stamp; nothing in the editor can type into it (2026-12-19)."""
    item = _moved_item()
    item.weekly_tactic_start_date = "2026-12-14"
    dialog, _ = _editor(item)
    try:
        assert isinstance(dialog.orig_week_label, ctk.CTkLabel)
        assert dialog.orig_week_label.master is dialog.tab_dates
        assert dialog.orig_week_label.cget("text") == "2026-12-14"
        row = _cell(dialog.orig_week_label)[0]
        assert row == _cell(dialog.original_due_date_label)[0] + 1
        assert not hasattr(dialog, "weekly_tactic_start_entry")
    finally:
        dialog.destroy()


# ------------------------------------------ POC-M3.4 — shading by count


@pytest.mark.parametrize("times, level", [
    (0, None), (2, None), (3, "warning"), (4, "warning"), (5, "danger"), (9, "danger"),
])
def test_pocm34_the_level_for_each_count(times, level):
    assert put_off_level(times) == level


def _shade(dialog):
    label = dialog.put_off_label
    return label.cget("fg_color"), label.cget("text_color"), label.cget("text")


@pytest.mark.parametrize("times, level", [(2, None), (3, "warning"), (5, "danger")])
def test_pocm34_the_line_is_shaded_by_level(times, level):
    item = _moved_item()
    item.put_off_count = times
    dialog, _ = _editor(item)
    try:
        dialog.app_settings.put_off_warning_times = 3
        dialog.app_settings.put_off_danger_times = 5
        dialog._refresh_put_off_display(item)
        fill, text_color, text = _shade(dialog)
        assert text == put_off_text(times, item.put_off_days)
        if level is None:
            assert fill == "transparent"
        else:
            assert fill == status_text_color(level)
            assert text_color == pick_text_color(fill)
    finally:
        dialog.destroy()


def test_pocm34_the_limits_come_from_settings():
    item = _moved_item()
    item.put_off_count = 2
    dialog, _ = _editor(item)
    try:
        dialog.app_settings.put_off_warning_times = 2
        dialog.app_settings.put_off_danger_times = 4
        dialog._refresh_put_off_display(item)
        assert _shade(dialog)[0] == status_text_color("warning")
    finally:
        dialog.destroy()


def test_pocm34_a_count_that_falls_clears_the_shade():
    """Reloading the same editor for a lower count must not keep the fill."""
    item = _moved_item()
    item.put_off_count = 5
    dialog, _ = _editor(item)
    try:
        dialog.app_settings.put_off_warning_times = 3
        dialog.app_settings.put_off_danger_times = 5
        dialog._refresh_put_off_display(item)
        item.put_off_count = 1
        dialog._refresh_put_off_display(item)
        assert _shade(dialog)[0] == "transparent"
    finally:
        dialog.destroy()


# ------------------------------------------ POC-M3.6 — chosen colours


@pytest.mark.parametrize("times, level", [(3, "warning"), (5, "danger")])
def test_pocm36_a_chosen_colour_is_the_fill(times, level):
    item = _moved_item()
    item.put_off_count = times
    dialog, _ = _editor(item)
    try:
        dialog.app_settings.put_off_warning_times = 3
        dialog.app_settings.put_off_danger_times = 5
        setattr(dialog.app_settings, f"put_off_{level}_color", "#123456")
        dialog._refresh_put_off_display(item)
        fill, text_color, _ = _shade(dialog)
        assert fill == "#123456"
        assert text_color == pick_text_color("#123456")
    finally:
        dialog.destroy()


def test_pocm36_a_blank_or_bad_colour_falls_back_to_the_theme():
    item = _moved_item()
    item.put_off_count = 3
    dialog, _ = _editor(item)
    try:
        dialog.app_settings.put_off_warning_times = 3
        dialog.app_settings.put_off_danger_times = 5
        for value in ("", "not-a-colour"):
            dialog.app_settings.put_off_warning_color = value
            dialog._refresh_put_off_display(item)
            assert _shade(dialog)[0] == status_text_color("warning")
    finally:
        dialog.destroy()
