"""The Item Editor's two long text fields: the divider, and the pop-outs.

Purpose: TBR/TPO — own everything about Description and Next Action that is not
         "a textbox in a grid cell": the draggable divider that re-splits their
         shared height, the Pop Out button on each, and the one rule that keeps
         a pop-out honest (the inline box stays the source of truth).
Spec:    docs/spec_2026-12-03_editor_text_panels.md
Tests:   tests/test_item_editor_text_panels.py

A mixin in its own module rather than more lines in ``item_editor.py``, which
is already near 2000 and a strong refactor candidate; it follows the existing
``item_editor_*.py`` mixin pattern (contacts, form, notes).
"""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from ..theme import button_style
from .text_popout import TextPopoutWindow
from .text_split import (
    DEFAULT_TEXT_SPLIT_RATIO,
    MIN_TEXT_HEIGHT,
    clamp_text_ratio,
    ratio_after_drag,
    weights_for_ratio,
)

# The two fields this module manages: key -> (label, the editor's widget
# attribute). Named once; the buttons, the sync and the refresh all read it, so
# a third long field would be one entry here (global rule 8).
TEXT_FIELDS = {
    "description": ("Description", "description_text"),
    "next_action": ("Next Action", "next_action_text"),
}

# The divider's own height in pixels, and the attribute the ratio is stored
# under in AppSettings.
HANDLE_HEIGHT = 6
SPLIT_SETTING = "item_editor_text_split_ratio"


