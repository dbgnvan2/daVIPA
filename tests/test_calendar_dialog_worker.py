"""GCH-M2 / GCH-M4 — the Create button does nothing slow on the Tk thread.

Spec: docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2

The reported bug: ``create_event`` was a Tk callback that built the calendar
client inline, so an interrupted browser consent left the Tk thread inside
``run_local_server`` waiting for a redirect that never came — every window in
the application frozen until the process was killed.

These drive the real dialog with a fake client. The worker is joined and the
poll is called directly, rather than pumping the event loop, so nothing here
depends on timing. No window is mapped: the root is withdrawn, as everywhere
else in this suite.
"""

from __future__ import annotations

import logging
import threading
import tkinter
from datetime import datetime

import customtkinter as ctk
import pytest

from src.getmoredone import google_calendar as gc
from src.getmoredone.db_manager import DatabaseManager
from src.getmoredone.models import ActionItem
from src.getmoredone import calendar_item_events as cie
from src.getmoredone.calendar_item_events import already_running_message
from src.getmoredone.screens import calendar_dialog as calendar_dialog_module
from tests.thread_refs import capture_threads, widgets_reachable_from
from src.getmoredone.screens.calendar_dialog import (
    CalendarEventDialog,
    missing_credentials_message,
)

# Run in a second pytest process in CI (.github/workflows/tests.yml): these
# tests start worker threads, and with them in the main process the suite
# crashed natively in later tests (GC-T3, tests/test_ci_contract.py).
pytestmark = pytest.mark.worker_threads


@pytest.fixture(autouse=True)
def calendar_log(tmp_path, monkeypatch):
    """The real calendar-event logger, writing into ``tmp_path``.

    Autouse, as in ``test_calendar_item_events.py`` and for the same two
    reasons: the file-based assertions need somewhere to read, and no test may
    drop ``calendar_events.log`` into the user's real application data folder.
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


@pytest.fixture
def root():
    window = ctk.CTk()
    window.withdraw()
    yield window
    window.destroy()


@pytest.fixture
def db(tmp_path):
    """A real manager on a tmp_path database, with one item in it.

    Explicit ``db_path``: the default resolves to the user's real application
    database and ``__init__`` migrates it.
    """
    manager = DatabaseManager(db_path=str(tmp_path / "dialog.db"))
    manager.item_id = manager.create_action_item(
        ActionItem(who="Self", title="Write the brief")
    )
    yield manager
    manager.close()


@pytest.fixture
def connected(monkeypatch):
    """Libraries present and credentials on disk, without either being true."""
    monkeypatch.setattr(
        gc.GoogleCalendarManager, "is_available", staticmethod(lambda: True)
    )
    monkeypatch.setattr(
        gc.GoogleCalendarManager,
        "has_credentials",
        staticmethod(lambda credentials_file=None: True),
    )


class _FakeClient:
    """A calendar that answers, and remembers which thread asked."""

    def __init__(self, event=None, raises=None, gate=None):
        self._event = event if event is not None else {
            "id": "evt-1",
            "htmlLink": "https://calendar.google.com/event?eid=evt-1",
        }
        self._raises = raises
        self._gate = gate
        self.threads = []

    def create_event(self, **kwargs):
        self.threads.append(threading.get_ident())
        if self._gate is not None:
            self._gate.wait(timeout=5)
        if self._raises is not None:
            raise self._raises
        return self._event


def _open(root, db, **kwargs):
    """The dialog, filled in enough to create, with the browser stubbed out."""
    dialog = CalendarEventDialog(root, db, db.item_id, **kwargs)
    dialog.date_entry.delete(0, "end")
    dialog.date_entry.insert(0, "2026-12-09")
    # The created event is opened in a browser by the reporting half; nothing
    # in a test may open one.
    dialog._opened = []
    return dialog


@pytest.fixture
def no_browser(monkeypatch):
    import webbrowser

    opened = []
    monkeypatch.setattr(webbrowser, "open", lambda url, *a, **k: opened.append(url))
    return opened


def _settle(dialog):
    """Let the worker finish, then run the poll on this (the Tk) thread."""
    thread = dialog._create_thread
    assert thread is not None, "no worker was started"
    thread.join(timeout=5)
    assert not thread.is_alive(), "the worker did not finish"
    dialog._poll_create()


# --- GCH-M2.1 / M2.2 — the button, and the thread ---------------------------


def test_gchm21_the_button_disables_before_the_work_starts(
    root, db, connected, no_browser
):
    """GCH-M2.1 — Create is disabled while the create runs.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    Observed while the worker is held open, not after it has finished: a
    disable-then-enable that happened entirely inside one callback would be
    invisible to the user and would also pass a weaker test.
    """
    gate = threading.Event()
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient(gate=gate)
    try:
        dialog.create_event()

        assert dialog.btn_create.cget("state") == "disabled"
        assert dialog._create_running is True

        gate.set()
        _settle(dialog)
    finally:
        gate.set()
        if dialog.winfo_exists():
            dialog.destroy()


def test_gchm22_the_create_runs_off_the_tk_thread(root, db, connected, no_browser):
    """GCH-M2.2 — the client is built and called on a worker, never on Tk.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    This is the fix itself. Building the client is what signs in, and signing
    in waits on a browser; the thread that does it must not be the one running
    the event loop. Both the factory and the API call record their thread.
    """
    tk_thread = threading.get_ident()
    client = _FakeClient()
    factory_threads = []

    dialog = _open(root, db)

    def factory():
        factory_threads.append(threading.get_ident())
        return client

    dialog.calendar_client_factory = factory
    try:
        dialog.create_event()
        _settle(dialog)

        assert factory_threads and tk_thread not in factory_threads, (
            "the client was built on the Tk thread — signing in there is the "
            "freeze this batch removes"
        )
        assert client.threads and tk_thread not in client.threads
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


def test_gchm22a_a_created_event_closes_the_dialog_and_hands_back_the_link(
    root, db, connected, no_browser
):
    """GCH-M2.2 — the opener still gets ``result``, and the tab still opens.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    ``item_editor.create_calendar_event`` reads ``dialog.result`` after
    ``wait_window`` to decide whether to reload the item, so the move to a
    worker must not change what it finds.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()
    dialog.create_event()
    _settle(dialog)

    assert dialog.result == "https://calendar.google.com/event?eid=evt-1"
    assert no_browser == [dialog.result]
    assert not dialog.winfo_exists(), "a created event closes the dialog"


