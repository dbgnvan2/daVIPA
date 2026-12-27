# daVIPA Backlog

Last Updated: 2026-11-09 — trimmed back to what is active, in two passes.
245 items became 73: the closed ones, the review-sweep residue ("below
medium", "cold pass", "deferred") and the items whose subject was deleted with
the prose-reading guards are filed in
`docs/unused-docs/backlog_archive_2026-11-09.md`, with the reason on each. The
running "Last Updated" narrative that used to sit here went with them.

Then 73 became 49, under `standards/effort-budget.md` rule 3: a below-medium
finding about a test or a document is dropped, not filed. The 24 are named in the
commit that removed them, which is their whole record: 18 about tests, 5 about
documents, and one stale code item (a 2026-08-18 entry describing
`screens/reschedule_dialog.py` in the present tense; that file was deleted in
`a8b8d05` and the class it named is in no `src/` file). Then three of the Plan
screen's on-screen reports were confirmed gone on 2026-11-10 and left with that
confirmation, which is how the code items below number 31: 13 a user would see,
15 internal duplication or dead code, 3 in `tools/agents/check_docs_sync.py` —
plus 6 test items of medium severity, and the feature requests, user stories and
notes at the end.

One batch at a time in this checkout (`CLAUDE.md`). What is here is open work:
adjacent issues from recent batches, screen reports, the carried-forward
features, and the long-standing bugs, requests and user stories at the end.

## Follow-up from the project delete batch (PHB-M7, filed 2026-12-26)

- **PHB-A1 (high)** — `vps_manager.py::delete_weekly_action_item` deletes rows
  without their time blocks and outside a transaction. With a block on the
  tactic or an item under it, it raises part-way, the screen says nothing, and
  the next save commits the half-finished delete. `delete_entity_cascade` also
  skips time blocks, but by reading it rolls back.

## Follow-ups from the put-off count batch (POC, filed 2026-12-18)

Spec: `docs/spec_2026-12-18_put_off_count.md`.

- **POC-A1 — a stale full-object save writes an old Start Date back, and now
  also counts it as a put-off.** The Timer window holds its `ActionItem` for
  the whole session and saves it whole (`screens/timer_window.py`, the
  `update_action_item(self.item)` calls), so an item pushed from Today while
  its timer runs is moved back when the session ends, and that move back adds
  one to its put-off count, which nothing removes. The Item Editor has the same
  shape: `build_item_from_form` writes the Start the form showed at open. The
  silent move back is older than POC; the count only makes it visible. Fix:
  the timer's saves change notes and minutes only, so make them column-only
  updates. Medium.
- **POC-A2 — the Item Editor's Save and the bulk edit write no
  `reschedule_history` row**, so that table is an incomplete record of moves.
  POC counts them; the history does not show them. Low-medium.

## Adjacent issues — the calendar sign-in hang (GCH, filed 2026-12-08)

Spec: `docs/spec_2026-12-07_calendar_oauth_hang.md`. Found while bounding every
Google sign-in wait and moving the item dialog's create off the Tk thread. Each
is real, none is the unbounded wait that batch was about, and the batch did not
make any of them worse.

### GCH-A1 — `settings_integrations.py` calls Tk from a worker thread (medium)

`run_email_import_now` and `run_calendar_import_now` call
`label.after(0, ...)` from inside their `work()` bodies
(`settings_integrations.py:245, :254, :340, :344`). `plan.py:1938-1945`
documents why that is unsafe — `after` enters the Tcl interpreter from a second
thread, which wedges a process with no mainloop running and is undefined
behaviour in one that has — and uses a Tk-thread poll instead. Both handlers
should take that shape, as the item dialog now has.

**Priority:** Medium — this is the one to do next.
**Effort:** Medium (two handlers, the established pattern)

### GCH-A2 — `gmail_importer` retries nothing (medium)

`:189`, `:200`, `:267` and `_get_or_create_label_id` call `.execute()` bare, so
one 503 or one wifi blip aborts a whole import (P5/P1). The fix is
`google_calendar._with_retry` lifted into a helper both modules import; the
transport timeout GCH-M1.5 added is what makes a retry terminate.

**Priority:** Medium
**Effort:** Medium

### GCH-A3 — `gmail_importer` reads one page of messages (medium, P2)

`:189` takes `resp["messages"]` and ignores `nextPageToken`, so a trigger label
holding more than one page imports a prefix and reports that count as the whole
job. A silent partial, which is the shape P2 exists for.

**Priority:** Medium
**Effort:** Low

### GCH-A4 — `calendar_importer`'s event list is unretried and uncapped (low)

`:109-117` loops on `nextPageToken` with no page ceiling and no retry. It
inherits the 30s transport timeout from the manager's service and nothing else.

**Priority:** Low
**Effort:** Low

### GCH-A5 — a subprocess on the Tk thread with no timeout (low)

`settings_integrations.py:215` runs `tools/update_launchd_importer.py` with
`check=False` and no `timeout=`, from a Tk callback. The script is local and
fast, so the exposure is small, but it is the same shape as the bug this batch
fixed.

**Priority:** Low
**Effort:** Low

### GCH-A6 — `google_calendar.py` is 1,039 lines (low)

Past the 700-line mark in `~/.claude/standards/file-maintainability.md`. This
batch removed ~35 lines of dead fallback and added a constant, an exception
and a message, so it grew by about 60 net; the sign-in half is the natural
split.

**Priority:** Low
**Effort:** Medium

### GCH-A7 — an event created without an `htmlLink` is orphaned (low)

`create_event_for_item` raises `EventLinkMissing` and writes nothing, which is
the dialog's own behaviour moved intact: the event is on the user's calendar
with no record in the app, and a retry books it twice (P6). The honest fix is to
read the event back by the id the insert already carries (`_new_event_id`), not
to report and forget.

**Priority:** Low
**Effort:** Low

### GCH-A8 — a token refresh is bounded only by a library default (low)

`GoogleCalendarManager._authenticate` and `gmail_importer._load_creds` both
call `creds.refresh(Request())`, which gets `google.auth`'s 120-second
per-call default. Bounded, so not the hang — but 120 seconds is long enough to look like
one, and it is the only Google wait in the app whose ceiling is not this repo's
own.

**Priority:** Low
**Effort:** Low

### GCH-A9 — the Gmail consent is bounded but still unattended (medium)

`gmail_importer._consent` now has a ceiling, but no equivalent of the
calendar's `allow_interactive=False`. `tools/import_gmd_from_gmail.py` →
`import_labeled_emails` → `_load_creds` → `_consent`, so a scheduled run with
an expired, unrefreshable token opens a browser nobody is watching and burns
180 seconds per invocation before raising. The calendar refuses before the
client is built -- `_authenticate`'s `allow_interactive` guard, reached from
`screens/plan.py`'s `GoogleCalendarManager(allow_interactive=False)`; the
importer should too. Found by the pre-push sweep, 2026-12-08. Bounded is better than
the unbounded wait it replaced, so this is work that stopped at the edge of
the approved scope, not a regression.

**Priority:** Medium
**Effort:** Low (one flag, one refusal at the tool entry point)

### GCH-A10 — every worker connection re-runs the migration pass (medium)

`DatabaseManager(db_path=...)` runs `initialize_schema` → `_run_migrations` →
`run_weekly_tactic_migrations`, both once-per-guards being per-`Database`
instance, so a fresh instance runs the whole pass as writes. `sqlite3.connect`
passes no `timeout=`, so the ceiling is SQLite's 5-second default, and the
database is not in WAL. Class behaviour — `calendar_exporter.py:374`,
`calendar_importer.py:135`, `calendar_commitments.py:391` and
`calendar_commitment_edits.py:329` all do the same — but the item dialog's
Create is the first one a user hits repeatedly. Found by the pre-push sweep,
2026-12-08. An explicit `timeout=` on connect, or a worker path that skips
migrations on a database the running app has already migrated.

**Priority:** Medium
**Effort:** Medium (it touches `database.py`, so it is its own batch)

### GCH-A11 — the `google-auth-oauthlib` floor predates `WSGITimeoutError` (low)

`requirements.txt` pins `>=1.2.0`; the class the timeout handler names is
newer, which is why `google_calendar.py`'s `WSGITimeoutError` import falls
back to aliasing it to `AttributeError`.
On such a release a genuine `AttributeError` from inside the flow is reported
as a timed-out consent. It fails closed — no token, no service — so it is a
wrong sentence, not a wrong state, and GCH-M1.6 now proves the arm behaves.
Raising the floor to the release that introduced the class would let the
fallback be deleted. A dependency decision, so it is the user's: not taken in
the GCH batch, where it was noticed.

**Priority:** Low
**Effort:** Low (one pin, one `try`/`except` deleted, one test retired)

### GCH-A12 — `plan.py`'s export poll swallows the failure GCH-M2.7 named (medium)

`_schedule_export_poll` (`plan.py:2028-2033`) wraps its `after()` in
`except Exception: # the widget is gone; nothing to tell`. When the schedule
fails for any other reason the Export button stays disabled with nothing said,
and no code path revives it — which is exactly the defect GCH-M2.7 declared
unacceptable and fixed in the calendar dialog. Same shape, another screen, so
it is filed rather than carried into the GCH batch (rule 8).

**Priority:** Medium
**Effort:** Low (one handler, the pattern already written next door)

## Outstanding — the GCH manual walk (filed 2026-12-08)

The seven steps in `docs/spec_2026-12-07_calendar_oauth_hang.md#5-manual-walk`
are the part no test can cover: a real browser consent, interrupted on purpose,
against a real Google account. The batch's status report does not claim them and
neither does this entry.

**Priority:** Medium — the fix is built, tested and reviewed, but nobody has yet
watched a real interrupted consent come back.
**Effort:** Low (one sitting, one account)

## Follow-ups from the Start Date modal batch (filed 2026-12-05)

Spec: `docs/spec_2026-12-05_editor_start_date_modal.md`. They came out of that
batch's cold sweeps. **All three are now closed**, and this section is kept
only as the pointer to where they went. `ESD-F1`, dismissal clearing the date,
fixed inside the batch, and `ESD-A1`, the same hole in `InlinePriorityDialog`,
fixed straight after it, are filed to
`docs/unused-docs/backlog_archive_2026-12-05.md`. `ESD-A2`, the editor's Save
not moving a Weekly Tactic's week range, is filed to
`docs/unused-docs/backlog_archive_2026-12-07.md`: it was closed by the `WAS`
batch (`docs/spec_2026-12-07_week_action_date_sync.md`), which found three
further defects in the code it named.

## Follow-ups from the Hierarchical date-sort batch (filed 2026-12-07)

Spec: `docs/spec_2026-12-07_hierarchy_sort_by_date.md`. Adjacent issues the
cold pass surfaced, not fixed in that batch (one hop).

- **HSD-A1 — nothing on the write path validates a stored date.**
  `Validator.validate_action_item` and `validate_and_raise` have **zero
  callers in `src/`**; `item_editor.py:1113` and `:1139` both catch the parse
  error on an unparseable date and store the raw entry text. `HSD-M10` now
  stops a malformed date from leading the Hierarchical tree, but it is a guard
  at the read end: the row is still wrong in the database, and every other
  reader of it still sees the bad string. Measured 2026-12-07 — zero of 1026
  live rows are malformed today.
- **HSD-A2 — the Hierarchical tree calls `get_children` once per drawn row.**
  `hierarchical.py` asks for a row's children twice: once in
  `display_item_tree` to recurse, and again in `create_item_row` for the
  `(N sub)` count. Pre-existing and untouched by the sort batch, but at ~109
  roots it is a query per row per refresh. One pass building a parent-to-
  children map would replace both.

## Follow-ups from the Set Parent status filter batch (filed 2026-12-07)

Spec: `docs/spec_2026-12-07_set_parent_status_filter.md`. Adjacent issues found
while reading, not fixed in that batch (one hop).

- **SPF-A1 — two list screens hand-type the action-item status vocabulary, and
  they have drifted.** `all_items.py:144` offers
  `["open", "completed", "canceled", "all"]`; `hierarchical.py:134` offers
  `["open", "completed", "all"]`, so **a canceled item cannot be listed in the
  Hierarchical view at all**. Both should read `Status.ALL`, which
  `models.py:551` already exports and which `project_boards.py:873` and the Set
  Parent picker both use. Measured 2026-12-07.
- **SPF-A2 — a canceled row looks identical to an open one.**
  `item_editor_dialogs.py` `SetParentDialog.create_item_row` colours
  `completed` with `status_text_color("success")` and leaves every other
  status as `body_text`, so `canceled` reads as live work. Reachable before
  the status filter too, which showed canceled rows unconditionally; the
  filter makes them rarer, not newly visible.
- **SPF-A3 — All Items' Status combo carries no theme.**
  `all_items.py:142` builds it without `**combo_box_style()`, while the Who
  combo three lines below at 161 uses it. One of the pair was themed (P5).

## Date windows run on UTC (filed 2026-12-07)

- **DTZ-A1 — SQLite's `date('now')` is UTC and nothing passes `'localtime'`,
  so every date window is a day ahead each evening.** Measured 2026-12-07
  18:5x MST: `date('now')` gave `2026-12-08`, `date('now','localtime')` gave
  `2026-12-07`. Two readers, both in `db_manager.py`: `get_upcoming_items`
  (:1191) and `get_completed_items` (:1265). Needs its own tests.

## Follow-ups from the date calendar batch (filed 2026-12-07)

Spec: `docs/spec_2026-12-07_inline_date_calendar.md`. The cold pass's findings
that are not this batch's own code. Fourteen others it found were fixed inside
the batch and are recorded there.

- **IDC-A1 — the first-day-of-week setting is re-read from disk on every
  calendar open.** `MonthCalendarPopup._first_day_of_week` memoises onto the
  popup, which lives for one open, and never writes the loaded value back to
  the `DatePickerButton` that opened it — so a picker constructed without
  `settings=` does a real `AppSettings.load()` per open, where before the
  extraction it loaded once per widget. Both VSP week pickers
  (`vps_editors.py:1265,1274`) and all seven `InlineDateDialog` call sites are
  in that case. Correct behaviour, extra I/O on a click. Low.
- **IDC-A2 — a raise while building the calendar leaves an orphan holding the
  grab.** `MonthCalendarPopup.__init__` calls `grab_set` before building its
  widgets, so a failure in `semantic_colors`, `button_style` or `_render_month`
  leaves a modal window with no Python reference and the app frozen behind it.
  The shape predates the extraction — the old `open_calendar` grabbed then
  built too — and the class docstring now says the hand-back is `destroy`'s
  property rather than the window's. Low; the fix is a `try` around the build
  that destroys the window before re-raising.

## Follow-ups from the week action date sync batch (filed 2026-12-07)

Spec: `docs/spec_2026-12-07_week_action_date_sync.md`. The cold passes'
findings that are not this batch's own code. Five more of their findings were
fixed inside the batch and are recorded there, not here.

- **WAS-A4 — nothing links a Weekly Tactic to a week action, so the WAS sync is
  inert.** Measured 2026-12-07: both week-item creators leave
  `week_action_id` unset, no migration backfills it, and the user's database
  holds 1022 action items, 25 of them week items, 0 linked and 0 `week_actions`
  rows. Decide whether a
  tactic *should* belong to a week action (the VPS planning screens read
  `week_actions.week_start_date`, so the two would have to agree) and, if so,
  which code links it. Until then WAS-M1 guards a shape the app cannot build
  and `WAS-H1`'s walk cannot be performed. Full measurement in the spec's
  WAS-F4 section. Medium — it decides whether the subsystem has a user.
- **WAS-A5 — a startup backfill aborts on one unsnappable week item.**
  `db_manager.py::backfill_action_item_segments` (~:2820) loops rows with no
  per-row `try`, inside one transaction committed at the end, and `app.py:85`
  calls it on every launch. One row the week snapper refuses ends the loop
  before any commit, so *no* item gets its segment, and the only report is
  `print("[WARN] …")` to stdout — the app window shows nothing. Symptom: "my
  items lost their colours", every launch, silently (P2/P6). Pre-existing and
  reachable today; the WAS batch did not touch it. Medium.
- **WAS-A6 — a refused save can still relocate another plan element's tactic.**
  The recovery re-sync in `_handle_week_collision` writes the siblings to the
  dates the item kept, which moves a tactic in a *different* plan element that
  the user did not touch and is not told about. Only reachable on the linked
  shape `WAS-A4` describes. Low until that exists.
- **WAS-A7 — the sync can drag a week action off its month tactic's grid.**
  `week_actions` has no unique constraint on `(month_tactic_id,
  week_start_date)`, so moving one row of an auto-created four-week grid leaves
  two weeks on the same start and a gap where it came from, and the week
  action's own step items stay on the old week. Multi-element sibling moves on a
  *successful* save are unbounded and unlogged beyond a count. Only reachable on
  the linked shape. Low until then.

- **WAS-A1 — a multi-item drag reports at most one refused week.**
  `screens/drag_schedule.py` calls `reschedule_item` per item inside
  `batch_cascade()` and `notify_weekly_tactic_changes` once after the loop,
  while `_save_action_item` clears `last_week_collision` at the start of every
  save — so item 4's clean save wipes item 1's refusal and the list redraws as
  if everything moved. `batch_cascade` exists because the cascade report has
  this exact shape; nothing does the equivalent for collisions. Also
  `notify_weekly_tactic_changes` calls `report_on` twice on one label
  (collision, then cascade), so a mixed batch shows only the cascade, while the
  `TclError` fallback `_weekly_tactic_notice_text` joins both parts — the two
  paths disagree about the same situation. Pre-existing; the WAS batch makes it
  reachable in one more way (a sibling refusal). The only test of this surface
  passes a single-item drag. Medium.
- **WAS-A2 — a notice label has no `wraplength`, and the collision wordings are
  the longest text sent to it.** `screens/status_notice.py::create_status_line`
  builds `CTkLabel(..., anchor="w")` with no wrap and no way for `grid_kwargs`
  to add one, so a ~195-character sentence is clipped at the window edge rather
  than read — and the payload (the two dates) sits at the end of the first
  sentence. One screen already works around it with its own
  `STATUS_WRAPLENGTH = 400` (`annual_vision_segments.py`). Pre-existing, and the
  WAS batch did not lengthen it: the new sibling wording is 159 characters, the
  shorter of the two. Medium.
- **WAS-A3 — a moved sibling gets no `reschedule_history` row.**
  `_sync_week_action_range` moves the other week items on the same week action,
  and `_record_reschedule`'s own docstring makes a history row the standard for
  a date change, but only the item the user edited gets one. The sibling count
  is logged, so it is not silent (P2), and that log line is asserted by no
  test. Low-medium.

## Follow-ups from the editor text panels batch (filed 2026-12-03)

Spec: `docs/spec_2026-12-03_editor_text_panels.md`, §9.

- **TXP-A1 — every editor test still flashes a mapped window, and takes macOS
  keyboard focus with it.** Medium, and the one a person feels: the editor's
  `_finalize_dialog_window` calls `deiconify`, conftest re-withdraws it
  immediately, and the map in between activates the test process — once per
  dialog built. `tests/test_item_editor_text_panels.py` fixes it for itself
  with a two-line autouse fixture that skips that step (no test there reads a
  pixel) plus `test_these_tests_never_map_a_window` as the guard; it also
  halved that file's runtime. The same two lines belong in
  `test_item_editor_sash.py` (which does read pixels, so only its non-geometry
  tests), `test_ui_presence.py`, `test_item_editor_layout.py` and the other
  dialog-building files. Not done here: it is a change to files this batch did
  not otherwise touch (one hop).

- **TXP-A2 — `_reload_editable_notes` catches `AttributeError` around its whole
  body.** Medium. A wiring mistake in this batch — two methods the stub did not
  have — became three fields that silently did not reload, and read exactly
  like a reload the user's own edits had legitimately blocked (P6: a failure
  that reports as ordinary behaviour). The tests caught it; nothing in the app
  would. Narrow the catch to the Tk teardown it is there for, or log what it
  swallowed.

