# Description and Next Action: resizable, and poppable out

**Date:** 2026-12-03 **Status:** built
**Prefixes:** `TBR` (text box resize), `TPO` (text pop-out)

## 1. Why

On the Edit Action Item screen (`screens/item_editor.py`) Description and Next
Action are two `CTkTextbox` widgets of `height=100` in the left column, each in
a grid row with `weight=1`. Between them the user can change nothing: the only
way to get more room for either is to make the whole editor window taller, and
that gives both of them the same extra. An item whose Description is three
paragraphs and whose Next Action is one line reads in a 100px slot either way.

Two changes, both about reading and editing comfort:

- a drag handle between the two boxes, so the vertical space they already
  share can be re-split (`TBR`);
- a "Pop Out" button on each, opening that one field in its own resizable
  window (`TPO`).

The second has a precedent in this app: `TimerWindow` has a "Pop Out" button
that opens `NextActionWindow` (`screens/timer_window_dialogs.py`). The button
text and the secondary button style are taken from it deliberately. **Its save
contract is not.** `NextActionWindow` writes to the database itself; the
editor's pop-out must not, because the editor may be holding an item that has
no row yet, and because the editor already owns exactly one write path
(`build_item_from_form`). See `TPO-M3`.

## 2. TBR — the two boxes are re-sizable against each other

**TBR-M1.** A drag handle sits between the Description box and the Next Action
label in the editor's left column: its own grid row, full width, `height=6`,
`cursor="sb_v_double_arrow"`, the same `("gray70", "gray30")` fill as the
existing column sash, so the two handles in one window read as one idea.
Dragging it down gives Description the space and takes it from Next Action;
dragging up does the reverse.

**TBR-M2.** The split is held as a **ratio**, not as two pixel heights, and is
applied as the two rows' `grid_rowconfigure(weight=...)` — `round(ratio * 100)`
and the remainder. This is the criterion that keeps the current behaviour:
making the editor window taller still grows **both** boxes, in proportion,
which is what it does today (`docs/AGENT_UI_REGRESSION_POLICY.md` — the
existing behaviour of an existing control is part of the contract). Each
textbox's requested `height` drops from 100 to `MIN_TEXT_HEIGHT`, so nearly all
of the left column's spare height is distributed by weight and the on-screen
split tracks the ratio instead of trailing a 100px base in each row.

**TBR-M3.** Neither box can be dragged below `MIN_TEXT_HEIGHT = 60` pixels.
The clamp and the drag arithmetic are **pure functions** in a new module,
`screens/text_split.py`:

```
ratio_after_drag(start_ratio, total_px, delta_px, min_px=MIN_TEXT_HEIGHT) -> float
weights_for_ratio(ratio) -> tuple[int, int]
```

Pure because a withdrawn Tk window reports `winfo_height() == 1`, so a test
that read real pixels would need the `mapped_windows` fixture, which takes
keyboard focus and is skipped in the documented local workflow. **No test added
by this batch takes that fixture, so the count asserted by
`tests/test_ci_contract.py::test_the_documented_mapped_window_count_is_the_real_one`
does not move.**

**TBR-M4.** The ratio persists: `AppSettings.item_editor_text_split_ratio`,
default `0.5`, written on drag release and read when the editor is built. A
stored value that is NaN, `<= 0.0` or `>= 1.0` falls back to the default rather
than opening an editor with a collapsed box — the rule `SplitPanel._load_ratio`
already applies to the VSP dividers.

## 3. TPO — either field in its own window

**TPO-M1.** The Description and Next Action label rows each become a row frame
holding the label and a `Pop Out` button (`button_style("secondary")`,
`width=90`, `height=22`, matching the existing `View Parent` button on the
parent row).

**TPO-M2.** The button opens `TextPopoutWindow` (new module
`screens/text_popout.py`), a `CTkToplevel`: title `Description — <item title>`
or `Next Action — <item title>` (`New Action Item` when the item has no title
yet), one `CTkTextbox` with `wrap="word"` filling the window, the field's
current text in it, focus in the textbox, and a `Done` button
(`button_style("primary")`) that closes the window.

**TPO-M3.** **The pop-out never touches the database.** The inline textbox in
the editor stays the single source of truth: the pop-out mirrors its text into
that textbox on `<KeyRelease>`, on `<<Paste>>`, and on close, and the editor's
`Save` is still the only thing that writes. Because keystroke events can be
missed (a drag-and-drop of text, a platform edit menu), the three places that
read the inline text for real work each call `sync_text_popouts()` first:

