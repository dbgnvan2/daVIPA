# Spec and plan: the Item Editor opens the Edit Start Date modal (ESD)

Date: 2026-12-05. Status: **plan, awaiting approval. No code written.**

## What was asked

> Use the SAME Edit Start Date modal while editing an Action Item (edit screen)
> that is used on the Action Item listing when you click on start Date. The
> modal is named "edit start date". Add 21, 30, 60 and 90 to the list (days).

## What is there now

The modal is `InlineDateDialog`
(`src/getmoredone/screens/inline_editors.py:20`). Today, Upcoming and All Items
each build it as `InlineDateDialog(self, "Edit Start Date", item.start_date)`
from a `<Button-1>` binding on the row's Start Date label
(`today.py:608`, `upcoming.py:433`, `all_items.py:379`). It holds an entry, a
`Today` / `-1` / `Clear` row, the "From today:" ladder from
`TODAY_OFFSET_BUTTONS = [1, 2, 3, 4, 5, 6, 7, 10, 14]`, and Save / Cancel. Each
ladder button calls `set_today(N)`, which is weekend-aware via
`increment_date`.

The Item Editor's Dates tab does not use it. Its Start row
(`item_editor.py:531-537`) is a typable `CTkEntry` plus `-`, `+` and `T`
buttons, with `<FocusOut>` bound to `validate_and_adjust_due_date`.

## Decisions taken (user, 2026-12-05)

- **Opening gesture: a new 📅 button after `T`.** The listing opens the modal by
  clicking the Start Date *label*; the editor's Start field is a typable entry,
  so the same binding would cost typing in place. The entry, `-`, `+` and `T`
  all stay exactly as they are (`docs/AGENT_UI_REGRESSION_POLICY.md`).
- **The ladder is shared, so all four offsets land everywhere.** Start and Due,
  on Today, Upcoming and All Items, and now the editor. No per-dialog ladder
  argument.

## Acceptance criteria

Every criterion names the automated test that verifies it. Test files:
`tests/test_inline_date_offsets.py` (exists, extended) and
`tests/test_editor_start_date_modal.py` (new).

### ESD-M1 — the shared ladder gains 21, 30, 60 and 90

| ID | Criterion | Verified by |
|---|---|---|
| ESD-M1.1 | `TODAY_OFFSET_BUTTONS == [1, 2, 3, 4, 5, 6, 7, 10, 14, 21, 30, 60, 90]` | `test_inline_date_offsets.py::test_esdm11_the_ladder_is_the_thirteen_requested_offsets` (replaces `test_offset_ladder_constant`) |
| ESD-M1.2 | The dialog draws a `+N` button for every entry in the ladder, and `set_today(N)` for each of 21, 30, 60 and 90 equals `increment_date(today, N, ...)` — weekend-aware, like the existing rungs | `::test_esdm12_every_rung_sets_a_weekend_aware_date` |
| ESD-M1.3 | The dialog is wide enough for thirteen rungs: the offsets row's `winfo_reqwidth()` is no greater than the dialog's declared width | `::test_esdm13_the_ladder_fits_inside_the_dialog` |

ESD-M1.3 is the one criterion with a code consequence that is not yet decided:
the dialog is declared `600x175`. Thirteen rungs at width 34 plus padding and
the "From today:" label measure close to that. If the assertion fails the
geometry goes to `640x175` — a widening, which changes no control.

### ESD-M2 — the editor opens that same modal for Start

| ID | Criterion | Verified by |
|---|---|---|
| ESD-M2.1 | The Start row holds a new 📅 button, **and** still holds the entry and the `-`, `+`, `T` buttons it holds now | `test_editor_start_date_modal.py::test_esdm21_the_start_row_gains_a_button_and_loses_none` |
| ESD-M2.2 | Pressing it builds an `InlineDateDialog` titled exactly `Edit Start Date`, seeded with the entry's current text | `::test_esdm22_the_button_opens_the_named_modal_seeded_from_the_field` |
| ESD-M2.3 | Saving a date writes it into `start_date_entry`, and writes nothing to the database — the editor's own Save is still the only writer, so the editor's Cancel discards it | `::test_esdm23_a_saved_date_reaches_the_field_and_not_the_database` |
| ESD-M2.4 | Cancelling (`result == "__cancel__"`) leaves the entry byte-for-byte as it was | `::test_esdm24_cancel_changes_nothing` |
| ESD-M2.5 | Clearing (`result is None`) empties the entry | `::test_esdm25_clear_empties_the_field` |
| ESD-M2.6 | After a date reaches the field, the editor's due-date rule runs — the same `validate_and_adjust_due_date` that `<FocusOut>` and `set_date` already call, so a blank or earlier Due is pulled up to the new Start | `::test_esdm26_the_due_date_rule_runs_after_the_modal` |