- **TXP-A3 — the editor's column sash neither persists nor uses
  `SplitPanel`.** Low. `right_pane_width` is set to 350 on every open, so the
  editor now has two dividers with different memories: the new text divider
  remembers where it was left and the column one does not. `SplitPanel` exists
  for this job and holds the clamp and the persistence the editor's copy lacks;
  `project_boards.py` holds a third copy. Same shape as `UPD-M1`.

- **TXP-A4 — two pop-out contracts in one app.** Low, documentation-shaped.
  `NextActionWindow` (the timer's) calls `update_action_item` itself;
  `TextPopoutWindow` (the editor's) writes nothing and mirrors into the inline
  box, because the editor may hold an item with no row yet. Both are right
  where they are. Worth a line somewhere a reader will find before copying the
  wrong one.

- **TXP-A5 — Cancel does not fire `on_close_callback`.** Low, and pre-existing.
  `btn_cancel` destroys the editor without running the callback the
  window-manager close runs, so the list behind it is refreshed when the user
  closes the window and not when the user cancels. The 2026-12-03 batch kept
  that difference deliberately, twice over: first with a `cancel_dialog`
  method, then with the `ItemEditorDialog.destroy` override that replaced it.
  Routing Cancel through `on_dialog_close` would change a visible behaviour,
  which `docs/AGENT_UI_REGRESSION_POLICY.md` says needs approval. Decide which
  one is right rather than leaving two.

- **TXP-A7 — `SetParentDialog.select_parent` and `.clear_parent` are otherwise
  untested.** Low. The 2026-12-03 batch added the first test either has ever
  had, and it asserts only that the editor's text pop-outs are closed before
  the reopen. The `parent_id` each writes, and the editor they open in its
  place, are unasserted — on a path that writes to the database and replaces a
  window.

## Follow-ups from the red-suite batch (filed 2026-11-18)

- **TST-A1 — a test behind `mapped_windows` is only ever run by CI, and CI is
  not read.** Medium, and the loop that produced four of this batch's twelve
  failures (global rule 10: the class, not the four instances). Those tests skip
  on a dev machine by `GETMOREDONE_NO_MAPPED_WINDOWS`, so a change that moves
  what they measure passes locally and reddens CI: `c73f225` moved the toolbar
  wrap threshold and `a0984ac` updated the two siblings that run locally,
  leaving the two that do not. The other two had never passed in CI at all,
  from the run that added them. Neither was noticed, because `main` sat red for
  four days and two releases with nothing surfacing it. The fix is in two parts
  and neither is this batch's: something that reports a red `main` where the
  work happens, and a cheap way to run just the mapped-window tests before a
  push (they are ~13s for the resize files — the cost is the stolen keyboard
  focus, not the time). One premise of the same class is left standing on
  purpose: `tests/test_plan_screen_week.py:463` asserts that a week total is
  wider than `WEEK_COLUMN_WIDTH_PX`, which is the case that test guards. It
  holds on both platforms, and the margin is not measured: the 86 and 148
  readings taken while fixing the floor test are both the *patched* floor, so
  they bound the real text at 86 and no more. With that test passing, it sits
  somewhere in 41..86px against a 40px floor. Forcing the premise would hide
  the thing the test states, so what is wanted is the measurement, not a
  monkeypatch.

## Follow-ups from the version-source batch (filed 2026-11-17)

- **VER-A6 — `CHANGELOG.md` cites Semantic Versioning and the numbering has
  never followed it.** Medium, and a decision rather than a defect; filed
  2026-12-03 when v0.3.6.1 was asked for and shipped as v0.3.7 instead. The
  file's header links semver.org, under which MAJOR.MINOR.PATCH is exactly
  three components and a backwards-compatible feature is a MINOR bump. Every
  release since 0.3.1 took a PATCH bump whatever it carried: 0.3.1, 0.3.2,
  0.3.4 and 0.3.5 each have `### Added` sections, 0.3.4 has seven of them
  (Google Calendar export, APE Week Assignment, AutoLoad, the pane divider),
  and 0.3.5 has a `### Removed` — six buttons off the Project Board's right
  panel, which is a breaking change to a user's workflow by any reading. On
  2026-12-03 v0.3.7 shipped the editor's resizable and poppable text panels,
  which is a feature, as a patch.
  So the cited standard and the practice disagree, and have for six releases.
  Two ways out, and they are not equivalent: adopt SemVer properly, which
  means the next feature release is 0.4.0 and the numbers start meaning
  something they have not meant before; or drop the citation and say in the
  header what this project actually does, which is a running patch number per
  release. The second is honest and costs nothing. The first is more useful to
  anyone comparing two versions, and `0.y.z` gives cover for it — SemVer §4
  says a major version of zero is initial development and anything may change.
  Not a thing to decide while cutting a release, which is why it is here.
  `tools/version.py`'s `VERSION_SHAPE` already enforces three components, and
  widening it to four for v0.3.6.1 was reverted in `3ea70ad` — so whichever
  way this goes, the guard does not need touching.

- **VER-A5 — the macOS bundle still carries no `CFBundleVersion`.** Low, found
  by reading the published v0.3.6 artifact (global rule 10: flagged, not
  silently fixed). PyInstaller's `BUNDLE(version=...)` writes
  `CFBundleShortVersionString` only, so the shipped v0.3.6 plist holds
  `{CFBundleInfoDictionaryVersion: 6.0, CFBundleShortVersionString: 0.3.6}`
  and nothing else version-shaped. Absent, not wrong: Get Info's Version field
  reads the short string and is now correct. But `CFBundleVersion` is what
  macOS uses to order builds, what `mdls kMDItemVersion` reports, and what any
  future update check would compare, so an app that ships twice under one
  release number cannot be told apart. Pre-existing and not a regression --
  v0.3.5's installed bundle has the same key set, with 0.0.0 for the short
  string. Needs an `info_plist={...}` dict in `daVIPA.spec`'s BUNDLE call, and
  a decision about what the build number should be (the release tag, a commit
  count, a date). `tools/verify_release_version.py` would then check it the way
  it checks the short string.

- **VER-A3 — the bundle's version is not re-read after signing.** Low. The
  `--plist` check runs before codesign, notarisation and stapling, which is
  the right order (failing before notarisation is the cheap one), but it
  leaves the segment *plist read → sign → staple → zip → checksum → publish*
  unverified. The checksum is computed after signing, so a bundle whose
  version changed during signing would round-trip with a matching checksum
  and publish. The publish job already accepts this argument for checksums
  and re-verifies them; the version now sits where the checksum used to.
  Not fixed because codesign and stapler do not rewrite `Info.plist`, so the
  cost of a second read is not yet justified by a real failure. A read in the
  publish job against the unzipped download would close it.
- **VER-A4 — three R-M4.A ordering guards match `pip install pyinstaller`.**
  Low, adjacent, found while writing the R-M4.E ordering tests (global rule
  10: flagged, not silently fixed). `test_rm4a_selftest_runs_after_the_build`
  and its siblings assert `body.lower().index("pyinstaller") < ...`, which
  finds the dependency-install step rather than `python -m PyInstaller`.
  The install step is first in both jobs, so the assertion is satisfied by
  anything at all and would pass with the selftest running before the build.
  The new R-M4.E tests anchor on `BUILD_COMMAND = "python -m PyInstaller"`
  instead. Not fixed here because changing an R-M4.A guard is an R-M4.A
  change, and this batch is R-M4.E.

### VER-A1 — the Windows build carries no version (medium)

`daVIPA.spec` now passes `version=` to `BUNDLE()`, so the macOS bundle reports
a real `CFBundleShortVersionString`. `EXE()` gets nothing, so the Windows
`.exe` still shows no version under Properties → Details — the same "cannot
tell one build from another" defect, for the other half of the artifacts the
same workflow publishes.

Not fixed in that batch because it is not the same change: PyInstaller wants a
generated version-resource file (`--version-file`), not a string kwarg, so it
needs a small generator fed from `tools/version.py` plus a guard that reads the
built `.exe`'s resource table. The macOS half already has its artifact check
(`tools/verify_release_version.py --plist`); this is the Windows equivalent and
should not ship without one, or it will be asserted only on its input like the
bug it fixes. Found by the pre-push sweep, 2026-11-17.

### VER-A2 — there is no release runbook (low)

Cutting a release means: add the `## [x.y.z]` heading, bump
`getmoredone.__version__`, commit, tag, push the tag. That sequence is written
down nowhere a person would look — `grep -rn "git tag" --include="*.md"`
outside `docs/unused-docs/` finds nothing. It currently exists only as the
failure message of `tests/test_version_source.py` and the error text of
`tools/verify_release_version.py`, which is to say you learn it by getting it
wrong. One short section in `INSTALL.md` or a `docs/RELEASING.md`.

Low rather than dropped because the guards now fail loudly on each of the three
ways to get it wrong, so this costs a confusing CI failure rather than a bad
release. Found by the pre-push sweep, 2026-11-17.

## Follow-ups from the status vocabulary batch (filed 2026-11-16)

### SVU-A1 — nothing sets an action item to `canceled` (medium)

`Status` has carried `canceled` all along, the validator accepts it and the
Projects panel now has a box that filters for it
(`docs/spec_2026-11-16_status_vocabulary.md`). But the only writer of a
terminal item status is `complete_action_item`, so the `Canceled` box has
nothing to find unless the item editor's Status field is used by hand. Needs a
per-row or bulk-edit action, plus its reverse.

### SVU-A2 — a project cannot be canceled from the board list (low)

`ProjectBoardStatus.CANCELED` is now in the editor's dropdown and allowed by
the `project_boards` `CHECK`, but the board toolbar's one-click buttons are
still `Set Active` / `Set Pending` / `Complete`. Named here rather than added
silently to a batch that was about the vocabulary (global rule 10).

### SVU-A3 — the migration's three silent exits (low)

`_widen_board_status_check` has three paths that leave a database unable to
store `canceled` while publishing nothing a caller can read: an unparseable
`status` CHECK, the deferred-commit refusal, and the pragma read-back. Each
logs and returns. The consequence surfaces later, if at all, as an
`IntegrityError` from the project editor rather than at startup.

Only the first is reachable today, and only on a hand-edited database (`git
log -S` shows no such schema has ever shipped), which is why this is filed
rather than fixed. The fix is the shape this file already uses twice —
`weekly_tactic_migration_report` and `link_integrity_report`, both justified
in-code as "a large data change is never silent (P2)": a
`board_status_migration_report` attribute set on every exit path.

A cold pass on 2026-11-17 found the warn-vs-debug split inside that first exit
also decoupled from the `CHECK` body: `compared` and `\bCHECK\b` are searched
over the whole `CREATE` text and nothing ties the two hits to one constraint.
Three shapes, each reproduced against a real `DatabaseManager` launch —
`CHECK(upper(status) IN (...))` is silent where it must warn (`canceled` does
not store), while a `--` comment reading `status = 'active'` and a generated
column `AS (status = 'completed')` each warn on every launch where they must
not. None is a shape this app produces; the whole branch is unreachable for
any database a released version created, because `project_boards` has carried
`CHECK(status IN (...))` since `77fd093`. The report attribute above makes the
split moot, so it is one fix, not two.

### SVU-A5 — `completed_at` is re-stamped, and discarded, with no notice (medium)

`db_manager_project_boards.py:76` sets `completed_at = now()` when the status
becomes `completed` and `None` otherwise, unconditionally. Pre-dates the
status vocabulary batch (`e906e21`, 2026-03-20) and found by the cold pass
over its last fix round (global rule 10: flagged, not swept into that diff).

Two consequences, both reproduced by driving the real screen:

- The ✓ button is drawn on **every** card, completed ones included, and
  `project_boards.py` puts completed boards in `board_rows` whenever Show
  Completed is ticked. One click on an already-completed card replaces its
  completion date with today's and says nothing.
- Any move off `completed` — the pending icon, or the editor — discards the
  date outright. It cannot be recovered; clicking ✓ again stamps today.

The editor's own path disagrees with the manager's: `project_boards.py:288`
guards with `and not board.completed_at`, so it preserves an existing stamp
where the manager overwrites it. Decide which is right (preserving is the more
defensible: the field records when the work finished, not when the button was
last pressed), make both paths agree, and surface the change (P2) if a date is
ever deliberately cleared. The editor's `elif` that nulls it is the same line
either way.

### SVU-A6 — `update_project_board` does not check the row count (low)

The same P6/P42 hardening the vocabulary batch applied to
`set_project_board_status` — report `cursor.rowcount == 1` rather than the
fact that a statement ran — is missing from `update_project_board`
(`db_manager_project_boards.py:39-53`), which is the project editor's writer.
It returns nothing, so an edit against a board deleted meanwhile is lost in
silence. Near-unreachable in-app: the editor is `grab_set()` modal and
`delete_project_board` has one caller on the same screen, so it needs a second
process. Same class, same file, left out of that batch deliberately (global
rule 10); fix with its siblings (global rule 5).

### SVU-A4 — `create_project_board` / `update_project_board` do not gate status (low)

`set_project_board_status` validates against `ProjectBoardStatus.ALL`, but the
two writers the project editor uses take whatever they are handed, and the
editor's Status combobox is free-text (`combo_box_style()` sets colours, not
`state`). Both callers that can produce an arbitrary value — the editor
dialog and the screen's `set_board_status` — refuse one first, so nothing
unvalidated reaches them today, but the gate is in the callers, which is what
let `set_project_board_status` fall behind the vocabulary in the first place
(global rule 8). Validate in the writers, and consider `state="readonly"` on
the combobox.

## Recovered from a deleted branch (filed 2026-11-16)

### MOD-A1 — dialogs that take focus, and the 49 `grab_set` calls (medium)

**Phase 1 of this is built and pushed (MOD-M1 to M4, 2026-11-16): the telling
half is done.** Every `messagebox.show*` in `src/` outside the two allowlisted
in `app.py` now reports on a per-screen notice line
(`screens/status_notice.py`). What is left here is **phase 2 — MOD-M5 and
MOD-M6** in
`docs/unused-docs/implementation_plan_2026-11-16_modeless_notices.md`: the 24
sites that *ask* a question, which keep `messagebox` and need hardening so one
cannot raise from a drag release, and the 49 `grab_set()` calls, which need
classifying per window. The item leaves when phase 2 lands. Also owed: the
ten-step on-screen walk MOD-M7 asks for, in
`docs/unused-docs/changes/2026-11-16-modeless-notices-phase1.md`.

The measurement below is as it stood before phase 1, and is kept because
phase 2's scope is read off it.


`grab_set()` is called in 24 `src/` files and `tkinter.messagebox` in 26, so a
dialog takes keyboard and mouse focus from wherever the user is working and an
error or a confirmation arrives as a blocking OS dialog. Only the paths where
this actually broke have been dealt with: PD-M12/PD-M13 took `messagebox` off
the Plan screen's drop path, where macOS raises `TclError` from it, and
deleted `widgets/confirm_dialog.py`. There has been no general sweep.

A sweep was written once and never adopted —
`git show archive/no-focus-stealing-dialogs` (`f1675f5`, 2026-08-25): 27
`grab_set()` calls removed across 12 files, a stacking auto-dismissing
`widgets/toast.py` added, and 50+ `messagebox` calls replaced with
`show_toast()`. It forks from 2026-03-06 and cannot be merged — 11 conflicts,
two of them files `main` has since deleted — and `main` has since grown from
12 and 14 call sites to 24 and 26. So the commit is a reference for the shape
of the fix, not something to merge.

It is a user-visible behaviour change across ~26 files, so it needs its own
spec, plan and on-screen walk rather than a sweep bolted onto another batch.
The open question first: a toast cannot ask anything, so every `messagebox`
call site has to be sorted into "tells the user something" (a toast) and "asks
the user something" (a dialog that must still be modal, and must not raise
from a drag release).

