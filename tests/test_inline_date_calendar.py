"""A calendar on the Edit Start Date modal, and the popup it was extracted to.

Purpose: every way the modal reached a date was relative to today or typed by
         hand, so a specific date meant counting days or trusting arithmetic.
         The month grid already existed inside ``DatePickerButton``; this batch
         lifted it out so both surfaces draw the same calendar.
Spec:    docs/spec_2026-12-07_inline_date_calendar.md
Tests:   this file, plus ``tests/test_date_picker.py`` unmodified -- that suite
         is the extraction's real guard, because it was written against the
         grid while the grid still lived in the button.

Imports use the ``src.getmoredone`` spelling, which is the spelling the rest of
this suite's fixtures use. Both spellings import, and they produce two module
objects with two different class objects -- so a patch applied through one does
not reach an instance built through the other.
"""

from datetime import date, datetime
from types import SimpleNamespace

import customtkinter as ctk

import pytest

from src.getmoredone.screens.inline_editors import (
    DATE_DIALOG_WIDTH_PX,
    InlineDateDialog,
)
from src.getmoredone.widgets.date_picker import (
    DatePickerButton,
    MonthCalendarPopup,
)
from conftest import withdrawn_root


# IDC-M2.1 -- the exact public surface of the button after the extraction.
# An exact set, not a membership sweep: the failure this guards is a method
# that stopped being reachable because it moved, and ``in`` would not see a
# name that quietly appeared either.
EXPECTED_PICKER_INTERFACE = {
    "get_date", "set_date",
    "open_calendar", "close_calendar",
    "visible_month", "header_labels",
    "show_previous_month", "show_next_month",
    "select_day", "select_today",
}


def _buttons(widget):
    """Every CTkButton under ``widget``, depth first."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton):
            found.append(child)
        found.extend(_buttons(child))
    return found


def _button_texts(widget):
    return [button.cget("text") for button in _buttons(widget)]


# ----------------------------------------------------------------------
# IDC-M1 -- the popup itself
# ----------------------------------------------------------------------


def test_idcm11_picking_a_day_reports_it_as_an_iso_date():
    """IDC-M1.1 -- the one thing every caller depends on.

    The callback is the whole interface: a caller that fills a field and one
    that saves differ only in what they pass here (decision D3).
    """
    root = withdrawn_root(geometry=None)
    picked = []
    try:
        popup = MonthCalendarPopup(root, initial_date="2026-05-10",
                                   on_pick=picked.append)
        popup.select_day(15)

        assert picked == ["2026-05-15"]
        assert not popup.winfo_exists(), "the popup stayed open after a pick"
    finally:
        root.destroy()


def test_idcm11_today_is_a_pick_like_any_other():
    """IDC-M1.1 -- the Today button goes through the same callback."""
    root = withdrawn_root(geometry=None)
    picked = []
    try:
        popup = MonthCalendarPopup(root, initial_date="2020-01-01",
                                   on_pick=picked.append)
        popup.select_today()

        assert picked == [date.today().isoformat()]
    finally:
        root.destroy()


def test_idcm12_month_navigation_crosses_a_year_in_both_directions():
    """IDC-M1.2 -- stepping the view does not choose anything.

    The year boundary is the arithmetic worth asserting: December to January
    and January back to December are the two places a naive ``month +/- 1``
    produces month 13 or month 0.
    """
    root = withdrawn_root(geometry=None)
    picked = []
    try:
        popup = MonthCalendarPopup(root, initial_date="2026-12-10",
                                   on_pick=picked.append)
        assert popup.visible_month() == (2026, 12)

        popup.show_next_month()
        assert popup.visible_month() == (2027, 1)

        popup.show_previous_month()
        popup.show_previous_month()
        assert popup.visible_month() == (2026, 11)

        assert picked == [], "navigating the calendar chose a date"
    finally:
        root.destroy()


@pytest.mark.parametrize("first_day,expected_first", [
    (0, "Mon"), (6, "Sun"), (5, "Sat"),
])
def test_idcm13_headers_honour_first_day_of_week(first_day, expected_first):
    """IDC-M1.3 -- the week starts where the user's setting says it does."""
    root = withdrawn_root(geometry=None)
    try:
        popup = MonthCalendarPopup(
            root, initial_date="2026-05-10",
            settings=SimpleNamespace(first_day_of_week=first_day))

        headers = popup.header_labels()
        assert len(headers) == 7
        assert headers[0] == expected_first
    finally:
        root.destroy()


