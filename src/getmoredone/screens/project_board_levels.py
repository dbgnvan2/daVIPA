"""The Project Board's level switch, filters and breadcrumb.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md#M4
"""

from collections import Counter
from typing import Callable, Dict, List, Optional

import customtkinter as ctk

from ..theme import button_style, combo_box_style

LEVEL_SUBSEGMENTS = "subsegments"
LEVEL_CATEGORIES = "categories"
LEVEL_PROJECTS = "projects"
LEVEL_LABELS = {
    LEVEL_SUBSEGMENTS: "SubSegments",
    LEVEL_CATEGORIES: "Categories",
    LEVEL_PROJECTS: "Projects",
}
ALL_SUBSEGMENTS = "All SubSegments"
ALL_CATEGORIES = "All Categories"
FILTER_WIDTH_PX = 210


def option_ids(rows: List[dict], parent_keys: tuple) -> Dict[str, str]:
    """Label to id for a dropdown; a repeated name also shows its parents."""
    repeats = Counter(row["name"] for row in rows)
    labels = {}
    for row in rows:
        label = row["name"]
        if repeats[label] > 1:
            label += f" ({' / '.join(row[key] for key in parent_keys)})"
        labels[label] = row["id"]
    return labels


class ProjectBoardLevelBar(ctk.CTkFrame):
    """Which level the board shows, and which group it is filtered to.

    Purpose: Holds the level and the two filter ids, and saves them. The
             screen reads them and redraws when ``on_change`` is called.
             Without a ``vps_manager`` only the Projects level is available.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M4.A
    Tests:   tests/test_project_board_levels.py::test_phb_m4a_switch_levels
             tests/test_project_board_levels.py::test_phb_m4e_restore_and_stale_id
    """

    def __init__(self, parent, vps_manager, settings,
                 on_change: Callable[[], None],
                 on_new_group: Callable[[], None]):
        super().__init__(parent, fg_color="transparent")
        self.vps_manager = vps_manager
        self.settings = settings
        self.on_change = on_change
        self.level = settings.project_board_level
        if vps_manager is None or self.level not in LEVEL_LABELS:
            self.level = LEVEL_PROJECTS
        self.subsegment_id: Optional[str] = (
            settings.project_board_subsegment_id or None)
        self.category_id: Optional[str] = (
            settings.project_board_category_id or None)
        self._subsegments: List[dict] = []
        self._categories: List[dict] = []
        self._subsegment_ids: Dict[str, str] = {}
        self._category_ids: Dict[str, str] = {}

        self.level_switch = ctk.CTkSegmentedButton(
            self, values=list(LEVEL_LABELS.values()),
            command=self._on_level_picked)
        self.level_switch.grid(row=0, column=0, padx=(0, 12), pady=2)
        self.subsegment_filter = ctk.CTkComboBox(
            self, width=FILTER_WIDTH_PX, command=self._on_subsegment_picked,
            **combo_box_style())
        self.subsegment_filter.grid(row=0, column=1, padx=4, pady=2)
        self.category_filter = ctk.CTkComboBox(
            self, width=FILTER_WIDTH_PX, command=self._on_category_picked,
            **combo_box_style())
        self.category_filter.grid(row=0, column=2, padx=4, pady=2)
        self.btn_new_group = ctk.CTkButton(
            self, text="", command=on_new_group, **button_style("primary"))
        self.btn_new_group.grid(row=0, column=3, padx=(12, 4), pady=2)
        self.breadcrumb = ctk.CTkFrame(self, fg_color="transparent")
        self.breadcrumb.grid(row=1, column=0, columnspan=4, sticky="w", pady=2)

    # ------------------------------------------------------------ what applies

    @property
    def active_subsegment_id(self) -> Optional[str]:
        """The SubSegment filter, where the current level uses it."""
        return None if self.level == LEVEL_SUBSEGMENTS else self.subsegment_id

    @property
    def active_category_id(self) -> Optional[str]:
        """The Category filter, where the current level uses it."""
        return self.category_id if self.level == LEVEL_PROJECTS else None

    def subsegment_row(self) -> Optional[dict]:
        """The filtered SubSegment's record, or None for ALL."""
        return next((r for r in self._subsegments
                     if r["id"] == self.active_subsegment_id), None)

    def category_row(self) -> Optional[dict]:
        """The filtered Category's record, or None for ALL."""
        return next((r for r in self._categories
                     if r["id"] == self.active_category_id), None)

    # ------------------------------------------------------------------ change

    def show(self, level: str, subsegment_id: Optional[str] = None,
             category_id: Optional[str] = None):
        """Go to a level with these filters, save them, and redraw."""
        self.level = level
        self.subsegment_id = subsegment_id
        self.category_id = category_id
        self.on_change()
        self._save()

    def _on_level_picked(self, label: str):
        level = next(k for k, v in LEVEL_LABELS.items() if v == label)
        self.show(level, self.subsegment_id, self.category_id)

    def _on_subsegment_picked(self, label: str):
        # reload(), which the redraw calls, drops a Category that is not in
        # the SubSegment just picked.
        self.show(self.level, self._subsegment_ids.get(label), self.category_id)

    def _on_category_picked(self, label: str):
        self.show(self.level, self.subsegment_id, self._category_ids.get(label))

    def _save(self):
        self.settings.project_board_level = self.level
        self.settings.project_board_subsegment_id = self.subsegment_id or ""
        self.settings.project_board_category_id = self.category_id or ""
        self.settings.save()

    # -------------------------------------------------------------------- draw

    def reload(self):
        """Read the groups again and redraw the row.

        Purpose: A filter whose group is gone, or a Category outside the
                 chosen SubSegment, falls back to ALL.
        Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M4.C
        Tests:   tests/test_project_board_levels.py::test_phb_m4c_category_resets
        """
        if self.vps_manager is not None:
            self._subsegments = list(self.vps_manager.get_subsegment_groups())
            if self.subsegment_id not in {r["id"] for r in self._subsegments}:
                self.subsegment_id = None
            self._categories = list(
                self.vps_manager.get_category_groups(self.subsegment_id))
            if self.category_id not in {r["id"] for r in self._categories}:
                self.category_id = None
        else:
            self.subsegment_id = self.category_id = None
        self._subsegment_ids = option_ids(self._subsegments, ("segment_name",))
        self._category_ids = option_ids(
            self._categories, ("segment_name", "subsegment_name"))

        self.level_switch.set(LEVEL_LABELS[self.level])
        self.level_switch.configure(
            state="disabled" if self.vps_manager is None else "normal")
        self._fill(self.subsegment_filter, ALL_SUBSEGMENTS,
                   self._subsegment_ids, self.active_subsegment_id,
                   self.level != LEVEL_SUBSEGMENTS)
        self._fill(self.category_filter, ALL_CATEGORIES,
                   self._category_ids, self.active_category_id,
                   self.level == LEVEL_PROJECTS)
        if self.level == LEVEL_PROJECTS:
            self.btn_new_group.grid_remove()
        else:
            noun = ("SubSegment" if self.level == LEVEL_SUBSEGMENTS
                    else "Category")
            self.btn_new_group.configure(text=f"+ New {noun}")
            self.btn_new_group.grid()
        self._draw_breadcrumb()

    def _fill(self, combo, all_label: str, ids: Dict[str, str],
              selected_id: Optional[str], enabled: bool):
        label = next((k for k, v in ids.items() if v == selected_id), all_label)
        # CTkComboBox.set() writes through a normal-state entry.
        combo.configure(state="normal", values=[all_label, *ids])
        combo.set(label)
        combo.configure(state="readonly"
                        if enabled and self.vps_manager is not None
                        else "disabled")

    def _draw_breadcrumb(self):
        """SubSegments > the SubSegment > the Category, up to this level."""
        for child in self.breadcrumb.winfo_children():
            child.destroy()
        steps = [("SubSegments", LEVEL_SUBSEGMENTS)]
        if self.level != LEVEL_SUBSEGMENTS:
            steps.append((self._label_of(self._subsegment_ids, self.subsegment_id)
                          or ALL_CATEGORIES, LEVEL_CATEGORIES))
        if self.level == LEVEL_PROJECTS:
            steps.append((self._label_of(self._category_ids, self.category_id)
                          or "All Projects", LEVEL_PROJECTS))
        for index, (text, level) in enumerate(steps):
            if index:
                ctk.CTkLabel(self.breadcrumb, text="›").pack(side="left", padx=4)
            if level == self.level or self.vps_manager is None:
                ctk.CTkLabel(self.breadcrumb, text=text,
                             font=ctk.CTkFont(weight="bold")).pack(side="left")
            else:
                ctk.CTkButton(
                    self.breadcrumb, text=text, width=20, height=24,
                    command=lambda to=level: self.show(
                        to, self.subsegment_id, self.category_id),
                    **button_style("ghost")).pack(side="left")

    @staticmethod
    def _label_of(ids: Dict[str, str], group_id: Optional[str]) -> Optional[str]:
        return next((k for k, v in ids.items() if v == group_id), None)
