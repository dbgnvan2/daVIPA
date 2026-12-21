"""WR-1 -- what a worker thread hands back to the Tk thread, and nothing else.

Purpose: a worker's target must not reach a widget. ``Thread.run`` ends with
         ``del self._target, self._args, self._kwargs`` on the worker, so if a
         target closes over a screen and the user has left that screen, the
         worker drops the last reference and the screen, its CustomTkinter
         fonts and its ``_tkinter`` objects are freed on the worker. Those
         frees call into Tcl with no thread check; that is the heap damage the
         CI crashes showed (conftest GC-T2 covers the same thing for tests).
Spec:    docs/spec_coverage.md#wr
Tests:   tests/test_worker_release.py

The pattern every worker in ``screens/`` follows: resolve everything the work
needs on the Tk thread into plain values, run a module-level function with
those values and a ``WorkerResult``, and let a poll the Tk thread scheduled read
``.value``. The screen holds the box; the box holds no screen.
"""

from __future__ import annotations


class WorkerResult:
    """One slot the worker writes once and the Tk thread reads."""

    __slots__ = ("value",)

    def __init__(self):
        self.value = None
