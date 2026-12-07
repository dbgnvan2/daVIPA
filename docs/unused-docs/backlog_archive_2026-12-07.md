# Backlog items closed on 2026-12-07

One item, the last one left from the Start Date modal batch.

### ~~ESD-A2 — the editor's Save does not move a Weekly Tactic's week range; a list row's Start edit does~~ — closed 2026-12-07

Closed by the `WAS` batch: spec and plan
`docs/spec_2026-12-07_week_action_date_sync.md`, commits `b1bb4e8` (src) and
`9d1dc79` (tests), criteria in `docs/spec_coverage.md`.

The item described the asymmetry correctly and was medium. Writing the test it
asked for as step one found three further defects in the branch it named,
none of them recorded anywhere:

1. `reschedule_item`'s week branch snapped no dates, so a linked week item
   rescheduled to a Wednesday was stored on that Wednesday — a state the week
   item invariant says cannot exist, and one the startup normaliser then moves
   silently on a later launch.
2. It caught no `IntegrityError`. Moving a tactic onto a week its Annual Plan
   Element already held raised through a Tk callback: the `week_actions` row
   had already moved to the target week while every item stayed behind, and
   nothing rolled it back. The branch's own docstring promised `False` and
   `last_week_collision` instead.
3. It returned `True` unconditionally, so a caller could not tell.

Why all three were invisible: every existing week item fixture leaves
`week_action_id` unset, so every existing test took the other branch. The two
tests in `test_weekly_tactic_schema.py` that assert the refusal contract pass,
and have always passed, on the path they happen to take. The branch itself had
no test at all.

The fix is the one the plan proposed: the branch is deleted, a week item takes
the ordinary `update_action_item` path like everything else, and one new
method — `_sync_week_action_range` — writes the `week_actions` row and the
sibling week items, called from `_save_action_item` inside the same `try` that
already handles a week collision. An AST guard asserts that method is the only
writer of a `week_actions` date range.

Fourteen tests, `tests/test_week_action_date_sync.py`, eight of them red
against the old code. `WAS-H1` — that the VPS planning screens redraw — is not
code-testable and is the user's manual walk, in the spec's last section.
