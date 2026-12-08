# SPF — a status filter on the Set Parent picker

Date: 2026-12-07
Status: **built. See sections 10–12.**

## 1. The request

> When picking a Parent record allow the use to filter by status with the
> default to OPEN

One surface: `SetParentDialog` in
`src/getmoredone/screens/item_editor_dialogs.py`, opened from
`item_editor.py:1983` and nowhere else. There is no second parent picker.

## 2. What the dialog does today

`refresh` calls `self.db_manager.get_all_items(sort_by="priority_score",
sort_desc=True)`. That call passes no `status_filter`, and `get_all_items`
only adds `AND status = ?` when one is given — so **the picker currently
lists completed and canceled items as candidate parents**, with no way to
exclude them. The comment at `item_editor_dialogs.py:418` calls
`get_all_items` "the whole open list"; it is not, and that line is corrected
in this batch because it is the line being changed.

So the request is also a narrowing of today's behaviour, not only a new
control. That is called out as its own criterion (SPF-M5) rather than left
implicit in "the default is OPEN".

Controls the dialog has now, all of which are contract
(`~/.claude/standards/ui-regression.md`): the search box, the five column
headers, the `[No Parent]` row with its **Clear Parent** button, a **Select**
button per row, and **Cancel**.

## 3. Decisions

**D1 — one combo box, not three checkboxes.** Two idioms exist in the repo.
`all_items.py:142` and `hierarchical.py:132` each use a `CTkComboBox` with a
`StringVar` defaulting to `"open"`; `project_boards.py:872` uses one
`BooleanVar` checkbox per status, defaulting to `Status.DEFAULT_VISIBLE`.
The combo box is taken here: the request names a single default, this dialog
is a list like those two screens, and the checkbox trio exists because that
panel shows several statuses at once. No third idiom is invented.

**D2 — the values are read from the model, not typed out.** `Status.ALL`
plus an `"all"` sentinel, and `Status.DEFAULT_VISIBLE` for the default. The
two screens that type the list by hand have already drifted apart — All Items
offers `canceled` and Hierarchical does not — and a third hand-written copy
is how that happens. Filed as an adjacent issue (A1), not fixed here.

**D3 — the filter narrows in Python, beside the search filter.** Not by
passing `status_filter=` to `get_all_items`. `get_all_items` reads the whole
table either way, the search already filters in Python after the descendant
exclusion, and keeping both filters at one site is what makes the empty
states below decidable.

**D4 — an unrecognised choice widens rather than narrows.** The predicate
treats any value that is not in `Status.ALL` as "no status filtering". The
only such value the UI can produce is the `"all"` sentinel; a corrupt one
then shows more rows than asked, which the user can see and correct, instead
of showing none, which is indistinguishable from an empty database. Same
reasoning as `coerce_date` and `normalize_first_day_of_week` in the date
picker.

**D5 — three empty states, in a stated order.** There are two today. With a
second filter there are three distinct reasons for an empty list, and naming
the wrong one sends the user to the wrong control:

| Condition | Message |
|---|---|
| nothing survives the descendant exclusion | `No available parent items found` (unchanged) |
| items exist, none has the chosen status | `No <choice> items to pick from` |
| items have the status, none matches the search | `No items match '<text>'` (unchanged) |

When both filters exclude everything, the **status** message wins. The status
default is the one the user did not type and may not have noticed; the search
text is in front of them.