@pytest.mark.parametrize("bad", ["nonsense", None, 9, -1])
def test_idcm13_a_corrupt_first_day_setting_falls_back_to_monday(bad):
    """IDC-M1.3 -- settings.json is user-writable, so the value is input.

    A widget build is the wrong place to raise over a preference.
    """
    root = withdrawn_root(geometry=None)
    try:
        popup = MonthCalendarPopup(
            root, initial_date="2026-05-10",
            settings=SimpleNamespace(first_day_of_week=bad))

        assert popup.header_labels()[0] == "Mon"
    finally:
        root.destroy()


def test_idcm14_the_popup_opens_on_the_month_it_was_given():
    """IDC-M1.4 -- a calendar that opens on the wrong month hides the answer."""
    root = withdrawn_root(geometry=None)
    try:
        popup = MonthCalendarPopup(root, initial_date="2024-02-29")
        assert popup.visible_month() == (2024, 2)
    finally:
        root.destroy()


@pytest.mark.parametrize("value", [None, "", "not-a-date", "2026-13-40"])
def test_idcm14_an_unusable_initial_date_opens_on_today(value):
    """IDC-M1.4 -- the entry it reads from is free text (IDC risk 3).

    The modal accepts ``%m/%d`` and ``%m/%d/%Y`` as well as ISO, and holds
    whatever the user has typed so far, so the popup is handed strings it
    cannot parse as a matter of course.
    """
    root = withdrawn_root(geometry=None)
    today = date.today()
    try:
        popup = MonthCalendarPopup(root, initial_date=value)
        assert popup.visible_month() == (today.year, today.month)
    finally:
        root.destroy()


def test_idcm15_the_grab_goes_back_to_whoever_held_it():
    """IDC-M3.5 -- a nested popup must not leave its opener non-modal.

    Tk releases the grab outright when the grabbing window is destroyed, so a
    calendar opened from inside a modal dialog takes the dialog's modality down
    with it unless the grab is handed back.

    ``conftest`` silences the real ``grab_set`` for the whole run -- a test
    cannot observe Tk's own grab state here. What is asserted is the hand-back
    itself: the popup records who was modal and calls that window back.
    Asserted on all three exits, because a grab restored on two of them is the
    shape of P5.
    """
    root = withdrawn_root(geometry=None)
    try:
        for exit_name, close in (
            ("destroy", lambda p: p.destroy()),
            ("pick", lambda p: p.select_day(3)),
            ("today", lambda p: p.select_today()),
        ):
            regrabbed = []
            owner = SimpleNamespace(
                winfo_exists=lambda: True,
                grab_set=lambda: regrabbed.append("grab"),
            )
            root.grab_current = lambda: owner

            popup = MonthCalendarPopup(root, initial_date="2026-05-10")
            close(popup)
            assert regrabbed == ["grab"], (
                f"closing by {exit_name} left the opener without its grab")
    finally:
        root.destroy()


def test_idcm15_a_dead_opener_is_not_grabbed():
    """IDC-M3.5 -- app teardown destroys the opener first.

    Calling ``grab_set`` on a window that is already gone raises, and the
    raise would come out of ``destroy`` during teardown.
    """
    root = withdrawn_root(geometry=None)
    try:
        attempts = []
        owner = SimpleNamespace(
            winfo_exists=lambda: False,
            grab_set=lambda: attempts.append("grab"),
        )
        root.grab_current = lambda: owner

        popup = MonthCalendarPopup(root, initial_date="2026-05-10")
        popup.destroy()

        assert attempts == [], "a destroyed window was asked to take the grab"
    finally:
        root.destroy()


