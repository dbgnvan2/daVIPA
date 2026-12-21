"""WR-1 test helpers: what a worker thread's target can reach.

``Thread.run`` drops ``_target``, ``_args`` and ``_kwargs`` on the worker when
it ends. If any of them reaches a widget, the worker can be the one that frees
it. ``widgets_reachable_from`` walks the object graph from those three and
reports every ``tkinter.Misc`` it meets.

The walk does not enter modules, module dictionaries, classes or code objects:
every function's ``__globals__`` leads to its module, and every module leads to
the whole program, Tk root included. A worker reaches a module's globals by
name, which is not a reference its thread can drop.
"""

from __future__ import annotations

import gc
import sys
import threading
import tkinter
import types
from types import SimpleNamespace


def widgets_reachable_from(*roots):
    """Every ``tkinter.Misc`` reachable from ``roots``, as a list."""
    module_dicts = {
        id(vars(module)) for module in list(sys.modules.values())
        if module is not None and hasattr(module, "__dict__")
    }
    skip_types = (types.ModuleType, type, types.CodeType)
    seen = set()
    stack = list(roots)
    found = []
    while stack:
        obj = stack.pop()
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        if isinstance(obj, tkinter.Misc):
            found.append(obj)
            continue
        if isinstance(obj, skip_types) or id(obj) in module_dicts:
            continue
        stack.extend(gc.get_referents(obj))
    return found


class RecordingThread:
    """Stands in for ``threading.Thread``: records the target, starts nothing."""

    made = None  # replaced per capture with that capture's list

    def __init__(self, group=None, target=None, name=None, args=(), kwargs=None,
                 *, daemon=None):
        self._target = target
        self._args = args
        self._kwargs = kwargs or {}
        self.daemon = daemon
        type(self).made.append(self)

    def start(self):
        pass

    def is_alive(self):
        return True

    def join(self, timeout=None):
        pass

    def held(self):
        """What ``Thread.run`` would drop on the worker."""
        return (self._target, self._args, self._kwargs)


def capture_threads(monkeypatch, module):
    """Make ``module.threading.Thread`` record instead of start; return the list."""
    made = []
    recorder = type("Recorder", (RecordingThread,), {"made": made})
    fake = SimpleNamespace(**vars(threading))
    fake.Thread = recorder
    monkeypatch.setattr(module, "threading", fake)
    return made
