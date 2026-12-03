"""Every route that can tear an ``ItemEditorDialog`` down closes its pop-outs.

Purpose: TXP-A6 — make the claim "all the tear-down paths are guarded" true
         instead of plausible. Six paths were found one at a time over five
         review rounds, each by a search that could not see the next one:
         ``grep "self.destroy()"`` found four and missed Cancel, which holds
         ``command=self.destroy`` with no parentheses; resolving ``command=``
         found Cancel and missed ``SetParentDialog``, which calls
         ``parent_dialog.destroy()`` on an editor it holds, from another
         module. This file asks the question that covers all six: who can
         destroy an editor, and do they close its text pop-outs first.
Spec:    docs/spec_2026-12-03_editor_text_panels.md#3-tpo--either-field-in-its-own-window
Tests:   this file

**Not marked ``meta``.** It asserts on application source, not on the
repository's own infrastructure, so it belongs in the ``-m "not meta"`` pass a
developer runs while changing the editor — which is the run that has to go red
when a seventh route appears.

Why source analysis rather than behaviour: a pop-out orphaned by Tk's cascade
is lost *silently*. There is no exception, no status, and the editor closes
correctly either way — only the size the user had dragged the window to is
gone. A behavioural test can cover a route that exists; it cannot tell you a
route was added without one, and that is the failure this file exists for.
Each rule therefore also asserts an **exact count** of the routes it found, so
a route that disappears from the analysis fails here instead of passing
quietly. The repo's test rules require exactly that of a source-text guard:
parse it, and count it, never a ``> N`` floor.

What this does not prove: that the guard *dominates* the destroy on every
branch. The check is line order inside one function body, which is how all six
routes are in fact written. A ``close_text_popouts()`` placed inside an
``if`` whose ``else`` reaches the destroy would satisfy this file and still
leak, so the ordering it asserts is necessary and not sufficient.
"""

from __future__ import annotations

import ast
import functools
import pathlib

GUARD = "close_text_popouts"
EDITOR = "ItemEditorDialog"

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src" / "getmoredone"
SCREENS = SRC / "screens"

# Every route the analysis below is expected to find, named rather than
# counted alone, so a failure says which one moved. The counts are the
# anti-vacuity guard: a rule that silently stops finding its routes passes.
SELF_DESTROY_METHODS = {
    "cancel_dialog",
    "on_dialog_close",
    "view_parent_item",
    "apply_weekly_tactic_selection",
}

# Attributes that hold the window a dialog was opened over. Three classes keep
# one; only ``SetParentDialog`` destroys it. The other two are here because a
# holder is where the next external destroy would be written.
EDITOR_HOLDERS = {
    ("SetParentDialog", "parent_dialog"),
    ("CreateNoteDialog", "parent_window"),
    ("LinkNoteDialog", "parent_window"),
}

# Locals bound directly to a new editor. ``timer_window`` raises this one over
# a stuck timer and never destroys it.
EDITOR_LOCALS = {("timer_window.py", "editor")}


