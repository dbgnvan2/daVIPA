"""GCH-M3.8 — a calendar create that lands after its dialog has closed.

Spec: docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3

Closing the Calendar dialog mid-create is deliberately allowed (D4): the worker
owns its own database connection, so the event and its link still land. What
did not land was the news. ``wait_window`` had already returned, ``dialog.result``
was still None, and the editor went on holding the copy of the item it loaded
when it opened — ``is_meeting`` false. ``build_item_from_form`` writes that
field unconditionally (``item_editor_form.py:64``), so the next Save put the
false back over the worker's write: a row with a ``google_calendar`` link, a
populated ``meeting_start_time``, and ``is_meeting`` 0.

The dialog's poll now survives the dialog and calls back here. These drive the
two methods directly on a stand-in, the way ``test_item_editor_missing_row``
does, against a real ``tmp_path`` database — so what the widgets are set to
comes from the row, not from a fixture's say-so.
"""

from types import SimpleNamespace

import pytest

from src.getmoredone.db_manager import DatabaseManager
from src.getmoredone.models import ActionItem
from src.getmoredone.screens.item_editor import ItemEditorDialog


class _Label:
    def __init__(self):
        self.text = None

    def configure(self, text=None, **kwargs):
        self.text = text

    def cget(self, _key):
        return self.text


class _Var:
    def __init__(self, value=False):
        self.value = value

    def set(self, value):
        self.value = value

    def get(self):
        return self.value


def _stub(manager, item_id, exists=True):
    stub = SimpleNamespace(
        db_manager=manager,
        item_id=item_id,
        item=None,
        is_meeting_var=_Var(False),
        meeting_time_label=_Label(),
        error_label=_Label(),
        winfo_exists=lambda: exists,
        notes_loaded=[],
    )
    stub.load_notes = lambda: stub.notes_loaded.append(True)
    # The one method under test calls the other; bound by hand, because a
    # SimpleNamespace is not the class and looks nothing up on it.
    stub.refresh_after_calendar_event = (
        lambda: ItemEditorDialog.refresh_after_calendar_event(stub)
    )
    return stub


@pytest.fixture
def scheduled(tmp_path):
    """A database whose item a worker has already marked a meeting.

    Explicit ``db_path``: the default resolves to the user's real application
    database and ``__init__`` runs migrations against it.
    """
    path = str(tmp_path / "landing.db")
    db = DatabaseManager(db_path=path)
    try:
        item_id = db.create_action_item(
            ActionItem(who="Self", title="Write the brief")
        )
        item = db.get_action_item(item_id)
        item.is_meeting = True
        item.meeting_start_time = "2026-12-09T09:30:00"
        db.update_action_item(item)
    finally:
        db.close()

    manager = DatabaseManager(db_path=path)
    yield manager, item_id
    manager.close()


def test_gchm38a_a_landed_create_refreshes_the_editor(scheduled):
    """GCH-M3.8 — the editor's copy comes from the row, not from before.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test
    """
    manager, item_id = scheduled
    stub = _stub(manager, item_id)

    ItemEditorDialog.calendar_event_landed(
        stub, url="https://calendar.google.com/event?eid=evt-1"
    )

    assert stub.is_meeting_var.get() is True, (
        "the checkbox a later Save reads was left stale"
    )
    assert stub.meeting_time_label.cget("text") == "2026-12-09 09:30"
    assert stub.notes_loaded == [True], "the new link was not shown"
    assert stub.error_label.cget("text") is None


def test_gchm38b_a_landed_failure_reaches_the_error_label(scheduled):
    """GCH-M3.8 — a failure the user must act on is shown, not dropped.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    ``EventRecordFailed`` is why: an event exists on the calendar that this
    database has no record of, and the sentence saying so would otherwise die
    with the dialog.
    """
    manager, item_id = scheduled
    stub = _stub(manager, item_id)

    ItemEditorDialog.calendar_event_landed(
        stub, message="The event was created in Google Calendar, but..."
    )

    assert stub.error_label.cget("text").startswith(
        "The event was created in Google Calendar"
    )
    assert stub.notes_loaded == [], "a failure reloaded the item"
    assert stub.is_meeting_var.get() is False


def test_gchm38c_a_closed_editor_is_not_written_to(scheduled):
    """GCH-M3.8 — the user may have closed the editor as well.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    Configuring a destroyed widget raises inside a Tk callback, where this app
    has nowhere to show it.
    """
    manager, item_id = scheduled
    stub = _stub(manager, item_id, exists=False)

    ItemEditorDialog.calendar_event_landed(
        stub, url="https://calendar.google.com/event?eid=evt-1"
    )

    assert stub.is_meeting_var.get() is False
    assert stub.notes_loaded == []
    assert stub.error_label.cget("text") is None


def test_gchm38d_a_deleted_row_is_reported_not_assumed(scheduled):
    """GCH-M3.8 — the refresh re-reads, and says so when there is nothing.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
    Tests: this test

    P6: the editor must not paint a meeting onto an item that is gone.
    """
    manager, item_id = scheduled
    manager.delete_action_item(item_id)
    stub = _stub(manager, item_id)

    ItemEditorDialog.calendar_event_landed(
        stub, url="https://calendar.google.com/event?eid=evt-1"
    )

    assert "no longer exists" in stub.error_label.cget("text")
    assert stub.is_meeting_var.get() is False
    assert stub.notes_loaded == []
