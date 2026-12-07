"""Small inline editor dialogs for list views."""

from __future__ import annotations

import customtkinter as ctk
from datetime import date, datetime
from typing import Optional

from ..app_settings import AppSettings
from ..date_utils import increment_date
from ..models import PriorityFactors, priority_score_label
from ..theme import button_style
from ..widgets.date_picker import MonthCalendarPopup

# Quick "days from today" offsets shown below the date field. Each button sets
# the date to today + N (weekend-aware). Kept here as config rather than inline
# literals so the ladder is easy to adjust.
#
# ESD-M1.1 -- 21, 30, 60 and 90 joined on 2026-12-05. One shared ladder, so
# they reach Start and Due on Today, Upcoming and All Items, and the Item
# Editor's own button, at once.
# Spec:  docs/spec_2026-12-05_editor_start_date_modal.md#esd-m1
# Tests: tests/test_inline_date_offsets.py::test_esdm11_the_ladder_is_the_thirteen_requested_offsets
TODAY_OFFSET_BUTTONS = [1, 2, 3, 4, 5, 6, 7, 10, 14, 21, 30, 60, 90]

# The dialog's width, named so a test can ask whether the ladder fits inside it
# rather than parsing a geometry string. A rung past the right edge is simply
# unclickable.
#
# ESD-M1.3: 600 while the ladder stopped at +14. Thirteen rungs measure 568px
# on this machine, which cleared the 580px a 600px window leaves -- by 12px.
# That is not a margin: font metrics differ by platform, CI renders on Linux,
# and the measurement that mattered was one nobody could take there. 640 buys
# 52px and removes no control, so the ladder is not one font substitution away
# from losing its last rung.
# Spec:  docs/spec_2026-12-05_editor_start_date_modal.md#esd-m1
# Tests: tests/test_inline_date_offsets.py::test_esdm13_the_ladder_fits_inside_the_dialog
DATE_DIALOG_WIDTH_PX = 640

# One rung's width, and the padding ``pack`` puts either side of it.
OFFSET_BUTTON_WIDTH_PX = 34
OFFSET_BUTTON_PAD_PX = 1


