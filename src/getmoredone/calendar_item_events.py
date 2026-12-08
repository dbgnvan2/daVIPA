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

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from .db_manager import DatabaseManager
from .models import ItemLink


class ItemMissing(RuntimeError):
    """The Action Item this event was for is no longer in the database."""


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
    after an event was created with no link, and whatever the client raises
    (``ConsentNotCompleted``, ``RuntimeError``, ``CalendarEventMissing``)
    untouched -- a failure to sign in or to reach Google is the client's to
    describe, not this function's to reword.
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

        return ItemEventOutcome(url=url, event_id=event_id)
    finally:
        db.close()
