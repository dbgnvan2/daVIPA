# Spec and plan: one way to move a Weekly Tactic's week (WAS)

Date: 2026-12-07. Status: **plan, awaiting approval. No code written.**

Closes `BACKLOG.md` `ESD-A2`, and three further defects the investigation
measured in the same branch.

## What was asked

> fix ESD-A2

`ESD-A2`, as filed on 2026-12-05: *the editor's Save does not move a Weekly
Tactic's week range; a list row's Start edit does.* It was filed from reading
both paths, not from running them. Running them found more.

## What is there now

Two functions write a week item's dates, and they do not agree.

`reschedule_item` (`db_manager.py:1247`) — what a list row's Start cell calls —
opens with a branch for `item.item_type == "week" and item.week_action_id`.
That branch is raw SQL: it updates the `week_actions` row and then every
`action_items` row sharing that `week_action_id`, records history, commits and
returns `True`.

`update_action_item` (`db_manager.py:287`) — what the Item Editor's Save calls
— snaps the item to its week (`_normalize_week_item_dates`), early-returns out
of the re-file for week items, catches a unique-index violation as a collision
(`_handle_week_collision`), and writes **one** `action_items` row. It never
touches `week_actions`.

### Measured, not read

A throwaway probe built a `week_actions` row with two week items linked to it
and drove both paths. The probe is deleted; its findings:

| | Finding | Severity |
|---|---|---|
| **WAS-F1** | `ESD-A2` as filed. After an editor Save the item moved to the new week and `week_actions` plus the sibling week items stayed on the old one. Measured: item `2026-01-19`, `week_actions` `2026-01-26`. The VPS planning screens query `week_actions.week_start_date`, so they keep showing the tactic in the week it left | medium |
| **WAS-F2** | Moving a week-action-linked item onto a week its APE already holds raises an **uncaught** `sqlite3.IntegrityError` out of `reschedule_item`, **and leaves a partial write**: `week_actions` had moved to `2026-02-09`, both items were still on `2026-01-26`, and nothing rolled back. The week action now names a week none of its items occupy | **high** |
| **WAS-F3** | That branch does not snap. Rescheduling a linked item to a Wednesday stored `2026-03-04..2026-03-06` as its "week", and wrote that date into `reschedule_history` too. The same gesture on an unlinked week item snaps to the Monday, `2026-03-02` | medium |
| **WAS-F4** | Context, not a defect: the unique index is `action_items(annual_plan_element_id, start_date) WHERE item_type='week'`, so two week items share a `week_action_id` only when their APEs differ. "Every sibling" is never two rows on one APE | — |

WAS-F2 also makes the function's own docstring false. It promises `False` with
`last_week_collision` set when "the item was a week item whose target week is
already taken". Two tests assert exactly that and pass —
`test_weekly_tactic_schema.py::test_wt_m1c5_reschedule_reports_a_refused_move`
and `::test_wt_m1c5_reschedule_history_records_where_the_item_landed` — because
`make_week_item` sets no `week_action_id`, so both take the *other* branch. The
`week_action_id` branch has no test at all. That is why four defects sat in it.

## The shape of the fix

The branch is a second, worse implementation of what `update_action_item`
already does properly. So: delete it, and give the good path the one thing it
lacks.

1. **`_sync_week_action_range(item)`** — new private method. For a week item
   carrying a `week_action_id`, write the item's dates (already snapped by the
   time it runs) to the `week_actions` row and to the sibling week items.
2. **Call it from inside `update_action_item`'s transaction**, after the write
   succeeds. That is the choke point both surfaces reach, so both get it —
   the same "single hook" argument `_refile_into_weekly_tactic` already
   carries in its docstring.
3. **`reschedule_item` loses its week branch** and falls through to the
   ordinary path, which calls `update_action_item`. It thereby gains snapping
   (WAS-F3), collision handling (WAS-F2), history written after the save, and
   the sync.
4. **One behaviour has to be carried across**, not dropped: the old branch
   read `week_actions` to fill a `None` date — `target_start = new_start or
   wa["week_start_date"]`. A caller passing `new_start=None` means "keep the
   week action's start", not "clear it". That defaulting moves ahead of the
   fall-through.

### Decisions I am taking, and why

- **The sync runs inside the existing transaction, after the write.** A
  sibling move can itself violate the unique index; inside the transaction
  that rolls the whole save back and reports a collision, which is what
  WAS-F2 is. Running it after the write means it never has to guess what the
  snapper will do with the dates.