## Found by the MOD phase 1 sweep (filed 2026-11-16)

### MOD-A3 — is the notice line on the VPS dialogs actually visible? (medium)

Raised by the pre-push review of MOD phase 1 and **not settled**: the only
finding of the nine that could not be answered by reading the code.

The notice line on `vps_editors.py`'s four editor dialogs, `WeekActionEditor`,
and `vps_segment_editor.py` is added as a new last grid row (`row=row + 1`) in
Toplevels with a declared geometry — `600x500`, `600x450`, `700x900` — whose
content already nearly fills the height. If a row falls below the window edge,
`set_status` succeeds, `winfo_exists()` returns True, every one of the 43
guards passes, and the user sees nothing: the exact "believes it reported and
did not" state the whole MOD change exists to remove.

No assertion on `cget("text")` can detect it. Settling it needs a mapped
window, so it is step 11 of the walk in
`docs/unused-docs/changes/2026-11-16-modeless-notices-phase1.md`. The check
that would make it a test, and which fits the repo's existing mapped-window
set: after `update_idletasks()`, assert `label.winfo_ismapped()` and that
`label.winfo_rooty() + label.winfo_reqheight()` is inside the window's own
`winfo_rooty() + winfo_height()`, for each notice-bearing dialog. That changes
the mapped-window count asserted by `tests/test_ci_contract.py`, which is why
it is a decision rather than an addition.

