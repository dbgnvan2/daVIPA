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

import logging
import sqlite3
from datetime import datetime

import pytest

from src.getmoredone import calendar_item_events as cie
from src.getmoredone import database
from src.getmoredone.calendar_item_events import (
    EventLinkMissing,
    EventRecordFailed,
    ItemEventRequest,
    ItemMissing,
    already_running_message,
    claim_item_event,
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
def calendar_log(tmp_path, monkeypatch):
    """The real calendar-event logger, writing into ``tmp_path``.

    Autouse, and it yields the log file's path. Two jobs: it gives the
    file-based assertions somewhere to read, and it keeps every test in this
    file out of the user's real application data folder, which is where
    ``get_calendar_event_logger`` would otherwise put ``calendar_events.log``.
    The logger is process-wide state, so its handlers are saved and restored.
    """
    monkeypatch.setattr(cie, "app_data_dir_path", lambda: tmp_path)
    logger = logging.getLogger(cie.LOGGER_NAME)
    saved, propagated = list(logger.handlers), logger.propagate
    for handler in saved:
        logger.removeHandler(handler)
    yield tmp_path / cie.LOG_FILENAME
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)
    for handler in saved:
        logger.addHandler(handler)
    logger.propagate = propagated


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


def test_gchm36b_the_refusal_names_the_create_that_is_already_running(db_path):
    """GCH-M3.6 — the sentence a refused second Create shows.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The caller writes this into a label rather than raising, so the message is
    module state and not an exception's text. It has to say that something is
    running and that waiting is the thing to do — "already running" alone
    reads as a refusal with no way forward.
    """
    message = already_running_message()

    assert "already" in message.lower()
    assert "wait" in message.lower()
    assert item_event_in_flight(*db_path) is False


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


# --- GCH-M3.9 — a locked database is transient --------------------------


class _LockedOnceDb:
    """A manager whose link write is locked for the first N attempts."""

    def __init__(self, inner, failures):
        self._inner = inner
        self.remaining = failures
        self.attempts = 0

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def add_item_link(self, link):
        self.attempts += 1
        if self.remaining > 0:
            self.remaining -= 1
            raise sqlite3.OperationalError("database is locked")
        return self._inner.add_item_link(link)


def test_gchm39_a_locked_database_is_retried_before_it_is_terminal(
    db_path, monkeypatch
):
    """GCH-M3.9 — a lock that clears does not become "do not create it again".

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The message this path raises is a permanent verdict on an event that
    exists: the user is told to go and look at their calendar and not to try
    again. A database the running app held for a second or two does not
    deserve one (P1), and the block rolls back cleanly, so re-running it is
    safe. Asserted on the row, not on the exception that did not happen.
    """
    path, item_id = db_path
    real = DatabaseManager
    made = []

    def locked_once(db_path=None):
        wrapper = _LockedOnceDb(real(db_path=db_path), failures=2)
        made.append(wrapper)
        return wrapper

    monkeypatch.setattr(
        "src.getmoredone.calendar_item_events.DatabaseManager", locked_once
    )
    slept = []
    monkeypatch.setattr(cie.time, "sleep", lambda s: slept.append(s))

    outcome = create_event_for_item(
        _request(item_id), client=_FakeClient(), db_path=path
    )

    assert made[0].attempts == 3, "the write was tried until it worked"
    assert slept == [0.5, 1.0], "it backed off between attempts"

    item, links = _read(path, item_id)
    assert len(links) == 1 and links[0].url == outcome.url
    assert item.is_meeting is True