- **It runs for every caller of `update_action_item`, the Google Calendar
  importer's `refile=False` included.** `refile` turns off the *re-file*
  cascade, which is a different thing from keeping a row's own week action in
  step with it. A week action that disagrees with its items is the bug; no
  caller wants that state.
- **`week_actions.week_end_date` takes the item's `due_date`.** That is what
  both paths do today.

## Acceptance criteria

New file `tests/test_week_action_date_sync.py` unless noted. Every criterion
needs a week item with a `week_action_id` — the gap that hid all four defects —
so the fixtures get a helper for that (`WAS-M4.1`).

### WAS-M1 — the editor's Save moves the week (this is ESD-A2)

| ID | Criterion | Verified by |
|---|---|---|
| WAS-M1.1 | After `update_action_item` moves a linked week item, the `week_actions` row holds the item's new start and end | `::test_wasm11_the_editors_save_moves_the_week_action` |
| WAS-M1.2 | The sibling week items on other APEs move with it | `::test_wasm12_the_siblings_move_too` |
| WAS-M1.3 | An ordinary item, and a week item with no `week_action_id`, touch no `week_actions` row | `::test_wasm13_an_unlinked_item_syncs_nothing` |
| WAS-M1.4 | Saving a linked week item without changing its dates rewrites nothing — no `updated_at` churn on `week_actions` | `::test_wasm14_an_unchanged_week_is_left_alone` |

### WAS-M2 — a refused move refuses cleanly

| ID | Criterion | Verified by |
|---|---|---|
| WAS-M2.1 | Rescheduling a linked week item onto a week its APE already holds returns `False` and sets `last_week_collision`, instead of raising | `::test_wasm21_a_taken_week_is_refused_not_raised` |
| WAS-M2.2 | After that refusal the `week_actions` row is **unchanged**, and so are every item's dates — the partial write of WAS-F2 is gone | `::test_wasm22_a_refused_move_writes_nothing` |
| WAS-M2.3 | A sibling's own collision refuses the whole save the same way, leaving nothing half-written | `::test_wasm23_a_sibling_collision_rolls_the_save_back` |
| WAS-M2.4 | `reschedule_item`'s docstring promise now holds on both branches — the two existing tests in `test_weekly_tactic_schema.py` still pass, and the same assertions hold for a *linked* item | `::test_wasm24_the_linked_item_honours_the_documented_contract` |
| WAS-M2.5 | A save that fails part way through the sync leaves the `week_actions` row where it was, on the `refile=False` path too | `::test_wasm25_a_save_that_fails_part_way_leaves_the_week_action_alone` |
| WAS-M2.6 | A save that changed no date does not revert a deliberate Week Action editor edit | `::test_wasf4_a_title_only_save_does_not_revert_a_week_action_edit` |
| WAS-M2.7 | Clearing a week item's dates touches no `week_actions` row and is not reported as an occupied week | `::test_wasf5_clearing_the_dates_is_not_reported_as_an_occupied_week` |
| WAS-M2.8 | When the recovery re-sync fails too, the refusal is reported rather than raised | `::test_wasf6_a_sibling_that_cannot_move_back_is_reported_not_raised` |
| WAS-M2.9 | A clash in another plan element is not blamed on the user's own | `::test_wasf5_the_notice_names_the_right_plan_element` |
| WAS-M2.10 | An `IntegrityError` naming another constraint comes back out instead of becoming "that week is taken" | `::test_wasf5_another_constraint_is_not_dressed_up_as_an_occupied_week` |
| WAS-M2.11 | The attribution of a refusal comes from the refusal, not from the last one | `::test_wasf8_a_sibling_refusal_does_not_relabel_the_next_one` |
| WAS-M2.12 | The Item Editor does not write "✓ Saved" over a refused week | `::test_wasf3_the_editor_does_not_write_saved_over_a_refused_week` |

### WAS-M3 — one set of dates, snapped

| ID | Criterion | Verified by |
|---|---|---|
| WAS-M3.1 | Rescheduling a linked week item to a Wednesday snaps it to its week start, as the unlinked path already does | `::test_wasm31_a_linked_week_item_snaps_like_any_other` |
| WAS-M3.2 | `week_actions` receives the **snapped** dates, never the raw request | `::test_wasm32_the_week_action_takes_the_snapped_dates` |
| WAS-M3.3 | `reschedule_history` records the snapped dates for a linked item too | `::test_wasm33_history_records_where_a_linked_item_landed` |
| WAS-M3.4 | A `None` new start keeps the week action's current start rather than clearing it (the behaviour carried over from the deleted branch) | `::test_wasm34_a_none_start_keeps_the_week_actions_own_start` |

