"""No test may put a window where the user is working, or take their focus.

A full run builds real Tk windows on purpose — that is the only way to prove a
control is wired to the database rather than merely rendered (P25). On macOS
each of those appears, raises itself and grabs the keyboard, so a run threw
dozens of modals over whatever the user was doing.

They are withdrawn on creation, and the calls that would pull one back —
``lift``, ``focus_force``, ``grab_set`` — are no-ops for the run. Moving them
off-screen instead does not work on macOS, which clamps a window back onto the
display. The few tests that read real geometry ask for the ``mapped_windows``
fixture, because ``winfo_width()`` on a withdrawn window returns 1.

A second, smaller set asks for it for a different reason: a generated event
followed by ``update()`` waits on a queue a withdrawn window never drains, so
those tests hang rather than fail. The two reasons share one fixture, which is
why the guard below demands it for the second and never objects to the first.

This is the guard on the guard (P24): a fixture that quietly stopped working
would look exactly like a passing suite.
"""

import customtkinter as ctk
import pytest

from conftest import (
    NO_MAPPED_WINDOWS_ENV,
    mapped_windows_suppressed,
    reapply_transparency,
    withdrawn_root,
    wrap_reapplying_transparency,
)


class _FakeWindow:
    """Stands in for a Tk window whose re-map dropped its opacity.

    X11 behaviour cannot be reproduced on macOS, and the real check needs a
    mapped window — so the reapplication is tested here against a stub, and
    against a real window by
    ``test_a_mapped_window_is_invisible_but_still_measurable``, which is the
    one CI was failing.
    """

    def __init__(self, alpha=1.0, raises=False):
        self.alpha = alpha
        self.raises = raises
        self.calls = []

    def attributes(self, name, value=None):
        self.calls.append((name, value))
        if self.raises:
            raise RuntimeError("window has been destroyed")
        if value is not None:
            self.alpha = value
        return self.alpha


def test_reapply_transparency_sets_alpha_to_zero():
    """A window that came back opaque is made transparent again.

    Setting alpha once at creation is not enough: on X11 the attribute is the
    ``_NET_WM_WINDOW_OPACITY`` property and re-mapping drops it, so
    ``deiconify()`` restores full opacity. That is what put a window on screen
    in CI while the same run was clean on macOS.
    """
    window = _FakeWindow(alpha=1.0)

    reapply_transparency(window)

    assert window.alpha == 0.0, "the window was left opaque"
    assert ("-alpha", 0.0) in window.calls


def test_reapply_transparency_survives_a_destroyed_window():
    """A window destroyed between the deiconify and this call is not an error."""
    window = _FakeWindow(raises=True)

    reapply_transparency(window)  # must not raise

    assert window.calls == [("-alpha", 0.0)]


def test_the_wrapper_reapplies_after_calling_through():
    """It must do BOTH: map the window, then take the opacity back off.

    Silencing deiconify hung tests/test_item_editor_sash.py — the window never
    maps and its geometry never resolves — so calling through is load-bearing.
    Reapplying is load-bearing too, because the re-map is what drops the
    opacity on X11. A wrapper doing only one of the two is useless, and which
    one it does cannot be seen from the installed method without a real mapped
    window.
    """
    calls = []

    def fake_original(window, *args, **kwargs):
        calls.append("mapped")
        window.alpha = 1.0          # what an X11 re-map does to the opacity
        return "deiconified"

    wrapped = wrap_reapplying_transparency(fake_original)
    window = _FakeWindow(alpha=0.0)

    assert wrapped(window) == "deiconified", "the return value was swallowed"
    assert calls == ["mapped"], (
        "the real deiconify was not called — silencing it hangs the sash test"
    )
    assert window.alpha == 0.0, (
        "the window was mapped and left opaque: the re-map dropped the alpha "
        "and the wrapper did not put it back"
    )


@pytest.mark.parametrize("cls_name", ["CTk", "CTkToplevel"])
@pytest.mark.parametrize("call", ["deiconify", "update_idletasks", "update"])
def test_the_mapping_calls_are_wrapped_to_reapply_transparency(cls_name, call):
    """The guard has to be installed, not merely defined (P21).

    ``deiconify`` is wrapped rather than silenced: silencing it hung
    tests/test_item_editor_sash.py, because the window never maps and its
    geometry never resolves. Wrapping keeps the map and restores the alpha the
    re-map dropped.
    """
    cls = getattr(ctk, cls_name)

    assert getattr(getattr(cls, call), "_gmd_reapplies_transparency", False) is True, (
        f"{cls_name}.{call} is not wrapped — X11 drops the opacity on every "
        "map, so a window settled through it comes back visible"
    )


def test_a_new_root_is_withdrawn():
    root = ctk.CTk()
    try:
        assert root.state() == "withdrawn", (
            "a test root is on screen — the conftest fixture is not applied")
    finally:
        root.destroy()


def test_a_new_dialog_is_withdrawn():
    root = ctk.CTk()
    try:
        dialog = ctk.CTkToplevel(root)
        try:
            root.update()
            assert dialog.state() == "withdrawn", (
                "a dialog is on screen and will land over the user's work")
        finally:
            dialog.destroy()
    finally:
        root.destroy()


def test_the_focus_stealing_calls_are_neutralised():
    """lift/focus_force/grab_set must not pull a window to the front."""
    root = ctk.CTk()
    try:
        dialog = ctk.CTkToplevel(root)
        try:
            dialog.lift()
            dialog.focus_force()
            dialog.grab_set()
            root.update()
            assert dialog.state() == "withdrawn"
            assert dialog.grab_current() in (None, ""), (
                "a test took a modal grab and will block the user's input")
        finally:
            dialog.destroy()
    finally:
        root.destroy()


