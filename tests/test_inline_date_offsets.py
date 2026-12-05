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


def test_esdf1_dismissing_the_dialog_is_a_cancel_not_a_clear():
    """ESD-F1 -- the title-bar close button must not wipe the date.

    Found by the cold sweep on this batch. ``result`` defaulted to None, which
    every consumer reads as Clear, and nothing registered a close protocol --
    so dismissing the dialog cleared the date, and on a list screen wrote NULL
    to the row with no undo.

    The default is what does the work: an unanswered dialog has to carry the
    sentinel, whatever tears it down.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.update_idletasks()

        assert dialog.result == "__cancel__", (
            "an unanswered date dialog reports None, and its consumers read "
            "None as Clear -- so dismissing it clears the date"
        )
    finally:
        if dialog is not None and dialog.winfo_exists():
            dialog.destroy()
        root.destroy()


def test_esdf1_the_window_close_button_runs_cancel(monkeypatch):
    """ESD-F1 -- the WM_DELETE_WINDOW handler is this dialog's own cancel.

    Without this registration the protocol is not unhandled: ``tkinter``
    itself binds it to the widget's own ``destroy`` in ``Toplevel.__init__``
    (tkinter/__init__.py:2701 -- measured, the query reads ``<id>destroy`` on
    a plain Toplevel and on a CTkToplevel alike). That tears the window down
    without passing through ``cancel``, which is harmless only while the
    default in ``result`` is right -- so asserting the *handler* is what keeps
    the two halves of the fix independent: the dialog stops reporting a stale
    answer even if someone later changes the default back.

    ``cancel`` is patched on the class, not the instance, because the protocol
    is registered with a bound method at construction and an instance
    attribute set afterwards would not be the thing Tk calls. Asserting
    truthiness of ``protocol(...)`` instead would be vacuous -- it is truthy
    without the fix.
    """
    ran = []
    monkeypatch.setattr(InlineDateDialog, "cancel", lambda self: ran.append(True))

    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.update_idletasks()

        # Exactly what the window manager does when the close button is hit.
        dialog.tk.call("eval", dialog.protocol("WM_DELETE_WINDOW"))

        assert ran == [True], (
            "the close button bypassed cancel: Tk's default destroy ran instead"
        )
    finally:
        if dialog is not None and dialog.winfo_exists():
            dialog.destroy()
        root.destroy()


def test_esdf1_the_close_button_leaves_the_sentinel_behind_it():
    """ESD-F1 -- the whole close path at once, with ``cancel`` unpatched.

    The two tests above take the path apart, and neither of them runs
    ``cancel``'s body: one reads the constructor default, the other replaces
    ``cancel`` to watch the protocol reach it. So the assignment inside
    ``cancel`` -- the line that decides what a dismissed dialog reports -- was
    covered by nothing.

    Measured, not argued: mutating it to ``self.result = ""`` left all eight
    tests in this file green, while ``"" != "__cancel__"`` falls straight
    through every consumer's guard (``today.py::edit_start_date_inline`` and
    its two siblings) and writes the empty string into ``start_date``. The
    second cold pass on this batch found that gap; this test closes it.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.update_idletasks()

        # Exactly what the window manager does when the close button is hit.
        dialog.tk.call("eval", dialog.protocol("WM_DELETE_WINDOW"))

        assert dialog.result == "__cancel__", (
            f"a dismissed dialog reported {dialog.result!r}: anything but the "
            "sentinel is read by its consumers as a date to write"
        )
        assert not dialog.winfo_exists(), "the close button left the window up"
    finally:
        if dialog is not None and dialog.winfo_exists():
            dialog.destroy()
        root.destroy()


def test_esdf1_clear_then_save_still_clears():
    """ESD-F1 -- making the sentinel the default must not break real Clear.

    Clear empties the entry and Save is what commits it as None. If the
    default sentinel had been left in place by that path, Clear would have
    become unreachable -- the opposite failure, and just as quiet.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.update_idletasks()

        dialog.clear()
        dialog.save()

        assert dialog.result is None
    finally:
        if dialog is not None and dialog.winfo_exists():
            dialog.destroy()
        root.destroy()


def test_esdf1_saving_a_date_still_reports_it():
    """ESD-F1 -- and the ordinary path is untouched."""
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", None)
        dialog.update_idletasks()

        dialog._set_entry_value("2026-06-15")
        dialog.save()

        assert dialog.result == "2026-06-15"
    finally:
        if dialog is not None and dialog.winfo_exists():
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
        # No second assertion on the same value: pinning the date exactly
        # already proves the stale 2020 in the field was ignored, and a
        # ``startswith`` check after it could not fail on its own.
        assert dialog.entry.get() == expected
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()