# --- GCH-M2.3 — every refusal gives the button back -------------------------


@pytest.mark.parametrize(
    "spoil, expected",
    [
        (lambda d: d.title_entry.delete(0, "end"), "Event title is required"),
        (
            lambda d: (d.date_entry.delete(0, "end"), d.date_entry.insert(0, "nope")),
            "Invalid date format. Use YYYY-MM-DD",
        ),
        (
            lambda d: (d.hour_entry.delete(0, "end"), d.hour_entry.insert(0, "99")),
            "Invalid time. Hour: 1-12, Minute: 0-59",
        ),
        (
            lambda d: (
                d.duration_entry.delete(0, "end"), d.duration_entry.insert(0, "0")
            ),
            "Invalid duration. Must be a positive number",
        ),
    ],
)
def test_gchm23_each_refusal_gives_the_button_back(
    root, db, connected, spoil, expected
):
    """GCH-M2.3 — a refused form says why, starts nothing, stays usable.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    The messages are the ones the dialog carried before the work moved, so a
    refactor that silently reworded them fails here.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: pytest.fail(
        "a refused form reached the calendar"
    )
    try:
        spoil(dialog)
        dialog.create_event()

        assert dialog.error_label.cget("text") == expected
        assert dialog.btn_create.cget("state") == "normal"
        assert getattr(dialog, "_create_thread", None) is None
        assert getattr(dialog, "_create_running", False) is False
    finally:
        dialog.destroy()


def test_gchm23a_missing_credentials_refuse_before_any_worker(root, db, monkeypatch):
    """GCH-M2.3 — no ``credentials.json`` is still a refusal, not a sign-in.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test
    """
    monkeypatch.setattr(
        gc.GoogleCalendarManager, "is_available", staticmethod(lambda: True)
    )
    monkeypatch.setattr(
        gc.GoogleCalendarManager,
        "has_credentials",
        staticmethod(lambda credentials_file=None: False),
    )
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: pytest.fail("it tried to sign in")
    try:
        dialog.create_event()

        assert dialog.error_label.cget("text") == missing_credentials_message()
        assert dialog.btn_create.cget("state") == "normal"
        assert getattr(dialog, "_create_thread", None) is None
    finally:
        dialog.destroy()


# --- GCH-M2.4 / M2.5 — the hand-off ----------------------------------------


def test_gchm24_the_worker_touches_no_widget(root, db, connected, no_browser):
    """GCH-M2.4 — the worker leaves a result; the Tk thread does the reporting.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    Proved by the gap: after the worker has finished and before the poll runs,
    the label still reads what the Tk thread last set and the dialog is still
    open. A worker that wrote to widgets itself — or called ``after`` — would
    have changed one of those, and calling into Tcl from a second thread is
    what wedges this app.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()
    try:
        dialog.create_event()
        dialog._create_thread.join(timeout=5)

        assert dialog._create_box.value is not None, "the worker reported"
        assert dialog.error_label.cget("text") == "Creating calendar event..."
        assert dialog.winfo_exists(), "only the poll may close the dialog"
        assert dialog.result is None

        dialog._poll_create()
        assert dialog.result is not None
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


