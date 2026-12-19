"""
Today view screen - shows items for today including completed ones.
"""

import customtkinter as ctk
from datetime import datetime, date
import random
import tkinter as tk
from typing import Optional, TYPE_CHECKING

from ..db_manager import DatabaseManager
from ..models import ActionItem
from ..app_settings import AppSettings
from ..priority_levels import (
    LEVEL_ANY_CRITICAL,
    fill_for_level,
    is_critical_factor,
    level_cell_fill,
    row_control_kwargs,
    row_fill,
)
from ..date_utils import increment_date
from .priority_cell import SCORE_CELL_WIDTH_PX, build_level_cell, score_text
from .segment_color_utils import resolve_segment_color_for_item
from .week_collision_notice import (
    confirm_weekly_tactic_completion,
    notify_weekly_tactic_changes,
)
from ..theme import (apply_segment_accent, button_style, celebration_colors, list_row_font,
                     overlay_transparency, semantic_colors)
from .status_notice import StatusNoticeMixin
from .inline_editors import InlineDateDialog, InlinePriorityDialog
from .item_lineage import lineage_for_item, LINEAGE_COL_CHARS
from ..utils.icon_loader import IconLoader
from .title_format import (
    split_action_item_title,
    format_column_text,
    CONTACT_COL_CHARS,
)
from .item_list_columns import (
    ToolbarWrap,
    FACTOR_CHIP_WIDTHS,
    FixedColumn,
    ItemListLayout,
    TextColumn,
    factors_column,
    timer_column,
)

if TYPE_CHECKING:
    from ..app import GetMoreDoneApp

#: How long the completion confetti falls, and the time between its frames.
CONFETTI_SECONDS = 3.0
CONFETTI_FRAME_MS = 35


def confetti_frames() -> int:
    """Frames in one confetti run: ``CONFETTI_SECONDS`` at ``CONFETTI_FRAME_MS``."""
    return round(CONFETTI_SECONDS * 1000 / CONFETTI_FRAME_MS)


