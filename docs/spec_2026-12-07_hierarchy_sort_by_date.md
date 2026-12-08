# HSD — the Hierarchical tree sorted by date

Date: 2026-12-07
Status: **built, 2026-12-07.** Ten of the eleven criteria are done and held
by `tests/test_hierarchical_sort.py` (18 tests); HSD-H1 is the user's manual
walk and is not done. Eleven mutations, all eleven red. HSD-M9 and HSD-M10
were added by the cold pass, which found that the key as first written
re-created the complaint on the `all` filter -- section 10. The coverage record
is `docs/spec_coverage.md`.

## 1. The request

> in the Hierarchy view show ALL OPEN by default regardless of the Date.
> Currently it only shows tomorrow and future dates - which is wrong.

and, after the measurement below was reported:

> Sort by date

## 2. What is actually wrong

There is **no date filter** in the Hierarchical view. `hierarchical.py` has no
date comparison, and neither does `get_root_items` or `get_children`; the only
two date windows in `src/` are in `get_upcoming_items` and
`get_completed_items`. Measured read-only against the live database on
2026-12-07: the tree draws **all 109 open roots**, six of which are dated
today or earlier, and all six are present.

What they are not is *findable*. `get_root_items` ends
`ORDER BY priority_score DESC, created_at ASC`, which put those six at rows 1,
26, 31, 50, 94 and 99 of 109. Scrolling shows block after block of 2026-12-16
and later, so the view reads as though it starts at tomorrow. The fix is the
order, not a filter — there is no filter to remove.

## 3. Decisions

**D1 — sort in the screen, not in the shared readers.** `get_root_items` has
exactly one caller (`hierarchical.py:211`), but `get_children` has seven in
`src/`: the `get_subtree` walk (`db_manager.py:1090`), `vps_manager.py:1337`,
the Item Editor's child list (`item_editor.py:1685`), the Hierarchical tree
(`:257`, `:347`), the week-collision notice (`week_collision_notice.py:218`)
and `ShowRelatedDialog` (`item_editor_dialogs.py:174`). Re-ordering a reader
six other surfaces depend on, to fix one screen, is the wrong trade. The
screen sorts what it is given, so one key lives in one place and nothing else
moves.

**D2 — the key is `COALESCE(start_date, due_date)`, ascending.** The app's own
idiom for "when does this land", already used by `get_upcoming_items`.
Ascending, so overdue and today come first — which is the complaint.

**D3 — dateless items sort last.** An item with neither date is unscheduled,
not urgent. Measured: 1 of 1026 rows has a NULL `start_date` and none has a
NULL `due_date`, so this is for other databases rather than for this one, but
it decides the branch rather than leaving it to chance.

**D4 — the tie-break is today's order: `priority_score` descending, then
`created_at` ascending.** Equal-dated rows then keep the arrangement the view
has now instead of shuffling, and priority still decides within a day.

**D5 — string comparison, not date parsing.** The columns are TEXT of length
10 (`YYYY-MM-DD`) in every one of the 1026 rows, zero-padded ISO, and
`models.py:113` already compares them with `<` directly. A blank string is
treated as absent, because `COALESCE` in SQL counts `''` as present while
Python's `or` counts it as absent, and the two must not disagree; zero rows
hold one today.

**D6 — one order everywhere on the screen.** The search-results path
(`search_items`, drawn flat) takes the same key, so the view does not reorder
itself depending on whether the search box has text.

## 4. Acceptance criteria