def test_the_process_cannot_come_forward():
    """The window-level hiding never covered the process itself.

    On macOS a withdrawn, transparent window with lift, focus_force, grab_set
    and -topmost all silenced still interrupted the user, because Tk's
    ``NSApplication`` activates the process as it initialises and nothing at
    the window level touches that. ``conftest`` sets the activation policy to
    Prohibited once Tk has built the application object; this asserts the
    policy that is actually in force, not that the call was made.

    Skipped where it cannot hold: off macOS, without pyobjc, and in the mapped
    mode CI runs in, where geometry is read off a laid-out window and the
    process is left alone.
    """
    import sys

    if sys.platform != "darwin":
        pytest.skip("the activation policy is a macOS NSApplication setting")
    try:
        from AppKit import (
            NSApplication,
            NSApplicationActivationPolicyProhibited,
        )
    except Exception:
        pytest.skip("pyobjc AppKit is unavailable, so the policy is unset")
    if not mapped_windows_suppressed():
        pytest.skip(
            f"{NO_MAPPED_WINDOWS_ENV} is unset: windows may be mapped, so the "
            "process is deliberately left able to come forward"
        )

    # A root, so Tk's own NSApplication exists and conftest has acted on it.
    root = ctk.CTk()
    try:
        assert (NSApplication.sharedApplication().activationPolicy()
                == NSApplicationActivationPolicyProhibited), (
            "the test process can be activated and will take the user's "
            "keyboard, whatever its windows do")
    finally:
        root.destroy()


def test_a_test_can_ask_for_a_mapped_window(mapped_windows):
    """The opt-out has to actually work, or the geometry tests silently rot."""
    root = ctk.CTk()
    try:
        dialog = ctk.CTkToplevel(root)
        try:
            dialog.geometry("400x300")
            dialog.update()
            assert dialog.state() != "withdrawn"
            assert dialog.winfo_width() > 1, (
                "a mapped window still has no layout, so the geometry tests "
                "that depend on this fixture cannot work")
        finally:
            dialog.destroy()
    finally:
        root.destroy()


#: Every test that generates a real Tk event and then pumps the event loop, or
#: asks outright for a window that is not withdrawn. Exact, not a floor, for
#: the reason ``test_the_documented_mapped_window_count_is_the_real_one`` gives
#: about the count of 29: a floor hides the narrowing it exists to catch. These
#: five all request ``mapped_windows``; the other 24 tests that request it do
#: so to read real geometry, which this guard has never demanded.
DRIVES_REAL_EVENTS = {
    "test_plan_screen.py::test_a_real_press_and_release_on_an_item_row_creates_a_block",
    "test_plan_screen.py::test_a_real_release_outside_the_day_creates_nothing",
    "test_plan_screen.py::test_a_real_right_click_on_a_block_opens_the_menu",
    "test_plan_screen.py::test_tgm111_a_real_drag_moves_a_block_between_slots",
    "test_today_pin_drag.py::test_real_grip_events_pin_on_upward_drag",
}


