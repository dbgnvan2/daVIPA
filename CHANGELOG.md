# Changelog

All notable changes to GetMoreDone are recorded here.

This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
conventions and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.13] - 2026-12-28

### Added

- **A Category can move to another SubSegment** in the same Segment, from its
  editor. Its projects, plan elements and action items go with it.
- **SubSegment and Category dropdowns in the project editor.** Pick a
  SubSegment to list only its Categories, or change just the Category. The
  Annual Plan Element is filled in for you.

### Changed

- **Action items follow their project to a new Category.** Items filed
  elsewhere stay, and so do items under a Weekly Tactic; the notice line says
  how many of those stayed.

### Fixed

- **Setting a project on an action item could look like a hang.** The Yes/No
  question could open behind the Set Project window. That window now closes first.
- **Some small dialogs cut off their buttons,** the Delete confirmation among
  them. Delete, Cannot Delete, Day Settings, Rename Group/Category and the
  segment delete warning now size themselves to their contents.

## [0.3.12] - 2026-12-28

### Added

- **Deleting a project asks about its action items.** Delete them with the
  project, or detach them so they stay in their Category with no project.

### Changed

- **The Project Board no longer creates projects when it opens.** A new
  Category still gets a starter project; once you delete it, it stays deleted.

### Fixed

- **A deleted project came straight back** when it was the only one in its
  Category, so the trash can seemed to do nothing.
- **An action item with a time block on the Plan could not be deleted.** Its
  time blocks are now removed with it.
- **Deleting a Weekly Tactic could stop part-way without a message** when it, or
  an item under it, had a time block on the Plan. The delete now takes the time
  blocks too, and a failed delete changes nothing and says so. Deletes in the
  planning hub take the time blocks as well.
- **Removing an Annual Plan Element from a quarter or month did not say it
  deletes action items.** The prompt now gives the number.
- **A refused delete in the planning hub showed nothing.** The status
  line now says it failed. A TL Vision that still has Annual Visions is refused before
  the confirmation, which used to list records it would not delete.

## [0.3.11] - 2026-12-26

### Added

- **The Project Board has three levels: SubSegments, Categories and Projects.**
  Double-click a card to go down a level; the path beside the filters goes back
  up. Projects can be filtered by SubSegment and Category, and the board
  reopens at the level and filters last used.
- **SubSegment and Category cards** show their project count, description and
  vision text, and can be ranked by dragging. Selecting one lists its projects
  with their action items. Groups can be added, edited and deleted here.
- **One New button beside the filters** adds whatever the level shows. A new
  project starts under the Category you have filtered to.
- **Put off** on the item editor's Dates tab counts how often, and by how many
  days, an item's Start Date has moved. It turns yellow at 3 and red at 5; the
  limits and colors are in Settings.
- **A priority slider on the Dates tab** sets Importance and Urgency together.

### Changed

- **Item editor layout.** Depth and Work Block are pick lists in the Action
  Plan block. Orig. Week is read-only on the Dates tab, and Done shows only on
  a completed item. The Parent line, the Planned Minutes box and the Scheduled
  Meeting box are gone; stored values are kept, and Show Related opens a parent.
- **A SubSegment or Category with projects or action items cannot be deleted.**
  A starter project you never changed is deleted with its Category.
- **One starter project per Category,** not one for each plan year. Its title
  follows a rename of the group.
- **A dropped project card takes the place of the one it is dropped on.**

### Fixed

- **Deleting a Segment could delete the SubSegments under it.** It is now
  refused while any exist, and Settings asks before deleting.
- **Dragging a project no longer reorders projects hidden by a filter.**
- **A duplicate SubSegment or Category name is refused** instead of writing over
  the existing record.
- **Today's confetti never appeared.** It now falls over the list for 3 seconds,
  and "every N" counts every item you tick.
- **Background work no longer frees window parts off the main thread,** and a
  failed Settings import reports its error.

## [0.3.10] - 2026-12-08

### Fixed — an interrupted calendar sign-in no longer freezes the app (2026-12-08)

- **Adding a calendar event to an item could hang the whole application.** The
  Create button ran the Google sign-in on the Tk thread, and
  `flow.run_local_server` was called with no timeout, so a consent tab the user
  closed left the event loop waiting for a redirect that never came — every
  window dead until the app was force-quit. Every sign-in path in the app now
  waits three minutes at most and reports running out of it: *"Google sign-in
  was not completed, so nothing was created"*, with the button back and the form
  still filled in (`GCH-M1`, `GCH-M5`).
- **The create itself runs in the background.** Building the client and calling
  Google happen on a worker thread with a Tk-thread poll, so the app stays
  usable even when Google is slow — previously a refresh and three retries could
  block the interface for minutes with no way to cancel (`GCH-M2`). Cancel stays
  available during a create and no longer risks the event: the worker writes the
  link through its own database connection, so an event Google has accepted is
  recorded whether or not the dialog is still open, and the item editor behind
  it catches up on its own when the create lands rather than writing a stale
  Scheduled Meeting box back over it (`GCH-M3`).
- **Only one calendar event is created per item at a time.** Cancelling a create
  that was still waiting on the sign-in and starting another used to put the
  same meeting on the calendar twice; the second is now refused with a sentence
  saying why (`GCH-M3.6`). And a create that Google accepted but this app could
  not record now says so, with the link, and tells you not to retry, instead of
  reporting a flat failure over an event that exists (`GCH-M3.7`).
- **Work you save while a calendar event is being created is no longer lost.**
  The create wrote back the copy of the item it had read before calling Google,
  so a title or description edited and saved in that window — seconds, or
  longer on a slow connection — was silently reverted. It now re-reads the row
  and touches only the two meeting fields it owns (`GCH-M3.10`).
- **A busy database no longer turns into a false alarm.** If the app held the
  database at the moment the event was recorded, the create reported that the
  event existed unrecorded and told you not to try again. It now waits and
  retries before saying that, and every created event's link is written to
  `calendar_events.log` in the application data folder either way, so it can be
  found after the dialog is gone (`GCH-M3.9`, `GCH-M3.11`, `GCH-M3.12`).
- **The Gmail importer's calls had no socket timeout at all**, so a half-open
  connection hung the importer thread and the scheduled run with no ceiling. Its
  service is now built on a timed-out transport, and both of its sign-in paths
  share the bounded consent (`GCH-M1.4`, `GCH-M1.5`).
- **Removed:** the copy-and-paste authorization-code fallback. It was Google's
  out-of-band flow, retired for Desktop clients in 2022, and it could not have
  worked — it also ended in `input()`, a second unbounded wait, on a console a
  double-clicked app does not have (`GCH-M1.3`).


## [0.3.9] - 2026-12-07

### Changed — the Hierarchical tree is ordered by date (2026-12-07)

- **Each level of the tree now reads earliest date first.** The roots came
  back in `priority_score` order, so an item starting today or earlier sat
  wherever its score put it among a hundred roots and read as missing from the
  view. The roots, the children under a root and the flat search results all
  take one key now: Start date, falling back to Due date, with dateless items
  last and priority breaking ties (`HSD-M1`, `HSD-M4`, `HSD-M6`). No filter
  changed -- every item the view drew before, it still draws.
- **Open work leads, whatever the dates say.** A completed or canceled item
  keeps the dates it had, and those dates are almost always in the past, so
  ordering on the date alone would have put every open item below every
  completed one on the **all** filter -- and below a completed sibling among a
  parent's children even on the default **open** filter, because the child
  reader takes no status filter. Anything not open now sorts after everything
  that is (`HSD-M9`).
- **A mistyped date no longer leads the tree.** Nothing on the write path
  enforces the date format, so a value like `12/07/2026` can be stored; it
  used to sort above every real date. It now sorts with the undated items and
  writes a warning naming the item (`HSD-M10`).
- `get_root_items` and `get_children` are untouched, so the other six screens
  reading them see no change (`HSD-M7`).

### Added — a status filter on the Set Parent picker (2026-12-07)

- **Set Parent now opens on open items only, and has a Status box.** The
  picker listed completed and canceled items as candidate parents and offered
  no way to exclude them, because it asked the database for every item of
  every status. It now opens filtered to **open**, with **completed**,
  **canceled** and **all** on the box beside the search field; the two filters
  compose, and an empty list says which of them emptied it (`SPF-M1`,
  `SPF-M5`, `SPF-M7`).

## [0.3.8] - 2026-12-07

### Added — a calendar on the date editors (2026-12-07)

- **The Edit Start Date and Edit Due Date editors have a 📅 button.** It opens a
  month calendar with `‹` `›` month navigation, so a date the **From today**
  offsets do not reach no longer has to be counted out or typed. The chosen day
  is highlighted, today is marked, and the week starts on your **first day of
  week** setting. Clicking a day fills the field; **Save** still commits and a
  dismissal still discards (`IDC-M1`, `IDC-M3`).
- One calendar, not two. The month grid was private to the date-picker widget
  used by Plan and the VSP week editors; it is now `MonthCalendarPopup` and both
  surfaces draw it. The picker's interface is unchanged (`IDC-M2`).

### Fixed — a Weekly Tactic's week moves from wherever you change it (2026-12-07)

- **Saving a new Start date on a Weekly Tactic in the Item Editor did not move
  the tactic's week.** The item's own dates moved; the week it belonged to did
  not, so the Vision Planning Hub and the Set Wk Tactic label went on showing
  the week it had left. Changing the Start date from a list row did move the
  week. The same gesture now persists the same way from either surface
  (`WAS-M1`).
- **Moving a Weekly Tactic onto a week its Annual Plan Element already has a
  tactic in used to fail halfway.** The week range moved to the new week while
  every tactic stayed in the old one, and the error went to the log with no
  message on screen. It is now refused cleanly, with both tactics left where
  they were and the week range untouched (`WAS-M2`).
- **A Weekly Tactic rescheduled to a mid-week date was stored on that date**
  instead of snapping to its week start, which is what every other path does.
  It snaps now, and the reschedule history records where it actually landed
  rather than what was asked for (`WAS-M3`).
- **The Item Editor no longer says "✓ Saved" over a week it could not move.**
  The editor threw away the answer to its own save, wrote "Saved" and closed,
  so a refused week looked exactly like a successful one. It now shows the
  reason and stays open (`WAS-M2.12`).
- **A refusal now names the right plan element.** Tactics that share a week
  move together, so the move can be blocked by a tactic in somebody else's
  Annual Plan Element. The message said "this Annual Plan Element" either way,
  which sent you to check a week that was free. There are two messages now
  (`WAS-M2.9`).

### Fixed — closing a dialog no longer destroys what it was editing (2026-12-05)

- **Dismissing the Start or Due date editor with the window's close button
  cleared the date.** Only the Cancel button cancelled; the close button was
  read as "Clear", so the date was wiped — and from a list screen that was
  written to the item straight away, with a reschedule-history entry saying you
  had cleared it, and no undo. Closing the window now does exactly what Cancel
  does, on every surface that opens it. Found by the review sweep on the change
  below, before it shipped.
- **Closing the Priority Factors popup the same way raised an error and did
  nothing.** The Cancel button cancelled; the window's close button fell
  through into code that expected an answer, so the item's priority was left
  unchanged with no message — the failure went to the log. Closing the window
  now cancels, like the button (`ESD-A1`).

### Added — longer date offsets, and the Start Date editor in the Item Editor (2026-12-05)

- **The From today row now goes out to 90 days**: `+1 +2 +3 +4 +5 +6 +7 +10
  +14 +21 +30 +60 +90`. One shared ladder, so the four new offsets appear on
  both the Start and Due editors on Today, Upcoming and All Items. They are
  weekend-aware like the existing ones. The dialog was widened to fit them.
- **The Item Editor's Start field has a 📅 button** beside `-`, `+` and `T`.
  It opens the same **Edit Start Date** editor you get by clicking a Start
  cell on a list screen, so the long offsets are available while editing an
  item. What you pick goes into the field rather than straight to the item:
  the editor's **Cancel** discards it, **Save** commits it. Picking a date
  pulls a blank or earlier Due up to it, exactly as typing one does. Nothing
  was removed from that row — the field is still typable and all three
  existing buttons still work.

### Fixed — Set Parent opens with its list of items (2026-12-05)

- **The Set Parent picker showed nothing to pick.** It opened with its title,
  the "Select Parent for: ..." line and Cancel, and an empty list below —
  no items and no Clear Parent row. The dialog was reading a colour it had
  never looked up, which stopped it the moment it began drawing rows, after
  the header it had already drawn. Its sibling, Show Related, looked the
  colour up and was unaffected.

### Added — Set Parent has a search box (2026-12-05)

- **Type in **Search items...** to narrow the Set Parent list.** It matches
  anywhere in an item's Immediate Step or Who, ignoring case, and the list
  redraws on each keystroke. Clearing the box brings the whole list back, and
  **Clear Parent** is always on offer whatever you have typed. A search that
  matches nothing says so, rather than claiming there are no items to pick.

## [0.3.7] - 2026-12-03

### Added — Description and Next Action can be resized and popped out (2026-12-03)

- **The divider between Description and Next Action on Edit Action Item can be
  dragged**, and where you leave it is where it opens next time. Neither box
  can be dragged shut: each keeps a minimum height.
- **Either field can be popped out into its own resizable window**, with a Pop
  Out button on the field's label row, for reading and editing something longer
  than the panel. The pop-out writes nothing to the database on its own — the
  text goes back into the editor as you type, and the editor saves it — and its
  size is remembered for the next one you open. While a field is popped out its
  inline box is read-only, so there is only ever one editable copy.
- **Closing the editor any way closes its pop-outs first**, so the text you
  typed in one reaches the item and the size you dragged it to is kept. That
  covers Cancel, Save, View Parent, Set Wk Tactic, Set Parent and quitting the
  app.

### Fixed — the test suite runs green again (2026-11-18)

