# Spec and plan: put-off count on an Action Item (POC)

Approved 2026-12-18 with POC-D1 to POC-D3 as recommended. Built; coverage is in `docs/spec_coverage.md`.

## What was asked

Every time the Start Date of an Action Item changes, update two numbers on
that item: how many times the Start Date has changed, and how many days it now
sits from its first Start Date.

The user's example: an item starts 12/17. Moved to 12/21: times 1, days 4.
Moved to 12/26: times 2, days 9. Moved to 12/31: times 3, days 14.

## What is there now

- A Start Date changes through one save path, `DatabaseManager.update_action_item`
  → `_save_action_item`. The list screens, Push, drag-and-drop and the Item
  Editor all reach it.
- `reschedule_history` already records a row per move, but only for callers of
  `reschedule_item` (inline edit, Push, drag-and-drop). The Item Editor's Save
  and the Project Board bulk edit change the date without a history row.
- The user's database, read on 2026-12-18: 1,058 items, 3,670 history rows,
  3,558 of them a Start Date change, across 659 items. Earliest row
  2026-01-14.
- Nothing counts moves or stores a first Start Date. `original_due_date` and
  the **Orig. Week** stamp are the nearest existing fields; neither is a count.

## Design

Two new columns on `action_items`:

| Column | Type | Meaning |
|---|---|---|
| `put_off_count` | `INTEGER NOT NULL DEFAULT 0` | Times the Start Date changed |
| `first_start_date` | `TEXT` | The first Start Date the item held; set once |

**Days is not stored.** It is `start_date − first_start_date` in calendar
days, computed on read. In the example that gives 4, 9, 14, the same as adding
up each move. Storing a running total as well would be a second copy that can
disagree with the dates.

**Counting happens in `_save_action_item`, after the write**, by comparing the
Start Date the row held before with the one it holds now. One place covers
every surface, including the two that write no history row. The two columns
are written only there and by the migration; the ordinary item `UPDATE` does
not include them, so an editor holding an old copy of the item cannot reset
them on Save. `today_pin_rank` is protected the same way.

**Why not derive the count from `reschedule_history`:** that table has no row
for an Item Editor Save or a bulk edit, so a derived count would miss those
changes without saying so.

### Rules decided here (say if any is wrong)

1. Days are calendar days, as in the example (12/17 → 12/21 = 4).
2. Giving an undated item its first Start Date is not a change. It sets
   `first_start_date`; the count stays 0.
3. Clearing the Start Date is not a change. The count and first date stay.
4. A change is counted only when the stored date really differs. A Weekly
   Tactic that snaps back to the same week, or a week move refused by a
   collision, counts nothing.
5. Moves the app makes on its own are not counted: the re-file when an item is
   completed, a Google Calendar import updating an imported event, the start-up
   repair, and the other week items moved along with one the user moved.
6. A duplicated item, and the next occurrence of a recurring item, start at 0
   with their own first Start Date.
7. Both numbers are read-only in the UI.
8. Choosing a week in **Set Wk Tactic** moves the date for the user, and
   counts. A save that only snaps a week item back to its week boundary,
   without the caller asking for a new date, does not.

### Open decisions (the user's call)

| ID | Question | Recommendation |
|---|---|---|
| POC-D1 | Does moving a Start Date **earlier** count? | Yes: the request says every change. Times goes up by 1; days goes down, because days is the distance from the first Start Date. |
| POC-D2 | Past moves: fill the new columns from the 3,558 recorded moves, or start every item at 0? | Fill from history. Past Item Editor and bulk-edit changes were never recorded, so a past count can be low; the User Guide will say so. |
| POC-D3 | Where is it shown? | Item Editor only in this batch (one read-only row in the Action Plan panel). A column on Today, Upcoming and All Items is a larger change to five aligned list layouts and is better as its own batch. |

## Acceptance criteria

Tests are in `tests/test_put_off_count.py`, except
POC-M3, which is in `tests/test_put_off_count_editor.py`. Every `DatabaseManager`
takes a `tmp_path` database.

