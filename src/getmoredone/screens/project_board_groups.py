"""SubSegment and Category cards, and their right panel, on the Project Board.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md#M5
"""

from __future__ import annotations

from typing import List, Optional

import customtkinter as ctk

from ..color_contrast import hex_to_rgb, pick_text_color
from ..models import ProjectBoardStatus, Status
from ..theme import button_style, semantic_colors
from .project_board_levels import (
    LEVEL_CATEGORIES, LEVEL_LABELS, LEVEL_PROJECTS, LEVEL_SUBSEGMENTS)
from .taxonomy_dialogs import (
    chip_color, confirm_delete_group, open_category_dialog,
    open_subsegment_dialog)

#: How much of its own color a dimmed card keeps; the rest is the background.
DIMMED_COLOR_SHARE = 0.35
#: Which column of a project row holds the id of the group at each level.
GROUP_KEYS = {LEVEL_SUBSEGMENTS: "subsegment_id", LEVEL_CATEGORIES: "category_id"}
OPEN_WIDTH_PX = 64
COMPLETE_WIDTH_PX = 82


def blend(color_hex: str, background: tuple, share: float) -> str:
    """``share`` of the color over an (r, g, b) background, as #RRGGBB."""
    return "#" + "".join(
        f"{round(c * share + b * (1 - share)):02X}"
        for c, b in zip(hex_to_rgb(color_hex), background))


