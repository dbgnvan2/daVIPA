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
3. **The startup normaliser silently moves stray week items.** WAS-F3 let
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

**Built.** Fifteen of the sixteen code-testable criteria are `done` and
`WAS-M4.4` is this record; `WAS-H1` is not code-testable and waits on the
manual walk below. Commits `b1bb4e8` (src) and `9d1dc79` (tests); the criteria
and the tests that prove each are in `docs/spec_coverage.md`.

Eight of the fourteen tests were red against the old code, each for its own
measured reason. Verification: `tests/test_week_action_date_sync.py` plus
`test_weekly_tactic_surfaces.py`, `test_weekly_tactic_linking.py`,
`test_weekly_tactic_schema.py`, `test_weekly_tactic_dedupe.py`,
`test_database.py`, `test_today_pin.py`, `test_vps_integration.py` and the five
repo guards — 340 passed, 1 skipped (a CI-only display check). Seven mutations
run: dropping the sync call from the save (4 red), dropping the no-op early
return (1), dropping the collision-path re-sync (1), dropping the sibling
`UPDATE` (2), dropping `reschedule_item`'s `None`-date defaulting (1), and
reverting the transaction wrapper (1, after WAS-M2.5 was added). The seventh,
including the item's own row in the sibling `UPDATE`, stayed green and no test
was written for it: it writes the dates the row already holds, so there is no
behaviour to assert. The comment in the code says so rather than claiming the
exclusion is load-bearing.

## Manual walk (after approval and implementation)

Quit the app and relaunch from source — no hot reload.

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
