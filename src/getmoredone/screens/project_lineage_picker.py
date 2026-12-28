"""SubSegment and Category dropdowns for the project editor.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md#M8
"""

from datetime import date
from typing import Dict, List, Optional

import customtkinter as ctk

from ..theme import combo_box_style


class ProjectLineagePicker:
    """Two dropdowns kept in step with the Annual Plan Element dropdown.

    Purpose: A project links to an Annual Plan Element (APE), which belongs to
             one Category. Picking a Category picks its APE, and picking an
             APE shows its Category. ``ape_var`` stays the one value saved.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M8.D
    Tests:   tests/test_project_board_levels.py::test_phb_m8d_categories_follow_the_subsegment
             tests/test_project_board_levels.py::test_phb_m8e_the_three_dropdowns_agree
    """

    def __init__(self, parent, row: int, db_manager, ape_rows: List[dict],
                 ape_label_to_id: Dict[str, str], ape_var, keep_year: bool):
        self._categories = db_manager.list_category_catalog()
        self._apes = {r["id"]: r for r in ape_rows}
        self._ape_label_to_id = ape_label_to_id
        self._ape_labels = {v: k for k, v in ape_label_to_id.items()}
        self._ape_var = ape_var
        #: The plan year to stay in; None means this year.
        self._year: Optional[int] = None
        self._picking = False
        self._subsegment_ids = {
            f"{r['segment_name']} / {r['subsegment_name']}": r["subsegment_id"]
            for r in self._categories}
        self._category_ids: Dict[str, str] = {}

        self.subsegment_var = ctk.StringVar()
        self.category_var = ctk.StringVar()
        self.subsegment_combo = ctk.CTkComboBox(
            parent, values=list(self._subsegment_ids), state="readonly",
            variable=self.subsegment_var, command=self._on_subsegment,
            **combo_box_style())
        self.category_combo = ctk.CTkComboBox(
            parent, values=[], state="readonly", variable=self.category_var,
            command=self._on_category, **combo_box_style())
        for offset, (text, combo) in enumerate((
                ("SubSegment", self.subsegment_combo),
                ("Category", self.category_combo))):
            ctk.CTkLabel(parent, text=text).grid(
                row=row + offset, column=0, sticky="w", padx=8, pady=8)
            combo.grid(row=row + offset, column=1, sticky="ew", padx=8, pady=8)

        self._show_ape()
        if not keep_year:
            self._year = None
        # A trace, so an APE typed into that box counts as well as a pick.
        ape_var.trace_add("write", self._on_ape)

    def missing_reason(self) -> Optional[str]:
        """Why the dropdowns lead to no APE, or None if they do lead to one."""
        name = self.category_var.get()
        if not name:
            return "Choose a Category before saving."
        if self._ape_for(self._category_ids[name]) is None:
            return (f"{name} has no plan element yet, so it cannot take a "
                    "project. Add one in Vision Planning, under Annual Plan "
                    "Elements.")
        return None

    def _ape_for(self, category_id: str) -> Optional[str]:
        """The Category's APE: the year to keep, else this year, else latest."""
        rows = [r for r in self._apes.values() if r["category_id"] == category_id]
        if not rows:
            return None
        return max(rows, key=lambda r: (r["year"] == self._year,
                                        r["year"] == date.today().year,
                                        r["year"]))["id"]

    def _on_subsegment(self, label: str):
        self._list_categories(self._subsegment_ids[label])
        if self.category_var.get() not in self._category_ids:
            only = list(self._category_ids) if len(self._category_ids) == 1 else [""]
            self.category_var.set(only[0])
        self._on_category(self.category_var.get())

    def _on_category(self, name: str):
        ape_id = self._ape_for(self._category_ids[name]) if name else None
        self._picking = True
        try:
            self._ape_var.set(self._ape_labels.get(ape_id, ""))
        finally:
            self._picking = False

    def _on_ape(self, *_args):
        if not self._picking:
            self._show_ape()

    def _show_ape(self):
        """Point the dropdowns at the selected APE and take on its year."""
        ape = self._apes.get(self._ape_label_to_id.get(self._ape_var.get().strip()))
        category = ape and next(
            (r for r in self._categories if r["id"] == ape["category_id"]), None)
        if not category:
            return
        self._year = ape["year"]
        self.subsegment_var.set(next(
            k for k, v in self._subsegment_ids.items()
            if v == category["subsegment_id"]))
        self._list_categories(category["subsegment_id"])
        self.category_var.set(category["name"])

    def _list_categories(self, subsegment_id: str):
        self._category_ids = {
            r["name"]: r["id"] for r in self._categories
            if r["subsegment_id"] == subsegment_id and r["id"]}
        self.category_combo.configure(values=list(self._category_ids))