def test_gchm39a_a_lock_that_never_clears_is_terminal_in_the_end(
    db_path, monkeypatch
):
    """GCH-M3.9 — bounded. Three attempts, then the honest failure.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The retry must not become its own hang: the user is sitting in front of a
    dialog waiting for it.
    """
    path, item_id = db_path
    real = DatabaseManager
    made = []

    def always_locked(db_path=None):
        wrapper = _LockedOnceDb(real(db_path=db_path), failures=99)
        made.append(wrapper)
        return wrapper

    monkeypatch.setattr(
        "src.getmoredone.calendar_item_events.DatabaseManager", always_locked
    )
    monkeypatch.setattr(cie.time, "sleep", lambda s: None)

    with pytest.raises(EventRecordFailed) as failure:
        create_event_for_item(
            _request(item_id), client=_FakeClient(), db_path=path
        )

    assert made[0].attempts == cie.RECORD_ATTEMPTS
    assert failure.value.url == "https://calendar.google.com/event?eid=evt-1"


def test_gchm39b_a_failure_that_cannot_clear_is_not_retried(
    db_path, monkeypatch
):
    """GCH-M3.9 — only the lock family is retried.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    A disk error or a deleted row does not improve by being asked again, and
    the seconds spent asking are seconds of a dialog that says nothing.
    """
    path, item_id = db_path
    real = DatabaseManager
    made = []

    class _Broken(_LockedOnceDb):
        def add_item_link(self, link):
            self.attempts += 1
            raise RuntimeError("disk I/O error")

    def broken(db_path=None):
        wrapper = _Broken(real(db_path=db_path), failures=0)
        made.append(wrapper)
        return wrapper

    monkeypatch.setattr(
        "src.getmoredone.calendar_item_events.DatabaseManager", broken
    )
    slept = []
    monkeypatch.setattr(cie.time, "sleep", lambda s: slept.append(s))

    with pytest.raises(EventRecordFailed):
        create_event_for_item(
            _request(item_id), client=_FakeClient(), db_path=path
        )

    assert made[0].attempts == 1, "a terminal failure was asked twice"
    assert slept == []


# --- GCH-M3.10 — the worker writes only what it owns ------------------------


def test_gchm310_a_concurrent_edit_is_not_reverted(db_path, monkeypatch):
    """GCH-M3.10 — a title saved during the create survives it.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    ``update_action_item`` is a full-object save, so writing back the copy
    read before the remote call reverts every column the user touched while it
    ran — and D4 invites them to close the dialog and carry on working. The
    remote call here stands in for that window: it edits the row the way
    another screen's Save would, from its own connection.
    """
    path, item_id = db_path

    class _EditingClient(_FakeClient):
        def create_event(self, **kwargs):
            other = DatabaseManager(db_path=path)
            try:
                item = other.get_action_item(item_id)
                item.title = "Write the brief (rescoped)"
                item.importance = 5
                item.description = "rescoped in another window"
                other.update_action_item(item)
            finally:
                other.close()
            return super().create_event(**kwargs)

    outcome = create_event_for_item(
        _request(item_id), client=_EditingClient(), db_path=path
    )

    item, links = _read(path, item_id)
    assert item.title == "Write the brief (rescoped)", "the edit was reverted"
    assert item.importance == 5
    assert item.description == "rescoped in another window"
    assert item.is_meeting is True
    assert item.meeting_start_time == "2026-12-09T09:30:00"
    assert links[0].url == outcome.url


# --- GCH-M3.11 — the orphan event outlives the widgets ---------------------


def test_gchm311_an_event_that_could_not_be_recorded_is_logged(
    db_path, monkeypatch, calendar_log
):
    """GCH-M3.11 — the URL reaches the log, not only a label.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Everything downstream of the raise is a chain of Tk widgets, every one of
    which can be torn down before the sentence is read. If the log does not
    hold the link, an event exists that nothing in this installation can name
    (P2).
    """
    path, item_id = db_path
    real = DatabaseManager
    monkeypatch.setattr(
        "src.getmoredone.calendar_item_events.DatabaseManager",
        lambda db_path=None: _FailingLinkDb(real(db_path=db_path)),
    )

    with pytest.raises(EventRecordFailed):
        create_event_for_item(
            _request(item_id), client=_FakeClient(), db_path=path
        )

    # The file, not ``caplog``: a captured record proves only that the call was
    # made. This application configures no root handler, so a logger without
    # one of its own drops the line in the running app — and the whole claim
    # here is that something survives the process.
    assert calendar_log.exists(), "the log file the app will look in is not there"
    logged = calendar_log.read_text(encoding="utf-8")
    assert "https://calendar.google.com/event?eid=evt-1" in logged
    assert f"item={item_id}" in logged, (
        "the record does not say which item the orphan event belongs to"
    )