class GroupBoardMixin:
    """The two group levels of ``ProjectBoardsScreen``.

    Purpose: Draws groups the way projects are drawn, and lists a selected
             group's projects and tasks. Uses the host's ``level_bar``,
             ``cards_frame``, ``items_frame`` and item actions.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M5
    Tests:   tests/test_project_board_levels.py
    """

    @property
    def on_group_level(self) -> bool:
        return self.level_bar.level != LEVEL_PROJECTS

    # -------------------------------------------------------------------- data

    def _load_groups(self, matching_projects: List[dict]):
        """Read this level's groups, keeping those that pass the search.

        Purpose: A group stays when its own text matches or it holds a
                 matching project.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M4.F
        Tests:   tests/test_project_board_levels.py::test_phb_m4f_search_per_level
        """
        vps = self.app.vps_manager
        flags = {"show_pending": self.show_pending_var.get(),
                 "show_completed": self.show_completed_var.get(),
                 "show_canceled": self.show_canceled_var.get()}
        if self.level_bar.level == LEVEL_SUBSEGMENTS:
            groups = vps.get_subsegment_groups(**flags)
        else:
            groups = vps.get_category_groups(
                self.level_bar.active_subsegment_id, **flags)
        if self.search_query:
            needle = self.search_query.lower()
            key = GROUP_KEYS[self.level_bar.level]
            holding = {p[key] for p in matching_projects}
            groups = [g for g in groups if g["id"] in holding or any(
                needle in str(g.get(field) or "").lower()
                for field in ("name", "segment_name", "subsegment_name",
                              "description", "vision_text"))]
        self.group_rows = list(groups)
        ids = [g["id"] for g in self.group_rows]
        if self.selected_group_id not in ids:
            # Coming back up, start on the group the user was in.
            came_from = (self.level_bar.subsegment_id
                         if self.level_bar.level == LEVEL_SUBSEGMENTS
                         else self.level_bar.category_id)
            self.selected_group_id = (
                came_from if came_from in ids else ids[0] if ids else None)

    def _selected_group(self) -> Optional[dict]:
        return next((g for g in self.group_rows
                     if g["id"] == self.selected_group_id), None)

    # ------------------------------------------------------------------- cards

    def _group_card_color(self, group: dict) -> str:
        """The group's color, faded toward the background if nothing is active."""
        color = chip_color(group.get("color_hex"))
        if group["active_project_count"]:
            return color
        surface = [c // 257 for c in self.winfo_rgb(semantic_colors()["surface"])]
        return blend(color, surface, DIMMED_COLOR_SHARE)

    def _create_group_card(self, parent, group: dict) -> ctk.CTkFrame:
        """One SubSegment or Category card.

        Purpose: Shows the record's own fields; blank ones are left out. No
                 active project is said in words as well as by dimming.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M5.A
        Tests:   tests/test_project_board_levels.py::test_phb_m5a_card_fields
                 tests/test_project_board_levels.py::test_phb_m5b_dimmed_contrast
        """
        metrics = self._card_metrics()
        palette = semantic_colors()
        color = self._group_card_color(group)
        text_color = pick_text_color(color)
        card = ctk.CTkFrame(
            parent, width=metrics["card_width"], height=metrics["card_height"],
            fg_color=color, corner_radius=12,
            **self._group_border(group["id"]))
        card.grid_propagate(False)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=(4, metrics["pad_x"]),
                 pady=(metrics["pad_top"], 2))
        top.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            top, text=str(int(group.get("display_order") or 0) + 1),
            width=28, height=28, corner_radius=7,
            fg_color=palette["surface_subtle"], text_color=palette["body_text"],
            font=ctk.CTkFont(size=12, weight="bold"),
        ).grid(row=0, column=0, padx=(0, 2), sticky="w")
        ctk.CTkLabel(
            top, text=group.get("subsegment_name") or group["segment_name"],
            text_color=text_color,
            font=ctk.CTkFont(size=max(11, metrics["header_font"] - 2),
                             weight="bold"),
        ).grid(row=0, column=1, sticky="ew")

        def line(master, row, text, size, weight="normal"):
            ctk.CTkLabel(
                master, text=text, text_color=text_color, justify="left",
                anchor="nw", wraplength=metrics["wraplength"],
                font=ctk.CTkFont(size=size, weight=weight),
            ).grid(row=row, column=0, sticky="ew", pady=(0, 2))

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=1, column=0, sticky="ew", padx=metrics["pad_x"])
        line(head, 0, group["name"], metrics["title_font"], "bold")
        line(head, 1, self._group_count_text(group), metrics["body_font"] - 1)
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew", padx=metrics["pad_x"])
        for index, field in enumerate(("description", "vision_text")):
            text = (group.get(field) or "").strip()
            if text:
                line(body, index, text, metrics["body_font"] - 1)

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="ew", padx=metrics["pad_x"],
                     pady=(4, metrics["pad_bottom"]))
        actions.grid_columnconfigure((0, 1, 2), weight=1)

        def text_button(text, command):
            return ctk.CTkButton(
                actions, text=text, width=self.ACTION_BUTTON_WIDTH,
                height=self.ACTION_BUTTON_HEIGHT, command=command,
                **button_style("secondary"))

        # Made left to right, so the Tab key follows the same order.
        for index, button in enumerate((
                text_button("Open", lambda: self.open_group(group["id"])),
                self._create_edit_button(
                    actions, lambda: self.edit_group(group["id"])),
                text_button(self.ICON_DELETE,
                            lambda: self.delete_group(group["id"])))):
            button.grid(row=0, column=index, padx=2, pady=2, sticky="ew")

        self._bind_note_clicks(card, group["id"], actions)
        self._bind_double_click(card, group["id"], actions)
        return card

    def _group_border(self, group_id: str) -> dict:
        selected = group_id == self.selected_group_id
        return {"border_width": 3 if selected else 1,
                "border_color": semantic_colors()["primary" if selected
                                                  else "border"]}

    @staticmethod
    def _group_count_text(group: dict) -> str:
        count = group["project_count"]
        text = f"{count} project{'' if count == 1 else 's'}"
        return text if group["active_project_count"] else f"{text}, none active"

    def _bind_double_click(self, widget, group_id: str, actions):
        if widget == actions:
            return
        widget.bind("<Double-Button-1>",
                    lambda _event: self._on_group_double_click(group_id))
        for child in widget.winfo_children():
            self._bind_double_click(child, group_id, actions)

    def _on_group_double_click(self, group_id: str):
        self._dragging_board_id = None
        # After this event: opening destroys the card that is handling it.
        self.after_idle(lambda: self.open_group(group_id))

    def select_group(self, group_id: str):
        """Select a card without redrawing the cards.

        A redraw would destroy the card between the two clicks of a
        double-click, and Tk would then not report one.
        """
        self.selected_group_id = group_id
        for card_id, card in self._card_frames.items():
            card.configure(**self._group_border(card_id))
        self._render_detail()

    # ----------------------------------------------------------------- actions

    def open_group(self, group_id: str, project_id: Optional[str] = None):
        """Go down a level into a group, or to one of its projects.

        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M4.D
        Tests:   tests/test_project_board_levels.py::test_phb_m4d_drill_and_breadcrumb
        """
        group = next((g for g in self.group_rows if g["id"] == group_id), None)
        if group is None:
            return
        if project_id:
            self.selected_board_id = project_id
        # The panel lists the whole group, so opening it shows the whole group:
        # a search that matched the group's own text would hide its contents.
        self.search_query = ""
        self.search_entry.delete(0, "end")
        if self.level_bar.level == LEVEL_CATEGORIES:
            self.level_bar.show(LEVEL_PROJECTS, group["subsegment_id"], group_id)
        else:
            self.level_bar.show(
                LEVEL_PROJECTS if project_id else LEVEL_CATEGORIES, group_id)

    def add_new(self):
        """The level bar's New button: add whatever this level shows.

        Tests: tests/test_project_board_levels.py::test_phb_m6b_one_new_button
        """
        if self.on_group_level:
            self.add_group()
        else:
            self.add_project()

    def add_group(self):
        """Add a SubSegment, or a Category in the filtered SubSegment."""
        vps = self.app.vps_manager
        if self.level_bar.level == LEVEL_SUBSEGMENTS:
            open_subsegment_dialog(self, vps, None, on_saved=self.refresh)
            return
        parent = self.level_bar.subsegment_row() or {}
        open_category_dialog(
            self, vps, None, on_saved=self.refresh, create_plan=True,
            segment_name=parent.get("segment_name"),
            subsegment_name=parent.get("name"))

    def edit_group(self, group_id: str):
        group = next((g for g in self.group_rows if g["id"] == group_id), None)
        if group is None:
            return
        if self.level_bar.level == LEVEL_SUBSEGMENTS:
            open_subsegment_dialog(self, self.app.vps_manager, group,
                                   on_saved=self.refresh)
        else:
            open_category_dialog(
                self, self.app.vps_manager, group, create_plan=True,
                on_saved=lambda: self._after_category_edit(group))

    def _after_category_edit(self, group: dict):
        """Redraw, and say so if the Category moved out of what is shown.

        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M8.H
        Tests:   tests/test_project_board_levels.py::test_phb_m8h_a_category_moved_out_of_view
        """
        self.set_status("")
        self.refresh()
        if group["id"] not in {g["id"] for g in self.group_rows}:
            self.set_status("Category saved. The current filter or search "
                            "hides it.", "info")

    def delete_group(self, group_id: str):
        if confirm_delete_group(self, self.app.vps_manager,
                                **{GROUP_KEYS[self.level_bar.level]: group_id}):
            self.refresh()

    # ------------------------------------------------------------- right panel

    def _render_group_detail(self):
        """The selected group's projects with their tasks, then "No project".

        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M5.C
        Tests:   tests/test_project_board_levels.py::test_phb_m5c_panel_contents
        """
        group = self._selected_group()
        if group is None:
            noun = LEVEL_LABELS[self.level_bar.level]
            self.detail_title.configure(text=f"No {noun} to show")
            self.detail_meta.configure(text="")
            return
        self.detail_title.configure(text=group["name"])
        self.detail_meta.configure(text=" | ".join(filter(None, (
            group["segment_name"], group.get("subsegment_name"),
            self._group_count_text(group)))))

        header = ctk.CTkFrame(self.items_frame, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=2, pady=(2, 4))
        ctk.CTkLabel(header, text="Action Items",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     ).grid(row=0, column=0, sticky="w", padx=(6, 12))
        self._build_item_status_filters(header, row=0, first_column=1)

        key = GROUP_KEYS[self.level_bar.level]
        projects = sorted((p for p in self.all_project_rows
                           if p[key] == group["id"]),
                          key=lambda p: p.get("display_order") or 0)
        row = 1
        for project in projects:
            title = project["title"]
            if project["status"] != ProjectBoardStatus.ACTIVE:
                title += f" ({project['status']})"
            row = self._panel_section(
                row, title,
                self.db_manager.get_project_board_items(project["id"]),
                open_command=lambda p=project["id"]: self.open_group(
                    group["id"], p))
        if not projects:
            row = self._panel_note(
                row, "No projects to show. The Show Pending, Show Complete and "
                     "Show Canceled boxes above add projects with that status.")
        loose = self.app.vps_manager.get_group_loose_items(**{key: group["id"]})
        if loose:
            self._panel_section(row, "No project", loose)

    def _panel_section(self, row: int, title: str, items: list,
                       open_command=None) -> int:
        """A heading and its tasks. Returns the next free row."""
        shown = [i for i in items if self._item_status_shown(i.status)]
        hidden = len(items) - len(shown)
        count = f"{len(shown)} shown" + (f" • {hidden} hidden" if hidden else "")
        heading = ctk.CTkFrame(self.items_frame)
        heading.grid(row=row, column=0, sticky="ew", padx=5, pady=(10, 2))
        heading.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(heading, text=title, anchor="w",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     ).grid(row=0, column=0, sticky="ew", padx=8, pady=6)
        ctk.CTkLabel(heading, text=count, font=ctk.CTkFont(size=12),
                     text_color=semantic_colors()["muted_text"],
                     ).grid(row=0, column=1, padx=6)
        if open_command:
            ctk.CTkButton(heading, text="Open", width=OPEN_WIDTH_PX,
                          command=open_command, **button_style("secondary"),
                          ).grid(row=0, column=2, padx=6, pady=4)
        for item in shown:
            row += 1
            self._panel_item(row, item)
        return row + 1

    def _panel_item(self, row: int, item):
        frame = ctk.CTkFrame(self.items_frame, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=(22, 5), pady=1)
        frame.grid_columnconfigure(0, weight=1)
        details = [item.title]
        if item.status != Status.OPEN:
            details.append(item.status)
        if item.due_date:
            details.append(f"due {item.due_date}")
        ctk.CTkLabel(frame, text="  •  ".join(details), anchor="w",
                     ).grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(frame, text="Edit", width=OPEN_WIDTH_PX,
                      command=lambda: self.edit_item(item.id),
                      **button_style("secondary")).grid(row=0, column=1, padx=3)
        if item.status == Status.OPEN:
            ctk.CTkButton(frame, text="Complete", width=COMPLETE_WIDTH_PX,
                          command=lambda: self.complete_item(item.id),
                          **button_style("secondary"),
                          ).grid(row=0, column=2, padx=3)

    def _panel_note(self, row: int, text: str) -> int:
        ctk.CTkLabel(self.items_frame, text=text, justify="left", anchor="w",
                     wraplength=380, text_color=semantic_colors()["muted_text"],
                     ).grid(row=row, column=0, sticky="w", padx=8, pady=10)
        return row + 1
