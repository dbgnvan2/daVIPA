"""Today's completion badge and confetti (Settings > Appearance).

Purpose: the confetti never showed -- ``overlay.lift()`` on a Canvas is
         ``tag_raise`` and raised TclError -- and its count lived on the Today
         screen, which is rebuilt on every visit (fixed 2026-12-19). The count
         is now ticks since launch, kept on the app, so reopening an item does
         not take one off; and a run lasts ``CONFETTI_SECONDS`` (3). The badge
         is checked here too, as the other half of what the user reported.
Tests:   this file

Builds the real Today screen on a withdrawn root, as
``tests/test_today_pin_drag.py`` does; settings go to a file in tmp_path.
"""

from datetime import date
from unittest.mock import MagicMock

import customtkinter as ctk
import pytest
from PIL import Image

import src.getmoredone.screens.today as today_mod
from src.getmoredone.app_settings import AppSettings
from src.getmoredone.db_manager import DatabaseManager
from src.getmoredone.models import ActionItem
from src.getmoredone.screens.today import (
    CONFETTI_FRAME_MS,
    TodayScreen,
    confetti_frames,
)


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(AppSettings, "get_settings_path", classmethod(lambda cls: path))
    monkeypatch.setattr(today_mod, "confirm_weekly_tactic_completion", lambda *a: True)
    try:
        root = ctk.CTk()
    except Exception as exc:
        pytest.skip(f"Tk display unavailable: {exc}")
    root.withdraw()
    db = DatabaseManager(str(tmp_path / "t.db"))
    yield root, db, tmp_path
    db.close()
    root.destroy()


def _item(db, title):
    created = db.create_action_item(
        ActionItem(who="Self", title=title, start_date=date.today().isoformat()))
    return created if isinstance(created, str) else created.id


def _app():
    app = MagicMock()
    app.vps_manager.get_segment_colors_by_id.return_value = {}
    app.vps_manager.get_segment_color_map.return_value = {}
    app.completions_this_run = 0
    return app


def _screen(root, db, app=None):
    screen = TodayScreen(root, db, app or _app())
    screen.pack(fill="both", expand=True)
    screen.update_idletasks()
    return screen


def test_confetti_shows_on_a_completion(env):
    root, db, _ = env
    AppSettings(completion_confetti_threshold=1).save()
    item_id = _item(db, "A")
    screen = _screen(root, db)
    screen.complete_item(item_id)
    assert screen._confetti_overlay is not None, "no confetti on the 1st of every 1"


def test_confetti_counts_completions_across_visits(env):
    """Every 2nd: one completed, Today rebuilt, the next one still celebrates."""
    root, db, _ = env
    AppSettings(completion_confetti_threshold=2).save()
    first, second = _item(db, "A"), _item(db, "B")

    app = _app()
    screen = _screen(root, db, app)
    screen.complete_item(first)
    assert screen._confetti_overlay is None, "confetti on the 1st of every 2"
    screen.destroy()

    screen = _screen(root, db, app)     # what leaving and returning does
    screen.complete_item(second)
    assert screen._confetti_overlay is not None, "the count went back to 0"


def test_reopening_an_item_does_not_take_a_tick_off(env):
    """Every 3rd: tick A, reopen A, tick A again, tick B -- the 3rd tick
    celebrates, though only two items are completed today."""
    root, db, _ = env
    AppSettings(completion_confetti_threshold=3).save()
    first, second = _item(db, "A"), _item(db, "B")
    screen = _screen(root, db)
    screen.complete_item(first)
    db.uncomplete_action_item(first)
    screen.complete_item(first)
    assert screen._confetti_overlay is None, "confetti on the 2nd of every 3"
    screen.complete_item(second)
    assert screen._confetti_overlay is not None, "the reopen took a tick off"


def test_a_confetti_run_lasts_three_seconds(env):
    """The run is 3 seconds of frames, and ends on the last one."""
    root, db, _ = env
    assert abs(confetti_frames() * CONFETTI_FRAME_MS - 3000) < CONFETTI_FRAME_MS

    AppSettings(completion_confetti_threshold=1).save()
    screen = _screen(root, db)
    screen._show_confetti_overlay()
    overlay = screen._confetti_overlay
    screen._animate_confetti(overlay, [], confetti_frames() - 1, 100)
    assert screen._confetti_overlay is overlay, "ended before the 3 seconds"
    screen._animate_confetti(overlay, [], confetti_frames(), 100)
    assert screen._confetti_overlay is None, "still running after the 3 seconds"


def test_no_confetti_when_switched_off(env):
    root, db, _ = env
    AppSettings(completion_confetti_threshold=0).save()
    item_id = _item(db, "A")
    screen = _screen(root, db)
    screen.complete_item(item_id)
    assert screen._confetti_overlay is None


def test_a_completed_row_shows_the_badge_picture(env):
    root, db, tmp_path = env
    badge = tmp_path / "badge.png"
    Image.new("RGBA", (40, 40), (255, 0, 0, 255)).save(badge)
    AppSettings(completion_badge_path=str(badge)).save()
    item_id = _item(db, "A")
    screen = _screen(root, db)
    screen.complete_item(item_id)

    pictures = []

    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkLabel) and child.cget("image"):
                pictures.append(child)
            walk(child)

    walk(screen)
    assert len(pictures) == 1, "the completed row shows no badge picture"


# ------------------------------------- over the screen, not a blank one ----


def test_each_platform_gets_its_own_see_through_settings():
    from src.getmoredone.theme import overlay_transparency
    mac = overlay_transparency("darwin")
    assert (mac.attribute, mac.value, mac.background) == (
        "-transparent", True, "systemTransparent")
    win = overlay_transparency("win32")
    assert win.attribute == "-transparentcolor" and win.value == win.background
    assert overlay_transparency("linux") is None


def test_confetti_falls_in_a_see_through_window_over_today(env, monkeypatch):
    """The run is a borderless, see-through window, so the list stays in view."""
    import tkinter as tk
    from src.getmoredone.theme import OverlayTransparency
    root, db, _ = env
    monkeypatch.setattr(today_mod, "overlay_transparency", lambda: OverlayTransparency(
        "-topmost", True, "#010203"))   # an attribute every platform accepts
    screen = _screen(root, db)
    screen._show_confetti_overlay()

    overlay = screen._confetti_overlay
    assert isinstance(overlay, tk.Toplevel), "drawn on a layer inside the screen"
    assert overlay.overrideredirect(), "the overlay has a title bar"
    assert screen._confetti_canvas.master is overlay
    assert screen._confetti_canvas.cget("bg") == "#010203"
    assert len(screen._confetti_canvas.find_all()) == 60


def test_without_see_through_windows_it_falls_back_to_a_canvas(env, monkeypatch):
    import tkinter as tk
    root, db, _ = env
    monkeypatch.setattr(today_mod, "overlay_transparency", lambda: None)
    screen = _screen(root, db)
    screen._show_confetti_overlay()
    assert isinstance(screen._confetti_overlay, tk.Canvas)
    assert screen._confetti_overlay.master is screen