### POC-M1 — columns and migration

| ID | Criterion | Planned test |
|---|---|---|
| POC-M1.1 | A new database has `put_off_count` (`INTEGER NOT NULL DEFAULT 0`) and `first_start_date` (`TEXT`) on `action_items` | `test_pocm11_new_database_has_both_columns` |
| POC-M1.2 | Opening a database without the columns adds them and changes no other column of any existing row | `test_pocm12_migration_adds_columns_and_leaves_rows_alone` |
| POC-M1.3 | (POC-D2) An item with counted history rows gets `put_off_count` = the number of those rows and `first_start_date` = `from_start` of the earliest | `test_pocm13_backfill_counts_history_and_takes_the_earliest_start` |
| POC-M1.4 | A history row is not counted when its reason is `completion_refile` or `inv_repair`, when `from_start` or `to_start` is null, or when the two are equal | `test_pocm14_backfill_skips_system_null_and_unchanged_rows` |
| POC-M1.5 | An item with no counted history gets count 0 and `first_start_date` = its current `start_date` (null if it has none) | `test_pocm15_backfill_without_history_uses_the_current_start` |
| POC-M1.6 | The backfill runs once: reopening the database leaves a count changed since then as it is | `test_pocm16_reopening_does_not_backfill_again` |
| POC-M1.7 | The migration logs how many items were filled from history, out of how many items, and how many history rows were skipped | `test_pocm17_backfill_logs_n_of_m` |

### POC-M2 — counting

