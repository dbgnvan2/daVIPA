# BACKLOG archive — 2026-12-03

Filed out of `BACKLOG.md` by the editor text-panels batch. Each item carries
its closure under it. This is a filed record. No test reads it.

### ~~TXP-A6 — a tear-down route passed as a callback is invisible to a grep for the call~~ — closed 2026-12-03

Closed by `tests/test_editor_teardown_routes.py`, which answers the question
instead of the two searches that each missed the next route: who can destroy
an `ItemEditorDialog`, and do they close its text pop-outs first. Four rules,
all derived from the AST rather than from a list:

1. every `self.destroy()` in the editor's own class (and its mixins, found
   from the class's bases) has an earlier `self.close_text_popouts()`;
2. the editor never hands out a bare `self.destroy` as a callback value --
   the Cancel bug, which is a reference and not a call, so no search for
   `self.destroy()` could see it;
3. every class that keeps the `parent` it was opened over closes that
   window's pop-outs before destroying it -- the `SetParentDialog` bug;
4. an editor bound to a local is not destroyed through it.

Each rule also asserts the **exact set** of routes it found, so a route that
drops out of the analysis fails here rather than passing quietly.

**The entry's own premise was half right.** It said resolving `command=` would
make the claim true; it would not have found `SetParentDialog`, which is why
the entry was widened on the day it was written. What the guard shows is that
neither search was the problem: *aliasing* was. Written the obvious way, rule
3 watched `self.parent_dialog.destroy()` — and the fix it was meant to protect
works through a local (`editor = self.parent_dialog`), so removing the guard
from the production code did **not** turn the new test red. That hole was found
by mutating the guard, not by reading it, and closed by making all four rules
treat a local assigned from a tracked name as the same object. Nine mutations
are red against the final version, including one that only moves the guard to
after the destroy and one that destroys through an alias of `self`.

**Superseded the same day.** The hole above was the argument for removing the
need for the guard rather than widening it again. `ItemEditorDialog` now
overrides `destroy` to close its pop-outs before delegating to `super()`, and
the six explicit calls are deleted — Tk has one way to take a widget down from
Python, and `tkinter.BaseWidget.destroy` calls each child's Python `destroy`
in turn, so every route ends there, the app window's cascade included. The
four call-site rules are gone; three rules police the one method instead
(it exists and closes, the close cannot be reordered after the delegation,
nothing reaches past it to Tcl's `destroy`). The four rules described above
are what the file held between `e3423a5` and that change, and are kept here
because the aliasing hole is the reason the override exists.

The original entry, verbatim:

- **TXP-A6 — a tear-down route passed as a callback is invisible to a grep for
  the call.** Medium, and process-shaped. Three `learning-qa` rounds verified
  "all three `self.destroy()` sites are guarded" by grepping
  `self\.destroy()`; the Cancel button holds `command=self.destroy`, no
  parentheses, and so was never in the count. The same blind spot covers every
  `command=self.<method>` in the 50+ screens. A check that resolves button
  commands — `grep -n "command=self\."` beside the behavioural grep, or a test
  that walks a dialog's buttons and asserts each command is a guarded method —
  would make the claim true instead of plausible. Widened 2026-12-03: resolving
  `command=` was itself not enough. `SetParentDialog` holds a reference to the
  editor and calls `parent_dialog.destroy()` from another module, which neither
  search reaches. The question that finds all six at once is *who can hold a
  reference to an `ItemEditorDialog`*, not what the editor calls on itself.
