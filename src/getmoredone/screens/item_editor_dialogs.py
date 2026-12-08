"""Supporting dialog classes extracted from item_editor.py."""

from __future__ import annotations

import calendar
import logging
import re
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import customtkinter as ctk
from tkinter import filedialog, messagebox

from ..app_settings import AppSettings
from ..priority_levels import level_cell_fill
from .priority_cell import build_level_cell, score_text
from ..color_contrast import pick_text_color
from ..models import ActionItem, ItemLink, Status
from ..paths import app_data_dir_path
from ..theme import button_style, combo_box_style, semantic_colors, status_text_color
from .segment_color_utils import load_latest_lineage_color_maps, resolve_lineage_colors
from .title_format import split_action_item_title
from ..weekly_tactic import parent_of
from .item_editor_confirm_dialogs import DeleteChildrenWarningDialog, DeleteConfirmDialog
from .item_editor_note_dialogs import CreateNoteDialog, LinkNoteDialog
from .item_editor_weekly_tactic_dialog import SetWeeklyTacticDialog

if TYPE_CHECKING:
    from ..db_manager import DatabaseManager
    from ..vps_manager import VPSManager


def _get_weekly_debug_logger() -> logging.Logger:
    logger = logging.getLogger("getmoredone.weekly_tactic")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    log_path = app_data_dir_path() / "weekly_tactic_debug.log"
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


#: The pickers' Priority column, unchanged from before PRC-M3 so the header
#: above it still lines up.
PICKER_SCORE_CELL_WIDTH_PX = 70


def _priority_cell(dialog, frame, item, row_text: str) -> None:
    """One picker row's Priority cell, coloured by its level.

    Purpose: PRC-M3 (PCC-A1) -- the score is colour-coded on the five list
             screens and the Plan, and was plain here.
    Tests:   tests/test_priority_level_colors.py::test_prcm3_a_picker_row_draws_the_level_colour

    Settings are read once per dialog, the user's own Priority Colours.
    """
    settings = getattr(dialog, "_priority_settings", None)
    if settings is None:
        settings = AppSettings.load()
        dialog._priority_settings = settings
    outer, _label = build_level_cell(
        frame, level_cell_fill(settings, item), score_text(item.priority_score),
        PICKER_SCORE_CELL_WIDTH_PX, row_text, None,
    )
    outer.grid(row=0, column=1, padx=5, pady=5)


