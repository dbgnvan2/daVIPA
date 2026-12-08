# Spec — the calendar sign-in that freezes the app (GCH, 2026-12-07)

**Status:** plan, awaiting approval. No code written.
**Reported:** the user, on the packaged app (v0.3.9). Adding a calendar event to
an Action Item and interrupting the connection freezes the whole application —
no dialog, no error, a dead window.
**Effort tier:** Full (`src/`, external calls) — tests for the change, a sweep
of the `src/` half, and at least one cold `learning-qa` pass over the diff.
**Prefix:** `GCH`. Every test name below carries its criterion's ID.

---

## 1. What is actually wrong

### GCH-F1 — the OAuth consent wait is unbounded, and it runs on the Tk thread

`screens/calendar_dialog.py:232` `create_event` is the `command` of the dialog's
**Create Calendar Event** button, so its whole body runs inside a Tk callback on
the only thread that services the event loop. Inside it:

- `calendar_dialog.py:311` — `GoogleCalendarManager()`. No `allow_interactive`
  argument, so it defaults to `True` (`google_calendar.py:360`).
- `google_calendar.py:395` — the constructor calls `_authenticate()`. Building
  the manager *is* signing in (filed already as `CE-A3`).
- `google_calendar.py:473-478` — when there is no usable token, `_authenticate`
  calls `flow.run_local_server(port=0, open_browser=True, prompt='consent')`.
  **`timeout_seconds` is not passed.** `google-auth-oauthlib` 1.4.1 sets
  `local_server.timeout = timeout_seconds` and then calls
  `local_server.handle_request()`; with `None` that call blocks until a request
  arrives on the loopback port. If the user closes the consent tab, denies
  consent, loses the network, or the redirect never lands, **no request ever
  arrives and the call never returns**.

That is the hang. The Tk thread is inside `handle_request()`, so no window in
the app redraws or accepts input. Two things make it look like a total death
rather than a stuck dialog:

- `calendar_dialog.py:96` — the dialog calls `grab_set()`, so every other window
  is already refusing input by design.
- `item_editor.py:2090` — the opener is sitting in `dialog.wait_window()`.

The only way out is killing the process. Nothing in the app can time this out,
because the thread that would run a timer is the blocked one.

### GCH-F2 — even a successful path blocks the Tk thread for minutes

With a token that merely needs refreshing, the same callback runs:

- `google_calendar.py:424` — `creds.refresh(Request())`. No timeout argument;
  `google.auth.transport.requests.Request.__call__` defaults to
  `timeout=120`, so this is bounded at **120 s per attempt**, not unbounded —
  but 120 s of frozen UI is indistinguishable from a hang to the user.
- `calendar_dialog.py:312` — `create_event`, which goes through `_with_retry`
  (`google_calendar.py:242-272`): 3 attempts at the 30 s transport timeout
  (`google_calendar.py:48`, applied at `:557`) with 1 s and 2 s backoff —
  **up to 93 s**.

Worst case for a non-interactive path: ~213 s of dead UI. There is no disabled
button, no status line, and no way to cancel: `calendar_dialog.py:307-308` sets
the label to "Creating calendar event…" and calls `self.update()` once, which
paints that text and then returns into the blocking call.

### GCH-F3 — the fallback the timeout would land in cannot work and blocks too

`google_calendar.py:481-518` catches any failure of `run_local_server` and falls
back to a manual code flow: `authorization_url` at `:493`, then
**`input("Enter the authorization code: ")` at `:497`**. Two problems:

1. `input()` on the Tk thread waits forever on a console the user is not looking
   at — and in a `--windowed` PyInstaller build `sys.stdin` is `None`, so it
   raises instead, which is the only reason this is not a second hang in the
   packaged app.
2. The flow it implements is Google's out-of-band (`oob`) copy-paste flow, which
   Google retired for Desktop clients in 2022. `run_local_server` also closes
   its server in a `finally` before raising, so the `redirect_uri` the pasted
   code would be exchanged against no longer exists. **This fallback cannot
   succeed.** It is not a capability the fix would be removing.

### GCH-F4 — the siblings (P5: the class, not the instance)

Every Google/network call reachable from the app, and what each lacks:

| # | Call site | Thread | Transport timeout | Retry/backoff | Unbounded wait? |
|---|---|---|---|---|---|
| 1 | `calendar_dialog.py:311` `GoogleCalendarManager()` | **Tk main** | n/a (OAuth) | none | **yes — `run_local_server`, `input()`** |
| 2 | `calendar_dialog.py:312` `create_event` | **Tk main** | 30 s | 3 × backoff | no (≤93 s) |
| 3 | `google_calendar.py:424` `creds.refresh(Request())` | caller's | 120 s (library default) | none | no (≤120 s) |
| 4 | `calendar_importer.py:101` `GoogleCalendarManager()` | worker (`settings_integrations.py:313`) and CLI | n/a | none | **yes — interactive on a worker** |
| 5 | `calendar_importer.py:109-117` `events().list().execute()` loop | worker | 30 s (inherited) | **none** | no |
| 6 | `gmail_importer.py:94, :97` `flow.run_local_server(port=0)` | worker (`settings_integrations.py:231`) and launchd | n/a | none | **yes — no `timeout_seconds`** |
| 7 | `gmail_importer.py:90` `creds.refresh(Request())` | worker | 120 s | none | no |
| 8 | `gmail_importer.py:182` `build("gmail", …, credentials=creds)` | worker | **none — no `AuthorizedHttp`** | **none** | **yes — a stalled socket never returns** |
| 9 | `gmail_importer.py:189, :200, :267` the Gmail calls | worker | none (see 8) | **none** | **yes (see 8)** |
| 10 | `plan.py:1839` export client (`allow_interactive=False`) | worker | 30 s | 3 × backoff | no — **the correct model** |
| 11 | `plan_commitments.py:378` / `plan_commitment_edits.py:284` (same client) | worker | 30 s | 3 × backoff | no — correct |
| 12 | `settings_integrations.py:215` `subprocess.run(launchd updater)` | **Tk main** | no `timeout=` | none | in principle, yes |

