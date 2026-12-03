"""The Item Editor's Description / Next Action divider and pop-out windows.

Spec: docs/spec_2026-12-03_editor_text_panels.md

Every test here builds its windows withdrawn, so none takes the
``mapped_windows`` fixture and the count asserted by
``tests/test_ci_contract.py::test_the_documented_mapped_window_count_is_the_real_one``
does not move. A withdrawn window reports ``winfo_height() == 1``, which is why
the clamp lives in ``screens/text_split.py`` as pure arithmetic and the drag
tests set the drag's measured total themselves (named ``_text_drag_total``,
the one value ``_start_text_drag`` reads off the screen).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from conftest import withdrawn_root
from src.getmoredone.app_settings import AppSettings
from src.getmoredone.models import ActionItem
from src.getmoredone.screens.item_editor import ItemEditorDialog
from src.getmoredone.screens.item_editor_dialogs import SetParentDialog
from src.getmoredone.screens.item_editor_text_panels import TEXT_FIELDS
from src.getmoredone.screens.text_popout import (
    MIN_POPOUT_HEIGHT,
    MIN_POPOUT_WIDTH,
    TextPopoutWindow,
    size_from_geometry,
)
from src.getmoredone.screens.text_split import (
    DEFAULT_TEXT_SPLIT_RATIO,
    MIN_TEXT_HEIGHT,
    WEIGHT_TOTAL,
    clamp_text_ratio,
    ratio_after_drag,
    weights_for_ratio,
)


def _db(item=None):
    db = MagicMock()
    db.get_defaults.return_value = None
    db.get_all_contacts.return_value = []
    db.get_distinct_groups.return_value = []
    db.get_distinct_categories.return_value = []
    db.get_item_links.return_value = []
    db.get_action_item.return_value = item
    return db


@pytest.fixture(autouse=True)
def _editor_is_never_mapped(monkeypatch):
    """Build the editor without the deiconify its construction ends with.

    ``ItemEditorDialog._finalize_dialog_window`` centres the dialog and maps
    it. conftest withdraws it again immediately, so nothing is drawn -- but on
    macOS the map itself activates the test process and takes keyboard focus
    from whoever is using the machine, once per dialog, and this file builds a
    dialog per test.

    No test here reads a pixel: grid rows, widget options, window titles and
    settings all resolve on a window that was never mapped. So the step is
    skipped and the layout pass it exists for is kept.
    ``test_these_tests_never_map_a_window`` is the guard on that claim.
    """
    monkeypatch.setattr(ItemEditorDialog, "_finalize_dialog_window",
                        lambda self: self.update_idletasks())


def _dialog(item=None, item_id=None, on_close_callback=None):
    """A real editor on a withdrawn root. Teardown is conftest's."""
    root = withdrawn_root()
    dialog = ItemEditorDialog(root, _db(item), item_id=item_id,
                              vps_manager=MagicMock(),
                              on_close_callback=on_close_callback)
    dialog.update_idletasks()
    return dialog


def test_these_tests_never_map_a_window():
    """The editors built here stay off screen, so a run cannot steal focus.

    Not decoration: before ``_editor_is_never_mapped`` every test in this file
    mapped a window for as long as it took conftest to withdraw it again, and
    on macOS that is enough to pull the keyboard away from the person at the
    machine. ``winfo_ismapped`` is the thing the WindowServer acts on.
    """
    dialog = _dialog()

    assert dialog.winfo_ismapped() == 0
    assert dialog.text_split_handle.winfo_exists()


@pytest.fixture
def kept_settings():
    """Restore the three fields this batch added after a test writes them.

    ``conftest._isolate_user_settings`` keeps the suite out of the user's real
    file but is session-scoped, so a persistence test would otherwise leave its
    ratio behind for every later test in the run.
    """
    names = ("item_editor_text_split_ratio", "item_editor_popout_width",
             "item_editor_popout_height")
    before = AppSettings.load()
    yield before
    after = AppSettings.load()
    for name in names:
        setattr(after, name, getattr(AppSettings, name))
    after.save()