If the walk shows a clipped row, the fix is the dialog's geometry, not the
notice line's placement.

## Found by the MOD-A2 cold pass (filed 2026-11-16)

### MOD-A7 — the one reader that still asks its own way (low)

`tests/test_unified_panel_design.py:2782`
`test_updm71_no_test_here_needs_a_mapped_window` reads
`[arg.arg for arg in node.args.args]` directly instead of going through
`display_capabilities.fixture_names`, so it misses a keyword-only parameter and
both `usefixtures` spellings — the mark on the function and the mark on the
class.

Adjacent, not introduced by the MOD-A2 change and deliberately not swept into
it (global rule 10). It is a file-local assertion of zero, so the blast radius
is one file: a test added there that asked for the fixture in any of those
three ways would read as asking for nothing, and would put a window on the
screen on every local run without that guard noticing. The suite-wide count in
`tests/test_ci_contract.py` would still catch it, which is why this is low.

The fix is to call `fixture_names(node, enclosing)` over
`display_capabilities.test_functions(tree)`, which is what the three readers
in `tests/test_tk_offscreen.py`, `tests/test_ci_contract.py` and
`tests/test_display_capabilities.py` now do. The module exists so that one
question has one answer, and this is the fourth place that asks it — the only
one left that does not go through the shared helper at all, which is also what
makes it the visible one.