# ----------------------------------------------------------------------
# IDC-M2 -- the extraction did not move anyone's entry point
# ----------------------------------------------------------------------


def test_idcm21_the_pickers_public_interface_is_exactly_this():
    """IDC-M2.1 -- three screens call these names.

    ``plan.py:597`` and ``vps_editors.py:1265,1274`` hold pickers, and
    ``tests/test_date_picker.py`` drives the navigation through the button. The
    grid moved; the way in did not.
    """
    public = {
        name for name, value in vars(DatePickerButton).items()
        if not name.startswith("_") and callable(value)
    }
    assert public == EXPECTED_PICKER_INTERFACE


def test_idcm22_the_button_still_picks_a_date_through_the_popup():
    """IDC-M2.2 -- end to end on the surface that already existed."""
    root = withdrawn_root(geometry=None)
    try:
        picker = DatePickerButton(root, initial_date="2026-05-10")
        picker.open_calendar()

        assert isinstance(picker.calendar_popup, MonthCalendarPopup)
        picker.show_next_month()
        assert picker.visible_month() == (2026, 6)

        picker.select_day(4)
        assert picker.get_date() == "2026-06-04"
        assert picker.calendar_popup is None, (
            "the button kept a reference to a window that is gone")
    finally:
        root.destroy()


def test_idcm22_navigation_on_a_closed_popup_is_a_no_op():
    """IDC-M2.2 -- the delegations are called before and after the popup.

    ``visible_month()`` answered ``(None, None)`` with no popup open before the
    extraction, and a screen that asks is not doing anything wrong.
    """
    root = withdrawn_root(geometry=None)
    try:
        picker = DatePickerButton(root, initial_date="2026-05-10")

        assert picker.visible_month() == (None, None)
        assert picker.header_labels() == []
        picker.show_next_month()
        picker.select_day(1)
        picker.select_today()
        assert picker.get_date() == "2026-05-10", (
            "a call with no popup open changed the date")
    finally:
        root.destroy()


# ----------------------------------------------------------------------
# IDC-M3 -- the modal
# ----------------------------------------------------------------------