Rows 10 and 11 were hardened by the `CE`/`CIP` batches and their comments
(`plan.py:1830-1838`, `google_calendar.py:116-129`) name this exact failure.
What those batches did **not** do was go back to the dialog those comments point
at: `not_connected_message` (`calendar_dialog.py:62-66`) tells the user to
"connect once from an item's Add to Calendar dialog, which can open the
browser" — so the app deliberately concentrates every interactive sign-in into
the one place that does it on the Tk main thread with no timeout.

Rows 8 and 9 are the quietest: nothing in `gmail_importer` ever sets a socket
timeout, so a half-open connection to Gmail hangs the importer thread (and the
launchd run) with no ceiling at all.

### GCH-F5 — no false success to fix here

Checked for P6/P1 mislabelling on these paths and found none worth a criterion:
`_with_retry` reports exhausted retries as a failure, and
`calendar_dialog.py:356-364` already defers `destroy()` until after the DB
writes with a comment explaining why. The honest-status half of this area is
sound; the defect is purely "waits forever on the wrong thread".

---

## 2. Decisions

**D1 — one rule, stated once: a browser consent may only be opened by an
explicit user gesture, and every wait for one is bounded.**
Automatic or background work never signs in (the day export and the commitments
refresh already obey this, `plan.py:1839`). The gestures that may sign in are
the dialog's **Create Calendar Event**, Settings → **Run Calendar Import Now**
and Settings → **Run Gmail Import Now**.

**D2 — the dialog keeps the sign-in, and moves off the Tk thread.**
Rejected alternative: move sign-in to a new Settings "Connect Google Calendar"
button and make the dialog non-interactive. That is a bigger change (new
control, new copy, `not_connected_message` rewritten, USER_GUIDE section) and it
does not fix GCH-F2, because the event creation itself still blocks the Tk
thread. Running the existing flow on a worker with a poll fixes both, keeps the
documented workflow, and reuses a pattern this repo has already reviewed four
times.

**D3 — the worker does the database writes, not the Tk callback.**
The worker signs in, creates the event, writes the `ItemLink` and sets
`is_meeting`/`meeting_start_time`, using its own `DatabaseManager` opened from
`db_path` — the same shape as `calendar_exporter`/`plan.py:1911`. Reason: if the
user closes the dialog while the create is in flight, the event exists in
Google and its link must still reach the database. Leaving the writes in the Tk
poll would orphan the event on a dialog that is gone.

This means a new non-UI module, `src/getmoredone/calendar_item_events.py`, with
one function — `create_event_for_item(...)` — holding what
`calendar_dialog.create_event` does today between its validation and its
reporting. It is testable with a fake client and no Tk.

**It is an extraction, not a new feature** (scope check, 2026-12-08). The moved
code keeps its present behaviour exactly: one `ItemLink` of type
`google_calendar` labelled `Calendar: <title>`, `is_meeting` set,
`meeting_start_time` set from the chosen start, and the "Event created but no
link returned" case still writing nothing and reporting (see GCH-A7 in §6 — that
case leaves an event on the calendar the app does not know about, which is
pre-existing and deliberately not changed here). What does change is the
connection it writes through (D3) and the thread it runs on. `webbrowser.open`
on the created event stays on the Tk side with the rest of the reporting, where
it is today.

**D4 — closing the dialog mid-run is allowed, and does not cancel the work.**
Cancel stays enabled while a create runs; the Create button is disabled. The
worker finishes, writes, and exits; the item editor's refresh is driven by
`dialog.result`, so an early close means the link shows the next time the item
is opened rather than immediately. The alternative (disabling Cancel) recreates
the complaint — a window with no way out while something slow happens.

**D5 — the consent wait is bounded at 180 s, in one named constant.**
`OAUTH_CONSENT_TIMEOUT_SECONDS = 180` in `google_calendar.py`, passed as
`run_local_server(timeout_seconds=…)`. 180 s is long enough to pick an account
and click Allow, short enough that an abandoned consent clears itself. On
timeout `google-auth-oauthlib` raises `WSGITimeoutError`, which is reported as a
refusal the user can retry. Config, not code (global rule 7): the constant is
module-level and overridable by the same mechanism the other calendar constants
use — it is not a user setting, because no user should have to tune it.

**D6 — the dead manual-code fallback is deleted (GCH-F3), not bounded.**
Replaced by one raised `RuntimeError` naming what failed. Keeping it would mean
keeping `input()` on a GUI thread to serve a flow Google no longer accepts.