| ID | Criterion | Planned test |
|---|---|---|
| POC-M2.1 | A created item with a Start Date has count 0 and `first_start_date` equal to it | `test_pocm21_a_new_item_starts_at_zero` |
| POC-M2.2 | The user's example through `reschedule_item`: 12/17 → 12/21 → 12/26 → 12/31 reads (1, 4), (2, 9), (3, 14) | `test_pocm22_the_requested_example` |
| POC-M2.3 | The same result through `update_action_item` (the Item Editor's path) and `bulk_update_action_items` | `test_pocm23_editor_and_bulk_paths_count_too` |
| POC-M2.4 | A save that leaves the Start Date alone (title only, Due only) counts nothing | `test_pocm24_an_unrelated_save_counts_nothing` |
| POC-M2.5 | First date on an undated item: count 0, first date set. Clearing the date: count and first date unchanged | `test_pocm25_first_date_and_clear_are_not_changes` |
| POC-M2.6 | (POC-D1) A move to an earlier date raises the count by 1 and lowers days | `test_pocm26_an_earlier_move_counts_and_shortens_days` |
| POC-M2.7 | Saving an `ActionItem` object loaded before two moves leaves the count at 2 and the first date unchanged | `test_pocm27_a_stale_copy_cannot_reset_the_counter` |
| POC-M2.8 | A Weekly Tactic rescheduled inside its own week, and one refused by a week collision, count nothing | `test_pocm28_a_snap_back_or_refused_week_counts_nothing` |
| POC-M2.9 | Completing an item that re-files, and a Calendar import that moves an imported event, count nothing | `test_pocm29_app_made_moves_are_not_counted` |
| POC-M2.10 | A duplicate of an item with count 3 has count 0 and its own first date | `test_pocm210_a_duplicate_starts_at_zero` |
| POC-M2.11 | `ActionItem.put_off_days` is `start_date − first_start_date` in days, and 0 when either is missing | `test_pocm211_days_is_derived_from_the_two_dates` |

### POC-M3 — Item Editor

| ID | Criterion | Planned test |
|---|---|---|
| POC-M3.1 | The Action Plan panel has a new last row labelled `Put off:`, and still holds Project, Wk Tactic, Orig. Week, Depth and Work Block in their present rows | `test_pocm31_the_plan_panel_gains_a_row_and_loses_none` |
| POC-M3.2 | For count 3 and days 14 the row reads `3 times, 14 days`; for count 1 and days 1, `1 time, 1 day`; for count 0, `Never` | `test_pocm32_the_row_wording` |
| POC-M3.3 | The row is a label, not an entry: it cannot be edited | `test_pocm33_the_row_is_read_only` |
| POC-M3.4 | Added 2026-12-19. At 3 or more put-offs the line is shaded in the theme's warning colour, at 5 or more in its danger colour, with text colour derived from the fill; below 3 it is plain. The two limits are `put_off_warning_times` and `put_off_danger_times` in settings.json | `test_pocm34_the_level_for_each_count`, `test_pocm34_the_line_is_shaded_by_level`, `test_pocm34_the_limits_come_from_settings` |
| POC-M3.5 | Added 2026-12-19. Settings ▸ Date Increment Settings has `Put off: yellow at (times)` and `Put off: red at (times)`, starting at the stored limits; Save writes them. Both must be whole numbers above 0 with red higher than yellow, or the section saves nothing and shows an error | `tests/test_put_off_settings.py` |
| POC-M3.6 | Added 2026-12-19. Each Put off limit row in Settings has Pick Colour, a swatch and Reset. The chosen `#RRGGBB` (`put_off_warning_color`, `put_off_danger_color`) is the fill; blank or not a colour falls back to the theme's warning/danger colour | `test_pocm36_a_chosen_colour_is_the_fill`, `test_pocm36_a_blank_or_bad_colour_falls_back_to_the_theme`, `test_pocm36_pick_reset_and_save_the_colours` |

### POC-M4 — the record

| ID | Criterion | Verified by |
|---|---|---|
| POC-M4.1 | `docs/USER_GUIDE.md` describes the **Put off** row, the rules above, and the limit on past counts (POC-D2) | `tools/agents/check_docs_sync.py`, read in review |
| POC-M4.2 | `GetMoreDone_MasterSpec_SQLite_v1.md` lists the two columns | read in review |
| POC-M4.3 | `docs/spec_coverage.md` has a row per criterion | read in review |

### Not code-testable

How the row looks in the running app, and whether the backfilled numbers on
the real database look right to the user. Covered by the manual walk below.

## Implementation order

1. POC-M1 tests, then `database.py` (table definition and migration with
   backfill), `models.py` (two fields and the `put_off_days` property), and the
   row mapping in `db_manager.py`.
2. POC-M2 tests, then the counting step in `_save_action_item`, the first-date
   stamp in `create_action_item`, and a `count_put_off=False` argument passed
   by the completion re-file and the Calendar importer.
3. POC-M3 tests, then the row in `screens/item_editor.py`.
4. POC-M4 documents.

Tests are committed separately from `src/`. No new dependency. No new file
under `src/`.

## Adjacent issues found, not fixed

- The Item Editor's Save and `bulk_update_action_items` change dates without a
  `reschedule_history` row, so that table is an incomplete record of moves.
- Push writes its history rows with no reason (426 rows in the user's
  database), so Push cannot be told apart from other callers that pass none.
- `BACKLOG.md` WAS-A3 (a moved sibling gets no history row) is already filed
  and is the reason rule 5 does not count siblings.

## Effort tier

Full: `src/`, a data path and a migration. Two warm passes at most, one cold
`learning-qa` pass over the diff.

## What could break

- The migration runs against the real database on first launch of the new
  version. It only adds two columns and fills them; it rewrites no existing
  column.
- Every item save does one more read and, on a date change, one more small
  write.

## Manual walk (after approval and implementation)

1. Install the GitHub build. Open an item that has been pushed several times
   and check the **Put off** row shows a count and days that look right.
2. Open a new item with a Start Date: the row reads `Never`.
3. Change its Start Date in the editor and Save; reopen: `1 time`, with the
   right days.
4. Push it from Today, then drag it in Drag Schedule; reopen: `3 times`.
5. Complete an item that re-files to another week: its count does not change.