class ShowRelatedDialog(ctk.CTkToplevel):
    """Dialog for showing related items (parent and children)."""

    def __init__(self, parent, db_manager: 'DatabaseManager', current_item_id: str, current_title: str, vps_manager=None, on_close_callback=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.current_item_id = current_item_id
        self.current_title = current_title
        self.vps_manager = vps_manager
        self.on_close_callback = on_close_callback
        self.palette = semantic_colors()

        self.title(f"Related Items: {current_title}")
        self.geometry("900x700")

        # Create UI
        self.create_ui()

        # Load related items
        self.refresh()

        # Make dialog modal
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.center_on_parent()

    def create_ui(self):
        """Create the UI components."""
        # Header
        header_frame = ctk.CTkFrame(self)
        header_frame.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(
            header_frame,
            text=f"Related Items: {self.current_title}",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(side="left", padx=10, pady=10)

        # Scrollable frame for related items list
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        # Button frame
        btn_frame = ctk.CTkFrame(self)
        btn_frame.pack(fill="x", padx=10, pady=10)

        btn_close = ctk.CTkButton(
            btn_frame, text="Close", command=self.destroy, width=100, **button_style("secondary"))
        btn_close.pack(side="right", padx=5)

    def refresh(self):
        """Refresh the list of related items (parent and children)."""
        # Clear current list
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        current_row = 0

        # Get current item to check for parent
        current_item = self.db_manager.get_action_item(self.current_item_id)

        # Show parent section if exists
        #
        # WTP-M4.5 — from ``parent_of``, so a week-filed item's PARENT ITEM is
        # its Weekly Tactic. CHILD ITEMS below needs no change: it reads
        # ``get_children``, which answers for a tactic as of WTP-M2.
        # Spec:  docs/spec_2026-11-08_weekly_tactic_as_parent.md#wtp-m4
        # Tests: tests/test_weekly_tactic_parent.py::test_wtpm45_hierarchy_dialog_shows_the_tactic_as_parent
        parent_link = parent_of(current_item) if current_item else None
        if parent_link:
            parent_item = self.db_manager.get_action_item(parent_link)
            if parent_item:
                # Parent section header
                parent_header = ctk.CTkFrame(
                    self.scroll_frame, fg_color=self.palette["primary"])
                parent_header.grid(row=current_row, column=0,
                                   sticky="ew", pady=(0, 5), padx=5)
                ctk.CTkLabel(
                    parent_header,
                    text="PARENT ITEM",
                    font=ctk.CTkFont(size=14, weight="bold"),
                    text_color=self.palette["on_primary"]
                ).pack(pady=5)
                current_row += 1

                # Create header row for parent
                self.create_header_row(current_row)
                current_row += 1

                # Display parent
                self.create_item_row(parent_item, current_row)
                current_row += 1

                # Add spacing
                ctk.CTkLabel(self.scroll_frame, text="").grid(
                    row=current_row, column=0, pady=10)
                current_row += 1

        # Get children
        children = self.db_manager.get_children(self.current_item_id)

        # Show children section
        if children:
            # Children section header
            children_header = ctk.CTkFrame(
                self.scroll_frame, fg_color=self.palette["primary"])
            children_header.grid(row=current_row, column=0,
                                 sticky="ew", pady=(0, 5), padx=5)
            ctk.CTkLabel(
                children_header,
                text="CHILD ITEMS",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=self.palette["on_primary"]
            ).pack(pady=5)
            current_row += 1

            # Create header row for children
            self.create_header_row(current_row)
            current_row += 1

            # Display each child
            for child in children:
                self.create_item_row(child, current_row)
                current_row += 1
        else:
            # Only show "no children" message if there's also no parent.
            #
            # WTP-M4.5 — ``parent_link``, not ``current_item.parent_id``. This
            # is the second reader of parenthood in this method, and while it
            # read the column a week-filed item with no children rendered
            # "No related items found" immediately below the PARENT ITEM
            # section that had just been drawn for it.
            if not parent_link:
                ctk.CTkLabel(
                    self.scroll_frame,
                    text="No related items found",
                    font=ctk.CTkFont(size=14),
                    text_color=self.palette["body_text"],
                ).grid(row=current_row, column=0, pady=20)
            elif current_row > 0:
                # There is a parent but no children
                children_header = ctk.CTkFrame(
                    self.scroll_frame, fg_color=self.palette["primary"])
                children_header.grid(
                    row=current_row, column=0, sticky="ew", pady=(0, 5), padx=5)
                ctk.CTkLabel(
                    children_header,
                    text="CHILD ITEMS",
                    font=ctk.CTkFont(size=14, weight="bold"),
                    text_color=self.palette["on_primary"]
                ).pack(pady=5)
                current_row += 1

                ctk.CTkLabel(
                    self.scroll_frame,
                    text="No child items found",
                    font=ctk.CTkFont(size=12),
                    text_color=self.palette["body_text"],
                ).grid(row=current_row, column=0, pady=10)

    def create_header_row(self, row: int):
        """Create a header row for items."""
        header_frame = ctk.CTkFrame(self.scroll_frame, fg_color=self.palette["surface_subtle"])
        header_frame.grid(row=row, column=0, sticky="ew", pady=(0, 5), padx=5)
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header_frame,
            text="Immediate Step (Who)",
            anchor="w",
            font=ctk.CTkFont(weight="bold"),
            text_color=self.palette["body_text"],
        ).grid(
            row=0, column=0, sticky="w", padx=10, pady=5
        )
        ctk.CTkLabel(header_frame, text="Priority", width=PICKER_SCORE_CELL_WIDTH_PX, font=ctk.CTkFont(weight="bold"), text_color=self.palette["body_text"]).grid(
            row=0, column=1, padx=5, pady=5
        )
        ctk.CTkLabel(header_frame, text="Due Date", width=110, font=ctk.CTkFont(weight="bold"), text_color=self.palette["body_text"]).grid(
            row=0, column=2, padx=5, pady=5
        )
        ctk.CTkLabel(header_frame, text="Status", width=80, font=ctk.CTkFont(weight="bold"), text_color=self.palette["body_text"]).grid(
            row=0, column=3, padx=5, pady=5
        )
        ctk.CTkLabel(header_frame, text="Actions", width=80, font=ctk.CTkFont(weight="bold"), text_color=self.palette["body_text"]).grid(
            row=0, column=4, padx=5, pady=5
        )

    def create_item_row(self, item: ActionItem, row: int):
        """Create a row for an item (parent or child)."""
        frame = ctk.CTkFrame(self.scroll_frame)
        frame.grid(row=row, column=0, sticky="ew", pady=2, padx=5)
        frame.grid_columnconfigure(0, weight=1)

        # Title and who
        info_text = f"{item.title}"
        if item.who:
            info_text += f" ({item.who})"

        title_label = ctk.CTkLabel(
            frame,
            text=info_text,
            anchor="w",
            font=ctk.CTkFont(size=12),
            text_color=self.palette["body_text"],
        )
        title_label.grid(row=0, column=0, sticky="w", padx=10, pady=5)

        # Priority -- PRC-M3 (PCC-A1): the level colour the list screens draw.
        _priority_cell(self, frame, item, self.palette["body_text"])

        # Due date
        due_text = item.due_date if item.due_date else "-"
        due_label = ctk.CTkLabel(frame, text=due_text, width=110, text_color=self.palette["body_text"])
        due_label.grid(row=0, column=2, padx=5, pady=5)

        # Status
        status_label = ctk.CTkLabel(
            frame,
            text=item.status.capitalize(),
            width=80,
            text_color=self.palette["success_strong"] if item.status == "completed" else self.palette["body_text"]
        )
        status_label.grid(row=0, column=3, padx=5, pady=5)

        # Edit button
        btn_edit = ctk.CTkButton(
            frame,
            text="Edit",
            width=80,
            command=lambda: self.edit_item(item.id),
            **button_style("secondary"),
        )
        btn_edit.grid(row=0, column=4, padx=5, pady=5)

    def edit_item(self, item_id: str):
        """Open editor for an item."""
        from .item_editor import ItemEditorDialog

        # Close this dialog
        self.destroy()
        # Open editor for the item
        ItemEditorDialog(self.master, self.db_manager, item_id,
                         vps_manager=self.vps_manager, on_close_callback=self.on_close_callback)

    def center_on_parent(self):
        """Center the dialog on the parent window."""
        self.update_idletasks()

        # Get dialog dimensions
        dialog_width = 900
        dialog_height = 700

        # Get parent window position
        parent_x = self.master.winfo_rootx()
        parent_y = self.master.winfo_rooty()
        parent_width = self.master.winfo_width()
        parent_height = self.master.winfo_height()

        # Calculate center position
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2

        # Ensure not off-screen
        x = max(0, x)
        y = max(0, y)

        self.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")


def matches_parent_search(item: ActionItem, query: str) -> bool:
    """Does ``item`` match the Set Parent search box's text?

    Purpose: SPD-M2 -- substring, case-insensitive, over the two fields the
             row actually renders (``title`` and ``who``, the ``info_text``
             in ``SetParentDialog.create_item_row``). A blank query matches
             everything, so the unfiltered list is this function's answer too
             and ``refresh`` needs no second code path.
    Spec:    docs/spec_2026-12-05_set_parent_dialog_empty.md
    Tests:   tests/test_set_parent_dialog.py

    Pure, so the matching rule is asserted without building a window.
    """
    needle = query.strip().lower()
    if not needle:
        return True
    haystack = f"{item.title or ''} {item.who or ''}".lower()
    return needle in haystack


def matches_parent_status(item: ActionItem, choice: str) -> bool:
    """Does ``item`` pass the Set Parent status filter set to ``choice``?

    Purpose: SPF-M3 -- a member of ``Status.ALL`` matches that status exactly;
             anything else matches every status, which is how the ``"all"``
             sentinel is spelled.
    Spec:    docs/spec_2026-12-07_set_parent_status_filter.md
    Tests:   tests/test_set_parent_dialog.py

    The widening fallback is SPF-D4. The only non-member the combo can produce
    is ``"all"``, and a value that narrowed to nothing would look exactly like
    an empty database on screen, which is the failure this dialog already had
    once (SPD-M1). Pure, so the rule is asserted without building a window.
    """
    if choice in Status.ALL:
        return item.status == choice
    return True


class SetParentDialog(ctk.CTkToplevel):
    """Dialog for selecting a parent item."""

    def __init__(self, parent, db_manager: 'DatabaseManager', current_item_id: str, current_item_title: str, vps_manager=None, on_close_callback=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.current_item_id = current_item_id
        self.current_item_title = current_item_title
        self.parent_dialog = parent
        self.vps_manager = vps_manager
        self.on_close_callback = on_close_callback
        # SPD-M1 -- ShowRelatedDialog above sets this; this class did not, and
        # ``refresh`` reads ``self.palette["surface_subtle"]`` on its first
        # line of drawing. The AttributeError unwound out of the ``refresh``
        # that ``__init__`` ends with, after ``create_ui`` had already drawn
        # the header and Cancel, so the dialog stood on screen with an empty
        # list and no error (P5 -- the sibling was hardened, this one was not).
        self.palette = semantic_colors()
        # SPD-M2 -- live filter over the candidate list. Same idiom as
        # ``LinkProjectActionItemsDialog``: the var is built here, before
        # ``create_ui``, and its trace calls the same ``refresh`` the
        # constructor calls.
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_args: self.refresh())
        # SPF-M1/M2 -- the status filter, defaulting to Open. One list,
        # read from the model and used both for the combo's values and for
        # the guard below (SPF-D2). A trace rather than the combo's
        # ``command`` (SPF-D7), so the var is the one source of truth and the
        # same idiom as the search box above.
        self._status_choices = list(Status.ALL) + ["all"]
        self.status_var = ctk.StringVar(value=Status.DEFAULT_VISIBLE[0])
        self.status_var.trace_add("write", lambda *_args: self._status_changed())

        self.title(f"Set Parent for: {current_item_title}")
        self.geometry("900x600")

        # Create UI
        self.create_ui()

        # Load available parents
        self.refresh()

        # Make dialog modal
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.center_on_parent()

    def create_ui(self):
        """Create the UI components."""
        # Header
        header_frame = ctk.CTkFrame(self)
        header_frame.pack(fill="x", padx=10, pady=10)

        # SPD-M2 -- the search box. ``get_all_items`` returns every item of
        # every status, so without this the dialog is a scroll hunt once there
        # are more than a handful.
        self.search_entry = ctk.CTkEntry(
            header_frame,
            textvariable=self.search_var,
            width=260,
            placeholder_text="Search items...",
        )
        self.search_entry.pack(side="right", padx=10, pady=10)

        # SPF-M1/M2 -- the status choices come from the model, not a third
        # hand-typed copy: all_items.py and hierarchical.py each type the
        # vocabulary out and have already drifted apart (SPF-A1).
        #
        # ``readonly`` because the default state is NORMAL and the var is
        # bound as the inner entry's textvariable, so a plain combo can be
        # typed into: "compl" is in no vocabulary, matches every status, and
        # leaves the box reading one thing while the list shows another
        # (SPF-D8, the repo idiom at vision_elements.py:66).
        self.status_combo = ctk.CTkComboBox(
            header_frame,
            values=self._status_choices,
            variable=self.status_var,
            width=120,
            state="readonly",
            **combo_box_style(),
        )
        self.status_combo.pack(side="right", padx=(10, 0), pady=10)
        ctk.CTkLabel(header_frame, text="Status:").pack(
            side="right", padx=(10, 5), pady=10)

        # Packed last on purpose (SPF-D9): pack fills earlier-packed children
        # first, so whoever is packed last is what a narrow header starves.
        # With the title first, a long Immediate Step clipped the Status box
        # off the row -- the control this change exists to add.
        ctk.CTkLabel(
            header_frame,
            text=f"Select Parent for: {self.current_item_title}",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(side="left", padx=10, pady=10)

        # Scrollable frame for item list
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        # Button frame
        btn_frame = ctk.CTkFrame(self)
        btn_frame.pack(fill="x", padx=10, pady=10)

        btn_close = ctk.CTkButton(
            btn_frame, text="Cancel", command=self.destroy, width=100)
        btn_close.pack(side="right", padx=5)

    def _status_changed(self):
        """Redraw for a real choice, and ignore the dropdown's blank write.

        Purpose: SPF-D7 -- ``CTkComboBox._dropdown_callback`` clears the
                 entry's text and then inserts the chosen value, and that
                 entry's ``textvariable`` is ``status_var``, so one selection
                 writes the var twice: first ``""``, then the choice. Ungated,
                 that first write rebuilds the list with no status filter at
                 all -- the widest list the dialog can draw -- and throws it
                 away.
        Spec:    docs/spec_2026-12-07_set_parent_status_filter.md
        Tests:   tests/test_set_parent_dialog.py

        The combo is ``readonly``, so a value outside ``_status_choices``
        cannot be typed in; this returns rather than redrawing for one, which
        leaves the list as it was instead of widening it.
        """
        if self.status_var.get() not in self._status_choices:
            return
        self.refresh()

    def refresh(self):
        """Refresh the list of available parent items."""
        # Clear current list
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        # Get all items
        all_items = self.db_manager.get_all_items(
            sort_by="priority_score", sort_desc=True)

        # Get descendants of current item (to prevent circular references)
        descendants = self.db_manager.get_subtree(self.current_item_id)
        descendant_ids = {item.id for item in descendants}

        # Filter out current item and its descendants
        available_items = [
            item for item in all_items
            if item.id != self.current_item_id and item.id not in descendant_ids
        ]

        # SPF-M6 -- the status filter and the search box both narrow the
        # candidates, in Python and at one site (SPF-D3), and neither touches
        # the No Parent row below: clearing the parent is an action, not a
        # record anyone searches for or gives a status to.
        status_choice = self.status_var.get()
        status_items = [
            item for item in available_items
            if matches_parent_status(item, status_choice)
        ]

        # SPD-M2 -- the search box narrows what the status filter left.
        search_text = self.search_var.get().strip()
        matching_items = [
            item for item in status_items
            if matches_parent_search(item, search_text)
        ]

        # Create header row
        header_frame = ctk.CTkFrame(self.scroll_frame, fg_color=self.palette["surface_subtle"])
        header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5), padx=5)
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header_frame, text="Immediate Step (Who)", anchor="w", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w", padx=10, pady=5
        )
        ctk.CTkLabel(header_frame, text="Priority", width=PICKER_SCORE_CELL_WIDTH_PX, font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=1, padx=5, pady=5
        )
        ctk.CTkLabel(header_frame, text="Due Date", width=110, font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=2, padx=5, pady=5
        )
        ctk.CTkLabel(header_frame, text="Status", width=80, font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=3, padx=5, pady=5
        )
        ctk.CTkLabel(header_frame, text="Actions", width=100, font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=4, padx=5, pady=5
        )

        # Add "No Parent" option as first row
        row = 1
        no_parent_frame = ctk.CTkFrame(self.scroll_frame, fg_color=self.palette["surface_subtle"])
        no_parent_frame.grid(row=row, column=0, sticky="ew", pady=2, padx=5)
        no_parent_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            no_parent_frame,
            text="[No Parent - Make this a root item]",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=status_text_color("info")
        ).grid(row=0, column=0, sticky="w", padx=10, pady=5, columnspan=4)

        btn_clear = ctk.CTkButton(
            no_parent_frame,
            text="Clear Parent",
            width=100,
            command=self.clear_parent,
            **button_style("danger"),
        )
        btn_clear.grid(row=0, column=4, padx=5, pady=5)
        row += 1

        # Display each matching item.
        #
        # SPD-M3/SPF-M7 -- three empty states, not one. "No available parent
        # items found" under a search box reads as "this database has nothing
        # to pick", which is a different thing from "your text matched
        # nothing" and sends the user looking for the wrong fault. The status
        # filter adds a third cause, and it is named before the search one
        # (SPF-D5): its default is the one the user did not type, while their
        # search text is in front of them.
        if not matching_items:
            if not available_items:
                message = "No available parent items found"
            elif not status_items:
                message = f"No {status_choice} items to pick from"
            else:
                message = f"No items match '{search_text}'"
            ctk.CTkLabel(
                self.scroll_frame,
                text=message,
                font=ctk.CTkFont(size=14)
            ).grid(row=row, column=0, pady=20)
            return

        for item in matching_items:
            self.create_item_row(item, row)
            row += 1

    def create_item_row(self, item: ActionItem, row: int):
        """Create a row for a potential parent item."""
        frame = ctk.CTkFrame(self.scroll_frame)
        frame.grid(row=row, column=0, sticky="ew", pady=2, padx=5)
        frame.grid_columnconfigure(0, weight=1)

        # Title and who
        info_text = f"{item.title}"
        if item.who:
            info_text += f" ({item.who})"

        title_label = ctk.CTkLabel(
            frame,
            text=info_text,
            anchor="w",
            font=ctk.CTkFont(size=12)
        )
        title_label.grid(row=0, column=0, sticky="w", padx=10, pady=5)

        # Priority -- PRC-M3 (PCC-A1): the level colour the list screens draw.
        _priority_cell(self, frame, item, self.palette["body_text"])

        # Due date
        due_text = item.due_date if item.due_date else "-"
        due_label = ctk.CTkLabel(frame, text=due_text, width=110)
        due_label.grid(row=0, column=2, padx=5, pady=5)

        # Status
        status_label = ctk.CTkLabel(
            frame,
            text=item.status.capitalize(),
            width=80,
            text_color=status_text_color("success") if item.status == "completed" else self.palette["body_text"]
        )
        status_label.grid(row=0, column=3, padx=5, pady=5)

        # Select button
        btn_select = ctk.CTkButton(
            frame,
            text="Select",
            width=100,
            command=lambda: self.select_parent(item.id),
            **button_style("primary"),
        )
        btn_select.grid(row=0, column=4, padx=5, pady=5)

    def select_parent(self, parent_id: str):
        """Set the selected item as parent."""
        # Get the current item and update its parent_id
        current_item = self.db_manager.get_action_item(self.current_item_id)
        if current_item:
            current_item.parent_id = parent_id
            self.db_manager.update_action_item(current_item)

        # Close this dialog
        self.destroy()
        self._reopen_parent_editor()

    def clear_parent(self):
        """Clear the parent (make this a root item)."""
        # Get the current item and clear its parent_id
        current_item = self.db_manager.get_action_item(self.current_item_id)
        if current_item:
            current_item.parent_id = None
            self.db_manager.update_action_item(current_item)

        # Close this dialog
        self.destroy()
        self._reopen_parent_editor()

    def _reopen_parent_editor(self) -> None:
        """Tear the editor behind this dialog down and open it afresh.

        TPO-M5 — this was the fifth and sixth of the routes that tear an
        ``ItemEditorDialog`` down without closing its text pop-outs, and the
        ones no search inside ``item_editor.py`` could find, because the
        destroy is called on another object from out here. It needs no guard of
        its own now: ``ItemEditorDialog.destroy`` closes them, whoever calls
        it.

        One helper rather than the two identical four-line blocks ``Select``
        and ``Clear`` each held: the duplication is how a third copy would
        come to drift again (P5 — harden the class, not the instance).

        Spec:  docs/spec_2026-12-03_editor_text_panels.md#3-tpo--either-field-in-its-own-window
        Tests: tests/test_item_editor_text_panels.py::test_tpom5_set_parent_reopening_the_editor_closes_its_pop_outs
        """
        from .item_editor import ItemEditorDialog

        editor = self.parent_dialog
        master = editor.master
        editor.destroy()
        ItemEditorDialog(master, self.db_manager, self.current_item_id,
                         vps_manager=self.vps_manager,
                         on_close_callback=self.on_close_callback)

    def center_on_parent(self):
        """Center the dialog on the parent window."""
        self.update_idletasks()

        # Get dialog dimensions
        dialog_width = 900
        dialog_height = 600

        # Get parent window position
        parent_x = self.master.winfo_rootx()
        parent_y = self.master.winfo_rooty()
        parent_width = self.master.winfo_width()
        parent_height = self.master.winfo_height()

        # Calculate center position
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2

        # Ensure not off-screen
        x = max(0, x)
        y = max(0, y)

        self.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