# --- GCH-M3.12 — the logger has a handler that outlives the process --------


def test_gchm312_the_logger_writes_somewhere_that_outlives_the_process(
    tmp_path, monkeypatch
):
    """GCH-M3.12 — the record goes to a file, on its own, with no root config.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Found by running the real thing rather than the suite: ``run.py`` and
    ``app.py`` configure no logging at all, so GCH-M3.11's first version —
    ``logging.getLogger(__name__)`` — discarded its INFO line at the root's
    default level and sent its ERROR line to ``logging.lastResort``, which is
    stderr and is nowhere in a packaged ``.app``. Asserted with the root
    deliberately left bare and ``propagate`` required False, because a logger
    that needs a root handler is a logger this application does not have.
    """
    monkeypatch.setattr(cie, "app_data_dir_path", lambda: tmp_path)
    logger = logging.getLogger(cie.LOGGER_NAME)
    saved, propagated = list(logger.handlers), logger.propagate
    for handler in saved:
        logger.removeHandler(handler)
    try:
        built = cie.get_calendar_event_logger()

        assert built.handlers, "no handler: every record is discarded"
        assert built.propagate is False, (
            "propagation is the root's job, and this app has no root handler"
        )
        assert built.level == logging.INFO

        built.info("a created event")
        for handler in built.handlers:
            handler.flush()

        written = tmp_path / cie.LOG_FILENAME
        assert written.exists()
        assert "a created event" in written.read_text(encoding="utf-8")

        assert cie.get_calendar_event_logger() is built, "not idempotent"
        assert len(built.handlers) == 1, "a second call added a second handler"
    finally:
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)
        for handler in saved:
            logger.addHandler(handler)
        logger.propagate = propagated


# --- GCH-M3.9c — the lock at the commit, where a retry could duplicate -----


def test_gchm39c_a_lock_at_the_commit_does_not_duplicate_the_link(
    db_path, monkeypatch
):
    """GCH-M3.9 — retried from the far end of the block, still one link.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The other lock tests fail the first write, where a retry is trivially
    safe. The lock the running app actually causes surfaces at
    ``force_commit`` (``db_manager.py``'s ``else`` arm), after the insert and
    the update have run — the one shape where retrying could leave two
    ``google_calendar`` links on the item. ``transaction`` rolls back before
    re-raising, which is what makes the retry safe; this is the test that says
    so out loud.
    """
    path, item_id = db_path
    real_force = database._DeferredCommitConnection.force_commit
    state = {"armed": False, "remaining": 2, "commits": 0}

    def flaky(self):
        if not state["armed"]:
            return real_force(self)
        state["commits"] += 1
        if state["remaining"] > 0:
            state["remaining"] -= 1
            raise sqlite3.OperationalError("database is locked")
        return real_force(self)

    monkeypatch.setattr(
        database._DeferredCommitConnection, "force_commit", flaky
    )
    monkeypatch.setattr(cie.time, "sleep", lambda s: None)

    class _ArmingClient(_FakeClient):
        def create_event(self, **kwargs):
            # Armed here, not in the fixture: the worker's own
            # ``DatabaseManager`` runs the migration pass first, and those
            # commits are not what this test is about.
            state["armed"] = True
            return super().create_event(**kwargs)

    outcome = create_event_for_item(
        _request(item_id), client=_ArmingClient(), db_path=path
    )
    state["armed"] = False

    assert state["commits"] == 3, "the commit was not retried"
    item, links = _read(path, item_id)
    assert len(links) == 1, "the retry left a second calendar link"
    assert links[0].url == outcome.url
    assert item.is_meeting is True
