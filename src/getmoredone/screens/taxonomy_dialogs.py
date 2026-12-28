"""SubSegment and Category dialogs, shared by Vision Planning and the Project Board.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

import logging
from tkinter import colorchooser, messagebox
from typing import Callable, Optional

import customtkinter as ctk

from ..color_contrast import normalize_hex_color
from ..theme import button_style, status_text_color
from ..vps_manager_groups import GroupHasDependentsError

logger = logging.getLogger(__name__)

#: The fallback when a stored colour cannot be read (SCV-M6.3, SCV-M7.1).
#: Slate, the same neutral the segment dialog already defaults to, so an
#: unreadable value does not look like a deliberate choice.
DEFAULT_SWATCH_COLOR = "#334155"


def chip_color(*candidates: "Optional[str]") -> str:
    """The first candidate Tk can draw, else ``DEFAULT_SWATCH_COLOR``.

    Purpose: SCV-M7.1 -- every chip on this screen was built with
             ``fg_color=<stored value> or <fallback>``, which answers with the
             stored value whenever it is merely non-empty. The segment chips
             read ``segment_descriptions.color_hex``, the one table with no
             repair pass, so one legacy ``#0X1234`` raised ``TclError`` before
             the row's Edit button was created -- and this is the screen
             ``priority_levels._warn_unreadable_segment_color`` names as the
             place to repair it.
    Spec:    docs/unused-docs/implementation_plan_2026-11-11_segment_colour_validation.md#scv-m4
    Tests:   tests/test_segment_colour_validation.py::test_scvm71_the_vision_elements_segment_list_renders_a_malformed_colour

    Takes the chain rather than one value because the subsegment and category
    chips fall back to their parent's colour, which is itself ungated.
    """
    for candidate in candidates:
        readable = normalize_hex_color(candidate)
        if readable:
            return readable
    return DEFAULT_SWATCH_COLOR


def color_input(parent, initial: str):
    """A swatch, an entry and a picker for one stored colour.

    Purpose: SCV-M6.3 -- the swatch was built with the stored value, so
             the three dialogs that edit a segment, subsegment or category
             colour could not open on one Tk refuses, which is the only
             place the user can correct it.
    Spec:    docs/unused-docs/implementation_plan_2026-11-11_segment_colour_validation.md#scv-m1
    Tests:   tests/test_segment_colour_validation.py::test_scvm63_the_colour_dialogs_open_on_a_malformed_stored_colour

    The entry keeps the stored text and the swatch falls back, for the
    reason ``vps_segment_editor.load_segment_data`` gives: the user has to
    see the value they are being asked to correct.
    """
    var = ctk.StringVar(value=initial or "")
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.grid_columnconfigure(1, weight=1)
    swatch = ctk.CTkFrame(
        row,
        width=20,
        height=20,
        fg_color=chip_color(initial),
    )
    swatch.grid(row=0, column=0, padx=(0, 6))
    entry = ctk.CTkEntry(row, textvariable=var)
    entry.grid(row=0, column=1, sticky="ew")

    def pick():
        # SCV-M7.2: the entry holds the stored text by design, so the
        # picker cannot be opened on it.
        picked = colorchooser.askcolor(
            initialcolor=chip_color(var.get()), title="Pick Color")
        if picked[1]:
            var.set(picked[1])
            swatch.configure(fg_color=picked[1])

    ctk.CTkButton(row, text="Pick", width=64, command=pick, **button_style("secondary")).grid(row=0, column=2, padx=(6, 0))
    return row, var


def open_subsegment_dialog(owner, vps_manager, row: Optional[dict],
                           on_saved: Callable[[], None]):
    """Add a SubSegment (``row`` None) or edit one.

    Purpose: One editor for Vision Planning and the Project Board. ``owner``
             is the calling screen, which shows notices with ``set_status``.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M5.E
    Tests:   tests/test_taxonomy_dialogs.py::test_phb_m3g_dialog_shows_the_duplicate_refusal
    """
    segments = vps_manager.get_vision_segments_admin()
    if not segments:
        owner.set_status("Create a segment first.", "warning")
        return
    d = ctk.CTkToplevel(owner)
    d.title("SubSegment")
    d.geometry("700x430")
    d.transient(owner.winfo_toplevel())
    d.grab_set()
    f = ctk.CTkFrame(d)
    f.pack(fill="both", expand=True, padx=12, pady=12)
    f.grid_columnconfigure(1, weight=1)
    # An edit does not move the group, so its parent can be read, not changed.
    parent_state = "disabled" if row else "readonly"
    seg_var = ctk.StringVar(value=(row or {}).get("segment_name", segments[0]["name"]))
    name = ctk.StringVar(value=(row or {}).get("name", ""))
    desc = ctk.StringVar(value=(row or {}).get("description", ""))
    ctk.CTkLabel(f, text="Segment:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
    seg_combo = ctk.CTkComboBox(f, values=[s["name"] for s in segments], variable=seg_var, state=parent_state)
    seg_combo.grid(row=0, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="Name:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
    ctk.CTkEntry(f, textvariable=name).grid(row=1, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="What it is:").grid(row=2, column=0, sticky="w", padx=8, pady=6)
    ctk.CTkEntry(f, textvariable=desc).grid(row=2, column=1, sticky="ew", padx=8, pady=6)
    default_color = vps_manager.default_subsegment_color_for_segment(seg_var.get())
    ctk.CTkLabel(f, text="Color:").grid(row=3, column=0, sticky="w", padx=8, pady=6)
    color_row, color = color_input(f, (row or {}).get("color_hex", default_color))
    color_row.grid(row=3, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="Vision:").grid(row=4, column=0, sticky="nw", padx=8, pady=6)
    vision_box = ctk.CTkTextbox(f, height=160)
    vision_box.grid(row=4, column=1, sticky="nsew", padx=8, pady=6)
    if (row or {}).get("vision_text"):
        vision_box.insert("1.0", row["vision_text"])
    f.grid_rowconfigure(4, weight=1)
    msg = ctk.CTkLabel(f, text="", text_color=status_text_color("error"))
    msg.grid(row=5, column=0, columnspan=2, sticky="w", padx=8)
    act = ctk.CTkFrame(f, fg_color="transparent")
    act.grid(row=6, column=0, columnspan=2, sticky="e", padx=8, pady=8)
    ctk.CTkButton(act, text="Cancel", command=d.destroy, width=84, **button_style("secondary")).pack(side="right", padx=4)

    def save():
        try:
            if row:
                vps_manager.update_vision_subsegment(
                    row["id"], name.get(), color.get(), desc.get(), vision_box.get("1.0", "end-1c")
                )
            else:
                vps_manager.add_subsegment(
                    seg_var.get(), name.get(), color.get(), desc.get(), vision_box.get("1.0", "end-1c")
                )
        except Exception as exc:
            msg.configure(text=str(exc))
            return
        d.destroy()
        on_saved()

    ctk.CTkButton(act, text="Save", command=save, width=84, **button_style("primary")).pack(side="right", padx=4)


def open_category_dialog(owner, vps_manager, row: Optional[dict],
                         on_saved: Callable[[], None], create_plan: bool,
                         segment_name: Optional[str] = None,
                         subsegment_name: Optional[str] = None):
    """Add a Category (``row`` None) or edit one.

    Purpose: One editor for Vision Planning and the Project Board. The board
             passes ``create_plan`` so the new Category can take projects at
             once, and the names of the SubSegment it is filtered to.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.F
             docs/spec_2026-12-25_project_hierarchy_boards.md#M8.C
    Tests:   tests/test_taxonomy_dialogs.py::test_phb_m3f_dialog_creates_the_plan_only_when_asked
             tests/test_taxonomy_dialogs.py::test_phb_m8c_the_editor_moves_a_category
    """
    segments = vps_manager.get_vision_segments_admin()
    if not segments:
        owner.set_status("Create a segment first.", "warning")
        return
    d = ctk.CTkToplevel(owner)
    d.title("Category")
    d.geometry("720x470")
    d.transient(owner.winfo_toplevel())
    d.grab_set()
    f = ctk.CTkFrame(d)
    f.pack(fill="both", expand=True, padx=12, pady=12)
    f.grid_columnconfigure(1, weight=1)
    # A Category moves between the SubSegments of its Segment, not out of it.
    segment_state = "disabled" if row else "readonly"
    seg_var = ctk.StringVar(value=(row or {}).get("segment_name", segment_name or segments[0]["name"]))
    sub_var = ctk.StringVar(value=(row or {}).get("subsegment_name", subsegment_name or ""))
    name = ctk.StringVar(value=(row or {}).get("name", ""))
    desc = ctk.StringVar(value=(row or {}).get("description", ""))
    ctk.CTkLabel(f, text="Segment:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
    seg_combo = ctk.CTkComboBox(f, values=[s["name"] for s in segments], variable=seg_var, state=segment_state)
    seg_combo.grid(row=0, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="SubSegment:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
    sub_combo = ctk.CTkComboBox(f, values=[""], variable=sub_var, state="readonly")
    sub_combo.grid(row=1, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="Name:").grid(row=2, column=0, sticky="w", padx=8, pady=6)
    ctk.CTkEntry(f, textvariable=name).grid(row=2, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="What it is:").grid(row=3, column=0, sticky="w", padx=8, pady=6)
    ctk.CTkEntry(f, textvariable=desc).grid(row=3, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="Color:").grid(row=4, column=0, sticky="w", padx=8, pady=6)
    color_row, color = color_input(f, (row or {}).get("color_hex", "#94A3B8"))
    color_row.grid(row=4, column=1, sticky="ew", padx=8, pady=6)
    ctk.CTkLabel(f, text="Vision:").grid(row=5, column=0, sticky="nw", padx=8, pady=6)
    vision_box = ctk.CTkTextbox(f, height=160)
    vision_box.grid(row=5, column=1, sticky="nsew", padx=8, pady=6)
    if (row or {}).get("vision_text"):
        vision_box.insert("1.0", row["vision_text"])
    f.grid_rowconfigure(5, weight=1)
    msg = ctk.CTkLabel(f, text="", text_color=status_text_color("error"))
    msg.grid(row=6, column=0, columnspan=2, sticky="w", padx=8)
    act = ctk.CTkFrame(f, fg_color="transparent")
    act.grid(row=7, column=0, columnspan=2, sticky="e", padx=8, pady=8)
    ctk.CTkButton(act, text="Cancel", command=d.destroy, width=84, **button_style("secondary")).pack(side="right", padx=4)

    sub_ids = {}

    def load_subs(*_args):
        sub_ids.clear()
        sub_ids.update((s["name"], s["id"]) for s in
                       vps_manager.get_vision_subsegments(seg_var.get()))
        names = list(sub_ids) or [""]
        sub_combo.configure(values=names)
        if sub_var.get() not in names:
            sub_var.set(names[0])

    seg_combo.configure(command=lambda _v: load_subs())
    load_subs()

    def save():
        try:
            if row:
                vps_manager.update_vision_category(
                    row["id"], name.get(), color.get(), desc.get(), vision_box.get("1.0", "end-1c"),
                    subsegment_id=sub_ids.get(sub_var.get()),
                )
            else:
                vps_manager.add_category(
                    seg_var.get(), sub_var.get(), name.get(), color.get(), desc.get(),
                    vision_box.get("1.0", "end-1c"), create_plan=create_plan,
                )
        except Exception as exc:
            msg.configure(text=str(exc))
            return
        d.destroy()
        on_saved()

    ctk.CTkButton(act, text="Save", command=save, width=84, **button_style("primary")).pack(side="right", padx=4)


def confirm_delete_group(owner, vps_manager, subsegment_id: Optional[str] = None,
                         category_id: Optional[str] = None) -> bool:
    """Ask, then delete a group. A refusal goes on the owner's notice line.

    Purpose: Both screens give the same refusal, and the question lists what
             goes with the group.
    Spec:    docs/spec_2026-12-25_project_hierarchy_boards.md#M3.E
    Tests:   tests/test_taxonomy_dialogs.py::test_phb_m3e_vision_planning_same_rule
             tests/test_taxonomy_dialogs.py::test_phb_m5f_delete_confirmation
    Returns: True if the caller should redraw.
    """
    kind = "Category" if category_id else "SubSegment"
    delete = (vps_manager.delete_vision_category if category_id
              else vps_manager.delete_vision_subsegment)
    group_id = category_id or subsegment_id
    try:
        plan = vps_manager.get_group_delete_plan(subsegment_id, category_id)
        if plan is None:
            owner.set_status(f"That {kind} was already deleted.", "warning")
            return True
        blocked = plan["project_titles"] or plan["item_titles"]
        # A blocked delete skips the question: the call below will refuse.
        if not blocked and not messagebox.askyesno(
                f"Delete {kind}", _delete_question(plan), icon="warning"):
            return False
        delete(group_id)
    except GroupHasDependentsError as exc:
        owner.set_status(str(exc), "error")
        return False
    except Exception as exc:
        logger.exception("deleting %s %s failed", kind, group_id)
        owner.set_status(f"Could not delete the {kind}: {exc}", "error")
        return False
    owner.set_status(f"Deleted {plan['name']}.", "success")
    return True


def _delete_question(plan: dict) -> str:
    lines = [f"Delete {plan['name']}?"]
    for heading, names in (
        ("Categories", plan["categories"]),
        ("Plan elements", [f"{e['year']}: {e['key_field']}"
                           for e in plan["plan_elements"]]),
        ("Vision Element text", plan["vision_texts"]),
        ("Unused starter projects", [s["title"] for s in plan["starters"]]),
    ):
        if names:
            lines.append(f"\n{heading} deleted with it:")
            lines.extend(f"  {name}" for name in names)
    return "\n".join(lines)
