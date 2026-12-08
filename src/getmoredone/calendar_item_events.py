"""Creating a Google Calendar event for one Action Item, off the UI thread.

Purpose: GCH-M3 -- the work the item dialog's Create button does, in a
         callable with no Tk in it, so it can run on a worker thread and write
         through its own database connection.
Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
Tests:   tests/test_calendar_item_events.py

This is an extraction, not a new feature. The event body, the single
``ItemLink`` of type ``google_calendar``, its ``Calendar: <title>`` label, the
``is_meeting`` flag and ``meeting_start_time`` are all what
``screens/calendar_dialog.py`` wrote before this module existed. Two things
changed, both forced by the thread move:

- **The connection.** The dialog's ``DatabaseManager`` belongs to the Tk
  thread, so this opens its own from a path, the way ``calendar_exporter`` and
  the Plan export's worker do.
- **The item is read here, before the event is created.** The dialog held an
  ``ActionItem`` loaded when it opened and wrote that object back. Reading it
  on the connection that will write it is what P8 asks for, and checking it
  first means a row deleted meanwhile refuses *before* an event exists rather
  than after.

Opening the created event in a browser is not here: it is reporting, and
reporting stays with the widgets.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from .db_manager import DatabaseManager
from .models import ItemLink
from .paths import app_data_dir_path

#: One owner of the calendar-event logger, in the shape every other logger in
#: this application takes.
#:
#: Purpose: GCH-M3.12 -- the application configures no root handler, so a bare
#:          ``logging.getLogger(__name__)`` discards INFO outright and sends
#:          ERROR to ``logging.lastResort``, which is stderr: nowhere at all in
#:          a packaged .app. GCH-M3.11's whole claim is that an event Google
#:          accepted and this database did not record survives every teardown
#:          path, and a record with no handler survives nothing.
#: Tests:   tests/test_calendar_item_events.py::test_gchm312_the_logger_writes_somewhere_that_outlives_the_process
LOGGER_NAME = "getmoredone.calendar_events"
LOG_FILENAME = "calendar_events.log"


def get_calendar_event_logger() -> logging.Logger:
    """The calendar-event logger, with its file handler attached.

    Idempotent -- a logger that already has handlers is returned untouched.
    Falls back to a stream if the log file cannot be opened, because a
    read-only data directory must not stop a create, and ``propagate`` has to
    be turned off either way: left True with no root handler, ``lastResort``
    would drop the INFO line this exists to keep.
    """
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    try:
        handler = logging.FileHandler(
            app_data_dir_path() / LOG_FILENAME, encoding="utf-8"
        )
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.propagate = False
    return logger


#: How hard to try to write the record for an event Google has already
#: accepted, before giving up and telling the user it exists unrecorded.
#:
#: Purpose: GCH-M3.9 -- a locked database is transient, and the first version
#:          of GCH-M3.7 turned it into "do not create it again" (P1).
#: Tests:   tests/test_calendar_item_events.py::test_gchm39_a_locked_database_is_retried_before_it_is_terminal
#:
#: The running app holds the only other connection, ``sqlite3.connect`` passes
#: no ``timeout=`` so the ceiling is SQLite's 5-second default, and the worker
#: opens its own connection -- so ``database is locked`` is the likeliest
#: failure in that block, and it is exactly the one worth retrying. The remote
#: half of this function already has timeout, retry and backoff; this is the
#: local half of the same rule.
RECORD_ATTEMPTS = 3
RECORD_BACKOFF_SECONDS = 0.5

#: The creates running now, keyed by ``(database path, item id)``.
#:
#: Purpose: GCH-M3.6 -- one calendar event per item at a time, across dialogs.
#: Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
#: Tests:   tests/test_calendar_item_events.py::test_gchm36_a_second_claim_on_the_same_item_is_refused
#:
#: The dialog's own re-entrancy flag is per instance, and closing the dialog
#: mid-create is deliberately allowed (D4), so the user can open the item
#: again and press Create while the first worker is still sitting in a browser
#: consent. ``create_event`` is not idempotent across two client instances --
#: ``_new_event_id`` mints a fresh id per call -- so that sequence booked the
#: meeting twice. Keyed by path as well as id because a test fixture, or a
#: second window, may be on another database entirely. The shape is
#: ``plan.py``'s ``_claim_export``, which names the same hazard.
_CREATES_IN_FLIGHT: set = set()
_CREATES_LOCK = threading.Lock()


def _key(db_path, item_id) -> tuple:
    return (str(db_path), str(item_id))


def claim_item_event(db_path, item_id) -> bool:
    """Take the one create slot for this item, or report that it is taken.

    Test-and-add under the lock, because the test and the add have to be one
    step: two callers that checked first and added afterwards would both see
    an empty set.
    """
    key = _key(db_path, item_id)
    with _CREATES_LOCK:
        if key in _CREATES_IN_FLIGHT:
            return False
        _CREATES_IN_FLIGHT.add(key)
        return True


def release_item_event(db_path, item_id) -> None:
    """Give the slot back. Called from whichever thread finishes with it."""
    with _CREATES_LOCK:
        _CREATES_IN_FLIGHT.discard(_key(db_path, item_id))


def item_event_in_flight(db_path, item_id) -> bool:
    """Whether a create for this item is running now, in any dialog."""
    with _CREATES_LOCK:
        return _key(db_path, item_id) in _CREATES_IN_FLIGHT


def already_running_message() -> str:
    """What to say when a create for this item is already under way.

    A function, not an inline string, for the same reason as
    ``consent_timed_out_message``: a test has something to disagree with.
    """
    return (
        "A calendar event for this item is already being created. "
        "Wait for it to finish before starting another."
    )


def event_recorded_badly_message(url: str) -> str:
    """What to say when Google has the event and this app does not.

    Purpose: GCH-M3.7 -- the user must not retry a create that already
             booked the meeting (P6: the failure is real, but so is the event).
    """
    return (
        "The event was created in Google Calendar, but this app could not "
        "record it. Do not create it again — it is already on your calendar:\n"
        f"{url}"
    )


class ItemMissing(RuntimeError):
    """The Action Item this event was for is no longer in the database."""


class EventRecordFailed(RuntimeError):
    """Google accepted the event; writing it to this database did not.

    Purpose: GCH-M3.7 -- the half-done state the module docstring used not to
             name. Carries the link so the user can reach the event that
             exists, and says not to retry.
    """

    def __init__(self, message: str, url: str):
        super().__init__(message)
        self.url = url


class EventLinkMissing(RuntimeError):
    """Google accepted the event but returned no link to it.

    The event exists on the calendar and this app has no record of it --
    preserved from the dialog's own wording and behaviour, and filed as
    ``GCH-A7``. Nothing is written when this is raised.
    """


@dataclass(frozen=True)
class ItemEventRequest:
    """The form, validated, with no widgets left in it."""

    item_id: str
    summary: str
    start: datetime
    duration_minutes: int
    description: Optional[str] = None
    location: Optional[str] = None
    attendees: Optional[List[str]] = None


@dataclass(frozen=True)
class ItemEventOutcome:
    """What the caller needs to report: the link, and the id behind it."""

    url: str
    event_id: Optional[str] = None


def _record_event(db, request: "ItemEventRequest", url: str) -> None:
    """Write the link and the meeting flags as one unit.

    Purpose: GCH-M3.7 / M3.10 -- the record, and only the record.
    Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests:   tests/test_calendar_item_events.py::test_gchm310_a_concurrent_edit_is_not_reverted

    The row is read again **here**, inside the transaction, rather than reused
    from the copy taken before the remote call. ``update_action_item`` is a
    full-object save -- every column comes from the object it is handed -- and
    the remote call in between can take as long as a 30-second transport plus
    its backoff. D4 invites the user to close this dialog and carry on working,
    so a title they edited and saved during the create was being written back
    to what it was when the dialog opened. That is the same stale-copy defect
    GCH-M3.8 fixed on the editor's side; this is the worker's side of it.
    """
    with db.transaction():
        item = db.get_action_item(request.item_id)
        if item is None:
            raise ItemMissing(
                "This item was deleted while its calendar event was being "
                "created."
            )

        db.add_item_link(
            ItemLink(
                item_id=request.item_id,
                url=url,
                label=f"Calendar: {request.summary}",
                link_type="google_calendar",
            )
        )

        item.is_meeting = True
        item.meeting_start_time = request.start.isoformat()
        db.update_action_item(item)


def create_event_for_item(
    request: ItemEventRequest,
    *,
    client,
    db_path: Optional[str] = None,
) -> ItemEventOutcome:
    """Create the event, link it to the item, and mark the item a meeting.

    Purpose: GCH-M3.1 -- one callable for the whole side effect, so the dialog
             has something to hand a worker thread.
    Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests:   tests/test_calendar_item_events.py::test_gchm31_the_link_and_the_meeting_flags_reach_the_database

    ``client`` is an already-built calendar client -- built by the caller, on
    the caller's thread, because building one is what signs in. ``db_path`` is
    opened and closed here.

    Raises ``ItemMissing`` before anything is created, ``EventLinkMissing``
    after an event was created with no link, ``EventRecordFailed`` after an
    event was created that this database would not record, and whatever the
    client raises (``ConsentNotCompleted``, ``RuntimeError``,
    ``CalendarEventMissing``) untouched -- a failure to sign in or to reach
    Google is the client's to describe, not this function's to reword.

    It does not take the in-flight claim itself: the caller takes it before
    the worker exists, so a second Create can be refused on the thread that
    can say so (``claim_item_event``).
    """
    db = DatabaseManager(db_path=db_path)
    try:
        item = db.get_action_item(request.item_id)
        if item is None:
            raise ItemMissing(
                "This item no longer exists — it was deleted elsewhere. "
                "Nothing was added to your calendar."
            )

        event: Dict[str, Any] = client.create_event(
            summary=request.summary,
            start_datetime=request.start,
            duration_minutes=request.duration_minutes,
            description=request.description,
            location=request.location,
            attendees=request.attendees or None,
        )

        url = (event or {}).get("htmlLink")
        event_id = (event or {}).get("id")
        if not url:
            raise EventLinkMissing("Event created but no link returned")

        # One unit, retried, and its failure is its own outcome.
        #
        # GCH-M3.7 -- the event above is committed on Google's side and cannot
        # be taken back. A write that fails here used to reach the dialog as
        # "Unexpected error", which says nothing about the event that exists,
        # so the user retried and booked the meeting twice. Two writes, so the
        # transaction matters as well: the link without the flags, or the
        # flags without the link, is a row that reads as half-scheduled.
        #
        # GCH-M3.9 -- and retried before it is called terminal. The message
        # this raises tells the user not to create the event again, which is
        # a permanent verdict; a database locked for a second or two does not
        # deserve one (P1). The block rolls back cleanly, so re-running it is
        # safe.
        last_error = None
        for attempt in range(1, RECORD_ATTEMPTS + 1):
            try:
                _record_event(db, request, url)
                return ItemEventOutcome(url=url, event_id=event_id)
            except sqlite3.OperationalError as error:
                # The retryable family, and the only one here: the running app
                # holds the other connection, and "database is locked" clears
                # on its own. Everything else below is terminal at the first
                # attempt -- a deleted row and a disk error do not improve by
                # being asked again, and the user is waiting.
                last_error = error
                if attempt == RECORD_ATTEMPTS:
                    break
                time.sleep(RECORD_BACKOFF_SECONDS * (2 ** (attempt - 1)))
            except Exception as error:  # noqa: BLE001 - re-raised, named below
                last_error = error
                break

        # Before the exception leaves this thread: the sentence below reaches
        # the user through a chain of Tk widgets, and every one of them can be
        # torn down by the time it lands. The log is the durable record that
        # an event exists which this database does not know about (P2).
        get_calendar_event_logger().error(
            "calendar event created but not recorded: item=%s url=%s: %s",
            request.item_id, url, last_error,
        )
        raise EventRecordFailed(
            event_recorded_badly_message(url), url
        ) from last_error
    finally:
        db.close()