def test_gchm24a_the_poll_is_scheduled_on_the_tk_thread(root, db, connected):
    """GCH-M2.4 — starting a create schedules the collection.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    Without a scheduled poll the worker's result is never collected and the
    button never comes back, which is the failure mode this whole shape exists
    to avoid.
    """
    gate = threading.Event()
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient(gate=gate)
    try:
        dialog.create_event()
        assert dialog._create_poll_id is not None
    finally:
        gate.set()
        dialog._create_thread.join(timeout=5)
        dialog.destroy()


def test_gchm25_a_worker_that_vanishes_is_reported(root, db, connected):
    """GCH-M2.5 — a dead worker with no result ends in a message, not silence.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    Close to unreachable, because the worker has a top-level guard — and a
    button that never comes back is the worst possible way to find out it was
    reached.
    """
    dialog = _open(root, db)
    try:
        dialog._create_running = True
        dialog._create_box = None
        dialog._create_thread = threading.Thread(target=lambda: None)
        dialog._create_thread.start()
        dialog._create_thread.join(timeout=5)
        dialog.btn_create.configure(state="disabled")

        dialog._poll_create()

        assert dialog.error_label.cget("text") == (
            "The calendar event stopped without reporting a result"
        )
        assert dialog.btn_create.cget("state") == "normal"
        assert dialog._create_running is False
    finally:
        dialog.destroy()


def test_gchm25a_a_result_that_lands_between_the_two_reads_is_not_a_failure(
    root, db, connected, no_browser
):
    """GCH-M2.5 — the double read, so a finished create is never called dead.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    The worker records its result and *then* exits, so there is a window where
    the result is absent on the first read and the thread is already finished.
    Simulated by a thread that is dead before the poll runs, with the result
    arriving between the two reads.
    """
    from src.getmoredone.calendar_item_events import ItemEventOutcome

    dialog = _open(root, db)
    try:
        dead = threading.Thread(target=lambda: None)
        dead.start()
        dead.join(timeout=5)
        dialog._create_running = True
        dialog._create_thread = dead
        dialog.btn_create.configure(state="disabled")

        landing = ItemEventOutcome(url="https://example.test/evt", event_id="e")
        reads = []

        class _LateBox:
            """None on the first read, the outcome on the second."""

            @property
            def value(self):
                reads.append(1)
                return None if len(reads) == 1 else ("outcome", landing)

        dialog._create_box = _LateBox()
        dialog._poll_create()

        assert dialog.result == "https://example.test/evt"
        assert "stopped without reporting" not in dialog.error_label.cget("text")
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


# --- GCH-M2.6 — the reported bug, as the user sees it afterwards -------------


def test_gchm26_an_abandoned_consent_reaches_the_error_label(
    root, db, connected
):
    """GCH-M2.6 — an interrupted sign-in leaves a usable dialog and a reason.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    The whole bug, end to end: the sign-in is abandoned, and instead of a
    frozen application the user gets the dialog back with the message that
    says to try again. The message is not prefixed with "Calendar error:" —
    it already names the step and the remedy.
    """
    dialog = _open(root, db)

    def factory():
        raise gc.ConsentNotCompleted(gc.consent_timed_out_message())

    dialog.calendar_client_factory = factory
    try:
        dialog.create_event()
        _settle(dialog)

        assert dialog.error_label.cget("text") == gc.consent_timed_out_message()
        assert dialog.btn_create.cget("state") == "normal"
        assert dialog.winfo_exists(), "a failed sign-in leaves the form to retry"
        assert dialog.result is None
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


