"""WR-2 / WR-3 -- the Settings imports and the app's garbage collection.

Spec:  src/getmoredone/screens/worker_result.py, src/getmoredone/utils/tk_gc.py
Tests: this file. WR-1 for the four calendar workers is tested beside each
       screen's own tests (``test_wr1_*`` in the calendar test files).

No window is mapped: every root here is withdrawn.
"""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import customtkinter as ctk
import pytest

from src.getmoredone import app as app_module
from src.getmoredone import calendar_importer, gmail_importer
from src.getmoredone.screens import settings_integrations as si
from src.getmoredone.screens.settings_integrations import SettingsIntegrationsMixin
from src.getmoredone.utils import tk_gc
from tests.thread_refs import capture_threads, widgets_reachable_from

# Starts worker threads: run in CI's second pytest process (GC-T3).
pytestmark = pytest.mark.worker_threads


@pytest.fixture
def root():
    window = ctk.CTk()
    window.withdraw()
    yield window
    # The WR-3 test leaves its collection rescheduled on this root. Cancel
    # only the root's own callbacks: a label's are deleted with the label.
    own = set(window._tclCommands or ())
    for pending in window.tk.call("after", "info"):
        script = window.tk.call("after", "info", pending)[0]
        if script in own:
            window.after_cancel(pending)
    window.destroy()


class _Host(SettingsIntegrationsMixin):
    """The slice of the Settings screen the two imports read."""

    def __init__(self, label, db_path):
        self.gmail_status_label = label
        self.calendar_status_label = label
        self.settings = SimpleNamespace(
            gmail_import_trigger_label="GMD",
            gmail_import_moved_label="GMD/moved",
            calendar_import_days_ahead=7,
        )
        self.db_manager = SimpleNamespace(db=SimpleNamespace(db_path=db_path))
        self.gmail_enabled_var = SimpleNamespace(get=lambda: True)
        self.statuses = []

    def save_email_import_settings(self):
        pass

    def _set_status(self, label, text, level="success"):
        self.statuses.append((threading.get_ident(), text, level))
        label.configure(text=text)


@pytest.fixture
def host(root, tmp_path, monkeypatch):
    label = ctk.CTkLabel(root, text="")
    tk_calls = []
    real_after = label.after

    def after(*args, **kwargs):
        tk_calls.append(threading.get_ident())
        return real_after(*args, **kwargs)

    monkeypatch.setattr(label, "after", after)
    made = _Host(label, tmp_path / "import.db")
    made.tk_calls = tk_calls
    return made


