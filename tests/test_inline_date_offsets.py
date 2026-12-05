"""The InlineDateDialog "days from today" offset ladder.

Purpose: the ladder is one shared constant, so every rung has to set a
         weekend-aware date and the whole row has to fit inside the dialog it
         is drawn in -- a rung past the right edge is simply unclickable.
Spec:    docs/spec_2026-12-05_editor_start_date_modal.md#esd-m1
Tests:   this file

The ladder was +1..+14 when it arrived; 21, 30, 60 and 90 joined on 2026-12-05
(ESD-M1.1), which is also when the row grew long enough for its width to be
worth asserting.
"""

from datetime import date

import pytest

import customtkinter as ctk

from src.getmoredone.app_settings import AppSettings
from src.getmoredone.date_utils import increment_date
from src.getmoredone.screens.inline_editors import (
    DATE_DIALOG_WIDTH_PX,
    InlineDateDialog,
    TODAY_OFFSET_BUTTONS,
)
from conftest import withdrawn_root


def _all_button_texts(widget):
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton):
            texts.append(child.cget("text"))
        texts.extend(_all_button_texts(child))
    return texts


def test_esdm11_the_ladder_is_the_thirteen_requested_offsets():
    """ESD-M1.1 -- the exact ladder, in order.

    An exact list rather than a membership check: a rung silently dropped is
    the failure this is here to catch, and ``in`` would not see it.
    """
    assert TODAY_OFFSET_BUTTONS == [1, 2, 3, 4, 5, 6, 7, 10, 14, 21, 30, 60, 90]


def test_esdm12_every_rung_sets_a_weekend_aware_date():
    """ESD-M1.2 -- a button per rung, and each lands on today + N.

    Every rung, not a sample: 21, 30, 60 and 90 are the new ones and they are
    the only rungs long enough to cross a month boundary, which is where a
    naive ``timedelta`` and the weekend-aware ``increment_date`` diverge most.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", None)
        dialog.update_idletasks()

        texts = _all_button_texts(dialog)
        settings = AppSettings.load()
        for days in TODAY_OFFSET_BUTTONS:
            assert f"+{days}" in texts, f"missing +{days} button"

            dialog.set_today(days)
            expected = increment_date(
                date.today(), days,
                settings.include_saturday, settings.include_sunday,
            ).isoformat()
            assert dialog.entry.get() == expected, f"+{days} set the wrong date"
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_esdm13_the_ladder_fits_inside_the_dialog():
    """ESD-M1.3 -- the offsets row is no wider than the window holding it.

    ``winfo_reqwidth`` is the width the geometry manager asks for, and it
    resolves on a withdrawn window -- unlike ``winfo_width``, which is 1. The
    row is packed with ``padx=10`` either side, so that is the budget it has to
    live inside.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", None)
        dialog.update_idletasks()

        needed = dialog.offsets_row.winfo_reqwidth()
        budget = DATE_DIALOG_WIDTH_PX - 20

        assert needed <= budget, (
            f"the ladder asks for {needed}px inside a {budget}px row: its "
            "last rungs are past the right edge of the window and cannot be "
            "clicked"
        )
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_esdm12_the_ladder_ignores_whatever_is_in_the_field():
    """ESD-M1.2 -- a rung is today-relative, not entry-relative.

    This is the distinction the ladder was introduced for: it replaced an
    adjust-based "+1" that stepped from the field's own value, so a stale date
    in the field stepped from the stale date.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2020-01-01")
        dialog.update_idletasks()

        assert "+1" in _all_button_texts(dialog)

        settings = AppSettings.load()
        dialog.set_today(1)
        expected = increment_date(
            date.today(), 1,
            settings.include_saturday, settings.include_sunday,
        ).isoformat()
        assert dialog.entry.get() == expected
        assert not dialog.entry.get().startswith("2020")
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()