def test_every_test_that_needs_a_mapped_window_asks_for_one():
    """A test that drives real Tk events must request ``mapped_windows``.

    ``event_generate`` followed by ``update()`` deadlocks on a withdrawn
    window — it does not fail, it hangs, and a hung suite gives no clue which
    test caused it. This is a source check rather than a behavioural one
    because the alternative is discovering it by waiting for a timeout.

    Purpose: per test, and for the pair rather than for the token. The
             file-level text version of this check was wrong in both
             directions at once (MOD-A2): it failed
             ``test_scheduler_column_resize.py`` for an
             ``event_generate("<Configure>")`` with no pump after it, which
             cannot hang, and it cleared ``test_screen_resize_spc.py`` and
             ``test_unified_panel_design.py``, which do the same thing, because
             the word ``mapped_windows`` appeared elsewhere in those files —
             in one of them only inside another guard's own source. Demanding
             the fixture for a test that does not need it is not a harmless
             over-reach: it puts a real window on the user's screen and adds
             one to the set the documented local workflow skips.
    Tests:   test_the_mapped_window_detector_asks_for_the_pair_not_the_token
    """
    import ast
    from pathlib import Path

    from tests.display_capabilities import (
        fixture_names,
        merge_functions,
        module_functions,
        needs_a_mapped_window,
        test_functions,
    )

    tests_dir = Path(__file__).resolve().parent
    # Every conftest pytest would apply here, not one named file: shared
    # fixtures live in the root one today, and a window mapped by a fixture
    # whose body is outside the lookup reads as needing nothing. Asserted
    # rather than assumed, because this arm contributes nothing to the live
    # tree and so could break green (cold pass, 2026-11-16).
    root_conftest = tests_dir.parent / "conftest.py"
    assert root_conftest.exists(), (
        f"{root_conftest} is gone, and it is where this repo's shared fixtures "
        "live; the shared-fixture arm of this guard would read nothing and a "
        "window mapped by one of them would be invisible to it"
    )
    conftests = [candidate for candidate
                 in (root_conftest, tests_dir / "conftest.py")
                 if candidate.exists()]
    shared = merge_functions(*(
        module_functions(ast.parse(candidate.read_text(encoding="utf-8")))
        for candidate in conftests))

    def qualified(path, node, enclosing):
        """The label a test is named by here: file, classes, then the test.

        Qualified, because two classes in one file may give a method the same
        name -- and a bare name would collapse them into one entry, so one of
        the two disappearing would leave the set below still matching.
        """
        parts = [cls.name for cls in enclosing if isinstance(cls, ast.ClassDef)]
        return f"{path.name}::" + ".".join(parts + [node.name])

    detected, offenders = set(), []
    for path in sorted(tests_dir.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        lookup = merge_functions(shared, module_functions(tree))
        for node, enclosing in test_functions(tree):
            if not needs_a_mapped_window(node, lookup, enclosing):
                continue
            detected.add(qualified(path, node, enclosing))
            if "mapped_windows" not in fixture_names(node, enclosing):
                offenders.append(qualified(path, node, enclosing))
    assert not offenders, (
        "these tests generate a real Tk event and then pump the event loop, "
        "or ask for a window that is not withdrawn, without requesting the "
        f"mapped_windows fixture, so the suite will hang: {offenders}"
    )
    assert detected == DRIVES_REAL_EVENTS, (
        f"the detector sees {sorted(detected)}. A guard that reports no "
        "offenders because it stopped detecting anything is a green run, so "
        "the set is named here the way the mapped-window count is: a real "
        "event test ADDED to the suite belongs in DRIVES_REAL_EVENTS, and one "
        "that disappears from this set without being deleted is the detector "
        "breaking, not the suite improving"
    )

def test_the_mapped_window_detector_asks_for_the_pair_not_the_token():
    """The guard above is only as good as what it counts as the hazard.

    Purpose: its predecessor was a substring search, and it was wrong in both
             directions — a false demand on a `<Configure>` that cannot hang,
             and a false clearance wherever the word appeared in a comment or
             in another guard's own source. Replacing it with a detector moves
             that risk into the detector, so the detector gets the assertions:
             an exact set over a synthetic module, one arm per way it could be
             fooled. Six of the arms are the cold passes' own findings. The
             first pass: a name collision between two classes cleared a
             hazardous test silently, and a `usefixtures` mark on a class was
             invisible. The second: the body that lost a collision on a CALLEE
             was discarded too, a module-level mark was unread, and the
             assertions below the arms pin the two functions that resolve a
             collision rather than trusting an arm to exercise them.
    Spec:    BACKLOG.md MOD-A2
    Tests:   this test

    An exact set, not a membership check per arm: an arm that stops being
    detected has to turn the set red, and so does a new false positive. Keyed
    by qualified name, because the collision arm needs two tests that share a
    bare one.
    """
    import ast
    import textwrap

    from tests.display_capabilities import (
        fixture_names,
        merge_functions,
        module_functions,
        needs_a_mapped_window,
        test_functions,
    )

    source = textwrap.dedent('''
        def _click(widget):
            widget.event_generate("<Button-1>")

        def _pump(root):
            root.update()

        def a_mapped_fixture():
            make_screen(withdraw=False)

        def test_pair_in_the_body(root):
            root.event_generate("<Button-1>")
            root.update()

        def test_an_event_with_no_pump(frame):
            frame.event_generate("<Configure>")
            assert frame.fitted == 1

        def test_the_pair_through_helpers(root):
            _click(root)
            _pump(root)

        def test_a_dict_update_is_not_a_pump(frame):
            frame.event_generate("<Configure>")
            seen = {}
            seen.update({"a": 1})

        def test_update_idletasks_is_not_a_pump(frame):
            frame.event_generate("<Configure>")
            frame.update_idletasks()

        def test_a_pump_with_no_event(root):
            root.update()

        def test_a_window_asked_for_on_purpose(a_mapped_fixture):
            assert True

        class TestReachedThroughSelf:
            def helper(self, widget):
                widget.event_generate("<Button-1>")
                widget.update()

            def test_a_method_calling_its_own_helper(self, widget):
                self.helper(widget)

        def _shadowed(widget):
            widget.tap()

        class TestCollidingNameHazardous:
            def test_a_name_two_classes_share(self, root):
                root.event_generate("<Button-1>")
                root.update()

            def _shadowed(self, widget):
                widget.event_generate("<Button-1>")
                widget.update()

            def test_through_a_shadowed_helper(self, widget):
                self._shadowed(widget)

        class TestCollidingNameHarmless:
            def test_a_name_two_classes_share(self):
                assert True

        @pytest.mark.usefixtures("a_mapped_fixture")
        class TestMarkedOnTheClass:
            def test_the_mark_is_the_request(self):
                assert True

        @pytest.mark.usefixtures("mapped_windows")
        class TestAskingOnTheClass:
            def test_covered_by_the_class_mark(self, root):
                root.event_generate("<Button-1>")
                root.update()
    ''')

    tree = ast.parse(source)
    lookup = module_functions(tree)

    def label(node, enclosing):
        classes = [cls.name for cls in enclosing
                   if isinstance(cls, ast.ClassDef)]
        return ".".join(classes + [node.name])

    tripped = {label(node, enclosing)
               for node, enclosing in test_functions(tree)
               if needs_a_mapped_window(node, lookup, enclosing)}

    assert tripped == {
        "test_pair_in_the_body",
        "test_the_pair_through_helpers",
        "test_a_window_asked_for_on_purpose",
        "TestReachedThroughSelf.test_a_method_calling_its_own_helper",
        "TestCollidingNameHazardous.test_a_name_two_classes_share",
        "TestCollidingNameHazardous.test_through_a_shadowed_helper",
        "TestMarkedOnTheClass.test_the_mark_is_the_request",
        "TestAskingOnTheClass.test_covered_by_the_class_mark",
    }, (
        "the detector read the synthetic module as "
        f"{sorted(tripped)}; a test it stops seeing hangs the suite, and one "
        "it wrongly sees is a window on the user's screen for nothing"
    )

    # A module-level mark, which is this repo's spelling for a whole file and
    # needs its own source: written into the module above it would mark every
    # test there and tell us nothing. Both halves again -- the mark as a way to
    # reach a window, and the mark as the request for one.
    whole_file = textwrap.dedent(f'''
        {"py" + "test"}mark = {"py" + "test"}.mark.usefixtures("a_mapped_fixture")

        def a_mapped_fixture():
            make_screen(withdraw=False)

        def test_covered_by_the_module_mark():
            assert True
    ''')
    module_tree = ast.parse(whole_file)
    module_lookup = module_functions(module_tree)
    assert all(needs_a_mapped_window(node, module_lookup, enclosing)
               for node, enclosing in test_functions(module_tree)), (
        "a module-level mark asking for a window-mapping fixture read as "
        "needing no window; ten test files here mark a whole file that way, "
        "so a file given a real window would be invisible to the guard"
    )

    # The other half of the class-mark finding: the request has to be read off
    # the class too, or the guard calls the test above an offender and sends
    # the author to add a parameter the mark already supplies.
    asked = {label(node, enclosing): fixture_names(node, enclosing)
             for node, enclosing in test_functions(tree)}
    assert "mapped_windows" in asked.get(
        "TestAskingOnTheClass.test_covered_by_the_class_mark", set()), (
        "a usefixtures mark on the class was not read as a fixture request, "
        "so a test that does ask for a mapped window reads as one that does "
        "not -- an offender the guard invents, and a real window the "
        "documented count of 29 would not mention"
    )

    # Both collisions, asserted on the two functions that resolve them rather
    # than only through an arm above that happens to exercise one of them. The
    # shadowed-helper arm only reddens when the losing body is the hazardous
    # one, which depends on the order ast.walk happens to yield; these two do
    # not, and they name the function at fault when they fail.
    hazardous = ast.parse(textwrap.dedent("""
        def helper(widget):
            widget.event_generate("<Button-1>")
            widget.update()
    """))
    harmless = ast.parse(textwrap.dedent("""
        def helper(widget):
            widget.tap()
    """))
    for first, second, which in ((hazardous, harmless, "the later lookup"),
                                 (harmless, hazardous, "the earlier lookup")):
        merged = merge_functions(module_functions(first),
                                 module_functions(second))
        assert len(merged["helper"]) == 2, (
            f"merging two lookups that both define `helper` kept "
            f"{len(merged['helper'])} of the 2 bodies, dropping {which}'s; a "
            "conftest fixture and a same-named helper in the test file collide "
            "exactly this way, and the body that loses takes its markers with "
            "it -- a silent pass"
        )

    one_module = ast.parse(textwrap.dedent("""
        def helper(widget):
            widget.tap()

        class Holder:
            def helper(self, widget):
                widget.event_generate("<Button-1>")
                widget.update()
    """))
    assert len(module_functions(one_module)["helper"]) == 2, (
        "module_functions kept one body for a name defined twice in one "
        "module, so whichever body lost the collision was discarded; 29 of "
        "this repo's test files define some name twice"
    )


def test_a_remapped_window_is_made_transparent_again(mapped_windows):
    """A real window that came back opaque is put back, on any platform.

    The neighbouring test caught this on CI and not on macOS, because only X11
    actually drops ``_NET_WM_WINDOW_OPACITY`` when a window is re-mapped — so
    it is a check that only fires on one of the two platforms the suite runs
    on, and it fired five pushes late.

    Forcing the alpha back to 1.0 by hand produces the same STATE the X11
    re-map produces, which is what the wrapper has to recover from. That makes
    the assertion platform-independent: it fails on macOS too if the wrapper
    stops working, instead of waiting for CI to notice.

    Asserts the width as well, because recovering the opacity by refusing to
    map the window would satisfy the first half and hang the sash test.
    """
    import customtkinter as ctk

    window = ctk.CTk()
    try:
        window.geometry("400x300")
        window.update_idletasks()

        # The state an X11 map leaves behind, forced by hand. Checked for the
        # settle path and the deiconify path separately, because they are
        # different wrappers and CI failed on each of them in turn: fixing
        # deiconify simply revealed that the FIRST map had already done it.
        window.attributes("-alpha", 1.0)
        window.update_idletasks()
        alpha_after_settle = float(window.attributes("-alpha"))

        window.attributes("-alpha", 1.0)
        window.deiconify()
        window.update_idletasks()
        alpha = float(window.attributes("-alpha"))
        width = window.winfo_width()
    finally:
        window.destroy()

    assert alpha_after_settle == 0.0, (
        f"a window left opaque by its map stayed opaque through "
        f"update_idletasks (alpha={alpha_after_settle})"
    )

    assert alpha == 0.0, (
        f"a re-mapped window was left visible (alpha={alpha}) — it will appear "
        "over the user's work and take their keyboard"
    )
    assert width > 1, (
        f"the window is not laid out (width={width}); transparency was bought "
        "by not mapping it, which hangs the tests that read real geometry"
    )


def test_a_mapped_window_is_invisible_but_still_measurable(mapped_windows):
    """The three tests that need real geometry must not put anything on screen.

    Withdrawing a window makes ``winfo_width()`` return 1, so the geometry
    contracts cannot be checked without mapping it — and a mapped window on
    macOS appears and takes keyboard focus, interrupting whoever is using the
    machine. Moving it off-screen does not help: macOS clamps it back onto the
    display.

    Full transparency does. Tk lays the window out normally, so geometry and
    real events work, and nothing is drawn. This asserts both halves, because
    each without the other is useless: alpha 0 on a withdrawn window measures
    nothing, and a measurable window at alpha 1 is the problem.
    """
    import customtkinter as ctk

    window = ctk.CTk()
    try:
        window.geometry("400x300")
        window.update_idletasks()
        alpha = float(window.attributes("-alpha"))
        width = window.winfo_width()
        # deiconify must not undo it either: a screen calling deiconify after
        # construction put its window back on the display.
        window.deiconify()
        window.update_idletasks()
        alpha_after_deiconify = float(window.attributes("-alpha"))
    finally:
        window.destroy()
    assert alpha_after_deiconify == 0.0, (
        "deiconify() made the window visible again"
    )

    assert alpha == 0.0, (
        f"a mapped window is visible (alpha={alpha}). It will appear over the "
        "user's work and take their keyboard."
    )
    assert width > 1, (
        f"geometry is unusable (winfo_width={width}). Transparency must not be "
        "implemented by withdrawing the window, or the tests that need real "
        "measurements silently start asserting on 1."
    )


class _RecordingTk:
    """Records every ``tk.call``, and refuses to forward a -topmost write.

    The silencing tests asserted the wrapper's return value, which left them
    green against a wrapper that called through and then returned None -- the
    exact regression the silencing exists to prevent. They now assert on what
    reached Tk. It is not forwarded even when it arrives: an un-silenced
    -topmost during a run beachballed this machine, which is why the wrapper
    exists, so a failing test must report that and not reproduce it.
    """

    def __init__(self, real):
        self._real = real
        self.calls = []

    @staticmethod
    def _flatten(args):
        """Tk takes a call either flat or packed into one tuple.

        Measured 2026-11-11: ``Wm.wm_attributes`` hands it
        ``(('wm', 'attributes', '.!ctktoplevel', '-alpha', 0.5),)``. Matching
        the flat shape alone made the first version of this spy record the
        call and recognise nothing, so the test passed against a wrapper that
        called through -- vacuous in the one direction it exists to measure.
        """
        while len(args) == 1 and isinstance(args[0], tuple):
            args = args[0]
        return args

    @classmethod
    def _is_a_topmost_write(cls, args):
        flat = cls._flatten(args)
        return (flat[:2] == ("wm", "attributes") and "-topmost" in flat[3:]
                and flat.index("-topmost") < len(flat) - 1)

    def call(self, *args):
        self.calls.append(args)
        if self._is_a_topmost_write(args):
            return ""
        return self._real.call(*args)

    def __getattr__(self, name):
        return getattr(self._real, name)

    @property
    def topmost_writes(self):
        return [self._flatten(call) for call in self.calls
                if self._is_a_topmost_write(call)]


def test_topmost_is_silenced_for_the_run():
    """Setting -topmost during a test run must do nothing.

    lift, focus_force and grab_set were silenced and this was not, so any code
    that raised a modal by re-asserting -topmost went straight through. A run
    then forced hundreds of window-server round-trips and the machine locked up
    while the suite was going — the exact interruption this module exists to
    prevent, through the one door left open.
    """
    # An explicit root, like every other test here. A bare CTkToplevel() makes
    # Tk build an implicit default root, and tearing that down invalidates the
    # image registry for every test that runs afterwards — which showed up as
    # `image "pyimage31" doesn't exist` in an unrelated screen test, ~300 tests
    # later and only in a full run.
    root = ctk.CTk()
    try:
        window = ctk.CTkToplevel(root)
        real, spy = window.tk, _RecordingTk(window.tk)
        try:
            window.tk = spy
            # Display-independent: it asserts the write never reached Tk. The
            # read-back this replaced reported nothing on Xvfb and passed there
            # whatever the wrapper did (CIG-A1).
            returned = window.attributes("-topmost", True)
            # A positive control: -alpha passes through, so it must reach the
            # recorder. Without it `topmost_writes == []` below is an empty
            # list from a spy that was never in the path, which is how the
            # first version of this test passed while measuring nothing.
            window.attributes("-alpha", 0.0)
        finally:
            window.tk = real
        assert spy.calls, (
            "the recorder never saw the -alpha write, so it was not in the "
            "path and the assertion below would pass whatever happened"
        )
        assert spy.topmost_writes == [], (
            "-topmost reached Tk during a test run; it must be silenced like "
            f"lift, focus_force and grab_set: {spy.topmost_writes}"
        )
        assert returned is None, (
            "the wrapper passed a -topmost write through to Tk; the real call "
            "returns '', never None"
        )
    finally:
        root.destroy()


def test_topmost_is_silenced_under_its_other_name_too():
    """wm_attributes is the same function as attributes, under a second name.

    Patching one and testing that one leaves the other as an unguarded way to
    raise a window over the user's work — and the guard's own test stays green,
    because it exercises the spelling that was patched.
    """
    root = ctk.CTk()
    try:
        window = ctk.CTkToplevel(root)
        real, spy = window.tk, _RecordingTk(window.tk)
        try:
            window.tk = spy
            returned = window.wm_attributes("-topmost", True)
            # A positive control: -alpha passes through, so it must reach the
            # recorder. Without it `topmost_writes == []` below is an empty
            # list from a spy that was never in the path, which is how the
            # first version of this test passed while measuring nothing.
            window.wm_attributes("-alpha", 0.0)
        finally:
            window.tk = real
        assert spy.calls, (
            "the recorder never saw the -alpha write, so it was not in the "
            "path and the assertion below would pass whatever happened"
        )
        assert spy.topmost_writes == [], (
            "-topmost reached Tk through wm_attributes; both spellings must "
            f"be silenced: {spy.topmost_writes}"
        )
        assert returned is None, (
            "wm_attributes passed a -topmost write through to Tk"
        )
    finally:
        root.destroy()


def test_alpha_still_passes_through_the_attributes_wrapper(mapped_windows):
    """Silencing -topmost must not break the transparency the run depends on.

    The wrapper intercepts attributes() wholesale, so it would be easy to drop
    -alpha with it — and every window in the suite would become visible.

    Mapped rather than gated by the precondition: an unmapped window does not
    report -alpha back on Xvfb, so this skipped on CI and measured nothing
    there. The two transparency tests above pass on CI for exactly this reason
    (CIG-A2).
    """
    root = ctk.CTk()
    try:
        window = ctk.CTkToplevel(root)
        window.geometry("400x300")
        window.update_idletasks()
        window.attributes("-alpha", 0.0)
        window.update_idletasks()
        assert float(window.attributes("-alpha")) == 0.0, (
            "the attributes wrapper swallowed -alpha; windows would be visible"
        )
    finally:
        root.destroy()


# --- windows must not outlive the test that made them -----------------------
#
# Hiding a window is not releasing it. A run leaked 37 live windows, measured
# with CGWindowList: the count climbed monotonically through the run and only
# dropped to zero when pytest exited. Tk drives one UI thread, so the
# WindowServer work those windows keep alive is what made the machine crawl.


# The window classes tests are allowed to build — the ones conftest patches,
# registers in _LIVE_WINDOWS and sweeps at teardown. Anything else reaches Tk
# without any of that.
ALLOWED_WINDOW_CLASSES = {"CTk", "CTkToplevel", "Tk", "Toplevel"}

# Covered by a different mechanism, so listed separately rather than folded in.
# These build no Python window object to patch, register or sweep — conftest
# replaces the functions themselves, so they record what would have been shown
# and return without displaying anything. Exact, like the set above: a test
# calling a messagebox function that is NOT neutralised shows up here and gets
# a decision, rather than blocking the run.
ALLOWED_NEUTRALISED_DIALOGS = {"showerror", "askyesno", "askokcancel",
                               "askquestion"}


def _is_alive(window) -> bool:
    """Whether a window still exists, for roots as well as children.

    A CTk root owns its own Tcl interpreter, and destroying it tears that
    interpreter down — so winfo_exists() does not return 0 afterwards, it
    raises "application has been destroyed". Both mean gone.
    """
    import tkinter

    try:
        return bool(window.winfo_exists())
    except tkinter.TclError:
        return False


def test_a_leaked_window_is_destroyed_at_teardown():
    """WL-1 — a window a test does not destroy is destroyed for it.

    This is the net beneath every test, including one that fails an assertion
    before reaching its own destroy() — which is not hypothetical: a failing
    test in test_ui_presence leaked its root and the next test needing an image
    died with `image "pyimage31" doesn't exist`.
    """
    from conftest import _LIVE_WINDOWS, destroy_windows_created_since

    before = set(_LIVE_WINDOWS)
    leaked = ctk.CTk()                      # deliberately never destroyed here
    assert leaked in _LIVE_WINDOWS, "the guard did not register a new window"

    destroyed = destroy_windows_created_since(before)

    assert destroyed >= 1
    assert not _is_alive(leaked), "the leaked window survived the sweep"


def test_the_sweeper_leaves_earlier_windows_alone():
    """WL-2 — only windows created during this test are swept.

    Every window fixture in this suite is function-scoped, but if one were ever
    module- or session-scoped this is the assertion that would catch the
    sweeper tearing down something a later test still needed.
    """
    from conftest import _LIVE_WINDOWS, destroy_windows_created_since

    keep = ctk.CTk()
    try:
        snapshot = set(_LIVE_WINDOWS)       # taken AFTER `keep` exists
        transient = ctk.CTkToplevel(keep)

        destroy_windows_created_since(snapshot)

        assert _is_alive(keep), "the sweeper destroyed a pre-existing window"
        assert not _is_alive(transient)
    finally:
        keep.destroy()


def test_the_sweeper_survives_a_root_destroyed_with_its_children():
    """WL-3 — destroying a root destroys its children, so the child's turn raises.

    That is the normal case, not a fault, and it must not break the sweep or
    stop later windows being cleaned up.
    """
    from conftest import _LIVE_WINDOWS, destroy_windows_created_since

    snapshot = set(_LIVE_WINDOWS)
    root = ctk.CTk()
    ctk.CTkToplevel(root)                   # will already be gone by its turn
    unrelated = ctk.CTk()

    destroyed = destroy_windows_created_since(snapshot)

    assert destroyed >= 1
    assert not _is_alive(root)
    assert not _is_alive(unrelated), (
        "a raise while destroying one window stopped the rest being swept"
    )


def test_raw_tkinter_windows_are_hidden_and_registered_too():
    """WL-5 — tk.Tk and tk.Toplevel, not just the customtkinter pair.

    tests/test_app_icon.py builds three raw tk.Tk roots. They were destroyed,
    so they never leaked, but the guard patched only ctk.CTk and
    ctk.CTkToplevel — so those three got neither the alpha nor the withdraw and
    each one flashed a real window on screen.
    """
    import tkinter as tk

    from conftest import _LIVE_WINDOWS

    root = tk.Tk()
    try:
        # These four hold on any display, and this is the only test in the
        # suite that drives a raw tk.Tk and tk.Toplevel through the guard --
        # WL-5's whole subject -- so they must not sit behind anything that
        # can skip. The -alpha read-back used to, and took the whole test with
        # it on CI; it is the mapped test below now (CIG-A2).
        assert root in _LIVE_WINDOWS, "a raw tk.Tk was not registered for cleanup"
        assert root.state() == "withdrawn", "a raw tk.Tk was left on screen"

        child = tk.Toplevel(root)
        assert child in _LIVE_WINDOWS, "a raw tk.Toplevel was not registered"
        assert child.state() == "withdrawn"
    finally:
        root.destroy()


def test_a_raw_tkinter_window_is_transparent_when_mapped(mapped_windows):
    """WL-5's read-back half, on a window the compositor has actually mapped.

    Withdrawn, this reported nothing on Xvfb. It cannot join the test above,
    which asserts those same windows are *withdrawn* -- the state this fixture
    exists to switch off.
    """
    import tkinter as tk

    root = tk.Tk()
    try:
        root.geometry("400x300")
        root.update_idletasks()
        alpha = float(root.attributes("-alpha"))
    finally:
        root.destroy()

    assert alpha == 0.0, (
        f"a raw tk.Tk was mapped at alpha={alpha} — it is drawn over the "
        "user's work and takes their keyboard"
    )


def test_no_helper_builds_a_window_the_suite_cannot_reach():
    """WL-4 — every window built in tests/ goes through a patched class.

    The first version of this asked whether the names it found were in the
    allowed set, having only collected names that were in the allowed set. A
    tautology: it stayed green over a file containing nothing but
    `ctk.CTkInputDialog(...)` and `tkinter.simpledialog.Dialog(...)`.

    Inverted. The candidates come from the toolkit at runtime — every class in
    customtkinter or tkinter that is a window, plus the dialog helpers that
    build one through Tcl without a Python class — and the assertion is an
    exact set, so a test reaching Tk any other way shows up as an extra rather
    than being quietly filtered out before the comparison.
    """
    import ast
    import pathlib
    import tkinter

    import customtkinter

    window_makers = {"showinfo", "showwarning", "showerror", "askyesno",
                     "askokcancel", "askretrycancel", "askquestion",
                     "askstring", "askinteger", "askfloat",
                     "askopenfilename", "asksaveasfilename", "askdirectory",
                     "askcolor"}
    for module in (customtkinter, tkinter):
        for name, obj in vars(module).items():
            if isinstance(obj, type) and issubclass(obj, tkinter.Wm):
                window_makers.add(name)

    assert ALLOWED_WINDOW_CLASSES <= window_makers, (
        "the allow-list names something the toolkit does not consider a window"
    )
    assert ALLOWED_NEUTRALISED_DIALOGS <= window_makers, (
        "the neutralised-dialog list names something that is not one"
    )
    import tkinter.messagebox as _messagebox
    for _name in ALLOWED_NEUTRALISED_DIALOGS:
        assert getattr(_messagebox, _name).__name__ == "recorder", (
            f"messagebox.{_name} is not neutralised, so a test calling it "
            "would block the run waiting for a click"
        )

    # Named with the reason rather than skipped by a pattern, so a file cannot
    # fall out of coverage quietly. test_source_asserts.py contains
    # `messagebox.showerror(...)` inside a class of *parsing subjects* — source
    # that source_asserts.py is pointed at and which nothing ever calls.
    NOT_EXECUTED = {"test_source_asserts.py"}

    root = pathlib.Path(__file__).resolve().parents[1] / "tests"
    found = set()
    for path in sorted(root.glob("*.py")):
        if path.name in NOT_EXECUTED:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", None)
            if name in window_makers:
                found.add(name)

    allowed = ALLOWED_WINDOW_CLASSES | ALLOWED_NEUTRALISED_DIALOGS
    assert found == allowed, (
        "tests build windows the guard does not patch, register, sweep or "
        f"neutralise: {sorted(found - allowed)}"
    )


@pytest.mark.parametrize("cls_name", ["CTk", "CTkToplevel"])
def test_deiconify_puts_the_window_back_out_of_sight(cls_name):
    """A window that maps itself must not stay mapped.

    Application code calls deiconify — ItemEditorDialog._finalize_dialog_window
    does it for every dialog it builds — so a window conftest withdrew at
    construction mapped itself again moments later and stayed that way.
    Invisible at alpha 0, but a real on-screen window to the WindowServer:
    measured at 30 alive at once mid-run, `onscreen=True, alpha=0.0`.

    The re-withdraw runs after the call through, so the layout the deiconify
    was needed for has already resolved. Silencing deiconify outright is what
    hung test_item_editor_sash, and this is deliberately not that.
    """
    cls = getattr(ctk, cls_name)
    assert getattr(getattr(cls, "deiconify"), "_gmd_rewithdraws", False) is True, (
        f"{cls_name}.deiconify does not put the window back out of sight"
    )


def test_a_deiconified_window_is_withdrawn_again():
    """The behaviour, not just the marker."""
    root = ctk.CTk()
    try:
        root.deiconify()
        assert root.state() == "withdrawn", (
            "deiconify left the window mapped; it stays that way until destroyed"
        )
    finally:
        root.destroy()


# --- messagebox: the hole in the same guard ---------------------------------

def test_b51_a_messagebox_records_instead_of_blocking(messageboxes):
    """B5.1 — the run must never stop waiting for a click.

    ``grab_set``, ``lift``, ``focus_force`` and ``-topmost`` were silenced;
    ``tkinter.messagebox`` was not, and it is the same class — a call that
    seizes the run until a human answers it (P5).
    """
    import tkinter.messagebox as messagebox

    result = messagebox.showerror("A title", "A message")

    assert ("showerror", "A title", "A message") in messageboxes, (
        "the messagebox was not recorded, so it was probably shown"
    )
    assert result == "ok", "the stub must answer, or callers block on None"


def test_b51b_an_unanswered_question_authorises_nothing():
    """B5.1 — every ask* defaults to the negative answer.

    A test that reaches an unpatched confirmation must not have it agreed to
    on its behalf; several of them guard deletions.
    """
    import tkinter.messagebox as messagebox

    assert messagebox.askyesno("Delete?", "Really?") is False
    assert messagebox.askokcancel("Delete?", "Really?") is False
    assert messagebox.askquestion("Delete?", "Really?") == "no"


def test_b51c_a_test_may_still_answer_for_itself(monkeypatch, messageboxes):
    """B5.1 — the session patch must not defeat a local one.

    Fifteen tests patch messagebox themselves, most of them to say yes to a
    confirmation. They set the same attribute on the same module object, so a
    local patch has to win and be restored afterwards.
    """
    import tkinter.messagebox as messagebox

    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    assert messagebox.askyesno("Delete?", "Really?") is True
    monkeypatch.undo()
    assert messagebox.askyesno("Delete?", "Really?") is False, (
        "the session default did not come back after a local patch"
    )


def test_b51d_the_record_starts_empty_for_each_test():
    """B5.1 — the fixture shows this test's boxes and not an earlier test's.

    The recorder is installed for the session and appends whether or not the
    running test asked for the fixture, so a version that only trimmed the
    tail on teardown left an unrequesting test's dialogs in the list for the
    rest of the run. The fixture yields the list itself, so they showed up in
    every later test that read it: an equality assertion was unusable and a
    membership assertion was only accidentally right.

    Driven by calling the fixture function rather than by pairing two tests,
    so the proof does not depend on collection order. The residue is put in
    deliberately and the list is left as it was found.
    """
    import contextlib

    import conftest

    before = list(conftest._MESSAGEBOXES)
    conftest._MESSAGEBOXES.append(("showerror", "left over", "from another test"))
    try:
        generator = conftest.messageboxes.__wrapped__()
        shown = next(generator)
        assert shown == [], (
            f"the fixture handed this test an earlier one's dialogs: {shown}"
        )
        with contextlib.suppress(StopIteration):
            next(generator)
        assert conftest._MESSAGEBOXES == [], (
            "teardown left dialogs behind for the next test: "
            f"{conftest._MESSAGEBOXES}"
        )
    finally:
        conftest._MESSAGEBOXES[:] = before


def test_b52_a_failing_timer_ending_does_not_hang_the_run(tmp_path, messageboxes):
    """B5.2 — the case that actually cost two minutes of a review pass.

    Every timer ending wraps its body in ``except Exception`` and calls
    ``_report_error``. Before this, a test that raised inside one opened a
    real modal and the run stopped there. The assertion is simply that this
    function returns.

    MOD-M2 moved that handler off the platform dialog and onto the window's
    own notice line, so the channel asserted here changed with it (case b:
    the behaviour changed on purpose). The dialog cannot come back without
    this test seeing it -- ``messageboxes`` stays, asserted empty.
    """
    import customtkinter as ctk

    from src.getmoredone.db_manager import DatabaseManager
    from src.getmoredone.models import ActionItem
    from src.getmoredone.screens.timer_window import TimerWindow

    manager = DatabaseManager(str(tmp_path / "hang.db"))
    root = ctk.CTk()
    root.withdraw()
    try:
        item = ActionItem(who="Self", title="A task", planned_minutes=30,
                          deliverable="an artifact")
        manager.create_action_item(item)
        timer = TimerWindow(root, manager, item)

        # The shape of a real failure inside an ending: something the handler
        # cannot help with, on the path that reports it.
        timer._report_error("Failed to complete action: boom")

        assert timer.notice_label().cget("text") == (
            "Failed to complete action: boom"
        ), "the ending's error path put nothing on the notice line"
        assert messageboxes == [], (
            f"the ending's error path opened a platform dialog: {messageboxes}"
        )
        timer.destroy()
    finally:
        root.destroy()
        manager.close()


def test_vtfa3_the_shared_root_takes_the_size_it_is_given(monkeypatch):
    """VTF-A3 — one builder replaces eight copies, so its size must be right.

    The eight copies set 1400x900, 1200x800 or nothing. Recorded as the call
    the builder makes, not read back from the window: a withdrawn window's
    ``wm_geometry`` reports ``1x1`` or the requested size depending on what
    ran before it, so a read-back passes alone and fails in the file.
    """
    asked = []
    monkeypatch.setattr(ctk.CTk, "geometry",
                        lambda self, spec=None: asked.append(spec))
    sized = withdrawn_root("1234x567+0+0")
    unsized = withdrawn_root(geometry=None)
    default = withdrawn_root()
    try:
        assert asked == ["1234x567+0+0", "1400x900+0+0"], asked
        assert sized.state() == "withdrawn"
    finally:
        for root in (sized, unsized, default):
            root.destroy()


def test_bsfm4_topmost_is_silenced_inside_a_call_that_sets_several():
    """BSF-M4 (CGH-A1) — ``-topmost`` after another attribute is still dropped.

    Spec: docs/unused-docs/implementation_plan_2026-11-13_backlog_small_fixes.md

    The wrapper looked at the first argument only, so
    ``attributes("-alpha", 0.0, "-topmost", True)`` went to Tk whole. The
    ``-alpha`` half must still arrive: dropping the whole call would hide a
    real write. On Python 3.13 the keyword form ``topmost=True`` is checked too.
    """
    import sys

    root = ctk.CTk()
    try:
        window = ctk.CTkToplevel(root)
        real, spy = window.tk, _RecordingTk(window.tk)
        try:
            window.tk = spy
            window.attributes("-alpha", 0.0, "-topmost", True)
            if sys.version_info >= (3, 13):
                window.attributes(alpha=0.0, topmost=True)
        finally:
            window.tk = real
        alpha_writes = [
            _RecordingTk._flatten(call) for call in spy.calls
            if "-alpha" in _RecordingTk._flatten(call)
        ]
        # Exact: one per call made, so the 3.13 keyword call's -alpha is
        # checked too, not covered by the positional one.
        expected = 2 if sys.version_info >= (3, 13) else 1
        assert len(alpha_writes) == expected, (
            f"the -alpha half of a call did not reach Tk: {alpha_writes}"
        )
        assert spy.topmost_writes == [], (
            f"-topmost reached Tk inside a multi-attribute call: {spy.topmost_writes}"
        )
    finally:
        root.destroy()