| ID | Criterion | Verified by |
|---|---|---|
| HSD-M1 | `hierarchy_sort_key(item)` is pure: dated items order ascending by `COALESCE(start_date, due_date)`, ties break on `priority_score` descending then `created_at` ascending. | `test_hsdm1_the_key_puts_earlier_dates_first`, `test_hsdm1b_the_tie_break_is_priority_then_creation` |
| HSD-M2 | `due_date` is the key when `start_date` is absent, and a blank string counts as absent for both. | `test_hsdm2_the_date_read_is_start_then_due` (parametrized, 4 cases) |
| HSD-M3 | Dateless items are drawn after every dated one, whatever their priority. | `test_hsdm3_dateless_items_sort_after_every_dated_one` |
| HSD-M4 | The roots are drawn earliest-date first, with an overdue root above a future one of higher priority score. | `test_hsdm4_hsdm5_the_tree_draws_roots_and_children_by_date` |
| HSD-M5 | The children under a root are drawn in the same order. | `test_hsdm4_hsdm5_the_tree_draws_roots_and_children_by_date` |
| HSD-M6 | The flat search-results list takes the same order. | `test_hsdm6_search_results_take_the_same_order` |
| HSD-M7 | The shared readers are untouched: `get_root_items` and `get_children` still return `priority_score` order, so the other six callers see no change. | `test_hsdm7_the_shared_readers_keep_their_own_order` |
| HSD-M8 | Everything else on the screen still works: the Status combo, the search box, the column headers, and the indent of a child row. | `test_hsdm8_the_header_controls_all_survive`; the child indent is held by `test_weekly_tactic_parent.py::test_wtpm35_tree_nests_week_filed_items` |
| HSD-M9 | Open work sorts above everything that is not open, whatever the dates say -- on the `all` filter, and among a parent's children on the default `open` filter. | `test_hsdm9_open_work_leads_whatever_the_dates_say`, `test_hsdm9_a_completed_child_sits_below_its_open_siblings` |
| HSD-M10 | A stored date that is not ISO sorts with the undated items rather than above every real date, and says so in the log. | `test_hsdm10_an_unusable_date_sorts_with_the_undated` (4 cases), `test_hsdm10_an_unusable_date_is_logged_not_swallowed` |
| HSD-H1 | Manual walk, section 7. | **not code-testable** — what "reads as starting today" looks like on a real scroll |

## 5. What is NOT changing

- No filter is added or removed. Every open root the view drew before, it
  draws after; only the order moves.
- `get_root_items`, `get_children` and their SQL are untouched (HSD-M7).
- The Status combo keeps its `open` default — that part of the request was
  already true, and the measurement in section 2 says so.
- No schema change, no new config, no new dependency.

## 6. Risks

- **R1 — the view's own meaning changes.** Priority score stops being the
  first thing the tree is arranged by. That is the request, and D4's tie-break
  keeps priority deciding within a date.
- **R2 — a parent may now sort after its own child.** The tree is drawn
  recursively from the roots, so a child is always drawn under its parent
  whatever its date; only siblings reorder. Worth stating because "sorted by
  date" invites the expectation that the whole flat list is date-ordered, and
  it is not — the tree shape wins.
- **R3 — `get_subtree` and the delete guard read `get_children`.** Untouched
  by D1, and HSD-M7 is the test that keeps it that way.

## 7. Manual walk (HSD-H1)

1. Open **Hierarchical**. The first rows are the oldest-dated open items, not
   2026-12-16.
2. Confirm an item dated today appears above one dated next week that has a
   higher priority score.
3. Type in the search box. The flat results are in the same order.
4. Switch Status to **completed**, then **all**. The order rule is unchanged.
5. Expand a root with children. Children are date-ordered under their parent,
   and the parent is still above them.

## 8. Build order

1. `hierarchy_sort_key` and its pure tests, red first.
2. Apply it to the roots, the children and the search path in
   `hierarchical.py`.
3. HSD-M7, the test that pins the shared readers' own order.
4. HSD-M8 regression over the screen's controls.
5. Mutation gate, then one cold pass over the diff.

Tests go in `tests/test_hierarchical_sort.py`, a new file. The screen had no
test file of its own before this batch -- a plain `test_hierarchical` module
does not exist, and naming that absent path as a literal here is what
`tests/test_traceability_refs.py` reads as a broken pointer. The screen is
currently reached
only side-on, by ten files testing something else through it
(`test_weekly_tactic_parent.py`, `test_priority_level_colors.py`,
`test_list_screen_resize.py` and so on). So HSD-M8's regression over its
controls is new coverage, not a re-run of an existing guard. Committed
separately from the `src/` change.

The SPF batch closed at a 2.6x test-to-code ratio against a 2x ceiling,
because each screen-level criterion costs a window built and torn down. The
same shape applies here: HSD-M1 to M3 are pure and cheap, M4 to M8 are not.
The ratio will be reported as measured rather than predicted.

## 9. What the build measured (2026-12-07)

