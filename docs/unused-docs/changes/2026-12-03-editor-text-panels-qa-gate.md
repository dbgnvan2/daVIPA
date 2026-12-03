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

================================================================================
ROUND 2
================================================================================

RANGE:     origin/main...HEAD
Reproduce: git diff origin/main...HEAD

COMMITS:   3 new since round 1 (plus the 6 already covered there)
  bd0fd39 fix: close the pop-outs on the editor's other two tear-down paths
  d0b98bb test: all three editor tear-down paths close their pop-outs
  246fab1 docs: the gate round and what it changed

APPLICABLE: P19 (producer/consumer contract drift), P26 (fix commits
            introduce new bugs), P28-adjacent (a test run scoped to the
            touched file missed a break in a file the fix did not touch)

CHECKED:
  - bd0fd39's diff in full: both new `self.close_text_popouts()` calls
    (`view_parent_item` line 1783, `apply_weekly_tactic_selection` line 1950)
  - `close_text_popouts`, `_popout_closed`, `_write_inline_text`,
    `sync_text_popouts` in item_editor_text_panels.py (re-read against the
    two new call sites, not just the original `on_dialog_close` one)
  - `TextPopoutWindow.close()` / `_persist_size()` in text_popout.py, to
    check what runs inside the window the two fixes now close
  - Every `self.destroy()` call site in item_editor.py (3 total, `grep`
    verified: `on_dialog_close`, `view_parent_item`,
    `apply_weekly_tactic_selection` -- same three round 1 named, none added
    or missed)
  - `self.protocol("WM_DELETE_WINDOW", self.on_dialog_close)` -- the window
    manager's own close path is covered, not a fourth silent destroy route
  - d0b98bb's new test, read in full, and mutation-checked by hand: deleting
    either of the two `close_text_popouts()` calls from bd0fd39 and re-running
    `test_tpom5_every_path_that_tears_the_editor_down_closes_its_pop_outs`
    turns it red on the corresponding assertion (both checked independently)
  - Test run (this machine, `taskpolicy -b`, `GETMOREDONE_NO_MAPPED_WINDOWS=1`,
    `./venv/bin/python -m pytest -p no:cacheprovider`):
    tests/test_item_editor_text_panels.py tests/test_item_editor.py
    tests/test_item_editor_missing_row.py tests/test_item_editor_project_link.py
    tests/test_item_editor_weekly_tactic_ui.py tests/test_ui_presence.py
    tests/test_ci_contract.py
    -> 1 failed, 210 passed, 1 skipped, 62.34s

