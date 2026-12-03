RANGE:     origin/main...HEAD
Reproduce: git diff origin/main...HEAD
            (also reachable as a26444c^...f598357 -- the five commits named in
            the request; 7b1d621 "Merge CLAUDE.md into AGENTS.md" is an
            ancestor already on origin/main and carries no part of this batch)

COMMITS:   5
  a26444c docs: spec the resizable and poppable editor text fields
  5e49a5f feat: resizable and poppable Description / Next Action (TBR/TPO)
  777609d test: cover the editor's text divider and pop-outs
  9bc2439 docs: the two new editor controls, coverage, and four adjacent issues
  f598357 test: the reload stub needs the third collaborator too

APPLICABLE: P6 (trust a status/field only after verifying it was actually
            synced), P19 (producer/consumer contract drift -- a new
            "pop-out must be closed before the editor is destroyed"
            invariant that not every destroy path honours), P26 (fix
            commits introduce new bugs -- checked, none found across the two
            test-only follow-ups)

CHECKED:
  - src/getmoredone/screens/text_split.py (pure arithmetic, full read)
  - src/getmoredone/screens/text_popout.py (full read)
  - src/getmoredone/screens/item_editor_text_panels.py (full read)
  - src/getmoredone/screens/item_editor.py diff hunks + every call site of
    description_text/next_action_text .get(), every self.destroy() call,
    on_dialog_close, view_parent_item, create_followup, save_and_new,
    save_and_close, the weekly-tactic save/reopen block, create_sub_item,
    _current_timer_field_values, _on_timer_closed
  - src/getmoredone/screens/item_editor_form.py diff hunk (build_item_from_form)
  - src/getmoredone/app_settings.py diff hunk (two new fields + ratio field)
  - tests/test_item_editor_text_panels.py (full read, 595 lines) and the four
    existing test files' stub diffs
  - Test run (this machine, taskpolicy -b, GETMOREDONE_NO_MAPPED_WINDOWS=1):
    tests/test_item_editor_text_panels.py tests/test_item_editor.py
    tests/test_item_editor_missing_row.py tests/test_item_editor_project_link.py
    tests/test_item_editor_weekly_tactic_ui.py tests/test_ui_presence.py
    tests/test_ci_contract.py
    -> 210 passed, 1 skipped (display-only CI check), 74.68s

NOT COVERED: logic correctness beyond the stated data-loss/staleness lens,
  concurrency beyond the single-threaded Tk mainloop, authz, injection,
  performance, dependency risk, API compatibility, architecture, test
  quality beyond whether a test can fail. The divider's drag math
  (text_split.py) is simple enough that only its boundary cases were traced,
  not exhaustively fuzzed. Not a substitute for /code-review.

FINDINGS

1. P6/P19 -- HIGH -- src/getmoredone/screens/item_editor.py:1775-1780
   (view_parent_item)
   Scenario: user pops out Description or Next Action, edits it, then clicks
   "View Parent Item" without the pop-out ever firing a KeyRelease/Paste
   after the last keystroke that matters (e.g. paste-then-drag-select-delete
   via the pop-out's own right-click menu, an IME commit, or simply the last
   keystroke landing in a widget that batches differently) -- or even in the
   common case, since this path calls `self.destroy()` directly rather than
   `self.on_dialog_close()`:
     def view_parent_item(self, parent_id: str):
         callback = self.on_close_callback
         self.destroy()
         ItemEditorDialog(self.master, self.db_manager, parent_id, ...)
   This never calls `close_text_popouts()` or `sync_text_popouts()`. Two
   failures follow from the same line:
     a. The pop-out `Toplevel` is not closed. `text_popout.py` makes it
        `transient(parent)` to the editor being destroyed; Tk will destroy a
        transient child along with a destroyed parent on most platforms, but
        that is Tk's cleanup, not this code's -- it happens with no call to
        the pop-out's own `close()`, so the pop-out's close handler
        (`_popout_closed` -> `_write_inline_text`) is skipped, not merely
        deferred. Whatever text sits only in the pop-out (not yet mirrored
        by a KeyRelease) is gone: the editor and its widgets disappear
        without that text ever reaching `description_text`/`next_action_text`,
        and nothing reads it afterward -- it was never on the save path.
     b. Even in the ordinary case where the pop-out content was already
        mirrored, the user visibly loses an open window with no warning,
        which contradicts the design rule's own "the inline box is read-only
        while its pop-out is open" contract -- the new parent editor for
        `parent_id` starts with no pop-out open and a quietly stale
        inline box relationship for the one that vanished.
   This is exactly the "open pop-out outliving the editor" case the design
   rule calls out, and it is not a hypothetical: `create_sub_item`,
   `_current_timer_field_values`, and `build_item_from_form` were all
   updated to call `sync_text_popouts()` first, and `on_dialog_close` was
   updated to call `close_text_popouts()` first -- this sibling destroy path
   is the one the batch's own pattern (P19: a change updates most but not
   all call sites of a contract) missed.
   What would catch it: a test that pops out a field, sets
   `popout.text_widget` content without a KeyRelease event (mirroring
   `test_tpom5_closing_the_editor_syncs_and_destroys_an_open_pop_out`'s
   approach but via `view_parent_item` instead of `on_dialog_close`), then
   asserts the pop-out was closed (or its text preserved) rather than
   silently orphaned. `test_tpom5_*` tests exist for `on_dialog_close` and
   the timer reload; none exists for `view_parent_item`.
   Confidence: high -- read directly, not inferred; `self.destroy()` at line
   1778 is unconditional and distinct from `on_dialog_close()`.

