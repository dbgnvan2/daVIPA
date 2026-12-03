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

================================================================================
ROUND 4
================================================================================

RANGE:     origin/main..HEAD
Reproduce: git diff origin/main..HEAD

COMMITS:   3 new since round 3 (plus the 10 already covered there)
  88f8f00 fix: Cancel and the note seed were the fourth tear-down and read site
  374f98d test: the Cancel path, its wiring, and the note seed
  9cd9ae4 docs: gate round 3, the cold pass, and two more adjacent issues

Context: a cold /code-review pass (required by AGENTS.md after round 1's HIGH
finding) found two defects three learning-qa rounds missed, both the exact
shape those rounds had been chasing: (1) `btn_cancel` held `command=self.destroy`
-- the bound method, no parentheses, invisible to a `self.destroy()` grep --
making it a fourth tear-down path with no `close_text_popouts()`; (2)
`_build_note_seed_content` read the inline boxes without `sync_text_popouts()`,
so a note on an *existing* item was seeded from the pre-pop-out string (masked
on a new item, where `save_item_if_needed` reaches `build_item_from_form`,
which syncs). This round reviews those two fixes as the least-reviewed code in
the batch, since they were written last and fastest.

APPLICABLE: P19 (producer/consumer contract drift -- this round narrowed to
            "is there a fifth site the grep-based rounds would also have
            missed, now that the search is for resolved callables, not
            `self.destroy()` text"), P26 (fix commits introduce new bugs)

CHECKED:
  - 88f8f00's full diff (item_editor.py, item_editor_notes.py,
    item_editor_text_panels.py) and 374f98d's full diff (the three new tests
    plus _Holder's mixin change in test_note_seed_content.py)
  - `cancel_dialog()` read against `on_dialog_close()` line by line: both call
    `close_text_popouts()` then `self.destroy()`; `on_dialog_close` additionally
    invokes `on_close_callback` (wrapped in try/except) between the two. The
    only other paths that tear the dialog down -- `view_parent_item` and
    `apply_weekly_tactic_selection` -- also call `close_text_popouts()` first
    (from rounds 1-2) and neither fires `on_close_callback` either, so
    `cancel_dialog` not routing through `on_dialog_close` makes it consistent
    with the other two bypass paths, not an outlier among them. Nothing else
    runs on any of the three non-`on_dialog_close` paths that `cancel_dialog`
    is missing: no validation, no save, no notes-frame teardown -- `save_item_if_needed`
    is never called from Cancel on any version of this code, before or after
    the fix, so "leave without saving" is unchanged behaviour, only the
    pop-out's own close/size-persist was ever at stake.
  - `_build_note_seed_content`: `self.sync_text_popouts()` is the first
    statement, before the two `try/except` reads of `description_text`/
    `next_action_text`. `sync_text_popouts()` itself (unchanged by this commit
    beyond its docstring) iterates `getattr(self, "text_popouts", {})`,
    catches nothing but needs nothing caught -- `_write_inline_text` already
    swallows `tk.TclError`/`ValueError` per round 1's finding -- and does not
    raise on an object with no `text_popouts` at all (the bare-mixin `_Holder`
    case). No ordering problem versus the two `try/except Exception` reads
    that follow: syncing first means those reads see the synced value,
    which is the fix's whole point, and sync running before either read (not
    interleaved) rules out a partial-sync-then-stale-read race within this
    single-threaded call.
  - `save_item_if_needed` (item_editor_notes.py:69-113), traced for the create
    vs. existing-item split the commit message asserts: an existing item
    (`self.item_id` truthy) returns at line 90 after only a DB re-read guard,
    never reaching `build_item_from_form` (which has synced since round 1); a
    new item goes through `build_item_from_form` -> syncs. So before this fix,
    an existing item's Create Note button was the one path that read the
    inline boxes for real work without ever syncing -- consistent with the
    commit's own account and not contradicted by anything else in the file.
  - `create_note()` (the caller of `_build_note_seed_content`, read in full
    just past the shown diff) does not itself call `sync_text_popouts` or
    `save_item_if_needed` before building the seed on an existing item, so the
    fix's placement inside `_build_note_seed_content` is the one call this
    path has -- not redundant with an outer sync that would make the inner one
    merely defensive.
  - Fifth-site search (item b of the brief): resolved every button `command=`
    across `src/getmoredone/screens/*.py` rather than grepping for
    `self.destroy()` text, specifically to catch what a bare-method-reference
    grep (the exact shape that hid Cancel for three rounds) would still miss.
    `command=self.destroy` appears in calendar_dialog.py, item_editor_dialogs.py
    (x2), item_editor_note_dialogs.py (x2), item_editor_project_dialog.py,
    item_editor_weekly_tactic_dialog.py, plan_settings_dialog.py,
    project_boards.py, vps_editors.py (x7), vps_segment_editor.py -- every one
    of those is a *different* dialog class. `grep -n "class ItemEditorTextPanelsMixin\|ItemEditorTextPanelsMixin"`
    across `src/getmoredone/screens/*.py` shows the mixin is composed into
    exactly one class, `ItemEditorDialog` itself (item_editor.py:73-75); none
    of the other dialog classes above declare `text_popouts`, inherit the
    mixin, or construct a `TextPopoutWindow` (confirmed separately: `grep -rl
    "TextPopoutWindow("` over `src/getmoredone/screens/*.py` returns only
    `item_editor_text_panels.py`, which defines/uses it, and `text_popout.py`
    itself). A `self.destroy` reference in any of those other classes cannot
    orphan a pop-out because none of them can ever have one open. No fifth
    site exists among resolved callables; the search also re-confirmed the
    `self.destroy()` call-site count inside `item_editor.py` itself is
    unchanged at 4 textual occurrences (2 in `cancel_dialog`'s own docstring
    prose, plus the real calls in `cancel_dialog`, `on_dialog_close`,
    `view_parent_item`, `apply_weekly_tactic_selection` -- same four
    production call sites as round 3, with `close_text_popouts()` immediately
    before each).
  - `self.protocol("WM_DELETE_WINDOW", self.on_dialog_close)` (item_editor.py:178)
    is unchanged -- the window manager's own close path still routes through
    the guarded method, not Cancel's bypass, so it is not a second instance of
    "callback reference the grep would miss."
  - Re-ran the five-method x stub-file matrix from round 3 against this
    round's one touched stub (`test_note_seed_content.py::_Holder`): it now
    carries `ItemEditorTextPanelsMixin` for real (not a no-op), matching the
    batch's established pattern of binding real methods onto test doubles
    rather than widening a no-op; `_Holder` has no `text_popouts` attribute
    set up anywhere, which is exactly the `getattr(..., {})` default path, so
    the existing `test_seed_includes_description_and_next_action` test (which
    does not open a pop-out) still exercises `sync_text_popouts` against an
    empty-dict default and passed unchanged.
  - Test run (this machine, `taskpolicy -b`, `GETMOREDONE_NO_MAPPED_WINDOWS=1`,
    `./venv/bin/python -m pytest --timeout=240`):
    tests/test_item_editor_text_panels.py tests/test_item_editor.py
    tests/test_item_editor_missing_row.py tests/test_item_editor_project_link.py
    tests/test_item_editor_weekly_tactic_ui.py tests/test_note_seed_content.py
    tests/test_ui_presence.py tests/test_ci_contract.py tests/test_docs_sync_rule.py
    -> 230 passed, 1 skipped (display-only CI check), 64.07s. 19 more than
    round 3's 211: the two new TPO-M5 tests (behavioural Cancel-closes-pop-out,
    and the wiring assertion on `btn_cancel.cget("command")`), the new
    TPO-M3 note-seed test, `test_note_seed_content.py`'s own suite now
    exercising the real mixin, and `tests/test_docs_sync_rule.py` added to
    this round's scope since 9cd9ae4 touched docs in the same batch.
  - Did not re-execute a mutation check on the live tree this round: this
    skill is read-only (no edits, no stash, no temp-write in the repo), so the
    "delete the fix line and confirm red" technique rounds 1-3 used on
    `src/` is not available to me here without violating that constraint.
    Substituted static verification instead: `test_tpom5_the_cancel_button_is_wired_to_the_path_that_closes_pop_outs`
    asserts `dialog.btn_cancel.cget("command") == dialog.cancel_dialog` by
    identity against the bound method, which cannot pass if the button were
    re-wired to `self.destroy` (a different bound method object) -- this is
    the same shape the commit message says a behavioural test alone cannot
    catch, and it is why the commit added a second, wiring-only test rather
    than relying on the behavioural one. Flagging this as a methodology gap
    for next round rather than a finding against the diff: a future round with
    write access to a scratch copy (not this checkout) could still run the
    actual mutation.