NOT COVERED: logic correctness beyond the stated data-loss/staleness lens,
  concurrency, authz, injection, performance, dependency risk, API
  compatibility, architecture, test quality beyond whether a test can fail.
  Not re-covered from round 1: the divider drag math, the timer-reload race
  (unchanged by this round's commits). New and explicitly named here: the
  window-manager-level cascade case under Finding 2 below is identified but
  not fixed or tested in this round -- it is pre-existing behaviour, not
  something bd0fd39 introduced, so it is reported as scope, not as a new
  finding against this diff.

FINDINGS

1. P19/P26/P28-adjacent -- HIGH -- tests/test_item_editor_project_link.py:749
   (`test_sweep2_setting_a_tactic_does_not_discard_a_pending_project`),
   broken by src/getmoredone/screens/item_editor.py:1950 (bd0fd39)
   This is a real, currently-red test on HEAD, not a hypothetical:
     AttributeError: 'types.SimpleNamespace' object has no attribute
     'close_text_popouts'
       src/getmoredone/screens/item_editor.py:1950, in
       apply_weekly_tactic_selection
   `test_sweep2_...` drives `ItemEditorDialog.apply_weekly_tactic_selection`
   unbound, against a `SimpleNamespace`-based stub built by `_project_stub()`
   (line 25) -- the test predates this batch (it was written for the earlier
   P2 project-link fix) and was never updated to carry a `close_text_popouts`
   attribute, because the stub only models "enough of the editor to drive the
   project methods." bd0fd39 added `self.close_text_popouts()` to
   `apply_weekly_tactic_selection` without touching this stub or running this
   file. It is exactly the "a derived/stand-in object drifts from the real
   contract" shape (same family as P19, applied to a test double instead of a
   second production call site) -- the two production call sites were both
   fixed correctly (see Finding 2 below), but a *third* caller of the same
   method -- this test's direct unbound call against a hand-built stub --
   was missed because the round 1 gate and this round's own `pytest` scope
   (`tests/test_item_editor_text_panels.py` plus the files the spec commit
   9bc2439 already named) did not include `test_item_editor_project_link.py`,
   even though that file was touched earlier in the same batch (777609d,
   for an unrelated stub-widening) and exercises the very method bd0fd39
   changed.
   Why this matters beyond "a test is red": this is not a stale assertion
   that needs relaxing -- it is the correct production code
   (`close_text_popouts()` belongs in `apply_weekly_tactic_selection`,
   confirmed safe at that point, see Finding 2) meeting a test double that
   was never given the attribute. The fix is in the test (give the stub a
   no-op `close_text_popouts`, matching how it already stubs `destroy`,
   `logger`, `_canonical_weekly_tactic_title` for the same reason), not in
   the production code. Caller: do not relax or delete the assertion this
   test makes (`get_project_board_ids_for_item(...) == [board.id]`) -- it is
   still a real, meaningful check of the P2 fix it was written for; add the
   missing stub attribute and re-run.
   Confidence: high -- reproduced directly, not inferred; command and full
   traceback are exactly as shown above, rerunning
   `./venv/bin/python -m pytest tests/test_item_editor_project_link.py -q`
   alone reproduces it without the rest of the suite.

