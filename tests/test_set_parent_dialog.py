"""The Item Editor's Set Parent dialog: it renders, and its search box filters.

Purpose: SPD -- ``SetParentDialog`` never set ``self.palette``, so the
         ``refresh`` its constructor ends with raised ``AttributeError`` after
         ``create_ui`` had already drawn the header and Cancel. The dialog
         stood on screen with an empty list and no visible error. Plus the
         search box the fixed list needs to be usable.
Spec:    docs/spec_2026-12-05_set_parent_dialog_empty.md
Tests:   this file

Every ``DatabaseManager`` here is built on ``tmp_path``, so no test touches the
user's real application database. The windows are built withdrawn through
``conftest.withdrawn_root``, so none takes the ``mapped_windows`` fixture and
the count asserted by ``tests/test_ci_contract.py`` does not move.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

import customtkinter as ctk  # noqa: E402

from conftest import withdrawn_root  # noqa: E402
from src.getmoredone.db_manager import DatabaseManager  # noqa: E402
from src.getmoredone.models import ActionItem, Status  # noqa: E402
from src.getmoredone.screens.item_editor_dialogs import (  # noqa: E402
    SetParentDialog,
    matches_parent_search,
    matches_parent_status,
)

NO_PARENT_ROW = "[No Parent - Make this a root item]"


# --------------------------------------------------------------- helpers ----


def _db(tmp_path) -> DatabaseManager:
    return DatabaseManager(str(tmp_path / "set_parent.db"))


def _item(db: DatabaseManager, title: str, who: str = "Me",
          status: str = Status.OPEN) -> ActionItem:
    """Create an item and return it as stored.

    ``apply_defaults=False`` so the title and who are exactly what the search
    assertions below type.
    """
    item = ActionItem(who=who, title=title, status=status)
    item_id = db.create_action_item(item, apply_defaults=False)
    return db.get_action_item(item_id)


def _labels(widget) -> list:
    """Every label text drawn anywhere under ``widget``."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkLabel):
            found.append(child.cget("text"))
        found.extend(_labels(child))
    return found


def _select_buttons(widget) -> list:
    """Every "Select" button anywhere under ``widget``."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton) and child.cget("text") == "Select":
            found.append(child)
        found.extend(_select_buttons(child))
    return found


def _row_titles(dialog) -> list:
    """The candidate rows' ``info_text``, in render order.

    A candidate row is identified by its Select button -- the header row, the
    No Parent row (whose button says "Clear Parent") and the empty-state label
    have none -- and its ``info_text`` is the first label in that same frame.
    Reading it that way rather than by excluding known furniture keeps the
    Priority, Due Date and Status cells out of the count.
    """
    titles = []
    for button in _select_buttons(dialog.scroll_frame):
        titles.append(_labels(button.master)[0])
    return titles


# ----------------------------------------------------------- SPD-M2 pure ----


@pytest.mark.parametrize("query, expected", [
    ("", True),
    ("   ", True),
    ("quarterly", True),
    ("QUARTERLY", True),
    ("arter", True),
    ("dave", True),
    ("DAVE", True),
    ("nothing like it", False),
])
def test_spdm2_the_search_rule_is_substring_over_title_and_who(query, expected):
    """SPD-M2 -- case-insensitive substring over ``title`` and ``who``.

    Pure, so the rule is pinned without a window. A blank or whitespace-only
    query matches everything, which is what makes the unfiltered list the same
    code path as a filtered one.
    """
    item = ActionItem(who="Dave", title="Quarterly review")

    assert matches_parent_search(item, query) is expected


def test_spdm2_a_blank_who_does_not_break_the_match():
    """SPD-M2 -- ``who`` is Optional on the model, so None must not raise."""
    item = ActionItem(who=None, title="Quarterly review")

    assert matches_parent_search(item, "quarterly") is True
    assert matches_parent_search(item, "dave") is False


# ------------------------------------------------------- SPD-M1 the crash ----


def test_spdm1_the_dialog_constructs_and_renders_its_rows(tmp_path):
    """SPD-M1 -- construction raises nothing and the list is drawn.

    This is the reported bug: ``refresh`` reads
    ``self.palette["surface_subtle"]`` before it draws anything, and the
    attribute did not exist. Constructing the real dialog is the only check
    that catches it -- a stub that supplies ``palette`` cannot.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        candidate = _item(db, "A possible parent")

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        texts = _labels(dialog.scroll_frame)
        assert NO_PARENT_ROW in texts
        assert any(candidate.title in text for text in texts)
        assert "No available parent items found" not in texts
    finally:
        root.destroy()
        db.db.close()