def test_gchm26a_an_ordinary_calendar_failure_keeps_its_prefix(
    root, db, connected
):
    """GCH-M2.6 — a plain ``RuntimeError`` is still reported as before.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    The paired test: the un-prefixed branch above would also pass if the prefix
    had been dropped for everything, which would reword every other calendar
    failure the dialog reports.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient(
        raises=RuntimeError("Failed to create event: 503")
    )
    try:
        dialog.create_event()
        _settle(dialog)

        assert dialog.error_label.cget("text") == (
            "Calendar error: Failed to create event: 503"
        )
        assert dialog.btn_create.cget("state") == "normal"
    finally:
        dialog.destroy()


# --- GCH-M3.5 — closing early does not lose the event -----------------------


def test_gchm35_an_early_close_does_not_lose_the_link(
    root, db, connected, no_browser, tmp_path
):
    """GCH-M3.5 — a dialog closed mid-create still records the event.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Cancel stays enabled during a create (D4), which is only safe because the
    worker writes through its own connection. The link has to be in the
    database afterwards even though no widget survived to report it — an event
    on the user's calendar that this app has no record of is the outcome worth
    preventing.
    """
    gate = threading.Event()
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient(gate=gate)
    dialog.create_event()
    worker = dialog._create_thread

    dialog.destroy()
    assert not dialog.winfo_exists()

    gate.set()
    worker.join(timeout=5)
    assert not worker.is_alive()

    fresh = DatabaseManager(db_path=db.db.db_path)
    try:
        links = fresh.get_item_links(db.item_id)
        item = fresh.get_action_item(db.item_id)
    finally:
        fresh.close()

    assert [link.url for link in links] == [
        "https://calendar.google.com/event?eid=evt-1"
    ]
    assert item.is_meeting is True


def test_gchm35a_the_poll_of_a_closed_dialog_touches_no_widget(
    root, db, connected, no_browser
):
    """GCH-M3.5 — a poll that fires after the close reports without widgets.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Configuring a destroyed widget raises inside a Tk callback, where this app
    has nowhere to show it, and opening a browser window by itself minutes
    after the user walked away is not reporting either.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()
    dialog.create_event()
    dialog._create_thread.join(timeout=5)
    dialog.destroy()

    dialog._poll_create()  # must not raise

    assert no_browser == [], "a closed dialog opened a browser window"


def test_gchm38_a_create_landing_after_the_close_reaches_the_opener(
    root, db, connected, no_browser
):
    """GCH-M3.8 — the opener is told, because nothing else can tell it.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    ``wait_window`` has already returned by the time this lands, so the
    dialog's ``result`` is read and gone. Before this callback the item editor
    went on holding a copy of the item with ``is_meeting`` false, and its next
    Save wrote that false over the worker's write.
    """
    landed = []
    dialog = _open(root, db, on_create_finished=lambda url, message: landed.append(
        (url, message)
    ))
    dialog.calendar_client_factory = lambda: _FakeClient()
    dialog.create_event()
    dialog._create_thread.join(timeout=5)
    dialog.destroy()

    dialog._poll_create()

    assert landed == [
        ("https://calendar.google.com/event?eid=evt-1", None)
    ], "the create that landed after the close was not reported to the opener"


def test_gchm38a_a_failure_after_the_close_reaches_the_opener_too(
    root, db, connected, no_browser
):
    """GCH-M3.8 — a failure the user must act on is not lost with the dialog.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    ``EventRecordFailed`` is the reason this path exists: an event is on the
    user's calendar that this database has no record of, and the sentence
    saying so has nowhere else to go.
    """
    landed = []
    dialog = _open(root, db, on_create_finished=lambda url, message: landed.append(
        (url, message)
    ))
    dialog.calendar_client_factory = lambda: _FakeClient(
        raises=RuntimeError("the network went away")
    )
    dialog.create_event()
    dialog._create_thread.join(timeout=5)
    dialog.destroy()

    dialog._poll_create()

    assert landed == [(None, "Calendar error: the network went away")]