## Found by the MOD fix-round re-sweep (filed 2026-11-16)

The second sweep of the batch, over the fix commits only. Six findings: three
were fixed in the same commit, and these three were not. Each is here with the
reason it was left, written at the time rather than reconstructed later.

### MOD-A4 — the four VSP describers render a failure in the neutral colour (medium)

`weekly_items._create_tactic_for`, `annual_vision_segments._perform_add`,
`ape_assignment._describe_quarter_assignment` and
`ape_period_view._describe_month_assignment` each return one sentence covering
several outcomes — assigned, partly assigned, refused, "reported assigned but
not there", and a caught exception. Every one of them reaches the notice line
as `set_status(text, "muted")`, so "1 could not be assigned — see the log."
renders in the neutral colour.

**Not a regression.** Before MOD those sentences were written with a raw
`configure(text=...)`, which left whichever colour the previous notice had set
— arbitrary rather than neutral. The message is present, specific, honest,
persistent (`muted` is not in `TRANSIENT_KINDS`) and points at the log. What is
wrong is only that it is not red.

**Why it was not fixed in the fix round.** The kind has to travel with the
text, which means those four functions return `(text, kind)` instead of `str`.
About thirty call sites across `tests/test_vsp_tab_adds.py`,
`tests/test_ape_period_consistency.py` and `tests/test_weekly_tactic_schema.py`
assert on the returned string directly, and `pick_record_dialog`'s `report`
contract changes with it. That is a refactor, not a fix, and the fix round of a
25-file batch that has already had two warm passes and two cold ones is the
worst moment in the batch to start one — `CLAUDE.md`'s own note on in-loop
fixes says why.

The four states are already computed inside the describers, so the work is
mechanical once started: `refused` or `missing` → `error`, `partial` →
`warning`, otherwise `muted`.

### MOD-A5 — the confetti animation leaks an `after` chain (medium)

`today.py:761` re-arms itself with a bare `self.after(35, lambda: ...)` about
45 times, discarding every handle, and nothing cancels it. `TodayScreen` now
inherits `StatusNoticeMixin.destroy`, which cancels the notice dismissal and
nothing else, and `app.clear_content()` destroys the current screen — so a
sidebar click during the celebration leaves the next frame calling
`overlay.move(...)` on a destroyed canvas and raises inside the Tk callback.

This is the same P30 shape MOD fixed for the notice timer, one class along, and
it is **pre-existing** — the animation predates this batch and `today.py` is
not one of the files it changed. Filed rather than swept in, per the global rule
on adjacent issues. The fix is `utils/after_tracker.py`'s `tracked_after`, or a
cancel in `destroy`; `tests/test_after_tracker.py:85` also carries a
three-file list that would need `today.py` added, or dropping, as the two MOD
guards just had theirs dropped.

### MOD-A6 — the timer's one notice with no parent (low)

`timer_window.py:1188` calls `notify_weekly_tactic_changes(self.db_manager)`
with no parent, so `report_on(None)` returns False immediately and "the item
was saved without being re-filed" reaches `app.log` only. It is the only one of
35 such call sites under `src/` with no parent argument.

**The obvious fix does not exist.** The sweep proposed passing the opener,
since `self._tell_the_opener()` runs on the next line — but `on_close_callback`
is a plain callable, not a widget, and the opener screen is a *sibling* of the
timer Toplevel, not an ancestor, so `report_on` cannot walk to it from here at
all. `self.master` reaches the root, which has no notice line. Delivering this
one needs TimerWindow to hold the opener widget, which is a constructor change.
The branch exists because the window is already gone, and the comment above it
records that using a destroyed parent once raised "bad window path name" and
was reported as "failed to complete" for an item that had completed. The log is
the right answer until that constructor change is made.

## Orphaned by the Project Board button removal (LRP, filed 2026-11-16)

### LRP-A1 — three pieces of code with no caller (medium)

Removing Create Action Item and Link Action Item from the right panel
(LRP-M2) left `ProjectBoardsScreen.link_existing_action_item` and
`ProjectBoardsScreen.open_note_picker` with no caller anywhere in `src/` or
`tests/`, and `LinkProjectActionItemsDialog`
(`screens/project_boards.py:273`) reachable in `src/` only from the first of
them. The dialog carries the exclusive multi-link filing logic and
`tests/test_project_multi_link.py`, which still passes because it builds the
dialog directly.

Kept in place deliberately (plan D4): deleting it is a separate decision from
"remove these buttons", and re-exposing it elsewhere is the other way that
decision can go. What must not happen is for it to sit unreachable and
unrecorded. Decide one of: delete all three with their tests, or give the
dialog a route (the item editor's Project field is the single-item
replacement; there is no multi-link route at all now).

### LRP-A2 — the Scheduler's text clamp ignores the row font (low)

`screens/drag_schedule.py` builds its `ColumnResizer` with the default
`char_px`, while the five item lists pass `row_char_px()`. Since LRP-M4 its
column *floors* follow the row-font setting, but the character budget its
text is cut to does not, so a larger list font cuts the Scheduler's titles
earlier than it cuts the other lists'. One argument; not fixed in LRP because
it is not part of what the user asked for.

### LRP-A3 — the toolbar fits on raw event pixels, the list on scaled ones (low)

`ToolbarWrap._on_configure` (`screens/item_list_columns.py`) calls `fit`
synchronously on every `<Configure>` with the raw `event.width`, while
`ItemListLayout._on_configure` debounces through `after(FIT_DELAY_MS)` and
divides by `_get_widget_scaling()`. At a widget scaling other than 1.0 the
toolbar's budget is in device pixels while the widths `fit_filters` writes are
scaled again by CustomTkinter on draw, so the wrap threshold and the filter
sizes are measured in different units from the columns'. Nothing is known to
misdraw at scaling 1.0, which is every machine this has been walked on. Found
by the LRP sweep's re-sweep, 2026-11-16; adjacent, not fixed (global rule 10).

## Adjacent issue — the band thresholds outlived the bands (PBG, filed 2026-11-12)

### PBG-A9 — the badge's pill is nearly the value of the row behind it (low)