@functools.lru_cache(maxsize=None)
def _tree(path: pathlib.Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _python_files(root: pathlib.Path):
    return sorted(root.rglob("*.py"))


def _classes(tree: ast.Module):
    return [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]


def _editor_modules() -> list[pathlib.Path]:
    """The modules whose classes become ``ItemEditorDialog`` at runtime.

    Derived from the class's own bases rather than listed, so splitting another
    mixin out of ``item_editor.py`` brings it under these rules by itself. A
    base that cannot be located anywhere under ``src/`` is an error rather than
    a silent omission -- that is how a rule comes to cover nothing.
    """
    editor_file = SCREENS / "item_editor.py"
    editor = next(c for c in _classes(_tree(editor_file)) if c.name == EDITOR)

    wanted = {
        base.id for base in editor.bases if isinstance(base, ast.Name)
    }
    modules = [editor_file]
    for path in _python_files(SRC):
        names = {c.name for c in _classes(_tree(path))}
        if wanted & names:
            modules.append(path)
            wanted -= names

    assert not wanted, (
        f"{EDITOR} inherits {sorted(wanted)}, which this file could not find "
        f"under {SRC}. Locate them, or these rules stop covering them."
    )
    return modules


def _calls_on(node: ast.AST, receiver: str, method: str) -> list[int]:
    """Line numbers of ``<receiver>.<method>()`` calls under ``node``."""
    lines = []
    for inner in ast.walk(node):
        if not isinstance(inner, ast.Call):
            continue
        func = inner.func
        if not isinstance(func, ast.Attribute) or func.attr != method:
            continue
        if ast.unparse(func.value) == receiver:
            lines.append(inner.lineno)
    return lines


def _functions(node: ast.AST):
    return [n for n in ast.walk(node)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _aliases(fn: ast.AST, root: str) -> set[str]:
    """``root`` and every local in ``fn`` that is another name for it.

    Without this the rules are blind to one line of ordinary refactoring.
    ``SetParentDialog._reopen_parent_editor`` holds the editor as
    ``self.parent_dialog`` and then works through a local::

        editor = self.parent_dialog
        editor.close_text_popouts()
        editor.destroy()

    so a rule watching ``self.parent_dialog.destroy()`` sees no destroy at all
    and reports the route clean. That is how this file was first written, and
    removing the guard above did not turn it red -- the same shape of blindness
    it exists to catch, found by mutating it rather than by reading it.
    """
    names = {root}
    while True:
        # Terminates: ``names`` only grows, and is bounded by the function's
        # own assignment targets.
        grown = set(names)
        for node in ast.walk(fn):
            if not isinstance(node, ast.Assign):
                continue
            if ast.unparse(node.value) not in names:
                continue
            grown |= {
                ast.unparse(target) for target in node.targets
                if isinstance(target, (ast.Name, ast.Attribute))
            }
        if grown == names:
            return names
        names = grown


def _destroy_lines(fn: ast.AST, receiver: str) -> list[int]:
    """Lines in ``fn`` that destroy ``receiver`` under any of its names."""
    return sorted(line for name in _aliases(fn, receiver)
                  for line in _calls_on(fn, name, "destroy"))


def _guarded(fn: ast.AST, receiver: str) -> list[str]:
    """Complaints about destroying ``receiver`` in ``fn`` without the guard.

    Reads every alias of ``receiver`` as the same object, in both directions:
    a destroy through any of them counts, and a guard through any of them
    satisfies it.
    """
    destroys = _destroy_lines(fn, receiver)
    if not destroys:
        return []
    guards = [line for name in _aliases(fn, receiver)
              for line in _calls_on(fn, name, GUARD)]
    return [
        f"{receiver}.destroy() at line {line} with no earlier "
        f"{receiver}.{GUARD}() in {getattr(fn, 'name', '?')}"
        for line in destroys
        if not any(guard < line for guard in guards)
    ]


def test_every_self_destroy_in_the_editor_closes_its_pop_outs_first():
    """The first family: the editor destroying itself.

    Four methods do, and each one was a defect until it was not: the two the
    external gate found, the one the original batch wrote, and Cancel's new
    home. The named set is what makes a fifth arrive loudly.
    """
    found, problems = set(), []
    for path in _editor_modules():
        for cls in _classes(_tree(path)):
            for fn in _functions(cls):
                if _destroy_lines(fn, "self"):
                    found.add(fn.name)
                    problems += _guarded(fn, "self")

    assert not problems, "\n".join(problems)
    assert found == SELF_DESTROY_METHODS, (
        f"methods of {EDITOR} that destroy it: {sorted(found)}\n"
        f"expected: {sorted(SELF_DESTROY_METHODS)}\n"
        f"A new one must call self.{GUARD}() first, then be named here."
    )


def test_the_editor_never_hands_a_bare_self_destroy_to_a_callback():
    """The second family, and the one three review rounds could not see.

    ``command=self.destroy`` is a reference, not a call, so every search for
    ``self.destroy()`` reported the right answer to the wrong question. A
    button that needs to close the editor points at a method that closes the
    pop-outs first; handing out ``destroy`` itself cannot.
    """
    offences = []
    for path in _editor_modules():
        tree = _tree(path)
        called = {
            id(node.func) for node in ast.walk(tree)
            if isinstance(node, ast.Call)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute) or node.attr != "destroy":
                continue
            if ast.unparse(node.value) != "self" or id(node) in called:
                continue
            offences.append(f"{path.name}:{node.lineno} passes self.destroy "
                            f"as a value instead of calling a method that "
                            f"closes the pop-outs")

    assert not offences, "\n".join(offences)


def test_every_holder_of_the_editor_closes_its_pop_outs_before_destroying_it():
    """The third family: another object destroying the editor it was opened over.

    Found by asking which classes keep the ``parent`` they were handed, which
    is the only way an editor outlives the call that made it. ``SetParentDialog``
    does and destroys it; the two note dialogs do and do not. A fourth holder
    has to be looked at, so the set is exact.
    """
    found, problems = set(), []
    for path in _python_files(SRC):
        for cls in _classes(_tree(path)):
            init = next((f for f in cls.body
                         if isinstance(f, ast.FunctionDef)
                         and f.name == "__init__"), None)
            if init is None:
                continue
            held = {
                target.attr
                for node in ast.walk(init)
                if isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Name)
                and node.value.id == "parent"
                for target in node.targets
                if isinstance(target, ast.Attribute)
                and ast.unparse(target.value) == "self"
            }
            for attr in held:
                found.add((cls.name, attr))
                for fn in _functions(cls):
                    problems += _guarded(fn, f"self.{attr}")

    assert not problems, "\n".join(problems)
    assert found == EDITOR_HOLDERS, (
        f"classes holding the window they were opened over: {sorted(found)}\n"
        f"expected: {sorted(EDITOR_HOLDERS)}\n"
        f"A new holder that destroys what it holds must call {GUARD}() first."
    )


def test_an_editor_bound_to_a_local_is_not_destroyed_without_the_guard():
    """The fourth family: an editor kept in a variable rather than an attribute.

    One place does it, to raise the editor over a timer that would not go away,
    and never destroys it. The rule is here because the next one is one line of
    someone else's convenience away.
    """
    found, problems = set(), []
    for path in _python_files(SRC):
        for fn in _functions(_tree(path)):
            for node in ast.walk(fn):
                if not isinstance(node, ast.Assign):
                    continue
                call = node.value
                if not isinstance(call, ast.Call):
                    continue
                if not (isinstance(call.func, ast.Name)
                        and call.func.id == EDITOR):
                    continue
                for target in node.targets:
                    if not isinstance(target, ast.Name):
                        continue
                    found.add((path.name, target.id))
                    problems += _guarded(fn, target.id)

    assert not problems, "\n".join(problems)
    assert found == EDITOR_LOCALS, (
        f"locals bound to a new {EDITOR}: {sorted(found)}\n"
        f"expected: {sorted(EDITOR_LOCALS)}\n"
        f"One that is later destroyed must call {GUARD}() first."
    )