- **Twelve failing tests, eleven of them stale premises in the tests
  themselves.** `main` had been
  red since 2026-11-14, through 21 CI runs and the v0.3.5 and v0.3.6 releases.
  Four causes: four VSP tabs' test stubs still modelled the notice line as it
  was before `set_status` became its one writer; the ancestry cap in
  `report_on` was an unnamed literal `20`, which the screens' own guard against
  that literal caught; two toolbar tests still aimed at `one_row_px()` after the
  wrap threshold moved to `min_one_row_px()`; and two week-pane tests asserted a
  premise they took from the platform's font metrics, so they passed on a Mac
  and had never once passed in CI. Only the literal `20` was a defect in the
  app, and a trivial one: the cap it set was already the intended one.
  The three test-side causes are now derived or forced rather than assumed, so
  no premise reads the platform's font metrics. Verified on macOS with the
  on-screen window tests enabled, over the eight test files this batch touches
  or affects: 479 passed, 1 skipped. That is those files, not the suite — the
  suite runs on Linux in CI, which is what confirms the two forced premises
  there.

## [0.3.6] - 2026-11-17

### Fixed — the Mac app says which version it is (2026-11-17)

- **An installed daVIPA now carries its own version number.** Get Info on the
  app, or Finder's Version column, read 0.0.0 on every build ever published,
  because the build was never given one. It is now taken from this file's
  newest released heading. A build already on your Mac keeps the number it was
  given; this shows up in the next release. **The Windows build is unchanged**
  and still reports no version — that needs a different mechanism and is
  filed as `VER-A1`.
- **A release now stops if the version does not agree with itself.** Before
  building, and again on the built bundle, the release checks that the tag, this
  file's newest heading and the package's own `__version__` all name the same
  version, and fails if they do not. The check on the finished bundle is the
  point: the 0.0.0 defect survived every release because nothing ever read what
  the build produced. A mistyped heading in this file stops the release too,
  rather than quietly labelling the build with the release below it.

## [0.3.5] - 2026-11-17

### Changed — the app tells you things on the screen, not in a dialog (2026-11-16)

- **Every message the app shows you now appears on the screen's own status
  line** instead of an operating-system dialog that took focus and had to be
  dismissed. All 89 of those dialogs are gone; the two left are for failures
  that happen before there is a window to write on. Colour is the kind — red an
  error, amber a refusal, green or blue something that worked, grey a plain
  statement. A green or blue message clears itself after about six seconds; a
  red or amber one stays until the screen has something else to say, because it
  is usually telling you that what you wanted did not happen. A dialog that
  reports and then closes writes to the screen behind it, so the message does
  not go with it. **Questions are unchanged** — anything that needs your answer
  still opens in front of what it belongs to and still waits. Today, Upcoming,
  All Items, Hierarchical and Completed gained a status line of their own: a
  refused week used to arrive as a dialog on those screens and now has
  somewhere to land. How long a self-clearing message stays is
  `notice_dismiss_ms` in your settings file. (MOD-M1 to M4)
- **The Contacts screen and the APE Week Actions panel were reporting to
  nobody.** Found by the pre-push review: adding, editing, deleting or
  deactivating a contact from the Contacts tab said nothing at all, and so did
  the refusal when you pressed Add Action Item on the Week Actions panel with
  no tactic selected. Both have a status line now.
- **A message that tells you to do something no longer clears itself.** Three
  were wrong to time out: the one asking you to export a day again so a stale
  Google Calendar event goes away, the Clear Day summary that says how many
  blocks it left in place, and the calendar export summary. The year-rollover
  notice — the one that says new planning rows were created blank and need
  your words — also stays now, because nothing else in the app will ever ask
  again. Plain confirmations still clear after six seconds.
- **The Weekly Items, APE Assignment, APE by Month and Annual Vision screens
  share one line between their own summaries and their messages**, and a
  summary written after an error used to keep the error's red. It takes the
  right colour now, and a failed Remove on the two APE screens is red or amber
  rather than whatever came before it.
- **Booking a calendar event, and creating or linking an Obsidian note, no
  longer report a failure for work that succeeded.** Found by the second
  review pass. All three closed their dialog inside the block that catches
  errors, so anything that went wrong while the window was closing — or while
  the list behind it refreshed — was reported as "Unexpected error" or
  "Error: ..." on a dialog already on its way out: invisible, and about work
  that had actually gone through. The event was booked, the note written, the
  link saved. Pressing the button again because nothing seemed to happen
  booked the meeting twice or added a second link.

### Changed — one set of resize principles for every list (2026-11-16)

- **Every listing of action items now starts from the same column widths**
  and shares a change in width the same way, so Today, Upcoming, All Items,
  Hierarchical, Completed, a project's Action Items and the Scheduler look
  and feel like one list. Title 260, Segment / SubSegment / Category 150,
  Who 110, any date 110, Status 90, Est. Time 60. Seven of the ten column
  kinds had carried two or three different defaults; the Scheduler also had
  its own floor (fixed, ignoring the row-font setting) and its own maximum
  (10000 px, where the others pinned at 800). A column shape you have
  dragged is stored as a weight and still wins over these, so only an
  install that has never dragged a divider opens at new widths.
  (LRP-M4 to M9; `docs/list_resize_principles.md`)
- **The filter boxes resize with their toolbar** — Who, Status, Segment,
  SubSegment and Project on Upcoming, All Items, Hierarchical, Completed and
  the Scheduler. Each takes a share of the toolbar's change in proportion to
  its own width, down to 90 px and up to twice its starting width; the
  `Next N days` / `Last N days` selectors keep their size. A toolbar now
  wraps to a second row only once every filter is at its minimum, so the
  search box gives up width first, then the filters, then the row wraps.
  (LRP-M10, LRP-M11)
- **A wrapped toolbar row is left-justified**, reading left to right under
  the first row instead of being pushed to the right-hand edge. (LRP-M1)
- A Scheduler that had never had a divider dragged kept opening at its old
  Title width, because `drag_schedule_title_col_width` — a setting nothing
  writes any more, and which the Plan screen reads for its own title column
  — was taken as a stored width even when it held nothing but its default.
  The Scheduler now takes the shared default in that case, and the Plan
  screen is untouched.

### Removed — six buttons off the Project Board's right panel (2026-11-16)

- Create Action Item, Link Action Item, Edit Project, Create Note, Link Note
  and Open Notes are gone from the toolbar above a project's Action Items;
  Bulk Edit and Set Active stay. Four had another route on screen already
  (the tile's pencil and 📄 icons, and each note row's own Open). Create and
  Link Action Item did not: an item reaches a project through the **Project**
  field in the item editor, and the Link Action Items dialog — search, filter
  buttons, Link Selected — is no longer reachable from anywhere. Its code is
  kept in place, unreachable, and filed in `BACKLOG.md`. (LRP-M2, LRP-M3)

### Added — the Day/Date band colour (2026-11-15)

- Settings → Appearance takes a **Day/Date band colour**, which sets the
  background of the band that labels a date in the Upcoming list. Blank keeps
  the theme's own colour, so an existing install looks unchanged. The band's
  date text is derived from the fill for contrast at 4.5:1, so a dark pick
  stays readable; a value that is not `#RRGGBB` is refused rather than
  replaced with a default, and one hand-edited into `settings.json` is
  dropped on load with a line in `app.log` rather than left to refuse every
  later save in that section. (DBC-M1 to M4)

### Changed — the Plan week (2026-11-14)

- The week's columns now fill the pane and its boxes grow with it, so the week
  resizes with the window and the divider. (CIP-M6.3)
- A Time Block in the week is drawn in its item's Category colour. (CIP-M6.4)
- An Action Item can be dragged onto a box in the week, and is blocked on that
  box's date with the same checks as the day. (CIP-M6.5)
- A Time Block in the week shows its item's title, cut to fit. A week box is
  never shorter than that title's line and the drag outline, 16 px on a Mac,
  up from 12 px. The title and that floor follow the display scaling, so they
  are the same size relative to the window on a Windows screen at 150%.
  (CIP-M6.3, M6.6)
- A Time Block can be dragged from one day of the week to another. The target
  date's checks apply, and lunch stays on its day. A click on a box does not
  move anything. A block moved to another date gets a new Google Calendar
  event the next time that date is exported; the move waits while either
  date is being exported. (CIP-M6.7)
- In the week, only a column's date heading opens that day; a click on a box
  or a total leaves the week up. (CIP-M6.8)

### Added — the week on the Plan (2026-11-13)

- A Day / Week toggle on the Plan shows the selected date and the six after
  it as seven columns of half hours, with each day's meeting hours and free
  hours. A date never read from the calendar says so rather than looking
  free. Read-only; clicking a day opens it. (CIP-M6)
- ↻ Calendar in the week reads the seven dates in one call. (CIP-M6.1)

### Development — pytest-timeout (2026-11-13)

