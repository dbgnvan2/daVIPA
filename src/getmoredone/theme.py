"""Theme wiring and small semantic style helpers."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Dict, NamedTuple, Optional, Tuple

import customtkinter as ctk

from .paths import resolve_theme_path
from .color_contrast import normalize_hex_color, pick_text_color

logger = logging.getLogger(__name__)

APPEARANCE_MODES = ("system", "dark", "light")
# "davipa" is the brand theme, built from brand.py and the colour system
# document. The rest predate it and are untouched.
THEME_NAMES = ("davipa", "green", "orange", "pink", "grey", "blue", "purple",
               "apple_grey", "black_white")
DEFAULT_THEME_NAME = "apple_grey"
LIST_ROW_FONT_SIZE = 14


def normalize_appearance_mode(value: str) -> str:
    mode = str(value or "").strip().lower()
    return mode if mode in APPEARANCE_MODES else "dark"


def normalize_theme_name(value: str) -> str:
    """Coerce any persisted value to a known theme name.

    ``str()`` first: settings.json is user-writable, so the stored value may be a
    number, null, or anything else a hand-edit left behind.
    """
    name = str(value or "").strip().lower()
    return name if name in THEME_NAMES else DEFAULT_THEME_NAME


def theme_path_for(theme_name: str) -> Path:
    return resolve_theme_path(normalize_theme_name(theme_name))


def apply_theme_settings(settings) -> Tuple[str, str]:
    """Apply appearance mode + color theme from settings.

    Purpose: set the CustomTkinter theme at startup without ever raising.
    Spec:    docs/spec_2026-08-18_downloadable_release.md#r-m1a2
    Tests:   tests/test_packaging_resources.py::test_rm1a2_apply_theme_settings_never_raises_on_bad_name
    """
    global LIST_ROW_FONT_SIZE
    mode = normalize_appearance_mode(getattr(settings, "appearance_mode", "dark"))
    theme_name = normalize_theme_name(getattr(settings, "theme_name", "apple_grey"))
    font_size = getattr(settings, "list_row_font_size", LIST_ROW_FONT_SIZE)
    try:
        LIST_ROW_FONT_SIZE = max(10, min(24, int(font_size)))
    except (TypeError, ValueError):
        LIST_ROW_FONT_SIZE = 14

    ctk.set_appearance_mode(mode)

    # A missing or unreadable theme file must not stop the app from starting —
    # this runs before the first window exists, so an exception here is a launch
    # crash with no UI to report it. Degrade to CustomTkinter's built-in default.
    theme_path = theme_path_for(theme_name)
    if theme_path.exists():
        try:
            ctk.set_default_color_theme(str(theme_path))
        except (OSError, ValueError, KeyError) as exc:
            print(f"[WARN] Could not load theme {theme_path}: {exc}. Using the built-in default.")
    else:
        print(f"[WARN] Theme file not found: {theme_path}. Using the built-in default.")

    return mode, theme_name


def _mode_index() -> int:
    return 0 if (ctk.get_appearance_mode() or "Dark").lower() == "light" else 1


def _theme_value(widget: str, key: str, fallback: str) -> str:
    theme = getattr(ctk.ThemeManager, "theme", {}) or {}
    value = theme.get(widget, {}).get(key, fallback)
    if isinstance(value, (list, tuple)):
        idx = _mode_index()
        if len(value) > idx:
            return value[idx]
        return value[0] if value else fallback
    return value


def semantic_colors() -> Dict[str, str]:
    mode = (ctk.get_appearance_mode() or "Dark").lower()
    primary = _theme_value("CTkButton", "fg_color", "#1f538d")
    primary_hover = _theme_value("CTkButton", "hover_color", "#14375e")
    muted_text = _theme_value("CTkEntry", "placeholder_text_color", "gray62")
    label_text = _theme_value("CTkLabel", "text_color", "gray84")
    input_surface = _theme_value("CTkComboBox", "fg_color", _theme_value("CTkEntry", "fg_color", "gray20"))
    input_button = _theme_value("CTkComboBox", "button_color", primary)
    input_button_hover = _theme_value("CTkComboBox", "button_hover_color", primary_hover)
    input_text = _theme_value("CTkComboBox", "text_color", label_text)
    dropdown_surface = _theme_value("DropdownMenu", "fg_color", input_surface)
    dropdown_text = _theme_value("DropdownMenu", "text_color", label_text)
    return {
        "primary": primary,
        "primary_hover": primary_hover,
        "surface": _theme_value("CTkFrame", "fg_color", "gray17"),
        "ghost_hover": _theme_value("DropdownMenu", "hover_color", "gray28"),
        "border": _theme_value("CTkFrame", "border_color", "gray28"),
        "muted_text": muted_text,
        "body_text": label_text,
        "row_text": label_text,
        "on_primary": _theme_value("CTkButton", "text_color", "#DCE4EE"),
        "input_surface": input_surface,
        "input_button": input_button,
        "input_button_hover": input_button_hover,
        "input_text": input_text,
        "dropdown_surface": dropdown_surface,
        "dropdown_text": dropdown_text,
        "surface_subtle": _theme_value("CTkFrame", "top_fg_color", "gray21"),
        # Align list accents with Drag Schedule visual language.
        "chip_bg": "gray30",
        "chip_text": "white",
        "date_start_text": "#FFB347",
        "date_due_text": "#FF5A8A",
        # The clock label on a Plan box. It was a fixed peach, which is
        # the dark theme's colour in both themes: on the light one it is
        # pale text on a pale box and the hour is barely readable. The
        # label is the only thing that says which half hour a box is, so
        # it follows the body text and is legible in either mode.
        "time_text": label_text,
        "success_tint": "#E8F5EE" if mode == "light" else "#1F2B24",
        "critical_tint": "#FDECEC" if mode == "light" else "#3A2328",
        "danger": "#B91C1C",
        "danger_hover": "#991B1B",
        "on_danger": "#FEE2E2",
        "warning": "#B45309" if mode == "light" else "#FBBF24",
        "selected_tint": "#E6EEF8" if mode == "light" else "#223247",
        "success_strong": "#166534" if mode == "light" else "#14532D",
        "on_strong": "#ECFDF5" if mode == "light" else "#DCFCE7",
        # PD-M9 -- the two marks in the Plan items pane: a green check for an
        # item the day already holds a block for, a red question mark for one
        # it does not.
        #
        # Their own tokens rather than `success_strong`/`danger`: they were
        # drawn on a priority *fill* until PBG-M3 (2026-11-12) and keep their
        # own values now that the row is `surface_subtle`, because that surface
        # is darker than the pale light-theme tint they were chosen against.
        # The dark pair is the lighter one for the same reason in reverse.
        # Measured by
        # ``tests/test_time_block_colors.py::test_pdm9_the_two_marks_are_legible_on_the_row_surface``.
        "scheduled_mark": "#166534" if mode == "light" else "#4ADE80",
        # #B91C1C measured 4.15:1 on that surface, under the 4.5:1 a glyph
        # needs; this is 5.33:1.
        "unscheduled_mark": "#991B1B" if mode == "light" else "#FCA5A5",
        # CIP-M3.6 -- the stripe on a Google Calendar commitment in a Plan box.
        # Its own hue: not the primary, not a status colour, and not a
        # priority fill, because a meeting carries no priority and a colour
        # the eye reads as information must carry some.
        "commitment": "#6D28D9" if mode == "light" else "#C4B5FD",
    }


def apply_segment_accent(frame: ctk.CTkFrame, segment_color: str | None):
    """Apply a narrow accent stripe in the segment's own colour.

    Purpose: SCV-M6.3 -- ``row_fill`` claimed to be the last gate before
             ``fg_color`` in the five row builders, and it is not: every one of
             them calls this on the next line with the same raw value. A
             colour Tk cannot parse raised here instead, taking down the same
             refresh, so dropping the fill bought none of the safety it was
             for.
    Spec:    docs/unused-docs/implementation_plan_2026-11-11_segment_colour_validation.md#scv-m4
    Tests:   tests/test_segment_colour_validation.py::test_scvm63_the_accent_stripe_refuses_an_unreadable_colour

    No stripe rather than a substituted colour: the stripe says "this row
    belongs to that segment", and drawing it in a colour the segment does not
    have would say something false. ``normalize_hex_color`` logs nothing here
    because ``priority_levels`` already warns once per bad value on the same
    screens.
    """
    readable = normalize_hex_color(segment_color)
    if not readable:
        return
    accent = ctk.CTkFrame(frame, width=5, fg_color=readable, corner_radius=0)
    accent.place(x=0, y=0, relheight=1)


def button_style(kind: str = "primary") -> Dict[str, object]:
    """Shared semantic button styles used across screens."""
    palette = semantic_colors()
    if kind == "ghost":
        return {
            "fg_color": "transparent",
            "hover_color": palette["ghost_hover"],
            "border_width": 0,
            "text_color": palette["body_text"],
        }
    if kind == "secondary":
        return {
            "fg_color": "transparent",
            "hover_color": palette["ghost_hover"],
            "border_width": 1,
            "border_color": palette["border"],
            "text_color": palette["body_text"],
        }
    if kind == "danger":
        return {
            "fg_color": palette["danger"],
            "hover_color": palette["danger_hover"],
            "text_color": palette["on_danger"],
            "border_width": 0,
        }
    return {
        "fg_color": palette["primary"],
        "hover_color": palette["primary_hover"],
        "text_color": palette["on_primary"],
        "border_width": 0,
    }


def list_row_font() -> ctk.CTkFont:
    """Standard larger font for item-list rows."""
    return ctk.CTkFont(size=LIST_ROW_FONT_SIZE)


def list_row_font_bold() -> ctk.CTkFont:
    """The row font in bold, for a row's own heading line.

    Same size as ``list_row_font``, so a cell drawn in it is budgeted by the
    same ``row_char_px()`` the resizer cuts every other cell with. A size of
    its own would ignore the user's list font setting while the cut tracked
    it (SPC-S1).
    """
    return ctk.CTkFont(size=LIST_ROW_FONT_SIZE, weight="bold")


def combo_box_style() -> Dict[str, object]:
    """Theme-aware combobox styling for filters and settings controls."""
    palette = semantic_colors()
    return {
        "fg_color": palette["input_surface"],
        "text_color": palette["input_text"],
        "button_color": palette["input_button"],
        "button_hover_color": palette["input_button_hover"],
        "dropdown_fg_color": palette["dropdown_surface"],
        "dropdown_text_color": palette["dropdown_text"],
    }


def status_text_color(kind: str) -> str:
    """Return semantic text colors for status messages.

    Accepts semantic names and legacy color words to ease incremental cleanup.
    """
    palette = semantic_colors()
    normalized = (kind or "").strip().lower()
    mapping = {
        "success": palette["success_strong"],
        "green": palette["success_strong"],
        "error": palette["danger"],
        "danger": palette["danger"],
        "red": palette["danger"],
        "warning": palette["warning"],
        "orange": palette["warning"],
        "yellow": palette["warning"],
        "info": palette["primary"],
        "blue": palette["primary"],
        "muted": palette["muted_text"],
        "gray": palette["muted_text"],
        "body": palette["body_text"],
        "default": palette["body_text"],
        "white": palette["body_text"],
    }
    return mapping.get(normalized, kind or palette["body_text"])


def schedule_colors() -> Dict[str, object]:
    """Shared Drag Schedule palette values."""
    return {
        "date_overdue": "#FCA5A5",
        "date_today": "#86EFAC",
        "date_future": "#FDE68A",
        "future_near_term": "#F4D35E",
        "future_long_term": "#E9C6CF",
        "future_next_month": "#EFE6A7",
        "future_next_quarter": "#E9CAA0",
        "low_load": "#6BCB77",
        "load_gradient": ["#FFD8A8", "#FFB347", "#F5A6BE", "#EF7292", "#D94B66"],
        "load_fallback": "#DFF8D8",
    }


# PBG-M5 -- ``priority_band_colors``, ``priority_stripe_colors`` and
# ``priority_fill_colors`` were here: three tables keyed by the five bands of
# ``priority_score``. The Plan screen was their only reader, and since
# 2026-11-12 it draws the priority *level* badge the list screens draw. The
# level table below is what remains, and is now the only priority colour.


def priority_level_fill_colors() -> Dict[str, str]:
    """PLC-M2 — the default colour each of the three priority *levels* draws.

    Purpose: the one place the shipped level colours are written down.
    Spec:    docs/unused-docs/implementation_plan_2026-11-08_priority_level_colours.md#plc-m2
    Tests:   tests/test_priority_level_colors.py::test_plcm22_settings_defaults_match_the_theme_table

    A *level* is a rule on importance and urgency, not a band on
    ``priority_score`` — see ``priority_levels`` for why the two are kept
    apart. These are only the defaults: the user sets their own in
    Settings → Priority Colours, and ``priority_levels.level_color`` prefers
    theirs. The empty string is "no fill": since PCC-M1 (2026-11-11) that
    means an uncoloured Priority cell, which is what an item with no high or
    critical factor has.

    **One value per level, not one per theme**, unlike every other table in
    this module. A colour the user picks in a colour chooser cannot have a
    light and a dark variant, and a setting that silently did something
    different in the two appearance modes would be worse than one that does
    the same thing in both. The consequence — a pale fill needs dark text, in
    either mode — is handled where the fill is applied:
    ``priority_levels.fill_for_level`` derives the Priority cell's text colour
    from the fill with ``pick_text_color`` rather than leaving the theme's
    ``row_text`` on it. (It was ``row_fill`` and the whole row until PCC-M1,
    2026-11-11, moved these three colours to the cell.) Both defaults
    below are held to 4.5:1 against that picked text in both modes by
    ``tests/test_priority_level_colors.py::test_plcm46_default_level_colours_are_legible_in_both_themes``.

    Green for Any Critical is the user's choice, asked for directly and
    confirmed before this was built. It is not the conventional red, and it is
    deliberately not ``critical_tint``, the pale red these rows used to take.
    """
    from .priority_levels import (
        LEVEL_ANY_CRITICAL,
        LEVEL_ANY_HIGH,
        LEVEL_NO_HIGH_OR_CRITICAL,
    )

    return {
        LEVEL_ANY_CRITICAL: "#DCFCE7",
        LEVEL_ANY_HIGH: "#FEF3C7",
        LEVEL_NO_HIGH_OR_CRITICAL: "",
    }


class DateBandColors(NamedTuple):
    """``text_color`` is ``None`` for a theme fill, which pairs itself with
    the theme's own label colour; a picked fill carries a derived one.
    """

    fill: str
    text_color: Optional[str]


#: One warning per bad value, not one per date group in the list.
_warned_date_band_colors: set = set()


def date_band_colors(settings) -> DateBandColors:
    """DBC-M2 -- the fill and label colour for a Day/Date band.

    Purpose: the band takes ``settings.list_date_band_color`` when that is a
             colour, and the theme's ``surface_subtle`` when it is blank or
             unusable -- unusable never reaches Tk, which raises on a colour
             it cannot parse and would take down the whole refresh.
    Spec:    docs/unused-docs/implementation_plan_2026-11-15_date_band_colour.md#dbc-m2
    Tests:   tests/test_date_band_colour.py
    """
    theme_fill = semantic_colors()["surface_subtle"]
    raw = getattr(settings, "list_date_band_color", "")

    if isinstance(raw, str) and not raw.strip():
        return DateBandColors(theme_fill, None)

    normalized = normalize_hex_color(raw)
    if normalized is None:
        key = repr(raw)
        if key not in _warned_date_band_colors:
            _warned_date_band_colors.add(key)
            logger.warning(
                "Ignoring unusable Day/Date band colour %r; using the theme's "
                "own band colour. Set it again in Settings > Appearance.",
                raw,
            )
        return DateBandColors(theme_fill, None)

    return DateBandColors(normalized, pick_text_color(normalized))


def block_type_colors() -> Dict[str, str]:
    """TB-M10/TB-M12 — the accent for a block that has no priority behind it.

    Buffer and break blocks carry no item, so they are not priority-coloured.
    A neutral accent says "this is padding" rather than implying an importance
    the block does not have.

    PD-M4: one neutral for all three. A break had the theme's cyan, which is
    the brightest thing on a planned day and read as a kind of work rather
    than a gap in it. The three are told apart by their words -- "Break",
    "Buffer", "Lunch" -- which is what they were already doing for buffer and
    lunch, who have shared this value from the start.
    Tests: tests/test_time_block_colors.py::test_pdm41_padding_and_lunch_share_one_colour
    """
    mode = (ctk.get_appearance_mode() or "Dark").lower()
    padding = "#4B5563" if mode == "light" else "#9CA3AF"
    return {"buffer": padding, "break": padding, "lunch": padding}


def depth_bar_colors() -> Dict[str, str]:
    """TB-M12 — the filled and empty states of the three-bar depth stack."""
    palette = semantic_colors()
    return {"filled": palette["body_text"], "empty": palette["border"]}


def vps_level_colors() -> Dict[str, str]:
    """Shared planning-hierarchy legend colors."""
    return {
        "TL Vision": "#7C3AED",
        "Annual Vision": "#2563EB",
        "Annual Plan": "#0D9488",
        "Annual Initiative": "#F59E0B",
        "Quarter": "#EA580C",
        "Month": "#059669",
        "Week": "#0284C7",
    }


class OverlayTransparency(NamedTuple):
    """How to make a borderless window see-through on this platform."""
    attribute: str      # the ``wm attributes`` flag
    value: object       # its value
    background: str     # the window and canvas background that shows through


def overlay_transparency(platform: str = sys.platform) -> Optional[OverlayTransparency]:
    """See-through window settings for the confetti overlay, or ``None``.

    macOS draws ``systemTransparent`` as clear in a ``-transparent`` window;
    Windows makes one key colour clear with ``-transparentcolor`` (a colour
    none of ``celebration_colors`` uses). Plain Tk on Linux has neither.
    """
    if platform == "darwin":
        return OverlayTransparency("-transparent", True, "systemTransparent")
    if platform.startswith("win"):
        return OverlayTransparency("-transparentcolor", "#010203", "#010203")
    return None


def celebration_colors() -> Tuple[str, ...]:
    """Shared celebratory accent colors."""
    return ("#00C800", "#FFD54F", "#3B82F6", "#EF4444", "#A855F7", "#F97316")
