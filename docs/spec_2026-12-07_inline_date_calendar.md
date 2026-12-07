# Spec — a calendar on the Edit Start Date modal (IDC, 2026-12-07)

**Status: built. See the Status section at the end.**

## The request

> on the date picker popup add a Calendar ICON that opens a regular Calendar
> style date picker so the user can navigate to a specific date.

The popup is `InlineDateDialog` (`src/getmoredone/screens/inline_editors.py:44`),
titled "Edit Start Date" and "Edit Due Date". Today it offers a typed entry, a
`Today` button, `-1`, `Clear`, and the thirteen-rung "From today" ladder
(ESD-M1.1). Every way to reach a date is relative to today or typed by hand, so
"the 3rd Tuesday of March" means counting, or typing `2027-03-16` and trusting
the arithmetic.

## What already exists, and the decision that follows

A month-grid calendar is already in this repo:
`src/getmoredone/widgets/date_picker.py`. `DatePickerButton` draws an entry plus
a 📅 button, and `open_calendar` builds a `CTkToplevel` with month navigation
(`‹` `›`), stdlib-backed weekday headers that honour `first_day_of_week`, day
buttons styled for selected/today/other, and `Today` + `Cancel`. It is on three
surfaces (`plan.py:597`, `vps_editors.py:1265,1274`) and covered by
`tests/test_date_picker.py` (340 lines).

**Decision D1 — extract the popup, do not write a second one.** The grid and its
navigation are tangled into `DatePickerButton`, which owns the entry the dates
are read from and written to. Rather than copy ~130 lines into
`inline_editors.py` (a second way to do the same thing, which this repo's rules
forbid without asking), the popup becomes its own class in the same module:

```python
class MonthCalendarPopup(ctk.CTkToplevel):
    def __init__(self, parent, initial_date=None, on_pick=None, settings=None)
```

`on_pick` receives a `YYYY-MM-DD` string. `DatePickerButton` keeps every public
name it has now — `open_calendar`, `close_calendar`, `visible_month`,
`header_labels`, `show_previous_month`, `show_next_month`, `select_day`,
`select_today`, `calendar_popup` — as thin delegations to the popup it holds, so
`tests/test_date_picker.py` and the three existing surfaces are untouched. No
test is rewritten to make this pass.

**Decision D2 — the icon goes in the top row, beside `Clear`.** It is a new
control, so nothing is removed, renamed or relocated
(`docs/AGENT_UI_REGRESSION_POLICY.md`). Measured fit: the row is
`entry 220 + 8 | Today 70 | -1 55 | Clear 60`, each with `padx=3` either side —
431px inside a frame padded 10 each side, so 451 of the dialog's
`DATE_DIALOG_WIDTH_PX = 640`. A 40px button with the same padding takes it to
497. 143px spare, and the ladder row below is the one that sets the width
(ESD-M1.3), so the dialog does not grow.

**Decision D3 — picking a day fills the entry; it does not save.** The dialog's
contract is that `Save` is what commits and dismissal is a cancel (ESD-F1, and
the NULL-write it was written to stop). A calendar that saved and closed on a
click would be a second, quieter commit path on a dialog whose whole point is
that only one thing commits.

## Acceptance criteria

