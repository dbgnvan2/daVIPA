# BACKLOG archive — 2026-12-05

Filed out of `BACKLOG.md` by the Start Date modal batch (`ESD`). The item
carries its closure under it. This is a filed record. No test reads it.

### ~~ESD-A1 — `InlinePriorityDialog` has the hole `InlineDateDialog` just lost~~ — closed 2026-12-05

Closed by the two lines `ESD-F1` had already added to the sibling class in the
same file: `self.result = "__cancel__"` as the constructor default and
`self.protocol("WM_DELETE_WINDOW", self.cancel)`
(`src/getmoredone/screens/inline_editors.py`, `InlinePriorityDialog.__init__`).

Why it was a crash rather than a silent clear, where `ESD-F1` was the reverse:
all three consumers — `today.py::edit_priority_inline` and its copies in
`upcoming.py` and `all_items.py` — guard on `== "__cancel__"` and then
subscript, so the None default reached `None["importance"]` and raised
`TypeError` inside a Tk callback. Tk prints that to stderr and carries on, so
the user saw a row that did not change and no message.

Five tests, `tests/test_inline_priority_dismissal.py`, and the ladder is the
one the second cold pass on `ESD-F1` argued for rather than the one that batch
started with: the constructor default, the protocol's wiring (with `cancel`
patched on the class), `cancel`'s own body run end to end with nothing
patched, the save path's mapping, and the consumer driven for real. That last
one reads the default off a real dialog instead of restating it, so reverting
the default reddens the consumer test as the same `TypeError` the user met.

Three mutations confirm the fix, each reddening only the test that names it:
the default back to `None` (two red — the default and the consumer), the
protocol line dropped (the wiring), and `cancel`'s assignment changed (the
end-to-end path). A fourth, on `save`'s factor mapping, reddens the save test.

It was filed rather than fixed in the `ESD` batch because it is sideways of it
(`CLAUDE.md`, one hop). Fixed on the user's explicit go-ahead the same day,
immediately after that batch's second cold pass confirmed it.
