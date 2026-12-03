"""One long text field of the Item Editor, in a window of its own.

Purpose: TPO-M2 — give Description or Next Action a resizable window with
         nothing else in it, for reading and editing a field that does not fit
         the editor's left column.
Spec:    docs/spec_2026-12-03_editor_text_panels.md#3-tpo--either-field-in-its-own-window
Tests:   tests/test_item_editor_text_panels.py::test_tpom2_the_pop_out_opens_with_the_fields_current_text_and_names_the_field
         tests/test_item_editor_text_panels.py::test_tpom3_the_pop_out_writes_nothing_to_the_database
         tests/test_item_editor_text_panels.py::test_tpom6_the_pop_out_size_is_saved_on_close_and_used_on_the_next_open

This window knows nothing about action items, the database or the editor's
fields. It holds a string, reports changes to ``on_change`` and its closing to
``on_close``, and that is the whole of it (TPO-M3: the editor keeps one save
path, and this is not it). ``NextActionWindow`` in ``timer_window_dialogs.py``
is the same idea with the opposite contract -- it calls
``update_action_item`` itself -- which is right for the timer, whose item
always has a row, and wrong here, where the editor may be holding an item that
has never been saved.
"""

from __future__ import annotations

import re
import tkinter as tk

import customtkinter as ctk

from ..theme import button_style

# The smallest the window can be dragged to, and the floor below which a
# measured size is not written back to settings.
MIN_POPOUT_WIDTH = 360
MIN_POPOUT_HEIGHT = 240

# What the title says when the item has no title yet, matching the editor's own
# window title for a new item.
UNTITLED = "New Action Item"

_GEOMETRY = re.compile(r"^(\d+)x(\d+)")


def size_from_geometry(spec: str):
    """``(width, height)`` from a Tk geometry string, or None.

    Read from ``wm geometry`` rather than ``winfo_width``/``winfo_height``
    because those report 1 for a window that is not mapped -- every window in
    the test suite, and a window being torn down. Persisting 1x1 would hand the
    next open a window too small to see.
    """
    match = _GEOMETRY.match(str(spec or ""))
    if not match:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    if width < MIN_POPOUT_WIDTH or height < MIN_POPOUT_HEIGHT:
        return None
    return width, height


class TextPopoutWindow(ctk.CTkToplevel):
    """A single text field, popped out of the Item Editor."""

    def __init__(self, parent, field_label: str, item_title: str,
                 initial_text: str = "", on_change=None, on_close=None,
                 settings=None):
        super().__init__(parent)
        self.field_label = field_label
        self.on_change = on_change
        self.on_close = on_close
        self.settings = settings
        self._closed = False

        self.title(f"{field_label} — {(item_title or '').strip() or UNTITLED}")
        self.minsize(MIN_POPOUT_WIDTH, MIN_POPOUT_HEIGHT)
        self.resizable(True, True)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._apply_initial_geometry(parent)
        self._build(initial_text)

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.transient(parent)
        self._lift_quietly()

    # ------------------------------------------------------------- geometry
    def _apply_initial_geometry(self, parent) -> None:
        """Open at the stored size, centred on the editor it came from.

        Centred rather than at a stored position: this window belongs to one
        editor window, and a position saved from a previous session would put
        it anywhere but over that editor.
        """
        width = int(getattr(self.settings, "item_editor_popout_width", 720) or 720)
        height = int(getattr(self.settings, "item_editor_popout_height", 600) or 600)
        width = max(MIN_POPOUT_WIDTH, width)
        height = max(MIN_POPOUT_HEIGHT, height)
        try:
            parent.update_idletasks()
            x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
            self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        except tk.TclError:
            self.geometry(f"{width}x{height}")

    def _lift_quietly(self) -> None:
        """Bring the window forward, tolerating one that is not on screen."""
        try:
            if self.winfo_viewable():
                self.lift()
                self.focus_force()
                self.text.focus_set()
        except tk.TclError:
            pass

    # --------------------------------------------------------------- widgets
    def _build(self, initial_text: str) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)

        self.text = ctk.CTkTextbox(frame, wrap="word")
        self.text.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 5))
        if initial_text:
            self.text.insert("1.0", initial_text)

        # KeyRelease and Paste cover ordinary editing; the editor also pulls
        # from here before it reads the field for real work, so a change this
        # misses (a text drag, a platform edit menu) still cannot be lost.
        self.text.bind("<KeyRelease>", self._changed)
        self.text.bind("<<Paste>>", self._changed)

        self.done_button = ctk.CTkButton(
            frame, text="Done", width=100, command=self.close,
            **button_style("primary"),
        )
        self.done_button.grid(row=1, column=0, sticky="e", padx=10, pady=(0, 10))

    # ----------------------------------------------------------------- text
    def current_text(self) -> str:
        """What is in the box now, without the trailing newline Tk adds."""
        try:
            return self.text.get("1.0", "end-1c")
        except tk.TclError:
            return ""

    def set_text(self, value: str) -> None:
        """Replace the contents (TPO-M5: the editor reloaded this field)."""
        try:
            self.text.delete("1.0", "end")
            if value:
                self.text.insert("1.0", value)
        except tk.TclError:
            pass

    def _changed(self, _event=None) -> None:
        if self.on_change is not None:
            self.on_change(self.current_text())

    # ---------------------------------------------------------------- close
    def close(self) -> None:
        """Report the final text, remember the size, and go.

        Guarded against running twice: the Done button and the window manager's
        close both arrive here, and the second one would call ``on_close`` on an
        editor that has already re-enabled its inline box.
        """
        if self._closed:
            return
        self._closed = True
        self._persist_size()
        if self.on_close is not None:
            self.on_close(self.current_text())
        try:
            self.destroy()
        except tk.TclError:
            pass

    def _persist_size(self) -> None:
        if self.settings is None:
            return
        try:
            size = size_from_geometry(self.geometry())
        except tk.TclError:
            return
        if size is None:
            return
        self.settings.item_editor_popout_width = size[0]
        self.settings.item_editor_popout_height = size[1]
        self.settings.save()