| ID | Criterion | Test |
|---|---|---|
| **IDC-M1.1** | `MonthCalendarPopup` exists in `widgets/date_picker.py` and calls `on_pick` with the clicked day as `YYYY-MM-DD` | `tests/test_inline_date_calendar.py` |
| **IDC-M1.2** | `‹` and `›` step the visible month across a year boundary in both directions and change no date | `test_inline_date_calendar.py` |
| **IDC-M1.3** | the popup's weekday headers honour `first_day_of_week`, including a corrupt settings value | `test_inline_date_calendar.py` |
| **IDC-M1.4** | the popup opens on the month of the date it is given, and on today's month when given none or an unparseable string | `test_inline_date_calendar.py` |
| **IDC-M2.1** | `DatePickerButton`'s public interface is unchanged after the extraction — the exact name list, asserted by count, not a floor | `test_date_picker.py` (existing) + `test_inline_date_calendar.py` |
| **IDC-M2.2** | the three existing `DatePickerButton` surfaces still pick a date end to end | `test_date_picker.py` (existing, unmodified) |
| **IDC-M3.1** | `InlineDateDialog` builds a 📅 button, and the four controls it had are all still there | `test_inline_date_calendar.py` |
| **IDC-M3.2** | clicking a day in the dialog's calendar writes that date into the entry **and** the `StringVar`, and leaves `result` at the cancel sentinel | `test_inline_date_calendar.py` |
| **IDC-M3.3** | the calendar's date survives `Save` — the dialog returns the picked day | `test_inline_date_calendar.py` |
| **IDC-M3.4** | dismissing the calendar leaves the date as it was, and the dialog still reports a cancel if then dismissed (ESD-F1 is not weakened) | `test_inline_date_calendar.py` |
| **IDC-M3.5** | the dialog has its grab back after the calendar closes | `test_inline_date_calendar.py` |
| **IDC-M3.6** | the top row still fits inside `DATE_DIALOG_WIDTH_PX` with the icon added, measured not assumed | `test_inline_date_calendar.py` |
| **IDC-M4.1** | the user guide and this spec describe the icon | this file + `docs/USER_GUIDE.md` |
| **IDC-H1** | the icon opens the calendar on all seven call sites and a picked date saves | manual walk below |

Seven call sites get it from one change: `today.py:788,822`,
`upcoming.py:582,616`, `all_items.py:501,535`, `item_editor.py:1179`.

## Risks, named because each is a real failure mode here

1. **Nested grabs.** `InlineDateDialog` calls `grab_set()`. A child `Toplevel`
   that also grabs releases the grab entirely when it is destroyed, leaving the
   dialog non-modal behind its parent screen. Mitigation: the popup restores the
   parent's grab on close; IDC-M3.5 asserts it.
2. **`transient` to the wrong window.** `DatePickerButton.open_calendar` passes
   `self.winfo_toplevel()`. Opened from inside the dialog that is the right
   answer, but it must be the dialog and not the app root, or the calendar can
   draw behind it.
3. **Two sources of truth for the text.** The dialog keeps `date_var` and the
   `CTkEntry` in step by hand (`_set_entry_value`). The callback must go through
   that method, not `entry.insert`. IDC-M3.2 asserts both.
4. **The extraction is the risk, not the icon.** `DatePickerButton` is live on
   three screens. The public-interface test (IDC-M2.1) and the existing suite
   are what make the move safe; if either needs editing to pass, the extraction
   is wrong, not the test.

## Adjacent issues found, not fixed

- `DatePickerButton.open_calendar` positions the popup at the button's
  `rootx/rooty` with no screen-bounds check, so a picker near the bottom of the
  display opens partly off-screen. Pre-existing on three surfaces; it travels
  into `MonthCalendarPopup` unchanged rather than being fixed inside this batch.
- The popup has no keyboard navigation and no `Escape` binding; `Cancel` and the
  title-bar button are the only ways out. Pre-existing.
- `InlineDateDialog._parse_date` accepts `%m/%d/%Y` and `%m/%d` but the entry's
  placeholder says nothing about them. Unrelated to this change.

## Build order

1. `MonthCalendarPopup` extracted; `DatePickerButton` delegating. Run
   `tests/test_date_picker.py` **unmodified** — it must stay green before
   anything else happens.
2. The new tests, written against today's code first so the ones that should be
   red are red for a measured reason.
3. The 📅 button and its callback in `InlineDateDialog`.
4. Mutation-check each new test (delete or invert the line it names, verbatim).
5. Records: this spec's status, `docs/spec_coverage.md`, `CHANGELOG.md`,
   `docs/USER_GUIDE.md`. Commits: src, then tests, then docs.

