"""The arithmetic behind the Item Editor's Description / Next Action divider.

Purpose: TBR-M3 — hold the drag arithmetic, the clamp and the ratio-to-weights
         conversion as pure functions, so the divider's contract can be tested
         without a laid-out Tk window.
Spec:    docs/spec_2026-12-03_editor_text_panels.md#2-tbr--the-two-boxes-are-re-sizable-against-each-other
Tests:   tests/test_item_editor_text_panels.py::test_tbrm3_neither_box_can_be_dragged_below_the_minimum
         tests/test_item_editor_text_panels.py::test_tbrm3_a_zero_or_negative_total_height_returns_the_ratio_unchanged
         tests/test_item_editor_text_panels.py::test_tbrm2_the_split_is_applied_as_row_weights_that_sum_to_one_hundred

Pure on purpose. A withdrawn Tk window reports ``winfo_height() == 1``, so a
test that checked the clamp against real pixels would need the
``mapped_windows`` fixture -- a real on-screen window that takes keyboard
focus, and that the documented local workflow
(``GETMOREDONE_NO_MAPPED_WINDOWS=1``) skips. The clamp is the part most worth
having under test on every run, so it lives where no window is needed.
"""

import math

# The fewest pixels either text box is ever left with, however the divider is
# dragged. Also each box's requested height: with a small request nearly all of
# the left column's spare height is distributed by row weight, so the split on
# screen tracks the ratio instead of trailing a tall fixed base in each row
# (TBR-M2).
MIN_TEXT_HEIGHT = 60

# Where an editor with nothing stored opens: the even split the two boxes have
# had until now.
DEFAULT_TEXT_SPLIT_RATIO = 0.5

# The total the two rows' weights sum to. Tk weights are integers, so the ratio
# is expressed in hundredths; 100 is fine enough that a drag reads as smooth
# and coarse enough that the numbers stay readable in a traceback.
WEIGHT_TOTAL = 100


def clamp_text_ratio(raw, default: float = DEFAULT_TEXT_SPLIT_RATIO) -> float:
    """``raw`` as a usable split ratio, or ``default`` when it is not one.

    Rejects NaN and anything at or outside 0..1 the way
    ``SplitPanel._load_ratio`` does for the VSP dividers: a stored 0.0 or 1.0
    is a collapsed box, which is not a state a drag can produce and not one an
    editor should open in.
    """
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return default
    if math.isnan(value) or value <= 0.0 or value >= 1.0:
        return default
    return value


def ratio_after_drag(
    start_ratio: float,
    total_px: int,
    delta_px: int,
    min_px: int = MIN_TEXT_HEIGHT,
) -> float:
    """The split ratio after dragging the divider ``delta_px`` down.

    ``total_px`` is the two boxes' combined height when the drag began, and
    ``start_ratio`` the share the upper box (Description) held then. A positive
    ``delta_px`` is downward, which grows the upper box.

    Returns ``start_ratio`` unchanged where no honest answer exists: a window
    not yet laid out (``total_px <= 0``), or one too short to seat both
    minimums, where moving the divider could only decide which box to crush.
    """
    ratio = clamp_text_ratio(start_ratio)
    total = int(total_px)
    if total <= 0 or total < 2 * min_px:
        return ratio
    upper = ratio * total + delta_px
    upper = max(float(min_px), min(float(total - min_px), upper))
    return upper / total


def weights_for_ratio(ratio: float) -> tuple:
    """``(upper_weight, lower_weight)`` for the two text rows.

    Both are at least 1. A zero weight is the one value that would stop that
    row growing with the window, which is the behaviour this divider must not
    cost the user (TBR-M2), so the ends of the range are held off.
    """
    upper = int(round(clamp_text_ratio(ratio) * WEIGHT_TOTAL))
    upper = max(1, min(WEIGHT_TOTAL - 1, upper))
    return upper, WEIGHT_TOTAL - upper