- `item_editor_form.py::build_item_from_form` (both save paths),
- `item_editor.py::create_sub_item` (one child per Next Action line),
- `item_editor.py::_current_timer_field_values` (the timer-reload snapshot).

**TPO-M4.** While a field's pop-out is open, that field's inline textbox is
`state="disabled"`, so there are never two editable copies of one string; it
returns to `state="normal"` when the pop-out closes. A second click on the same
field's Pop Out button lifts and focuses the window that is already open
instead of opening a second one.

**TPO-M5.** An open pop-out survives nothing it should not:

- `on_dialog_close` syncs and destroys any open pop-out before the editor goes;
- `_reload_editable_notes` (the timer wrote to this item while the editor was
  open) refreshes an open pop-out from the field it just replaced, the way
  `TimerWindow.save_notes` refreshes `NextActionWindow`. Without this the
  pop-out would hold the pre-reload text and write it back over the reload on
  its next keystroke.

**TPO-M6.** The pop-out's size persists:
`AppSettings.item_editor_popout_width` / `item_editor_popout_height`, default
`720x600`, written on close. It opens centred on the editor window rather than
at a stored position, so it always appears over the editor it belongs to.
`minsize(360, 240)`, `resizable(True, True)`.

## 4. Acceptance criteria → tests

New test file `tests/test_item_editor_text_panels.py` unless stated. Every test
builds its windows withdrawn (`conftest.withdrawn_root`) and takes an explicit
`tmp_path` database where it needs one.

| ID | Test |
|---|---|
| TBR-M1 | `test_tbrm1_a_drag_handle_sits_between_the_two_text_boxes` — the handle widget exists, is gridded in the row between them, and carries the vertical-resize cursor |
| TBR-M1 | `test_tbrm1_dragging_the_handle_moves_the_ratio_in_the_direction_dragged` — `_start_text_drag` / `_do_text_drag` with synthetic `y_root` values; down raises the Description share, up lowers it |
| TBR-M2 | `test_tbrm2_the_split_is_applied_as_row_weights_that_sum_to_one_hundred` — reads `grid_rowconfigure(...)["weight"]` for both rows |
| TBR-M2 | `test_tbrm2_both_text_rows_keep_a_non_zero_weight` — the regression guard for "a taller window still grows both boxes"; weight 0 on either row is the failure |
| TBR-M3 | `test_tbrm3_neither_box_can_be_dragged_below_the_minimum` — `ratio_after_drag` with a huge delta, both directions, against `MIN_TEXT_HEIGHT` |
| TBR-M3 | `test_tbrm3_a_zero_or_negative_total_height_returns_the_ratio_unchanged` — the not-yet-laid-out window case |
| TBR-M4 | `test_tbrm4_the_ratio_is_saved_on_release_and_read_back_when_the_editor_opens` — round trip through a `tmp_path` settings file |
| TBR-M4 | `test_tbrm4_a_stored_ratio_outside_the_open_unit_interval_falls_back_to_the_default` — `0.0`, `1.0`, `-1`, `nan`, `"abc"`, `None` |
| TPO-M1 | `test_tpom1_each_text_field_has_a_pop_out_button` — both buttons exist with text `Pop Out`; added to `tests/test_ui_presence.py`'s editor element list as well |
| TPO-M2 | `test_tpom2_the_pop_out_opens_with_the_fields_current_text_and_names_the_field` — window title and textbox contents for both fields, including the untitled-new-item title |
| TPO-M3 | `test_tpom3_editing_in_the_pop_out_reaches_the_inline_textbox` — type into the pop-out, fire `<KeyRelease>`, read the inline box |
| TPO-M3 | `test_tpom3_the_pop_out_writes_nothing_to_the_database` — a `MagicMock` db: `update_action_item` / `add_action_item` not called after an edit and a close |
| TPO-M3 | `test_tpom3_the_saved_item_carries_text_typed_only_in_the_pop_out` — the airtight one: edit the pop-out with no keystroke event at all, then `build_item_from_form` |
| TPO-M3 | `test_tpom3_create_sub_item_sees_pop_out_text` — one child per line, with the lines typed in the pop-out |
| TPO-M4 | `test_tpom4_the_inline_box_is_read_only_while_its_pop_out_is_open_and_editable_after` |
| TPO-M4 | `test_tpom4_a_second_click_reuses_the_open_window` — same object identity, one window |
| TPO-M5 | `test_tpom5_closing_the_editor_syncs_and_destroys_an_open_pop_out` |
| TPO-M5 | `test_tpom5_a_timer_reload_refreshes_an_open_pop_out` — drives `_reload_editable_notes` with a changed DB row |
| TPO-M6 | `test_tpom6_the_pop_out_size_is_saved_on_close_and_used_on_the_next_open` |