Effort tier: **full** — `src/`, a live widget on three screens, a dialog on
seven call sites. One cold pass, at most two warm.

## Status, 2026-12-07

**Built.** Every code-testable criterion is `done`. `IDC-H1` is not
code-testable — `conftest` withdraws every window and silences `grab_set` for
the whole run, so modality and on-screen placement cannot be measured here —
and waits on the manual walk below. The criteria and the tests that prove each
are in `docs/spec_coverage.md`.

The build order held: `MonthCalendarPopup` came out of `DatePickerButton`
first, and `tests/test_date_picker.py` passed **unmodified** (30 tests) before
anything else was written. That suite is the extraction's real guard, because
it was written against the month grid while the grid still lived in the button.
Then the new tests, six of which were red for a measured reason — `AttributeError:
'InlineDateDialog' object has no attribute 'open_calendar'` and the same for
`entry_row` — and only then the button that makes them green.

Verification: `test_inline_date_calendar.py`, `test_date_picker.py`,
`test_inline_date_offsets.py`, `test_editor_start_date_modal.py`,
`test_plan_screen.py`, `test_plan_screen_week.py`, `test_plan_week.py`,
`test_today_screen.py`, `test_upcoming_items.py`, `test_ui_presence.py`,
`test_item_editor.py`, `test_item_editor_layout.py`,
`test_vision_planning_regressions.py` and the five repo guards.

**650 passed, 18 skipped** across those eighteen files, re-run after the cold
pass's fixes. All eighteen skips are accounted for by name, from a `-rs` run:
seventeen are the mapped-window geometry tests in `test_plan_screen.py`, which
this machine must not run because they take the keyboard, and the eighteenth is
the CI-only display check at `test_ci_contract.py:379`. Nothing in this batch
is skipped.

**Mutations: 20, and 17 red.** The popup: no `on_pick` call, a pick that leaves
the window open, next-month ignoring December, previous-month ignoring January,
headers ignoring `first_day_of_week`, always opening on today, `coerce_date`
dropping `date` objects, the grab never handed back, a dead opener grabbed
anyway, the opener never told, no re-entry guard on `destroy`, the button no
longer delegating. The modal: no calendar button, a second calendar opened on
top of the first, a pick that does not reach the field, the button packed into
the wrong row, `entry_row` pointing at an empty frame.

**Three came back green, and they are recorded rather than buried.**

- **N17 was a real weakness and is fixed.** `IDC-M3.6` measured
  `dialog.entry_row.winfo_reqwidth()`, so pointing `entry_row` at an empty
  frame while the real row stayed a local variable passed: the test measured
  whatever the attribute named. It now asserts that the entry and the calendar
  button are children of that row and that the row holds exactly the four
  expected buttons, and both the empty-frame mutation and a "button packed in
  the wrong row" mutation are red.
- **N6 guards nothing, and the docstring now says so.** Dropping
  `normalize_first_day_of_week` from `MonthCalendarPopup._first_day_of_week`
  leaves every test green, because both consumers of the value —
  `weekday_headers` and `month_grid` — normalise again on the way in. The
  corrupt-settings fallback that `IDC-M1.3` asserts lives in those two, and
  `test_date_picker.py::test_rm2b2_month_grid_tolerates_a_bad_first_day_setting`
  asserts it where it lives. The call is kept as the method's return type and
  is not claimed to be load-bearing.
- **N18 is a redundant read, and the test says so.** `IDC-M3.2` reads both the
  Entry and the `StringVar`, but the Entry is built with
  `textvariable=self.date_var`, so Tk holds them as one value and dropping
  `date_var.set` from `_set_entry_value` leaves the test green. The assertion
  documents the invariant `_set_entry_value` exists to keep; it is not a second
  check, and the docstring no longer implies it could catch a divergence.

## The cold pass, 2026-12-07