# --------------------------------------------------------------------- TBR-M1
def test_tbrm1_a_drag_handle_sits_between_the_two_text_boxes():
    """The divider exists, carries the vertical-resize cursor, and is between.

    "Between" by grid row, not by eye: a handle gridded below both boxes would
    still look like a handle and would resize nothing a user expects.
    """
    dialog = _dialog()

    handle = dialog.text_split_handle
    assert handle.cget("cursor") == "sb_v_double_arrow"

    desc_row = dialog.description_text.grid_info()["row"]
    next_row = dialog.next_action_text.grid_info()["row"]
    handle_row = handle.grid_info()["row"]
    assert desc_row < handle_row < next_row, (desc_row, handle_row, next_row)


def test_tbrm1_dragging_the_handle_moves_the_ratio_in_the_direction_dragged():
    """Down gives Description the space; up gives it to Next Action.

    ``_text_drag_total`` is set after the press because the editor is withdrawn
    and both boxes measure 1px, which ``ratio_after_drag`` correctly refuses to
    re-split. The press/motion/release wiring is what is under test here; the
    arithmetic it calls has its own tests below.
    """
    dialog = _dialog()
    dialog.text_split_ratio = 0.5
    dialog.apply_text_split()

    dialog._start_text_drag(SimpleNamespace(y_root=500))
    dialog._text_drag_total = 400
    dialog._do_text_drag(SimpleNamespace(y_root=560))
    down = dialog.text_split_ratio
    assert down > 0.5, down

    dialog._end_text_drag()
    dialog._start_text_drag(SimpleNamespace(y_root=500))
    dialog._text_drag_total = 400
    dialog._do_text_drag(SimpleNamespace(y_root=440))
    assert dialog.text_split_ratio < down


def test_tbrm1_a_motion_event_with_no_press_before_it_changes_nothing():
    """The handler cannot be driven by a stray motion event."""
    dialog = _dialog()
    dialog.text_split_ratio = 0.42
    dialog._text_drag_start_y = None

    dialog._do_text_drag(SimpleNamespace(y_root=9999))

    assert dialog.text_split_ratio == 0.42


# --------------------------------------------------------------------- TBR-M2
def test_tbrm2_the_split_is_applied_as_row_weights_that_sum_to_one_hundred():
    dialog = _dialog()
    dialog.text_split_ratio = 0.75
    dialog.apply_text_split()

    rows = dialog._text_split_rows
    upper = dialog.left_col.grid_rowconfigure(rows["description"])["weight"]
    lower = dialog.left_col.grid_rowconfigure(rows["next_action"])["weight"]

    assert (upper, lower) == (75, 25)
    assert upper + lower == WEIGHT_TOTAL


def test_tbrm2_both_text_rows_keep_a_non_zero_weight():
    """The regression guard for "a taller editor still grows both boxes".

    A weight of 0 on either row is the one value that stops that row taking any
    of the window's extra height, which is the behaviour the divider must not
    cost the user. Checked at the extremes, where rounding would produce it.
    """
    dialog = _dialog()
    rows = dialog._text_split_rows

    for ratio in (0.001, 0.01, 0.5, 0.99, 0.999):
        dialog.text_split_ratio = ratio
        dialog.apply_text_split()
        upper = dialog.left_col.grid_rowconfigure(rows["description"])["weight"]
        lower = dialog.left_col.grid_rowconfigure(rows["next_action"])["weight"]
        assert upper >= 1 and lower >= 1, (ratio, upper, lower)


def test_tbrm2_each_text_row_carries_the_minimum_height():
    """The floor is on the rows too, not only in the drag arithmetic.

    Read off the editor as ``create_form`` leaves it -- no ``apply_text_split``
    call here, or the test would pass an editor that never applied the split.
    """
    dialog = _dialog()
    rows = dialog._text_split_rows

    for field in TEXT_FIELDS:
        assert dialog.left_col.grid_rowconfigure(
            rows[field])["minsize"] == MIN_TEXT_HEIGHT


# --------------------------------------------------------------------- TBR-M3
def test_tbrm3_neither_box_can_be_dragged_below_the_minimum():
    total = 400
    hard_down = ratio_after_drag(0.5, total, 10_000)
    hard_up = ratio_after_drag(0.5, total, -10_000)

    assert hard_down * total == pytest.approx(total - MIN_TEXT_HEIGHT)
    assert hard_up * total == pytest.approx(MIN_TEXT_HEIGHT)
    # And the other box always keeps the minimum too.
    assert (1 - hard_down) * total == pytest.approx(MIN_TEXT_HEIGHT)