### WAS-M4 — the hook stays single, and the record

| ID | Criterion | Verified by |
|---|---|---|
| WAS-M4.1 | `tests/weekly_tactic_fixtures.py` gains `make_linked_week_item`, so a linked week item is one call | used by every test above |
| WAS-M4.2 | No `UPDATE week_actions` statement setting dates exists outside the new helper — asserted from the AST, with an exact count, not a floor | `::test_wasm42_one_place_writes_a_week_actions_date_range` |
| WAS-M4.3 | `tests/test_weekly_tactic_surfaces.py`'s existing "hook lives at one layer" assertions still pass unchanged | that file |
| WAS-M4.4 | `BACKLOG.md` retires `ESD-A2` to `docs/unused-docs/`; CHANGELOG, `docs/spec_coverage.md` and this spec updated | `check_docs_sync.py`; no test (no guard reads prose) |

### Not code-testable

- **WAS-H1 — the VPS planning screens show the tactic in its new week after
  an editor Save.** The criteria above prove the `week_actions` row moved,
  which is what those screens query, but that the Vision Planning Hub and the
  Set Wk Tactic label actually redraw is a screen behaviour behind a real
  window. **Your manual walk**, below.

### The cold pass's findings, fixed inside the batch

The cold `learning-qa` pass over the committed diff returned five findings,
two high. Four were behavioural; all four were reproduced against a temp
database before anything was changed, and the reproduction is what settled
them — none was taken on the report alone.

- **WAS-F4 (high).** The sync fired whenever the `week_actions` row *differed*
  from the item, not when the save had *moved* it. So a save that changed only
  a title reverted a deliberate edit in the Week Action editor and reported it
  as a clean `True`. Two live producers of that disagreement:
  `VPSManager.update_week_action`, which the Week Action editor calls with both
  dates on every Save and which touches no week item, and
  `backfill_action_item_segments`, which re-snaps every week item to the
  current `first_day_of_week` on launch and leaves `week_actions` alone. Fixed
  by passing the previous dates in: the move propagates, the disagreement does
  not, and a create propagates nothing — a new tactic joins the week it is
  filed under rather than moving it. WAS-M2.6.
- **WAS-F5 (medium, three faces).** Widening the save's `try` to take in the
  `week_actions` write meant any `IntegrityError` on a week item was reported
  as "that week is taken". Reachable: clearing Start in the Item Editor sends
  `None`, no validator requires a start date, and `week_actions.week_start_date`
  is `NOT NULL` — the notice then read "…instead of moving to None". The same
  sentence was also given when the refusal came from a sibling in a *different*
  plan element, sending the user to check their own, where the week was free.
  Fixed three ways: the sync skips an item with no dates, the handler matches on
  the week index by name (`WEEK_UNIQUE_CONSTRAINT`) and re-raises anything else,
  and `describe_week_collision` has a second sentence for a sibling clash.
  WAS-M2.7, WAS-M2.9, WAS-M2.10.
- **WAS-F6 (high).** When the siblings already disagreed with their week
  action, the handler's recovery re-sync failed too and raised out through the
  transaction with `last_week_collision` still `None`. The rollback kept the
  database consistent, but every surface said nothing, and the drag loop in
  `screens/drag_schedule.py` has no `try` around its `reschedule_item` call, so
  the remaining dragged items were abandoned and the refresh skipped (P2/P6).
  Fixed by catching it and reporting it as a sibling refusal. WAS-M2.8.
- **WAS-F7 (medium, a test defect).** `WAS-M1.3` claimed to cover "an ordinary
  item and a week item with no `week_action_id`", and saved no ordinary item.
  Deleting the `item_type` half of the sync's guard left it green — and that
  half is load-bearing, because every item
  `auto_create_action_items_from_steps` creates is an ordinary item carrying a
  `week_action_id`; without the guard, rescheduling such a step collapsed the
  whole week onto that step's single day. The test now moves such an item and
  asserts the week action and the tactic are untouched. The move matters: a
  title-only save returns at the changed-dates gate before the guard is
  reached, which is why the first attempt at this test was still green under
  the mutation.

