"""Dismissing the Priority Factors popup must not raise (ESD-A1).

Purpose: ``InlinePriorityDialog`` kept the hole ``InlineDateDialog`` lost in
         ESD-F1 -- a None default with no close protocol -- and here the
         consequence is worse than a silent clear. All three consumers guard on
         ``== "__cancel__"`` and then subscript ``result``, so a dismissal
         reached ``None["importance"]``: a TypeError raised inside a Tk
         callback, which Tk prints to stderr and the user never sees. The row
         silently does not change and nothing says why.
Spec:    docs/spec_2026-12-05_editor_start_date_modal.md#esd-a1
Tests:   this file

Written after the second cold pass on the ESD batch, which is why the ladder of
tests here is the one that batch ended with rather than the one it started
with: the dialog's default, the protocol's wiring, and -- the part ESD-F1
originally missed -- ``cancel``'s own body, run end to end with nothing
patched. The last test couples the consumer's guard to the real default, so
reverting the default reddens the consumer too.

Every window is withdrawn, so no test here takes the user's keyboard.
"""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

from conftest import withdrawn_root  # noqa: E402
from src.getmoredone.models import ActionItem  # noqa: E402
from src.getmoredone.screens import today as today_module  # noqa: E402
from src.getmoredone.screens.inline_editors import InlinePriorityDialog  # noqa: E402
from src.getmoredone.screens.today import TodayScreen  # noqa: E402


def _item() -> ActionItem:
    item = ActionItem(who="Me", title="A task")
    item.id = "item-1"
    item.importance, item.urgency, item.size, item.value = 10, 10, 4, 4
    item.update_priority_score()
    return item


@pytest.fixture
def dialog():
    """A real popup on a withdrawn root, torn down however the test leaves it."""
    root = withdrawn_root(geometry=None)
    built = None
    try:
        built = InlinePriorityDialog(root, _item())
        built.update_idletasks()
        yield built
    finally:
        if built is not None and built.winfo_exists():
            built.destroy()
        root.destroy()


def test_esda1_an_unanswered_dialog_reports_the_sentinel(dialog):
    """ESD-A1 -- the default is an answer nobody gave, so it must be Cancel.

    The default is what does the work here: whatever tears the window down,
    the dialog has to be reporting the sentinel by then.
    """
    assert dialog.result == "__cancel__", (
        f"an unanswered priority dialog reports {dialog.result!r}, and its "
        "consumers subscript the result once past the sentinel guard"
    )


def test_esda1_the_window_close_button_runs_cancel(monkeypatch):
    """ESD-A1 -- the WM_DELETE_WINDOW handler is this dialog's own cancel.

    Patched on the class, not the instance: the protocol is registered with a
    bound method during construction, so an instance attribute set afterwards
    would not be the object Tk calls. Asserting the truthiness of
    ``protocol(...)`` would be vacuous -- ``tkinter.Toplevel.__init__`` has
    already bound the widget's ``destroy`` to it.
    """
    ran = []
    monkeypatch.setattr(InlinePriorityDialog, "cancel",
                        lambda self: ran.append(True))

    root = withdrawn_root(geometry=None)
    built = None
    try:
        built = InlinePriorityDialog(root, _item())
        built.update_idletasks()

        # Exactly what the window manager does when the close button is hit.
        built.tk.call("eval", built.protocol("WM_DELETE_WINDOW"))

        assert ran == [True], (
            "the close button bypassed cancel: tkinter's bound destroy ran "
            "instead, and whatever was in result stood as the answer")
    finally:
        if built is not None and built.winfo_exists():
            built.destroy()
        root.destroy()


def test_esda1_the_close_button_leaves_the_sentinel_behind_it(dialog):
    """ESD-A1 -- the close path end to end, with ``cancel`` unpatched.

    The two tests above take the path apart and neither runs ``cancel``'s
    body. That gap is what the second cold pass found in ESD-F1's first state:
    mutating the assignment inside ``cancel`` left every other test green. So
    the whole path is walked once here, with nothing replaced.
    """
    dialog.tk.call("eval", dialog.protocol("WM_DELETE_WINDOW"))

    assert dialog.result == "__cancel__", (
        f"a dismissed dialog reported {dialog.result!r}: anything but the "
        "sentinel is read by its consumers as factors to write")
    assert not dialog.winfo_exists(), "the close button left the window up"


def test_esda1_saving_still_reports_the_four_factors(dialog):
    """ESD-A1 -- making the sentinel the default must not break a real answer.

    The opposite failure, and the reason the consumers can subscript at all:
    past the guard, ``result`` has to be the mapping they expect.
    """
    dialog.save()

    assert dialog.result == {
        "importance": 10, "urgency": 10, "size": 4, "value": 4}


def test_esda1_a_dismissed_dialog_leaves_the_row_alone():
    """ESD-A1 -- the bug as the user met it: the consumer must not raise.

    This is the test that would have caught it. It drives the real
    ``TodayScreen.edit_priority_inline`` -- the method, unbound, against a
    stand-in carrying only the three attributes it touches -- and feeds it the
    *real* dialog's default, read off a real dialog rather than written in
    here. So reverting the default to None reddens this test as a TypeError,
    which is precisely what the user got: a Tk callback dying to stderr, a row
    that did not change, and no message anywhere.

    The other two consumers (``upcoming.py``, ``all_items.py``) are the same
    nine lines; one is driven here because the fix is in the dialog, not in
    any of them.
    """
    root = withdrawn_root(geometry=None)
    try:
        probe = InlinePriorityDialog(root, _item())
        probe.update_idletasks()
        real_default = probe.result
        probe.destroy()
    finally:
        root.destroy()

    item = _item()
    db = MagicMock()
    db.get_action_item.return_value = item
    screen = SimpleNamespace(
        db_manager=db,
        wait_window=lambda _dialog: None,
        refresh=lambda: None,
    )

    with patch.object(today_module, "InlinePriorityDialog",
                      lambda _parent, _item: SimpleNamespace(result=real_default)):
        TodayScreen.edit_priority_inline(screen, "item-1")

    db.update_action_item.assert_not_called()