Nothing here is flagged as not code-testable. The one thing the suite will not
check is how the drag *feels* and whether the pop-out opens where the eye
expects it, because both need a mapped window and a person: that is the manual
checklist in §7.

## 5. Implementation order

1. `screens/text_split.py` — `MIN_TEXT_HEIGHT`, `ratio_after_drag`,
   `weights_for_ratio`, and their tests. No Tk, no dependency on anything else
   in this batch.
2. `app_settings.py` — the three new fields (`TBR-M4`, `TPO-M6`).
3. `screens/item_editor_text_panels.py` — a new `ItemEditorTextPanelsMixin`
   holding the handle, the drag handlers, the Pop Out buttons, the pop-out
   registry and `sync_text_popouts()`. New module rather than more lines in
   `item_editor.py`, which is 1963 lines and already a strong refactor
   candidate; it follows the existing `item_editor_*.py` mixin pattern.
4. `screens/text_popout.py` — `TextPopoutWindow`.
5. Wiring in `item_editor.py`: the mixin in the base list, the two label rows
   and the handle row in `create_form`, the ratio restore, and the three
   `sync_text_popouts()` call sites (one of them in `item_editor_form.py`).
6. Tests, then docs (§6), then `/csdp`.

Steps 3 and 4 are the only pair with a real dependency (the mixin opens the
window), and they land in one commit with their tests.

## 6. Documentation

- `docs/USER_GUIDE.md` lines 1246–1247 — the Description and Next Action
  entries gain the handle and the Pop Out button. This is also what satisfies
  `tools/agents/check_docs_sync.py` for a `src/` change.
- `docs/DOCUMENTATION_INDEX.md` — an entry for this spec, added last, after the
  code is merged (AGENTS.md: that file is a chronic conflict surface).
- `docs/spec_coverage.md` — the criteria-to-tests table above, after
  implementation, as part of the status report.
- No handoff note is planned: everything a commit message cannot carry is in
  this file.

## 7. Manual checklist (needs a person at the keyboard)

1. Open an item with a long Description. Drag the handle down: Description
   grows, Next Action shrinks, neither collapses.
2. Close the editor, reopen it: the split is where it was left.
3. Make the editor window taller: both boxes grow.
4. Pop out Description, type, close: the text is in the inline box, which was
   greyed while the window was open. Save, reopen the item: the text is there.
5. Pop out both fields at once; resize one; close both; pop out again: the size
   is remembered.
6. Start a timer from the editor, write notes in the timer, let the editor
   reload: an open pop-out shows the reloaded text.

## 8. What the build changed about this plan

Three things the plan could not know, each measured while building:

- **`CTkTextbox.cget("state")` raises `ValueError`**, so "is this box read-only"
  is read from the pop-out registry instead of from the widget. Asking the
  widget would have reported every box editable and lifted nothing, and an
  insert into a disabled Tk text widget is dropped **silently** -- no
  exception, no text. `_write_inline_text` carries both measurements.
- **A keystroke cannot be driven in these tests.** Tk does not deliver a
  keyboard event to a withdrawn window, and `CTkTextbox.bind` forwards to the
  inner `tkinter.Text`, so neither the wrapper nor the inner widget fires from
  `event_generate` off screen. The mirror is tested by calling the handler,
  plus an assertion that `<KeyRelease>` and `<<Paste>>` are bound to it;
  real typing is step 4 of the checklist above.
- **The editor's construction maps its window** (`_finalize_dialog_window`
  calls `deiconify`; conftest withdraws it again straight after). Invisible,
  but on macOS the map activates the test process and takes keyboard focus
  from whoever is at the machine, once per dialog. This file builds one per
  test, so it skips that step and keeps the layout pass, with
  `test_these_tests_never_map_a_window` as the guard. It also halved the
  file's runtime.

