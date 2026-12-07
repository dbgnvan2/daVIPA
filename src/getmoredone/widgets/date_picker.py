"""Reusable date picker widget for the GetMoreDone application.

Purpose: pick a date from a month grid without a GPL-licensed dependency.
Spec:    docs/spec_2026-08-18_downloadable_release.md#r-m2b
Tests:   tests/test_date_picker.py

Previously backed by ``tkcalendar``, which is GPLv3 and therefore cannot ship
inside a binary distributed under the proprietary license of decision D1
(finding F2). The month grid is now built on the stdlib ``calendar`` module,
following the pattern already used in ``screens/drag_schedule.py``.

The public interface — the constructor signature, ``get_date``, ``set_date``
and ``open_calendar`` — is unchanged, so no calling screen needed edits.
Colors come from theme tokens rather than the literals the tkcalendar version
passed, so the popup now follows the active theme.
"""

import calendar
import logging
from datetime import date, datetime
from typing import Any, Callable, List, Optional, Tuple

import customtkinter as ctk

from ..theme import button_style, semantic_colors

logger = logging.getLogger(__name__)

DATE_FORMAT = "%Y-%m-%d"
DEFAULT_FIRST_DAY_OF_WEEK = 0  # Monday, matching AppSettings.first_day_of_week


def normalize_first_day_of_week(value) -> int:
    """Coerce a persisted first-day-of-week setting to a valid weekday index.

    settings.json is user-writable and the value also arrives from arbitrary
    ``getattr`` lookups, so anything non-integer or out of range falls back to
    Monday rather than raising inside a widget build.
    """
    try:
        day = int(value)
    except (TypeError, ValueError):
        return DEFAULT_FIRST_DAY_OF_WEEK
    if 0 <= day <= 6:
        return day
    return DEFAULT_FIRST_DAY_OF_WEEK


def weekday_headers(first_day_of_week=DEFAULT_FIRST_DAY_OF_WEEK) -> List[str]:
    """Abbreviated weekday names, rotated to start at ``first_day_of_week``."""
    start = normalize_first_day_of_week(first_day_of_week)
    names = list(calendar.day_abbr)
    return names[start:] + names[:start]


def month_grid(year: int, month: int,
               first_day_of_week=DEFAULT_FIRST_DAY_OF_WEEK) -> List[List[int]]:
    """Weeks of day numbers for a month; 0 pads days outside the month.

    Purpose: the calendar layout, as data, so it can be verified without a display.
    Spec:    docs/spec_2026-08-18_downloadable_release.md#r-m2b2
    Tests:   tests/test_date_picker.py::test_rm2b2_month_grid_matches_stdlib_calendar
    """
    start = normalize_first_day_of_week(first_day_of_week)
    return calendar.Calendar(firstweekday=start).monthdayscalendar(year, month)


def _parse_date(value: str) -> Optional[date]:
    """Parse a YYYY-MM-DD string, or None if it is not one."""
    try:
        return datetime.strptime((value or "").strip(), DATE_FORMAT).date()
    except (TypeError, ValueError):
        return None