def test_gchm35b_destroy_leaves_the_poll_running(root, db, connected):
    """GCH-M3.5 / M3.8 — closing does not cancel the pending callback.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    This replaces a test that asserted the opposite. The behaviour changed
    intentionally: cancelling the poll on ``destroy`` is what left the item
    editor holding a stale copy of the item, because the only code that could
    tell it the create had landed never ran. The poll is scheduled on the
    parent so it outlives this widget.
    """
    gate = threading.Event()
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient(gate=gate)
    dialog.create_event()
    assert dialog._create_poll_id is not None

    dialog.destroy()
    assert dialog._create_poll_id is not None, "the poll was cancelled"

    gate.set()
    dialog._create_thread.join(timeout=5)
    root.after_cancel(dialog._create_poll_id)


def test_gchm35c_the_poll_is_scheduled_on_the_parent(root, db, connected):
    """GCH-M3.8 — the host outlives the dialog, which is the whole point.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test
    """
    dialog = _open(root, db)

    assert dialog._poll_host() is root

    dialog.destroy()


# --- GCH-M4 — who may open a browser ---------------------------------------


def test_gchm41_the_dialog_may_still_sign_in(root, db, monkeypatch):
    """GCH-M4.1 — the dialog's own client is the interactive one.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m4
    Tests: this test

    The paired positive for the background paths below. This dialog is where
    ``not_connected_message`` sends people to connect, so a batch that made
    every client non-interactive would leave the app with no way to sign in at
    all — and the sign-in is safe here now only because it happens on a worker
    with a bounded wait.
    """
    built = []

    class Recorder:
        def __init__(self, *args, **kwargs):
            built.append(kwargs)

    monkeypatch.setattr(gc, "GoogleCalendarManager", Recorder)
    dialog = _open(root, db)
    try:
        client = dialog.calendar_client()

        assert isinstance(client, Recorder)
        assert built == [{}], "no allow_interactive=False on the one gesture"
    finally:
        dialog.destroy()


def test_gchm42_background_paths_still_refuse_to_sign_in(monkeypatch):
    """GCH-M4.2 — the export's client stays non-interactive.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m4
    Tests: this test

    Re-asserted here rather than trusted: the Plan export and the commitments
    refresh build their client on worker threads that may also run
    automatically, with no dialog to host a consent. A browser opened there
    waits on nobody.
    """
    from types import SimpleNamespace

    from src.getmoredone.screens.plan import PlanScreen

    built = []

    class Recorder:
        def __init__(self, *args, **kwargs):
            built.append(kwargs)

    monkeypatch.setattr(gc, "GoogleCalendarManager", Recorder)

    PlanScreen.calendar_client(SimpleNamespace())

    assert built == [{"allow_interactive": False}]


# --- GCH-M3.6 / M2.7 — a second create, and a poll that cannot be scheduled --


def test_gchm36_a_second_dialog_cannot_create_the_same_event(
    root, db, connected
):
    """GCH-M3.6 — one create per item, across dialogs.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The sequence that booked two meetings: Create, cancel while the worker is
    still in a browser consent, reopen the item, Create again. The dialog's
    own re-entrancy flag is per instance, so it saw nothing.
    """
    gate = threading.Event()
    first = _open(root, db)
    first.calendar_client_factory = lambda: _FakeClient(gate=gate)
    first.create_event()
    assert first._create_thread is not None

    first.destroy()  # the user cancels; the worker is still gated

    second = _open(root, db)
    second_client = _FakeClient()
    second.calendar_client_factory = lambda: second_client
    second.create_event()

    assert getattr(second, "_create_thread", None) is None, (
        "a second worker was started"
    )
    assert second.error_label.cget("text") == already_running_message()
    assert second.btn_create.cget("state") == "normal"
    assert second_client.threads == [], "the second dialog reached the calendar"

    gate.set()
    first._create_thread.join(timeout=5)
    root.after_cancel(first._create_poll_id)
    second.destroy()