def test_tbrm3_a_zero_or_negative_total_height_returns_the_ratio_unchanged():
    """A window not yet laid out, and one too short to seat both minimums."""
    for total in (0, -50, 1, 2 * MIN_TEXT_HEIGHT - 1):
        assert ratio_after_drag(0.4, total, 120) == 0.4


def test_tbrm3_a_drag_inside_the_range_moves_by_exactly_the_pixels_dragged():
    """Not just clamped at the ends: the middle of the range tracks the mouse."""
    assert ratio_after_drag(0.5, 400, 40) == pytest.approx(240 / 400)
    assert ratio_after_drag(0.5, 400, -40) == pytest.approx(160 / 400)


def test_tbrm3_weights_for_ratio_rounds_to_the_nearer_hundredth():
    assert weights_for_ratio(0.5) == (50, 50)
    assert weights_for_ratio(0.333) == (33, 67)
    assert weights_for_ratio(0.666) == (67, 33)


# --------------------------------------------------------------------- TBR-M4
def test_tbrm4_the_ratio_is_saved_on_release_and_read_back_when_the_editor_opens(
        kept_settings):
    dialog = _dialog()
    dialog.text_split_ratio = 0.7
    dialog._end_text_drag()

    assert AppSettings.load().item_editor_text_split_ratio == pytest.approx(0.7)

    reopened = _dialog()
    assert reopened.text_split_ratio == pytest.approx(0.7)
    rows = reopened._text_split_rows
    assert reopened.left_col.grid_rowconfigure(
        rows["description"])["weight"] == 70


def test_tbrm4_a_stored_ratio_outside_the_open_unit_interval_falls_back_to_the_default(
        kept_settings):
    """0.0 and 1.0 included: both are a collapsed box, not a split."""
    for stored in (0.0, 1.0, -1.0, 2.5, float("nan"), "abc", None):
        assert clamp_text_ratio(stored) == DEFAULT_TEXT_SPLIT_RATIO, stored

    settings = AppSettings.load()
    settings.item_editor_text_split_ratio = 0.0
    settings.save()

    assert _dialog().text_split_ratio == DEFAULT_TEXT_SPLIT_RATIO


def test_tbrm4_a_valid_stored_ratio_is_not_quietly_replaced():
    """The mutation guard for the test above: clamp_text_ratio must pass good
    values through, or a divider would be forgotten every time."""
    for stored in (0.25, 0.5, 0.9, "0.4"):
        assert clamp_text_ratio(stored) == pytest.approx(float(stored))


# --------------------------------------------------------------------- TPO-M1
def test_tpom1_each_text_field_has_a_pop_out_button():
    dialog = _dialog()

    for field, (label, _attr) in TEXT_FIELDS.items():
        button = getattr(dialog, f"popout_{field}_button")
        assert button.cget("text") == "Pop Out", field
        assert button.winfo_exists()


# --------------------------------------------------------------------- TPO-M2
def test_tpom2_the_pop_out_opens_with_the_fields_current_text_and_names_the_field():
    item = ActionItem(id="i1", who="Self", title="Write the thing",
                      description="para one", next_action="step one")
    dialog = _dialog(item=item, item_id="i1")

    dialog.open_text_popout("description")
    dialog.open_text_popout("next_action")

    desc = dialog.text_popouts["description"]
    nxt = dialog.text_popouts["next_action"]
    assert desc.current_text() == "para one"
    assert nxt.current_text() == "step one"
    assert desc.title() == "Description — Write the thing"
    assert nxt.title() == "Next Action — Write the thing"


def test_tpom2_an_untitled_new_item_is_named_rather_than_left_blank():
    dialog = _dialog()

    dialog.open_text_popout("description")

    assert dialog.text_popouts["description"].title() == (
        "Description — New Action Item")