The fifth finding was prose: `_sync_week_action_range`'s docstring called
itself "the single place this write happens", which is not true —
`vps_manager_planning.update_week_action` is the other writer, and the AST
guard structurally cannot see it, because its `SET` clause is built with an
f-string. The docstring now says "the only place an *item save* writes this"
and names the other writer.

### The second cold pass, in a different failure family

`AGENTS.md` requires a further pass when one produces a high-severity finding,
cold and in a different family. This one was test quality and the surface
contract. Eight findings; two were defects of the *first round of fixes*, which
is the least-reviewed code in any change:

- **WAS-F8 (major).** "A sibling is what the index refused" was kept on the
  manager. `app.py` builds one manager per session, and the sync is not entered
  at all when the item's own write is what failed — so there was no moment at
  which the flag was cleared. After one sibling clash, every later clash in the
  user's own plan element was described as somebody else's: WAS-M2.9's
  misdirection, inverted. Fixed structurally rather than by clearing the flag:
  the fact rides on a `SiblingWeekRefused` exception, a subclass of
  `IntegrityError` so every existing `except` still catches it, and there is no
  instance state left to go stale. WAS-M2.11.
- **WAS-F3 (major).** `ItemEditorDialog.save_item` threw away
  `update_action_item`'s return value, wrote "✓ Saved" and returned True — so
  Save & Close, the primary button, destroyed the status line the refusal had
  just been written to and the user saw nothing at all (P6). The editor is the
  surface `ESD-A2` named, and this batch is what made a refusal reachable there
  for a linked Weekly Tactic, so it is this batch's work and not a follow-up.
  WAS-M2.12.

Four test defects from the same pass, all repaired:

1. `WAS-M1.3`'s unlinked-week-item negative is **unfalsifiable** — with the
   `week_action_id` half of the guard deleted, SQL `WHERE id = NULL` matches no
   row and nothing changes. The docstring claimed both negatives were covered;
   it now records which one can fail and which is defensive.
2. The `source == "sibling"` assertion in the WAS-F6 test was true by
   construction from the stale flag. The exception removes the stale path, and
   a mutation that attributes every refusal to a sibling, or none, now reddens.
3. The AST guard parsed only `db_manager.py`, while `DatabaseManager` is
   `DatabaseManager(DBManagerProjectBoardsMixin, DBManagerCommitmentsMixin)` —
   a second writer added to either mixin was invisible to the guard written to
   catch exactly that. It parses all three modules now, and names the two holes
   no AST assertion can close: SQL built as an f-string, and a statement
   setting only `week_end_date`.
4. The two class-level stand-ins for `_sync_week_action_range` are now
   `patch.object(..., autospec=True)`, bound to the real signature — one had
   already drifted during the build. That change surfaced a fifth problem: this
   test file imported `getmoredone.db_manager` while the fixtures import
   `src.getmoredone.db_manager`. Both import; they are two module objects with
   two different class objects, so `patch.object` against the imported spelling
   patched a class no fixture ever instantiates. One spelling throughout now.

One more, outside the batch's own files and fixed because it was false on the
docstring of the code that sets the column: `item_editor_form.py` said
`week_action_id` was "the dead legacy FK (WT-F6): NULL on every row and
pointing at an empty table". `auto_create_action_items_from_steps` stamps it on
every item it creates, and this batch turned it into the link an item save
follows.

Three findings are not this batch's code and are filed as `WAS-A1` to `WAS-A3`
in `BACKLOG.md`: the multi-item drag reports at most one refused week, the
notice label has no `wraplength`, and a moved sibling gets no
`reschedule_history` row. The pass also raised two cosmetics that
`effort-budget.md` rule 3 drops rather than files: a duplicated
`notify_weekly_tactic_changes` call in `upcoming.py`, and this test module's
"No Tk" claim, which is corrected in place.

### Added during the build, not in the approved plan

**WAS-M2.5.** The plan's step-3 decision was to wrap *every* caller's save in
one transaction, not only the re-filing branch. The mutation check found that
reverting `update_action_item` to its old per-branch transaction left all
thirteen tests green, so that decision had nothing asserting it. The criterion
and its test were added rather than the decision dropped: without the wrapper
the two `UPDATE`s sit in SQLite's implicit transaction after a failure —
uncommitted but not rolled back — and the next commit from anywhere flushes
them. The `refile=False` caller is the Google Calendar importer.

## Implementation order

1. `tests/weekly_tactic_fixtures.py` — `make_linked_week_item` (WAS-M4.1).
2. The four failing tests for WAS-F1 and WAS-F2 **first**, against today's
   code, so the defects are red before anything is fixed. The backlog item
   asked for this as step one and it is still step one.