class TodayScreen(StatusNoticeMixin, ctk.CTkFrame):
    """Screen showing today's items (start <= today), including completed items."""

    # Width of column 0 (drag grip + checkbox on open rows, badge on completed
    # rows). Header spacer and every row share this so columns stay aligned.
    COL0_WIDTH = 56

    # Minimum upward travel (pixels) of a grip drag that counts as "drag to top"
    # rather than an accidental click.
    PIN_DRAG_THRESHOLD = 12
    #: AWA2-M1 (AWA-A4): the grip writes ``today_pin_rank``, the order of the
    #: Today screen. A subclass that lists something else turns it off, so a
    #: drag there does not re-order Today.
    PIN_DRAG_ENABLED = True

    # AWA-M6 — the three seams a subclass needs to reuse this screen's list
    # without reimplementing it. Everything in ``load_items`` and
    # ``create_item_row`` works on any list of ActionItem; only the empty-state
    # wording, the stored column widths, and the toolbar are about *today*.
    #
    # Purpose: let a panel filtered by something other than today's date reuse
    #          the row builder, the open/completed split and every row
    #          behaviour, by overriding three names instead of copying 450
    #          lines.
    # Spec:    docs/spec_2026-11-07_ape_week_actions.md#awa-m6
    # Tests:   tests/test_ape_week_actions.py::test_awam61_today_exposes_the_seam
    EMPTY_TEXT = "No items for today"
    COLUMN_PREFIX = "today"

    def __init__(self, parent, db_manager: DatabaseManager, app: 'GetMoreDoneApp'):
        super().__init__(parent)
        self.db_manager = db_manager
        self.app = app
        self.settings = AppSettings.load()
        self.segment_colors_by_id = {}
        self.segment_colors_by_name = {}
        self._parent_segment_cache = {}
        self._ape_segment_cache = {}
        self._ape_lineage_cache = {}
        self._week_action_segment_cache = {}
        self._item_lineage_cache = {}
        self._completion_badge_image = None
        self._confetti_overlay = None
        # Drag-to-top (pin) state for the Today list
        self._pin_drag_item_id = None
        self._pin_drag_start_y = None
        # Track column visibility state (use setting)
        self.columns_expanded = self.settings.default_columns_expanded
        self.show_top_3_only = False  # Track Top 3 mode
        self.search_query = ""  # Track search query
        self.palette = semantic_colors()
        # LSR-M1/M2, LSR2: every text column stretches with the list and
        # takes a drag divider; the checkbox, chips and Timer hold their size.
        self.layout = ItemListLayout(
            self, self.settings, self.COLUMN_PREFIX, first_col=1,
            columns=(TextColumn("start", 5, "Start"),
                     TextColumn("due", 6, "Due"),
                     TextColumn("pri", 7, "Pri", SCORE_CELL_WIDTH_PX),
                     TextColumn("time", 8, "Time")))
        self.resizer = self.layout.resizer
        self._set_list_columns()

        self.grid_columnconfigure(0, weight=1)
        # Row 0 = toolbar, row 1 = pinned column header, row 2 = scrolling list
        self.grid_rowconfigure(2, weight=1)

        # Header
        self._build_toolbar(self)

        # Pinned column-header row (does not scroll with the list)
        self.column_header = None
        self._header_title_label = None

        # Scrollable frame for items
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.grid(
            row=2, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.scroll_frame.grid_columnconfigure(0, weight=1)
        self.layout.bind(self.scroll_frame)

        # MOD-M1: the notice line. This screen reports no errors of its own,
        # but every save here runs through notify_weekly_tactic_changes, and a
        # refused week or a cascade's new records are reported on the line of
        # the screen that saved -- which means the screen must have one.
        self.create_status_line(
            row=4, column=0, sticky="ew", padx=12, pady=(0, 8))

        # Build the pinned header, then load items
        self._build_column_header()
        self.load_items()

    def _build_toolbar(self, parent):
        """Build row 0: the title and Today's own six controls.

        Purpose: the one part of this screen that is about *today* rather than
                 about a list of Action Items. A subclass overrides this alone
                 to put its own controls above the inherited list.
        Spec:    docs/spec_2026-11-07_ape_week_actions.md#awa-m6
        Tests:   tests/test_ape_week_actions.py::test_awam62_today_toolbar_unchanged
        """
        header_frame = ctk.CTkFrame(parent, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))
        self.toolbar_frame = header_frame

        ctk.CTkLabel(
            header_frame,
            text="Today's Items",
            font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        # Search entry
        self.search_entry = ctk.CTkEntry(
            header_frame,
            placeholder_text="Search title, description, next action...",
            width=250
        )
        self.search_entry.grid(row=0, column=1, padx=5)
        self.search_entry.bind("<Return>", lambda e: self.perform_search())

        # Search button
        btn_search = ctk.CTkButton(
            header_frame,
            text="Search",
            width=80,
            **button_style("secondary"),
            command=self.perform_search
        )
        btn_search.grid(row=0, column=2, padx=5)

        # Expand/Collapse button
        self.expand_collapse_btn = ctk.CTkButton(
            header_frame,
            text="Collapse" if self.columns_expanded else "Expand",
            width=100,
            **button_style("secondary"),
            command=self.toggle_columns
        )
        self.expand_collapse_btn.grid(row=0, column=3, padx=5)

        # Top 3 toggle button
        self.top3_btn = ctk.CTkButton(
            header_frame,
            text="Top 3",
            width=100,
            **button_style("secondary"),
            command=self.toggle_top3
        )
        self.top3_btn.grid(row=0, column=4, padx=5)

        # New Item button
        btn_new = ctk.CTkButton(
            header_frame,
            text="+ New Item",
            width=100,
            **button_style("primary"),
            command=self.create_new_item
        )
        btn_new.grid(row=0, column=6, padx=5)

        # Refresh button
        btn_refresh = ctk.CTkButton(
            header_frame,
            text="Refresh",
            width=100,
            **button_style("secondary"),
            command=self.refresh
        )
        btn_refresh.grid(row=0, column=7, padx=5)
        self.toolbar_wrap = ToolbarWrap(header_frame, self.search_entry, 1, 5)

    def _set_list_columns(self):
        """The controls either side of the resizable columns (LSR2-D2)."""
        btn_col = 10 if self.columns_expanded else 9
        fixed = []
        if self.columns_expanded:
            fixed.append(factors_column(9))
        fixed.append(timer_column(btn_col))
        self.layout.set_columns(
            [FixedColumn(0, "", self.COL0_WIDTH, pad_px=0)], fixed)

    def _build_column_header(self):
        """Build the pinned column-heading row with draggable dividers."""
        if self.column_header is not None:
            self.column_header.destroy()
        hdr = self.layout.build_header(
            self,
            {"title": "Title", "subsegment": "SubSegment",
             "category": "Category", "who": "Who"},
            fg_color=self.palette["surface_subtle"],
            border_color=self.palette["border"],
        )
        hdr.grid(row=1, column=0, sticky="ew",
                 padx=self.layout.header_padx(self.scroll_frame, 20), pady=(0, 4))
        self.column_header = hdr
        self._header_title_label = self.layout.header_labels["title"]

    def perform_search(self):
        """Perform search and update the view."""
        self.search_query = self.search_entry.get().strip()
        self.load_items()

    def toggle_columns(self):
        """Toggle between expanded and collapsed column view."""
        self.columns_expanded = not self.columns_expanded
        self.expand_collapse_btn.configure(
            text="Expand" if not self.columns_expanded else "Collapse")
        self._set_list_columns()
        self._build_column_header()
        self.load_items()

    def toggle_top3(self):
        """Toggle between showing all items and showing only top 3 by priority."""
        self.show_top_3_only = not self.show_top_3_only
        self.top3_btn.configure(
            text="Show All" if self.show_top_3_only else "Top 3")
        self.top3_btn.configure(
            **button_style("primary" if self.show_top_3_only else "secondary")
        )
        self.load_items()

    def refresh(self):
        """Refresh the view."""
        self.settings = AppSettings.load()  # Reload settings for icon changes
        self._completion_badge_image = None
        self.load_items()

    def load_items(self):
        """Load and display today's items."""
        self.palette = semantic_colors()
        # Clear existing items
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.layout.clear_rows()

        # Get today's items (start_date <= today, includes completed)
        items = self.get_todays_items()

        # Refresh VSP color caches
        self.segment_colors_by_id = self.app.vps_manager.get_segment_colors_by_id()
        self.segment_colors_by_name = self.app.vps_manager.get_segment_color_map()
        self._parent_segment_cache = {}
        self._ape_segment_cache = {}
        self._ape_lineage_cache = {}
        self._week_action_segment_cache = {}
        self._item_lineage_cache = {}

        if not items:
            label = ctk.CTkLabel(
                self.scroll_frame,
                text=self.EMPTY_TEXT,
                font=ctk.CTkFont(size=14)
            )
            label.grid(row=0, column=0, pady=20)
            return

        # Separate open and completed items
        open_items = [item for item in items if item.status == "open"]
        completed_items = [
            item for item in items if item.status == "completed"]

        # Order open items: pinned rows first (drag-to-top), then the usual
        # date/priority ordering. Top-3 mode keeps its priority-only ranking
        # but still floats pinned rows to the front.
        if self.show_top_3_only and len(open_items) > 3:
            open_items = sorted(
                open_items, key=self._today_top3_sort_key)[:3]
        else:
            open_items = sorted(
                open_items, key=self._today_open_sort_key)

        row = 0

        # Open items section
        if open_items:
            open_header = ctk.CTkFrame(
                self.scroll_frame, fg_color=self.palette["surface_subtle"])
            open_header.grid(row=row, column=0,
                             sticky="ew", pady=(10, 0), padx=5)
            ctk.CTkLabel(
                open_header,
                text=f"To Do ({len(open_items)} items)",
                font=ctk.CTkFont(size=14, weight="bold")
            ).pack(padx=10, pady=5, anchor="w")
            row += 1

            for item in open_items:
                item_frame = self.create_item_row(item)
                item_frame.grid(row=row, column=0,
                                sticky="ew", pady=2, padx=5)
                row += 1

        # Completed items section
        if completed_items:
            # Calculate total time for completed items
            total_minutes = sum(
                item.planned_minutes for item in completed_items if item.planned_minutes)

            # Format time
            if total_minutes >= 60:
                hours = total_minutes // 60
                minutes = total_minutes % 60
                if minutes > 0:
                    time_str = f"{hours}h {minutes}m"
                else:
                    time_str = f"{hours}h"
            else:
                time_str = f"{total_minutes}m" if total_minutes > 0 else "0m"

            completed_header = ctk.CTkFrame(
                self.scroll_frame, fg_color=self.palette["success_strong"])
            completed_header.grid(
                row=row, column=0, sticky="ew", pady=(20, 0), padx=5)
            ctk.CTkLabel(
                completed_header,
                text=f"Completed ({len(completed_items)} items | Time: {time_str})",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=self.palette["on_strong"]
            ).pack(padx=10, pady=5, anchor="w")
            row += 1

            for item in completed_items:
                item_frame = self.create_item_row(item, is_completed=True)
                item_frame.grid(row=row, column=0,
                                sticky="ew", pady=2, padx=5)
                row += 1

    def get_todays_items(self):
        """Get items for today (start_date <= today for open items, completed_at = today for completed items)."""
        today = datetime.now().date().isoformat()

        # If search query exists, use search instead
        if self.search_query:
            all_items = self.db_manager.search_items(self.search_query)
            # Filter to today's items
            todays_items = []
            for item in all_items:
                # Include open items where start/due date <= today
                if item.status == "open":
                    if item.start_date and item.start_date <= today:
                        todays_items.append(item)
                    elif not item.start_date and item.due_date and item.due_date <= today:
                        todays_items.append(item)
                # Include completed items completed today
                elif item.status == "completed" and item.completed_at:
                    if item.completed_at.startswith(today):
                        todays_items.append(item)
            return todays_items

        # Get open items where start date <= today (or due date if no start date)
        # AND completed items where completed_at is today
        query = """
            SELECT * FROM action_items
            WHERE (
                -- Open items: start/due date <= today
                (status = 'open'
                 AND (start_date IS NOT NULL OR due_date IS NOT NULL)
                 AND COALESCE(start_date, due_date) <= ?)
                OR
                -- Completed items: completed today (date part of completed_at matches today)
                (status = 'completed'
                 AND completed_at IS NOT NULL
                 AND DATE(completed_at) = ?)
            )
            ORDER BY status ASC, COALESCE(start_date, due_date) ASC, priority_score DESC
        """

        rows = self.db_manager.db.conn.execute(
            query, (today, today)).fetchall()
        return [self.db_manager._row_to_action_item(row) for row in rows]

    @staticmethod
    def _pin_sort_prefix(item: ActionItem):
        """Ordering prefix that floats pinned rows to the top.

        Pinned items sort before unpinned ones; among pinned items a higher
        today_pin_rank (most recently dragged to top) comes first.
        """
        return (item.today_pin_rank is None, -(item.today_pin_rank or 0))

    @classmethod
    def _today_open_sort_key(cls, item: ActionItem):
        """Normal Today ordering: pinned first, then earliest start/due date,
        then higher priority score."""
        coalesced_date = item.start_date or item.due_date or "9999-12-31"
        return cls._pin_sort_prefix(item) + (coalesced_date, -item.priority_score)

    @classmethod
    def _today_top3_sort_key(cls, item: ActionItem):
        """Top-3 ordering: pinned first, then highest priority score."""
        return cls._pin_sort_prefix(item) + (-item.priority_score,)

    def _start_pin_drag(self, item_id: str, event):
        """Begin a drag-to-top gesture from an open row's grip handle.

        Records where the drag started (screen Y). The decision to pin is made
        purely from how far the grip is dragged upward by release time, so it
        does not depend on <B1-Motion> (which is unreliable on CTkLabel) or on
        polling the live cursor position.
        """
        self._pin_drag_item_id = item_id
        self._pin_drag_start_y = event.y_root

    def _finish_pin_drag(self, event):
        """Finish a drag-to-top gesture: dragging the grip upward pins the item
        above all other Today rows. A plain click (no upward travel) is ignored."""
        item_id = self._pin_drag_item_id
        start_y = self._pin_drag_start_y
        self._pin_drag_item_id = None
        self._pin_drag_start_y = None
        if not item_id or start_y is None:
            return
        # Upward travel (start higher Y number, release lower Y number).
        if start_y - event.y_root >= self.PIN_DRAG_THRESHOLD:
            if self.db_manager.pin_item_to_today_top(item_id):
                self.refresh()

    def create_item_row(self, item: ActionItem, is_completed: bool = False) -> ctk.CTkFrame:
        """Create a row for an action item."""
        palette = self.palette
        segment_color = resolve_segment_color_for_item(
            item,
            self.segment_colors_by_id,
            self.segment_colors_by_name,
            self.db_manager,
            self._parent_segment_cache,
            self._ape_segment_cache,
            self._week_action_segment_cache,
        )
        fill = row_fill(
            palette,
            use_completed_tint=is_completed,
            segment_color=segment_color,
        )
        bg_color = fill.fill
        # None from row_fill means "leave the theme's row text alone". A
        # *segment* fill is now the only source that brings a text colour of
        # its own; a priority level stopped filling rows in PCC-M1.
        row_text = fill.text_color or palette["row_text"]

        frame = ctk.CTkFrame(self.scroll_frame, fg_color=bg_color)
        apply_segment_accent(frame, segment_color)
        # Every column at the header's width; slack goes to a trailing spacer.
        self.layout.apply_grid(frame)
        parsed = split_action_item_title(item.title)
        _segment_name, subsegment_name, category_name = lineage_for_item(
            item,
            self.db_manager,
            self._item_lineage_cache,
            self._ape_lineage_cache,
            self._week_action_segment_cache,
        )

        # Completion indicator
        if is_completed:
            badge_image = self._get_completion_badge_image()
            if badge_image is not None:
                ctk.CTkLabel(
                    frame,
                    text="",
                    image=badge_image,
                    width=44,
                ).grid(row=0, column=0, padx=5, pady=5)
            else:
                completion_text = self.settings.completion_icon or "✓"
                ctk.CTkLabel(
                    frame,
                    text=completion_text,
                    font=ctk.CTkFont(size=28, weight="bold"),
                    text_color=palette["success_strong"],
                    width=44
                ).grid(row=0, column=0, padx=5, pady=5)
        else:
            # Drag grip + complete checkbox for open items. Dragging the grip
            # upward pins the item to the top of Today (see _start_pin_drag /
            # _finish_pin_drag). Release is bound on the grip itself: Tk's
            # implicit button grab keeps press/release on the grip for the whole
            # gesture, so no toplevel binding is needed.
            col0 = ctk.CTkFrame(frame, fg_color="transparent")
            col0.grid(row=0, column=0, padx=5, pady=5, sticky="w")
            if self.PIN_DRAG_ENABLED:
                grip = ctk.CTkLabel(
                    col0,
                    text="⣿",  # Braille dots — a compact drag handle
                    width=14,
                    cursor="fleur",
                    text_color=fill.text_color or palette["border"],
                    font=list_row_font(),
                )
                grip.pack(side="left", padx=(0, 2))
                grip.bind("<ButtonPress-1>",
                          lambda e, iid=item.id: self._start_pin_drag(iid, e))
                grip.bind("<ButtonRelease-1>", self._finish_pin_drag)
            else:
                # The grip's width, held empty, so the checkbox and every
                # column after it stay where they are on Today.
                ctk.CTkLabel(col0, text="", width=14).pack(side="left", padx=(0, 2))

            var = ctk.BooleanVar(value=False)
            checkbox = ctk.CTkCheckBox(
                col0,
                text="",
                variable=var,
                width=24,
                command=lambda: self.complete_item(item.id),
                **row_control_kwargs(fill),
            )
            checkbox.pack(side="left")

        has_badge = item.item_type == "week"
        title_cell = ctk.CTkFrame(frame, fg_color="transparent")
        title_cell.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        title_cell.grid_columnconfigure(1, weight=1)
        if has_badge:
            ctk.CTkLabel(
                title_cell,
                text="WT",
                width=28,
                corner_radius=6,
                fg_color=palette["success_strong"],
                text_color=palette["on_strong"],
                font=ctk.CTkFont(size=11, weight="bold"),
            ).grid(row=0, column=0, padx=(0, 6), sticky="w")
        # The badge (28) and its gap (6) come out of the title's own width.
        title_delta = 34 if has_badge else 0
        title_label = ctk.CTkLabel(
            title_cell,
            text=self.layout.cell_text("title", parsed.title, title_delta),
            width=self.layout.cell_width("title", title_delta),
            font=list_row_font(),
            anchor="w",
            text_color=row_text
        )
        title_label.grid(row=0, column=1, sticky="ew")
        title_label.bind("<Button-1>", lambda _event, item_id=item.id: self.edit_item(item_id))

        frame.item = item
        # Every stretching cell follows its column live (LSR-M4).
        self.layout.add_stretch_cells(
            frame, (title_label, parsed.title, title_delta),
            {"subsegment": subsegment_name or "-",
             "category": category_name or "-", "who": item.who},
            row_text, list_row_font())

        # Start Date
        start_date_text = item.start_date if item.start_date else "-"
        if item.start_date:
            try:
                dt = datetime.fromisoformat(item.start_date)
                start_date_text = dt.strftime("%m/%d")
            except:
                pass
        # LSR2-D5: no "S:" -- the heading says Start.
        start_label = self.layout.add_text_cell(
            frame, "start", start_date_text, row_text, list_row_font())
        start_label.bind("<Button-1>", lambda _event, item_id=item.id: self.edit_start_date_inline(item_id))

        # Due Date
        due_date_text = item.due_date if item.due_date else "-"
        if item.due_date:
            try:
                dt = datetime.fromisoformat(item.due_date)
                due_date_text = dt.strftime("%m/%d")
            except:
                pass
        due_label = self.layout.add_text_cell(
            frame, "due", due_date_text, row_text, list_row_font())
        due_label.bind("<Button-1>", lambda _event, item_id=item.id: self.edit_due_date_inline(item_id))

        # Priority score
        # PCC-M3 -- the Priority cell's background is the priority colour
        # scheme, and the only place it is drawn. A cell with no colour of
        # its own keeps the row's text, which the row may have derived
        # from a segment fill.
        cell = level_cell_fill(self.settings, item)
        score_label_box, score_label = self.layout.add_level_cell(
            frame, "pri", cell, score_text(item.priority_score), row_text, list_row_font(),
            on_click=lambda _event, item_id=item.id: self.edit_priority_inline(item_id),
        )

        # Estimated time (planned_minutes) - ALWAYS shown (not collapsed)
        time_text = f"{item.planned_minutes}m" if item.planned_minutes else "-"
        time_label = self.layout.add_text_cell(
            frame, "time", time_text, row_text, list_row_font())

        # Factor chips (I, U, E, V) - only shown when expanded
        factors_frame = ctk.CTkFrame(frame, fg_color="transparent")
        if self.columns_expanded:
            factors_frame.grid(row=0, column=9, padx=5, pady=5)
            columns = list(zip(
                ("G", "C", "I", "U", "E", "V"),
                (item.group, item.category, item.importance, item.urgency,
                 item.size, item.value),
                FACTOR_CHIP_WIDTHS,
            ))
            # PCC-M4 -- a critical factor chip takes the Any Critical level
            # colour, the same scheme the Priority cell carries. Asked once
            # per row, not once per chip.
            critical_chip = fill_for_level(self.settings, LEVEL_ANY_CRITICAL)
            for col, (label, value, width) in enumerate(columns):
                text = f"{label}:{value}" if value not in (None, "") else ""
                label_kwargs = {
                    "text": text,
                    "width": width,
                    "anchor": "w",
                    "font": list_row_font(),
                    "text_color": row_text,
                }
                if is_critical_factor(label, value):
                    chip, _ = build_level_cell(
                        factors_frame, critical_chip, text, width, row_text,
                        list_row_font(), anchor="w",
                    )
                else:
                    chip = ctk.CTkLabel(factors_frame, **label_kwargs)
                chip.grid(
                    row=0, column=col, padx=2)

        # Action buttons (only for open items)
        # Column positions shift based on whether factors are shown.
        # One lower than before: the Context column was removed, so factors now
        # sit at 9 rather than 10.
        btn_col_start = 10 if self.columns_expanded else 9
        if not is_completed:
            btn_timer = ctk.CTkButton(
                frame,
                text="⏱ Timer",
                width=70,
                **button_style("secondary"),
                command=lambda: self.start_timer(item.id)
            )
            btn_timer.grid(row=0, column=btn_col_start, padx=(0, 2), pady=5)

        return frame

    def complete_item(self, item_id: str):
        """Mark item as complete."""
        # WTP-M6.1 - the same question the editor asks. A declined
        # prompt completes nothing and says nothing.
        if not confirm_weekly_tactic_completion(self.db_manager, item_id, self):
            return
        completed = self.db_manager.complete_action_item(item_id)
        # Outside the branch: a False return is the one that carries a
        # collision, and the five sibling screens report unconditionally.
        notify_weekly_tactic_changes(self.db_manager, self)
        if completed:
            self.app.completions_this_run += 1
            self.refresh()
            self._maybe_show_completion_confetti()

    def _get_completion_badge_image(self):
        if self._completion_badge_image is not None:
            return self._completion_badge_image
        badge_path = getattr(self.settings, "completion_badge_path", None)
        if not badge_path:
            return None
        self._completion_badge_image = IconLoader.load_image_path(badge_path, size=34)
        return self._completion_badge_image

    def _maybe_show_completion_confetti(self):
        """Confetti on every Nth tick on Today since launch (N from Settings).

        The count is ``app.completions_this_run``. Not a counter on this screen,
        which is rebuilt each time Today is shown, and not the number of items
        completed today, which drops when one is reopened -- each of those let
        "every 3" go round without a celebration (2026-12-19).
        """
        threshold = int(getattr(self.settings, "completion_confetti_threshold", 0) or 0)
        if threshold <= 0:
            return
        if self.app.completions_this_run % threshold != 0:
            return
        self._show_confetti_overlay()

    def _show_confetti_overlay(self):
        """Start a confetti run over Today.

        Drawn in a borderless see-through window laid over this screen, so the
        confetti falls over the list rather than over a blank background
        (2026-12-19). Where Tk cannot make a window see-through (Linux), it
        falls back to a canvas inside the screen, which hides the list for the
        run. ``_confetti_overlay`` is the window, or that canvas;
        ``_confetti_canvas`` is what the pieces are drawn on.
        """
        if self._confetti_overlay is not None:
            try:
                self._confetti_overlay.destroy()
            except Exception:
                pass
        self.update_idletasks()
        clear = overlay_transparency()
        if clear is not None:
            overlay = tk.Toplevel(self)
            overlay.overrideredirect(True)
            overlay.geometry(
                f"{max(1, self.winfo_width())}x{max(1, self.winfo_height())}"
                f"+{self.winfo_rootx()}+{self.winfo_rooty()}")
            overlay.attributes(clear.attribute, clear.value)
            overlay.attributes("-topmost", True)
            overlay.configure(bg=clear.background)
            canvas = tk.Canvas(overlay, highlightthickness=0, bd=0, bg=clear.background)
            canvas.pack(fill="both", expand=True)
        else:
            overlay = canvas = tk.Canvas(
                self, highlightthickness=0, bg=self.winfo_toplevel().cget("bg"), bd=0)
            canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
            # Not ``canvas.lift()``: on a Canvas that name is ``tag_raise``,
            # which needs an item and raised TclError, so no confetti showed.
            tk.Misc.lift(canvas)
        self._confetti_overlay = overlay
        self._confetti_canvas = canvas

        width = max(1, self.winfo_width())
        height = max(1, self.winfo_height())
        colors = celebration_colors()
        frames = confetti_frames()
        pieces = []
        # Pieces start up to a screen above the top and fall 1.3-2 screens over
        # the whole run, so confetti keeps arriving until the end.
        for _ in range(60):
            x = random.randint(0, width)
            y = random.randint(-height, 0)
            size = random.randint(6, 12)
            color = random.choice(colors)
            shape = canvas.create_rectangle(x, y, x + size, y + size, fill=color, outline="")
            pieces.append({
                "id": shape,
                "dx": random.uniform(-2.2, 2.2),
                "dy": random.uniform(1.3, 2.0) * height / frames,
            })

        self._animate_confetti(overlay, pieces, 0, height)

    def _animate_confetti(self, overlay, pieces, step: int, max_height: int):
        if self._confetti_overlay is not overlay:
            return
        if step >= confetti_frames():
            overlay.destroy()
            if self._confetti_overlay is overlay:
                self._confetti_overlay = None
            return

        for piece in pieces:
            self._confetti_canvas.move(piece["id"], piece["dx"], piece["dy"])
        self.after(CONFETTI_FRAME_MS,
                   lambda: self._animate_confetti(overlay, pieces, step + 1, max_height))

    def start_timer(self, item_id: str):
        """Start timer for an action item."""
        # Get the action item
        item = self.db_manager.get_action_item(item_id)
        if not item:
            return

        # Open timer window
        from .timer_window import TimerWindow
        timer = TimerWindow.open_for(self, self.db_manager, item,
                                     on_close=self.refresh,
                                     vps_manager=self.app.vps_manager)

    def edit_item(self, item_id: str, focus_tab: str | None = None):
        """Open item editor."""
        from .item_editor import ItemEditorDialog
        ItemEditorDialog(self, self.db_manager, item_id,
                         vps_manager=self.app.vps_manager, on_close_callback=self.refresh,
                         focus_tab=focus_tab)

    def edit_start_date_inline(self, item_id: str):
        """Edit item start date in place."""
        item = self.db_manager.get_action_item(item_id)
        if not item:
            return
        dialog = InlineDateDialog(self, "Edit Start Date", item.start_date)
        self.wait_window(dialog)
        if dialog.result == "__cancel__":
            return
        new_start = dialog.result
        new_due = item.due_date
        if new_start and new_due and new_due < new_start:
            new_due = new_start
        self.db_manager.reschedule_item(item_id, new_start, new_due, reason="inline_start_edit")
        notify_weekly_tactic_changes(self.db_manager, self)
        self.refresh()

    def edit_priority_inline(self, item_id: str):
        """Edit item priority score in place."""
        item = self.db_manager.get_action_item(item_id)
        if not item:
            return
        dialog = InlinePriorityDialog(self, item)
        self.wait_window(dialog)
        if dialog.result == "__cancel__":
            return
        item.importance = dialog.result["importance"]
        item.urgency = dialog.result["urgency"]
        item.size = dialog.result["size"]
        item.value = dialog.result["value"]
        self.db_manager.update_action_item(item, normalize_week_dates=False)
        notify_weekly_tactic_changes(self.db_manager, self)
        self.refresh()

    def edit_due_date_inline(self, item_id: str):
        """Edit item due date in place."""
        item = self.db_manager.get_action_item(item_id)
        if not item:
            return
        dialog = InlineDateDialog(self, "Edit Due Date", item.due_date)
        self.wait_window(dialog)
        if dialog.result == "__cancel__":
            return
        new_due = dialog.result
        new_start = item.start_date
        if new_start and new_due and new_due < new_start:
            new_due = new_start
        self.db_manager.reschedule_item(item_id, new_start, new_due, reason="inline_due_edit")
        notify_weekly_tactic_changes(self.db_manager, self)
        self.refresh()

    def create_new_item(self):
        """Open item editor for new item."""
        from .item_editor import ItemEditorDialog
        ItemEditorDialog(self, self.db_manager,
                         vps_manager=self.app.vps_manager, on_close_callback=self.refresh)

    def push_item(self, item_id: str):
        """Push item to next day without showing dialog, using weekend-aware logic."""
        # Get the item
        item = self.db_manager.get_action_item(item_id)
        if not item:
            return

        # Load settings for weekend handling
        settings = AppSettings.load()
        next_day = increment_date(
            date.today(), 1, settings.include_saturday, settings.include_sunday
        ).isoformat()

        # Calculate new dates (add 1 day using weekend-aware logic)
        new_start = item.start_date
        new_due = item.due_date

        if item.start_date:
            try:
                start_dt = date.fromisoformat(item.start_date)
                new_start_dt = increment_date(
                    start_dt, 1, settings.include_saturday, settings.include_sunday)
                new_start = new_start_dt.isoformat()
            except ValueError:
                new_start = item.start_date

        if item.due_date:
            try:
                due_dt = date.fromisoformat(item.due_date)
                new_due_dt = increment_date(
                    due_dt, 1, settings.include_saturday, settings.include_sunday)
                new_due = new_due_dt.isoformat()
            except ValueError:
                new_due = item.due_date

        # If item has no dates yet, assign next business day to both.
        if not item.start_date and not item.due_date:
            new_start = next_day
            new_due = next_day

        # Push to next day directly (no dialog, no reason)
        self.db_manager.reschedule_item(
            item_id, new_start, new_due, reason=None)
        notify_weekly_tactic_changes(self.db_manager, self)
        self.refresh()
