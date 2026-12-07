# Spec — a calendar on the Edit Start Date modal (IDC, 2026-12-07)

**Status: written, not approved. No code.**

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

## Manual walk (after approval and implementation)

Quit the app and relaunch from source — no hot reload.

1. Today → click an item's Start Date → the modal shows a 📅 beside `Clear`.
2. Click it → a month calendar opens over the modal. `‹` `›` back to a month in
   another year. Click a day → the calendar closes, the date appears in the
   entry, nothing is saved yet.
3. `Save` → the list shows the picked date.
4. Reopen the modal, open the calendar, dismiss it with its title-bar close
   button, then dismiss the modal the same way → the item's date is unchanged.
5. Repeat step 1 on a Due Date and in the Item Editor's own Start Date button.