class InlineDateDialog(ctk.CTkToplevel):
    """Popup date editor with quick adjust controls."""

    def __init__(self, parent, title: str, initial_date: Optional[str]):
        super().__init__(parent)
        self.title(title)
        self.geometry(f"{DATE_DIALOG_WIDTH_PX}x175")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # ESD-F1 -- the sentinel is the DEFAULT, and the window-manager close
        # button goes through ``cancel``.
        #
        # ``result`` defaulted to None, which every consumer reads as Clear.
        # The close button was not unhandled: ``tkinter.Toplevel.__init__``
        # registers WM_DELETE_WINDOW against the widget's own ``destroy``
        # (CPython 3.11 tkinter/__init__.py:2701 -- measured, the query returns
        # ``<id>destroy``, and CustomTkinter adds no registration of its own;
        # only CTkInputDialog does). So the window went down without passing
        # through ``cancel``, leaving the default standing. Dismissing the
        # dialog with the title-bar close button therefore *cleared the date*:
        # on a list screen
        # ``reschedule_item(item_id, None, ...)`` wrote NULL to the row and
        # filed a reschedule_history entry attributing the clear to the user,
        # with no undo (``today.py::edit_start_date_inline`` and its two
        # siblings). A dialog nobody answered must not be read as an answer.
        #
        # ``project_boards.py`` already does this on its three dialogs; this
        # file did it on neither of its own (P5 -- the pattern was applied to
        # some instances and not to the class).
        # Spec:  docs/spec_2026-12-05_editor_start_date_modal.md#esd-f1
        # Tests: tests/test_inline_date_offsets.py::test_esdf1_dismissing_the_dialog_is_a_cancel_not_a_clear
        self.result = "__cancel__"
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self.date_var = ctk.StringVar(value=initial_date or "")

        #: The open calendar, or None. IDC-M3.4 -- one window per dialog.
        self.calendar_popup = None

        # Held on self so IDC-M3.6 can measure the row rather than guess at it,
        # the same way ESD-M1.3 measures the ladder below.
        self.entry_row = ctk.CTkFrame(self, fg_color="transparent")
        row = self.entry_row
        row.pack(fill="x", padx=10, pady=(12, 6))

        self.entry = ctk.CTkEntry(row, textvariable=self.date_var, width=220)
        self.entry.pack(side="left", padx=(0, 8))
        self.entry.focus()

        ctk.CTkButton(row, text="Today", width=70, command=lambda: self.set_today(0)).pack(side="left", padx=3)
        ctk.CTkButton(row, text="-1", width=55, command=lambda: self.adjust(-1)).pack(side="left", padx=3)
        ctk.CTkButton(row, text="Clear", width=60, **button_style("secondary"), command=self.clear).pack(side="left", padx=3)

        # IDC-M3.1 -- the calendar. Every other way to a date here is relative
        # to today or typed by hand, so "the third Tuesday of March" meant
        # counting days. Added beside the others; nothing was removed, renamed
        # or moved to make room (docs/AGENT_UI_REGRESSION_POLICY.md), and
        # IDC-M3.6 measures that the row still fits.
        # Spec:  docs/spec_2026-12-07_inline_date_calendar.md#idc-m3
        # Tests: tests/test_inline_date_calendar.py
        self.calendar_btn = ctk.CTkButton(
            row, text="📅", width=40, command=self.open_calendar)
        self.calendar_btn.pack(side="left", padx=3)

        # Days-from-today ladder: each button sets the date to today + N.
        # Held on self so ESD-M1.3 can measure the row rather than guess at it.
        self.offsets_row = ctk.CTkFrame(self, fg_color="transparent")
        self.offsets_row.pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkLabel(self.offsets_row, text="From today:").pack(side="left", padx=(0, 4))
        for days in TODAY_OFFSET_BUTTONS:
            ctk.CTkButton(
                self.offsets_row, text=f"+{days}", width=OFFSET_BUTTON_WIDTH_PX,
                command=lambda d=days: self.set_today(d),
            ).pack(side="left", padx=OFFSET_BUTTON_PAD_PX)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=10, pady=(4, 10))
        ctk.CTkButton(actions, text="Save", width=80, **button_style("primary"), command=self.save).pack(side="right", padx=3)
        ctk.CTkButton(actions, text="Cancel", width=80, **button_style("secondary"), command=self.cancel).pack(side="right", padx=3)

    def open_calendar(self):
        """Open the month grid on whatever date the field currently holds.

        The grid is ``MonthCalendarPopup``, the same one the three
        ``DatePickerButton`` surfaces draw -- extracted from that widget rather
        than copied, so there is one calendar in this app and not two
        (decision D1).

        Picking a day fills the field and nothing more. ``Save`` is what
        commits here and a dismissal is a cancel, which is ESD-F1's whole
        point, so a calendar that saved on a click would be a second and
        quieter commit path on the dialog written to stop exactly that
        (decision D3).
        Spec:  docs/spec_2026-12-07_inline_date_calendar.md#idc-m3
        Tests: tests/test_inline_date_calendar.py
        """
        if self.calendar_popup is not None and self.calendar_popup.winfo_exists():
            self.calendar_popup.lift()
            return

        self.calendar_popup = MonthCalendarPopup(
            self,
            # F1 (cold pass) -- through this dialog's own parser, not raw. The
            # field also accepts ``03/04/2027`` and ``03/04``, which
            # ``_current_date`` and ``adjust`` already resolve; handing the raw
            # string to a popup that only reads ISO opened the calendar on this
            # month while Save wrote the date the user had typed, so the two
            # controls in one dialog disagreed about what the field said. None
            # when it is not a date yet, which opens the calendar on today with
            # nothing highlighted (IDC-M1.4).
            initial_date=self._parse_date(self._entry_raw()),
            on_pick=self._set_entry_value,
            on_close=self._forget_calendar,
            # F6 (cold pass) -- the highlight follows the field while the
            # calendar is open, which is what the grid did before it was
            # extracted.
            selected_provider=lambda: self._parse_date(self._entry_raw()),
            # F15 (cold pass) -- under the button, not under the whole window.
            anchor_widget=self.calendar_btn,
        )

    def _forget_calendar(self):
        """Drop the reference when the calendar goes down, however it went."""
        self.calendar_popup = None

    def _entry_raw(self) -> str:
        return (self.entry.get() or "").strip()

    def _parse_date(self, raw: str) -> Optional[date]:
        value = (raw or "").strip()
        if not value:
            return None

        # Preferred canonical form.
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass

        # Common manual inputs.
        for fmt in ("%m/%d/%Y", "%m/%d"):
            try:
                parsed = datetime.strptime(value, fmt).date()
                if fmt == "%m/%d":
                    parsed = parsed.replace(year=date.today().year)
                return parsed
            except ValueError:
                continue
        return None

    def _set_entry_value(self, value: str):
        # Keep both the Entry widget and StringVar in sync for CTk consistency.
        self.date_var.set(value)
        self.entry.delete(0, "end")
        self.entry.insert(0, value)

    def _current_date(self) -> date:
        parsed = self._parse_date(self._entry_raw())
        return parsed if parsed else date.today()

    def set_today(self, offset_days: int):
        target = date.today()
        if offset_days:
            settings = AppSettings.load()
            target = increment_date(
                target, offset_days, settings.include_saturday, settings.include_sunday
            )
        self._set_entry_value(target.isoformat())

    def adjust(self, delta: int):
        settings = AppSettings.load()
        new_value = increment_date(
            self._current_date(), delta, settings.include_saturday, settings.include_sunday
        )
        self._set_entry_value(new_value.isoformat())

    def clear(self):
        self._set_entry_value("")

    def save(self):
        raw = self._entry_raw()
        if raw:
            parsed = self._parse_date(raw)
            if not parsed:
                return
            self.result = parsed.isoformat()
        else:
            self.result = None
        self.destroy()

    def cancel(self):
        self.result = "__cancel__"
        self.destroy()