class ItemEditorTextPanelsMixin:
    """Divider + pop-outs for the editor's Description and Next Action."""

    # ------------------------------------------------------------ the fields
    def init_text_panels(self) -> None:
        """Called before ``create_form`` builds the left column."""
        self.text_popouts = {}
        self._text_split_rows = {}
        self.text_split_ratio = clamp_text_ratio(
            getattr(self.app_settings, SPLIT_SETTING, DEFAULT_TEXT_SPLIT_RATIO)
        )
        self._text_drag_start_y = None
        self._text_drag_start_ratio = self.text_split_ratio
        self._text_drag_total = 0

    def create_text_field_header(self, parent, row: int, field: str) -> None:
        """The field's label and its Pop Out button, on one row (TPO-M1)."""
        label, _attr = TEXT_FIELDS[field]
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.grid(row=row, column=0, columnspan=2, sticky="ew",
                    padx=10, pady=(5, 0))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header, text=f"{label}:").grid(row=0, column=0, sticky="w")

        button = ctk.CTkButton(
            header,
            text="Pop Out",
            width=90,
            height=22,
            font=ctk.CTkFont(size=11),
            command=lambda f=field: self.open_text_popout(f),
            **button_style("secondary"),
        )
        button.grid(row=0, column=1, sticky="e")
        setattr(self, f"popout_{field}_button", button)

    # ----------------------------------------------------------- the divider
    def create_text_split_handle(self, parent, row: int) -> None:
        """The draggable divider between the two boxes (TBR-M1)."""
        self.text_split_handle = ctk.CTkFrame(
            parent, height=HANDLE_HEIGHT, corner_radius=3,
            cursor="sb_v_double_arrow", fg_color=("gray70", "gray30"),
        )
        self.text_split_handle.grid(row=row, column=0, columnspan=2,
                                    sticky="ew", padx=10, pady=2)
        self.text_split_handle.grid_propagate(False)
        self.text_split_handle.bind("<Button-1>", self._start_text_drag)
        self.text_split_handle.bind("<B1-Motion>", self._do_text_drag)
        self.text_split_handle.bind("<ButtonRelease-1>", self._end_text_drag)

    def register_text_row(self, field: str, row: int) -> None:
        """Remember which left-column grid row holds this field's box."""
        self._text_split_rows[field] = row

    def apply_text_split(self) -> None:
        """Push the ratio into the two rows' weights (TBR-M2).

        Weights, not pixel heights: a taller editor window then still grows
        both boxes, in proportion, which is what it did before this divider
        existed.
        """
        rows = getattr(self, "_text_split_rows", {})
        if len(rows) != len(TEXT_FIELDS):
            return
        upper, lower = weights_for_ratio(self.text_split_ratio)
        try:
            self.left_col.grid_rowconfigure(
                rows["description"], weight=upper, minsize=MIN_TEXT_HEIGHT)
            self.left_col.grid_rowconfigure(
                rows["next_action"], weight=lower, minsize=MIN_TEXT_HEIGHT)
        except (tk.TclError, AttributeError):
            pass

    def _text_rows_height(self) -> int:
        """The two boxes' combined height now, or 0 before they are laid out."""
        total = 0
        for _field, (_label, attr) in TEXT_FIELDS.items():
            widget = getattr(self, attr, None)
            try:
                height = widget.winfo_height() if widget is not None else 0
            except tk.TclError:
                height = 0
            total += max(0, height)
        return total if total > 2 else 0

    def _start_text_drag(self, event) -> None:
        self._text_drag_start_y = event.y_root
        self._text_drag_start_ratio = self.text_split_ratio
        self._text_drag_total = self._text_rows_height()

    def _do_text_drag(self, event) -> None:
        if self._text_drag_start_y is None:
            return
        self.text_split_ratio = ratio_after_drag(
            self._text_drag_start_ratio,
            self._text_drag_total,
            event.y_root - self._text_drag_start_y,
        )
        self.apply_text_split()

    def _end_text_drag(self, _event=None) -> None:
        self._text_drag_start_y = None
        self.persist_text_split()

    def persist_text_split(self) -> None:
        """Write the ratio back to settings (TBR-M4)."""
        settings = getattr(self, "app_settings", None)
        if settings is None or not hasattr(settings, SPLIT_SETTING):
            return
        setattr(settings, SPLIT_SETTING, self.text_split_ratio)
        settings.save()

    # ---------------------------------------------------------- the pop-outs
    def open_text_popout(self, field: str) -> None:
        """Open this field in its own window, or raise the one already open."""
        label, attr = TEXT_FIELDS[field]
        existing = self.text_popouts.get(field)
        if self._popout_alive(existing):
            existing._lift_quietly()
            return

        widget = getattr(self, attr, None)
        if widget is None:
            return
        popout = TextPopoutWindow(
            self,
            field_label=label,
            item_title=self.title_entry.get() if hasattr(self, "title_entry") else "",
            initial_text=widget.get("1.0", "end-1c"),
            on_change=lambda value, f=field: self._write_inline_text(f, value),
            on_close=lambda value, f=field: self._popout_closed(f, value),
            settings=self.app_settings,
        )
        self.text_popouts[field] = popout
        # TPO-M4 — one editable copy of one string. The inline box is read-only
        # while its pop-out is open, so neither copy can overwrite the other.
        self._set_inline_state(field, "disabled")

    def _popout_alive(self, popout) -> bool:
        """Is there a pop-out here, and is its window still real?"""
        if popout is None:
            return False
        try:
            return bool(popout.winfo_exists())
        except tk.TclError:
            return False

    def _popout_closed(self, field: str, value: str) -> None:
        self._write_inline_text(field, value)
        self._set_inline_state(field, "normal")
        self.text_popouts.pop(field, None)

    def _set_inline_state(self, field: str, state: str) -> None:
        _label, attr = TEXT_FIELDS[field]
        widget = getattr(self, attr, None)
        if widget is None:
            return
        try:
            widget.configure(state=state)
        except (tk.TclError, ValueError):
            pass

    def _write_inline_text(self, field: str, value: str) -> None:
        """Mirror the pop-out's text into the inline box (TPO-M3).

        The box is read-only while its pop-out is open, and Tk **silently
        ignores** an insert into a disabled text widget -- measured: no
        exception, no text, so the mirror would have dropped every keystroke
        and the save would have stored the pre-pop-out string. The state is
        therefore lifted for the write and put back.

        Which fields are read-only is read from ``text_popouts``, not from the
        widget: ``CTkTextbox.cget("state")`` raises ValueError (also measured),
        so asking the widget would have reported every box as editable and
        lifted nothing.
        """
        _label, attr = TEXT_FIELDS[field]
        widget = getattr(self, attr, None)
        if widget is None:
            return
        popped_out = self._popout_alive(
            getattr(self, "text_popouts", {}).get(field))
        try:
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            if value:
                widget.insert("1.0", value)
        except (tk.TclError, ValueError):
            return
        finally:
            if popped_out:
                self._set_inline_state(field, "disabled")

    def sync_text_popouts(self) -> None:
        """Pull every open pop-out's text into its inline box.

        Called by the four places that read the inline text for real work --
        the form builder, Add Subtasks, the timer-reload snapshot, and the
        Obsidian note seed -- so a change no keystroke event reported still
        reaches the save. The note seed was the one this batch first missed:
        a read site is a read site whether or not it writes to the database.
        """
        for field, popout in list(getattr(self, "text_popouts", {}).items()):
            if not self._popout_alive(popout):
                self.text_popouts.pop(field, None)
                continue
            self._write_inline_text(field, popout.current_text())

    def refresh_text_popout(self, field: str, value: str) -> None:
        """Push a reloaded field into its open pop-out (TPO-M5)."""
        popout = getattr(self, "text_popouts", {}).get(field)
        if popout is None or not self._popout_alive(popout):
            return
        popout.set_text(value or "")

    def close_text_popouts(self) -> None:
        """Sync and close every pop-out, as the editor goes (TPO-M5)."""
        for field, popout in list(getattr(self, "text_popouts", {}).items()):
            if not self._popout_alive(popout):
                self.text_popouts.pop(field, None)
                continue
            popout.close()
            self.text_popouts.pop(field, None)