**Ratio.** 359 test lines against 63 inserted source lines, of which about 23
are code and the rest docstring: 5.7x on lines, nearer 15x on code. Far over
the 2x ceiling, and reported as measured rather than trimmed to fit. The source
change really is one key plus three call sites; six of the ten machine criteria
are about what the screen *draws* or which Status the box is on, and each of
those costs a window built and torn down. Cutting to 2x would mean dropping the
checks that the key reaches all three call sites and that open work still
leads -- and the second of those is the finding the cold pass had to catch
because no test covered it.

**Mutation gate.** Eleven mutations, all eleven red, run by a scratch script
that is not committed: drop the open-work-first flag; invert it; drop the
dateless flag; drop the `due_date` fallback; drop the `.strip()`; stop
validating the date; swallow the unusable-date warning; flip the priority
tie-break; and remove each of the three `sorted()` calls in turn. No green, no
invalid. The first seven of those ran before the cold pass and the last four
after it, which is the rule that every in-loop fix is itself in scope for the
next pass.

**One thing the tests had to work around.** `create_action_item` recomputes
`priority_score` from the four factors, so a score passed to the constructor
never reaches the row. The first draft of the DB-backed tests set
`priority_score` directly, and HSD-M7 failed for the right reason -- both items
had scored 0 and `created_at` decided their order. The tests set `importance`
instead.

**Suite.** Run twice, before and after the cold pass's fixes, over the twelve
files that touch this screen or guard the repo's pointers, plus the colour and
docs-sync guards. The first run was 508 passed, 16 skipped with one failure,
and the failure was in this spec rather than in the code: section 8 named a
test module that does not exist as a literal path, which
`tests/test_traceability_refs.py` reads as a broken pointer. Reworded. The
second run, after the fixes and with two guards added, was 562 passed, 16
skipped, no failures.

## 10. What the cold pass found (2026-12-07)

One `learning-qa` pass over the three commits. Two findings, both medium, both
fixed in this batch. Fourteen of the forty-five catalogued patterns were in
play; the pass states what it did not cover, including the pre-existing N+1
`get_children` call per drawn row, which this change does not touch.

**F1 (P7/P2) -- the key ignored `status`, and so re-created the complaint on
the `all` filter.** A completed item keeps the dates it had, and a finished
item's dates are in the past almost by definition. Measured on a copy of the
live database: 850 roots with no status filter, 742 completed of which 740 are
dated before today, against 108 open all dated 2026-12-08 or later. The first
open root sat at position 138 of 850 under the old score order and would have
sat at **743 of 850** under a date-only key -- worse than what it replaced. It
reached the default `open` filter too: `get_children` takes no status filter,
so a parent's child list mixes statuses (157 of 176 children in the live
database are completed), and two parents had a completed child dated earlier
than their earliest open one. Fixed by making "not open" the leading element of
the key. The reason no test caught it is worth recording: all three screen
tests in the first draft ran the `open` default, so no test touched the Status
box at all.

**F2 (P2/P40) -- a non-ISO date would have pinned itself above every real
one, in silence.** Nothing on the write path enforces the format:
`Validator.validate_action_item` and `validate_and_raise` have zero callers in
`src/`, and `item_editor.py:1113` and `:1139` both catch the parse error and
store the raw entry text. So `12/07/2026` is storable, and `"12/07/2026" <
"2026-..."`, which would have put one mistyped row at the top of the tree with
nothing said. Fixed in the key rather than in the editor -- parse with
`date.fromisoformat`, treat a failure as no date at all, and log a warning
naming the item. Zero of the 1026 live rows are malformed today, which is why
this is medium and not high.

**Not findings, checked and cleared.** The string date comparison is sound for
every shape the readers can deliver (`Optional[str]`, and every writer calls
`.isoformat()`); `sorted()` drops nothing, there being no cap or slice
anywhere on the screen; and the key cannot raise on a `None` or blank field.
One dead line was removed from `test_hsdm4_hsdm5_...` -- an `assert later.id
and earlier.id` that could not fail, the ids being generated UUIDs read back
off the returned objects.

**Left as it is.** On the `completed` filter the tree now reads oldest start
date first. That is the same rule as everywhere else on the screen, and
Completed has its own screen for recently-finished work, so no third branch was
added for it.