2. P6/P19 -- INFORMATIONAL, not a defect -- the two fix call sites
   themselves (what round 1's Findings 1 and 2 asked to be closed)
   Read `close_text_popouts()` -> `TextPopoutWindow.close()` against both new
   call sites:
     - `view_parent_item` (item_editor.py:1775): `close_text_popouts()` runs
       while `self` (the editor being left) is still fully alive, immediately
       before `self.destroy()`. `close()` calls `_persist_size()` (writes to
       `app_settings`, not touched by the destroy that follows),
       `on_close` -> `_popout_closed` -> `_write_inline_text` (writes into the
       still-live `description_text`/`next_action_text` widgets, which are
       about to be destroyed anyway and are never read again on this path --
       no observable effect, just dead work) and finally destroys the
       pop-out `Toplevel` itself, before the parent dialog's own `destroy()`
       runs. No exception path reaches a handler: `TextPopoutWindow.close()`
       is idempotent (`if self._closed: return`) and both `set_text`/
       `_write_inline_text` swallow `tk.TclError`. Registry: `text_popouts`
       dict entry is popped inside `_popout_closed`, so nothing is left
       pointing at a destroyed window.
     - `apply_weekly_tactic_selection` (item_editor.py:1905): the DB write
       (`update_action_item`, line 1936) happens *before*
       `close_text_popouts()` (line 1950), so the pop-out's closing write
       lands only in the (about to be destroyed) inline textbox, never in the
       DB -- it cannot overwrite or race the save that already happened.
       Same idempotency/registry guarantees as above.
   Neither site writes anything the destroy that immediately follows would
   observe, raises into a caller, or leaves `text_popouts` non-empty for a
   destroyed window. Round 1's two findings are closed as designed.

3. Re-checked for a third shape of the same root cause (per the brief): none
   found in the reachable Python-level destroy paths. All three places that
   call `self.destroy()` on `ItemEditorDialog` now call
   `close_text_popouts()` immediately before it (verified by `grep -n
   "self\.destroy()"` over item_editor.py: exactly 3 hits, all preceded by
   the guard within 1-6 lines), and the window manager's own close
   (`WM_DELETE_WINDOW`) is bound to `on_dialog_close`, which already carried
   the guard from the original 5e49a5f commit. The one genuine gap this round
   surfaced (Finding 1) is not a fourth *production* destroy path -- it is a
   *test* that calls the guarded method directly against a stub lacking the
   guard's dependency, which is a different failure family (test-double
   drift) from the "missing call site" shape round 1 found twice. Per the
   brief's request to look for a third instance of the *same* shape: there
   isn't one in production code; what exists instead is the adjacent failure
   family named in Finding 1.
   One scenario named but explicitly NOT a finding against this diff, because
   it predates bd0fd39 and is unchanged by it: a parent window (or the app)
   being torn down directly tears down this editor and any open pop-out via
   Tk's own Toplevel cascade, which runs neither `on_dialog_close` nor
   `close_text_popouts` (`text_popout.py` makes the pop-out `transient()` to
   the editor, and Tk's transient-child cascade is cleanup Tk does on its own,
   not a call into this module's close handlers). This was true before 5e79e5f
   wired the three explicit Python-level destroy paths too -- "the app window
   closing while a child Toplevel is open" was never routed through either
   handler, for any of this editor's dialogs, not only the pop-outs -- so it
   it is scope for a design discussion, not a regression introduced by this
   batch. Named per the brief's instruction to check for any OTHER path that
   can abandon the editor with a pop-out open, not filed as a FINDING because
   it is pre-existing and out of the diff being gated.

VERDICT: REJECTED

================================================================================
ROUND 3
================================================================================

RANGE:     origin/main...HEAD
Reproduce: git diff origin/main..HEAD

COMMITS:   2 new since round 2 (plus the 8 already covered there)
  3a3a685 test: the weekly-tactic stub needs the pop-out close too
  6e0d1e0 docs: the second gate round and the stale stub it found

APPLICABLE: P19 (producer/consumer contract drift, this round narrowed to
            "is the fix itself drift-proof, and is it the only drifted
            double"), P26 (fix commits introduce new bugs)

CHECKED:
  - 3a3a685's diff in full (the only src/test change this round; 6e0d1e0 is
    docs-only, diffed and read, makes no claim the diff does not support)
  - `close_text_popouts()` in item_editor_text_panels.py (re-read): it loops
    `getattr(self, "text_popouts", {})` -- a stub with no `text_popouts`
    attribute at all iterates zero pop-outs and returns, cleanly, with no
    AttributeError. The round-2 failure was never about that getattr; it was
    that the stub (a `SimpleNamespace`) had no `close_text_popouts` attribute
    at all, so `self.close_text_popouts()` inside
    `apply_weekly_tactic_selection` raised before the loop body was ever
    reached. Binding the real method supplies the missing attribute; whether
    it is bound as the real implementation or a no-op makes no observable
    difference for *this* stub today, because the stub carries no
    `text_popouts` dict for the real implementation's loop to act on and
    nothing after the call reads `text_popouts` or asserts on a pop-out
    having been closed.
  - Checked for the counterfactual the brief asked for -- "does binding the
    real method hide something a no-op would have surfaced" -- by looking for
    any other attribute `close_text_popouts` reads through plain (non-getattr)
    access that this stub lacks: there are none; the method's only external
    read is the single `getattr(self, "text_popouts", {})` call, already
    covered above. So neither direction applies here: the real binding does
    not hide a drift a no-op would catch (there is nothing left for it to
    catch once the attribute exists), and a no-op would not have caught
    anything this stub exercises either, since the test's own assertion
    (`get_project_board_ids_for_item(...) == [board.id]`) does not depend on
    `close_text_popouts`'s body at all -- a no-op would have passed the test
    just as the real binding does. The real binding is still the right choice
    on the stated rationale (consistency with the batch's other four stubs,
    and it is one line closer to "this stub behaves like the real object" if
    a later test on this fixture ever does open a pop-out), not because this
    round found a scenario where a no-op would have been silently wrong.
  - Re-ran the five-method x five-stub-file matrix the brief named, rather
    than trusting round 2's partial pass on it:
    `sync_text_popouts` / `close_text_popouts` / `_write_inline_text` /
    `refresh_text_popout` / `_popout_alive` grepped across
    tests/test_item_editor_missing_row.py, tests/test_item_editor_project_link.py,
    tests/test_item_editor_weekly_tactic_ui.py, tests/test_item_editor.py.
    Every hit binds the real method onto a stub (`_bind_form_builder`'s
    `sync_text_popouts` in missing_row/project_link, the weekly_tactic stub's
    `sync_text_popouts`, the project_link stub's new `close_text_popouts`,
    and `test_item_editor.py`'s `_write_inline_text` / `refresh_text_popout`
    / `_popout_alive` trio at lines 604-607) -- no stub sets any of the five
    to a no-op or omits one a reachable call needs.
  - Cross-checked the five methods' three production call sites
    (`close_text_popouts` x3: `on_dialog_close` 1767, `view_parent_item` 1783,
    `apply_weekly_tactic_selection` 1950; `sync_text_popouts` x3:
    `build_item_from_form` form-mixin line 45, `create_sub_item` 1500, the
    timer snapshot 1794; `_write_inline_text`/`refresh_text_popout` paired at
    1557-1561 in the timer reload) against every *unbound* call a test makes
    on a hand-built stub (not a stub set up by the constructor): the only
    unbound calls of these three guarded production methods found anywhere
    in the four files are `ItemEditorDialog.apply_weekly_tactic_selection`
    at tests/test_item_editor_project_link.py:754 (now fixed) and
    `ItemEditorDialog._on_timer_closed(dialog)` at
    tests/test_item_editor.py:513, whose stub (built a few lines above, not
    reproduced here) already carries bound `_write_inline_text`,
    `refresh_text_popout` and `_popout_alive` at lines 604-607 --
    `_on_timer_closed` does not call `close_text_popouts` or
    `sync_text_popouts` (grepped directly: neither name appears in its body),
    so that call needed exactly the three it has and no fourth. The
    `on_dialog_close=lambda: ...` entries in test_item_editor.py (lines 665,
    675, 688, 702) are stubs *replacing* `on_dialog_close` as a callback
    collaborator, not calls into the real guarded method, so they are not a
    fourth site of the same risk.
  - Test run (this machine, `taskpolicy -b`, `GETMOREDONE_NO_MAPPED_WINDOWS=1`,
    `./venv/bin/python -m pytest -p no:cacheprovider --timeout=180`):
    tests/test_item_editor_text_panels.py tests/test_item_editor.py
    tests/test_item_editor_missing_row.py tests/test_item_editor_project_link.py
    tests/test_item_editor_weekly_tactic_ui.py tests/test_ui_presence.py
    tests/test_ci_contract.py
    -> 211 passed, 1 skipped (display-only CI check), 65.05s. One more pass
    than round 2's 210, consistent with exactly the one previously-red test
    (`test_sweep2_setting_a_tactic_does_not_discard_a_pending_project`) now
    passing and nothing else moving.

NOT COVERED: everything named NOT COVERED in rounds 1 and 2 (logic
  correctness beyond data-loss/staleness, concurrency, authz, injection,
  performance, dependency risk, API compatibility, architecture, test quality
  beyond whether a test can fail); the divider drag math and timer-reload
  race (unchanged, re-verified only by the passing re-run, not re-read line
  by line this round); the pre-existing window-manager-cascade gap named as
  scope in round 2's Finding 3, still unfixed and still out of this diff.

FINDINGS: none. This round's two commits are a five-line test diff and a
  docs-only commit; no production code changed since round 2's REJECTED
  verdict, so the only thing left to verify was whether the named fix was
  correct and whether it was the only stale double in the batch's test
  doubles. Both checks above came back clean, and the full scoped suite is
  green with the exact expected delta from round 2.

VERDICT: APPROVED