class InlinePriorityDialog(ctk.CTkToplevel):
    """Popup priority editor using same factors as full item editor."""

    def __init__(self, parent, item):
        super().__init__(parent)
        self.title(f"Priority Factors (P:{item.priority_score})")
        self.geometry("430x330")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # ESD-A1 -- the same two lines InlineDateDialog took for ESD-F1, for
        # the same reason: ``tkinter.Toplevel.__init__`` registers
        # WM_DELETE_WINDOW against the widget's own ``destroy``
        # (tkinter/__init__.py:2701), so the title-bar close button tore this
        # window down without passing through ``cancel`` and left the default
        # standing. Here the default was None while all three consumers guard
        # on ``== "__cancel__"`` and then subscript, so a dismissal reached
        # ``None["importance"]`` -- a TypeError raised inside a Tk callback,
        # where the user sees nothing at all (``today.py::edit_priority_inline``
        # and its two siblings in upcoming.py and all_items.py).
        #
        # Fixed one batch after its sibling, which is the shape P5 warns about:
        # the pattern applied to some instances of a class and not others.
        # Spec:  docs/spec_2026-12-05_editor_start_date_modal.md#esd-a1
        # Tests: tests/test_inline_priority_dismissal.py
        self.result = "__cancel__"
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.item = item

        form = ctk.CTkFrame(self)
        form.pack(fill="both", expand=True, padx=12, pady=12)

        importance_values = [f"{k} ({v})" for k, v in PriorityFactors.IMPORTANCE.items()]
        urgency_values = [f"{k} ({v})" for k, v in PriorityFactors.URGENCY.items()]
        size_values = [f"{k} ({v})" for k, v in PriorityFactors.SIZE.items()]
        value_values = [f"{k} ({v})" for k, v in PriorityFactors.VALUE.items()]

        self.importance_var = ctk.StringVar(value=self._label_for(PriorityFactors.IMPORTANCE, item.importance))
        self.urgency_var = ctk.StringVar(value=self._label_for(PriorityFactors.URGENCY, item.urgency))
        self.size_var = ctk.StringVar(value=self._label_for(PriorityFactors.SIZE, item.size))
        self.value_var = ctk.StringVar(value=self._label_for(PriorityFactors.VALUE, item.value))

        self._combo_row(form, 0, "Importance:", importance_values, self.importance_var)
        self._combo_row(form, 1, "Urgency:", urgency_values, self.urgency_var)
        self._combo_row(form, 2, "Effort-Cost:", size_values, self.size_var)
        self._combo_row(form, 3, "Value:", value_values, self.value_var)

        score_box = ctk.CTkFrame(form)
        score_box.grid(row=4, column=0, columnspan=2, sticky="ew", padx=8, pady=(14, 8))
        ctk.CTkLabel(score_box, text="Priority Score:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=8, pady=8)
        self.score_label = ctk.CTkLabel(score_box, text="")
        self.score_label.pack(side="left", padx=8, pady=8)
        self.update_score()

        actions = ctk.CTkFrame(form, fg_color="transparent")
        actions.grid(row=5, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
        ctk.CTkButton(actions, text="Save", width=90, **button_style("primary"), command=self.save).pack(side="right", padx=4)
        ctk.CTkButton(actions, text="Cancel", width=90, **button_style("secondary"), command=self.cancel).pack(side="right", padx=4)

    def _combo_row(self, parent, row: int, label: str, values: list[str], var: ctk.StringVar):
        ctk.CTkLabel(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=5)
        combo = ctk.CTkComboBox(
            parent, values=values, variable=var, width=220, command=lambda _v: self.update_score()
        )
        combo.grid(row=row, column=1, sticky="w", padx=8, pady=5)

    def _label_for(self, mapping: dict[str, int], value: Optional[int]) -> str:
        if value is None:
            return ""
        for k, v in mapping.items():
            if v == value:
                return f"{k} ({v})"
        return ""

    def _value_from(self, raw: str) -> Optional[int]:
        if not raw:
            return None
        try:
            return int(raw.split("(")[-1].replace(")", "").strip())
        except ValueError:
            return None

    def update_score(self):
        i = self._value_from(self.importance_var.get()) or 0
        u = self._value_from(self.urgency_var.get()) or 0
        s = self._value_from(self.size_var.get()) or 0
        v = self._value_from(self.value_var.get()) or 0
        # PRI-M2.5/PRI-M2.6: the score and its label come from the model, so
        # this popup cannot disagree with the Item Editor or with the stored
        # row about either the product or the cap.
        self.score_label.configure(text=priority_score_label(i, u, s, v))

    def save(self):
        self.result = {
            "importance": self._value_from(self.importance_var.get()),
            "urgency": self._value_from(self.urgency_var.get()),
            "size": self._value_from(self.size_var.get()),
            "value": self._value_from(self.value_var.get()),
        }
        self.destroy()

    def cancel(self):
        self.result = "__cancel__"
        self.destroy()