# --------------------------------------------------------------------- TPO-M3
def test_tpom3_editing_in_the_pop_out_reaches_the_inline_textbox():
    """Typing in the pop-out lands in the box the save path reads.

    The handler is called rather than a key event generated: Tk will not
    deliver a keyboard event to a withdrawn window (measured -- the binding is
    registered and ``event_generate`` fires nothing), and every window in this
    suite is withdrawn. That the handler is reachable from typing at all is the
    second assertion, and real typing is step 4 of the spec's manual checklist.
    """
    dialog = _dialog()
    dialog.open_text_popout("description")
    popout = dialog.text_popouts["description"]

    popout.text.insert("1.0", "typed in the pop-out")
    popout._changed()

    assert dialog.description_text.get("1.0", "end-1c") == "typed in the pop-out"

    # Bound on the inner tkinter.Text, because ``CTkTextbox.bind`` forwards
    # there; both sequences, so an edit made with the mouse is covered too.
    bound = popout.text._textbox.bind()
    assert "<KeyRelease>" in bound and "<<Paste>>" in bound, bound


def test_tpom3_the_pop_out_writes_nothing_to_the_database():
    """The editor keeps one save path, and the pop-out is not it."""
    item = ActionItem(id="i1", who="Self", title="T", description="before")
    dialog = _dialog(item=item, item_id="i1")
    dialog.db_manager.reset_mock()

    dialog.open_text_popout("description")
    popout = dialog.text_popouts["description"]
    popout.set_text("after")
    popout.close()

    assert dialog.db_manager.update_action_item.call_count == 0
    assert dialog.db_manager.create_action_item.call_count == 0
    assert dialog.db_manager.add_action_item.call_count == 0


def test_tpom3_the_saved_item_carries_text_typed_only_in_the_pop_out():
    """No keystroke event at all: the save path pulls from the pop-out itself.

    This is the one that matters. A text drag, a platform edit menu or a
    programmatic change fires no ``<KeyRelease>``, so without the sync inside
    ``build_item_from_form`` the editor would save the pre-pop-out string and
    report success (P6).
    """
    dialog = _dialog()
    dialog.title_entry.insert(0, "Task")
    dialog.open_text_popout("description")
    dialog.open_text_popout("next_action")
    dialog.text_popouts["description"].set_text("description only in pop-out")
    dialog.text_popouts["next_action"].set_text("next action only in pop-out")

    built = dialog.build_item_from_form(None)

    assert built.description == "description only in pop-out"
    assert built.next_action == "next action only in pop-out"


def test_tpom3_create_sub_item_sees_pop_out_text():
    """Add Subtasks reads Next Action, so it reads the pop-out too."""
    parent = ActionItem(id="p1", who="Self", title="Parent")
    dialog = _dialog(item=parent, item_id="p1")
    dialog.open_text_popout("next_action")
    dialog.text_popouts["next_action"].set_text("first line\nsecond line")

    dialog.create_sub_item()

    titles = [call.args[0].title
              for call in dialog.db_manager.create_action_item.call_args_list]
    assert titles == ["Parent - first line", "Parent - second line"]


def test_tpom3_sync_drops_a_pop_out_that_has_been_destroyed():
    """A closed window must not be consulted, or the sync raises into a save."""
    dialog = _dialog()
    dialog.open_text_popout("description")
    dialog.text_popouts["description"].destroy()

    dialog.sync_text_popouts()

    assert "description" not in dialog.text_popouts


# --------------------------------------------------------------------- TPO-M4
def test_tpom4_the_inline_box_is_read_only_while_its_pop_out_is_open_and_editable_after():
    """Two editable copies of one string is the bug this prevents.

    Tk ignores an insert into a disabled text widget silently, so the check is
    behavioural: an insert attempt while popped out must leave the text alone,
    and the same insert after closing must land.
    """
    dialog = _dialog()
    dialog.open_text_popout("description")
    dialog.text_popouts["description"].set_text("from the pop-out")

    dialog.description_text.insert("1.0", "typed inline while popped out")
    assert "typed inline" not in dialog.description_text.get("1.0", "end-1c")

    dialog.text_popouts["description"].close()
    assert dialog.description_text.get("1.0", "end-1c") == "from the pop-out"

    dialog.description_text.insert("end", " and inline again")
    assert dialog.description_text.get("1.0", "end-1c") == (
        "from the pop-out and inline again")


def test_tpom4_the_other_fields_box_stays_editable():
    """Popping one field out must not freeze the other."""
    dialog = _dialog()
    dialog.open_text_popout("description")

    dialog.next_action_text.insert("1.0", "still typing here")

    assert dialog.next_action_text.get("1.0", "end-1c") == "still typing here"