In the light themes the shipped level fills (`#DCFCE7`, `#FEF3C7`) measure
about 1.3:1 against `surface_subtle`, so on screen the badge reads as a number
rather than as a coloured pill. The number itself is the signal and the badge's
*text* is derived for contrast by `level_cell_fill`, so nothing is illegible —
but the Plan screen traded a two-theme band table, whose values were held to
3:1 and 10:1 bars, for a scheme with no such bar, and that trade was not
measured when it was made.

Not fixed, because the fix is to darken the level defaults and those are the
colours the user set and the five list screens already draw. The same property
is true on all six screens; this is not a Plan-screen defect.

Fix when touched: decide whether the level fills want a minimum against the
row surface at all. If they do, the bar belongs in
`tests/test_priority_level_colors.py`, over all six screens at once, not here.

## Adjacent issues — the surface separation's neighbours (SEP, filed 2026-11-12)

Found during SEP, older than it, not fixed (rule 10).

### PBG-A12 — eight themes put muted label text at 2.5–3.0:1 in light mode (medium — a decision)

`base_dark_blue`, `blue`, `davipa`, `green`, `grey`, `orange`, `pink`,
`purple` ship CustomTkinter's `#858585` placeholder, which the app also uses as
a label colour: 2.50–3.09:1 on their light surfaces (bar 4.5). Dark mode
passes. Your call: darken it in eight themes, or split placeholder from label
colour. Unguarded.

### PBG-A11 — two bundled themes make one surface where the app wants two (medium — a decision, reopened)

`apple_grey` and `black_white` set `CTkFrame.top_fg_color` equal to
`fg_color`, so list rows and Plan chips have no edge on them. Pinned by
`test_pbga11_…`'s exact set. SEP changed the two themes and was backed out the
same day: an unnamed frame takes one token or the other by nesting depth, so the
change landed differently on every screen. SEP-A1 has to come first. Filed text:
`docs/unused-docs/changes/2026-11-12-pbg-a11-retired.md`.

### SEP-A1 — inherited surfaces that may collide like the Plan screen did (medium)

An unnamed `CTkFrame` surface flips with nesting depth. `today.py:210`'s pinned
header is measured flat on all ten themes; `project_boards.py` (4),
`item_editor_dialogs.py` (2) and `item_editor_project_dialog.py` (1) have the
same shape, unmeasured. Better fix than eight edits: a guard that measures a
rendered child against the widget behind it.

## Adjacent issue — child processes redirect the data directory by hand (CIG, filed 2026-11-12)

Found while fixing CIG-M1, the CI guard failure on `weekly_tactic_debug.log`,
and not fixed, under global rule 10.

### CIG-A1 — every test subprocess that imports the app must remember `GETMOREDONE_DATA_DIR` (low)

`conftest.py` isolates the weekly-tactic log in-process only
(`_preattach_weekly_tactic_log`). A child Python process gets no conftest, so
each call site sets the override itself: `test_first_run.py`,
`test_selftest_cli.py`, the two render helpers, and now `test_ci_contract.py`'s
import probe. The probe was the one that forgot, and it went unseen locally
because the real file already exists there. A session-wide child environment
would make this structural, but `pytest_sessionstart` deliberately unsets the
variable and `tests/test_demo_install.py::test_d1_the_suite_runs_with_no_data_dir_override`
pins that, so it is a design change, not a one-line fix.

## Open decision — what the colour inventory counts (CIV, filed 2026-11-11)

Both raised by the sweep over the gray-scale batch, and both about what the
document measures rather than defects, so neither was settled in the batch.

### CIV-A2 — prose about colours is counted as colour usage (medium — a decision)

CIV-A1 stopped the scan reading documents; the same effect survives inside
`src/`. Measured 2026-11-11: the `### ``#abc``` section's 6 rows are all
docstrings explaining that a three-digit hex gets expanded, and
`src/getmoredone/theme.py:16`'s `THEME_NAMES` contributes 4 named occurrences
that are theme identifiers, with 4 more from `generate_ctk_themes.py`.

A decision, not a defect: excluding comment lines would also drop comments
naming a real fill, such as the `# deep -- the ``low`` fill is #052E16` line
the report carries. The question is whether section 1 counts colours *used*
or colours *mentioned*. Implementable in `SCAN_COMMANDS` alone.

### CIV-A3 — `assets/icons/*.svg` is still uninventoried (low)

5 named-colour occurrences in shipped UI resources, named in the report's own
"Not covered" line since CIV-A1. One entry in `UI_CODE_PATHS` plus a `-g`;
the open question is whether an icon fill belongs in a report whose Hard Rule
is about widget colour.

## Adjacent issues — the unified panel walk's follow-ups (UPD-F, 2026-11-08)

Found while building UPD-F2, UPD-F3 and UPD-F4. Recorded rather than fixed,
per the standing rule that a feature change does not silently sweep adjacent
code. The plan's §8 holds the same list with its reasoning.

### 2026-11-08 - Type: Technical Debt

**Title:** UPD-A10 - a column at the five-character floor clips its own heading
**Description:** UPD-F4 dropped every resizable chip column's minimum to
`column_resize.min_column_width()`, five characters, 40px at `CHAR_PX = 8`,
because step 7 of the on-screen walk asked for "all columns to resize ... down
to 5 character widths". Three headings are longer than that floor: measured in
the bold header font inside pytest, "SubSegment" is **84px**, "Category" 60px
and "Segment" 58px, against a 40px minimum. A column dragged or fitted to the
floor therefore shows about five characters of a ten-character heading, and
`build_header` clips rather than wraps, so the heading reads "SubSe...".

This was already true at the old 60px minimum - "SubSegment" did not fit that
either - so UPD-F4 made an existing fault worse rather than introducing one.
The two honest fixes are both design decisions nobody has made: shorten the
headings ("Sub", "Cat", which is what `weekly_items.py`'s *filter* labels
already say - see UPD-A12), or give each column a floor measured from its own
heading, which would mean a `min_width` that is computed rather than declared
and would break the `min_width <= default_width` invariant
`::test_updm31_every_shipped_column_declares_a_width_it_can_have` pins.
**Priority:** Low
**Effort:** Low

### 2026-11-08 - Type: Technical Debt

**Title:** UPD-A11 - APE Week Actions' right panel does not rescale with the divider
**Description:** UPD-F4 wires `SplitPanel`'s new `on_apply` callback to
`chip_table.panel_fitter(...)` on all five two-panel tabs, but Week Actions
passes its **left** table only: its right panel is
`WeekTacticActionsPanel(TodayScreen)`, which has its own `ColumnResizer` under
the `week_actions` prefix and its own grid padding, and is not a `ChipTable`.
So on that one tab, dragging the divider rescales the left panel's columns and
leaves the right panel's where they were.

`panel_fitter`'s docstring says this, and
`::test_updf41_the_divider_is_wired_to_both_panels` asserts the one-table
wiring verbatim so it cannot become half-done by accident. Fixing it means
either `fit_to_width` called directly on `TodayScreen`'s resizer with that
screen's own padding accounted for - which is a second padding accounting to
keep in step with the first - or moving Today's columns onto `ChipTable`,
which is a batch of its own. The same question applies to the Today and
Scheduler screens, which use `ColumnResizer` without a `SplitPanel` at all.
**Priority:** Low
**Effort:** Medium

## Adjacent issues — Plan day calendar export (CE, 2026-11-08)

Found while building CE-M1 to CE-M5. Flagged, not fixed (global rule 10): each
is real, none is what was asked for, and each sits in code the export only
reads past.

### CE-A3 — `GoogleCalendarManager.__init__` authenticates (low)

Constructing the manager runs the OAuth flow or raises, so the class cannot be
built to ask it a cheap question. The export works around it with an injected
client factory on the screen (CE-M4.5) rather than reshaping the constructor,
because every existing caller depends on construction meaning "authenticated".

**Priority:** Low
**Effort:** Medium

### CE-A4 — the calendar dialog's create path is a second exporter (low)

`screens/calendar_dialog.py::create_event` writes an `ItemLink`, sets
`is_meeting` and opens a browser tab. The day export deliberately does none of
that, so there are now two ways an event reaches Google from this app with
different side effects. Not unified in this batch: the dialog's side effects
are what the Item Editor's flow is for, and dropping them would be a silent
change to it.

**Priority:** Low
**Effort:** Medium

## Outstanding — the calendar export's manual checklist (CE, 2026-11-08)

The six steps at the end of
[`docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md`](docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md)
are the part of CE-M1 - CE-M5 no test can cover: a real export, against a real
Google account, seen on the real calendar. The batch's status report does not
claim them as done and neither does this entry. They need the app driven by
hand, so they sit here until someone walks them.

**Priority:** Medium — the export is built, four cold passes deep and committed,
but nobody has yet watched it write a real event.
**Effort:** Low (one planned day, one account)

## Next feature — Google Calendar into the Plan (CIP, specced 2026-11-08)