- `pytest-timeout` is a development dependency, for finding a test that hangs
  (`--timeout=60 --timeout-method=thread` dumps every thread's stack). Not
  shipped in the app.

### Added — change your own meetings from the Plan (2026-11-13)

- A meeting you organised, or one whose guests may change it, can be dragged
  to another box, given a new length, renamed or deleted from the Plan. The
  change is made in Google Calendar, and the grid changes only once Google
  confirms. (CIP-M4)
- A move onto a Time Block, lunch or another meeting is refused before
  anything is sent. A meeting that changed in Google since it was read is not
  overwritten. Deleting always asks first; guests are emailed only if you say
  so. (CIP E1, E5, E6, E7)

## [0.3.4] - 2026-11-13

### Added — Google Calendar meetings on the Plan (2026-11-13)

- **↻ Calendar** on the Plan screen reads the selected day from Google
  Calendar and draws each meeting in the boxes it covers, with its real times.
  No block can be placed in a box a meeting holds. Declined, cancelled, *free*
  and daVIPA's own exported events are left out and counted. (CIP-M1 to M3)
- Meetings are kept in the database, so the Plan opens without waiting on
  Google; with Google set up, a day not read for 15 minutes is read once in the
  background. The line above the grid says how old the answer is. (CIP-M5)
- Work already planned under a meeting stays, is marked *⚠ overlaps a meeting*
  and counted in the day summary. Someone else's meeting can be ignored for one
  day from its right-click menu. (CIP D12, CIP-M3.4)
- Two settings, `plan_commitment_calendar_ids` and
  `plan_commitment_stale_minutes`, with no control yet. (CIP D7)

### Changed — one wording for the lineage filters (2026-11-13)

- APE Week Assignment and APE Week Actions label their filters
  **SubSegment:** and **Category:**, as the other APE tabs and the column
  headings do, instead of **Sub:** and **Cat:**. (UPD-A12)

### Changed — + Break and + Buffer find an empty half hour (2026-11-13)

- The two Plan toolbar buttons used to put the block in the first box that was
  not full, which on a planned day meant on top of work. They now take the
  first empty half hour, and fall back to a box with room only when none is
  empty. (PBB-M1)

### Fixed — list screens redraw in place (2026-11-13)

- **Today, Upcoming, All Items, Completed, Hierarchical and VPS Planning
  rebuild their rows without taking the list out of the window first.** Taking
  it out could leave the list blank until the mouse moved, the fault fixed on
  the Plan screen as PD-M11.1. Not yet walked on screen. (LPR-M1)

### Fixed — Plan and Scheduler drops (2026-11-13)

- **APE Week Actions rows have no drag-to-reorder grip.** The grip wrote the
  pin the Today tab sorts by, so reordering here reordered Today. (AWA2-M1,
  AWA-A4)
- **A Scheduler drag always ends.** If a drop raises, the drag label is still
  taken off the screen. (DRP-M1)
- **A project drop whose question cannot be shown files nothing** and says so
  on a new status line under the Scheduler, instead of the error leaving the
  drag handler. A notice that cannot be shown is logged, written to the same
  line, and the drop goes on; a date drop still redraws the list, and the
  line says what the notice would have said. (DRP-M2,
  DRP-M3)
- **Lunch dropped past either end of the day says why nothing happened**:
  *Lunch stays inside the day — drop it on a Time Block*. (LM3-M1, LMM-A3)

### Changed — one Priority cell across the app (2026-11-13)

- **All Items writes the score as `P:n`**, as Today, Upcoming, Hierarchical
  and Completed do. (PRC-M2, PRI-A3)
- **The Set Parent and Show Related pickers colour the Priority cell** by
  priority level, as the list screens do. (PRC-M3, PCC-A1)
- **A score saved before the 9999 cap is capped** when the database opens, so
  it fits its cell and sorts with the rest. (PRC-M1, PBG-A10)
- The score cell's width is one named constant, not a number in five places.
  (PRC-M2, PRI-A2)

### Fixed — backlog items that named their fix (2026-11-13)

- **A date holds one lunch block.** The write that adds a time block refuses a
  second lunch on the same date; the Plan screen already moved the one it had,
  so nothing on screen changes. (BSF-M6, LMM-A2)
- **Two colour parses** — the drag gradient and the weekly tactic dialog's text
  colour — now go through `color_contrast`, so `#+12345` is refused and `#FFF`
  is read. (BSF-M5, SCV-A1, SCV-A3)
- **CI retries a failed apt install** instead of going red on a mirror outage.
  (BSF-M7, CI-A1)
- **The docs-sync check** has a 60-second git timeout and puts git's error on
  its own line. (BSF-M3, SAG-A5, SAG-A11)
- **Tests:** the `-topmost` silencer catches the attribute anywhere in a call.
  (BSF-M4, CGH-A1)
- **Removed:** two dead members in the annual Vision Elements screen and an
  unused import in Weekly Items. (BSF-M1, BSF-M2)

### Fixed — the CI guard on the weekly-tactic log (2026-11-12)

- **Tests no longer create the real `weekly_tactic_debug.log`.** The test that
  imports every test file in a child process gave the child no data-directory
  override, so on a fresh CI runner it created the user's log file, and the
  session guard failed the run. App behaviour is unchanged. (CIG-M1)

### Removed — code no screen reached (2026-11-12)

- **The old Vision Planning screen.** `screens/vision_planning.py` and
  `app.show_vision_planning` had no caller; the sidebar's VSP Plan button opens
  the Vision Planning hub. Nothing on screen changes. Closes VTF-A1 and AWA-A2.
- **Two Weekly Items methods** whose buttons VTF-M5 removed:
  `create_action_item_for_selected_weekly` and `delete_selected_weekly_item`.
  A weekly tactic's own Delete is unchanged. Closes VTF-A2.
- **Tests:** eight copies of a withdrawn-root builder are one,
  `conftest.withdrawn_root`. Closes VTF-A3. APB-A1 is closed as deliberate:
  Add Weekly Tactic stays under the right panel, where the record it adds
  appears.

### Changed — Vision Elements: Refresh joins the New button (2026-11-12)

- **`Refresh` moved to the bottom row, beside the New button.** On the Vision
  Elements tab it had a header row of its own above the view switcher; that row
  is gone and the two controls a user presses are now in one place, under the
  list. The view switcher moved up into the space it left. `Refresh` does the
  same thing it did, on the same active view.

### Changed — the APE add button moved to the left panel (2026-11-12)

- **APE Quarter Assignment and APE Month Assignment assign from the left.** The
  bottom button moved from under the right panel to under the left one and was
  renamed to say what gets assigned to what: `Assign APE to Quarter` is now
  **Assign APE Annual to Quarter**, and `Assign APE to Month` is now **Assign
  APE Quarter to Month**. It is the left panel's record that is being assigned
  the quarter or month the screen is showing — nothing creates a quarter or a
  month — so the control now sits under the panel it acts on rather than at the
  opposite end of the screen. The dialog's options and what it writes are
  unchanged, and its title follows the button: "Assign APE Annual to Quarter
  Q4", where it used to read "Assign APE to Quarter Q4".
- **The other two tabs keep their buttons under the right panel.** Annual Plan
  Elements reports the outcome of an add *beside* its button, on a status line
  parented to that same row, so moving the button there means moving the
  status line with it or giving up that contract. APE Week Assignment
  has no such tie and the rule above applies to it just as well, so it is
  filed as an adjacent issue (`BACKLOG.md`, APB-A1) rather than moved inside a
  batch about the two APE assignment tabs.

### Changed — the VSP Plan tabs: the tick is a filter, and every tab adds (2026-11-11)

- **A tick on the left now filters the right panel.** On Annual Plan Elements,
  APE Quarter Assignment, APE Month Assignment and APE Week Assignment, ticking
  a row on the left narrows the right panel to the records that belong to it,
  and the right panel's heading says so. Nothing read those ticks before a
  button was pressed, so the panels looked like filters and were not. No tick
  is no filter — the right panel shows everything. A tick on a row the left
  panel's own dropdown has hidden stops filtering, because a filter you cannot
  see cannot be un-ticked. The left panel's dropdown still filters the left
  panel only.
- **Every tab has an Add New at the bottom.** Annual Plan Elements has **Add
  New Annual Plan Element**, APE Quarter Assignment **Assign APE to Quarter**,
  APE Month Assignment **Assign APE to Month**, APE Week Assignment **Add
  Weekly Tactic**. Each opens a small dialog that lists the records it can act
  on — a record already added is not offered — and defaults to the ticked row
  when exactly one row is ticked. The outcome is reported on the tab's own
  status line, including the refusal when there is nothing left to add.
- **The header `Save` is gone from four tabs.** It wrote the ticked rows, and a
  tick is a filter now. Drag-and-drop from left to right is unchanged and still
  reports what it wrote and what it could not.
- **APE Week Assignment's bottom row is one button.** *Edit Weekly Tactic*
  opened the same editor as a double-click on the row and *Delete Weekly*
  called the same delete as the row's own button, so both were second routes to
  a control already on the row. *Add Action Item* created an Action Item this
  panel cannot show; that button belongs to APE Week Actions, which has it.
- **Every one of these paths says what it did.** A drop of a Vision Element on
  the Annual Plan Elements panel now reports on that tab's status line as the
  other three tabs' drops already did, and reports a failed write rather than
  leaving the panel unchanged in silence. The sentence is read off the panel
  the refresh just redrew, so a half-written record is not reported as a clean
  success. A refusal names its reason — the period holds no records yet, the
  lineage dropdowns are hiding them all, or every record the left panel shows
  is already there — where one wording used to be given for all three. On APE
  Week Assignment the old single wording sent a user with a Category filter
  set to the wrong tab.
- **APE Week Assignment's count follows the tick.** Its status line names how
  many tactics the week holds; only Load Week used to write it, so a tick
  narrowed the panel and its heading while the line two rows above went on
  naming the pre-filter total.
- **Two buttons moved below their list.** APE Week Actions' **Add Action Item**
  left the toolbar for a row under the list, and Vision Elements' **+ New
  Segment / SubSegment / Category** left the top row for one. Refresh and the
  three-way view switcher did not move: they act on the panel, not on a record.

### Changed — the Plan screen's header, and what a drop says (2026-11-10)

- **The header is two rows now.** The date, **Clear Day** and **AutoLoad** —
  the three controls that are about the whole day — sit on the first; **+
  Buffer**, **+ Break**, **⤴ Google Calendar** and **⚙ Day Settings** on the
  second. Every button on both rows takes an equal share of the width, so
  widening the window widens them together instead of leaving 90px buttons
  beside panes that grew.
- **A single item dragged onto a non-work day now asks first.** The question is
  the one the buttons already asked — *"<date> is not a regular work day. Day
  Settings allows Mon, Tue, Wed, Thu, Fri. Schedule anyway?"* — asked once per
  date. Until now a drag wrote the block and said so in the status line,
  because the question used to be put to the screen at the moment the drag was
  released, which macOS refuses. It is asked in the release handler now, before
  the write is deferred, and a dialog that cannot be shown still schedules the
  work and says which day it was on. A drop the grid would refuse anyway — an
  item already on the day, a box with no room left — is refused without asking,
  so the day's one answer is not spent on a gesture that writes nothing.
- **One block per item per day.** Dropping an item that is already on the day
  writes nothing and names the half hour it is at — *"… is already blocked at
  09:00 — drag that block to move it"*. Nothing refused this before: the grid
  refused a *box* with four blocks in it, not an item that was already planned,
  so the same item could be blocked twice on two free boxes.
- **A follow-on lands with the work it follows.** A child dropped on the box
  holding its parent sits directly behind it. A continuation whose parent is in
  another box goes to the **top** of the box it is dropped on, rather than under
  everything already there. A Weekly Tactic is a container for steps that need
  not follow one another, so its siblings get no ordering rule.
- **A continuation is drawn at the top of the box it runs into.** A task that
  spans half hours shows a greyed `↳` chip in each box it runs through; that
  chip was drawn below whatever else had been dropped in the box, so every new
  task pushed it down. It is drawn first now, and the tasks that start in the
  box stack below it.
- **A scheduled Action Item can lengthen the day.** Dragging a block that is
  already in a Time Block onto **Earlier** or **Later** now moves it into the
  new Time Block and the day grows to hold it, instead of refusing. The
  refusal that used to appear there — *"A block cannot make a new half hour"* —
  is gone. **Wording:** the screen now says **Time Block** for the half-hour
  spaces and **Action Item** for the work in them: *"Drop an Action Item on a
  Time Block"*, *"That Time Block is full"*, *"… is already in a Time Block at
  09:00"*. The outline a drag leaves on the last Time Block it crossed no
  longer stays behind after the drop.
- **Lunch can be moved, on that date only.** Drag the `Lunch` box onto another
  half hour and the day keeps its own lunch there; the first drag writes a
  lunch block the setting had been standing in for, and the length is still
  *Day Settings → Lunch (minutes)*. Every other date keeps the lunch the
  setting names, and deleting the box hands this date back to it.
- **A box the day grew into accepts a drop.** Extending the day on **Earlier**
  or **Later** draws half hours outside Day Settings' hours; dropping an item on
  one of them was refused as "outside the day" while the box was on screen. The
  fit check reads the day as drawn now, so every box you can see takes work.

### Changed — what the VSP tabs' on-screen walk asked for (2026-11-08)

- **The filter area is a line of its own on every VSP tab.** Segment, Sub and
  Cat were the back half of a row that already held Year, Quarter, Load, Save
  and Refresh -- eleven widgets on one line, and the filters were the hardest
  part of it to find. They now sit on their own line below those controls, with
  the status line below them. **Annual Plan Elements has no filters** -- there
  is nothing above an annual plan element to filter by -- so it carries a blank
  line of the same depth, which means the two panels start at the same height
  on all five tabs and nothing jumps as you move between them.
- **The checkbox column on APE Week Assignment's left panel is headed
  "Pick".** It was blank, which left the ticks with no name. The word measures
  28px in the header font against a 34px column, so no column moved to make
  room for it.
- **The columns now move with the divider.** Dragging the divider between two
  panels used to widen the panel and leave the extra space sitting to the
  right of the last column. Every resizable column now grows and shrinks with
  its panel, in proportion to the width it already had -- so a Segment column
  you have made twice the width of Category stays twice the width -- with a
  floor of five characters. The three fixed columns (the Pick ticks, `#`, and
  the row's buttons) are reserved out and do not move. A width a user sets by
  dragging a column becomes the proportion the next resize shares the panel
  out by, so the *shape* of a panel survives a window of a different size.

### Known gap, since closed

- **Column widths and divider positions did not survive a relaunch.** This was
  the defect the same walk found, and it was not fixed in this entry's batch:
  it needed a change to `AppSettings.save()`, which another batch held open at
  the time. It was built afterwards as UPD-F1 (`31816a0`) and merged at
  `2fac9b3`, so the widths now persist.

### Added — the planned day exports to Google Calendar (2026-11-08)

- **The Plan screen has a "⤴ Google Calendar" button** that writes the
  selected day's time blocks out as timed events: items, buffers and breaks,
  titled the way the block is titled on screen, and timed from **the box the
  block is drawn in** — not from the clock columns stored with it, which are a
  record of the day's hours as they were when the block was placed. Change Day
  Start and the calendar gets the day the screen is showing. Blocks the day
  draws under *Outside the day* — no box at all, or a box Day End has moved
  past, or a box the lunch hour has been moved over — are skipped and counted
  rather than guessed at, and lunch is not a block so nothing is written for
  it.
- **A second export of the same day updates it instead of duplicating it.**
  Each block records the event it owns (`time_blocks.calendar_event_id`, added
  by an idempotent migration) and each event carries the block's id in its own
  private properties. A block that moved or changed length moves and changes
  length on the calendar; a block that is gone takes its event with it; an
  event deleted in Google Calendar by hand is re-created. An event without
  daVIPA's marker is never updated or deleted — the user's real meetings are
  untouched, including in the same hour.
- **Every Google Calendar call is now timeout-bounded and retried.** 429 and
  5xx are tried three times in all — one attempt and two retries — with
  exponential backoff, 404 and 410 are
  reported as "the event is gone" rather than as a failure, and anything else
  fails with the operation named. This covers the event calls the app already
  had, not only the new ones.
- The status line reports the counts that did not happen as well as the ones
  that did — *"3 of 5 block(s) exported to Google Calendar for 2026-11-12 — 2
  new, 1 updated, 2 skipped (not on the grid)"* — one block failing is one
  block failing, and the button comes back enabled either way.
- **Changing the target calendar moves the events, instead of stranding
  them.** Each block records which calendar its event is on
  (`time_blocks.calendar_event_calendar_id`, a second idempotent migration), so
  an export after a change to `plan_export_calendar_id` takes each event off
  the old calendar and creates it on the new one — *"3 moved to this
  calendar"*. Before this the id was looked for on a calendar it had never
  existed on, and the original was unreachable by any later run.
- **A background export can no longer stop to sign in.** The client the worker
  builds is non-interactive: where signing in would open a browser and then
  wait on a console, it reports *"Google Calendar needs you to sign in
  again"* and re-enables the button. A token that exists but cannot be used —
  revoked access, a changed password, a damaged file — used to get past the
  prerequisite checks and wedge the button under "Exporting…" for the life of
  the process.
- **One export per day at a time, across screens.** Navigating away from Plan
  and back builds a new screen, which used to be able to start a second export
  of the same day; the two raced over the same rows. The second is now refused
  with *"2026-11-12 is already being exported"*.
- **A block deleted while its export is in flight takes its new event with
  it,** and is counted — *"1 deleted while exporting"* — rather than reported
  as exported with an event on the calendar that nothing names.
- **Exported blocks use your calendar's own reminder setting.** They used to
  arrive with a ten-minute popup each, and with "use default" switched off —
  so a sixteen-block day was sixteen notifications, overriding whatever you had
  set on the calendar itself. Meetings made from an item's *Add to Calendar*
  dialog still get their popup; that is what it is for.
- **A throttled export waits and tries again instead of reporting failure.**
  Google reports a rate limit as a 403 with a reason, not only as a 429, and a
  day-sized export is a burst of twenty-odd calls — so the one condition the
  retry layer exists for was the one it did not recognise, and every block in
  the burst was reported as FAILED.
- **A retried create can no longer leave two events behind.** Each event is
  created with an id the app chooses, so a request that reaches Google and
  whose reply is lost is answered the second time with "that one already
  exists" rather than with a duplicate. This fixes the same duplicate in the
  meeting dialog, which had no way to clean up after itself.
- **The export never removes an event marked for another day.** Copy an
  exported event onto another date, or make one recurring, and Google carries
  the app's private marker along with it; the sweep now checks the day on the
  marker as well as the block it names.
- Setup and the full rules are in `docs/google-calendar-setup.md`; the target
  calendar is `plan_export_calendar_id` in app settings, default `primary`.
- **A day you have cleared still gets cleaned up.** Exporting a day with no
  blocks left on it removes the events that day had, and says so — *"No blocks
  planned for 2026-11-12 — 2 removed"*. It used to refuse before looking,
  which left those events on the calendar with no way to take them off.
- **A wifi blip during an export is retried**, not reported as a failure: the
  retry around every calendar call now covers timeouts, DNS failures and
  connection resets as well as 429 and 5xx. A disk error from the same call is
  still reported, not retried.

### Changed — the Plan screen's status line has its own row (2026-11-08)

- **The status line moved out of the Plan header**, from the top right to its
  own full-width row under the day. The header's widgets all have fixed widths
  and the status label was last in the queue for what was left, so with a
  seventh control in there it was being squeezed to nothing on a default-sized
  window — measured at 1203px of header inside 1200px of window. Every message
  this screen shows is affected, not only the export's; none of them can be
  squeezed out now.
- The **⤴ Google Calendar** button is 150px rather than 160px, which is what
  makes the header itself fit.
- **The export refuses when Google has never been connected**, instead of
  starting and then waiting for a browser consent that the worker thread
  cannot show: "Google Calendar is set up but not connected yet", naming the
  token file it looked for. Connecting once from an item's Add to Calendar
  dialog is still what makes the export work.

### Changed — the one panel design is finished and is waiting to be looked at (2026-11-08)

- **UPD-M7 closes the plan**, and what it adds is a guard rather than a
  feature: the five rewritten VSP tabs are each built in a test that asserts
  none of them opens a window of its own, and the count of tests needing a
  real on-screen window is read from the file's syntax tree and asserted at
  exactly zero, so the 22 in `CLAUDE.md` could not have drifted. No screen
  behaviour changed.
- **The two remaining criteria are not tests and are not claimed as done.**
  Whether the six tabs read as one design, and whether a column width a user
  dragged is still there the next morning, are questions a withdrawn-root test
  cannot answer. They are a ten-step checklist in §11 of
  `docs/spec_2026-11-07_unified_panel_design.md`, to be walked in the running
  app. Nothing in UPD-M1 through UPD-M6 has been seen running.

### Added — APE Week Actions joins the one panel design (2026-11-08)

- **APE Week Actions has Segment, SubSegment and Category filters**, the three
  every other tab in the hub already had. The combos offer only the values the
  week actually contains, a selection the next week cannot match falls back to
  All rather than leaving the list silently empty, and the heading and the
  status line say how many of the week's tactics are shown and how many the
  filter hid.
- **The divider between the tactic list and the Actions panel can be dragged**,
  and stays where you left it between launches. The split used to be fixed: a
  380px minimum on the left and whatever was left on the right.
- **The tactic list's columns can be dragged wider or narrower** and each
  keeps its width. It is the same table as the other tabs' now — a header of
  `#`, Weekly Tactic, Segment, SubSegment and Category, with the three name
  columns at the same widths as everywhere else — where it was one button per
  tactic with the title and the segment name stacked inside it. Clicking
  anywhere in a row still selects that tactic. The Actions panel on the right
  is untouched, and the widths you have already set there are read with the
  same keys as before.

### Fixed — the shared table's plain columns (2026-11-08)

- **A long title no longer pushes a row's columns out of line until the
  divider is touched.** The shared table clipped a coloured chip to its column
  but gave a plain text cell its full text, so the first paint was the one
  state in which text could overrun its column, and dragging the handle was
  what corrected it. Only a column with no drag handle keeps its raw text now,
  which is the `#` and Actions columns, neither of which can overrun.

### Changed — APE Week Assignment joins the one panel design (2026-11-07)

- **Every row in the right panel of APE Week Assignment has its own Delete
  button**, under an Actions column, so a tactic can be taken off the week
  without selecting it first. It asks before it deletes, like the button below
  the panel, which is still there and still acts on the selection.
- **Both panels' columns can be dragged wider or narrower, and each panel
  remembers its own widths.** This was the last of the eight panels with fixed
  columns; a long segment name was cut off at 15 characters with no way to see
  the rest. The three name columns are now the same widths as the other tabs'
  (135 / 155 / 125 rather than 180 each), and the blank cell over the
  checkboxes is 34px rather than 52px with the word "Pick" in it.
- **The divider on APE Week Assignment stays where you left it** between
  launches, as the other tabs' already did.

### Fixed — APE Week Assignment (2026-11-07)

- **Selecting a row in the right panel no longer draws a second copy of the
  panel on top of the first.** Clicking a row re-rendered the panel without
  destroying what was there, so a fresh header and a fresh set of rows were
  gridded into the same cells as the old ones and every click added another
  set. It looked right, because Tk draws the later widget on top, but the panel
  held three times as many widgets after three clicks and the ones underneath
  were still live.

### Changed — one panel design across the VSP tabs (2026-11-07)

- **Every column on APE Quarter Assignment, APE Month Assignment and Annual
  Vision Segments can be dragged wider or narrower, and each panel remembers
  its own widths.** Those three tabs had fixed columns and a 15-character clip,
  so a long segment name was cut off with no way to see it. Each of the six
  panels keeps its widths separately, the way the Today and Scheduler screens
  already did.
- **The divider on APE Month Assignment and Annual Vision Segments now stays
  where you left it too**, as APE Quarter Assignment's already did.
- **A chip no longer loses its last character.** The text was measured against
  the column rather than against the coloured pill inside it, so the pill was
  12px narrower than the text budget it was given, on every chip of every row.

- **A two-panel tab's vertical divider stays where you left it.** It never did:
  every tab reopened with the divider in the middle, whatever you had dragged
  it to. The position is now remembered per tab, the way column widths already
  were. APE Quarter Assignment is the first tab to get this; the other
  two-panel tabs follow.
- **A panel can no longer be squeezed out of existence.** On a window narrow
  enough that both panels cannot have their minimum width, the right-hand panel
  used to be given whatever was left - which, past a point, was nothing or less
  than nothing. Both panels keep their minimum now and the window scrolls or
  clips instead.

### Internal

- The three VSP tabs with two panels now draw their rows with the shared chip
  table, the shared splitter and the shared row drag rather than their own
  copies: six panels, one renderer, and about 240 lines of duplicated screen
  code removed. The fourth copy is in APE Week Assignment, which is rewritten
  in the next step rather than converted.
- Dragging a row from a two-panel tab's left list onto its right list was
  written out identically in four screen files and is now one module,
  `screens/row_drag.py`. What a dropped row means stays with the screen that
  means it. No change to what a drag does.
- The divider's behaviour - the ratio, the clamp, the drag - was written out
  identically in four screen files and is now one module,
  `screens/split_panel.py`, which is the only place the numbers live. A fifth,
  older copy in Project Boards is recorded as an adjacent issue rather than
  changed, since that screen is not part of this alignment.

### Added — APE Week Assignment, and the week's Action Items (2026-11-07)

- **The "APE Weekly" tab is now "APE Week Assignment".** The old name said
  nothing about what the screen does, and it had to say it before a second
  weekly tab arrived beside it. The name is changed everywhere the live screen
  is referred to, including the comments that named it.
- **A new sixth tab, "APE Week Actions".** The selected week's Weekly Tactics
  on the left; click one and its Action Items fill the right-hand panel. Where
  APE Week Assignment answers "which APEs get a tactic this week", this answers
  "what am I actually doing for this week's tactics" — a list that no screen
  carried before. The Action Items under a tactic were reachable only one at a
  time, from the tactic that created them.
- **The right panel is the Today tab, filtered by tactic instead of by date.**
  Not a screen that resembles it: the same code, with four names overridden.
  Every row behaviour comes with it unchanged — the checkbox, the inline Title,
  Who and Date editing, the timer, the push buttons, the drag grip, the
  draggable column widths. Its column widths are its own and persist
  separately, because this panel is half a window wide and Today is a whole
  one, and a completed item is not filtered by date, because "completed today"
  means nothing once the list is filtered by tactic.
- **Every tactic in the week is listed**, including one whose Annual Plan
  Element has since been detached, with the count in the panel heading and the
  status line. Hiding such a tactic would leave its Action Items unreachable
  from this tab with nothing on screen to say they exist.
- **Add Action Item** asks for a title, creates the item against the selected
  tactic and the week's start date, and opens it in the editor. An empty title
  creates nothing.

### Changed — internal, same batch (2026-11-07)

- **One predicate now answers "what is linked to this Weekly Tactic".** Live
  data links a child to its tactic through either of two columns: the re-filing
  cascade writes `weekly_tactic_id`, while APE Week Assignment's own Add button
  writes `parent_id`. Counted on 2026-11-07, the main database holds 49 of the
  first kind and none of the second, the demo database 1 of the second and none
  of the first — so a panel reading either column alone is right on one machine
  and shows an empty list on the other.
  `VPSManager.get_action_items_for_weekly_tactic` reads both, and is the only
  place that predicate is written. Corrected by this batch's pre-push sweep:
  it was not the only place — `weekly_tactic_maintenance._child_count` held a
  second copy, and the guard test could not see it because it scanned only
  `screens/` and `vps_manager.py`. Both now read
  `weekly_tactic.LINK_PREDICATE_SQL`.
- **Week identity has one home**, `week_options.py`: which day a week starts
  on, which week a date falls in, and which week starts the picker offers. The
  three helpers were private to the APE Week Assignment screen and now have a
  second caller; two owners of one rule is how the APE quarter/month defect
  started.

### Fixed — the pre-push sweep of that batch (2026-11-07)

- **Restarting the app no longer changes which Weekly Tactic an item is filed
  under, or its dates.** An Action Item can hold a tactic in each of the two
  link columns - added from APE Week Assignment, then pointed at a different
  Weekly Tactic in the editor. A repair that runs at every startup replaced the
  tactic you chose with the older one, cleared the other column so nothing
  recorded that it had happened, and then moved the item's dates into the other
  tactic's week. The repair still clears the stale link, which is what it is
  for; it no longer takes your choice with it, and it now reports the two
  outcomes separately.
- **"Week Already Taken" no longer appears for an item that saved fine.** The
  warning is raised from a flag the app sets when a Weekly Tactic cannot move
  onto a week that already has one. Every save that *edits* an item cleared the
  flag first; a save that *creates* one did not, so after a single real clash
  every Add on the new APE Week Actions tab warned about it again for the rest
  of the session.
- **An Action Item no longer appears under two different Weekly Tactics.** Both
  columns carry the link, and an item can end up holding a different tactic in
  each: add it from APE Week Assignment, whose button writes `parent_id`, then
  pick another Weekly Tactic in the editor, which sets `weekly_tactic_id` and
  leaves `parent_id` as it was. Two tactics then each listed that one item. The
  explicit column now wins — the item appears under the tactic last chosen for
  it — and an item linked only the older way is still reachable, which is the
  whole reason both columns are read.
- **Adding an Action Item from APE Week Actions says when it could not be filed
  into the week.** Saving an item against a Weekly Tactic re-files it, and that
  can be refused — most plainly when the tactic's Annual Plan Element has been
  detached, which this tab lists on purpose so the items under it stay
  reachable. Thirteen other screens report the outcome; this one saved the item
  and said nothing, so a filed item and an unfiled one looked the same. The
  notice now appears before the editor opens, not behind it.
- **Duplicate Weekly Tactics are merged by the same count the screen shows.**
  When startup finds two tactics for one Annual Plan Element in one week it
  keeps the one with more Action Items under it. That count was taken with its
  own copy of the link rule, which counted a nested Weekly Tactic as an Action
  Item — so the row that was kept, and the links that survived with it, could
  be decided by something no screen displays.

### Fixed — reported from the running screen (2026-11-07, second pass)

- **The day pane is rebuilt where it is, so it stops going blank.** Moving a
  block, resizing one or deleting one left an empty pane that filled itself in
  the moment the pointer moved. Both panes were rebuilt by lifting the scroll
  area out of the layout, rebuilding its rows and putting it back; a scrolling
  area taken out of the layout loses the size of the window its rows are drawn
  in, and gets it back from a handler that only runs when the next event
  arrives. The rows are now destroyed and rebuilt where they are. The same
  cause was thought to be behind a drop on **Earlier** or **Later** looking
  like it had done nothing, and behind *Schedule anyway* on a non-work day
  writing a block that did not appear. It was not; see the third pass below.
- **Earlier and Later are now fixed strips above and below the day, not rows
  inside it.** A day of eighteen half hours is taller than the pane, so the
  **Later** box sat below the bottom of it and no drag could reach it — there
  was no way to scroll while holding one. Both ends are now always on screen.
- **The day scrolls itself while you drag.** Hold a dragged item or block near
  the top or bottom edge of the day pane and the day scrolls that way until you
  move off the edge or let go, so a half hour that is out of sight can be
  dropped on. It keeps scrolling while the pointer is held still, and the
  outline follows whichever box has moved under it.

### Fixed — reported from the running screen (2026-11-07, fourth pass)

- **Dropping an item on a weekend works, and the window no longer stops
  responding.** The third pass replaced the system's question dialog with one
  of the app's own, which did not fail — it never came back. A window cannot be
  made visible at the moment a drag is released on macOS, so the app waited for
  a dialog that could not appear, holding the input grab, and the application
  hung. Reported as *"broken - it just hangs..."*.
- **A drag no longer asks anything.** There is no dialog on the drop path at
  all now. An item dropped on a half hour of a day outside your working week is
  blocked, an item dropped on **Earlier** or **Later** lengthens the day and is
  blocked, and the status line says which day it was on: *"Blocked 30m for … —
  2026-11-07 is not a regular work day (Day Settings allows Mon, Tue, Wed, Thu,
  Fri)"*. The weekday list in Day Settings describes a normal week; it was never
  meant to be a lock on the calendar, and the warning now sits in the one place
  on that screen that cannot fail to appear.
- **AutoLoad and the break/buffer button still ask**, because either one can
  fill a whole day at once, and a question raised from a button press is the
  ordinary case the platform is content with. If one of those questions fails
  to appear, the work goes ahead and the status line says which day it was on —
  on every path now, not just the two that stopped asking.

### Fixed — reported from the running screen (2026-11-07, third pass)

- **A drop on a day outside your working week works again, and so does a drop
  on Earlier or Later.** *(This pass was reported broken on the running app —
  its dialog hung the window. The fourth pass above is what shipped.)* On macOS the system's own question dialog cannot be
  opened from the moment a drag is released, and it failed with no message when
  the Plan screen tried. Both of those gestures begin by asking whether the day
  is a work day, so both ended there: nothing written, nothing said. On a
  Saturday — which is every weekend, and the day this was found on — that was
  every item drop on the screen. The question is now asked by the app's own
  dialog, whose yes button says **Schedule anyway**.
- **A question that cannot be shown no longer swallows the drag.** If the dialog
  fails for any reason, the work is scheduled, the reason is logged, and the
  status line says the question could not be shown. Losing the gesture silently
  is worse than either answer to it.

### Added — the APE quarter/month consistency batch (2026-11-07)

- **APE Month and APE Quarter both open on the period you are actually in,
  and both say what Save did.** The Quarter picker on each screen opened on the
  literal "1" while the Month picker opened on today's month, so on 7 November
  APE Month offered Q1 + M11 and saved it — an APE filed in a quarter that does
  not contain its month, which APE Weekly then could not find, every November
  week, with nothing on screen to say why. Both pickers now agree, APE Month
  offers only the selected quarter's three months, and a mismatched pair is
  refused before anything is written. Records already stored that way are
  repaired when the app next opens, and the repair now says in the log which
  rows it changed. Both screens report a refused assignment instead of letting
  it look like a successful one, on the Save button and on the drop target
  alike.
- **What those screens tell you is read off the record, not off the save.**
  A save can fail halfway: the APE is filed in the month with no month tactic
  behind it. Counting what the save reported made that look like a save that
  did nothing, with the row visible in the panel beside the message. Both
  screens now read the sentence from the same list the panel is drawn from,
  and say which of four things happened to each APE — assigned, partly
  assigned, could not be assigned, or reported assigned but missing from the
  month. Remove says the same three things about itself: removed, still there,
  or gone but with the removal reporting a problem.

### Added — reported from the running screen (2026-11-07)

- **A "Clear Day" button**, the reverse of AutoLoad: it takes every scheduled
  item back off the day in one click, where undoing a plan meant one
  right-click per block. It asks first and the count is in the question, since
  the app has no undo. Breaks and buffers stay where they are — AutoLoad never
  wrote one, each was put there by hand — and the question says how many are
  staying. A day with no items scheduled says so and asks nothing, and
  clearing asks nothing about the weekday list: taking work off a day is not
  planning work onto it.
- **An item in the Plan list says whether it is scheduled.** A green check when
  the day already holds a block for it, a red question mark when it holds none.
  The column used to say something about a scheduled item and nothing at all
  about the rest, so an unscheduled item and an unmarked row looked the same.
  Both marks are theme tokens held to the 4.5:1 text contrast bar against every
  priority fill in both themes: the fills are pale tints in the light theme and
  deep in the dark one, where the ordinary dark-green success colour measures
  1.63:1 against the green fill and would have been a mark nobody could see.

### Fixed — reported from the running screen (2026-11-07)

- **The Plan screen's panes repaint when they are rebuilt.** Both panes are
  redrawn by taking the scroll frame out of the grid, destroying its children
  and putting it back, and Tk draws from an idle handler. Every one of those
  rebuilds runs inside an event callback, so the re-gridded pane could stay
  undrawn until the next mouse movement over the window. Moving a block to
  another half hour, resizing one and adding a break all wrote the day
  correctly and looked like a gesture that had done nothing.
- **A click on an item no longer leaves its title beside the pointer.** The
  floating drag label was built on the button *press*, so an ordinary click put
  one on screen; the release hid it again, but the hiding was not drawn either.
  The label now waits for the pointer to move — a press with no motion is not a
  drag — and hiding it repaints, so a drag released over nothing clears too.

- **A weekend no longer looks like a broken screen.** The Plan screen opens on
  today, Saturday and Sunday are off in the default week, and every write path
  checked that first: AutoLoad returned before reading an item, a dropped item
  before a block was written, and the only sign was a status line. Reported as
  "AutoLoad doesn't work" and "Drag and Drop doesn't move item" — one guard,
  not two defects. A day outside the weekday list now asks *"<date> is not a
  regular work day. Day Settings allows Mon, Tue, Wed, Thu, Fri. Schedule
  anyway?"*; Yes plans that date for as long as the screen is open and changes
  nothing in Day Settings, No writes nothing and still says which days the week
  allows. Asked once per date, not once per drop.
- **The divider between the panes is 15px of grip.** It was a 6px grip with a
  2px pad on each side: a 10px gap on screen of which only the middle 6px
  started a drag. The gap and the grip are now one thing.
- **A narrow window no longer short-changes the day pane by the grip.** The
  clamp that keeps both panes above their minimum widths compared them against
  the whole window, though the grip and the window's two edge pads are 35px of
  it and none of that is pane — so the day pane could be left under its own
  minimum, which is the clipping the minimums exist to prevent.
- **The depth bars are justified like the text beside them.** The three-bar
  stack is shorter than a line of text and was aligned to the top of the row,
  so it floated above the title on every row in the items pane. It now takes
  the title's own vertical justification — centred on the line — and the
  stack's trailing gap is gone, so the bars fill the stack with no slack at
  either end to put them a pixel out.
- **A test fixture was reporting other tests' dialogs.** `messageboxes` yielded
  the session-wide record and trimmed only the tail on teardown, so a test that
  did not ask for the fixture left its dialogs in it for every later test. One
  of the new tests above failed on a dialog raised two tests earlier and passed
  on its own. The record is emptied on the way in as well as out.

### Fixed — what the cold sweep found

- **Extending the day earlier no longer re-times every other date's work.**
  A block's box is stored as a count from Day Start, and Day Start is one
  setting for every date — so moving it back half an hour and renumbering only
  the date on screen left every other date's blocks drawn half an hour early,
  with their own rows still showing the old time and nothing marked wrong. A
  10:00 Monday meeting read 09:30 after an item was dropped on Tuesday. The
  renumber now covers every date, which is what "every existing block keeps its
  clock time" has to mean when there is one Day Start.
- **AutoLoad's counts cover the whole list.** It plans the first 60 items, the
  same cap the pane draws, but reported "blocked N of 60" — so on a day with
  more items than that, the ones past the cap appeared in none of the counts.
  The denominator is now every item on the day and the capped number is named,
  so the counts add up to the list. A failure that is not a refused box is now
  reported too: before, anything else left the screen unchanged and silent, so
  a press that failed looked like a press with nothing to do.
- **A narrow window no longer clips the block length off the day boxes.** The
  two panes each have a minimum width, but only the items pane was held to its
  own — so a window too narrow for both took the whole difference out of the
  day pane and laid the `30m` label past the right edge of every box. Narrowing
  the window now takes the width off the items pane first, down to its floor,
  and widening gives it back.
- **A click on the divider no longer changes the width you set.** Pressing the
  grip took the width from the settings file rather than the width on screen.
  The two differ whenever the window is too narrow for the setting, so a click
  that moved nothing saved the narrowed width over the one you had chosen, with
  nothing said — and widening the window afterwards no longer gave it back. A
  press now starts from the column as drawn, so a click that moves nothing
  writes nothing, and a drag moves the edge from its first pixel.
- **A failed AutoLoad says what failed.** A failure carrying no message of its
  own ended the sentence at the dash; it now names the fault, and the fault is
  written to the log as well, since the status line is replaced by the next
  thing that happens.

### Changed — the two panes, read side by side

Six corrections from looking at the built screen.

- **An item row is now the height of the space it will take, at every box
  height.** It was meant to be since PB-M6, but the row had a second line for
  the `already blocked` words, and the floor that line imposed was 66px — two
  boxes' worth at any box height anyone sets. So a 30-minute row and a
  60-minute row came out within a few pixels of each other, and the pane
  stopped showing the one thing its row heights are for. A 90-minute item is
  three boxes tall because the day will give it three boxes.
- **`already blocked` is a `>` marker**, in a column of its own left of the
  depth bars, on both panes' layout so nothing shifts out of line when it
  appears. Not the green check: that already means *this task is finished* on
  a day box, and one glyph cannot carry both.
- **Every block ends 8px short of its right edge**, in both panes. The length
  was gridded hard against the edge. The inset is counted into the length's own
  column, so the width the items pane can be dragged to accounts for it.
- **`30m` is the size of the text beside it.** It was 11pt against the title's
  13, which made the one number on the row the smallest thing on it.
- **A break or a buffer is now drawn on the same surface as lunch.** The
  previous change gave the three one stripe colour and stopped there, so the
  stripes matched while the boxes did not — and the boxes are what you compare.
  An empty box still looks like an empty box: it is room, not padding.
- **The word "Lunch" is body text at body size.** At the theme's muted text on
  the surface a lunch box is drawn on it was within a few values of its own
  background — measured off the screenshot at (239, 234, 252) on (240, 231, 255).

### Added — an item dropped above or below the day lengthens it

- There is now a box at each end of the day, above the first half hour and
  below the last, labelled **Earlier** and **Later**. Drop an item on one and
  the day grows to hold it: *Day Start* moves back, or *Day End* moves forward,
  by exactly the item's own length, and the item is blocked in the half hours
  that appear. A 90-minute task takes the day back an hour and a half, not half
  an hour.
- The boxes are drawn every redraw, on an empty day too, which is the day that
  most needs them: there is no first block to drop above.
- **The day's existing work keeps its clock times.** A block is stored by which
  half hour of the day it sits in, not by the time, so moving *Day Start* back
  would otherwise have slid every block on the day earlier with nothing on
  screen to say so. Extending earlier now renumbers the day by the same number
  of boxes it gained.
- Midnight is the floor and the ceiling. An item too long to fit before *Day
  Start* or after *Day End* without crossing it is refused and says why, rather
  than being given a shorter day than it needs — a day is one date.
- Dragging a **block** onto one of these boxes is refused: the day lengthens to
  make room for work that is not planned yet, not to rehouse work that already
  has a box.
- Lengthening the day is not confirming it. A day whose four times the app
  guessed still says so afterwards, so the warning and the guards that depend
  on it stay where they were.
- If the settings file refuses the write, the day, the grid and the app's own
  settings are put back as they were and the reason appears on screen (P41).
  Nothing is left claiming a longer day than disk holds.

### Added — an AutoLoad button fills the day from the item list

- **AutoLoad**, in the Plan header beside *+ Break* and *+ Buffer*, blocks
  every item in the list that the day still has room for: one after another,
  from the top of the list down the day, each at the earliest half hour with
  nothing in it. A task longer than half an hour takes the boxes it needs and
  the next item starts after them.
- It only adds. It never moves, resizes or deletes a block that is already
  there, and it does not lengthen the working day — an item that will not fit
  is reported, not accommodated.
- It says what it did, all three numbers every time: how many it blocked, how
  many did not fit, and how many were skipped because they already had a block
  today. A day with no items says that instead, which is a different fact from
  a day with no room.
- The whole run is one write. If the day refuses a block part-way, nothing at
  all is written and the message says how far it had got, rather than leaving
  half a planned day behind.
- Not offered on a day the week's Day Settings exclude: it refuses with the
  same reason a drop onto that day gives.

### Changed — an item is drawn as the task it is about to become

- A row in **Items starting** now uses a day box's own first line: the same
  four columns in the same order at the same widths — colour stripe, title,
  depth bars, block length. The length is beside the bars at the right-hand
  end, where a box writes it, not under them. The two panes read as one list of
  tasks either side of the divider, which is what the width settings were for.
- The depth word has come off the second line. The row is already drawn in its
  depth's shade, striped in it, and carries the bar stack that exists to show
  it, so the word was a fourth telling in the one place a reader looks for
  something the colours cannot say. `already blocked` is what that line
  carries, and only when it is true.
- The title column takes its width from **Drag Schedule title column width
  (px)** on both panes. It had been a constant on the left, so the columns
  lined up at the default and nowhere else.
- **Fixed in the same change:** at the shipped settings the four columns asked
  for 306px inside a 256px pane and the length label was laid out past the
  right edge — invisible in every item row. **Plan items column width (px)** is
  now raised, when it has to be, to what one row needs: the stripe, the title
  column, the bars, the length, and the pane's padding and scrollbar. At the
  default sizes that is 360px, so the shipped 260 is raised. A blank, zero or
  non-numeric value is raised too; it was not, which was the one path around
  the guard.

### Added — the divider between the Plan panes drags

- The thin vertical line between **Items starting** and **Day Plan** is now a
  grip: drag it to make the item list wider or narrower, and the day takes the
  rest. It writes **Plan items column width (px)**, the same setting the field
  in Settings holds, so a drag shows up in the field and a typed width shows up
  on screen.
- Written once, when you let go, not on every pixel of the drag. If the write
  is refused the pane goes back to the width it had and the reason appears
  under the *Items* heading: the app never draws a width the file does not
  hold.
- Neither pane can be dragged shut. The item list stops at the width one of its
  own rows needs; the day stops at the width one day row needs.

### Changed — break, buffer and lunch are one colour

- The three kinds of time that are not work now share a single colour, so the
  day reads as work and not-work rather than as four kinds of thing. Lunch had
  no colour of its own to share — it was drawn as a bare surface with no stripe
  at all — so it gains the stripe the other two have.

### Added — a finished box shows a green check

- A half hour whose every task is complete carries a check mark to the left of
  its time, in the theme's success colour. A box with any work left in it does
  not, including one holding a finished task beside an open one. Padding in the
  box neither claims the check on its own nor withholds it from a finished task
  beside it. The later boxes of a long finished task show it too — the box is
  spent either way.
- Day Plan only: the item list on the left shows open items, so a completed one
  is never in it.

### Fixed — a box height saved in Settings did nothing until the next launch

- **Drag Schedule box height (px)** and **Plan items column width (px)** were
  written to the settings file and ignored by the running app. The Settings
  screen loads its own settings object, and the Plan screen reads the app's;
  the appearance section hands its object over after a successful save, and the
  section holding these two did not. Changing the box height now changes the
  Day Plan and the item rows as soon as you leave Settings, with no relaunch.
  What the app is handed is re-read from the file, not the Settings screen's
  own object: handing that object over would have made the two the same
  object, and from the next Save on a *refused* write would have reached the
  running app anyway -- red "could not write the settings file" and the new
  sizes at once. The app never shows sizes the file does not hold.
- Found by running the app after three review passes and a green suite, none of
  which could see it: every test builds a screen from a settings object it was
  handed, which is exactly the step the Save button was missing.

### Fixed — a planned task in the Plan grid showed nothing but its colour bar

- A task placed on a half hour drew as a bare 6px stripe: no title, no
  duration, no depth bars. `ctk.CTkFrame` requests 200x200 when neither
  dimension is given, and the accent stripe set only `width`, so its height
  request was a constant nobody chose. The chip passed that request up and the
  box clipped it, leaving the title laid out around y=100 inside a box 34px
  tall — drawn, but below everything the box shows. The stripe now asks for a
  height.
- The same missing `height=` made every row in the **Items starting** list
  about 200px tall. Those rows are now as tall as their two lines of text.
- The *no items start on this date* note was clipped at **both** ends, because
  `CTkLabel` centres its text and the note was wider than the column. It is
  now anchored left and wraps to the column's width.
- `tests/test_plan_screen.py` carried a comment stating this sliver bug did
  not reproduce. It did. TG-M8.1 and TG-M8.2 passed throughout, because a
  label clipped by its parent is still full-width and still `winfo_ismapped()`
  — the new PB-M2.1 measures where the title sits inside the box instead.

### Changed — an item row is the size of the space it will take

- A row in **Items starting** is now as tall as the space its work block will
  take in an empty day: a 90-minute item is three boxes, a 45-minute item is
  two, measured the way a user would — from the top edge of the first box to the
  bottom edge of the last, gaps included. A half hour that already holds another
  task is taller than one box, so the match is with the day the item would be
  dropped into. The row is the shape of the space it
  is about to take, so the day's room for it is visible before the drag.
- A row never goes below its own two lines of text, whatever the box height
  says. The 30px floor on the box height was set for a chip holding one line,
  and an item row holds two; matched to a 34px box the row showed its title and
  silently cut the second line. So the row and the day agree exactly from a box
  height of 62 up, and below that the row is the taller of the two. (66px and
  62 since the length label moved onto the first line — see *an item is drawn
  as the task it is about to become* below. It was 67px and 63 as shipped
  here.)
- The priority score has come off the row. The row is drawn in its priority
  band and striped in it, so the number was a third way of saying one thing in
  the one place a reader looks for what the colour cannot tell them.
- The work-block length (`30m`) moved out of the detail line to sit under the
  depth bars, which puts it in the same place on an item row as on a task in a
  box. *Superseded below*: a box does not put it under the bars, it puts it
  beside them at the right-hand end of the task's line, and that is where it is
  now.

### Fixed — a long task's later boxes read as empty half hours

- The second and later boxes of a task were drawn transparent, so a 90-minute
  task was one coloured box followed by two blank ones — a task that appears to
  stop after half an hour. A continuation now carries the task's shade and its
  stripe, and keeps the `↳` that says it is the same task continued. Buffers
  and breaks stay transparent. The `same task` / `15m spare` line takes the
  text colour the new fill calls for instead of the pane's muted grey.

### Changed — a task in the Plan grid is shaded by its priority

- A task now carries its priority band as the shade it is drawn on, as well as
  the bar at its edge, on both the Day Plan and the items list. Padding
  (Buffer, Break) is left unshaded: it has no priority to show. A continuation
  box carries the task's shade and stripe (see below). Title colour is chosen
  for the shade behind it.
- The band stripes are brighter. A second table, `priority_stripe_colors()`,
  held to the 3:1 WCAG bar for a non-text object; `priority_band_colors()` is
  unchanged and stays at 4.5:1 for anywhere a band colour sits behind text.
- A task in a Plan box is now as tall as **Drag Schedule box height (px)** and
  its title column as wide as the Drag Schedule title column, so a task is the
  same size on both screens. Empty half hours keep their compact height. An
  unusable setting falls back rather than flattening the day.
- A box height below 30 is raised to 30, which is one line of text. A box does
  not grow to its contents while a task inside it does, so a shorter box made a
  half hour holding two tasks the same height as one holding one, with the
  second task laid out past the box's clip edge.
- The **Outside the day** group's rows are the size a task is in a box, and the
  group scrolls. It had moved into the items column on a plain frame, so a day
  with more than a few blocks outside it clipped the lower rows out of reach
  while the header still counted them.
- The *no items start on this date* note wraps at a minimum width. Tk reads a
  wraplength of zero or less as "do not wrap", so an items column of 56px or
  narrower got back the single clipped line.
- *Plan items column width (px)*, the two *Drag Schedule* sizes and the
  date-increment rules are all in Settings ▸ **Date Increment Settings**. The
  docs said Appearance for the first two.

### Fixed — settings saves that could not happen were reported as done

- Every **Save** button on the Settings screen now reports a write that was
  refused, instead of printing *"✓ Saved"* over it. `AppSettings.save` declines
  to write when a settings file is present, will not parse, and cannot be
  copied aside — refusing is deliberate, because that file is the only copy of
  whatever could not be read out of it — and seven buttons said they had saved
  anyway. Two of them did more than say it: **Appearance** applied the new theme
  app-wide, so the user saw a theme that was gone on the next launch, and
  **Email Import** reloaded launchd from a file that had not changed, handing
  the importer the old interval while reporting the new one.
- The Plan screen's warning about an unconfirmed day no longer names a cause it
  cannot know. It blamed an unreadable settings file for all three of the states
  that reach it, and the common one — a settings file from a version that had no
  Day Settings — reads perfectly well.

### Added

- **The Plan screen builds a day on a grid of half-hour boxes.** Every half
  hour from Day Start to Day End is a box, drawn whether it holds anything or
  not. Drag an item from the left pane onto the box you want it in; drag a task
  to another box to move it; right-click it to set its length to 15/30/45/60/90
  minutes, a custom number, or delete it. `+ Break` and `+ Buffer` put a
  padding block in the first box that will hold it. Three consequences, all
  deliberate: **gaps are a legitimate day** and nothing ever slides up to close
  one; **lengths round up to whole boxes**, so a 45-minute task takes two,
  keeps its own 45 and shows `15m spare` on the second; and **a box is worth 30
  minutes however many tasks share it** — up to four, and the box grows to show
  them. A block stores *which box* it is in (`slot_index`), relative to Day
  Start, so the clock times follow from the box on read.
- **Day Settings saves without writing to a single block.** Moving Day Start
  re-times every planned day, on every date, because each block's box is stored
  relative to it. There is no re-packing, no day left on the old shape, and no
  day that can be "too full to re-time".
- **Work the grid can no longer hold is shown, never dropped.** A block whose
  box is past a Day End you have moved earlier, whose length now runs off the
  end of the day, or that lunch has since moved onto, appears in an **Outside
  the day** group beneath the item list, in the left column; dragging it onto
  a box puts it back. Days
  planned in an older version are mapped onto the grid the first time they are
  opened: a readable start time goes on the box that time names **or nowhere**,
  never slid to the nearest free box. That mapping cannot be undone, so it
  reports how many blocks it placed **and the Day Start it placed them
  against** — and it runs only against a day shape you have confirmed in Day
  Settings: otherwise the blocks wait under *Outside the day* rather than being
  written permanently against a day shape the app guessed at. An unreadable
  settings file is one such guess; so is a settings file from any version
  before this one, which had no Day Settings, and so is a day time the app had
  to substitute because the file held something it could not read. The settings
  file itself records whether the four times were confirmed, so the guarantee
  holds across a relaunch and across an upgrade in either direction. Saving **Day Settings** is the way back, and
  the only way: it is the one screen that shows you the day's four times, so it
  is the one whose save tells the app they are yours. It keeps the unreadable
  file aside as
  `settings.json.unreadable-<date>-<time>` first, because saving replaces every
  setting in the file and not just the day's shape; if that copy cannot be
  made, nothing is overwritten; and if the new file cannot be written, the
  dialog says so, stays open, and puts the day's shape back instead of
  reporting a save that did not happen.
- **Every refusal says which refusal it is**: outside the day, running into
  lunch, that half hour already full, or — choosing a length for a block that
  is not on a box yet — *that block is not on a box yet*. Nothing is written
  and nothing moves. A release in the day column but on no box creates nothing
  and says so, for a task being moved as well as an item being added — the app
  does not pick an hour for you, and a gesture that did nothing silently would
  look exactly like one that missed.
- **Day Settings for the Plan screen** (⚙ in the Plan header): day start, lunch
  start and length, day end, and seven checkboxes for the weekdays that accept
  blocks. A drop onto a day that is not checked is refused with the reason. A
  time the app cannot read is rejected in the modal with the field named.
- **Blocks are readable before they are read.** The stripe down a task's left
  is its item's priority band, and depth is drawn as a three-bar stack (deep 3,
  medium 2, shallow 1, unset 1). The later boxes of a longer task are greyed,
  marked `↳`, and carry no drag and no menu — the box a task starts in is the
  one that owns it. Each continuation reads `same task`, except the last, which
  reads what the task leaves of it (`15m spare`): only the final box can have
  minutes to spare, and a middle box is spent in full. A dropped item's
  block takes the item's Work Block value as its length when it has one,
  otherwise 30 minutes.
- **The day summary reports three numbers, not one**: boxes used, time
  occupied, time planned. A 45-minute task occupies an hour of the day and
  plans 45 minutes of it, and one number would have to be wrong about one of
  them.
- **A demo instance that runs beside your real one.** `./start-demo.sh` starts
  a second, fully isolated copy of the app — its own database, settings,
  single-instance lock and logs under
  `~/Library/Application Support/GetMoreDone-Demo/` — seeded with sample items
  on its first launch. The new `GETMOREDONE_DATA_DIR` environment variable
  redirects the whole data directory, where `GETMOREDONE_DB` redirected only
  the database. Documented in `docs/DEMO_INSTALL.md`.

### Fixed

- **The Plan screen's time blocking did not work.** There was no way to change
  a block once created — `DatabaseManager` had no `update_time_block` at all —
  so a block's length could not be edited and the day could not be reordered.
  The date was a free-text field that silently wrote unusable dates, and the
  item list was not filtered by the selected date.
- **Dropping an item or reordering a block could hang the app.** The release
  handler destroyed the row widget whose own event it was still dispatching.
  Found by driving real Tk button events at the real row widgets; every test
  that called the handlers directly passed.
- **Dragging a block down moved it one place too far.** *(Superseded before
  release: there is no order to drag within. A drop names a box, and the drop
  either lands in one or is a cancelled drag.)* The drop position was counted
  against the rows as drawn, dragged block included, and passed to a function
  that counts against the list with that block already removed. A drop in a
  block's own lower gap moved it past the next block instead of doing nothing.
- **A block could be longer than a day, and then lie about its own end time.**
  The length ceiling was checked only in the dialog that asks you for a number.
  An item's Work Block value, which the item editor accepts as any integer, went
  straight through — so a Work Block of 5000 made a 5000-minute block whose
  stored end time was not its start plus its length. Both ways in now stop at
  1440 minutes, and a capped Work Block is reported rather than quietly applied.
- **Day Settings accepted an hour past 23.** A Day End of `24:00` or `25:00` was
  stored, which put the end of the day past every block the planner can make and
  retired the "past day end" warning permanently; `170:0` was stored as `99:59`,
  a value nobody typed. Times outside `00:00`–`23:59` are now rejected in the
  modal with the field named.
- **A settings file already holding one of those values was still read as
  given.** Rejecting them in the modal healed new input and left an existing
  file wrong forever — a Day End of `25:00` written by an earlier version kept
  the overrun warning switched off with nothing anywhere to say so. All three
  day-bound values are now read through a parser that refuses an hour of 24 or
  more and falls back to that field's default.
- **A day too full to write was written clamped rather than refused.**
  *(Superseded before release: the grid stops at Day End, so a day cannot run
  past what `HH:MM` can express and this ceiling is unreachable. The refusals
  that remain are the three the grid can actually give.)* The length ceiling
  bounds one block; running past the last time the app can express is a
  property of the whole day. Four blocks of exactly a day each are individually
  legal and together pass that point, where the fourth row would have been
  stored claiming 1440 minutes between two times 899 minutes apart.
- **Saving Day Settings re-timed only the day on screen.** *(Superseded before
  release: a block's box is stored relative to Day Start, so a save re-times
  every day by writing nothing at all.)* Day start, lunch and day end shape
  every planned day, so every other day was left holding times derived from
  settings that no longer existed.
- **Each block write and its derived times were two separate commits.**
  Between them, a newly dropped block had no times at all, and a resized one
  read as a 30-minute block claiming 90. A block's box, its order within that
  box and its clock times are now settled and written as one unit, and a
  refusal is raised before anything is written rather than rolled back.
- `tools/create_demo_data.py` could not run at all. It added `tools/src` to the
  import path instead of the repository's `src/`, so the script that both
  README.md and CLAUDE.md tell you to run failed with `ModuleNotFoundError`.
- The demo launcher's refusal to run against your real data directory compared
  the two paths only as strings, so three spellings of that directory got past
  it: a case variant (stock macOS volumes are case-insensitive), a firmlink
  path such as `/System/Volumes/Data/Users/...`, and `/` itself. It now
  compares case-folded names and directory identity, refuses the filesystem
  root, and refuses a `getmoredone.db` symlinked out of the demo directory.
- `./start.sh` could print an isolated data directory and then open the real
  production database: a value of one non-breaking space was non-empty to the
  shell and empty to `paths.py`. Both launchers now apply every path rule in
  Python, so the launcher and the app cannot disagree about where a launch
  goes.
- Reading the demo's item count spliced the path into a SQLite URI, so a `?` in
  it created a file during `--print-env` — the one command documented to create
  nothing — and a `%` made every launch reseed and double the demo's items.
- Both launchers hardcoded the macOS data directory, so on Linux the demo guard
  protected a directory the app never opens and `./start.sh` exported a
  database `python run.py` would not have chosen.
- `./start-demo.sh --printenv`, or any other typo, performed a full launch
  instead of reporting what it would do; it now exits 2. `./start.sh` forwards
  its arguments to `run.py`, so `--selftest` is no longer an ordinary GUI
  launch.

## [0.3.2] - 2026-10-02

### Added

- **Depth and Work Block on action items.** Two new scheduling hints set on the
  editor's **Priority** tab — **Depth** (Deep, Medium, Shallow) and **Work Block**
  (90, 60, or 30 minutes). Both echo in the **Action Plan** block beside Project,
  Wk Tactic, and Orig. Week. A **Schedule on Calendar** button on the same tab
  opens the calendar dialog with its Duration pre-filled from the Work Block.

## [0.3.1] - 2026-08-28

### Added

- **The timer now rewards finishing a thing, not running out of time.** Give an
  action a **Deliverable** — the crisp "done = ..." for it, a checkable artifact
  rather than a time-box. "Draft section 2's opening paragraph", not "work on
  the report for 25 minutes". The field is on the item editor, and the timer
  asks for one when you start a session on an action that belongs to a Project.

- **A "Done — deliverable complete" button on the timer**, available the whole
  time a session is running rather than only when the clock stops. Pressing it
  is what completes the work, so the reward attaches to what you made instead
  of to how long you sat there.

- **A savor step after a completed deliverable.** It shows you what you set out
  to do, says it is done, and asks you to look at it for five seconds. Early on
  in a project it appears every time; after fifteen completed deliverables it
  drops to roughly two in five, because a signal that arrives every single time
  stops carrying information. There is no "good job" in it anywhere — the words
  point at the artifact and at the effort, which is the whole idea.

- **An occasional celebration** — confetti, balloons or a chime — on about one
  completion in five, at random, in every phase. It is never guaranteed and
  never replaces the savor step; the moment a surprise becomes predictable it
  is just a cue.

### Changed

- **The timer window is now three clear areas.** The **timer** (deliverable, clock,
  and ▶ Start / ⏸ Pause / ⏹ Stop laid out like a recorder), the **music** (play, pause,
  and the track name — which used to be appended to the timer's own status line), and
  the **session actions**.

- **The deliverable is on the timer window.** It was typed into a dialog at the start and
  then never shown again — the one thing the reward depends on was the one thing you
  could not see. It now sits at the top with an **Edit** button. If an item has no
  deliverable, starting the timer asks for one; if it has one already, you are not asked
  to retype it.

- **Music no longer starts by itself.** Starting the timer used to start the music,
  which decided for you that this was a session with music in it. Only the Play button
  starts it now.

- **Finished and Continue are gone, and what replaced them says what it does.** Both of
  them quietly completed the action item and closed the window, which looked from the
  outside like nothing had happened — the window vanished and the task left Today. A
  session is now a record of work *on* a task, and it ends one of three ways:
  **Save Related - Close Timer** (saves the session and the time as a related record,
  task stays open), **Cancel Timer** (nothing is recorded at all — no session, no time,
  no note, no change to the item), and **Complete & Open Follow Up** (saves the record,
  completes the item, and opens the follow-up). Two of them close a task — Done, and
  Complete & Open Follow Up — but **only "Done — deliverable complete" counts one
  towards a project's reward phase.**

- **Fixed: the session buttons appeared to do nothing.** Pressing Stop and then any of
  them left the window sitting there. They were working — the dialog they opened was
  landing *behind* the always-on-top timer while holding the input grab, so it was
  invisible and swallowed every click. Every dialog the timer opens now raises itself
  properly.

- **The end of a break no longer ends the session.** It used to stop the timer
  and offer Finished/Continue, which quietly made the timer ringing the thing
  that decided your work was over. Now it asks: **Pause (rest)** or **Continue
  focus**, and neither completes anything. Stop still works exactly as before,
  and Finished/Continue still appear after you press it.

  Two consequences worth knowing. **Music now keeps playing through the end of a
  break** — it used to stop, because the break ending stopped the whole timer.
  That matches how Pause has always behaved (music is yours to control from the
  music buttons). And Finished/Continue are one click further away at the ring:
  press Stop first, or use **Done** if the deliverable is finished.

## [0.3.0] - 2026-08-21

### Changed

- **The app is now called daVIPA.** Same app, same data, new name — with the tagline
  *Vision · Planning · Action*. The window title, the sidebar and the app icon all
  follow it, and the downloads are now `daVIPA-mac.zip` and `daVIPA-win64.zip`.

  **Your existing items and settings are untouched and stay exactly where they are.**
  The folder they live in still reads `GetMoreDone` — on purpose and permanently.
  Renaming it would leave the app looking for your database in a place it had never
  written one, and everything would appear to be gone. The name on the outside
  changed; where your data lives did not.

### Added

- **A daVIPA colour theme**, selectable in Settings alongside the existing nine. It is
  built from the palette measured off the new app icon: a deep indigo ground, indigo
  and violet for surfaces and buttons, and crimson kept for things that are a signal
  rather than a surface — a ticked checkbox, a switch that is on. Every text-and-background
  pairing in it was checked for legibility; the weakest is comfortably past the accessibility
  standard and most are far past it.
- **The Windows app finally has its own icon.** Every Windows build until now shipped the
  generic one that PyInstaller supplies by default.

### Fixed

- **Choosing a theme now gives you that theme.** Selecting one that had been added
  recently silently reverted to Apple Grey on the next start, because the list of valid
  themes existed in two places and only one of them had been updated. There is now one
  list.
- **The main window's background now matches the theme you chose.** It had been painted
  in the theme from the *previous* launch — the window is created before the theme is
  applied, so it was always one behind. This affected every theme, and showed as a window
  background that did not match its own sidebar.

### Added

- **File an Action Item under a Project from the item editor.** A new **Set Project**
  button beside Set Wk Tactic opens a project picker that also creates a Project inline
  (**+ New Project**), so a new task and the project it belongs to can be created from one
  screen. **Clear Project** unfiles the item. Filing stamps the project's Annual Plan Element
  onto the item — the same rule as dragging onto a project in the Scheduler — and the link is
  only written when the selection actually changes, so an ordinary Save can never clear it.
- **An Action Plan block in the top left of the item editor**, showing the item's Project and
  Weekly Tactic together. The Weekly Tactic and Orig. Week fields moved here from the
  Organization tab, which now holds Group and Category only.
- **A follow-up inherits the original's Project**, the way it already inherited the weekly
  lineage. Previously a follow-up of a project task landed unfiled. It inherits exactly one
  project, since an Action Item belongs to exactly one — a follow-up of one of the older
  multi-filed rows lands on the first of them, and the drop is logged.

- **A Weekly Tactic link of its own.** `action_items.weekly_tactic_id` replaces the
  overloaded use of `parent_id`, which previously served both ordinary subtask nesting
  and the week bucket at the same time — so attaching a tactic silently destroyed a
  hierarchy, and setting a parent silently destroyed the tactic link. An item can now be
  both a subtask and week-filed. The migration moves existing week links across and
  leaves daily nesting untouched, reporting both counts.
- **One owner of week identity and week numbering** (`week_calendar.py`). Week numbers
  now carry their year: 2026-12-28 and 2027-01-01 are both ISO week 53, and a bare `53`
  cannot say which. A new **First week of year** rule (`iso`, `jan1`, `first_full`)
  defaults to `iso`, which is how every existing database was numbered.
- **Project start and end dates** on Project Boards. Informational only — never
  validated and never derived from the items on the board, because a project may span
  any timeframe.
- **`weekly_tactic_start_date`** on Action Items, recording the week an item was
  originally meant to start. Existing items are left blank; nothing is backfilled.
- **Changing an Action Item's start date re-files it into the right Weekly Tactic**,
  creating any missing Quarter, Month and Week records along the way — including across
  a year boundary. The item's dates move by whole weeks so a Thursday task stays on a
  Thursday, and an item never spans two weeks.
- **Completing an item re-files it to the week you completed it in**, while
  `weekly_tactic_start_date` goes on holding the week it was originally meant to start,
  so a push-out stays visible. Re-opening does not undo that.
- **A new year is built from your existing plan structure, not invented.** The vision
  element, segment and key field carry across; the editorial text — vision statement, key
  priorities, theme, objective — is left blank for you to write, and those rows are
  flagged so the app can tell a stub from something you wrote. When a save creates them,
  it says so.
- **A first-week-of-year setting** under Settings, and project start/end dates on Project
  Boards.

### Changed

- **The release workflow publishes once, after both builds succeed.** `build-windows`
  and `build-macos` each called `softprops/action-gh-release`, so a tagged run made two
  release calls. Whichever finished first created the public Release; if the other then
  failed, that Release stayed up carrying one platform's assets, because a failed job does
  not un-publish a Release another job already created. A single `publish` job now runs
  `needs: [build-windows, build-macos]`, downloads both artifacts and makes one release
  call, so a half-succeeded run publishes nothing. The release notes are generated once
  rather than once per platform.
- **Test-only dependencies moved to `requirements-dev.txt`.** `requirements.txt` is now the
  runtime set — the list that ships inside the binary. `requirements-dev.txt` includes it and
  adds pytest, so one install still gives a contributor everything. Two places had been
  carrying a hand-maintained copy of which packages were test-only: a `TEST_ONLY_PACKAGES`
  set in `tests/test_release_licensing.py` and a `grep -v '^pytest'` in `start.sh`. Both are
  gone; a third test-only package would have slipped past both and been treated as a shipped
  dependency.
- **`GoogleCalendarManager` reads its arguments before touching the filesystem.** Constructing
  it with explicit `credentials_file` and `token_file` created `~/.getmoredone` anyway and then
  never used it. The default location is now resolved by `paths.google_auth_dir()`, shared by
  the constructor and the two static checks that previously each hardcoded the path — changing
  only the constructor would have left `has_credentials()` looking somewhere else. The location is
  unchanged — always `~/.getmoredone`, which the Gmail importer, the launchd import job and the
  diagnostic scripts all share. The directory is created where the token is written, which also
  fixes an explicit `token_file` in a non-existent directory failing behind a warning and
  re-authenticating every run. `tools/diagnose_google_auth.py` now shares the same resolver instead
  of hardcoding the path, and the calendar dialog's "credentials not found" message names the path
  it actually checked rather than a hardcoded one.

- **An Action Item belongs to exactly one Project, on every screen.** The Projects
  screen's "Link Action Items" dialog used to *add* a project to an item while the
  Scheduler and the item editor *moved* it, so the same item could accumulate boards
  depending on which screen you used. Linking now moves the item everywhere. Because
  that means links get deleted, all three screens ask the same question before
  unfiling anything — naming the project you are filing under, how many links go, and
  what happens to the item's Annual Plan Element — and nothing is removed without an
  answer. Filing under a project replaces that plan element with the project's (or
  clears it, if the project has none); clearing the project clears it. All three were
  silent before.
- **Removing an item from a project removes only the project link.** Its Annual
  Plan Element stays, because you may be on the way to filing it under a different
  project and losing your place in the plan in between helps nobody. The Projects
  screen's **Unlink** button always behaved this way; **Clear Project** and dragging
  onto **No Project** used to clear the plan element as well, so the same intention
  had two outcomes depending on which control you reached for. Filing an item under
  a project still stamps that project's plan element onto it.
- **An Annual Plan Element can only be deleted when nothing is on it.** Deleting one
  used to detach every Action Item pointing at it — silently for an ordinary item,
  and leaving a Weekly Tactic in a state the app refuses to save. It now says which
  items are in the way, and deletes nothing until you have moved them.
- **A project decides its items' Annual Plan Element, including when it has none.**
  Moving an item to a project with no plan element used to leave the *previous*
  project's on the item, so it went on claiming a place in the plan belonging to a
  project it was no longer on — visible as the wrong Segment and Category in every
  list view.
- **Items already filed under several projects are reported, not quietly cleaned up.**
  The Projects screen names them above the board list, with how many projects each
  sits on, and the count appears at start-up. Nothing is deleted for you: each one is
  resolved the next time you choose a project for it.
- **Creating an Action Item from a Weekly Tactic uses the title you typed.** It used
  to prepend the tactic's context (`PW|LS|Blog - W34 - your title`) for tactics with
  an older-style title. The item's place in the plan comes from its Annual Plan
  Element and its parent tactic, not from the title text.
- **The Scheduler's "Unlinked (No Project)" box no longer loads every unlinked item
  in the database to show a count**, and says "showing N of M" if there are more than
  it fetched.

### Removed

- **Push to Next Day (the Reschedule dialog) and complete-and-create.** Neither had
  been reachable from anywhere in the app; both were kept alive only by their own
  tests. Rescheduling is unchanged — drag an item in the Scheduler, or edit its dates.

### Fixed

- **The test suite no longer flashes a window onto the screen on Linux.** Test
  windows are made fully transparent so they can be laid out and measured without
  being seen, but on Linux the transparency was lost whenever a window was
  re-shown — so a window appeared and took focus. It is now re-applied at that
  moment. This affected continuous integration, not the released app, and it is
  why the build had been failing since 20 August.

- **Renaming a life segment to a name another one already has, differing only in
  capitalisation, is now refused.** Creating one that way was already refused;
  renaming was not, so the same state could be reached through the segment editor.
  It matters because the two cannot be told apart afterwards: every link that
  resolves a segment by name gives up on both of them, permanently, and the startup
  check reports them as needing attention at every launch. The editor now explains
  the refusal and keeps the dialog open with what you typed, rather than saving or
  failing silently. A segment can still keep its own name, change its capitalisation,
  or take any name not already taken — and if your database already contains such a
  pair from before this check existed, both segments remain fully editable: you can
  still change their colour, description, order, retire one, or rename one of them to
  something free — which is the way out of the situation. What is refused is any save
  that would pull a *further* segment into the same trap.
- **A failed segment rename no longer leaves half of itself behind.** The name and the
  linked Vision Segment were written separately, so if the second write failed the
  first had already happened and the next unrelated save committed it — leaving one
  segment recorded under two different names. Both now succeed together or neither
  does, and a name clash the check could not foresee is explained in words rather than
  as a database error.

- **A plan element's Annual Initiative is found by its id and nothing else.** The
  lookup resolved by id — correct — and then also required the initiative's annual
  plan to carry the same year as the plan element. A plan element id identifies one
  plan element and a plan element carries one year, so that extra condition could
  never find a *different* initiative; it could only hide the right one. The year is
  stored separately on the plan, the plan element and the initiative, so any path
  that updates one without the others makes them disagree — and when they disagreed
  the initiative went invisible and the next assignment built a duplicate, which is
  the very bug this lookup was rewritten to prevent.

  Where the initiative is matched by its **title** instead — the one-time repair and
  the upgrade step, both used only for rows that have no id yet — the plan's year is
  now a tie-break rather than a requirement. An initiative whose plan agrees about the
  year is preferred; the wider set is only consulted when none does. Dropping the
  requirement outright would have let a same-titled initiative on a stale plan take
  the link, or made the repair see two candidates, decline to choose, and leave the
  caller to create a third.
- **A database upgraded from the oldest Vision Segment layout keeps the life segment
  each row was already attached to.** The upgrade knew the segment's id — the old row
  carried it — but wrote only the name and let a later step look the id up again from
  that name. If two life segments' names differed only in capitalisation, the lookup
  could not choose between them, so the row was left unlinked and reported as needing
  a human decision that the data had already made. The upgrade now keeps the id it
  was given, and still leaves a row unlinked when it genuinely points at a segment
  that no longer exists — or when two old rows collapse into one and disagree about
  which life segment they meant, which is reported for a person to settle rather than
  decided in favour of whichever row happened to sort first.

- **Renaming anything no longer breaks a link.** A segment, sub-segment, category,
  vision element key field, Project or Weekly Tactic can be renamed and every link
  survives. Renaming a segment used to make an ordinary date change on a filed Action
  Item **raise** — the item silently did not move — because the re-filing cascade
  resolved the segment by name, and `rename_vision_segment` updated only one of the
  two tables holding that name. Renaming a key field made the next assignment build a
  **second** Annual Initiative and Quarter Initiative for the same plan element,
  which accumulated silently.

  Four nullable id columns now hold those links (`annual_plan_elements` and
  `annual_vision_elements` gain `segment_description_id`, `vision_segments` gains one
  too, and `annual_initiatives` gains `annual_plan_element_id`). A migration backfills
  them from the current name once, at first launch. **It never guesses**: a row whose
  name matches nothing — or matches two segments differing only by case — is left
  unlinked and named in the report, because a wrong link is invisible where a missing
  one is not.

  Names are still shown, and a rename now refreshes every stored copy, including the
  Annual Initiative's derived title — unless you have edited that title yourself, in
  which case it is left alone.

  A user who has already renamed gets a report at startup naming every plan element
  with no resolvable segment, every orphaned initiative and every duplicate pair.
  Nothing ambiguous is repaired automatically: which of two duplicates holds work
  worth keeping is not a decision the app should make.

- **The test suite no longer has to steal keyboard focus.** Three tests build a real
  on-screen window to read geometry. `GETMOREDONE_NO_MAPPED_WINDOWS=1` now skips them, with a
  skip reason naming the variable so a suppressed run cannot be mistaken for a passing one.
  It is opt-in and `tests/test_ci_contract.py` asserts no workflow ever sets it.

- **A Weekly Tactic can no longer be filed under a Project**, which was never
  intended — the item editor already refused, the Projects screen's "Link Action
  Items" dialog did not. Filing one under a project with no Annual Plan Element
  stripped the tactic's own, leaving a row the app then refused to save.
- **The item editor no longer says "Saved" when it saved nothing.** If the item was
  deleted elsewhere while its editor was open — from a list, or a second editor
  window — Save reported success, closed the window and discarded every edit. It now
  says the item no longer exists and stays open.
- **A search in "Link Action Items" no longer leaves items selected that you cannot
  see.** Typing in the search box rebuilt the list with every checkbox cleared while
  the selection was kept behind the scenes, so "Link Selected" could re-file items
  that had scrolled out of the list entirely.
- **The item editor's Save and its Create Note both build a new item the same way.**
  They assembled the fields separately and had already disagreed twice about what a
  new item gets, so which button you pressed could change what was stored — most
  visibly the Annual Plan Element when a project and a weekly tactic were chosen
  together.
- **A Weekly Tactic left mid-week is now repaired instead of surviving forever.**
  When a tactic could not be moved onto its week start — because a duplicate
  already held that date — it was left where it was and never merged, because
  the dedupe grouped tactics by their raw start date. It now groups by the week
  a tactic belongs to, merges the duplicate, and moves the survivor onto the
  week start. The migration log says how many were moved.
- **Startup can no longer be blocked by an unreadable date.** A week item whose
  start date is not a date used to be able to make the unique-index step raise
  out of schema initialisation, and since nothing commits before that point,
  every later launch met the same state. Such rows are now reported and left
  alone rather than merged, and the index step declines with a reason instead of
  crashing.
- **The test suite no longer touches your real data.** One test opened the live
  database and ran migrations against it; several rewrote your real
  `settings.json`. Both are isolated now, with a session-level guard that fails
  the run if the real settings file is written. No data was lost.

- **The Who field works again.** Typing in Who did nothing — no contact dropdown, no
  error — because the autocomplete read three attributes (`suggestions_hide_job`,
  `contact_suggestions_frame`, `selected_contact_id`) that nothing ever initialised, so
  the first keystroke raised inside a Tk callback, where the traceback goes to stderr and
  the app carries on. The same hole could make saving a brand-new item fail with only a
  generic error message. The state now lives on the mixin that reads it.

- **Duplicate Weekly Tactics are merged**, one per Annual Plan Element per week, and a
  unique index keeps it that way. The surviving tactic keeps whichever row held more
  children, every reference is moved onto it before the other is deleted, and its title
  is re-derived — the real duplicate in the wild was titled `W8` for a week that is
  ISO week 9, so keeping the older row alone would have kept a wrong number.
- **A Weekly Tactic that cannot move now says so.** Only one tactic can occupy a week
  for a plan element, and a move onto an occupied week used to be reported as a clean
  save while nothing happened. The Today, Upcoming, All Items and Reschedule surfaces
  now tell you, and the reschedule history records where the item actually landed
  rather than where it was asked to go.
- **The weekly-items drag path reports what happened.** Dragging a plan element onto a
  week that already had a tactic produced no refresh, no message and no sign of
  rejection; the same drag with no week selected did nothing at all.



- **Two release-workflow steps could have succeeded while publishing nothing.**
  `actions/upload-artifact` defaults `if-no-files-found` to `warn`, and
  `softprops/action-gh-release` defaults `fail_on_unmatched_files` to `false` — so a
  glob matching nothing would have produced a green run with a missing artifact, or a
  public Release with correct notes and zero downloadable assets. Both now fail. The
  two are not equally strict — `if-no-files-found` fires only when a step's whole path
  set matches nothing, while `fail_on_unmatched_files` is per-pattern.

### Added

- **The release workflow can now sign and notarise the macOS build**, which removes the
  Gatekeeper prompt entirely. It is off until six Apple credentials are configured as
  repository secrets, and skips itself cleanly when they are absent — see
  `docs/CODE_SIGNING.md`. With credentials present, any signing failure fails the build
  rather than quietly publishing an unsigned one.

### Changed

- **Changing the project on an item that sits on several boards now asks first.**
  Filing is exclusive, so it removes the others; that used to be visible only as
  the "(+N more)" marker quietly disappearing. The project picker also says that
  filing an item files it under the project's Annual Plan Element.
- **The Context box is gone from the Item Editor, and the Context column from Today,
  Upcoming, All Items, Completed and Hierarchical.** Context was never a field of its
  own — only the front half of the Title string, rejoined on save — and it only read
  back out of titles whose prefix ended in a week marker (`W8`), so most items showed
  it empty while their title still carried the prefix. Title now holds and saves the
  whole title verbatim; no stored title changes. The Scheduler still colours rows by
  segment and subsegment, which is derived from the same title prefix.

- **The item editor's Duplicate button is gone; Add Follow-up is the one copy path.** A
  follow-up is a copy that also keeps the link back to the original, and it now saves the
  edits on screen before copying — a guard the Duplicate path had and the follow-up path
  did not, so a follow-up used to be built from the stored row while on-screen edits were
  left behind.
- **Item editor buttons re-paired**: Cancel sits beside Timer, Add Follow-up beside Add
  Subtasks (renamed from "Add Sub-tasks"), Set Parent beside Show Related, and Set Wk Tactic
  beside Set Project.
- Gatekeeper instructions now lead with the macOS 15 (Sequoia) System Settings route.
  Apple removed the Control-click override in macOS 15, so the old advice was wrong for
  every current Mac.
- All GitHub Actions moved off the deprecated Node 20 runtime: `actions/checkout` v7,
  `actions/setup-python` v7, `actions/upload-artifact` v7,
  `softprops/action-gh-release` v3.

## [0.2.0] - 2026-08-18

The first release whose binaries actually run.

Versions v0.1.0, v0.1.2 and v0.1.05 (February 2026) shipped binaries that
crashed on launch before showing a window — see "Fixed" below. This release
skips to 0.2.0 rather than reusing a version number that already has a
published release.

### Added

- **Downloadable builds for macOS and Windows**, published on the Releases page
  with a SHA-256 checksum beside each archive.
- **`LICENSE`** — proprietary and source-available: free to use, copyright
  retained, redistribution and commercial use reserved.
- **`THIRD_PARTY_NOTICES.md`** — every runtime dependency with its licence, plus
  the pygame LGPL notice and relink statement. A verbatim copy of the LGPL ships
  with the application.
- **`INSTALL.md`** — download, the macOS Gatekeeper step, run-from-source,
  checksum verification, optional Google and music setup, where data is stored,
  and how to uninstall.
- **`run.py --selftest`** — a headless startup check (resources, themes, theme
  application, database) that exits non-zero when a build is broken. CI runs it
  against the packaged binary on both platforms, so a bundle that cannot start
  never becomes a release.
- **Test CI** (`.github/workflows/tests.yml`) — the full suite on Python 3.11,
  3.12 and 3.13, headless under xvfb so the GUI tests genuinely run.

### Fixed

- **Every previously built binary crashed on launch.** `GetMoreDone.spec`
  bundled only `assets/`, while the app loads its colour theme from
  `themes/`, so packaged builds died with `FileNotFoundError` before showing a
  window. Themes are now bundled, and a broken bundle degrades to the built-in
  theme instead of crashing.
- **Windows builds were never verified.** The release workflow now runs the
  packaged executable's selftest on a real Windows runner before publishing.
- Two test files passed only when collected after another file that happened to
  set up `sys.path` first; run alone they errored.
- `build_mac.sh` fell back to the system Python when no virtualenv was present,
  then invoked `./venv/bin/pyinstaller` regardless — the fallback could never
  have worked.
- An unknown or corrupt theme name in `settings.json` could raise during
  startup, before any window existed to report it.

### Changed

- **The download is 68 MB instead of 160 MB.** PyInstaller was bundling a
  Google API discovery document for every Google API in existence — 569 files,
  around 93 MB — while the app uses exactly two of them.
- **The date picker no longer uses `tkcalendar`**, which is GPLv3 and cannot
  ship inside a binary under this licence. It is reimplemented on Python's
  standard `calendar` module, keeps the same interface, honours the
  first-day-of-week setting, and now follows the active theme instead of
  hard-coded colours.
- The Google auth diagnostic moved from `test_auth.py` at the repository root to
  `tools/diagnose_google_auth.py`. It was never a test.
- Root-level test files moved under `tests/`.

### Known limitations

- **Builds are unsigned.** macOS requires a one-time quarantine step, documented
  in `INSTALL.md`; Windows may show a SmartScreen warning.
- No Linux binary. Linux runs from source.
- No auto-update. New versions are downloaded manually.
- No bundled music. Point Settings at a folder of your own.

[Unreleased]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.13...HEAD
[0.3.13]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.12...v0.3.13
[0.3.12]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.11...v0.3.12
[0.3.11]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.10...v0.3.11
[0.3.10]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.9...v0.3.10
[0.3.9]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.8...v0.3.9
[0.3.8]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.7...v0.3.8
[0.3.7]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.6...v0.3.7
[0.3.6]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.5...v0.3.6
[0.3.5]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.4...v0.3.5
[0.3.4]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.2...v0.3.4
[0.3.2]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/dbgnvan2/daVIPA/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/dbgnvan2/daVIPA/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/dbgnvan2/daVIPA/releases/tag/v0.2.0
