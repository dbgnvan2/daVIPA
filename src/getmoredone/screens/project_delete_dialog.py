"""The Project Board's question before a project is deleted.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md#M7
"""

from __future__ import annotations

import logging
from tkinter import messagebox
from typing import Optional

import customtkinter as ctk

from ..theme import button_style

logger = logging.getLogger(__name__)

WRAP_PX = 420


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def delete_question(plan: dict) -> str:
    """What the dialog says about a project that has action items."""
    total = plan["open"] + plan["finished"]
    lines = [
        f"It has {_count(total, 'action item')}: {plan['open']} open, "
        f"{plan['finished']} finished.",
        "Deleting the items also deletes their logged time and their time "
        "blocks on the Plan. Detaching keeps them in their Category, with no "
        "project.",
    ]
    if plan["kept"]:
        lines.append(
            f"{_count(plan['kept'], 'item')} will be kept either way: in "
            "another project too, or a Weekly Tactic.")
    lines.append("The project's own notes and links are deleted either way. "
                 "This cannot be undone.")
    return "\n\n".join(lines)


class ProjectDeleteDialog(ctk.CTkToplevel):
    """Delete the items, detach them, or cancel. ``result`` is None on cancel.

    Purpose: A project with action items cannot be deleted without saying what
             happens to them.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M7.B
    Tests:   tests/test_project_delete.py::test_phb_m7b_dialog_choices
    """

    DELETE_ITEMS = "delete"
    DETACH_ITEMS = "detach"

    def __init__(self, parent, plan: dict):
        super().__init__(parent)
        self.result: Optional[str] = None
        self.title("Delete Project")
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())

        root = ctk.CTkFrame(self)
        root.pack(fill="both", expand=True, padx=16, pady=16)
        root.grid_columnconfigure(0, weight=1)
        for row, (text, font) in enumerate((
                (f"Delete {plan['title']}?", ctk.CTkFont(size=14, weight="bold")),
                (delete_question(plan), ctk.CTkFont(size=12)))):
            ctk.CTkLabel(root, text=text, font=font, wraplength=WRAP_PX,
                         justify="left", anchor="w").grid(
                row=row, column=0, sticky="ew", padx=12, pady=(12, 0))
        for row, (text, choice, kind) in enumerate((
                ("Delete project and items", self.DELETE_ITEMS, "danger"),
                ("Detach items, then delete project", self.DETACH_ITEMS, "secondary"),
                ("Cancel", None, "secondary")), start=2):
            ctk.CTkButton(
                root, text=text, command=lambda c=choice: self._choose(c),
                **button_style(kind)).grid(
                row=row, column=0, sticky="ew", padx=12, pady=(12, 0))
        root.grid_rowconfigure(5, minsize=12)

        self.lift()
        self.focus_force()

    def _choose(self, choice: Optional[str]):
        self.result = choice
        self.destroy()


def confirm_delete_project(screen, db_manager, board_id: str) -> bool:
    """Ask, then delete a project. The outcome goes on the notice line.

    Purpose: A project without action items gets a plain yes or no.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M7
    Tests:   tests/test_project_delete.py::test_phb_m7a_deleted_project_stays_deleted
             tests/test_project_delete.py::test_phb_m7e_failure_is_reported
    Returns: True if the caller should redraw.
    """
    try:
        plan = db_manager.get_project_delete_plan(board_id)
        if plan is None:
            screen.set_status("That project was already deleted.", "warning")
            return True
        total = plan["open"] + plan["finished"]
        delete_items = False
        if total:
            dialog = ProjectDeleteDialog(screen, plan)
            screen.wait_window(dialog)
            if dialog.result is None:
                return False
            delete_items = dialog.result == ProjectDeleteDialog.DELETE_ITEMS
        elif not messagebox.askyesno(
                "Delete Project",
                f"Delete {plan['title']}?\n\nIt has no action items. Its notes "
                "and links are deleted with it. This cannot be undone.",
                icon="warning", parent=screen):
            return False
        db_manager.delete_project_board(board_id, delete_items=delete_items)
    except Exception as exc:
        logger.exception("deleting project %s failed", board_id)
        screen.set_status(
            f"Could not delete the project; nothing was changed: {exc}", "error")
        return False
    message = f"Deleted {plan['title']}."
    deleted = len(plan["deletable_ids"]) if delete_items else 0
    if deleted:
        message += f" {_count(deleted, 'action item')} deleted."
    if total - deleted:
        message += f" {_count(total - deleted, 'action item')} kept."
    screen.set_status(message, "success")
    return True
