"""The planning hub says so when a delete is refused.

Spec: docs/spec_2026-11-08_weekly_tactic_as_parent.md#wtp-m5
"""
import sys
from pathlib import Path
from types import SimpleNamespace

_ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(_ROOT), str(_ROOT / "src")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import pytest  # noqa: E402

pytest.importorskip("customtkinter")

from conftest import withdrawn_root  # noqa: E402
from src.getmoredone.screens.vps_planning import VPSPlanningScreen  # noqa: E402
from tests.weekly_tactic_fixtures import make_vps, seed_ape  # noqa: E402

TABLES = {"annual_vision": "annual_visions", "annual_plan": "annual_plans",
          "annual_initiative": "annual_initiatives",
          "quarter_initiative": "quarter_initiatives",
          "month_tactic": "month_tactics", "week_action": "week_actions",
          "tl_vision": "tl_visions"}


@pytest.fixture
def hub(tmp_path, monkeypatch):
    """The hub over one full chain; every confirmation is answered yes."""
    vps = make_vps(tmp_path)
    root = withdrawn_root()
    vps.assign_ape_to_month(seed_ape(vps), 1, 1)
    conn = vps.db.conn
    month = conn.execute("SELECT * FROM month_tactics").fetchone()
    vps.create_week_action(
        month_tactic_id=month["id"],
        segment_description_id=month["segment_description_id"],
        week_start_date="2026-01-19", week_end_date="2026-01-25", title="W")
    asked = []
    monkeypatch.setattr("tkinter.messagebox.askyesno",
                        lambda *a, **_k: asked.append(a) or True)
    screen = VPSPlanningScreen(root, vps, SimpleNamespace(vps_manager=vps))
    yield SimpleNamespace(
        screen=screen, conn=conn, asked=asked,
        id=lambda t: conn.execute(f"SELECT id FROM {t}").fetchone()["id"],
        count=lambda t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0],
        notice=lambda: screen.notice_label().cget("text"))
    root.destroy()
    vps.close()


@pytest.mark.parametrize("kind", [k for k in TABLES if k != "tl_vision"])
def test_wtpm511_a_refused_delete_is_reported_then_cleared(hub, kind):
    table = TABLES[kind]
    row_id = hub.id(table)
    hub.conn.execute(f"CREATE TRIGGER stop BEFORE DELETE ON {table} "
                     "BEGIN SELECT RAISE(ABORT, 'refused'); END")
    delete = getattr(hub.screen, f"delete_{kind}")

    delete(row_id)
    assert "could not be deleted. Nothing was changed." in hub.notice()
    assert hub.count(table) == 1

    hub.conn.execute("DROP TRIGGER stop")
    delete(row_id)
    assert hub.count(table) == 0
    assert hub.notice() == ""


def test_wtpm512_a_vision_with_children_is_refused_before_asking(hub):
    vision = hub.id("tl_visions")
    hub.screen.delete_tl_vision(vision)
    assert hub.asked == []
    assert "has Annual Visions under it" in hub.notice()
    assert hub.count("tl_visions") == 1

    hub.screen.delete_annual_vision(hub.id("annual_visions"))
    hub.screen.delete_tl_vision(vision)
    assert hub.count("tl_visions") == 0
    assert hub.notice() == ""
