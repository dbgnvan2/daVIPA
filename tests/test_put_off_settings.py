"""POC-M3.5 -- the Put off shading limits are on the Settings screen.

Spec:  docs/spec_2026-12-18_put_off_count.md
Tests: this file

Drives the real ``save_date_increment_settings`` against a stub of its
widgets, the pattern ``tests/test_plan_settings.py`` uses for this screen: the
screen itself needs an app, a sidebar and a mapped window to build. The write
goes through the real ``_write_settings`` to a settings file in ``tmp_path``.
"""

from types import SimpleNamespace

import pytest

from src.getmoredone.app_settings import AppSettings
from src.getmoredone.screens.settings import SettingsScreen


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(AppSettings, "get_settings_path", classmethod(lambda cls: path))
    # The icon cache holds images made for an earlier test's Tk root, which
    # this test's root cannot draw; the app itself only ever has one root.
    from src.getmoredone.utils.icon_loader import IconLoader
    monkeypatch.setattr(IconLoader, "_cache", {})
    return path


def _stub(settings, warning, danger):
    statuses = []
    stub = SimpleNamespace(
        settings=settings,
        app=SimpleNamespace(settings=settings),
        include_saturday_var=SimpleNamespace(get=lambda: True),
        include_sunday_var=SimpleNamespace(get=lambda: True),
        default_columns_expanded_var=SimpleNamespace(get=lambda: False),
        first_day_of_week_var=SimpleNamespace(get=lambda: "Monday"),
        week_rule_labels={},
        first_week_of_year_var=SimpleNamespace(get=lambda: "ISO 8601"),
        drag_schedule_text_color_var=SimpleNamespace(get=lambda: "#FFFFFF"),
        drag_schedule_box_height_var=SimpleNamespace(get=lambda: "86"),
        plan_items_col_width_var=SimpleNamespace(get=lambda: "260"),
        put_off_warning_times_var=SimpleNamespace(get=lambda: warning),
        put_off_danger_times_var=SimpleNamespace(get=lambda: danger),
        put_off_warning_color_var=SimpleNamespace(get=lambda: ""),
        put_off_danger_color_var=SimpleNamespace(get=lambda: ""),
        date_increment_status_label=object(),
    )
    stub._parse_positive_int = (
        lambda value, default: SettingsScreen._parse_positive_int(stub, value, default))
    stub._set_status = lambda label, text, level="success": statuses.append((text, level))
    stub._write_settings = lambda label: SettingsScreen._write_settings(stub, label)
    stub._hand_settings_to_app = lambda: SettingsScreen._hand_settings_to_app(stub)
    return stub, statuses


def test_pocm35_saved_limits_reach_the_settings_file(settings_file):
    settings = AppSettings()
    stub, statuses = _stub(settings, "2", "4")
    SettingsScreen.save_date_increment_settings(stub)

    loaded = AppSettings.load()
    assert (loaded.put_off_warning_times, loaded.put_off_danger_times) == (2, 4)
    assert statuses[-1][1] == "success"


@pytest.mark.parametrize("warning, danger", [
    ("5", "3"),     # red below yellow
    ("4", "4"),     # equal: yellow could never show
    ("0", "5"),     # not above 0
    ("x", "5"),     # not a number
])
def test_pocm35_a_bad_pair_saves_nothing(settings_file, warning, danger):
    settings = AppSettings()
    stub, statuses = _stub(settings, warning, danger)
    SettingsScreen.save_date_increment_settings(stub)

    assert not settings_file.exists(), "a refused pair was written"
    assert (settings.put_off_warning_times, settings.put_off_danger_times) == (3, 5)
    assert statuses[-1][1] == "error"


def test_pocm35_the_fields_show_the_stored_limits(settings_file, tmp_path):
    """The real screen's two entries start at the stored limits, and saving
    from them writes what was typed."""
    ctk = pytest.importorskip("customtkinter")
    from src.getmoredone.db_manager import DatabaseManager

    AppSettings(put_off_warning_times=2, put_off_danger_times=7).save()
    db = DatabaseManager(str(tmp_path / "test.db"))
    try:
        root = ctk.CTk()
    except Exception as exc:
        pytest.skip(f"No GUI display available: {exc}")
    root.withdraw()
    try:
        screen = SettingsScreen(root, db_manager=db, app=SimpleNamespace())
        assert screen.put_off_warning_times_var.get() == "2"
        assert screen.put_off_danger_times_var.get() == "7"

        screen.put_off_warning_times_var.set("4")
        screen.put_off_danger_times_var.set("6")
        screen.save_date_increment_settings()
        loaded = AppSettings.load()
        assert (loaded.put_off_warning_times, loaded.put_off_danger_times) == (4, 6)
    finally:
        root.destroy()
        db.close()


def test_pocm36_pick_reset_and_save_the_colours(settings_file, tmp_path, monkeypatch):
    """Pick Colour sets the colour and swatch, Reset goes back to the theme's,
    and the section's Save writes both colours."""
    ctk = pytest.importorskip("customtkinter")
    import src.getmoredone.screens.settings as settings_mod
    from src.getmoredone.db_manager import DatabaseManager
    from src.getmoredone.theme import status_text_color

    AppSettings(put_off_danger_color="#AA0000").save()
    db = DatabaseManager(str(tmp_path / "test.db"))
    try:
        root = ctk.CTk()
    except Exception as exc:
        pytest.skip(f"No GUI display available: {exc}")
    root.withdraw()
    try:
        screen = SettingsScreen(root, db_manager=db, app=SimpleNamespace())
        assert screen.put_off_danger_color_var.get() == "#AA0000"
        assert screen.put_off_warning_color_var.get() == ""
        assert screen.put_off_warning_swatch.cget("fg_color") == status_text_color("warning")

        monkeypatch.setattr(settings_mod.colorchooser, "askcolor",
                            lambda **kw: ((1, 2, 3), "#ffee00"))
        screen.put_off_warning_pick_btn.invoke()
        assert screen.put_off_warning_color_var.get() == "#FFEE00"
        assert screen.put_off_warning_swatch.cget("fg_color") == "#FFEE00"

        screen.put_off_danger_reset_btn.invoke()
        assert screen.put_off_danger_color_var.get() == ""

        screen.save_date_increment_settings()
        loaded = AppSettings.load()
        assert (loaded.put_off_warning_color, loaded.put_off_danger_color) == ("#FFEE00", "")
    finally:
        root.destroy()
        db.close()