**D6 — the combo takes the house style.** `**combo_box_style()`, already
imported into `item_editor_dialogs.py` for the dialogs above, so the control
carries no colour of its own (AGENTS.md's *Refactor policy*). `Status` is
added to the module's `..models` import; nothing else new is imported.

## 4. Acceptance criteria

| ID | Criterion | Verified by |
|---|---|---|
| SPF-M1 | The dialog has a Status control on its header row, and it opens showing `open`. | `test_spfm1_the_dialog_opens_filtered_to_open` |
| SPF-M2 | The control offers exactly `Status.ALL` + `"all"`, in that order, and the default is `Status.DEFAULT_VISIBLE`'s only member — asserted to have exactly one, so growing that tuple fails loudly. | `test_spfm2_the_choices_come_from_the_model` |
| SPF-M3 | `matches_parent_status(item, choice)` is pure: a member of `Status.ALL` matches that status exactly, anything else matches every status (D4). | `test_spfm3_the_status_rule_is_exact_or_everything` (parametrized) |
| SPF-M4 | Changing the control re-renders the list: a completed candidate hidden at the default appears when the choice becomes `completed`, and again under `all`. | `test_spfm4_changing_the_choice_redraws_the_list` |
| SPF-M5 | At the default, a completed and a canceled candidate are both absent — the narrowing of today's behaviour. | `test_spfm5_the_default_hides_completed_and_canceled` |
| SPF-M6 | The status filter and the search box compose; neither is applied to the `[No Parent]` row. | `test_spfm6_status_and_search_compose` |
| SPF-M7 | The three empty states of D5, each with its own message, and the stated precedence when both filters exclude everything. | `test_spfm7_each_empty_list_says_why` (parametrized over the three) |
| SPF-M8 | Every control listed in section 2 is still present and still wired: search box, five headers, `[No Parent]` + Clear Parent, Select per row, Cancel. | `test_spfm8_every_existing_control_survives` |
| SPF-D7 | One dropdown selection redraws the list once, driving the widget's own callback rather than the variable. | `test_spfd7_one_dropdown_selection_redraws_the_list_once` |
| SPF-D8 | The Status combo is `readonly`, so no value outside the vocabulary can be typed into it. | `test_spfd8_the_status_box_cannot_be_typed_into` |
| SPF-D9 | The title is the last child packed into the header, so it is what a narrow row starves. | `test_spfd9_the_title_is_packed_last_so_it_yields_the_header_row` |
| SPF-H1 | Manual walk, section 8. | **not code-testable** — on-screen fit of four header controls in a 900px dialog (see section 6, R3) |

## 5. What is NOT changing

- No new validation. Choosing `completed` and picking a completed item still
  sets that parent; the filter governs what is listed, not what is legal.
- `matches_parent_search` is untouched.
- `select_parent`, `clear_parent` and `_reopen_parent_editor` are untouched,
  so the TPO-M5 pop-out teardown route is unaffected.
- No schema change, no new config, no new dependency.

## 6. Risks

- **R1 — the default narrows what the user sees today.** Someone who has
  been picking a completed parent must now change the box. This is the
  request, and SPF-M5 makes it visible rather than incidental.
- **R2 — `Status.DEFAULT_VISIBLE` is a tuple and the combo needs one
  value.** Taking `[0]` is a reach if that tuple ever grows. SPF-M2 asserts
  it has exactly one member, so growth breaks the test instead of silently
  picking the first.
- **R3 — header crowding.** The 900px header row would hold a title label,
  `Status:` + a 120px combo, and the 260px search box. Pixel fit is not
  asserted: `winfo_width` is degenerate on the withdrawn windows the suite
  builds (the lesson from IDC-F15), and the title label's width depends on
  the item being edited. SPF-M8 asserts the controls share the header frame;
  fit is SPF-H1's job.
- **R4 — a filtered-out parent stays set.** Nothing here clears an existing
  parent that the current filter would hide. Correct: the filter is about
  picking, and clearing is the `[No Parent]` row's explicit job.

## 7. Adjacent issues found, not fixed

- **A1** — `all_items.py:144` and `hierarchical.py:134` each type the status
  vocabulary out by hand and disagree: Hierarchical offers only
  `open/completed/all`, so a canceled item cannot be listed there at all.
  Both should read `Status.ALL`.
- **A2** — `create_item_row` colours `completed` with
  `status_text_color("success")` and leaves `canceled` as body text, so a
  canceled row is indistinguishable from an open one.
- **A3** — `all_items.py:142` builds its Status combo with no
  `**combo_box_style()`, while the Who combo three lines below it at 161 uses
  it. One of the pair was themed.

## 8. Manual walk (SPF-H1)

1. Open any item in the Item Editor, click **Set Parent**. The header shows
   **Status: open**, and no completed or canceled item is in the list.
2. Change Status to **completed**. The list redraws to completed items only.
3. Change it to **all**. Open, completed and canceled items are all listed.
4. With **all** chosen, type into the search box. Both filters apply.
5. Choose a status that nothing has. The message names the status, not the
   search text.
6. Confirm the title, Status box and search box all fit the header row
   without overlapping, for a long item title.

## 9. Build order

1. `matches_parent_status` and its tests, red first.
2. `status_var` in `__init__`, the combo in `create_ui`, the filter in
   `refresh`; correct the false "whole open list" comment.
3. The empty-state precedence of D5.
4. The SPF-M8 regression test over the preserved controls.
5. Mutation gate, then one cold pass over the diff.

Tests go in `tests/test_set_parent_dialog.py`, the dialog's existing test
file, and are committed separately from the `src/` change. The source change
is expected to be 50–60 lines, so the tests are parametrized to stay inside
the 2× ceiling in `~/.claude/standards/effort-budget.md`; the IDC batch came
in at 2.26× and that is not repeated here.

## 10. Decisions taken during the build

**D7 — one guarded trace, not the combo's `command`.** `status_var` carries a
`trace_add`, the same idiom as the search box in the same constructor. That
needed a guard: `CTkComboBox._dropdown_callback` clears the inner entry and
then inserts the chosen value, and that entry's `textvariable` is `status_var`,
so one selection writes the var **twice** — first `""`, then the choice.
Ungated, the first write rebuilt the candidate list with no status filter at
all, the widest list the dialog can draw, and threw it away.
`_status_changed` returns for any value outside `_status_choices`, so a
selection redraws once. Verified by driving the widget's own callback, not the
variable: `test_spfd7_one_dropdown_selection_redraws_the_list_once`.

**D8 — the combo is `readonly`.** `CTkComboBox`'s state defaults to
`tkinter.NORMAL` and the var is bound as the inner entry's `textvariable`, so a
plain combo can be **typed into**. Typing `compl` put a value in no vocabulary
into the var, which the D4 fallback widens to every status — the box would read
`compl` while the list showed open, completed and canceled together. Readonly
is already the repo's answer for this (`vision_elements.py:66`). This also
bounds D4: with the control readonly, the widening fallback is defence for a
programmatic write, not a path a user can reach.

**D9 — the right-hand controls are packed before the title.** Pack satisfies
earlier-packed children from the cavity first, so the **last** child packed is
what a narrow header starves. With the title packed first, a long Immediate
Step clipped the Status box off the row — the control this change exists to
add. The title is now packed last, so the title is what loses room. Asserted
on pack order, which is real on a withdrawn window, rather than on width,
which is not.

## 11. Status

Built. Every code-testable criterion is `done`; `SPF-H1` waits on the manual
walk in section 8.

- **35 tests** in `tests/test_set_parent_dialog.py` (9 were already there and
  are unchanged in meaning: `_item`'s new `status` parameter defaults to
  `Status.OPEN`). 237 passed, 0 skipped, across the ten test files this change
  can reach.
- **27 valid mutations over three rounds, all 27 red.** Round 1's eleven
  covered the predicate's two branches, the default, the trace, the model-read
  vocabulary, both filter sites and all three empty states. Round 2 re-ran
  those against the fixed source and added three for the fixes in section 10.
  Round 3 closed what round 2 exposed.

  Two mutations were **invalid and prove nothing**, and are counted as such
  rather than as passes. The first came back green: aimed at D9, it inserted a
  `pack_forget` that unpacked the search box instead of moving the title, so
  the title stayed last and the assertion stayed true. Redone properly — the
  title packed `before=self.search_entry`, which is exactly the pre-fix order —
  it is red. Its invalid form did expose a real gap: nothing asserted that a
  header control was *packed* rather than merely parented to the row, since
  `pack_forget` leaves `master` intact. The D9 test now asserts that, and two
  further mutations (the search box never packed, the `Status:` label never
  packed) are red against it.
- **Ratio: 278 added test lines to 107 added source lines, 2.6×** — or 6.3×
  measured against the 44 added lines that are executable rather than comment
  or docstring. Section 9 of this plan said the IDC batch's 2.26× would not be
  repeated, and it was repeated and exceeded. The honest reading: eight of the
  criteria need a real dialog built and torn down, which costs eight lines of
  fixture before a single assertion, and the 2× ceiling in
  `effort-budget.md` does not survive contact with a window-building UI test.
  Recorded rather than worked around; nothing was deleted to make the number
  look better.

## 12. The cold pass, 2026-12-07

A read-only pass over the diff, with no knowledge of how it was written.
Fifteen findings: six medium, one suspected medium, the rest low. Every one
was verified against the source before being acted on.

**Fixed here (all six mediums and the suspected one):**

| Finding | What it was |
|---|---|
| F1 | The combo was typeable, so the filter could read `compl` while showing every status. → D8 |
| F2 | Three places claimed the only non-vocabulary value the combo could produce was the `all` sentinel. F1 disproved it; the claim is gone from the code, this spec and the test. |
| F3 | The code cited `SPF-D7`, which did not exist in this plan. It does now, with D8 and D9. |
| F4 | Every dropdown selection redrew the list twice, the discarded pass being the unfiltered one. → D7 |
| F5 | `docs/USER_GUIDE.md` still said the picker lists "every other item" and that clearing the search box "brings the whole list back". Both were true before this change. Corrected, with the CHANGELOG entry the docs-sync rule wants. |
| F6 | This file still said "plan, awaiting approval. No code written." |
| F8 | Pack order starved the Status box on a long title. → D9 |

**Confirmed as sound, not changed:** the three empty-state branches (every
path walked, and `No all items to pick from` is unreachable because widening
empties `status_items` only when `available_items` is already empty); an
out-of-vocabulary status in the database (hidden under every named choice,
shown under `all` — the safe direction, and reachable only by hand-editing the
file); init order and trace re-entrancy (`StringVar(value=…)` writes the Tcl
variable before the trace exists, and `-textvariable` reads into the entry
rather than writing the var, so `refresh` cannot fire before `scroll_frame`
exists — the SPD-M1 shape); and every control listed in section 2.

**Low findings dropped**, per `effort-budget.md`: `_buttons` duplicating
`_select_buttons`'s traversal, the four parametrized cases that all exercise
the single `return True`, the `len(Status.DEFAULT_VISIBLE) == 1` tripwire that
would pass with the feature deleted, and the file reaching 709 lines. Three
low findings were **not** dropped, because they were false statements rather
than style: a wrong line number and a backwards claim in `BACKLOG.md`, the
comment that said "a fourth hand-typed copy" where there are two, and a
`{...} <= buttons` floor where AGENTS.md asks for an exact count.

**No second pass.** The rule is a further pass only after a high-severity
finding, and the highest here was medium.

**One observation worth recording**: nothing in `src/` ever writes
`Status.CANCELED` to an action item, so the `canceled` choice is one a database
built by this app cannot satisfy today. `all_items.py` already offers it, so
the picker is consistent with the rest of the app rather than newly wrong.