**D7 — `gmail_importer` gets the same two guards, no more.**
A bounded `run_local_server`, and a transport timeout on its `build()` via
`AuthorizedHttp` + `httplib2.Http(timeout=…)`, mirroring
`google_calendar._build_service`. Its missing retry/backoff and its missing
pagination are real and are filed as adjacent (§6), not fixed here: they are a
different failure family (a dropped page, an unretried blip) from the one this
batch is about, and `gmail_importer` has no test file to extend yet.

**D8 — the importers stay interactive, bounded.**
`calendar_importer` and `gmail_importer` are reached from explicit Settings
buttons, so D1 permits them to sign in; with D5 and D7 in place an interrupted
consent there ends in a status line instead of a stuck button. Making them
non-interactive would strand a user who has `credentials.json` but no token with
no way to connect Gmail at all.

---

## 3. Acceptance criteria → tests

New test files: `tests/test_calendar_oauth_bounds.py` (G1, G5),
`tests/test_calendar_item_events.py` (G3), and additions to
`tests/test_depth_work_block.py`'s dialog fixtures for the Tk-level criteria in
`tests/test_calendar_dialog_worker.py` (G2, G4).

### GCH-M1 — no OAuth wait is unbounded

| ID | Criterion | Test |
|---|---|---|
| GCH-M1.1 | `_authenticate` passes a positive `timeout_seconds` to `run_local_server`, equal to `OAUTH_CONSENT_TIMEOUT_SECONDS` | `test_calendar_oauth_bounds.py::test_gchm11_the_consent_wait_carries_a_timeout` |
| GCH-M1.2 | A consent that times out (`WSGITimeoutError`) leaves `__init__` raising a named, reportable error and **does not** reach `input()` | `::test_gchm12_an_abandoned_consent_is_reported_not_waited_on` |
| GCH-M1.3 | The manual authorization-code path is gone: no `input()` call survives in `google_calendar.py` (AST walk for a `Call` to `input`, exact count 0) | `::test_gchm13_no_console_prompt_remains` |
| GCH-M1.4 | `gmail_importer._load_creds` passes the same bounded `timeout_seconds` on both of its `run_local_server` calls | `::test_gchm14_the_gmail_consent_wait_is_bounded_on_both_paths` |
| GCH-M1.5 | The Gmail service is built on a transport carrying `REQUEST_TIMEOUT_SECONDS`, and `build` is given `http=`, not `credentials=` | `::test_gchm15_the_gmail_transport_carries_a_timeout` |

GCH-M1.3 is a source-text guard, which `AGENTS.md` permits only where no
behavioural check is practical: the behavioural half is GCH-M1.2 (the prompt is
not reached), and the count guard is what stops it being re-added. It walks the
AST and asserts an exact count of zero, not a floor.

### GCH-M2 — the dialog does nothing slow on the Tk thread