### ESD-M3 — the record

| ID | Criterion | Verified by |
|---|---|---|
| ESD-M3.1 | `docs/USER_GUIDE.md` says the editor's Start field has the 📅 button and what it opens, and the ladder's offsets are stated wherever it lists them | `tools/agents/check_docs_sync.py` (PASS), read in review |
| ESD-M3.2 | `CHANGELOG.md` `[Unreleased]` carries both halves | read in review |

### Not code-testable

- **ESD-H1 — the modal reads right on screen from the editor**: that it opens
  centred over the editor rather than behind it, that thirteen rungs do not
  crowd, that the 📅 glyph renders on this machine's font. A withdrawn window
  cannot answer any of these. **Human review**: the manual walk below, by the
  user, after a restart. No automated test is proposed, and none will be
  claimed.

## Implementation order

1. **ESD-M1** — `inline_editors.py`: the constant, and the geometry only if
   ESD-M1.3 fails. Then `tests/test_inline_date_offsets.py`: rewrite the
   ladder-constant test, add the two new ones, and correct the file's docstring,
   which still says "+1..+14" and cites "Enhancement 2 / AC6".
2. **ESD-M2** — `item_editor.py`: import `InlineDateDialog`, add the button and
   a `open_start_date_dialog` method, then `tests/test_editor_start_date_modal.py`.
   Depends on nothing in step 1; ordered second so the ladder the editor shows
   is already the final one.
3. **ESD-M3** — docs, last, per the one-batch-at-a-time rule about shared doc
   regions.

Commits: src, then tests, then docs, separately — `AGENTS.md`.

## ESD-F1 — found by the cold sweep, fixed in this batch

**Dismissing the modal cleared the date.** `InlineDateDialog.__init__` set
`self.result = None` and registered no `WM_DELETE_WINDOW` protocol of its own.
The close button was not unhandled, though: `tkinter.Toplevel.__init__`
registers that protocol against the widget's own `destroy`
(`tkinter/__init__.py:2701`; measured, the query returns `<id>destroy`, on a
plain `Toplevel` and on a `CTkToplevel` alike — CustomTkinter adds nothing,
only `CTkInputDialog` does). So the window went down without passing through
`cancel`, and the default stood. Every consumer reads `None` as Clear.
So closing the dialog with the title-bar close button cleared the Start Date:
on a list screen `reschedule_item(item_id, None, ...)` wrote NULL to the row
*and* filed a `reschedule_history` entry attributing the clear to the user,
with no undo. The editor's new path emptied the field, which the editor's Save
would then persist.

The fix is two lines in the dialog, so all four surfaces get it:
`self.result = "__cancel__"` as the default — a dialog nobody answered must
not be read as an answer — and `self.protocol("WM_DELETE_WINDOW", self.cancel)`.
`project_boards.py` already registered that protocol on its three dialogs;
`inline_editors.py` did it on neither of its own, which is P5 in its usual
shape: the pattern applied to some instances and not to the class.

| ID | Criterion | Verified by |
|---|---|---|
| ESD-F1.1 | An unanswered dialog reports `"__cancel__"`, not `None` | `test_inline_date_offsets.py::test_esdf1_dismissing_the_dialog_is_a_cancel_not_a_clear` |
| ESD-F1.2 | The `WM_DELETE_WINDOW` handler is the dialog's own `cancel` | `::test_esdf1_the_window_close_button_runs_cancel` |
| ESD-F1.3 | Real Clear still reports `None`, and Save still reports the date | `::test_esdf1_clear_then_save_still_clears`, `::test_esdf1_saving_a_date_still_reports_it` |

ESD-F1.2's first form asserted that `protocol("WM_DELETE_WINDOW")` was truthy.
It is truthy without the fix, so the assertion was vacuous and the mutation
that dropped the line stayed green. It asserts the handler runs `cancel` now,
which is the thing the line actually buys.

## ESD-A1 — the same hole in the priority popup, fixed on the user's go-ahead

Not part of this batch's approved scope. Filed by the first cold sweep,
confirmed by the second, and then fixed because the user said to.

`InlinePriorityDialog` is two classes below `InlineDateDialog` in the same
file and had the identical pair of defects: `self.result = None` as the
constructor default, and no `WM_DELETE_WINDOW` protocol of its own, so
`tkinter.Toplevel.__init__`'s binding of the widget's `destroy` took the
window down without passing through `cancel`.

