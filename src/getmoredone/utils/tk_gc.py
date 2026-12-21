"""WR-3 -- the app's cyclic garbage collection runs on the Tk thread only.

Purpose: automatic collection runs on whichever thread happens to allocate. A
         screen destroyed while a calendar worker is running is cyclic garbage,
         and a collection triggered by the worker's own allocations would free
         that screen's Tk objects on the worker, which corrupts Tcl's heap.
         This is the test suite's GC-T1 (conftest) applied to the app.
Spec:    docs/spec_coverage.md#wr
Tests:   tests/test_worker_release.py::test_wr3_the_app_collects_only_on_the_tk_thread

Reference counting still frees most objects at once, on whatever thread drops
them; WR-1 makes sure no worker holds a widget. Only cycles wait for the next
collection, at most ``TK_GC_INTERVAL_MS`` later, or longer while the Tk thread
is busy.
"""

from __future__ import annotations

import gc

#: How often the Tk thread collects. Long enough to cost nothing noticeable,
#: short enough that cyclic garbage does not pile up between collections.
TK_GC_INTERVAL_MS = 2000


def collect_on_tk_thread(root, interval_ms: int = TK_GC_INTERVAL_MS):
    """Turn automatic collection off and collect from ``root``'s event loop.

    Call on the Tk thread, once, after start-up. ``gc.freeze`` moves everything
    alive at start-up out of the collector's view, so each later collection
    only walks what the app has made since. Returns the first ``after`` id.
    """
    gc.collect()
    gc.freeze()
    gc.disable()

    def tick():
        gc.collect()
        try:
            root.after(interval_ms, tick)
        except Exception:  # noqa: BLE001 - the root is gone; nothing to collect for
            pass

    return root.after(interval_ms, tick)