def test_tpom4_a_second_click_reuses_the_open_window():
    dialog = _dialog()
    dialog.open_text_popout("description")
    first = dialog.text_popouts["description"]

    dialog.open_text_popout("description")

    assert dialog.text_popouts["description"] is first
    assert len(dialog.text_popouts) == 1


def test_tpom4_a_field_whose_window_was_destroyed_can_be_popped_out_again():
    dialog = _dialog()
    dialog.open_text_popout("description")
    dialog.text_popouts["description"].destroy()

    dialog.open_text_popout("description")

    assert dialog.text_popouts["description"].winfo_exists()


# --------------------------------------------------------------------- TPO-M5
def test_tpom5_closing_the_editor_syncs_and_destroys_an_open_pop_out(monkeypatch):
    dialog = _dialog()
    dialog.open_text_popout("description")
    popout = dialog.text_popouts["description"]
    popout.set_text("written as the editor closed")

    dialog.close_text_popouts()

    assert dialog.description_text.get("1.0", "end-1c") == (
        "written as the editor closed")
    assert not popout.winfo_exists()
    assert dialog.text_popouts == {}

    # And the editor's own close goes through that. The moment worth reading
    # is inside ``destroy()``, after the pop-outs have closed and before
    # ``super().destroy()`` -- the only point at which the inline box holds
    # the synced text and still exists. The wrapper below reads it there; the
    # real method still runs. Asserting on the destroyed window instead would
    # prove nothing: Tk destroys a child Toplevel with its parent whether the
    # editor synced it or not.
    #
    # It also pins the order. Move the close after the delegation and the box
    # is gone by the time the wrapper looks, so nothing is recorded.
    seen = []
    real_close = ItemEditorDialog.close_text_popouts

    def _close_then_read_the_inline_box(self):
        real_close(self)
        seen.append(self.next_action_text.get("1.0", "end-1c"))

    second = _dialog()
    second.open_text_popout("next_action")
    orphan = second.text_popouts["next_action"]
    orphan.set_text("unsynced when the editor closed")
    monkeypatch.setattr(ItemEditorDialog, "close_text_popouts",
                        _close_then_read_the_inline_box)

    second.on_dialog_close()

    assert seen == ["unsynced when the editor closed"]
    assert not orphan.winfo_exists()


def test_tpom5_every_path_that_tears_the_editor_down_closes_its_pop_outs():
    """Not just on_dialog_close: View Parent and Set Wk Tactic destroy too.

    Both call ``self.destroy()`` directly, and Tk's cascade destroys a child
    window *without* running its close handler -- so the pop-out's text never
    reached the inline box and its size was never remembered. Found by the
    pre-push gate, not by the first round of these tests, which only exercised
    ``on_dialog_close``. ``_closed`` is readable after the window is gone,
    because it is a Python attribute rather than a Tk one.
    """
    parent = ActionItem(id="p1", who="Self", title="Parent")

    viewer = _dialog(item=parent, item_id="c1")
    viewer.open_text_popout("description")
    from_view_parent = viewer.text_popouts["description"]
    viewer.view_parent_item("p1")
    assert from_view_parent._closed, "View Parent orphaned the pop-out"

    refiler = _dialog(item=parent, item_id="p1")
    refiler.open_text_popout("next_action")
    from_refile = refiler.text_popouts["next_action"]
    refiler.apply_weekly_tactic_selection("wa1", None, "Week 1", "w1")
    assert from_refile._closed, "Set Wk Tactic orphaned the pop-out"

    # The fourth path, and the one two gate rounds missed: Cancel holds
    # ``self.destroy`` as a button command, so a grep for the call with its
    # parentheses never saw it. Found by the cold pass in the other failure
    # family that AGENTS.md requires after a high-severity finding. It had a
    # guarded method of its own for one batch; now ``destroy`` is the choke
    # point and the button needs nothing but the call below.
    canceller = _dialog(item=parent, item_id="p1")
    canceller.open_text_popout("description")
    from_cancel = canceller.text_popouts["description"]
    canceller.destroy()
    assert from_cancel._closed, "Cancel orphaned the pop-out"