def coerce_date(value) -> Optional[date]:
    """A ``date`` from a string, a date, a datetime, or None from anything else.

    The popup is handed whatever a date field currently holds, which on the
    Edit Start Date modal is free text the user is part way through typing.
    Spec:  docs/spec_2026-12-07_inline_date_calendar.md#idc-m1
    Tests: tests/test_inline_date_calendar.py
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return _parse_date(value)
    return None


class DatePickerButton(ctk.CTkFrame):
    """A date entry with a calendar popup."""

    def __init__(self, parent, initial_date: Optional[str] = None,
                 on_date_changed: Optional[Callable[[str], None]] = None,
                 settings=None,
                 **kwargs):
        """
        Initialize the date picker button.

        Args:
            parent: The parent widget
            initial_date: Initial date in YYYY-MM-DD format (defaults to today)
            on_date_changed: Callback function called when date changes
            settings: Optional AppSettings-like object; supplies
                ``first_day_of_week``. Loaded lazily when the popup opens if not
                given, so constructing a picker stays cheap.
            **kwargs: Additional arguments passed to CTkFrame
        """
        super().__init__(parent, **kwargs)

        self.on_date_changed = on_date_changed
        #: The open ``MonthCalendarPopup``, or None. Public because
        #: ``tests/test_date_picker.py`` reaches for it; measured across
        #: ``src/``, the screens holding a picker call only ``set_date``,
        #: ``get_date`` and ``grid``.
        self.calendar_popup: Optional["MonthCalendarPopup"] = None
        self._settings = settings

        # Configure grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)

        # Date entry field
        self.date_entry = ctk.CTkEntry(
            self,
            placeholder_text="YYYY-MM-DD",
            width=150
        )
        self.date_entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))

        # Set initial date
        if initial_date:
            self.set_date(initial_date)
        else:
            self.set_date(datetime.now().strftime(DATE_FORMAT))

        # Calendar button
        self.calendar_btn = ctk.CTkButton(
            self,
            text="📅",
            width=40,
            command=self.open_calendar
        )
        self.calendar_btn.grid(row=0, column=1, sticky="e")

        # Bind entry field changes to callback
        self.date_entry.bind('<FocusOut>', self._on_entry_changed)
        self.date_entry.bind('<Return>', self._on_entry_changed)

    # ------------------------------------------------------------------
    # Value
    # ------------------------------------------------------------------

    def _on_entry_changed(self, event=None):
        """Handle changes to the date entry field."""
        if self.on_date_changed:
            date_str = self.get_date()
            if date_str:
                self.on_date_changed(date_str)

    def get_date(self) -> str:
        """Get the current date value as a string in YYYY-MM-DD format."""
        return self.date_entry.get().strip()

    def set_date(self, date_str):
        """
        Set the date value.

        Args:
            date_str: Date string in YYYY-MM-DD format, or a datetime/date object
        """
        if isinstance(date_str, datetime):
            date_str = date_str.strftime(DATE_FORMAT)
        elif isinstance(date_str, date):
            date_str = date_str.strftime(DATE_FORMAT)

        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, date_str)

        if self.on_date_changed:
            self.on_date_changed(date_str)

    # ------------------------------------------------------------------
    # Popup
    # ------------------------------------------------------------------
    def open_calendar(self):
        """Open the calendar popup, or lift the one already open."""
        if self.calendar_popup is not None and self.calendar_popup.winfo_exists():
            self.calendar_popup.lift()
            return

        self.calendar_popup = MonthCalendarPopup(
            self,
            initial_date=self.get_date(),
            on_pick=self.set_date,
            settings=self._settings,
            on_close=self._forget_popup,
        )

    def _forget_popup(self):
        """Drop the reference when the popup goes down, however it went."""
        self.calendar_popup = None

    def close_calendar(self):
        """Close the popup if it is open."""
        if self.calendar_popup is not None and self.calendar_popup.winfo_exists():
            self.calendar_popup.destroy()
        self.calendar_popup = None

    # ------------------------------------------------------------------
    # Navigation and selection — the popup's, reached through the button
    # ------------------------------------------------------------------
    #
    # IDC-M2.1 — these six were the popup's controls when the grid lived in
    # this class. Their only caller is ``tests/test_date_picker.py``: measured
    # across ``src/``, no screen touches them, or ``calendar_popup``, or even
    # ``open_calendar``, which is wired to the widget's own button. That suite
    # is the extraction's guard (the spec's risk 4) and it was written against
    # the grid while the grid lived here, so the names stay and the suite stays
    # unmodified. An earlier version of this comment claimed three screens
    # called them, which was not true of any of the ten.
    # Spec:  docs/spec_2026-12-07_inline_date_calendar.md#idc-m2
    # Tests: tests/test_inline_date_calendar.py, tests/test_date_picker.py

    def _live_popup(self) -> Optional["MonthCalendarPopup"]:
        if self.calendar_popup is not None and self.calendar_popup.winfo_exists():
            return self.calendar_popup
        return None

    def visible_month(self) -> Tuple[Optional[int], Optional[int]]:
        """The (year, month) currently drawn, or (None, None) with no popup."""
        popup = self._live_popup()
        return popup.visible_month() if popup else (None, None)

    def header_labels(self) -> List[str]:
        """The weekday header names as rendered, left to right."""
        popup = self._live_popup()
        return popup.header_labels() if popup else []

    def show_previous_month(self):
        """Step the view back one month. Does not change the stored date."""
        popup = self._live_popup()
        if popup:
            popup.show_previous_month()

    def show_next_month(self):
        """Step the view forward one month. Does not change the stored date."""
        popup = self._live_popup()
        if popup:
            popup.show_next_month()

    def select_day(self, day: int):
        """Choose a day in the visible month, then close the popup."""
        popup = self._live_popup()
        if popup:
            popup.select_day(day)

    def select_today(self):
        """Choose today, then close the popup."""
        popup = self._live_popup()
        if popup:
            popup.select_today()


class MonthCalendarPopup(ctk.CTkToplevel):
    """A month grid in its own modal window, for anything holding a date.

    Purpose: one calendar, reachable from more than one kind of date field.
             The grid, its month navigation and its day styling were private
             to ``DatePickerButton``, which owns the entry it reads and writes,
             so the Edit Start Date modal could not use them without a second
             copy of ~130 lines.
    Spec:    docs/spec_2026-12-07_inline_date_calendar.md#idc-m1
    Tests:   tests/test_inline_date_calendar.py

    ``on_pick`` is called with the chosen day as ``YYYY-MM-DD`` and the window
    then closes. It does **not** decide what picking means: a caller that saves
    on pick and one that only fills a field both pass a callback, and the
    difference stays with the caller (decision D3).

    The window grabs the pointer, and ``destroy`` hands the grab back to
    whatever held it — a nested popup inside an already-modal dialog otherwise
    leaves that dialog non-modal, because Tk releases the grab outright when
    the grabbing window is destroyed (IDC-M3.5). It is ``destroy``'s property
    and not the window's: a raise part way through building this window, after
    ``grab_set`` and before the caller holds a reference to it, leaves an
    orphan holding the grab. That shape predates the extraction and is not
    guarded here.
    """

    POPUP_WIDTH_PX = 320
    POPUP_HEIGHT_PX = 340

    def __init__(self, parent, initial_date=None,
                 on_pick: Optional[Callable[[str], None]] = None,
                 settings=None,
                 on_close: Optional[Callable[[], None]] = None,
                 selected_provider: Optional[Callable[[], Any]] = None,
                 anchor_widget=None,
                 title: str = "Select Date"):
        super().__init__(parent)

        self._on_pick = on_pick
        self._on_close = on_close
        self._settings = settings
        # F6 (cold pass) -- the grid used to recompute the highlighted day from
        # the entry on every render, so a date written to the field while the
        # calendar was open moved the highlight. Snapshotting it at
        # construction quietly dropped that. The provider restores it; without
        # one the snapshot stands.
        self._selected_provider = selected_provider
        self._selected = coerce_date(initial_date)
        opens_on = self._selected or date.today()
        self._visible_year, self._visible_month = opens_on.year, opens_on.month
        self._header_labels: List[str] = []
        self._closing = False

        # Whoever is modal right now gets the grab back when this closes.
        self._grab_returns_to = None
        try:
            self._grab_returns_to = parent.grab_current()
        except Exception:
            # grab_current needs a live interpreter; absent one there is no
            # grab to return and no reason to fail building a calendar.
            self._grab_returns_to = None

        self.title(title)
        self.geometry(f"{self.POPUP_WIDTH_PX}x{self.POPUP_HEIGHT_PX}")
        self.resizable(False, False)

        # The window the popup belongs to, which is the dialog when opened from
        # one -- not the app root, or the calendar can draw behind the dialog
        # that opened it.
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        # Position below the control that opened it. ``anchor_widget`` matters
        # on the modal, where ``parent`` is a 640x175 window: anchoring to that
        # put the calendar at the window's left edge and 175px below it,
        # nowhere near the button clicked (F15, cold pass). No screen-bounds
        # check, which is the behaviour this moved from and is filed as an
        # adjacent issue in the spec rather than changed here.
        #: The control the window positioned itself under. Recorded because a
        #: withdrawn window's ``winfo_x`` does not report the position Tk was
        #: asked for, so this is what a test can hold on to (P5/P10).
        self.anchor_widget = anchor_widget if anchor_widget is not None else parent
        anchor = self.anchor_widget
        anchor.update_idletasks()
        self.geometry(
            f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height()}")

        palette = semantic_colors()

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(10, 4))
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(
            header, text="‹", width=32, command=self.show_previous_month,
            **button_style("ghost"),
        ).grid(row=0, column=0, sticky="w")

        self.month_label = ctk.CTkLabel(
            header, text="", font=ctk.CTkFont(size=14, weight="bold"),
            text_color=palette["body_text"],
        )
        self.month_label.grid(row=0, column=1, sticky="ew")

        ctk.CTkButton(
            header, text="›", width=32, command=self.show_next_month,
            **button_style("ghost"),
        ).grid(row=0, column=2, sticky="e")

        self._grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._grid_frame.pack(fill="both", expand=True, padx=10, pady=4)
        for col in range(7):
            self._grid_frame.grid_columnconfigure(col, weight=1, uniform="picker-cal")

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkButton(
            btn_frame, text="Today", command=self.select_today, width=80,
        ).pack(side="left", padx=5)
        ctk.CTkButton(
            btn_frame, text="Cancel", command=self.destroy, width=80,
            **button_style("secondary"),
        ).pack(side="right", padx=5)

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._render_month()

    # ------------------------------------------------------------------
    # Teardown
    # ------------------------------------------------------------------

    def destroy(self):
        """Hand the grab back, tell the opener, then go down.

        Overridden rather than wired to Cancel and ``WM_DELETE_WINDOW`` only,
        because a caller is free to destroy the window directly -- and the
        existing picker tests do exactly that. A grab restored on two of three
        exits is the shape of P5.
        """
        if not self._closing:
            self._closing = True
            try:
                if self._on_close:
                    self._on_close()
            except Exception:
                # F7 (cold pass): this was the one statement in the block
                # outside a ``try``, and ``_closing`` is already set -- so a
                # raise here skipped the hand-back below and the retry a second
                # ``destroy`` would have been, leaving the opener non-modal for
                # good. ``on_close`` is a constructor argument, so what it does
                # is not this class's to assume.
                logger.exception("[date_picker] a calendar's on_close raised")
            owner = self._grab_returns_to
            if owner is not None:
                try:
                    if owner.winfo_exists():
                        owner.grab_set()
                except Exception:
                    # Teardown of the whole app reaches here; a window that is
                    # already gone cannot be made modal and need not be.
                    pass
        super().destroy()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _first_day_of_week(self) -> int:
        """Resolve first-day-of-week from injected settings, else from disk.

        The ``normalize_first_day_of_week`` call here is this method's return
        type and nothing more: both consumers of the value --
        ``weekday_headers`` and ``month_grid`` -- normalise again on the way
        in, so dropping it leaves every test green (mutation N6). The
        corrupt-settings fallback IDC-M1.3 asserts is theirs, and
        ``test_date_picker.py::test_rm2b2_month_grid_tolerates_a_bad_first_day_setting``
        asserts it where it lives.
        """
        if self._settings is None:
            try:
                from ..app_settings import AppSettings
                self._settings = AppSettings.load()
            except Exception:
                # Settings are a preference, not a precondition for picking a date.
                return DEFAULT_FIRST_DAY_OF_WEEK
        return normalize_first_day_of_week(
            getattr(self._settings, "first_day_of_week", DEFAULT_FIRST_DAY_OF_WEEK)
        )

    def _render_month(self):
        """Redraw the weekday headers and day buttons for the visible month."""
        if not self._grid_frame or not self._grid_frame.winfo_exists():
            return

        for child in self._grid_frame.winfo_children():
            child.destroy()

        palette = semantic_colors()
        first_day = self._first_day_of_week()
        self._header_labels = weekday_headers(first_day)

        self.month_label.configure(
            text=f"{calendar.month_name[self._visible_month]} {self._visible_year}"
        )

        for col, name in enumerate(self._header_labels):
            ctk.CTkLabel(
                self._grid_frame, text=name, anchor="center",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=palette["muted_text"],
            ).grid(row=0, column=col, sticky="ew", padx=1, pady=(0, 2))

        today = date.today()
        if self._selected_provider is not None:
            self._selected = coerce_date(self._selected_provider())
        weeks = month_grid(self._visible_year, self._visible_month, first_day)

        for row, week in enumerate(weeks, start=1):
            for col, day in enumerate(week):
                if day == 0:
                    continue
                this_day = date(self._visible_year, self._visible_month, day)
                if self._selected is not None and this_day == self._selected:
                    style = {}                      # theme's primary button
                elif this_day == today:
                    style = button_style("secondary")
                else:
                    style = button_style("ghost")
                ctk.CTkButton(
                    self._grid_frame,
                    text=str(day),
                    width=36,
                    height=28,
                    command=lambda d=day: self.select_day(d),
                    **style,
                ).grid(row=row, column=col, sticky="nsew", padx=1, pady=1)

    # ------------------------------------------------------------------
    # Navigation and selection
    # ------------------------------------------------------------------

    def visible_month(self) -> Tuple[int, int]:
        """The (year, month) currently drawn.

        Always a pair of ints: both are set in ``__init__`` and never cleared.
        ``DatePickerButton.visible_month`` is the one that can answer
        ``(None, None)``, when no popup is open.
        """
        return (self._visible_year, self._visible_month)

    def header_labels(self) -> List[str]:
        """The weekday header names as rendered, left to right."""
        return list(self._header_labels)

    def show_previous_month(self):
        """Step the view back one month. Does not change the chosen date."""
        year, month = self._visible_year, self._visible_month
        self._visible_year, self._visible_month = (
            (year - 1, 12) if month == 1 else (year, month - 1))
        self._render_month()

    def show_next_month(self):
        """Step the view forward one month. Does not change the chosen date."""
        year, month = self._visible_year, self._visible_month
        self._visible_year, self._visible_month = (
            (year + 1, 1) if month == 12 else (year, month + 1))
        self._render_month()

    def _pick(self, chosen: date):
        if self._on_pick:
            self._on_pick(chosen.strftime(DATE_FORMAT))
        self.destroy()

    def select_day(self, day: int):
        """Choose a day in the visible month, then close."""
        self._pick(date(self._visible_year, self._visible_month, day))

    def select_today(self):
        """Choose today, then close."""
        self._pick(date.today())
