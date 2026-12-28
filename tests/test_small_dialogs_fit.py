"""A small dialog is at least as tall as what it holds.

The Delete box was fixed at 400x150 and its contents needed 163, so its
buttons were cut off (reported 2026-12-28). Its siblings are measured too.
"""

import re
from unittest.mock import MagicMock

import customtkinter as ctk
import pytest

from conftest import withdrawn_root
from src.getmoredone.screens import (
    annual_vision_segments,
    item_editor,
    settings,
    settings_vsp_segments,
    vps_planning,
)
from src.getmoredone.app_settings import AppSettings
from src.getmoredone.screens.item_editor_confirm_dialogs import (
    DeleteChildrenWarningDialog,
    DeleteConfirmDialog,
)
from src.getmoredone.screens.plan_settings_dialog import PlanSettingsDialog

LONG_TITLE = "Prepare the quarterly summary and send it to the review list " * 4


def _call(module, method, *args, **attrs):
    """Open a dialog that a screen builds inside one of its methods."""
    def open_dialog(root):
        cls = next(value for value in vars(module).values()
                   if isinstance(value, type) and method in vars(value))
        host = ctk.CTkFrame(root)
        for name, value in attrs.items():
            setattr(host, name, value)
        vars(cls)[method](host, *args)
        return next(child for child in host.winfo_children()
                    if isinstance(child, ctk.CTkToplevel))
    return open_dialog


def _segments(count):
    return [{"name": f"Segment {n}", "color_hex": "#336699", "id": str(n)}
            for n in range(count)]


def _factors():
    return MagicMock(**{"get_distinct_groups.return_value": ["a", "b"]})


def _delete_segment(kinds):
    app = MagicMock()
    app.vps_manager.get_segment_dependents.return_value = {
        f"Kind {n}": n + 1 for n in range(kinds)}
    return _call(settings_vsp_segments, "delete_segment",
                 {"id": "s", "name": "Health"}, app=app, _status_label=MagicMock())


DIALOGS = {
    "delete, short title": lambda root: DeleteConfirmDialog(root, "Call Ann"),
    "delete, long title": lambda root: DeleteConfirmDialog(root, LONG_TITLE),
    "item has children": lambda root: DeleteChildrenWarningDialog(root, 3),
    "cannot delete": _call(
        item_editor, "delete_item", item_id="x",
        db_manager=MagicMock(**{"get_children.return_value": [1, 2]})),
    "segment picker, 2": _call(
        vps_planning, "show_segment_selector_dialog", _segments(2)),
    "segment picker, 7": _call(
        vps_planning, "show_segment_selector_dialog", _segments(7)),
    "rename group": _call(
        settings, "edit_factor_value", "a", "group", db_manager=_factors()),
    "delete group": _call(
        settings, "delete_factor_value", "a", "group", db_manager=_factors()),
    "delete segment, 1 kind": _delete_segment(1),
    "delete segment, 10 kinds": _delete_segment(10),
    "edit plan element": _call(
        annual_vision_segments, "edit_annual_item",
        {"vision_element_id": "v"},
        vps_manager=MagicMock(), set_status=MagicMock()),
    "day settings": lambda root: PlanSettingsDialog(root, AppSettings()),
}


@pytest.mark.parametrize("name", DIALOGS)
def test_the_dialog_is_not_smaller_than_its_contents(name, monkeypatch):
    sizes = []
    real_geometry = ctk.CTkToplevel.geometry

    def geometry(self, value=None):
        size = re.match(r"(\d+)x(\d+)", value or "")
        if size:
            sizes.append(tuple(map(int, size.groups())))
        return real_geometry(self, value)

    monkeypatch.setattr(ctk.CTkToplevel, "geometry", geometry)
    root = withdrawn_root()
    try:
        dialog = DIALOGS[name](root)
        dialog.update_idletasks()
        scale = dialog._get_window_scaling()
        needs = (dialog.winfo_reqwidth() / scale, dialog.winfo_reqheight() / scale)
        assert needs[1] > 100, "the dialog was not built"
        # No size at all is the good case: Tk then fits the window to them.
        short = [size for size in sizes
                 if size[0] < needs[0] or size[1] < needs[1]]
        assert short == [], f"needs {needs[0]:.0f}x{needs[1]:.0f}"
    finally:
        root.destroy()