One cold pass over the diff, read-only, briefed with the spec's four risks and
three adjacent issues so a restatement of those would not count. **Fifteen
findings. Six medium, and every one of them verified here before being acted
on** — four by mutation, two by measurement.

- **F1 (medium, fixed).** The modal seeded the calendar with the field's raw
  text. The field accepts `03/04/2027` and `03/04` as well as ISO —
  `_parse_date` resolves them and `Save` writes the result — but `coerce_date`
  reads ISO only, so typing `03/04/2027` and clicking 📅 opened the calendar on
  *this* month with nothing highlighted, while `Save` still committed March
  2027. Two controls in one dialog disagreeing about what the field said. The
  seeding now goes through the dialog's own parser.
- **F2 (medium, already fixed).** `docs/spec_coverage.md` marked IDC-M4.1
  `done`, citing this spec's Status section, while the spec still read "written,
  not approved. No code." True when the pass read it; the section had been
  written by the time the pass reported. Exactly the P6 shape, and the reason
  the coverage row is written last.
- **F3 (medium, fixed).** Two comments justified keeping `calendar_popup` and
  the six delegations by saying three screens call them. Measured across
  `src/`: the screens holding a picker call `set_date`, `get_date` and `grid`,
  and nothing else — no screen touches any of the ten, `open_calendar`
  included. Keeping them is still right, for the reason the spec's risk 4
  gives; the stated reason was false, and a false comment makes the next person
  preserve the wrong thing. Third such claim caught in this session, which is
  why the pass was told to weight it.
- **F4 (medium, fixed).** Dropping `on_close` from the modal's popup left every
  test green. The picker's half was asserted and the modal's was not, because
  the only reopen test never closes the first window — and `winfo_exists()` on
  a destroyed widget answers 0 rather than raising, so the stale reference
  self-heals on the next click and hides itself. **Confirmed green under
  mutation before the test was written.**
- **F5 (medium, fixed).** The modal's seeding was guarded only by today's date:
  the test that covered it opens on May 2026 and navigates forward, so dropping
  the seeding yields today's month — a different answer in December and the
  same answer in May. A test that passes eleven months of the year is not a
  test of this. Now pinned by a month comparison that does not involve today.
- **F6 (medium, fixed, two halves).** The highlighted day was asserted by
  nothing — replacing its condition with `False` left all 58 tests green —
  while both `CHANGELOG.md` and `docs/USER_GUIDE.md` tell the user the chosen
  day is highlighted. **Confirmed green under mutation.** And it was the one
  place the extraction changed behaviour rather than relocating it: the old
  grid recomputed the chosen day from the entry on *every* render, so a date
  written to the field with the calendar open moved the highlight, and
  snapshotting it once in `__init__` quietly ended that. A `selected_provider`
  callable restores it; two tests now pin both halves.

Four more were taken even though they fall below the fix threshold, because
each is one line and three of them are the batch's own prose claiming more than
the code does:

- **F7.** `_closing` was set before `on_close()`, the one statement in
  `destroy`'s block outside a `try`. A raise there skipped the grab hand-back
  *and* the retry a second `destroy` would have been — leaving the opener
  non-modal for good, which is the failure IDC-M3.5 exists to prevent. Wrapped
  and logged.
- **F8.** The class docstring stated the hand-back as a property of the window.
  It is a property of `destroy`: a raise after `grab_set` and before the caller
  holds a reference leaves an orphan with the grab. Docstring corrected, and
  the orphan filed as `IDC-A2`.
- **F9.** The spec's risk 2 — `transient` to the wrong window — had no
  criterion and no test, and deleting the line failed nothing. **Confirmed
  green under mutation.** `wm_transient` resolves on a withdrawn window, so it
  is assertable without putting anything on screen; now asserted.
- **F11, F12.** A test docstring named a failure mode the code would not have
  (two calendars would not lose the grab — the first is still alive to take it
  back), and an assertion in another could not fail. Reworded and removed.