def test_idcm31_the_modal_gains_a_calendar_and_keeps_every_control():
    """IDC-M3.1 -- a new control, and the four it sits beside are untouched.

    ``docs/AGENT_UI_REGRESSION_POLICY.md``: an existing user-visible control is
    part of the contract. The ladder is asserted as a count because its rungs
    are a shared constant with its own test.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-05-10")
        dialog.update_idletasks()

        texts = _button_texts(dialog)
        assert "📅" in texts, "the calendar button is not on the modal"
        for kept in ("Today", "-1", "Clear", "Save", "Cancel"):
            assert kept in texts, f"the {kept} button went missing"
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm32_picking_a_day_fills_the_field_and_saves_nothing():
    """IDC-M3.2 -- the calendar is an input, not a second commit path.

    ``Save`` is what commits and a dismissal is a cancel (ESD-F1, written after
    a dismissal wrote NULL to the row).

    Both the Entry and the StringVar are read, and the second does not add a
    way to fail: the Entry is built with ``textvariable=self.date_var``, so Tk
    holds them as one value, and dropping the ``date_var.set`` from
    ``_set_entry_value`` leaves this green (mutation N18). It is here as the
    invariant that method exists to keep, not as a second check.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-05-10")
        dialog.open_calendar()
        dialog.calendar_popup.show_next_month()
        dialog.calendar_popup.select_day(4)

        assert dialog.entry.get() == "2026-06-04"
        assert dialog.date_var.get() == "2026-06-04"
        assert dialog.result == "__cancel__", (
            "picking a day committed the date without a Save")
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm33_a_calendar_date_survives_the_save():
    """IDC-M3.3 -- what the user picked is what the caller receives."""
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        # No initial date, so the calendar opens on this month (IDC-M1.4) and
        # the day picked is one this test can name without reading the popup
        # back after it has closed.
        dialog = InlineDateDialog(root, "Edit Start Date", None)
        dialog.open_calendar()
        dialog.calendar_popup.select_day(20)
        dialog.save()

        today = date.today()
        assert dialog.result == date(today.year, today.month, 20).isoformat()
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm34_dismissing_the_calendar_changes_nothing():
    """IDC-M3.4 -- ESD-F1 reaches the new control too.

    Two dismissals in a row: the calendar's, which must leave the date alone,
    and then the modal's, which must still report a cancel rather than the
    clear that ``result = None`` is read as.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.open_calendar()
        dialog.calendar_popup.destroy()

        assert dialog.entry.get() == "2026-03-04"
        assert dialog.date_var.get() == "2026-03-04"

        dialog.cancel()
        assert dialog.result == "__cancel__"
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm34_a_second_open_reuses_the_calendar():
    """IDC-M3.4 -- one window per modal, like the button's popup.

    Two calendars over one dialog would leave the first stacked behind the
    second and unreferenced, with only the second reachable to close. Not a
    lost grab: popup two would record popup one as the grab's owner and popup
    one is still alive, so the hand-back would find a usable window. An earlier
    version of this docstring claimed otherwise (F11, cold pass).
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.open_calendar()
        first = dialog.calendar_popup
        dialog.open_calendar()

        assert dialog.calendar_popup is first
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm36_the_top_row_still_fits_inside_the_modal():
    """IDC-M3.6 -- measured, because a control past the edge is unclickable.

    ``winfo_reqwidth`` is the width the geometry manager asks for and it
    resolves on a withdrawn window, which ``winfo_width`` does not. The row is
    packed ``padx=10`` either side, so that is its budget -- the same
    measurement ESD-M1.3 makes on the ladder below it.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-05-10")
        dialog.update_idletasks()

        # The row has to be the one the controls are in. Measuring
        # ``entry_row`` alone passed when it pointed at an empty frame and the
        # real row was a local -- the mutation that found this is N17.
        assert dialog.calendar_btn.master is dialog.entry_row
        assert dialog.entry.master is dialog.entry_row
        assert set(_button_texts(dialog.entry_row)) == {"Today", "-1", "Clear", "📅"}

        needed = dialog.entry_row.winfo_reqwidth()
        budget = DATE_DIALOG_WIDTH_PX - 20

        assert needed <= budget, (
            f"the top row asks for {needed}px inside a {budget}px row: the "
            "calendar button is past the right edge of the window")
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm14_a_date_object_is_accepted_as_well_as_a_string():
    """IDC-M1.4 -- the popup takes what a date field holds, whatever that is.

    ``DatePickerButton`` hands it the Entry's text and the modal hands it the
    field's raw contents, so strings are the live path; ``coerce_date`` also
    takes ``date`` and ``datetime`` so a caller holding a parsed value does not
    have to format it back to ISO first.
    """
    root = withdrawn_root(geometry=None)
    try:
        for value, expected in (
            (date(2024, 2, 29), (2024, 2)),
            (datetime(2024, 7, 4, 13, 30), (2024, 7)),
        ):
            popup = MonthCalendarPopup(root, initial_date=value)
            assert popup.visible_month() == expected
            popup.destroy()
    finally:
        root.destroy()


def test_idcm15_closing_twice_reports_once():
    """IDC-M3.5 -- ``destroy`` is reachable twice, and runs its exit once.

    Cancel, the title-bar button and a caller's own ``destroy()`` all land in
    the same method, and Tk calls it again when the parent window goes down.
    An opener told twice that its calendar closed is harmless; an opener told
    to re-grab after it has itself been destroyed is not.
    """
    root = withdrawn_root(geometry=None)
    try:
        closes = []
        popup = MonthCalendarPopup(root, initial_date="2026-05-10",
                                   on_close=lambda: closes.append("closed"))
        popup.destroy()
        popup.destroy()

        assert closes == ["closed"]
    finally:
        root.destroy()


def test_idcm32_the_field_is_read_through_the_dialogs_own_parser():
    """IDC-M1.4 -- F1, cold pass. One dialog, one answer about the date.

    The field accepts ``03/04/2027`` and ``03/04`` as well as ISO --
    ``_parse_date`` resolves them and ``Save`` writes the result. The calendar
    was seeded with the raw string and reads ISO only, so it opened on this
    month with nothing highlighted while Save committed March 2027: two
    controls in one dialog disagreeing about what the field said.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", None)
        dialog._set_entry_value("03/04/2027")
        dialog.open_calendar()

        assert dialog.calendar_popup.visible_month() == (2027, 3)
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm32_the_calendar_opens_on_the_month_in_the_field():
    """IDC-M1.4 -- F5, cold pass. The dialog's seeding, pinned to no calendar.

    ``test_idcm32_picking_a_day_fills_the_field_and_saves_nothing`` proves this
    too, but only while the month in its fixture differs from the month the run
    happens in: drop the seeding and it reads today's month, which in May 2026
    is the same answer. A test that passes for eleven months of the year is not
    a test of this.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-05-10")
        dialog.open_calendar()

        assert dialog.calendar_popup.visible_month() == (2026, 5)
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm34_the_dialog_forgets_a_calendar_that_has_closed():
    """IDC-M3.4 -- F4, cold pass. The reference is dropped on the way out.

    The picker's half of this was asserted and the dialog's was not: dropping
    ``on_close`` from the dialog's popup left every test green, because the
    only dialog test that reopens never closes the first window, and
    ``winfo_exists()`` on a destroyed widget answers 0 rather than raising, so
    the stale reference self-heals on the next click and hides itself.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.open_calendar()
        assert dialog.calendar_popup is not None
        dialog.calendar_popup.destroy()

        assert dialog.calendar_popup is None, (
            "the dialog still points at a window that is gone")

        dialog.open_calendar()
        dialog.calendar_popup.select_day(9)
        assert dialog.entry.get() == "2026-03-09"
        assert dialog.calendar_popup is None
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm11_the_chosen_day_is_the_only_one_drawn_differently():
    """IDC-M1.1 -- F6, cold pass. The highlight is claimed in the guide.

    ``CHANGELOG.md`` and ``docs/USER_GUIDE.md`` both tell the user the day they
    have chosen is highlighted, and nothing asserted it: replacing the
    condition with ``False`` left all 58 tests green. Asserted through the
    button's own ``fg_color``, which is what differs -- the chosen day takes the
    theme's primary button, every other day a ghost.
    """
    root = withdrawn_root(geometry=None)
    try:
        popup = MonthCalendarPopup(root, initial_date="2026-05-10")
        days = {b.cget("text"): b.cget("fg_color") for b in _buttons(popup)}

        assert days["10"] != days["11"], (
            "the chosen day is drawn the same as every other day")
        assert days["11"] == days["12"], (
            "two ordinary days differ, so the comparison above proves nothing")
    finally:
        root.destroy()