3. `_sync_week_action_range` and its call site in `update_action_item`.
4. Delete `reschedule_item`'s week branch, carrying the `None`-date defaulting
   into the fall-through.
5. The rest of the tests, then the AST guard (WAS-M4.2).
6. Records, last.

Commits: src, then tests, then docs, separately.

## Adjacent issues found, not fixed

1. **`reschedule_item`'s docstring described behaviour one of its two branches
   never had.** Fixed as a side effect here, since the branch goes away. Worth
   recording as the reason four defects hid: the contract was documented,
   tested, and true only on the path the tests happened to take.
2. **`week_actions.week_end_date` is free to disagree with
   `week_start_date + 6`.** Both paths write the item's `due_date`, which the
   snapper sets to the week end — but nothing enforces it, and a direct
   `week_actions` write (the VPS editors) could store any pair. Out of scope.
   The cold pass sharpened this one: the Week Action editor can move a week
   action's *week* and leave every one of its items behind, which is the state
   WAS-F4 then propagated the wrong way. Nothing reconciles it; the batch only
   stops making it worse.
3. **A moved sibling gets no `reschedule_history` row.** The sync moves the
   other week items on the same week action, and `_record_reschedule`'s
   docstring makes a history row the standard for a date change — but only the
   item the user edited gets one. The sibling count is logged
   (`[weekly_tactic] … sibling week item(s) … moved with it`), so it is not
   silent (P2), and that log line is asserted by no test. Raised by the cold
   pass; out of scope here, one hop.

4. **The startup normaliser silently moves stray week items.** WAS-F3 let
   mid-week week items be stored; the normaliser then moves them on a later
   launch with no record. Once WAS-F3 is fixed the app stops producing that
   state, but old databases still hold it. Out of scope — a migration
   question, not this change.

## Effort tier

**Full** (`~/.claude/standards/effort-budget.md`): `src/`, a data path, a
status-bearing write, and a transaction boundary. Tests for the change, a full
sweep, and at least one cold pass over the diff. This one earns the cold pass
on its own merits — it changes what a shared write path does for every caller.

## Risk, stated plainly

`update_action_item` is called from the editor, the list screens, the bulk
update, the importer and `create_action_item`'s siblings. Step 3 adds a write
to all of them for one class of row (a week item with a `week_action_id`).
That is the intent — one hook — but it is the step most likely to surprise,
and `tests/test_weekly_tactic_surfaces.py` plus `test_weekly_tactic_linking.py`
are the files that would notice. Both run in step 3's verification, not at the
end.

## Status, 2026-12-07

**Built.** Every code-testable criterion is `done` — the sixteen planned, plus
the eight the two cold passes added (`WAS-M2.5` to `WAS-M2.12`) — and
`WAS-M4.4` is this record. `WAS-H1` is not code-testable and waits on the
manual walk below. The criteria and the tests that prove each are in
`docs/spec_coverage.md`.

Eight of the first fourteen tests were red against the old code, each for its
own measured reason; the file holds 21 now. Verification:
`tests/test_week_action_date_sync.py` plus `test_weekly_tactic_surfaces.py`,
`test_weekly_tactic_linking.py`, `test_weekly_tactic_schema.py`,
`test_weekly_tactic_dedupe.py`, `test_database.py`, `test_today_pin.py`,
`test_vps_integration.py`, `test_ape_week_actions.py`, the eight item-editor
suites, `test_editor_start_date_modal.py`, `test_modeless_notices.py`,
`test_ui_presence.py` and the five repo guards — **580 passed, 1 skipped** (a
CI-only display check). One failure on the way there and it was real:
`docs/ui_color_inventory.md` went stale on the line shifts in `src/`, which
`tools/color_audit.py` regenerates and which is committed with the change.

**Mutations: 17 across three rounds, all red but two, and both of those were
closed.** The planned round: dropping the sync call from the save (8 red),
dropping the recovery re-sync (2), dropping the sibling `UPDATE` (3), dropping
the `week_actions` `UPDATE` (3), dropping `reschedule_item`'s `None`-date
defaulting (1), reverting the transaction wrapper (1). The first pass's
round: the changed-dates gate (2), the empty-dates guard (1), the `item_type`
half of the guard (1), the constraint check (1). The second pass's round:
every refusal attributed to a sibling (1), none attributed to a sibling (2),
the sibling marker not raised (2), the recovery re-sync raising again (1), the
editor swallowing the refusal (1), one wording for both clashes (1).