def test_spdm1_the_select_button_passes_its_own_items_id(tmp_path):
    """SPD-M1 -- each row's Select button carries that row's id.

    The command is a lambda closing over ``item.id`` and resolving
    ``self.select_parent`` when it fires, so the recorder is installed on the
    instance and the button invoked. Asserted with ``==``: the id is a string
    the dialog re-reads, not an object identity.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        candidate = _item(db, "A possible parent")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        fired = []
        dialog.select_parent = lambda parent_id: fired.append(parent_id)

        buttons = _select_buttons(dialog.scroll_frame)
        assert len(buttons) == 1
        buttons[0].invoke()

        assert fired == [candidate.id]
    finally:
        root.destroy()
        db.db.close()


def test_spdm1_select_parent_writes_the_parent_to_the_row(tmp_path):
    """SPD-M1 -- the chosen parent persists, so reopening shows it.

    Driven unbound against a stub, because the bound method tears the editor
    behind the dialog down and builds a fresh ``ItemEditorDialog``. What is
    asserted is the database row, re-read (P6 -- a status is only believed
    after the artifact it claims is checked).
    """
    db = _db(tmp_path)
    try:
        subject = _item(db, "The item being edited")
        candidate = _item(db, "A possible parent")
        stub = SimpleNamespace(
            db_manager=db,
            current_item_id=subject.id,
            destroy=lambda: None,
            _reopen_parent_editor=lambda: None,
        )

        SetParentDialog.select_parent(stub, candidate.id)

        assert db.get_action_item(subject.id).parent_id == candidate.id
    finally:
        db.db.close()


# ---------------------------------------------------- SPD-M2 / M3 the box ----


def test_spdm2_typing_narrows_the_list_and_clearing_restores_it(tmp_path):
    """SPD-M2 -- the StringVar trace refreshes the list on every keystroke.

    Writing to ``search_var`` is what a keystroke does; nothing here calls
    ``refresh`` by hand, so the trace itself is under test.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        wanted = _item(db, "Quarterly review", who="Dave")
        other = _item(db, "Fix the roof", who="Sam")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        assert len(_row_titles(dialog)) == 2

        dialog.search_var.set("quarter")

        narrowed = _row_titles(dialog)
        assert len(narrowed) == 1
        assert wanted.title in narrowed[0]
        assert NO_PARENT_ROW in _labels(dialog.scroll_frame)

        dialog.search_var.set("")

        restored = _row_titles(dialog)
        assert len(restored) == 2
        assert any(other.title in text for text in restored)
    finally:
        root.destroy()
        db.db.close()


def test_spdm2_the_search_matches_the_who_field_too(tmp_path):
    """SPD-M2 -- ``who`` is the row's other rendered field, so it is searched."""
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        wanted = _item(db, "Quarterly review", who="Priya")
        _item(db, "Fix the roof", who="Sam")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        dialog.search_var.set("priya")

        narrowed = _row_titles(dialog)
        assert len(narrowed) == 1
        assert wanted.title in narrowed[0]
    finally:
        root.destroy()
        db.db.close()


def test_spdm3_a_search_with_no_match_says_so_and_keeps_no_parent(tmp_path):
    """SPD-M3 -- "no match" is a different message from "no items".

    And the No Parent row survives it: clearing the parent is an action, not a
    record anyone searches for, so a search must never hide it.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The item being edited")
        _item(db, "Quarterly review")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        dialog.search_var.set("zzz nothing")

        texts = _labels(dialog.scroll_frame)
        assert "No items match 'zzz nothing'" in texts
        assert "No available parent items found" not in texts
        assert NO_PARENT_ROW in texts
        assert _select_buttons(dialog.scroll_frame) == []
    finally:
        root.destroy()
        db.db.close()


def test_spdm3_an_empty_database_still_says_there_are_no_items(tmp_path):
    """SPD-M3 -- the other empty state, with nothing typed, is unchanged."""
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "The only item there is")

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        texts = _labels(dialog.scroll_frame)
        assert "No available parent items found" in texts
        assert NO_PARENT_ROW in texts
    finally:
        root.destroy()
        db.db.close()


# ----------------------------------------------- SPF-M3 the status rule ----


def _buttons(widget) -> list:
    """Every button anywhere under ``widget``."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton):
            found.append(child)
        found.extend(_buttons(child))
    return found