NOT COVERED: everything named NOT COVERED in rounds 1-3 (logic correctness
  beyond data-loss/staleness, concurrency, authz, injection, performance,
  dependency risk, API compatibility, architecture, test quality beyond
  whether a test can fail); the divider drag math and timer-reload race
  (unchanged, not re-read this round); the pre-existing window-manager-cascade
  gap named as scope in round 2's Finding 3 (still unfixed, still out of this
  diff); TXP-A5, the filed-but-not-built question of whether Cancel *should*
  fire `on_close_callback` -- out of scope for a correctness gate on the fix as
  written, which explicitly chose not to. This round did not independently
  re-verify the mutation-red claims rounds 1-3 made on their own fixes, only
  this round's two new commits, for the reason given above (no write access
  under this skill's constraint).

FINDINGS: none. `cancel_dialog` is correct and complete against the three
  sibling destroy paths (same close-then-destroy shape, consistently missing
  only the callback none of the three bypass paths fire); the note-seed sync
  introduces no ordering or exception problem on the Create Note path (sync
  runs once, first, before either read, and raises nothing the reads don't
  already guard against). The fifth-site search in item (b), done by
  resolving every dialog class's `command=` callable against which classes
  actually carry `text_popouts`/`ItemEditorTextPanelsMixin`, rather than
  grepping call text, found no further site: every other `command=self.destroy`
  in the codebase belongs to a dialog class that can never have a pop-out
  open. The full scoped suite is green with the exact expected delta from
  round 3 (211 -> 230, all new tests accounted for by name).