2. P6/P19 -- MEDIUM-HIGH -- src/getmoredone/screens/item_editor.py:1941
   (the weekly-tactic save path that tears the dialog down and reopens it)
   Same shape as Finding 1: `self.destroy()` is called directly, followed by
   constructing a fresh `ItemEditorDialog` for the same `item_id` re-read
   from the DB. Any text sitting in an open pop-out that has not yet fired a
   mirroring keystroke event is lost the same way, and additionally: because
   this path reopens the *same item*, the new dialog reloads from
   `self.db_manager.update_action_item(current_item, ...)`, which was called
   a few lines earlier using `current_item` -- itself built from
   `build_item_from_form`'s `self.sync_text_popouts()` call, so the DB write
   for Description/Next Action *is* synced correctly here. The loss is
   narrower than Finding 1: only a pop-out window left open after the save
   (i.e., typed into between the save and this reopen) is orphaned with no
   chance for its content to reach the new dialog, since the new dialog is
   constructed from the DB row already written. In practice this is a
   smaller window than Finding 1 but the same missing `close_text_popouts()`
   call, so it is filed as the same class of defect rather than a separate
   root cause.
   What would catch it: same style of test as Finding 1, pointed at this
   "Set Wk Tactic" reopen branch.
   Confidence: high that the call site bypasses the cleanup; medium-high on
   real-world impact, since the window to type into an already-left-open
   pop-out between save and reopen is short but real (reopen is synchronous
   in the same call, but the pop-out is still a separate live Toplevel the
   user could interact with up to the millisecond `destroy()` runs).

Everything else checked and clean:
  - `sync_text_popouts()` is called at all three places that read the inline
    boxes for real work (`build_item_from_form`, `create_sub_item`,
    `_current_timer_field_values`), matching the design rule's claim.
  - `on_dialog_close()` calls `close_text_popouts()` before the callback and
    `self.destroy()` -- the one path explicitly designed for this is correct
    and covered by `test_tpom5_closing_the_editor_syncs_and_destroys_an_open_pop_out`.
  - `_write_inline_text` correctly lifts and restores the disabled state
    around the write (the "Tk drops an insert into a disabled textbox"
    failure mode named in the brief is handled, not just commented on), and
    reads which fields are popped out from `text_popouts` rather than from
    `CTkTextbox.cget("state")`, which the code's own docstring says raises
    ValueError -- consistent with observed CTkTextbox behaviour.
  - The timer-reload race: `_current_timer_field_values` syncs before
    snapshotting, and `_on_timer_closed`'s reload both writes the inline box
    through `_write_inline_text` (lifting the disabled state) and calls
    `refresh_text_popout` to push the same value into any still-open
    pop-out, so a field reloaded while its pop-out is open does not leave
    the pop-out holding stale text that a later keystroke would write back
    over the reload. Covered by
    `test_tpom5_a_timer_reload_refreshes_an_open_pop_out` and
    `test_tpom5_a_reload_does_not_leave_a_popped_out_box_editable`.
  - `clamp_text_ratio`/`ratio_after_drag`/`weights_for_ratio` in
    `text_split.py` are pure, reject NaN and the 0/1 boundary, and never
    produce a zero row weight (which would stop that row growing with the
    window) -- all three are backed by direct unit tests that do not
    require a mapped window, matching the new mapped-window-count contract
    in `test_ci_contract.py`.
  - The four existing test files' stub changes add real bound methods
    (`sync_text_popouts`, `_write_inline_text`, `_popout_alive`,
    `refresh_text_popout`) rather than no-ops, each exercised through the
    production method bound to the stub -- no P19 drift found in the
    stub-widening follow-up commit (f598357).
  - Full local run of every file this batch touches plus
    `tests/test_ci_contract.py`: 210 passed, 1 skipped, no new windows
    mapped.

VERDICT: REJECTED