## 9. The pre-push gate round

One cold pass, `learning-qa-sweep` run by Hermes over `origin/main..HEAD` with
no part in writing the code. **REJECTED**, two findings, one root cause, both
fixed in this batch and mutation-checked red:

- **`view_parent_item` (HIGH)** and **`apply_weekly_tactic_selection`** both
  call `self.destroy()` directly rather than `on_dialog_close`, so neither ran
  `close_text_popouts`. Tk's cascade destroys a child window **without**
  running its close handler, so an open pop-out's text never reached the inline
  box and its size was never remembered. The first round of tests exercised
  `on_dialog_close` and the timer reload — the two sibling tear-down paths were
  the gap, which is P5's point: fix the class, not the instance.
  `TTP::test_tpom5_every_path_that_tears_the_editor_down_closes_its_pop_outs`
  covers all three paths and fails with either call removed.

Checked clean by the same pass: the three real read sites all sync, the
silently-dropped insert into a disabled textbox is handled, the timer-reload
race is handled and tested, and the divider arithmetic holds at its
boundaries. Report: `docs/unused-docs/changes/2026-12-03-editor-text-panels-qa-gate.md`.

Because that pass produced a high-severity finding, AGENTS.md requires another,
in a different failure family.

**Round 2** read the fix itself — the least-reviewed code in any change — and
**REJECTED** again, for one break that was real and red on HEAD rather than
hypothetical: `tests/test_item_editor_project_link.py::test_sweep2_setting_a_tactic_does_not_discard_a_pending_project`
drives `apply_weekly_tactic_selection` unbound against a hand-built stub, and
the new `close_text_popouts()` call found no such attribute. The production
code was right; the stub was stale, and the round-1 fix was verified against a
test scope that did not include the file. Fixed by binding the real method onto
that stub, as with the batch's four other stubs. The same pass confirmed both
new call sites are safe — each runs while the editor is still alive, and in
`apply_weekly_tactic_selection` the DB write already happened, so the pop-out's
closing write cannot reach the row — and that all three `self.destroy()` sites
are now guarded, with `WM_DELETE_WINDOW` bound to the fourth.

**Round 3** read that fix and the five-method x five-stub matrix behind it and
**APPROVED**: no production code had changed since round 2, the fix was the
only stale double, and the scoped suite was green with exactly the expected
one-test delta.

**The different-family cold pass** AGENTS.md requires after a high-severity
finding was `/code-review` over the same range — correctness rather than
failure patterns. It found the two the three `learning-qa` rounds had not, both
the same shape they had been chasing:

- **The Cancel button is a fourth tear-down path.** `btn_cancel` was wired
  `command=self.destroy` — the bound method, no parentheses — so every grep for
  `self.destroy()` across three gate rounds reported three call sites and
  missed it. An open pop-out went with Tk's cascade, close handler unrun, and
  the size the user had just dragged it to was never written back (TPO-M6).
  Fixed at the time with a `cancel_dialog` method that closed the pop-outs and
  then destroyed — deliberately not routed through `on_dialog_close`, because
  that would also fire `on_close_callback`, which Cancel has never done. That
  method is **gone**, replaced by the choke point described at the end of this
  section; Cancel is back to `command=self.destroy` and is covered by
  `TTP::test_tpom5_the_cancel_button_closes_the_pop_outs_with_the_editor`,
  which reads the callable off the button and invokes it.
- **The Obsidian note seed is a fourth read site.**
  `_build_note_seed_content` promises in its own docstring to read "whatever
  the user currently has on screen" and read the inline box without syncing.
  On a new item the bug was masked, because `save_item_if_needed` goes through
  `build_item_from_form`, which syncs; on an existing item that function
  returns as soon as it sees an item_id, so the seed was built from the
  pre-pop-out string and the user's typing was simply absent from the note.
  Fixed with one `sync_text_popouts()` call; guarded by
  `TTP::test_tpom3_the_note_seed_reads_an_open_pop_out`.

**Round 4** read those two fixes and **APPROVED** them, and was asked
explicitly to hunt a fifth tear-down site by resolving callables. It resolved
every `command=` in `screens/`, concluded that no other class can hold a
pop-out, and reported none. It was looking for a dialog destroying *itself*.