VERDICT: APPROVED

---

## ROUND 5

RANGE:     origin/main...HEAD  (git diff origin/main..HEAD)
COMMITS:   3 — 510f38e docs: gate round 4, the fifth and sixth tear-down paths;
           31b83e9 test: Set Parent's two reopen paths close an open pop-out;
           b9ffcd7 fix: Set Parent reopening the editor closes its pop-outs too
APPLICABLE: P5 (harden the class not the instance -- the stated motive for the
  dedup into `_reopen_parent_editor`), P19 (producer/consumer drift between the
  real `SetParentDialog.__init__` and the test's `SimpleNamespace` stand-in),
  P26 (a fix commit is itself the least-reviewed code in the batch)
CHECKED:   b9ffcd7 and 31b83e9 in full diff form; the post-fix body of
  `select_parent`, `clear_parent`, `_reopen_parent_editor`
  (item_editor_dialogs.py:522-595) against the pre-fix duplicated blocks;
  `SetParentDialog.__init__` (item_editor_dialogs.py:348-355) against the
  test's `SimpleNamespace` attributes; every non-test construction site and
  every `self.<attr> = parent` assignment under src/getmoredone/screens for a
  seventh reference-holder (`ItemEditorDialog(`, `ShowRelatedDialog(`,
  `self\.\w+\s*=\s*parent\b`, `\.master\.destroy\(\)|parent_dialog\.destroy|editor\.destroy\(\)`);
  `raise_over_a_stuck_timer` (timer_window_dialogs.py:182-198) for what it does
  with the `editor` local timer_window.py:1613 passes it; the scoped suite run
  below.
NOT COVERED: logic correctness beyond this diff's own scope, concurrency,
  authz, injection, performance, dependency risk, API compatibility,
  architecture, test quality beyond the one new test's faithfulness, and (per
  round 4's note, still true) whether `select_parent`/`clear_parent` should
  fire `on_close_callback` before reopening -- BACKLOG TXP-A7 already flags
  that the new test leaves these two methods' *writes* unasserted.

(a) b9ffcd7 — behaviour beyond adding the close:
No. Comparing the removed duplicated blocks to the new helper line by line:
  - Ordering is unchanged: `self.destroy()` (SetParentDialog tearing itself
    down) still runs before the parent editor is touched, in both
    `select_parent` and `clear_parent`, exactly as before.
  - The master passed to the replacement `ItemEditorDialog` is unchanged in
    effect. The old code read `self.parent_dialog.master` *after* calling
    `self.parent_dialog.destroy()`; the new helper reads `editor.master` into
    a local *before* calling `editor.destroy()`. Both rely on the same fact
    this repo already documents (timer_window.py:1599-1601): destroying a Tk
    window does not clear the Python attributes on the instance, so `.master`
    resolves identically either side of `destroy()`. The reordering changes
    nothing observable; it reads as making that reliance explicit rather than
    silent.
  - `self.destroy()` of the SetParentDialog itself is untouched — same call,
    same position, in both methods.
  - Exception behaviour is unchanged: no try/except existed before or after;
    `close_text_popouts()` is the only new call, and nothing added guards or
    swallows its exceptions differently than the surrounding code already did
    not.
  - The two removed `from .item_editor import ItemEditorDialog` local imports
    are genuinely redundant after dedup — the helper carries the one import
    both call sites now share — not a behaviour change, an import-location
    change.
The only behavioural addition is the stated one: `editor.close_text_popouts()`
before `editor.destroy()`.

(b) 31b83e9 — stub faithfulness:
Faithful. `SetParentDialog.__init__` (item_editor_dialogs.py:348-355) sets six
attributes: `db_manager`, `current_item_id`, `current_item_title`,
`parent_dialog`, `vps_manager`, `on_close_callback`. The stub supplies five of
these — `parent_dialog`, `db_manager`, `current_item_id`, `vps_manager`,
`on_close_callback` — plus a no-op `destroy` lambda (standing in for
`SetParentDialog.destroy`, inherited from `CTkToplevel`, which the test
correctly avoids invoking since driving a real one would hit `grab_set` on a
withdrawn window) and a `_reopen_parent_editor` bound to the real
implementation. `current_item_title` is the one `__init__` attribute the stub
omits, and that is correct rather than a gap: neither `select_parent`,
`clear_parent`, nor `_reopen_parent_editor` reads `self.current_item_title`
anywhere in the current source (checked by reading all three methods in
full, item_editor_dialogs.py:522-595) — it exists only for the dialog's own
title bar, set once in `__init__` and never read again. Round 2's finding was
a stub that had gone stale against a changed `__init__`; this stub was written
against the current `__init__` and claims only the attributes the methods
under test actually touch, verified by reading those methods rather than by
assuming the attribute list. The mutation check stated in the commit message
(dropping `close_text_popouts()` from the helper turns the test red) is
consistent with what the test asserts — I did not independently re-run that
mutation since the no-edit constraint forbids a repo mutation, but the logic
is sound: `popout._closed` is the test's only assertion and nothing else in
`_reopen_parent_editor` would set it.

(c) The one-pass question, verified by resolving references rather than
grepping for destroy calls:
Confirmed, no seventh site. Three independent checks:
  1. Every `self.<attr> = parent` assignment under src/getmoredone/screens
     is exactly three: `item_editor_note_dialogs.py:73` and `:250`
     (`self.parent_window = parent`, in two note-related dialog classes) and
     `item_editor_dialogs.py:353` (`self.parent_dialog = parent`, now fixed).
     The two `parent_window` holders are read in exactly two places each
     (`item_editor_note_dialogs.py:214-215`, `:501-502`), both
     `hasattr(self.parent_window, 'load_notes')` / `.load_notes()` — neither
     ever calls `.destroy()` on it.
  2. Grepping `\.master\.destroy\(\)|parent_dialog\.destroy|editor\.destroy\(\)`
     across src/getmoredone/screens returns exactly one hit, and it is the new
     helper itself (`item_editor_dialogs.py:568`, `editor.destroy()` inside
     `_reopen_parent_editor`). No other code path destroys a `.master`, a
     `parent_dialog`, or a local named `editor`.
  3. `ShowRelatedDialog` (item_editor_dialogs.py:72, constructed with the
     editor as `parent` at item_editor.py:1886) is a second Toplevel whose
     `self.master` *is* an `ItemEditorDialog`, worth checking precisely
     because it looks like the same shape as `SetParentDialog`. It is not:
     `ShowRelatedDialog.edit_item` (item_editor_dialogs.py:310-318) does
     `self.destroy()` (itself) then opens a *new* `ItemEditorDialog(self.master, ...)`
     — it never calls `self.master.destroy()`, so it never tears down the
     editor behind it. It is read-only toward its parent; it does not hold a
     reference it destroys.
  4. `timer_window.py:1613`'s local `editor = ItemEditorDialog(...)` is passed
     only to `raise_over_a_stuck_timer(editor, self)`
     (timer_window_dialogs.py:182-198), which calls `window.lift()` and
     `window.focus_force()` and nothing else — it is never stored on any
     object, so there is no later path through which it could be destroyed by
     something other than its own UI.
No seventh site exists. `SetParentDialog.parent_dialog` was the only
non-local, non-self reference to a live `ItemEditorDialog` held anywhere
outside the class itself, and it is the one b9ffcd7 fixed.

(d) Scoped suite, repo's mandatory local form:
  GETMOREDONE_NO_MAPPED_WINDOWS=1 taskpolicy -b ./venv/bin/python -m pytest \
    tests/test_item_editor_text_panels.py tests/test_item_editor.py \
    tests/test_ci_contract.py tests/test_docs_sync_rule.py \
    tests/test_traceability_refs.py tests/test_repo_hygiene.py -q --timeout=300
  195 passed, 1 skipped in 55.59s. The one skip is
  `tests/test_ci_contract.py:379`, stated in its own output as "only
  meaningful on CI, where a display must be provided" — a pre-existing,
  environment-gated skip, not new. `tests/test_item_editor_dialogs.py` does
  not exist, as flagged; `SetParentDialog`'s tests live in
  `tests/test_item_editor_text_panels.py`, which is included above. Full
  suite was not run.

FINDINGS: none. b9ffcd7 is a pure refactor-plus-one-line-addition against the
  two blocks it replaced — no ordering, master-resolution, self-teardown, or
  exception-handling change beyond the stated `close_text_popouts()` call.
  31b83e9's stub carries every attribute the two methods and the helper
  actually read and correctly omits the one `__init__` attribute
  (`current_item_title`) that none of them touch. The reference-holder
  question in (c) closes the search round 4 left open: `SetParentDialog` was
  the only external holder of a live `ItemEditorDialog`, `ShowRelatedDialog`
  looks structurally identical but never destroys what it holds, and the
  timer's `editor` local is never stored. Six tear-down paths found across
  rounds 3-5 (four self-destroy, two external-destroy) now all close their
  pop-outs through one of two helpers.

VERDICT: APPROVED

---

## ROUND 6

RANGE:     683f99b..HEAD
Reproduce: git diff 683f99b...HEAD
COMMITS:   3 — 1da1c94 refactor: one destroy() closes the editor's pop-outs,
           not six call sites; 5eb8584 test: the tear-down guard polices one
           method instead of six call sites; 0fb770f docs: record the choke
           point that replaced the six tear-down calls
CONTEXT:   Read rounds 1-5 in this file first; not re-reporting anything
           already fixed there. This round's change: `ItemEditorDialog.destroy`
           overrides `CTkToplevel.destroy`, calls
           `self.close_text_popouts()` wrapped in
           `try/except (tk.TclError, AttributeError): pass` then
           `super().destroy()`. The five explicit call sites are gone;
           `cancel_dialog` is deleted and the Cancel button is back to
           `command=self.destroy` (now safe, because `destroy` itself is the
           guarded method). `test_editor_teardown_routes.py` dropped from four
           call-site-counting rules to three rules on the override itself, plus
           a fourth rule banning direct `self.tk.call('destroy', ...)` anywhere
           under `src/`.

APPLICABLE: P5 (harden the class, not each instance/call site — this is
            exactly that move, one level further than round 5's helper
            function), P6 (trust a guard only after verifying what it actually
            catches, not what its docstring claims), P19 (producer/consumer
            drift — does moving the guard onto `destroy` change what callers
            relying on `on_dialog_close`'s old ordering can assume)

CHECKED:
  - `ItemEditorDialog.destroy` (item_editor.py:1762-1802) read in full against
    `close_text_popouts()` (item_editor_text_panels.py:261-268) and
    `_popout_alive()` (same file, line 184)
  - `ItemEditorDialog.__init__` (item_editor.py:79-151) read start to finish
    for where it can raise before `init_text_panels()` at line 151
  - `on_dialog_close`, `view_parent_item`,
    `apply_weekly_tactic_selection` (item_editor.py:1804-1819, ~1976-1984) —
    the three remaining `self.destroy()` call sites, now bare
  - All `on_close_callback=` construction sites across `src/getmoredone/screens`
    (all_items.py, hierarchical.py, weekly_items.py, completed.py,
    item_editor_dialogs.py x2, timer_window.py) for what the callback actually
    does
  - `tests/test_editor_teardown_routes.py` full diff (both the deleted
    call-site rules and the three new ones) and
    `tests/test_item_editor_text_panels.py` full diff (the monkeypatch rework
    of the TPO-M5 sync test, the new cascade test, the Cancel test now driving
    `dialog.btn_cancel.cget("command")()` instead of asserting identity)
  - Scoped suite (this machine, `taskpolicy -b`,
    `GETMOREDONE_NO_MAPPED_WINDOWS=1`,
    `./venv/bin/python -m pytest -p no:cacheprovider --timeout=180`):
    tests/test_item_editor_text_panels.py tests/test_item_editor.py
    tests/test_item_editor_missing_row.py tests/test_item_editor_project_link.py
    tests/test_item_editor_weekly_tactic_ui.py tests/test_editor_teardown_routes.py
    tests/test_ui_presence.py tests/test_ci_contract.py
    -> all passed, 1 skipped (the same environment-gated display check named in
    every prior round); no new windows mapped

NOT COVERED: everything named NOT COVERED in rounds 1-5 (logic correctness
  beyond the data-loss/staleness lens, concurrency, authz, injection,
  performance, dependency risk, API compatibility, architecture, test quality
  beyond whether a test can fail); the divider drag math and timer-reload race
  (unchanged, not re-read this round); the pre-existing window-manager-cascade
  gap (closed by this round's own change, see (a) below, so dropped from NOT
  COVERED rather than carried forward); TXP-A7 (whether `select_parent`/
  `clear_parent` should fire `on_close_callback`, unrelated to this diff).

(a) try/except (tk.TclError, AttributeError) around close_text_popouts() —
can it swallow a real defect?
Narrow, and the docstring overstates what it catches. `close_text_popouts()`'s
body is two lines: `for field, popout in list(getattr(self, "text_popouts",
{}).items())`, then `self._popout_alive(popout)` / `popout.close()` /
`self.text_popouts.pop(...)`. The `getattr(..., {})` default means a
half-built editor with no `text_popouts` attribute at all iterates zero items
and returns cleanly — it never reaches the `AttributeError` the docstring says
it's there for (see (b)). The one AttributeError this except clause can
realistically catch is `_popout_alive()` propagating one: it catches
`tk.TclError` from `popout.winfo_exists()` but not `AttributeError`, so a
pop-out object with no `winfo_exists` method (never happens for a real
`TextPopoutWindow`, but is exactly the shape of a test double that implements
only `set_text`/`current_text`/`close`/`_closed`) would raise AttributeError
there, and `destroy()`'s except swallows it. Given the method's own small
surface, there is very little live production code left for this except to
mask: it is not a blanket "ignore destroy failures" handler, it is a two-line
method whose only other failure mode is a stale/double-destroyed `Toplevel`
raising TclError on `popout.winfo_exists()` or `popout.close()` — exactly the
case the comment names, and the one genuinely defensive reason to have it.
Any failure mid-loop (a typo introduced later, say) does not fully hide:
assertion-style tests (`test_tpom5_every_path_...`) check each specific
pop-out's `._closed` flag rather than "no exception raised", so a bug that
stops the loop partway still turns a test red on the un-closed pop-out, even
though the exception itself is swallowed. Confidence: high that the exception
clause's reachable surface is narrow and its docstring's stated rationale (an
editor whose `__init__` did not reach `init_text_panels`) does not actually
need it — see (b). Low-severity finding: fix the docstring to name the real
reason (a non-Tk popout object missing `winfo_exists`/`_popout_alive`'s own
gap), not the one `getattr` already covers.

(b) Can `__init__` raise before `init_text_panels`, leaving `destroy()` to run
on a half-built editor?
Yes, reachably, and it is handled correctly — not hypothetically dismissed.
`super().__init__(parent)` at line 83 registers this object as a real Tk child
widget of `parent` before anything else runs; `init_text_panels()` does not
run until line 151. Between those two lines, `db_manager.get_action_item(item_id)`
(line 126, when `item_id` is truthy) is a DB call with no try/except around it
in `__init__` — if it raises, the exception propagates out of `__init__`,
no caller ever gets a reference to this partially-built object, so no
production code explicitly calls `.destroy()` on it. But the object is still a
live, parented Tk widget at that point (registered at line 83), so if `parent`
is torn down later (app shutdown, a parent editor's own `destroy()` cascading,
exactly the mechanism this batch's own `destroy()` override relies on for the
sixth tear-down route) Tk's `BaseWidget.destroy()` cascade reaches this
half-built child's Python `destroy()` too. That calls
`self.close_text_popouts()`, which reads `getattr(self, "text_popouts", {})` —
not yet set — defaults to `{}`, iterates nothing, returns. No exception, no
crash, no orphaned pop-out (there is nothing to orphan, since one was never
created). This is the real reason the except clause's documented scenario is
unreachable rather than merely unlikely: `getattr`'s default already absorbs
it before an `AttributeError` is ever raised. Confidence: high — traced the
exact failing call (`get_action_item`) and the exact absorbing line
(`getattr(..., {})`), not inferred.

(c) `on_dialog_close` now fires `on_close_callback` before the pop-outs close
(previously after) — does this matter anywhere, including re-entrancy?
Checked every `on_close_callback=` construction in the screens package: six
sites pass `self.refresh` or a one-line wrapper that calls `self.refresh()`
(`all_items.py`, `hierarchical.py`, `weekly_items.py`'s
`on_weekly_editor_closed`, `completed.py`); `item_editor_dialogs.py`'s two
sites pass the editor's own incoming `on_close_callback` through unchanged to
a child dialog (no new callback body); `timer_window.py` composes two existing
callbacks into one `both()` that calls each in turn, catching `Exception` per
callback. None of these read the closing editor's live text widgets,
`text_popouts`, or anything the pop-out close would change — they all re-read
from the database via `refresh()`. So in every real call site, the reordering
is unobservable: closing the pop-out writes into an inline textbox the
callback never looks at. This was anticipated by the batch itself — compare
round 4/this diff's rework of
`test_tpom5_closing_the_editor_syncs_and_destroys_an_open_pop_out`, which used
to read the synced text from *inside* `on_close_callback` (relying on the old
"sync happens, then callback" order) and had to switch to monkeypatching
`close_text_popouts` to observe the inline box at its own moment, specifically
because this round moved the sync later. That is the right fix for the test,
and the comment above it states the reordering plainly.
Re-entrancy: none of the above callbacks call `.destroy()` on the dialog they
were given (`refresh()` methods operate on the list screen's own widgets;
`item_editor_dialogs.py`'s pass-through callbacks are handed to a *different*
dialog object, not invoked against this one; `timer_window.py`'s `both()`
wrapper only calls the two composed callbacks, neither of which is shown
anywhere to call back into this editor). If a future `on_close_callback` ever
did call `self.destroy()` recursively from inside itself, `on_dialog_close`
would then call `self.destroy()` a second time after the callback returns:
`close_text_popouts()` the second time is idempotent (empty `text_popouts`
already popped), but `super().destroy()` on an already-destroyed `Toplevel`
can raise a `tk.TclError` ("application has been destroyed" / similar) that is
not inside the try/except (which wraps only the `close_text_popouts()` call,
not the delegation). No current callback does this, so it is not a live
defect — flagged as a fragility worth a one-line guard
(`if not self.winfo_exists(): return` at the top of `destroy()`, or an
idempotency flag) if a callback is ever added that can re-enter. Confidence:
medium-high that no current code path hits it (exhaustive grep of
`on_close_callback=` sites), low confidence it would stay true under a future
change, which is why it's named rather than dismissed.

(d) Can each of the three remaining `test_editor_teardown_routes.py` rules
fail independently?
Yes, each asserts a disjoint fact with no shared fixture whose breakage would
fail more than one for the same reason:
  - `test_the_editor_closes_its_pop_outs_when_it_is_destroyed` asserts
    `self.close_text_popouts()` AND `super().destroy()` both appear as calls
    inside the one `destroy` method found via AST — remove either call from
    source and only the matching assertion goes red (traced by hand: deleting
    the `close_text_popouts()` line changes `_call_lines(destroy,
    "self.close_text_popouts")` to `[]`, which only the first `assert guards`
    checks; deleting `super().destroy()` only empties `delegations`).
  - `test_the_pop_out_close_cannot_be_reordered_after_the_window_goes` reads
    `min(guards)` vs `min(delegations)` line numbers and asserts
    `guard < delegation` — swapping the two lines in source changes nothing
    about *whether* the calls exist (rule 1 still passes) but flips this
    comparison, failing only this rule. Independent of rule 1 by construction.
  - `test_nothing_destroys_a_widget_past_the_python_method` scans the whole of
    `src/` for `....tk.call("destroy", ...)` call shape and is unaffected by
    anything inside `item_editor.py`'s `destroy` method at all — it fails only
    if a *different* line of code anywhere under `src/` calls Tcl's destroy
    directly, a condition neither of the first two rules can produce or
    detect.
  No shared AST node, shared regex, or shared fixture ties any two of the
  three together; each is a distinct, independently-triggerable condition.
  Confidence: high — traced by hand against the actual implementations in
  `test_editor_teardown_routes.py`, not inferred from the docstrings.

FINDINGS:
1. P6 — LOW — src/getmoredone/screens/item_editor.py:1793-1796 (destroy's
   docstring). The stated reason for catching `AttributeError` ("an editor
   whose `__init__` did not reach `init_text_panels`") is not actually the
   scenario that exception clause catches — `close_text_popouts()`'s own
   `getattr(self, "text_popouts", {})` default already absorbs that case
   before any `AttributeError` is raised (see (b) above). The clause's
   realistic AttributeError source is `_popout_alive()`'s `popout.winfo_exists()`
   call, which only catches `tk.TclError` internally and would let an
   AttributeError through for a non-Tk popout stand-in. Fix: reword the
   docstring to name the real source, or leave the behavior as-is (it is
   correct either way) and just stop citing a scenario that cannot reach it.
   Confidence: high.
2. P19 — INFORMATIONAL, not a defect — the `on_dialog_close` callback-before-
   pop-out-close reordering in (c) is unobserved by any current call site but
   undocumented as a contract change (no comment in `on_dialog_close` itself
   says callbacks now run before pop-outs close, only the test file's comment
   notes it). A future `on_close_callback` that reads the editor's live state,
   or that re-enters `destroy()`, would be surprised by this order and by the
   lack of re-entrancy guard on `destroy()`. Not filed against this diff
   (every current caller is unaffected and the reordering is the direct,
   correct consequence of moving the guard from `on_dialog_close` into
   `destroy`) — named so a future change to `on_close_callback` usage doesn't
   rediscover it the hard way.

Everything else checked and clean: the three remaining `self.destroy()` call
sites (`on_dialog_close`, `view_parent_item`,
`apply_weekly_tactic_selection`) are now bare and correctly rely on the
override rather than a per-site guard; Cancel's `command=self.destroy` is safe
for the first time in this batch because `destroy` itself is now the guarded
method, closing the exact gap round 4 found; the fourth new rule
(`test_nothing_destroys_a_widget_past_the_python_method`) finds no hit,
meaning no code anywhere under `src/` reaches Tcl's `destroy` directly, which
would be the one remaining way around the override; the scoped suite
(including the rewritten `test_editor_teardown_routes.py`) is green.

VERDICT: APPROVED