The two that first came back green are worth recording, because each named a
real gap rather than a surplus guard. Reverting the transaction wrapper left
all thirteen tests green, which is how `WAS-M2.5` came to exist. Dropping the
`item_type` half of the sync's guard left `WAS-M1.3` green, because a
title-only save returns at the changed-dates gate before the guard is reached
— the test now *moves* the ordinary item.

One mutation stayed green and no test was written for it: including the item's
own row in the sibling `UPDATE`. It writes the dates that row already holds, so
there is no behaviour to assert, and the comment in the code says so rather
than claiming the exclusion is load-bearing. One line is asserted by nothing
and is not pretended otherwise: the sibling-count log.

## WAS-F4 — nothing in the app links a Weekly Tactic to a week action

**Measured 2026-12-07 by the third cold pass and re-checked by hand. This is
the batch's premise, and it does not hold today.** The sync propagates a move
through `action_items.week_action_id` on a row whose `item_type` is `week`, and
no code path produces that row:

- Both week-item creators leave the column unset —
  `src/getmoredone/weekly_tactic.py:564` and
  `src/getmoredone/vps_manager.py:1102`.
- Every other writer of the column produces *daily* items, or copies the column
  without touching `item_type`: `vps_manager_planning.py:922,986`,
  `screens/item_editor_form.py:115`, `screens/item_editor.py:1946`,
  `db_manager.py:959`, `screens/vps_planning.py:1055`. `db_manager.py:3089` is
  the row-to-`ActionItem` mapper, a read.
- No migration backfills it. `vps_schema.py:748-751` adds the column and stops.
- The user's own database, read at `mode=ro`: **1022 action items, 25 of them
  week items, 0 rows of any kind with a `week_action_id`, and 0 `week_actions`
  rows for one to point at.**

So the shape WAS-M1 keeps in step is one the running app cannot currently
produce, and `tests/weekly_tactic_fixtures.py::make_linked_week_item` builds it
by hand. What this batch changed that *is* reachable today: `reschedule_item`
no longer holds a second, broken copy of the week logic (WAS-F1 to WAS-F3 were
real defects in code the app runs), the collision is reported rather than
raised, and the Item Editor can say no (WAS-M2.11, WAS-M2.12) — a week
collision needs only two week items in one plan element in the same week, which
the re-snap on a `first_day_of_week` change can produce.

ESD-A2, which asked for this batch, described the asymmetry by reading both
paths and said so: "Verified by reading both paths, **not** by a test". The
reading was right about the two code paths and wrong about one of them being
reachable.

**The open question is not in this batch's scope**: whether a Weekly Tactic
*should* belong to a week action, and if so which code should link it. Filed as
`WAS-A4`.

## WAS-F3 (third pass) — not a defect

The third pass reported that `save_item`'s `return False` on a refused week sits
ahead of `_apply_project_link`, discarding a Project the user picked in the same
dialog. Checked and rejected: `moved is False` is reachable only for a week
item (`_handle_week_collision` re-raises for any other `item_type`), and a week
item cannot be filed under a Project at all — `link_item_to_project_exclusive`
calls `_refuse_if_weekly_tactic` (PL6,
`tests/test_project_multi_link.py::test_f2_filing_never_strips_a_weekly_tactics_plan_element`).
There is no link to discard. Reordering the two was written and reverted,
because on that path it would replace the week notice with `Error: …`.

## Manual walk (after approval and implementation)

Quit the app and relaunch from source — no hot reload.

**Steps 1 to 3 cannot be performed.** They begin "find a Weekly Tactic that
belongs to a week action", and there are none — see WAS-F4 above for the counts.
They are kept as written because they are the walk for the day something links
the two. Step 4 stands on its own and is the one to walk.

1. Vision Planning Hub → find a Weekly Tactic that belongs to a week action.
   Note its week.
2. Open it in the Item Editor → Dates tab → move Start to another week with
   the 📅 button. Save.
3. Back to the planning hub: the tactic should now appear under the new week,
   and the Set Wk Tactic label should say the new week. **Before this change
   it stayed in the old one.**
4. Try moving a tactic onto a week the same Annual Plan Element already has a
   tactic in. It should refuse and tell you, leaving both tactics where they
   were. **Before this change it threw an error into the log and left the week
   action pointing at a week with nothing in it.**