@pytest.mark.parametrize("choice, status, expected", [
    (Status.OPEN, Status.OPEN, True),
    (Status.OPEN, Status.COMPLETED, False),
    (Status.COMPLETED, Status.COMPLETED, True),
    (Status.CANCELED, Status.OPEN, False),
    ("all", Status.COMPLETED, True),
    ("all", Status.CANCELED, True),
    ("", Status.CANCELED, True),
    ("nonsense", Status.COMPLETED, True),
])
def test_spfm3_the_status_rule_is_exact_or_everything(choice, status, expected):
    """SPF-M3/D4 -- a member of ``Status.ALL`` matches exactly, anything else
    matches every status.

    The widening fallback is deliberate. The only non-member the combo can
    produce is the ``"all"`` sentinel, and a value that narrowed to nothing
    would be indistinguishable on screen from an empty database.
    """
    item = ActionItem(who="Me", title="Anything", status=status)

    assert matches_parent_status(item, choice) is expected


# ------------------------------------------------- SPF-M1/M2 the control ----


def test_spfm1_spfm2_the_control_opens_on_open_and_offers_the_model_words(tmp_path):
    """SPF-M1/M2 -- the default is Open, and the choices come from the model.

    ``Status.DEFAULT_VISIBLE`` is asserted to hold exactly one status: the
    combo needs a single value and takes ``[0]``, so a tuple that grows must
    fail here rather than silently keep the first.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        assert len(Status.DEFAULT_VISIBLE) == 1
        assert dialog.status_var.get() == Status.DEFAULT_VISIBLE[0] == Status.OPEN
        assert list(dialog.status_combo.cget("values")) == list(Status.ALL) + ["all"]
    finally:
        root.destroy()
        db.db.close()


def test_spfm5_spfm4_the_default_hides_the_other_two_and_a_choice_brings_them_back(tmp_path):
    """SPF-M5/M4 -- Open only at the default, and the list redraws on a change.

    SPF-M5 is a narrowing of today's behaviour: ``refresh`` passed no
    ``status_filter`` to ``get_all_items``, which only filters when given one,
    so the picker listed completed and canceled candidates with no way to
    exclude them.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")
        _item(db, "Live one", status=Status.OPEN)
        _item(db, "Finished one", status=Status.COMPLETED)
        _item(db, "Dropped one", status=Status.CANCELED)

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        assert [t for t in _row_titles(dialog) if "one" in t] == ["Live one (Me)"]

        dialog.status_var.set(Status.COMPLETED)
        assert [t for t in _row_titles(dialog) if "one" in t] == ["Finished one (Me)"]

        dialog.status_var.set("all")
        assert sorted(t for t in _row_titles(dialog) if "one" in t) == [
            "Dropped one (Me)", "Finished one (Me)", "Live one (Me)"]
    finally:
        root.destroy()
        db.db.close()


def test_spfm6_status_and_search_compose(tmp_path):
    """SPF-M6 -- both filters apply, and neither touches the No Parent row."""
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")
        _item(db, "Alpha live", status=Status.OPEN)
        _item(db, "Alpha done", status=Status.COMPLETED)
        _item(db, "Beta done", status=Status.COMPLETED)

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        dialog.status_var.set(Status.COMPLETED)
        dialog.search_var.set("alpha")

        assert [t for t in _row_titles(dialog) if "Alpha" in t or "Beta" in t] == [
            "Alpha done (Me)"]
        assert NO_PARENT_ROW in _labels(dialog.scroll_frame)
    finally:
        root.destroy()
        db.db.close()


# ----------------------------------------------- SPF-M7 the empty states ----