| ID | Criterion | Test |
|---|---|---|
| GCH-M2.1 | Pressing Create disables the Create button before anything fallible runs | `test_calendar_dialog_worker.py::test_gchm21_the_button_disables_before_the_work_starts` |
| GCH-M2.2 | Pressing Create starts a worker thread and returns; the client is built and the event created on that thread, never on the caller's | `::test_gchm22_the_create_runs_off_the_tk_thread` (the fake client records `threading.get_ident()` and the test asserts it differs from the test thread's) |
| GCH-M2.3 | Every pre-flight refusal — libraries missing, `credentials.json` missing, a validation error — re-enables the button and sets the error label, with no worker started | `::test_gchm23_each_refusal_gives_the_button_back` |
| GCH-M2.4 | The worker's result is collected by a Tk-thread poll; nothing in the worker touches a widget or calls `after` | `::test_gchm24_the_worker_touches_no_widget` (the worker is handed a sentinel label that fails the test if configured) |
| GCH-M2.5 | A worker that dies without a result ends in a reported failure, not a disabled button (mirrors `plan.py:2050-2062`'s double read) | `::test_gchm25_a_worker_that_vanishes_is_reported` |
| GCH-M2.6 | A timed-out consent reaches the dialog's error label as a sign-in failure the user can retry, and the dialog stays open | `::test_gchm26_an_abandoned_consent_reaches_the_error_label` |

### GCH-M3 — the event and its link are written once, by the worker

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.1 | `create_event_for_item` creates the event, writes one `ItemLink` of type `google_calendar`, and sets `is_meeting` and `meeting_start_time` on the item — asserted against the `tmp_path` database row, not a return value (P6) | `test_calendar_item_events.py::test_gchm31_the_link_and_the_meeting_flags_reach_the_database` |
| GCH-M3.2 | An event created with no `htmlLink` writes no link and reports a failure | `::test_gchm32_a_response_without_a_link_is_a_failure` |
| GCH-M3.3 | A client that raises writes nothing — no link, no `is_meeting` (checked on the row) | `::test_gchm33_a_failed_create_leaves_the_item_untouched` |
| GCH-M3.4 | The function opens and closes its own `DatabaseManager` from the path it is given, and the caller's connection is not used | `::test_gchm34_the_worker_owns_its_connection` |
| GCH-M3.5 | Closing the dialog before the worker finishes still leaves the link in the database (D3/D4) | `test_calendar_dialog_worker.py::test_gchm35_an_early_close_does_not_lose_the_link` |

### GCH-M4 — the browser opens only for a gesture

| ID | Criterion | Test |
|---|---|---|
| GCH-M4.1 | The dialog's client is interactive (it is a gesture), so the one sign-in surface is not silently closed off — the dialog-side pair to `test_cem346a` | `test_calendar_dialog_worker.py::test_gchm41_the_dialog_may_still_sign_in` |
| GCH-M4.2 | `plan.py::calendar_client` and the commitments refresh remain `allow_interactive=False` — unchanged, re-asserted so this batch cannot regress them | `::test_gchm42_background_paths_still_refuse_to_sign_in` |

### GCH-M5 — what the user is told

| ID | Criterion | Test |
|---|---|---|
| GCH-M5.1 | The timed-out-consent message names the sign-in as the thing that did not finish and says it can be retried; it is a module-level function, not an inline f-string (same reason as `missing_credentials_message`) | `test_calendar_oauth_bounds.py::test_gchm51_the_timeout_message_says_what_to_do` |
| GCH-M5.2 | `docs/USER_GUIDE.md` §6 and the Google Calendar section of `README.md`/`INSTALL.md` describe the bounded sign-in and the background create | verified by `tools/agents/check_docs_sync.py` over the batch's range, run by hand, plus the §5 walk |

---

## 4. What is NOT changing

- **The dialog's fields, buttons and labels.** No control is removed, renamed,
  hidden or moved (`docs/AGENT_UI_REGRESSION_POLICY.md`). Create and Cancel keep
  their text and their places; only their enabled/disabled behaviour during a
  run is new.
- **Where credentials and tokens live.** `~/.getmoredone/credentials.json`,
  `token.pickle`, `gmail_token.json` — untouched. No user has to re-connect
  because of this change.
- **`GoogleCalendarManager.__init__` still authenticates** (`CE-A3` stays
  filed). Reshaping the constructor would touch every caller; the fix needs it
  off the Tk thread, not lazy.
- **The day export, the commitments refresh and the week view.** Already correct
  (`plan.py`, `plan_commitments.py`, `plan_commitment_edits.py`); re-asserted by
  GCH-M4.2 and otherwise not edited.
- **The two importers' behaviour when they succeed.** Same items, same links,
  same stats. Only the waits get ceilings.
- **The thread-unsafe `label.after(0, …)` calls in
  `settings_integrations.py:245, :254, :340, :344`.** Real, pre-existing, and a
  different failure family — see §6.
- **`calendar_importer`'s missing retry and `gmail_importer`'s missing
  pagination.** §6.
- **The database.** Read and written only through `DatabaseManager`; no schema
  change, no migration, nothing hand-edited.

---

## 5. Manual walk (only the user can do this)

No test can watch a real browser consent. Each step says what to see.

Preparation: quit `/Applications/daVIPA.app` before any source launch (a source
launch exits silently while the packaged app holds the database lock).

1. **The reported bug, now survivable.** Move `~/.getmoredone/token.pickle`
   aside. Open an item → **📅 Schedule on Calendar** → fill the form → **Create
   Calendar Event**. A browser opens. **Close the tab without consenting.**
   Expect: the app stays responsive the whole time (other windows redraw, Cancel
   works), and within ~3 minutes the dialog's error label reads that signing in
   did not finish and can be tried again, with the Create button enabled.
2. **The same interruption, dismissed early.** Repeat step 1 and press **Cancel**
   while the browser is open. Expect: the dialog closes at once, the app stays
   responsive, nothing is created.
3. **The happy path.** Repeat step 1 and **consent**. Expect: the event appears
   on the real Google calendar at the right local time, a browser tab opens on
   it, the item's Links tab shows `Calendar: <title>`, and **Is Meeting** is
   ticked with the meeting time filled in.
4. **The happy path with an existing token.** Close and reopen the item, create
   a second event. Expect: no browser consent, the dialog does not freeze while
   it works, the event lands.
5. **An early close that still records.** Create an event and press **Cancel** in
   the second or two while it is being created. Expect: the event exists on the
   calendar, and reopening the item shows its link (D4 — it does not appear
   instantly in the already-open editor).
6. **The importers.** Settings → Integrations → **Run Calendar Import Now** with
   no token, and interrupt the consent. Expect: the status line reports the
   failed sign-in within ~3 minutes; the button and the screen stay usable. Then
   **Run Gmail Import Now** and interrupt it the same way, for the same result.
7. **Still restored.** Put the real `token.pickle` back, restart, and confirm the
   Plan day export and the commitments refresh still work.

Restore note: nothing in the walk deletes a token — step 1 moves it aside and
step 7 puts it back.

---

## 6. Adjacent issues found, not fixed

Each is real, none is what was asked for, and none is the same failure family as
an unbounded wait. To be added to `BACKLOG.md` as part of the batch.

- **GCH-A1 — `settings_integrations.py` calls Tk from a worker thread (medium).**
  `:245`, `:254`, `:340`, `:344` call `label.after(0, …)` from inside `work()`.
  `plan.py:1938-1945` documents why that is unsafe — `after` enters the Tcl
  interpreter from a second thread — and uses a Tk-thread poll instead. Both
  Settings importers should be converted to that pattern. Not in this batch: it
  is a rewrite of two handlers for a different defect, and this batch does not
  make it worse.
- **GCH-A2 — `gmail_importer` retries nothing (medium).** `:189`, `:200`, `:267`
  and `_get_or_create_label_id` call `.execute()` bare. A single 503 or wifi blip
  aborts the whole import (P5/P1). The fix is `google_calendar._with_retry`
  lifted into a shared helper both modules import.
- **GCH-A3 — `gmail_importer` reads one page of messages (low/medium, P2).**
  `:189` takes `resp["messages"]` and ignores `nextPageToken`, so a label with
  more than one page silently imports a prefix and says nothing about the rest.
- **GCH-A4 — `calendar_importer`'s event list is unretried and uncapped (low).**
  `:109-117` loops on `nextPageToken` with no page ceiling and no retry; it
  inherits the 30 s transport timeout and nothing else.
- **GCH-A5 — `settings_integrations.py:215` runs a subprocess on the Tk thread
  with no `timeout=` (low).** `tools/update_launchd_importer.py` is local and
  fast, so the exposure is small, but `check=False` with no ceiling is the same
  shape as the bug above it.
- **GCH-A6 — `google_calendar.py` is 980 lines (low).** Past the 700-line mark in
  `~/.claude/standards/file-maintainability.md`. This batch adds a constant and
  removes ~35 lines of dead fallback, so the direction is right; a split is its
  own change.
- **GCH-A7 — an event created without an `htmlLink` is orphaned (low).**
  `calendar_dialog.py:346-347` reports "Event created but no link returned" and
  writes nothing, so the event exists on the calendar with no link in the app
  and a retry books it twice. Preserved verbatim by this batch (D3's extraction
  is an extraction); the honest fix is to read the event back by the id the
  insert already carries (`_new_event_id`, `google_calendar.py:284`).
- **CE-A3 and CE-A4 remain filed and remain unfixed** — this batch does not
  change the constructor's meaning, and it does not unify the dialog's create
  with the day export (if anything D3 makes a later unification easier, since
  both would then write from a non-UI module).

---

## 7. Implementation order

1. `google_calendar.py` — the constant, the bounded `run_local_server`, the
   deleted manual fallback, the timeout message helper (GCH-M1.1-M1.3, M5.1).
   Nothing depends on the later steps.
2. `gmail_importer.py` — bounded consent, transport timeout (GCH-M1.4, M1.5).
3. New `calendar_item_events.py` — the create-and-link operation, lifted from
   the dialog (GCH-M3). Depends on 1 only for the error types.
4. `screens/calendar_dialog.py` — validation stays, the work moves to a worker
   with a poll (GCH-M2, M3.5, M4.1).
5. Tests, committed separately from `src/` (`AGENTS.md`: the ratio stays visible
   in `git log --stat`). Each new test mutation-checked against the verbatim
   original line.
6. Docs in the same change as the behaviour (`USER_GUIDE.md` §6 and the Plan
   export paragraph's claim about where sign-in happens, `README.md`,
   `INSTALL.md`), `BACKLOG.md` for §6, then
   `./venv/bin/python tools/agents/check_docs_sync.py` by hand.
7. Sweep: two warm passes at most, then a cold `learning-qa` pass over the whole
   diff including the fix commits. `/csdp` to finish.

Test commands, per the throttling rule — targeted files only:

```bash
GETMOREDONE_NO_MAPPED_WINDOWS=1 nice -n 19 taskpolicy -b ./venv/bin/python -m pytest tests/test_calendar_oauth_bounds.py tests/test_calendar_item_events.py tests/test_calendar_dialog_worker.py tests/test_google_calendar_export_calls.py tests/test_plan_screen_calendar_export.py tests/test_depth_work_block.py -q --timeout=120
```

---

## 8. Risks

- **The 180 s ceiling is a judgement call.** Too short and a slow account picker
  loses its consent; too long and an abandoned consent sits there. 180 s with a
  retryable failure message is the compromise, and the constant is one edit.
- **`WSGITimeoutError` subclasses `AttributeError`** in
  `google_auth_oauthlib.flow`. Any `except AttributeError` upstream of the
  sign-in would swallow it; the handling must name the class, not the base.
- **A worker that outlives the dialog.** D4 allows it. The worker touches no
  widget, holds its own database connection and is a daemon thread, so the worst
  case is a write that completes after the window is gone — which is the
  behaviour GCH-M3.5 asserts, not a leak.
- **`tests/test_ci_contract.py` asserts the mapped-window count** stated in
  `AGENTS.md`, counted by AST over the tests that take the `mapped_windows`
  fixture. The new dialog tests will not take it — they use the withdrawn root
  the existing dialog tests use — so the count should not move; the contract
  test is in the targeted run above, so it fails locally if it does.

---

## 9. The fix round (added 2026-12-08, after the sweep)

The cold `learning-qa` pass, a security pass and a correctness pass ran over
the three commits before the push. Four findings were real and are fixed here;
three were real and are filed instead, with the reason. The criteria below are
part of this spec, not a separate one: they are defects this batch introduced
or left, and they close in it.

### GCH-M1.6 — the import fallback is not unproven code

`WSGITimeoutError` is aliased to `AttributeError` when the library is too old
to have it. `timeout_seconds` is older than the class, so the ceiling still
applies on such a release and the timeout arrives as the plain `AttributeError`
raised by reading `last_request_uri` off a request that never came — which is
what the alias catches. Nothing exercised that arm.

| ID | Criterion | Test |
|---|---|---|
| GCH-M1.6 | the fallback arm reports a timeout, and assigns exactly `AttributeError` | `test_calendar_oauth_bounds.py::test_gchm16_the_import_fallback_still_reports_a_timeout`, `::test_gchm16a_the_fallback_is_the_base_class_the_library_derives_from`, `::test_gchm16b_the_fallback_assigns_the_librarys_own_base_class` |

The residual is unchanged and still a known cost: on a release without the
class, a genuine `AttributeError` from inside the flow is reported as a
timeout. It fails closed — no token, no service — so it is a wrong sentence,
not a wrong state. Raising the pin to the release that introduced the class
would remove it; that is a dependency decision and is filed (GCH-A11), not
taken here.

### GCH-M2.7 — a poll that cannot be scheduled is reported

`_schedule_create_poll` swallowed its own failure and asserted a cause it had
not checked ("the dialog is gone"). `_poll_create` is the only thing that
re-enables the Create button, so losing the schedule with the dialog still
open left it disabled with no code path able to revive it.

| ID | Criterion | Test |
|---|---|---|
| GCH-M2.7 | a schedule that raises re-enables the button and says so | `test_calendar_dialog_worker.py::test_gchm27_a_poll_that_cannot_be_scheduled_gives_the_button_back` |

### GCH-M3.6 — one create per item, across dialogs

`_create_running` is per dialog instance, and D4 allows closing the dialog
mid-create. So: Create, cancel while the worker sits in a consent, reopen the
item, Create again — two workers, two `create_event` calls, and
`_new_event_id` mints a fresh id per call, so the insert-idempotency guard
does not dedupe across them. Two events, two links, one item.

The claim is a module-level set under a lock keyed on `(database path, item
id)`, taken on the Tk thread before the worker exists so the second Create can
be refused by something that can say so, and released in the worker's
`finally`. The shape is `plan.py`'s `_claim_export`, which names the same
hazard for day exports; this dialog took that module's worker and poll and
left the claim behind.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.6 | a second create for the same item is refused, with no worker started and no call to the calendar | `test_calendar_dialog_worker.py::test_gchm36_a_second_dialog_cannot_create_the_same_event` |
| GCH-M3.6a | the slot is per item and per database, and comes back when the create finishes | `test_calendar_item_events.py::test_gchm36_a_second_claim_on_the_same_item_is_refused`, `::test_gchm36a_the_slot_is_per_item_and_per_database`, `test_calendar_dialog_worker.py::test_gchm36a_the_slot_comes_back_when_the_create_finishes` |
| GCH-M3.6b | a create that never starts a worker gives the slot back | `test_calendar_item_events.py::test_gchm36b_the_context_manager_gives_the_slot_back_on_a_failure`, `test_calendar_dialog_worker.py::test_gchm36b_a_refused_create_does_not_consume_the_slot` |

### GCH-M3.7 — Google has the event and this database does not

`create_event_for_item` did three effects in sequence with no transaction: the
remote insert, the `ItemLink`, the item's flags. A failure in either write
reached the dialog as "Unexpected error", which says nothing about the event
that now exists, so the user retried and booked the meeting twice. The batch's
own `test_gchm33` could not catch it: its client raises on entry, so nothing
had been written and every assertion passed over the bug.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.7 | a write that fails after the insert raises `EventRecordFailed`, carrying the link and saying not to retry | `test_calendar_item_events.py::test_gchm37_a_write_that_fails_after_the_event_says_do_not_retry` |
| GCH-M3.7a | the link and the flags are one transaction, so neither is left without the other | `::test_gchm37a_a_half_written_record_is_rolled_back` |

`EventLinkMissing` — an event created with no `htmlLink` — is still the one
half-done state with no record written and no link to show; that is GCH-A7 and
is unchanged.

### GCH-M3.8 — a create that lands after the dialog closed

The regression this batch introduced. Before the thread move the Tk thread was
inside `create_event`, so `wait_window()` could not return until the dialog
had set `result` and the editor had re-synced its widgets. Now the dialog can
close with `result` still None while the worker runs on; the worker writes
`is_meeting` true, and `build_item_from_form` (`item_editor_form.py:64`)
writes the editor's stale `is_meeting_var` — false — on the next Save. The row
ends with a `google_calendar` link, a populated `meeting_start_time`, and
`is_meeting` 0, and the new link stays invisible until the editor is reopened.

Two changes close it. The poll is scheduled on the parent rather than on the
dialog, and `destroy` no longer cancels it — **a reversal of this batch's
first version**, where cancelling it was what lost the news. And the dialog
takes an `on_create_finished(url, message)` callback, which the item editor
answers by re-reading the row and re-syncing the widgets through one method
both paths now share.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.8 | the poll outlives the dialog, is hosted on the parent, and reports a landed create to the opener | `test_calendar_dialog_worker.py::test_gchm38_a_create_landing_after_the_close_reaches_the_opener`, `::test_gchm35b_destroy_leaves_the_poll_running`, `::test_gchm35c_the_poll_is_scheduled_on_the_parent` |
| GCH-M3.8a | a failure that lands after the close reaches the opener too, and touches no widget of the closed dialog | `::test_gchm38a_a_failure_after_the_close_reaches_the_opener_too`, `::test_gchm35a_the_poll_of_a_closed_dialog_touches_no_widget` |
| GCH-M3.8b | the editor re-reads the row, re-syncs the checkbox and the time, shows a landed failure, and writes to nothing when it is closed or the row is gone | `test_item_editor_calendar_landing.py::test_gchm38a_a_landed_create_refreshes_the_editor`, `::test_gchm38b_a_landed_failure_reaches_the_error_label`, `::test_gchm38c_a_closed_editor_is_not_written_to`, `::test_gchm38d_a_deleted_row_is_reported_not_assumed` |

### Found by the sweep, filed rather than fixed

`GCH-A9` (the Gmail consent has a ceiling but no `allow_interactive`, so an
unattended run opens a browser and burns the ceiling), `GCH-A10` (every Create
runs the whole migration pass on a fresh worker connection, with SQLite's
5-second lock default) and `GCH-A11` (the `google-auth-oauthlib` floor). All
three are in `BACKLOG.md` with their reasons. None is a regression from this
batch: A9 and A10 are improvements that stopped at the edge of the approved
scope, and A11 is a dependency decision.

## 10. The second fix round (added 2026-12-08, after the re-sweep)

The fix commits of §9 went back through a cold pass — a fix commit is the
least-reviewed code in any change, written last and in the most anchored
state. Eight findings, three of them high, all three in the record path §9 had
just added. Five fixed here, one filed, one dropped.

### GCH-M3.10 — the create writes only what it owns

`create_event_for_item` read the item, called Google, then wrote that
pre-call object back. `update_action_item` is a **full-object save** — every
column comes from the object it is handed — and the remote half of this
function can take a 30-second transport plus its backoff. D4 invites the user
to close the dialog and carry on working, so a title or a description they
edited and saved in that window was silently reverted to what it was when the
dialog opened.

This is the mirror of GCH-M3.8: that fixed the editor's stale copy, and left
the worker's. The record is now a helper, `_record_event`, which re-reads the
row **inside** its transaction and sets only `is_meeting` and
`meeting_start_time`.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.10 | an edit saved during a create survives it; the two meeting fields still land | `test_calendar_item_events.py::test_gchm310_a_concurrent_edit_is_not_reverted` |

### GCH-M3.9 — a locked database is transient, not terminal

The §9 record block was `except Exception`, and the sentence it raises is a
permanent verdict: the event is on your calendar, do not create it again. A
`sqlite3.OperationalError: database is locked` reached it — the running app
holds the other connection, `sqlite3.connect` passes no `timeout=` so the
ceiling is SQLite's 5-second default, and GCH-A10 means the worker's own
connection runs the migration pass — and a lock that clears in a second became
an instruction to go and tidy up a calendar by hand (P1).

Three attempts, 0.5s doubling, then the honest failure. Only the lock family
is retried: a deleted row and a disk error do not improve by being asked
again, and the user is sitting in front of the dialog.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.9 | a lock that clears is retried, with backoff, and the row lands | `test_calendar_item_events.py::test_gchm39_a_locked_database_is_retried_before_it_is_terminal` |
| GCH-M3.9a | a lock that never clears is still bounded, and then terminal | `::test_gchm39a_a_lock_that_never_clears_is_terminal_in_the_end` |
| GCH-M3.9b | a failure that cannot clear is not retried at all | `::test_gchm39b_a_failure_that_cannot_clear_is_not_retried` |

### GCH-M3.11 — the orphan event outlives the widgets

Nothing in the chain logged. The URL of an event Google had accepted and this
database had not recorded existed only as the text of a label, in a dialog the
user is invited to close, reported through a callback into an editor that may
itself be gone. Every teardown path lost it, and with it the only name for a
meeting that exists (P2).

Three lines, each on the thread that has the fact: the worker logs the created
URL inside the `try` that recorded the result, before the Tk hand-off;
`create_event_for_item` logs the unrecorded event before raising; and
`_tell_opener`'s guard — which must stay, because a reporting bug must not be
painted as a failed create — now logs the traceback instead of passing.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.11 | an event that could not be recorded reaches the log with its URL and item id | `test_calendar_item_events.py::test_gchm311_an_event_that_could_not_be_recorded_is_logged` |
| GCH-M3.11a | the worker logs the URL of every event it creates | `test_calendar_dialog_worker.py::test_gchm311a_the_worker_logs_the_event_it_created` |
| GCH-M3.11b | a callback that raises is logged with its traceback, not swallowed | `::test_gchm311b_a_broken_opener_is_logged_rather_than_swallowed` |
| GCH-M3.8c | the orphan event's sentence reaches the opener whole, through the real chain | `::test_gchm38b_a_record_failure_carries_its_link_to_the_opener` |

### GCH-M3.6 (extended) — the claim is inside the block that frees it

The claim was taken four statements above the `try` whose `finally` releases
it, and two of those statements write to widgets. A `TclError` from either — a
dialog torn down as the click lands — held the item's slot **for the life of
the process**, and no later Create on that item could start. The claim is now
the first statement inside that `try`, with a `claimed` flag so a create
refused for want of the slot does not release one it never held.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.6c | a widget failure before the worker exists frees the item's slot | `test_calendar_dialog_worker.py::test_gchm36c_a_widget_failure_before_the_worker_frees_the_slot` |

### Dead code, removed

`claimed_item_event` and `CreateAlreadyRunning` were written for a caller that
never materialised: the dialog claims and releases directly, because the
refusal has to be a label and not an exception. Both are deleted, and the two
tests that exercised them go with them. `already_running_message` is still the
dialog's sentence and keeps a test of its own.

### Filed rather than fixed

`GCH-A12` — `plan.py::_schedule_export_poll` swallows exactly the failure
GCH-M2.7 declared unacceptable, leaving the Export button disabled with
nothing said. It is the same defect in another screen, so it goes to
`BACKLOG.md` as one line rather than into this batch.

### Dropped below the bar

`update_action_item` returns a value that `_record_event` discards, so a
week-boundary collision inside it would be a partial save reported as a whole
one. Real, but it needs the collision *and* the create in the same second, and
the row it would leave is the one this path already writes. Noted here, not
filed.

## 11. The third round (added 2026-12-08, after running the thing)

Two steps produced this round: a cold pass over §10's fix commits with a
test-quality and UI-contract lens, and the `/csdp` step that asks whether the
program was actually run rather than only reviewed. The second found the worst
defect in the whole batch, and the two agree on it independently.

### GCH-M3.12 — a log with no handler records nothing

`run.py` and `app.py` configure no logging at all. Every module in this
application that keeps a record owns its logger and attaches a handler —
`weekly_tactic_logging.get_weekly_tactic_logger`, `gmail_importer.get_logger`,
`item_editor._get_weekly_debug_logger`. GCH-M3.11 used a bare
`logging.getLogger(__name__)`, so in the running app its `info` line was
discarded at the root's default level and its `error` line fell through to
`logging.lastResort`, which writes to stderr — and a packaged `.app` has none.

So the durable record GCH-M3.11 claims did not exist. The tests passed because
`caplog` manufactures the level and the handler that production lacks: the
textbook shape of a green test over a line that does nothing. Both modules now
go through one owner, `calendar_item_events.get_calendar_event_logger`, which
writes `calendar_events.log` into the application data folder with
`propagate = False`, and the tests read **the file** rather than a captured
record.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.12 | the logger has its own handler, at INFO, writing to the data folder, not propagating, and built once | `test_calendar_item_events.py::test_gchm312_the_logger_writes_somewhere_that_outlives_the_process` |

GCH-M3.11, GCH-M3.11a and GCH-M3.11b now assert on the file's contents, and
`item=<id>` exactly rather than the id as a substring — the cold pass noticed
that a one-row `tmp_path` database makes the id `1`, which is already inside
`…eid=evt-1`, so the assertion could not fail.

### GCH-M3.9c — the lock at the commit, not only at the first write

The §10 lock tests fail `add_item_link`, before any row exists, where a retry
is trivially safe. The lock the running app actually causes surfaces at
`force_commit` — `db_manager.transaction`'s `else` arm — after the insert and
the update have run, which is the one shape where retrying could leave two
`google_calendar` links on the item. `transaction` rolls back before
re-raising, so it is safe; nothing said so.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.9c | a lock at the commit is retried and leaves exactly one link | `test_calendar_item_events.py::test_gchm39c_a_lock_at_the_commit_does_not_duplicate_the_link` |

### GCH-M3.6d — a refusal must not free the claim it was refused by

`test_gchm36c` covers one half of the `claimed` flag. The other half had no
test at all: dropping `claimed` from the release — `if not started:` — stayed
green, because `release_item_event` uses `set.discard` and a release of a slot
you do not hold says nothing. The refused Create would then hand back the
*holder's* slot, and the next press would start a second worker over the
first: the double booking GCH-M3.6 exists to prevent, reintroduced by its own
guard.

| ID | Criterion | Test |
|---|---|---|
| GCH-M3.6d | a refused create leaves the holder's claim in place, and a second press is refused too | `test_calendar_dialog_worker.py::test_gchm36d_a_refused_create_leaves_the_holders_slot_alone` |

### What the cold pass found and this round did not change

`test_gchm38b` — the end-to-end record failure — passes with every `src/`
change of §10 reverted: its stand-in raises `RuntimeError`, which the new loop
sends straight to its terminal branch and out through an unchanged dialog
chain. It is good coverage of GCH-M3.7's chain and it is not coverage of §10,
so `spec_coverage.md` now says that rather than listing it as a criterion of
this round.

The UI-contract half found nothing: no user-visible string is removed, renamed
or reworded in §10 or §11, no path leaves the Create button disabled with
nothing able to re-enable it, and `on_create_finished`'s contract with the item
editor is unchanged.

### Dropped below the bar, named rather than filed

Six low findings, all in code or tests this batch wrote: the unreachable
`ItemMissing` string inside `_record_event` (it is wrapped into
`EventRecordFailed`, so it is a log string shaped like a user-facing one);
`monkeypatch.setattr(cie.time, "sleep", …)` patching the shared module rather
than a local alias; two backoff literals where the constant would do;
`test_gchm36c`'s weaker-than-its-docstring assertion on the button writes;
`test_gchm311a` not asserting the *thread* its docstring names; and a slot
assertion in the message-wording test that the autouse fixture already
guarantees. None changes behaviour, and `effort-budget.md` says a batch stops
rather than grinding these down.