def test_idcm11_the_highlight_follows_the_field_while_the_calendar_is_open():
    """IDC-M1.1 -- F6, cold pass. The behaviour the extraction dropped.

    The grid recomputed the chosen day from the entry on every render, so a
    date written to the field with the calendar open moved the highlight.
    Snapshotting it once in ``__init__`` quietly ended that; the provider puts
    it back, and this is what says so.
    """
    root = withdrawn_root(geometry=None)
    try:
        field = {"value": "2026-05-10"}
        popup = MonthCalendarPopup(
            root, initial_date=field["value"],
            selected_provider=lambda: field["value"])

        field["value"] = "2026-05-20"
        popup.show_next_month()
        popup.show_previous_month()

        days = {b.cget("text"): b.cget("fg_color") for b in _buttons(popup)}
        assert days["20"] != days["11"], "the highlight did not follow the field"
        assert days["10"] == days["11"], "the old day is still highlighted"
    finally:
        root.destroy()


def test_idcm15_the_calendar_belongs_to_the_window_that_opened_it():
    """IDC-M1 -- F9, cold pass. The spec's risk 2, which had no criterion.

    ``transient`` to the app root rather than to the dialog lets the calendar
    draw behind the dialog that opened it. ``wm_transient`` returns the master's
    path name and resolves on a withdrawn window, so this is assertable without
    putting anything on screen.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.open_calendar()

        assert str(dialog.calendar_popup.wm_transient()) == str(dialog)
        assert str(dialog.calendar_popup.wm_transient()) != str(root)
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm36_the_calendar_opens_under_the_button_that_opened_it():
    """IDC-M3.6 -- F15, cold pass. Anchored to the control, not the window.

    ``parent`` here is a 640x175 modal. Positioning against it put the calendar
    at the window's left edge and a window-height below it, nowhere near the
    button clicked; on the picker surfaces ``parent`` is a ~30px frame, so the
    difference only shows on the new surface.

    The *position* is not what is asserted. A first version of this test
    compared ``popup.winfo_x()`` against the button's ``winfo_rootx()`` and
    could not fail -- a withdrawn window does not report the position Tk was
    asked for, so both sides were degenerate and two mutations that broke the
    anchoring outright stayed green (P5 and P10). What is assertable without a
    window on screen is which control the popup measured itself against, so the
    popup records it and this asserts that. Placement itself is IDC-H1, in the
    manual walk.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-03-04")
        dialog.update_idletasks()
        dialog.open_calendar()

        assert dialog.calendar_popup.anchor_widget is dialog.calendar_btn, (
            "the calendar measured itself against the whole modal")
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm22_the_picker_anchors_its_calendar_to_itself():
    """IDC-M3.6 -- the surface that existed keeps the anchoring it had.

    ``DatePickerButton`` passes no ``anchor_widget``, so the frame it is
    remains the anchor, which is what the pre-extraction code measured.
    """
    root = withdrawn_root(geometry=None)
    try:
        picker = DatePickerButton(root, initial_date="2026-05-10")
        picker.open_calendar()

        assert picker.calendar_popup.anchor_widget is picker
    finally:
        root.destroy()