def _pump_until_reported(root, host, timeout=10.0):
    """Run the Tk loop here until the import's poll has reported."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root.update()
        if host.statuses and not host.statuses[-1][1].startswith("Running"):
            return host.statuses[-1]
        time.sleep(0.01)
    pytest.fail(f"the import never reported: {host.statuses}")


def test_wr2_a_failed_email_import_reaches_the_label(root, host, monkeypatch):
    """WR-2 -- the failure is reported, from the Tk thread.

    The old worker reported failure with ``lambda: ... e`` after the
    ``except`` block, where Python has already deleted ``e``: the lambda
    raised NameError and the label stayed on "Running import…".
    """
    def boom(**_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(gmail_importer, "import_labeled_emails", boom)

    host.run_email_import_now()
    _, text, level = _pump_until_reported(root, host)

    assert (text, level) == ("Import failed: boom", "error")
    main = threading.main_thread().ident
    assert {ident for ident, _, _ in host.statuses} == {main}
    assert set(host.tk_calls) == {main}, "the worker called into Tk"


def test_wr2_a_calendar_import_reports_its_counts(root, host, monkeypatch):
    seen = {}

    def run(*, db_path, cfg, dry_run):
        seen.update(db_path=db_path, days=cfg.days_ahead, dry_run=dry_run)
        return {"events_seen": 3, "created": 1, "skipped_existing": 2,
                "skipped_all_day": 0}

    monkeypatch.setattr(calendar_importer, "import_upcoming_calendar_events", run)

    host.run_calendar_import_now()
    _, text, level = _pump_until_reported(root, host)

    assert level == "success"
    assert text.startswith("Calendar import complete: seen=3, created=1"), text
    assert seen == {"db_path": host.db_manager.db.db_path, "days": 7, "dry_run": False}
    assert set(host.tk_calls) == {threading.main_thread().ident}


@pytest.mark.parametrize("start", ["run_email_import_now", "run_calendar_import_now"])
def test_wr2_the_import_workers_reach_no_widget(host, monkeypatch, start):
    """WR-1 for Settings: what the worker drops cannot reach the label."""
    made = capture_threads(monkeypatch, si)

    getattr(host, start)()

    assert len(made) == 1
    assert widgets_reachable_from(*made[0].held()) == []


def test_wr3_the_app_collects_only_on_the_tk_thread(root, monkeypatch):
    """WR-3 -- automatic collection off; collections come from Tk's loop.

    ``gc`` is replaced in the module under test, so this test cannot change
    the collector state the rest of the run depends on (conftest GC-T1).
    """
    calls = []
    fake_gc = SimpleNamespace(
        collect=lambda *a: calls.append(("collect", threading.get_ident())),
        freeze=lambda: calls.append(("freeze", None)),
        disable=lambda: calls.append(("disable", None)),
    )
    monkeypatch.setattr(tk_gc, "gc", fake_gc)

    tk_gc.collect_on_tk_thread(root, interval_ms=1)
    assert [name for name, _ in calls] == ["collect", "freeze", "disable"]

    deadline = time.monotonic() + 5
    while sum(name == "collect" for name, _ in calls) < 3 and time.monotonic() < deadline:
        root.update()
        time.sleep(0.005)

    collects = [ident for name, ident in calls if name == "collect"]
    assert len(collects) >= 3, "the collection did not reschedule itself"
    assert set(collects) == {threading.main_thread().ident}


def test_wr3_main_starts_the_collection_before_the_loop(monkeypatch):
    """WR-3 -- the entry point wires it, before ``mainloop`` runs.

    ``GetMoreDoneApp`` is replaced: building the real one opens the user's own
    database.
    """
    order = []

    class _FakeApp:
        def protocol(self, *_args):
            pass

        def on_closing(self):
            pass

        def mainloop(self):
            order.append("mainloop")

    monkeypatch.setattr(app_module, "acquire_single_instance_lock", lambda: 7)
    monkeypatch.setattr(app_module, "release_single_instance_lock", lambda fd: None)
    monkeypatch.setattr(app_module, "GetMoreDoneApp", _FakeApp)
    monkeypatch.setattr(
        app_module, "collect_on_tk_thread",
        lambda app: order.append(("gc", type(app).__name__)),
    )

    app_module.main()

    assert order == [("gc", "_FakeApp"), "mainloop"]


def test_wr1_a_create_worker_that_fails_at_once_gives_the_slot_back(monkeypatch):
    """WR-1 sweep -- the worker's first step is inside the guarded block.

    ``get_calendar_event_logger`` used to run before the ``try`` whose
    ``finally`` releases the item's in-flight slot; a raise there held the slot
    until restart, refusing every later create of that item.
    """
    from src.getmoredone.screens import calendar_dialog
    from src.getmoredone.screens.worker_result import WorkerResult

    def no_logger():
        raise RuntimeError("no logger")

    monkeypatch.setattr(calendar_dialog, "get_calendar_event_logger", no_logger)
    released = []

    with pytest.raises(AttributeError):  # the handler has no logger either
        calendar_dialog._create_worker(
            WorkerResult(), None, lambda: None, "x.db", 7,
            lambda *a, **k: None, (), lambda path, item: released.append((path, item)),
        )

    assert released == [("x.db", 7)]


def test_wr1_an_export_worker_that_fails_at_once_gives_the_day_back(monkeypatch):
    """WR-1 sweep -- the same for the Plan export's first import."""
    import sys

    from src.getmoredone.screens import plan
    from src.getmoredone.screens.worker_result import WorkerResult

    monkeypatch.setitem(sys.modules, "src.getmoredone.google_calendar", None)
    assert plan._claim_export("x.db", "2026-11-05")
    try:
        with pytest.raises((ImportError, NameError)):
            plan._export_worker(WorkerResult(), "2026-11-05", lambda: None,
                                "x.db", "primary", None)
        assert plan._claim_export("x.db", "2026-11-05"), "the day was not given back"
    finally:
        plan._release_export("x.db", "2026-11-05")