def test_gchm36a_the_slot_comes_back_when_the_create_finishes(
    root, db, connected, no_browser
):
    """GCH-M3.6 — a finished create does not block the item for ever.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()
    dialog.create_event()
    dialog._create_thread.join(timeout=5)

    assert not cie.item_event_in_flight(db.db.db_path, db.item_id)

    dialog._poll_create()


def test_gchm36b_a_refused_create_does_not_consume_the_slot(
    root, db, connected
):
    """GCH-M3.6 — a create that never starts takes nothing with it.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The claim is taken before the worker exists, so a failure between the two
    had to give it back or the item was unschedulable for the life of the
    process. The worker's own ``finally`` cannot cover this: there is no
    worker, which is exactly the case.
    """
    import src.getmoredone.screens.calendar_dialog as cd

    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()

    def no_threads(*args, **kwargs):
        raise RuntimeError("can't start new thread")

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(cd.threading, "Thread", no_threads)
    try:
        dialog.create_event()
    finally:
        monkeypatch.undo()

    assert getattr(dialog, "_create_thread", None) is None, (
        "a worker was started after all, so this is not the no-worker path"
    )
    assert not cie.item_event_in_flight(db.db.db_path, db.item_id), (
        "the item is unschedulable for the life of the process"
    )
    assert dialog.btn_create.cget("state") == "normal"
    assert "Could not start the calendar event" in dialog.error_label.cget("text")

    dialog.destroy()


def test_gchm27_a_poll_that_cannot_be_scheduled_gives_the_button_back(
    root, db, connected
):
    """GCH-M2.7 — losing the schedule is reported, not swallowed.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
    Tests: this test

    ``_poll_create`` is the only thing that re-enables the button, so a
    schedule that silently failed left the dialog disabled with no code path
    able to revive it.
    """
    class _NoAfter:
        def after(self, *args, **kwargs):
            raise RuntimeError("the interpreter said no")

    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()
    dialog._poll_host = lambda: _NoAfter()
    dialog.create_event()

    assert dialog.btn_create.cget("state") == "normal"
    assert "Could not watch for the calendar event" in dialog.error_label.cget("text")

    thread = getattr(dialog, "_create_thread", None)
    if thread is not None:
        thread.join(timeout=5)
    dialog.destroy()


def test_gchm38b_a_record_failure_carries_its_link_to_the_opener(
    root, db, connected, no_browser, monkeypatch
):
    """GCH-M3.8 / M3.7 — the orphan event's URL arrives whole, end to end.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Driven through the real chain — worker, poll, opener callback — with the
    database write failing for real rather than a stand-in exception. The
    sentence the user acts on names the event that exists; a link lost
    anywhere along this chain is a meeting they will book twice.
    """
    real = DatabaseManager

    class _FailingLinkDb:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def add_item_link(self, link):
            raise RuntimeError("disk I/O error")

    monkeypatch.setattr(
        cie, "DatabaseManager",
        lambda db_path=None: _FailingLinkDb(real(db_path=db_path)),
    )

    landed = []
    dialog = _open(
        root, db,
        on_create_finished=lambda url, message: landed.append((url, message)),
    )
    dialog.calendar_client_factory = lambda: _FakeClient()

    dialog.create_event()
    dialog._create_thread.join(timeout=5)
    dialog.destroy()
    dialog._poll_create()

    assert len(landed) == 1
    url, message = landed[0]
    assert url is None, "nothing was recorded, so nothing landed"
    assert "https://calendar.google.com/event?eid=evt-1" in message
    assert "Do not create it again" in message
    assert no_browser == [], "a failed create opened a browser tab"


def test_gchm36c_a_widget_failure_before_the_worker_frees_the_slot(
    root, db, connected
):
    """GCH-M3.6 — the claim is inside the block that gives it back.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The claim used to be taken four statements above the ``try`` that releases
    it, and two of those statements write to widgets. A ``TclError`` from
    either — a dialog being torn down as the click lands — held the item's
    slot for the life of the process, and no later Create on that item could
    start. Driven by failing the first button write, which is one of the two.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()

    real_configure = dialog.btn_create.configure
    calls = []

    def configure_once(*args, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise tkinter.TclError("invalid command name")
        return real_configure(*args, **kwargs)

    dialog.btn_create.configure = configure_once

    dialog.create_event()

    assert calls, "the button was never written to, so this is the wrong path"
    assert getattr(dialog, "_create_thread", None) is None
    assert not cie.item_event_in_flight(db.db.db_path, db.item_id), (
        "the item is unschedulable for the life of the process"
    )
    assert "Could not start the calendar event" in dialog.error_label.cget("text")


def test_gchm311a_the_worker_logs_the_event_it_created(
    root, db, connected, no_browser, calendar_log
):
    """GCH-M3.11 — the URL is in the log before it is in a widget.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Written on the worker, inside the ``try`` that recorded the result, so it
    happens before the hand-off to Tk. Every reporting path after that line is
    a chain of widgets that a close can take away; the log cannot.
    """
    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()

    dialog.create_event()
    dialog._create_thread.join(timeout=5)
    for handler in logging.getLogger(cie.LOGGER_NAME).handlers:
        handler.flush()

    # Read from the file, not from ``caplog``: this application configures no
    # root handler, so a record captured by a handler the test attached says
    # nothing about what the running app keeps.
    assert calendar_log.exists(), "the log file the app will look in is not there"
    logged = calendar_log.read_text(encoding="utf-8")
    assert "https://calendar.google.com/event?eid=evt-1" in logged
    assert f"item={db.item_id}" in logged, (
        "the record does not say which item the event belongs to"
    )


def test_gchm311b_a_broken_opener_is_logged_rather_than_swallowed(
    root, db, connected, no_browser, calendar_log
):
    """GCH-M3.11 — the callback's own bugs are not invisible.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The guard around the opener callback has to stay — a create that already
    happened must not be reported as a failure because the reporting raised —
    but a bare ``pass`` there means a defect in the item editor's refresh
    leaves no trace at all (P2).

    Closed before the poll runs, because that is the only path on which the
    callback is the reporting channel: an open dialog hands its result back
    through ``self.result`` and ``wait_window``.
    """
    def broken(url, message):
        raise AttributeError("the editor lost its label")

    dialog = _open(root, db, on_create_finished=broken)
    dialog.calendar_client_factory = lambda: _FakeClient()

    dialog.create_event()
    dialog._create_thread.join(timeout=5)
    dialog.destroy()
    dialog._poll_create()
    for handler in logging.getLogger(cie.LOGGER_NAME).handlers:
        handler.flush()

    logged = calendar_log.read_text(encoding="utf-8")
    assert "could not be handed to the opener" in logged
    assert "the editor lost its label" in logged, (
        "the traceback that names the opener's own bug was not recorded"
    )


def test_gchm36d_a_refused_create_leaves_the_holders_slot_alone(
    root, db, connected
):
    """GCH-M3.6 — the refusal must not free the claim it was refused by.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    The other half of the ``claimed`` flag, and the one with teeth. Drop it —
    release on ``not started`` alone — and the suite stays green while the
    refused Create hands the slot back to nobody: ``release_item_event`` uses
    ``set.discard``, so the wrong release says nothing. The next press then
    starts a second worker over the first, which is the double booking
    GCH-M3.6 exists to prevent. Asserted by pressing twice.
    """
    path = db.db.db_path
    assert cie.claim_item_event(path, db.item_id) is True, "the holder's claim"

    dialog = _open(root, db)
    dialog.calendar_client_factory = lambda: _FakeClient()
    dialog.create_event()

    assert dialog.error_label.cget("text") == already_running_message()
    assert getattr(dialog, "_create_thread", None) is None
    assert cie.item_event_in_flight(path, db.item_id), (
        "the refusal released the claim it was refused by"
    )

    # And again: the second press must be refused for the same reason, which
    # is what the holder's claim is for.
    second = _open(root, db)
    second.calendar_client_factory = lambda: _FakeClient()
    second.create_event()

    assert second.error_label.cget("text") == already_running_message()
    assert getattr(second, "_create_thread", None) is None


def test_wr1_the_create_worker_reaches_no_widget(root, db, connected, monkeypatch):
    """WR-1 -- nothing the worker drops when it ends can reach a widget.

    Spec:  src/getmoredone/screens/worker_result.py
    Tests: this test

    ``Thread.run`` ends with ``del self._target, self._args, self._kwargs`` on
    the worker. If the user has left the screen, a target that reaches it can
    be the last reference, and the screen's Tk objects are then freed on the
    worker. The thread is recorded rather than started, so this does not
    depend on timing; the recorded target is then run here, which releases
    the in-flight slot and shows the work still reports.
    """
    made = capture_threads(monkeypatch, calendar_dialog_module)
    dialog = _open(root, db)
    dialog.calendar_client_factory = _FakeClient
    try:
        dialog.create_event()

        assert len(made) == 1, "one create worker"
        assert widgets_reachable_from(*made[0].held()) == []
        made[0]._target()
        kind, payload = dialog._create_box.value
        assert kind == "outcome", payload
    finally:
        if dialog.winfo_exists():
            dialog.destroy()