Spec: [`docs/spec_2026-11-08_calendar_into_the_plan.md`](docs/spec_2026-11-08_calendar_into_the_plan.md).
**All three batches are built (2026-11-13)**: the read half, editing a
meeting from the Plan (CIP-M4), and the week view (CIP-M6). What is left is
the on-screen walk each owes:
`docs/unused-docs/changes/2026-11-13-cip-read-half.md`,
`docs/unused-docs/changes/2026-11-13-cip-editing.md` and
`docs/unused-docs/changes/2026-11-13-cip-week.md`. The week's resize, Category
colours and item drop (CIP-M6.3 to M6.5, 2026-11-14) owe theirs too:
`docs/unused-docs/changes/2026-11-14-plan-week-improvements.md`.

Read the connected calendars, show each day's commitments on the Plan grid so
the day is planned around the hours that are already gone, and let a commitment
the user owns be moved, resized, retitled or deleted from inside the day plan.
Phase 1 is the selected day; phase 2 is a seven-day planning view over the same
cache. `calendar_importer.py` stays: an action item is *what* has to be done, a
commitment is *when* something is already decided, and the work a meeting
causes usually needs a block before that meeting.

Two things the plan step has to settle, both recorded in the spec:

- **It wants to be two batches.** The read half (CIP-M1 to M3, M5) is
  self-contained and provable with a fake client. The editing half (CIP-M4)
  writes to other people's calendars and deletes events, so it should get its
  own review sweeps rather than riding along with the plumbing.
- ~~It cannot start while PD-M14 is in flight.~~ PD-M14 is done; batch 1
  extended `time_block_layout.py` after it.

**Priority:** Next feature
**Effort:** High (two batches)

## Adjacent issues — priority level colours (PLC, 2026-11-08)

Found while building PLC-M1 to PLC-M5. Flagged, not fixed (global rule 10):
each is real, none is what was asked for, and a fix for any of them would be a
silent sweep of behaviour nobody asked about. `SCV-A1`, `SCV-A2` and `SCV-A3` were
added 2026-11-11 on the same terms, by the batch that closed `LRR-A1`.

### PLC-A2 — Hierarchical and Completed ignore their own segment colour for the fill (low)

Both resolve `segment_color`, apply it as an accent, and then never consider it
for the row background, unlike Today, Upcoming and All Items
(`hierarchical.py:231-239`, `completed.py:204-212`). Either the accent-only
treatment is right and the other three are wrong, or the reverse; nothing
records which, and `row_fill` preserves the difference by having both pass
`segment_color=None`.

### PLC-A4 — `settings.py` is 1214 lines (low)

Well past the 700-line refactor mark in
`~/.claude/standards/file-maintainability.md`. This batch added nothing to it
but a mixin import and a tab, following `settings_integrations.py`, so the
direction is right; the six sections already in it remain.

## Adjacent issues — one panel design across the VSP tabs (UPD, 2026-11-07)

Found while building UPD-M1, recorded under the standing rule rather than
fixed in a sweeping diff.

### 2026-11-07 - Type: Technical Debt

**Title:** UPD-A5 - project_boards.py holds a fifth copy of the splitter, with a better clamp than the four
**Description:** `src/getmoredone/screens/project_boards.py:772-1126` has its
own splitter: `SPLITTER_WIDTH = 8`, `MIN_PANEL_WIDTH = 300`,
`_split_ratio = 0.6`, `_on_divider_press/_drag/_release`, and the apply inlined
into `_on_body_resize` rather than a separate `_apply_split_ratio`. The spec's
§1.1 said the splitter was written out four times; it is five, and the fifth
was found by the AST scan behind `test_updm15_no_screen_keeps_its_own_splitter`
rather than by reading. Two things follow. First, `split_panel.py` is not yet
the single owner it claims to be, and this screen is the one file that keeps
its own numbers for reasons of its own (a 300px minimum and a 0.6 default both
suit a board/detail layout, not two equal panels). Second, its clamp was
already **right** where the four were wrong: `right = max(MIN_PANEL_WIDTH,
total - left)` at `:1124`, which is the line UPD-M1.3 had to add to the shared
module. Not fixed because Project Boards is not a VSP tab and nothing in the
request named it, so adopting it here would be a change to an unrelated screen
on the back of this work. The scan asserts exactly what this file still
defines, so the day it is consolidated the test says so.
**Priority:** Low
**Effort:** Medium

### 2026-11-07 - Type: Technical Debt

**Title:** UPD-A6 - UPD-M1.5 cannot read 0 until UPD-M4, and the holdout list is a second place to keep in step
**Description:** `test_updm15_no_screen_keeps_its_own_splitter` asserts an
exact set, not a floor, so it is a real guard: it goes red if a seventh screen
grows its own splitter, and red again when `annual_vision_segments.py`,
`ape_period_view.py` or `weekly_items.py` adopts and is not struck off
`SPLITTER_HOLDOUTS`. That second failure is deliberate - an adoption that
leaves the list stale should not pass - but it does mean the list is a second
place that has to be kept in step with the code until UPD-M4 empties it. It is
recorded so that nobody reading the criterion as `done` is misled: the
criterion is `partial` in the spec's §10 and in `docs/spec_coverage.md`, and it
closes when the last holdout adopts. Not an action in itself.
**Update 2026-11-07, after UPD-M4:** the claim in this entry's title that
UPD-M4 empties the list was wrong, and so was the spec's §4 and both guard
docstrings. UPD-M4 covers the three APE/Annual tabs; the fourth copy of the
splitter and of the drag is in `weekly_items.py`, which UPD-M5 rewrites. Both
holdout sets are down to that one file, and both criteria close at UPD-M5.
**Resolved 2026-11-07 at UPD-M5.** `weekly_items.py` adopted, both holdout sets
are `set()`, and both guards now assert emptiness - so the second place to keep
in step is gone, and neither criterion is `partial` any more.
**Priority:** Low
**Effort:** Low

### 2026-11-08 - Type: Technical Debt

**Title:** UPD-A9 - the filter triple and the category chip colour are still written out five times each
**Description:** UPD-M6 needed both rules on APE Week Actions and moved them
into `screens/lineage_filters.py` (new) and
`segment_color_utils.load_category_color_map` / `resolve_chip_colors` rather
than writing a sixth copy, and moved `weekly_items.py` onto them in the same
change because that screen is the other one UPD-M5/UPD-M6 own. Five files
still hold their own copy of one or both:

- the three combos with the `All` sentinel and the match predicate -
  `ape_assignment.py:43`, `ape_period_view.py:43`,
  `drag_schedule.py` and `item_editor_weekly_tactic_dialog.py`, plus
  `weekly_items.py`'s combos themselves (its *predicate* and row readers are
  shared now, the widgets are not).
- the lower-cased three-part category colour key with its fall-back -
  `ape_assignment.py:406`, `ape_period_view.py:512`,
  `annual_vision_segments.py:214`, `drag_schedule.py:914`,
  `item_editor_weekly_tactic_dialog.py:274`.

Two of those five fall back differently: `annual_vision_segments` prefers the
row's own `category_color_hex` and then the segment's colour, and the tactic
dialog adds a `gray20` floor. That is why this is recorded rather than swept -
reconciling the fall-backs is a behaviour change on four screens, in a
different batch, with its own tests. This is the P5 shape: one rule, six
places, easy to get subtly wrong in one and not another.
**Priority:** Medium
**Effort:** Medium
**Also (2026-11-13, from the SCV-A2 survey):** the weekly tactic picker
(`item_editor_weekly_tactic_dialog.py`, about :274-284) passes
`vision_categories.color_hex` to `fg_color` only stripped. Unreachable today,
because `get_vision_categories()` repairs malformed rows first; moving the
dialog onto `resolve_chip_colors` closes it.

## Reported from the running screen — Plan / Day Plan (2026-11-07)

Four faults were reported after the PD-* batch shipped. Three were confirmed
gone on the running app on 2026-11-10 — the blank panel a moved block left
behind, the two ends of the day refusing a drop, and the missing drag-scroll —
and left this file with that confirmation. What remains is the fourth.

That one had two answers in it: the buttons asked before they wrote, and a drag
wrote without asking. The asymmetry was PD-M13's decision, taken because a
dialog could not be put on the screen at the moment a drag is released. On
2026-11-10 the question was asked for on the drop as well. It is built and
unverified on screen.

### 2026-11-10 - Type: Bug

**Title:** A single item dropped on a non-work day should ask, as AutoLoad does
**Description:** AutoLoad raises the confirmation on a day outside the working
week; dragging one item onto that day writes it and says so in the status line
only. Both should ask, and the drop is the one the walk found silent.
**Priority:** High
**Effort:** Built — waiting on walk step 4
**Notes:** PF-M1 asks in the release handler, after the pointer is read and
before the write is deferred to the idle callback the platform refused a dialog
in. It is the moment the Scheduler already asks from, and the ask is wrapped: a
platform that refuses it writes the block and names the day, which is the
behaviour it replaces. `docs/unused-docs/implementation_plan_2026-11-10_plan_walk_followups.md`
step 4 settles it.


## Adjacent issues from the SPC resize batch (2026-11-16)