The consequence differs from ESD-F1's, and is worse. All three consumers —
`today.py::edit_priority_inline`, `upcoming.py` and `all_items.py` — guard on
`== "__cancel__"` and then subscript `result` four times. So a dismissal did
not quietly write a wrong value; it reached `None["importance"]` and raised
`TypeError` inside a Tk callback. Tk prints that to stderr and continues, so
what the user saw was a row that did not change, with nothing to say why.

The fix is the same two lines, in `InlinePriorityDialog.__init__`.

| ID | Criterion | Verified by |
|---|---|---|
| ESD-A1.1 | An unanswered priority dialog reports `"__cancel__"`, not `None` | `tests/test_inline_priority_dismissal.py::test_esda1_an_unanswered_dialog_reports_the_sentinel` |
| ESD-A1.2 | The `WM_DELETE_WINDOW` handler is the dialog's own `cancel` | `::test_esda1_the_window_close_button_runs_cancel` |
| ESD-A1.3 | The close path, walked end to end with `cancel` unpatched, leaves the sentinel and takes the window down | `::test_esda1_the_close_button_leaves_the_sentinel_behind_it` |
| ESD-A1.4 | Save still reports the four factors as a mapping, so the consumers can still subscript past the guard | `::test_esda1_saving_still_reports_the_four_factors` |
| ESD-A1.5 | A dismissal leaves the row alone instead of raising — the real consumer, fed the real default | `::test_esda1_a_dismissed_dialog_leaves_the_row_alone` |

ESD-A1.3 exists because of what the second cold pass found in ESD-F1: the
default test and the wiring test between them never run `cancel`'s body, so
mutating its assignment survived both. ESD-A1.5 exists because neither a
dialog test nor a consumer test alone catches this bug — it reads the default
off a real dialog and feeds that to the real `edit_priority_inline`, so
reverting the default reddens it as the same `TypeError` the user met.

Mutations, each reddening only the test that names it: the default back to
`None` (two red, ESD-A1.1 and ESD-A1.5), the protocol line dropped
(ESD-A1.2), `cancel`'s assignment changed (ESD-A1.3), and `save`'s factor
mapping altered (ESD-A1.4).

## Adjacent issues found, not fixed

1. **The editor's `T` is not weekend-aware and its `+` is.**
   `item_editor.set_date` (`item_editor.py:1149`) uses
   `date.today() + timedelta(days=offset)`; `item_editor.adjust_date` and
   `InlineDateDialog.set_today` both use `increment_date`. So `T` and `+`
   already disagree about weekends in the editor, before this change. This
   change adds a third control to that row whose offsets *are* weekend-aware,
   which makes the existing disagreement easier to notice. Out of scope: left
   for `BACKLOG.md`.
2. **Due Date gets no 📅 button.** Only Start was asked for. The same
   `InlineDateDialog` already serves `Edit Due Date` on the three list screens,
   so the editor's Due row is now the odd one out. Out of scope.
3. **The listing opens the modal from a label click; the editor from a button.**
   Two gestures for one modal, decided above on purpose. Recorded so it is not
   read later as an oversight.
4. **`InlinePriorityDialog` had the hole `InlineDateDialog` just lost** —
   was `BACKLOG.md` `ESD-A1`, **now fixed**, see the ESD-A1 section below. It
   was left out of the batch because it is sideways of it, and taken up on the
   user's explicit go-ahead once the second cold pass confirmed it.
5. **The editor's Save does not move a Weekly Tactic's week range; a list
   row's Start edit does** — `BACKLOG.md` `ESD-A2`. Pre-existing for typing and
   for `-`/`+`/`T`; this batch's button makes the two gestures look like one.
   Read, not tested. Medium.

## Effort tier

**Full** (`~/.claude/standards/effort-budget.md`): `src/` and a data path —
`start_date` feeds the due-date rule and the Weekly Tactic date normalisation.
Tests for the change, plus one cold `learning-qa` pass over the diff.

## Manual walk (after approval and implementation)

Quit the running app and relaunch from source — no hot reload.

1. Today → click any row's Start Date. The ladder should now read
   `+1 +2 +3 +4 +5 +6 +7 +10 +14 +21 +30 +60 +90`. Click `+90`, Save, confirm
   the row's Start Date moved about three months out.
2. Open that item's editor → Dates tab → the 📅 button beside `T`. The modal
   should open titled "Edit Start Date", seeded with the field's date.
3. Pick `+30`, Save. The field takes the date; Due is pulled up if it was
   blank or earlier.
4. **Cancel the editor.** Reopen it — the Start Date must be the old one. The
   modal writes to the field, not the database.
5. Repeat, this time pressing the editor's Save. Reopen — the new date sticks.