def test_idcm32_the_modal_highlight_follows_its_own_field():
    """IDC-M1.1 -- P4. The dialog has to pass the provider, not just support it.

    The provider itself is asserted on a popup built directly, which left the
    dialog's half unguarded: dropping ``selected_provider`` from
    ``open_calendar`` kept every test green. Same shape as F4 -- a fix asserted
    on the class and not on the caller that needs it.
    """
    root = withdrawn_root(geometry=None)
    dialog = None
    try:
        dialog = InlineDateDialog(root, "Edit Start Date", "2026-05-10")
        dialog.open_calendar()
        popup = dialog.calendar_popup

        # The user types a different day with the calendar still open.
        dialog._set_entry_value("2026-05-20")
        popup.show_next_month()
        popup.show_previous_month()

        days = {b.cget("text"): b.cget("fg_color") for b in _buttons(popup)}
        assert days["20"] != days["11"], (
            "the modal's calendar did not follow the field")
        assert days["10"] == days["11"], "the old day is still highlighted"
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()


def test_idcm15_a_raising_on_close_still_hands_the_grab_back():
    """IDC-M3.5 -- F7. The fix, asserted rather than assumed.

    ``on_close`` is a constructor argument, so what it does is not this class's
    to assume. It used to be the one statement in ``destroy``'s block outside a
    ``try``, with ``_closing`` already set -- so a raise skipped the hand-back
    and the retry a second ``destroy`` would have been, and the opener stayed
    non-modal for good.
    """
    root = withdrawn_root(geometry=None)
    try:
        regrabbed = []
        owner = SimpleNamespace(
            winfo_exists=lambda: True,
            grab_set=lambda: regrabbed.append("grab"),
        )
        root.grab_current = lambda: owner

        def explode():
            raise RuntimeError("the opener's own teardown failed")

        popup = MonthCalendarPopup(root, initial_date="2026-05-10",
                                   on_close=explode)
        popup.destroy()

        assert regrabbed == ["grab"], (
            "a raise out of on_close cost the opener its grab")
        assert not popup.winfo_exists(), "the window survived its own destroy"
    finally:
        root.destroy()