- **F15.** The popup positioned itself against `parent`, which on the modal is
  a 640x175 window: the calendar opened at the window's left edge and a
  window-height below it, nowhere near the button clicked. On the picker
  surfaces `parent` is a ~30px frame, so this only showed on the new surface.
  An `anchor_widget` fixes it and a geometry test pins it.

**Dropped, as below-medium findings are:** F10 was a wording fix to the
coverage row, taken because it was a false claim of mine (modality *is*
asserted, at call level; only placement is not). F13 (`AppSettings.load()` per
calendar open, where the picker used to load once per widget) and F14 (an
`Optional` annotation on a method that cannot return `None`) — F14 corrected in
place, F13 filed as `IDC-A1`.

**What the pass could not cover,** in its own words: it ran nothing, so its
red/green claims were read and not measured — which is why the four that
mattered were mutated here before any of them was believed. It did not read
`plan.py::refresh`, the VSP week-editor dialog's own modality, or
`InlinePriorityDialog`.

A second pass is not taken: the rule is a further pass only after a
high-severity finding, and the highest here was medium.

### What the cold pass's own fixes then needed

Every in-loop fix is in scope for the next pass, and here that was the
mutation gate rather than a second reviewer. Eleven mutations over the fixes
found **three more gaps in the fixes themselves**, each the same shape as F4 —
a fix asserted on the class and not on the caller that needs it:

- **The modal's `selected_provider` was unguarded.** The provider was asserted
  on a popup built directly in a test, so dropping it from `open_calendar` left
  everything green. Now asserted through the modal: the field is rewritten with
  the calendar open and the highlight has to move.
- **The F15 geometry test could not fail.** It compared `popup.winfo_x()` with
  the button's `winfo_rootx()`, and on a withdrawn window neither side reports
  the position Tk was asked for — so both mutations that broke the anchoring
  outright, one on each side of the call, stayed green. Position is not
  assertable here at all; which control the popup measured itself against is,
  so the popup records it and the test asserts that. Placement stays IDC-H1.
- **The F7 fix had no test.** Nothing asserted that a raising `on_close` still
  hands the grab back. One now does, with a callback that raises.

One mutation in that round was invalid and is not counted: replacing the new
`try:` with `if True:` left a dangling `except` and a `SyntaxError`, which is a
broken mutation reporting red for the wrong reason. Redone properly, and red.

**Mutation total across the batch: 39, after three rounds of closing what the
previous round found.** Six stayed green. Four were real gaps and are closed
(N17, P4, P5/P10). Two guard nothing and are recorded as such rather than
dressed up (N6, N18). Three of the cold pass's findings were *predicted* green
and confirmed green before a line was written for them (F4, F6a, F9).

**Test-to-code ratio: 761 test lines against 337 added source lines, 2.26x.**
Over the 2x ceiling on the stricter reading of it, 1.86x if the 72 removed
lines count as changed too (`git diff --numstat`: 64/1 and 273/71). Recorded rather than met: every test in the file came
from a mutation that was green without it, so trimming to reach a number would
remove a guard that is doing work.

## Manual walk (after approval and implementation)

Quit the app and relaunch from source — no hot reload. **The installed
`/Applications/daVIPA.app` is from 2026-12-03 and predates this and the four
batches before it**, so a rebuild is what puts any of it in front of you.

1. Today → click an item's Start Date → the modal shows a 📅 beside `Clear`.
2. Click it → a month calendar opens over the modal. `‹` `›` back to a month in
   another year. Click a day → the calendar closes, the date appears in the
   entry, nothing is saved yet.
3. `Save` → the list shows the picked date.
4. Reopen the modal, open the calendar, dismiss it with its title-bar close
   button, then dismiss the modal the same way → the item's date is unchanged.
5. Repeat step 1 on a Due Date and in the Item Editor's own Start Date button.
