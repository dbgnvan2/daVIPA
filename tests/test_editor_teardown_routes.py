"""Nothing can tear an ``ItemEditorDialog`` down past its pop-out close.

Purpose: TXP-A6 — hold the one invariant that makes the six tear-down routes
         a non-question: every one of them ends in
         ``ItemEditorDialog.destroy``, and that method closes the editor's
         text pop-outs before the window goes.
Spec:    docs/spec_2026-12-03_editor_text_panels.md#3-tpo--either-field-in-its-own-window
Tests:   this file

This file used to police call sites — four rules, one per family of route,
each asserting the exact set of routes it found. That version is worth
remembering, because of how it failed. Six routes had been found one at a
time over five review rounds, each by a search that could not see the next
one: a grep for ``self.destroy()`` found four and missed Cancel, which held
``command=self.destroy`` with no parentheses; resolving ``command=`` found
Cancel and missed ``SetParentDialog``, which destroys an editor it holds from
another module. The call-site rules caught all six — and then mutating them
showed the holder rule could not see the very fix it was written to protect,
because that fix works through a local alias (``editor = self.parent_dialog``).
Each version of the check was sound against the routes its author had in mind
and blind to the next one.

``ItemEditorDialog.destroy`` is where that stops. Tk has exactly one way to
take a widget down from Python, and ``tkinter.BaseWidget.destroy`` calls each
child's ``destroy`` in turn, so the app window closing reaches it too — a
route no explicit call ever covered. What is left to assert is small enough
to be obviously right, which is the point:

1. the method exists, closes the pop-outs, and delegates to ``super()``;
2. the close cannot be reordered after the delegation;
3. nothing reaches past it to Tcl's own ``destroy``.

**Not marked ``meta``.** It asserts on application source, not on the
repository's own infrastructure, so it belongs in the ``-m "not meta"`` pass a
developer runs while changing the editor.

The behavioural cover is `tests/test_item_editor_text_panels.py`, which drives
all six routes plus the cascade and asserts the pop-out actually closed. This
file is the structural half: it fails on a change that has not reached a route
yet.
"""

from __future__ import annotations

import ast
import pathlib

GUARD = "close_text_popouts"
EDITOR = "ItemEditorDialog"

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src" / "getmoredone"
EDITOR_FILE = SRC / "screens" / "item_editor.py"


def _editor_class() -> ast.ClassDef:
    tree = ast.parse(EDITOR_FILE.read_text(encoding="utf-8"))
    return next(node for node in ast.walk(tree)
                if isinstance(node, ast.ClassDef) and node.name == EDITOR)


def _destroy_method() -> ast.FunctionDef:
    editor = _editor_class()
    own = [node for node in editor.body
           if isinstance(node, ast.FunctionDef) and node.name == "destroy"]
    assert len(own) == 1, (
        f"{EDITOR} defines {len(own)} `destroy` methods; expected exactly 1. "
        f"Without it every tear-down route is a separate thing to remember, "
        f"and six of them were missed one at a time before it existed."
    )
    return own[0]


def _call_lines(node: ast.AST, source: str) -> list[int]:
    """Lines under ``node`` where ``source`` is called, e.g. ``self.foo``."""
    return sorted(
        inner.lineno for inner in ast.walk(node)
        if isinstance(inner, ast.Call) and ast.unparse(inner.func) == source
    )


def test_the_editor_closes_its_pop_outs_when_it_is_destroyed():
    """The invariant itself, and the reason there is nothing else to check.

    Every route ends here: the three methods that call ``self.destroy()``, the
    Cancel button that holds the method, ``SetParentDialog`` destroying an
    editor it kept, and Tk's own cascade from the window behind it.
    """
    destroy = _destroy_method()

    guards = _call_lines(destroy, f"self.{GUARD}")
    assert guards, (
        f"{EDITOR}.destroy does not call self.{GUARD}(). Every route that "
        f"tears this window down goes through here; without the call, each of "
        f"them loses an open pop-out's text and its remembered size, and Tk "
        f"raises nothing to say so."
    )

    delegations = _call_lines(destroy, "super().destroy")
    assert delegations, (
        f"{EDITOR}.destroy never calls super().destroy(), so the window it is "
        f"asked to close stays open."
    )


def test_the_pop_out_close_cannot_be_reordered_after_the_window_goes():
    """Order is the whole of it, and the one thing a reader cannot see.

    ``super().destroy()`` takes the pop-out with it as a child widget, with
    its close handler unrun -- the exact failure this method exists to stop.
    Closing afterwards is a call into a window that is already gone, which
    raises nothing and does nothing.
    """
    destroy = _destroy_method()
    guards = _call_lines(destroy, f"self.{GUARD}")
    delegations = _call_lines(destroy, "super().destroy")
    assert guards and delegations, (
        "one of the two calls is missing entirely; "
        "test_the_editor_closes_its_pop_outs_when_it_is_destroyed says which."
    )

    guard, delegation = min(guards), min(delegations)
    assert guard < delegation, (
        f"self.{GUARD}() is at line {guard}, after super().destroy() at line "
        f"{delegation}. The pop-out is a child of this window and is already "
        f"destroyed by then."
    )


def test_nothing_destroys_a_widget_past_the_python_method():
    """Tcl's ``destroy`` is the one way around the override.

    ``self.tk.call('destroy', ...)`` reaches the window manager without
    passing through any Python ``destroy``, so it would take an editor down
    with its pop-outs open and no guard would run. Nothing in this app does
    it, and this is what keeps that true -- the rule above is only as good as
    the absence of a way round it.
    """
    offences = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not ast.unparse(node.func).endswith("tk.call"):
                continue
            first = node.args[0] if node.args else None
            if isinstance(first, ast.Constant) and first.value == "destroy":
                offences.append(
                    f"{path.relative_to(REPO_ROOT)}:{node.lineno} calls Tcl "
                    f"destroy directly, which bypasses "
                    f"{EDITOR}.destroy and its pop-out close"
                )

    assert not offences, "\n".join(offences)