def test_tpom5_destroying_the_window_behind_the_editor_closes_its_pop_outs():
    """The sixth path, which no explicit close could have covered.

    Quitting the app, or closing a parent editor the user opened this one
    from, destroys the editor as a child widget. Nothing in this app calls a
    method on it first -- Tk does the tear-down itself.

    It reaches the guard because ``tkinter.BaseWidget.destroy`` calls each
    child's *Python* ``destroy`` in turn, so the override runs for the editor
    before Tcl is told to take the tree down. Six explicit calls at six call
    sites never covered this one; the override gets it for nothing, which is
    the argument for the override.

    The root here belongs to this test -- ``_dialog`` builds a fresh one per
    call -- so destroying it takes nothing another test needs. Destroying a
    root takes the Tcl interpreter with it, so ``winfo_exists`` cannot be
    asked afterwards; both assertions below read Python state, which survives.
    """
    dialog = _dialog()
    dialog.open_text_popout("description")
    popout = dialog.text_popouts["description"]

    dialog.master.destroy()

    assert popout._closed, (
        "the app window closing orphaned the pop-out: its text never reached "
        "the item and its size was never remembered")
    assert dialog.text_popouts == {}


def test_tpom5_set_parent_reopening_the_editor_closes_its_pop_outs():
    """The fifth and sixth paths, and the ones no grep in item_editor.py sees.

    ``SetParentDialog`` calls ``self.parent_dialog.destroy()`` -- the editor
    torn down by another object, from another module -- so neither the search
    for ``self.destroy()`` nor the one for ``command=self.`` that found Cancel
    could reach it. Set Parent is modal but leaves the editor alive behind it,
    so a pop-out can be open when Select or Clear fires.

    Driven unbound against a stub, because a real ``SetParentDialog`` calls
    ``grab_set`` on a window this suite keeps withdrawn. Everything the method
    touches on the editor side is the real editor.
    """
    parent = ActionItem(id="p1", who="Self", title="Parent")

    for label, drive in (
        ("Select", lambda stub: SetParentDialog.select_parent(stub, "p1")),
        ("Clear", lambda stub: SetParentDialog.clear_parent(stub)),
    ):
        editor = _dialog(item=parent, item_id="c1")
        editor.open_text_popout("next_action")
        popout = editor.text_popouts["next_action"]

        stub = SimpleNamespace(
            parent_dialog=editor,
            db_manager=editor.db_manager,
            current_item_id="c1",
            vps_manager=MagicMock(),
            on_close_callback=None,
            destroy=lambda: None,
        )
        stub._reopen_parent_editor = lambda: SetParentDialog._reopen_parent_editor(stub)

        drive(stub)

        assert popout._closed, f"{label} orphaned the pop-out"


def test_tpom5_the_cancel_button_closes_the_pop_outs_with_the_editor():
    """Cancel through the callable the button really holds, not a method name.

    The original bug was that ``command=self.destroy`` held the method
    without calling it, so every search for the call missed it. Reading the
    command back off the button and invoking it is the one drive that cannot
    miss it the same way: it fails if Cancel is ever wired to something that
    does not go through ``ItemEditorDialog.destroy``.
    """
    dialog = _dialog()
    dialog.open_text_popout("next_action")
    popout = dialog.text_popouts["next_action"]
    popout.set_text("typed, then Cancel")

    dialog.btn_cancel.cget("command")()

    assert popout._closed, "Cancel orphaned the pop-out"
    assert not dialog.winfo_exists()


def test_tpom3_the_note_seed_reads_an_open_pop_out():
    """Create Note builds its seed from the live fields, pop-out included.

    On an existing item nothing else on that path syncs:
    ``save_item_if_needed`` returns as soon as it sees an item_id and never
    reaches ``build_item_from_form``, so the seed was built from the read-only
    inline mirror and the user's typing was simply absent from the note.
    """
    item = ActionItem(id="i1", who="Self", title="T", description="")
    dialog = _dialog(item=item, item_id="i1")
    dialog.open_text_popout("description")
    dialog.text_popouts["description"].text.insert("1.0", "typed in the pop-out")

    seed = dialog._build_note_seed_content()

    assert "## Description" in seed
    assert "typed in the pop-out" in seed