**The fifth and sixth paths were found by hand**, in the one place neither
search could reach: `SetParentDialog.select_parent` and `.clear_parent`
(`item_editor_dialogs.py`) each did `self.parent_dialog.destroy()` — the editor
torn down by *another object, from another module*. Set Parent is modal but
leaves the editor alive behind it, so a pop-out can be open. Fixed with one
`_reopen_parent_editor` helper replacing the two identical four-line blocks,
because the duplication is how a third copy would come to miss the close
again. Guarded by
`TTP::test_tpom5_set_parent_reopening_the_editor_closes_its_pop_outs`, which
drives both.

The lesson is the search, not the reviewer: `self.destroy()` missed Cancel,
`command=self.` missed `parent_dialog.destroy()`. What would have found all six
in one pass is asking who can hold a reference to an editor, not what the
editor calls on itself. That became `BACKLOG.md` TXP-A6, built as
`tests/test_editor_teardown_routes.py`. All three fixes are mutation-checked
red.

### The six call sites became one override

TXP-A6's guard found all six routes — and mutating it showed it could not see
the `SetParentDialog` fix it had been written to protect, because that fix
works through a local alias (`editor = self.parent_dialog`). Three versions of
the search, each sound against the routes its author had in mind and blind to
the next.

So the rule moved into the code. `ItemEditorDialog.destroy` now closes the
pop-outs and then delegates to `super()`, and the six explicit
`close_text_popouts()` calls are deleted. Tk has one way to take a widget down
from Python, so every route ends there — including one no explicit call ever
covered: `tkinter.BaseWidget.destroy` calls each child's *Python* `destroy` in
turn, so closing the window behind the editor reaches the guard too
(`TTP::test_tpom5_destroying_the_window_behind_the_editor_closes_its_pop_outs`).

The guard shrank with it, from four rules policing call sites to three
policing the one method: that it exists and calls the close, that the close
cannot be reordered after the delegation, and that nothing in `screens/`
reaches past it to Tcl's own `destroy`. The close is wrapped in
`try/except (tk.TclError, AttributeError)`, because a `destroy` that raises
leaves a dead editor on screen.

One behaviour changed with it: `on_dialog_close` fires `on_close_callback`
*before* the pop-outs close, where it used to fire after. `on_dialog_close`
only refreshes the list behind the editor and saves nothing, so the order does
not matter — but it is a change, recorded here rather than left for a reader
to find. All four structural mutations and all six routes are mutation-checked
red.

All five gate rounds are recorded in
`docs/unused-docs/changes/2026-12-03-editor-text-panels-qa-gate.md`.

## 10. Adjacent issues found, not fixed

- **The editor's column sash is not persisted** (`right_pane_width`, set to
  350 on every open) while the new vertical split will be. Two dividers in one
  window with different memories. One `BACKLOG.md` line, not fixed here.
- **The editor's column sash does not use `SplitPanel`**, which exists for
  exactly that job and holds the clamp and the persistence the editor's copy
  lacks. `project_boards.py` holds a third copy. Already the shape of the
  `UPD-M1` adjacent issue; one `BACKLOG.md` line.
- **`NextActionWindow` (the timer's pop-out) writes to the database itself**,
  where this batch's pop-out does not. The app now has two pop-out contracts;
  the timer's is right for the timer (its item always has a row) but the
  difference is worth a line so the next person does not copy the wrong one.
- **`_reload_editable_notes` catches `AttributeError` around its whole body**,
  which turned a wiring mistake in this batch into three fields that silently
  did not reload. The tests caught it; in the app it would have looked like a
  reload the user's edits had legitimately blocked. One `BACKLOG.md` line.
- **`SetParentDialog.select_parent` and `.clear_parent` had no test at all**
  before this batch added one for the pop-out close. The parent_id they write,
  and the editor they reopen, are still unasserted. One `BACKLOG.md` line.
- **Cancel never fires `on_close_callback`**, so the list behind the editor is
  not refreshed when the user cancels, while the window-manager close does
  refresh it. Pre-existing, unchanged by this batch, and a behaviour change
  the UI-regression policy says needs approval rather than a quiet fix.
  One `BACKLOG.md` line.
- **Every editor test in the suite flashes a mapped window** for as long as
  conftest takes to re-withdraw it, and takes macOS keyboard focus with it.
  Fixed inside this batch's own test file only; the same two lines would fix
  it for `test_item_editor_sash.py`, `test_ui_presence.py` and the rest.
  One `BACKLOG.md` line.
