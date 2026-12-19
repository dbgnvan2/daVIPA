"""GC-T1 — the cyclic collector never runs on a worker thread during the suite.

Purpose: conftest turns automatic collection off for the run and collects on
         the Tk thread after every test, so a Plan or calendar worker can never
         finalize Tk objects. That race corrupted Tcl/Tk's heap and crashed CI
         (see ``conftest._no_collection_on_a_worker_thread``).
Spec:    conftest.py::_no_collection_on_a_worker_thread,
         conftest.py::_hold_thread_targets

The two halves are tested separately: automatic collection is off, and the
garbage a test leaves is still collected when it ends. The second pair relies
on file order (pytest runs a file's tests top to bottom), which is the only way
to observe a teardown from outside it.
"""

import gc
import threading
import weakref

_LEFT_BEHIND = []


class _Cycle:
    def __init__(self):
        self.me = self


def test_automatic_collection_is_off_while_tests_run():
    assert not gc.isenabled(), (
        "automatic GC is on: a worker thread can run a collection that "
        "finalizes Tk objects off the Tk thread"
    )


def test_a_worker_thread_allocating_does_not_collect():
    """Allocation on a worker crosses every threshold and still collects nothing."""
    target = _Cycle()
    ref = weakref.ref(target)
    del target

    def allocate():
        junk = [[] for _ in range(50_000)]
        del junk

    worker = threading.Thread(target=allocate)
    worker.start()
    worker.join(timeout=30)
    assert ref() is not None, "a collection ran on the worker thread"


def test_garbage_left_by_a_test_part_one():
    target = _Cycle()
    _LEFT_BEHIND.append(weakref.ref(target))
    del target
    assert _LEFT_BEHIND[0]() is not None


def test_garbage_left_by_a_test_is_collected_at_its_teardown():
    assert _LEFT_BEHIND, "part one did not run first"
    assert _LEFT_BEHIND[0]() is None, (
        "the previous test's garbage is still alive: nothing collected it on "
        "the Tk thread at teardown"
    )


# GC-T2 — a worker thread never drops the last reference to what it was given.
# ``Thread.run`` deletes its target and args on the worker as it ends; conftest
# holds them until the test's teardown and releases them on the main thread.
_FREED_ON = []


class _Marker:
    def __del__(self):
        _FREED_ON.append(threading.get_ident())


def _noop(_marker):
    pass


def test_a_finished_worker_part_one():
    marker = _Marker()
    worker = threading.Thread(target=_noop, args=(marker,))
    worker.start()
    del marker
    worker.join(timeout=30)
    assert _FREED_ON == [], "the worker thread released the last reference"


def test_a_finished_worker_releases_nothing_off_the_main_thread():
    assert _FREED_ON == [threading.main_thread().ident], (
        "the previous test's thread argument was not released on the main "
        f"thread at teardown: {_FREED_ON}"
    )