- **The sidebar's rendered width is not its configured width, and the SPC-S3
  budget depends on the relationship.** `CTkFrame` does not disable grid
  propagation, so `ctk.CTkFrame(self, width=SIDEBAR_WIDTH_PX)` in
  `app.py:create_sidebar` renders at whatever its children require (~180 px
  today: a default 140 px nav button at `padx=20`), not at 200. The SPC-S3
  guard treats `DEFAULT_WINDOW_WIDTH_PX - SIDEBAR_WIDTH_PX - 2 *
  CONTENT_PAD_PX` as a lower bound on the content width, which holds only
  while every sidebar child requires less than `SIDEBAR_WIDTH_PX`. A longer
  nav label or a larger wordmark would widen the sidebar, shrink the real
  content width below the bound, and leave the guard passing while a wrapped
  toolbar row clips. Medium. Asserting it needs a real `GetMoreDoneApp`, and
  that constructor calls `DatabaseManager()` with no path -- see below.
- **`GetMoreDoneApp()` cannot be built in a test without opening the user's
  real database.** `app.py:__init__` calls `DatabaseManager()` with no
  argument, which resolves to `~/Library/Application Support/GetMoreDone/` and
  runs migrations against it; `tests/test_brand_palette.py:258` does exactly
  this. That breaks the repo's own rule that every `DatabaseManager` in a test
  takes an explicit `tmp_path` database, and it is why the sidebar item above
  is unassertable. Medium. A `db_path` argument threaded through `__init__`
  would fix both.
- **Completed's wrapped toolbar row grows with the data.** Its stats label
  (`completed.py:153`) is built empty and filled with `Count: N | Time: …`, so
  `wrap_row_px()` measures whatever the current filter produced -- the SPC-S3
  figure of 475 px came from a three-row fixture, and a full year's view is
  ~50 px wider. 485 px of headroom means it cannot clip, so this is about the
  guard's number not being a worst case, not about a live defect. Low.

## Adjacent issues from the SPC resize batch (2026-11-15)

Found by the sweep over SPC (Completed and the Project Board items list
resize, three toolbars wrap), neither introduced by it nor fixed in it.

### 2026-11-15 - Type: Bug

**Title:** A non-dict `<prefix>_col_widths` in settings.json stops a screen opening
**Description:** `ColumnResizer._load_stored` calls `.get` on whatever is
stored, and `AppSettings.load` filters by field name with no type check. A
hand-edited or corrupted settings file holding a list, string or int under any
of the six `*_col_widths` keys raises `AttributeError` during screen
construction, so the screen does not open at all. Probed directly; reachable
only via a corrupted or hand-edited file.
**Priority:** Medium
**Effort:** Small
**Notes:** Fix the class, not one prefix (P5): coerce to a dict in
`_load_stored`, or type-check the dict fields in `AppSettings.load`. SPC adds
two more keys of the same shape, so the blast radius grew by two.

### 2026-11-15 - Type: Bug

**Title:** Completed's stats label can clip until the next window resize
**Description:** `stats_label` is the only variable-width control on any of
these toolbars, and `refresh()` rewrites it (`Count: 3` to
`Count: 412 | Time: 93h 20m`) without re-running `toolbar_wrap.fit`. The
header's allocated width does not change, so no `<Configure>` fires: the
toolbar stays on one row and the label clips until the user resizes the
window.
**Priority:** Low
**Effort:** Small
**Notes:** Call `self.toolbar_wrap.fit(self.header.winfo_width())` after the
stats text is set, or make `ToolbarWrap` re-measure on a `<Configure>` of its
own children. Not a regression — Completed had no wrap before SPC.


## Adjacent issues from the plan day-controls batch (2026-11-06)

Found while building PD-M2 and PD-M3, not introduced by either, and not fixed
in the batch that found them — rule 10.

- **A Settings screen left open holds a stale copy of the settings.** The
  Settings screen builds its fields from its own `AppSettings.load()` at the
  time it is built. Dragging the Plan divider writes
  `plan_items_col_width`; if a Settings screen was already open, its Save
  writes the width it loaded back over the dragged one. This is every field on
  that handler, not just this one, and it predates the grip — the grip only
  made it reachable without typing. Low: the two screens are rarely open at
  once, and the fix is a reload on screen-show, which touches every field at
  once and so belongs in its own change.

## 🐛 Known Bugs

- [x] Today listing shows all completed items (should only show today's).
  **Not reproducible 2026-08-19 (BC1)** — already fixed in both the SQL and the
  Python search path, which restrict completed items to
  `DATE(completed_at) = today`. Verified against a real database, then pinned by
  `tests/test_today_completed_filter.py` so the entry cannot come back untested.
- [x] Item editor: `save_and_close` / `save_and_new` / `duplicate_item` inferred save success from the error-label text, so they closed/proceeded even on a validation error. Fixed 2026-07-26 — all three now gate on the `save_item()` bool, with tests.
- [x] Item editor: the ⏱ Timer button stayed enabled if the timer completed the item, allowing a re-open on a done item. Fixed 2026-07-26 — `_on_timer_closed` disables the button once the reloaded item is completed (guard also added in `start_timer`).
- [x] Item editor + timer non-modal reload could clobber edits: editing the editor's Description/Next Action *while* the timer is open was overwritten by the on-close reload. Fixed 2026-07-26 — `start_timer` snapshots the editable fields and the on-close reload only refreshes fields the user left untouched (their in-flight edit wins); untouched fields still pick up the timer's DB changes.

## 🎯 Feature Requests

### Obsidian Integration (In Progress)

- [x] Phase 1: Basic note linking (DONE)
- [x] Add notes section to Action Items (DONE)
- [x] Create note dialog (DONE)
- [x] Link existing note dialog (DONE)
- [ ] Phase 2: Add notes section to Contacts
- [ ] Phase 3: Bulk note operations
- [ ] Phase 4: Note templates

### Future Features

- [ ] Dark mode support
- [ ] Export tasks to CSV/Excel
- [ ] Recurring tasks
- [ ] Task dependencies
- [ ] Calendar view for time blocks
- [ ] Keyboard shortcuts (Ctrl+N for new task, etc.)
- [ ] Search across all notes
- [ ] Bulk operations (complete multiple tasks at once)
- [ ] Task templates
- [ ] Weekly/monthly reports

## ✨ Enhancements

- [ ] Add tooltips to all buttons
- [ ] Improve error messages (more user-friendly)
- [ ] Add confirmation dialogs for delete operations
- [ ] Better date picker widget
- [ ] Auto-save drafts when editing
- [ ] Undo/redo support
- [ ] Obsidian "Create Note" export writes `Prev`/`Next`/`tags` as empty (bare `key:`), which renders as List/Tags only in a vault where those property types are already registered. In a brand-new vault an empty property defaults to Text until its type is set once. If needed, emit `[]` to force List typing everywhere (trade-off: diverges from Obsidian's own empty-list serialization). Noted 2026-08-06.

## 🔧 Technical Debt

- [ ] Item editor timer merge: a whitespace-only edit to a notes field while the timer is open is treated as "untouched" (the merge compares stripped values) and gets reloaded from the DB. Cosmetic — `save_item` strips anyway, so no substantive data is lost. Known, deliberate property (2026-07-26 learning-qa sweep).
- [ ] Add GUI automation tests (PyAutoGUI)
- [ ] Refactor item_editor.py (currently 1800+ lines)
- [ ] Add type hints to all functions
- [ ] Add docstrings to all public methods
- [ ] Performance testing with 10,000+ tasks
- [ ] Database migration system
- [ ] Logging framework

## 📖 User Stories

### Epic: Advanced Planning

- [ ] US: As a user, I want to see weekly task overview in calendar view
- [ ] US: As a user, I want to track task dependencies (task A blocks task B)
- [ ] US: As a user, I want to see task timeline/Gantt chart
- [ ] US: As a user, I want to estimate vs actual time reports

### Epic: Collaboration

- [ ] US: As a user, I want to share tasks with team members
- [ ] US: As a user, I want to assign tasks to others
- [ ] US: As a user, I want to sync across devices

### Epic: Integrations

- [x] US: As a user, I want to link Obsidian notes to tasks (DONE)
- [ ] US: As a user, I want to import tasks from Todoist
- [ ] US: As a user, I want to sync with Google Calendar
- [ ] US: As a user, I want to create tasks from email

## 📝 Notes

### Testing Strategy

- Backend tests: pytest (21 tests passing)
- GUI tests: Manual + PyAutoGUI (to be added)
- User should test all GUI buttons after each change

### Virtual Environment Issue

- Need to activate venv each session: `source venv/bin/activate`
- Consider adding to shell startup or creating alias

### Obsidian Integration Status

- Phase 1 complete and tested
- All 21 integration tests passing
- User needs to manually verify GUI dialogs work correctly

---

## Quick Add Template

```markdown
### [Date] - [Type: Bug/Feature/Enhancement]

**Title:**
**Description:**
**Priority:** [Low/Medium/High/Critical]
**Effort:** [Small/Medium/Large]
**Notes:**
```
