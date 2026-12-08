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

import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from .db_manager import DatabaseManager
from .models import ItemLink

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


@contextmanager
def claimed_item_event(db_path, item_id):
    """Hold the slot for a block, and give it back however the block ends."""
    if not claim_item_event(db_path, item_id):
        raise CreateAlreadyRunning(already_running_message())
    try:
        yield
    finally:
        release_item_event(db_path, item_id)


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


class CreateAlreadyRunning(RuntimeError):
    """A create for this item is already in flight (GCH-M3.6)."""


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
    can say so (``claimed_item_event``).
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

        # One unit, and its failure is its own outcome.
        #
        # GCH-M3.7 -- the event above is committed on Google's side and cannot
        # be taken back. A write that fails here used to reach the dialog as
        # "Unexpected error", which says nothing about the event that exists,
        # so the user retried and booked the meeting twice. Two writes, so the
        # transaction matters as well: the link without the flags, or the
        # flags without the link, is a row that reads as half-scheduled.
        try:
            with db.transaction():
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
        except Exception as error:  # noqa: BLE001 - re-raised, named
            raise EventRecordFailed(
                event_recorded_badly_message(url), url
            ) from error

        return ItemEventOutcome(url=url, event_id=event_id)
    finally:
        db.close()