def test_tpom5_a_timer_reload_refreshes_an_open_pop_out():
    """The timer wrote to this item while the editor sat open behind it.

    Without the refresh the pop-out would still hold the pre-reload text and
    put it back over the timer's work at its next keystroke.
    """
    item = ActionItem(id="i1", who="Self", title="T",
                      description="before", next_action="na before")
    dialog = _dialog(item=item, item_id="i1")
    dialog._pre_timer_field_values = dialog._current_timer_field_values()
    dialog.open_text_popout("description")

    dialog.db_manager.get_action_item.return_value = ActionItem(
        id="i1", who="Self", title="T",
        description="written by the timer", next_action="na before")
    dialog._reload_editable_notes()

    assert dialog.text_popouts["description"].current_text() == (
        "written by the timer")
    assert dialog.description_text.get("1.0", "end-1c") == (
        "written by the timer")


def test_tpom5_a_reload_does_not_leave_a_popped_out_box_editable():
    """The reload lifts the read-only state to write, and must put it back."""
    item = ActionItem(id="i1", who="Self", title="T", description="before")
    dialog = _dialog(item=item, item_id="i1")
    dialog._pre_timer_field_values = dialog._current_timer_field_values()
    dialog.open_text_popout("description")

    dialog.db_manager.get_action_item.return_value = ActionItem(
        id="i1", who="Self", title="T", description="reloaded")
    dialog._reload_editable_notes()

    dialog.description_text.insert("1.0", "typed inline")
    assert "typed inline" not in dialog.description_text.get("1.0", "end-1c")


# --------------------------------------------------------------------- TPO-M6
def test_tpom6_the_pop_out_size_is_saved_on_close_and_used_on_the_next_open(
        kept_settings):
    """Read from ``wm geometry``, not ``winfo_width``, which is 1 off screen."""
    dialog = _dialog()
    dialog.open_text_popout("description")
    popout = dialog.text_popouts["description"]
    popout.geometry("800x650+10+10")
    # ``wm geometry`` reports the previous request until Tk has processed this
    # one, which is what a real user's resize gives it time to do.
    popout.update_idletasks()

    popout.close()

    stored = AppSettings.load()
    assert (stored.item_editor_popout_width,
            stored.item_editor_popout_height) == (800, 650)

    reopened = _dialog()
    reopened.open_text_popout("description")
    reopened.text_popouts["description"].update_idletasks()
    assert reopened.text_popouts["description"].geometry().startswith("800x650")


def test_tpom6_a_size_below_the_minimum_is_not_written_back():
    """A 1x1 geometry is a window that was never on screen, not a size."""
    assert size_from_geometry("1x1+0+0") is None
    assert size_from_geometry("") is None
    assert size_from_geometry("not a geometry") is None
    assert size_from_geometry(
        f"{MIN_POPOUT_WIDTH}x{MIN_POPOUT_HEIGHT}+0+0") == (
            MIN_POPOUT_WIDTH, MIN_POPOUT_HEIGHT)
    assert size_from_geometry("900x700+120+40") == (900, 700)


def test_tpom6_closing_twice_reports_once():
    """Done and the window manager's close both arrive at ``close``."""
    root = withdrawn_root()
    closes = []
    popout = TextPopoutWindow(root, "Description", "T", "text",
                              on_close=lambda value: closes.append(value))

    popout.close()
    popout.close()

    assert closes == ["text"]


def test_tpom6_the_window_stands_alone_without_settings():
    """No settings object: it opens at the defaults and writes nothing.

    The window is used by one caller today, which always passes settings. The
    size write is the only thing in it that reaches outside itself, so "no
    settings" must mean "no write" rather than an AttributeError at close.
    """
    root = withdrawn_root()
    before = AppSettings.load()
    popout = TextPopoutWindow(root, "Next Action", "T", "", settings=None)
    popout.update_idletasks()
    assert popout.geometry().startswith(
        f"{AppSettings.item_editor_popout_width}x"
        f"{AppSettings.item_editor_popout_height}")

    popout.geometry("820x660+0+0")
    popout.update_idletasks()
    popout.close()

    after = AppSettings.load()
    assert (after.item_editor_popout_width, after.item_editor_popout_height) == (
        before.item_editor_popout_width, before.item_editor_popout_height)