@pytest.mark.parametrize("seed, choice, search, expected", [
    # nothing survives the descendant exclusion
    ([], Status.OPEN, "", "No available parent items found"),
    # items exist, none has the chosen status
    ([(Status.OPEN, "Live one")], Status.CANCELED, "",
     "No canceled items to pick from"),
    # items have the status, none matches the search
    ([(Status.OPEN, "Live one")], Status.OPEN, "zzz",
     "No items match 'zzz'"),
    # both exclude everything: the status message wins (D5)
    ([(Status.OPEN, "Live one")], Status.COMPLETED, "zzz",
     "No completed items to pick from"),
])
def test_spfm7_each_empty_list_says_why(tmp_path, seed, choice, search, expected):
    """SPF-M7/D5 -- three causes, three messages, status named before search.

    Naming the search text when the status filter is what emptied the list
    sends the user to the wrong control, and the status default is the one
    they did not type.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")
        for status, title in seed:
            _item(db, title, status=status)

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        dialog.status_var.set(choice)
        dialog.search_var.set(search)

        assert expected in _labels(dialog.scroll_frame)
        assert _row_titles(dialog) == []
    finally:
        root.destroy()
        db.db.close()


# ----------------------------------------- SPF-M8 the preserved controls ----


def test_spfm8_every_existing_control_survives(tmp_path):
    """SPF-M8 -- the dialog's controls are a contract (ui-regression.md).

    Search box, the five column headings, the No Parent row with its Clear
    Parent button, a Select per candidate, and Cancel. The Status combo is
    asserted to share the header row with the search box rather than by
    pixel fit: ``winfo_width`` is degenerate on a withdrawn window (IDC-F15),
    so a geometry assertion here could not fail.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")
        _item(db, "Candidate")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        labels = _labels(dialog)
        buttons = {b.cget("text") for b in _buttons(dialog)}

        for heading in ("Immediate Step (Who)", "Priority", "Due Date",
                        "Status", "Actions"):
            assert heading in labels, heading
        assert NO_PARENT_ROW in labels
        assert buttons == {"Clear Parent", "Select", "Cancel"}
        assert dialog.search_entry.master is dialog.status_combo.master
        assert len(_select_buttons(dialog.scroll_frame)) == 1
    finally:
        root.destroy()
        db.db.close()


# ------------------------------- SPF-D7/D8/D9 the control, not the variable ----


def test_spfd8_the_status_box_cannot_be_typed_into(tmp_path):
    """SPF-D8 -- the combo is readonly.

    ``CTkComboBox``'s state defaults to NORMAL and binds the var as its inner
    entry's ``textvariable``, so a plain combo accepts typing: "compl" is in
    no vocabulary, so the filter widens to every status while the box reads
    "compl". Readonly is the repo's existing answer (vision_elements.py:66).
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        assert dialog.status_combo.cget("state") == "readonly"
    finally:
        root.destroy()
        db.db.close()


def test_spfd7_one_dropdown_selection_redraws_the_list_once(tmp_path):
    """SPF-D7 -- driving the widget, not the variable, redraws exactly once.

    ``_dropdown_callback`` is what the dropdown button calls. It clears the
    entry and then inserts the value, which writes the bound var twice -- the
    first time with ``""``, a value in no vocabulary, which would rebuild the
    list with no status filter at all before throwing it away.
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")
        _item(db, "Live one", status=Status.OPEN)
        _item(db, "Finished one", status=Status.COMPLETED)

        dialog = SetParentDialog(root, db, subject.id, subject.title)

        real_refresh = dialog.refresh
        calls = []

        def counted():
            calls.append(1)
            real_refresh()

        dialog.refresh = counted
        dialog.status_combo._dropdown_callback(Status.COMPLETED)

        assert len(calls) == 1
        assert dialog.status_var.get() == Status.COMPLETED
        assert [t for t in _row_titles(dialog) if "one" in t] == ["Finished one (Me)"]
    finally:
        root.destroy()
        db.db.close()


def test_spfd9_the_title_is_packed_last_so_it_yields_the_header_row(tmp_path):
    """SPF-D9 -- the title is the last child packed into the header.

    Pack satisfies earlier-packed children from the cavity first, so the last
    one packed is what a narrow header starves. With the title packed first, a
    long Immediate Step clipped the Status box off the row. Asserted on pack
    order, which is real on a withdrawn window, rather than on width, which is
    not (IDC-F15).
    """
    db = _db(tmp_path)
    root = withdrawn_root()
    try:
        subject = _item(db, "Subject")

        dialog = SetParentDialog(root, db, subject.id, subject.title)
        header = dialog.status_combo.master
        order = list(header.pack_slaves())

        assert order[-1].cget("text").startswith("Select Parent for:")
        assert order.index(dialog.status_combo) < order.index(order[-1])
        # Every header control is still packed into the row, not merely
        # parented to it: pack_forget leaves ``master`` intact.
        assert dialog.search_entry in order
        assert "Status:" in [
            w.cget("text") for w in order if isinstance(w, ctk.CTkLabel)]
    finally:
        root.destroy()
        db.db.close()
