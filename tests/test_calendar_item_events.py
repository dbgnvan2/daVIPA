"""GCH-M3 — the item's calendar event, its link, and its meeting flags.

Spec: docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3

``create_event_for_item`` is what the item dialog's Create button used to do
inline on the Tk thread. These assert on the **database rows** rather than on
return values: a function that says it linked an event and did not is the
failure mode worth testing (P6), and the rows are what the Links tab reads.

Every ``DatabaseManager`` here takes an explicit ``tmp_path`` database — the
default path is the user's real one, and ``__init__`` runs migrations.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from src.getmoredone import calendar_item_events as cie
from src.getmoredone.calendar_item_events import (
    CreateAlreadyRunning,
    EventLinkMissing,
    EventRecordFailed,
    ItemEventRequest,
    ItemMissing,
    already_running_message,
    claim_item_event,
    claimed_item_event,
    create_event_for_item,
    item_event_in_flight,
    release_item_event,
)
from src.getmoredone.db_manager import DatabaseManager
from src.getmoredone.models import ActionItem


@pytest.fixture
def db_path(tmp_path):
    """A real database with one open item in it, and its path."""
    path = str(tmp_path / "items.db")
    db = DatabaseManager(db_path=path)
    try:
        item_id = db.create_action_item(
            ActionItem(who="Self", title="Write the brief")
        )
    finally:
        db.close()
    return path, item_id


def _request(item_id, **overrides):
    fields = dict(
        item_id=item_id,
        summary="Write the brief",
        start=datetime(2026, 12, 9, 9, 30),
        duration_minutes=45,
    )
    fields.update(overrides)
    return ItemEventRequest(**fields)


class _FakeClient:
    """A calendar that records what it was asked for and answers in kind."""

    def __init__(self, event=None, raises=None):
        self._event = event if event is not None else {
            "id": "evt-1",
            "htmlLink": "https://calendar.google.com/event?eid=evt-1",
        }
        self._raises = raises
        self.calls = []

    def create_event(self, **kwargs):
        self.calls.append(kwargs)
        if self._raises is not None:
            raise self._raises
        return self._event


def _read(path, item_id):
    """The item row and its links, read on a fresh connection."""
    db = DatabaseManager(db_path=path)
    try:
        return db.get_action_item(item_id), db.get_item_links(item_id)
    finally:
        db.close()


# --- GCH-M3.1 — the whole side effect ---------------------------------------


def test_gchm31_the_link_and_the_meeting_flags_reach_the_database(db_path):
    """GCH-M3.1 — one link of the right type, and the item marked a meeting.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Read back on a connection the function did not use, because "it returned
    an outcome" and "the row says so" are different claims, and only the second
    is what the Links tab will show.
    """
    path, item_id = db_path
    client = _FakeClient()

    outcome = create_event_for_item(
        _request(item_id), client=client, db_path=path
    )

    assert outcome.url == "https://calendar.google.com/event?eid=evt-1"
    assert outcome.event_id == "evt-1"

    item, links = _read(path, item_id)
    assert len(links) == 1
    assert links[0].url == outcome.url
    assert links[0].link_type == "google_calendar"
    assert links[0].label == "Calendar: Write the brief"
    assert item.is_meeting is True
    assert item.meeting_start_time == "2026-12-09T09:30:00"


def test_gchm31a_the_event_body_is_the_request(db_path):
    """GCH-M3.1 — the form's fields reach the client unchanged.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The extraction's contract: this is the dialog's own call, moved, so the
    summary, the start, the duration and the three optional fields must arrive
    as the dialog sent them — and an empty attendee list must arrive as None,
    which is what ``create_event`` treats as "no guests".
    """
    path, item_id = db_path
    client = _FakeClient()

    create_event_for_item(
        _request(
            item_id,
            description="Two pages",
            location="Room 4",
            attendees=["a@example.com"],
        ),
        client=client,
        db_path=path,
    )

    assert client.calls == [{
        "summary": "Write the brief",
        "start_datetime": datetime(2026, 12, 9, 9, 30),
        "duration_minutes": 45,
        "description": "Two pages",
        "location": "Room 4",
        "attendees": ["a@example.com"],
    }]

    client_without = _FakeClient()
    create_event_for_item(
        _request(item_id, attendees=[]), client=client_without, db_path=path
    )
    assert client_without.calls[0]["attendees"] is None


# --- GCH-M3.2 / M3.3 — the failures write nothing ---------------------------


def test_gchm32_a_response_without_a_link_is_a_failure(db_path):
    """GCH-M3.2 — no ``htmlLink`` means no link written, and a raise.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The dialog's own behaviour, preserved: it reported "Event created but no
    link returned" and wrote nothing. That the event is then on the calendar
    with no record here is GCH-A7, filed and deliberately unchanged.
    """
    path, item_id = db_path
    client = _FakeClient(event={"id": "evt-2"})

    with pytest.raises(EventLinkMissing) as raised:
        create_event_for_item(_request(item_id), client=client, db_path=path)

    assert "no link returned" in str(raised.value)
    item, links = _read(path, item_id)
    assert links == []
    assert item.is_meeting is False


def test_gchm33_a_failed_create_leaves_the_item_untouched(db_path):
    """GCH-M3.3 — a client that raises writes nothing at all.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The interrupted-sign-in case as the database sees it: the client raises
    before any event exists, so the item must not come back marked as a
    meeting with a time on it.
    """
    path, item_id = db_path
    client = _FakeClient(raises=RuntimeError("Failed to create event: 503"))

    with pytest.raises(RuntimeError, match="503"):
        create_event_for_item(_request(item_id), client=client, db_path=path)

    item, links = _read(path, item_id)
    assert links == []
    assert item.is_meeting is False
    assert item.meeting_start_time is None


def test_gchm33a_a_deleted_item_refuses_before_anything_is_created(db_path):
    """GCH-M3.3 — a row deleted meanwhile is refused, and no event is made.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The item is read before the event is created, so a dialog left open over a
    deletion cannot put an event on the calendar for an item that no longer
    exists. The client proves it by never being called.
    """
    path, item_id = db_path
    client = _FakeClient()

    with pytest.raises(ItemMissing):
        create_event_for_item(
            _request("no-such-item"), client=client, db_path=path
        )

    assert client.calls == [], "nothing reached the calendar"


# --- GCH-M3.4 — the connection the worker owns ------------------------------


def test_gchm34_the_worker_owns_its_connection(db_path, monkeypatch):
    """GCH-M3.4 — the function opens and closes its own database.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    This is what lets the create run on a worker thread: the dialog's
    ``DatabaseManager`` belongs to the Tk thread. Opened from the path it was
    given and closed on the way out, failures included — a leaked connection
    per create would hold a SQLite handle for the life of the process.
    """
    import src.getmoredone.calendar_item_events as module

    path, item_id = db_path
    opened = []
    closed = []
    real = module.DatabaseManager

    class Watched(real):
        def __init__(self, db_path=None):
            opened.append(db_path)
            super().__init__(db_path=db_path)

        def close(self):
            closed.append(True)
            super().close()

    monkeypatch.setattr(module, "DatabaseManager", Watched)

    create_event_for_item(_request(item_id), client=_FakeClient(), db_path=path)
    assert opened == [path]
    assert len(closed) == 1

    with pytest.raises(RuntimeError):
        create_event_for_item(
            _request(item_id),
            client=_FakeClient(raises=RuntimeError("boom")),
            db_path=path,
        )
    assert opened == [path, path]
    assert len(closed) == 2, "closed even when the create raised"


# --- GCH-M3.6 — one create per item at a time -------------------------------


@pytest.fixture(autouse=True)
def no_stale_claims():
    """The in-flight registry is module state; no test may inherit it."""
    cie._CREATES_IN_FLIGHT.clear()
    yield
    cie._CREATES_IN_FLIGHT.clear()


def test_gchm36_a_second_claim_on_the_same_item_is_refused(db_path):
    """GCH-M3.6 — the slot is taken once.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test
    """
    path, item_id = db_path

    assert claim_item_event(path, item_id) is True
    assert claim_item_event(path, item_id) is False
    assert item_event_in_flight(path, item_id) is True

    release_item_event(path, item_id)
    assert item_event_in_flight(path, item_id) is False
    assert claim_item_event(path, item_id) is True


def test_gchm36a_the_slot_is_per_item_and_per_database(db_path, tmp_path):
    """GCH-M3.6 — a claim on one item does not block another.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Keyed by path as well as id because a fixture, or a second window, may be
    on another database entirely, where the same id is a different row.
    """
    path, item_id = db_path

    assert claim_item_event(path, item_id) is True
    assert claim_item_event(path, "another-item") is True
    assert claim_item_event(str(tmp_path / "other.db"), item_id) is True


def test_gchm36b_the_context_manager_gives_the_slot_back_on_a_failure(db_path):
    """GCH-M3.6 — however the block ends, the item is schedulable again.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test
    """
    path, item_id = db_path

    with pytest.raises(ValueError):
        with claimed_item_event(path, item_id):
            raise ValueError("the create blew up")

    assert item_event_in_flight(path, item_id) is False

    with claimed_item_event(path, item_id):
        with pytest.raises(CreateAlreadyRunning) as taken:
            with claimed_item_event(path, item_id):
                pass
    assert str(taken.value) == already_running_message()


# --- GCH-M3.7 — Google has the event and this database does not -------------


class _FailingLinkDb:
    """A manager whose link write fails, wrapping a real one."""

    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def add_item_link(self, link):
        raise RuntimeError("disk I/O error")


def test_gchm37_a_write_that_fails_after_the_event_says_do_not_retry(
    db_path, monkeypatch
):
    """GCH-M3.7 — the event exists; the message must say so.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The remote insert is committed and cannot be taken back. Reported as a
    flat failure, the user retried and booked the meeting twice — so this
    failure carries the link and tells them not to.
    """
    path, item_id = db_path
    real = DatabaseManager

    def failing(db_path=None):
        return _FailingLinkDb(real(db_path=db_path))

    monkeypatch.setattr(
        "src.getmoredone.calendar_item_events.DatabaseManager", failing
    )
    client = _FakeClient()

    with pytest.raises(EventRecordFailed) as failure:
        create_event_for_item(_request(item_id), client=client, db_path=path)

    assert failure.value.url == "https://calendar.google.com/event?eid=evt-1"
    assert "already on your calendar" in str(failure.value)
    assert "Do not create it again" in str(failure.value)
    assert len(client.calls) == 1, "the event was created once"


def test_gchm37a_a_half_written_record_is_rolled_back(db_path, monkeypatch):
    """GCH-M3.7 — the link without the flags is not left behind.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Two writes, so the transaction matters as much as the message: a row with
    a calendar link and ``is_meeting`` false reads as half-scheduled, and
    nothing downstream can tell it from a user who unticked the box.
    """
    path, item_id = db_path
    real = DatabaseManager

    class _FailingUpdateDb:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def update_action_item(self, item):
            raise RuntimeError("disk I/O error")

    monkeypatch.setattr(
        "src.getmoredone.calendar_item_events.DatabaseManager",
        lambda db_path=None: _FailingUpdateDb(real(db_path=db_path)),
    )

    with pytest.raises(EventRecordFailed):
        create_event_for_item(_request(item_id), client=_FakeClient(), db_path=path)

    item, links = _read(path, item_id)
    assert links == [], "the link survived a rolled-back record"
    assert item.is_meeting is not True
