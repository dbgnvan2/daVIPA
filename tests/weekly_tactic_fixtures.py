"""Shared fixtures for the Weekly Tactic scheduling tests.

Purpose: build a real VSP lineage, because a Weekly Tactic is only meaningful
         with an Annual Plan Element behind it (WT-M1.C.4).
Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1c4

Not named ``test_*`` on purpose — it holds helpers, not tests.
"""

from typing import Optional

from src.getmoredone.models import ActionItem
from src.getmoredone.vps_manager import VPSManager


def make_vps(tmp_path, name: str = "weekly_tactic.db") -> VPSManager:
    """A VPSManager on a fresh temporary database."""
    return VPSManager(str(tmp_path / name))


def seed_ape(
    vps: VPSManager,
    year: int = 2026,
    subsegment: str = "Living Systems",
    key_field: str = "Blog",
) -> str:
    """Create a full vision -> annual lineage and return the APE id.

    Goes through the real creators rather than raw INSERTs, so the tests
    exercise the same rows the app builds.
    """
    segment_name = vps.get_all_segments(active_only=False)[0]["name"]
    vps.create_vision_subsegment(segment_name, subsegment)
    vision_element_id = vps.create_or_get_vision_element(
        segment_name, subsegment, key_field
    )
    created = vps.create_annual_records_from_vision_element(year, vision_element_id)
    return created["annual_plan_element_id"]


def seed_second_ape(
    vps: VPSManager,
    year: int = 2026,
    subsegment: str = "Other Systems",
    key_field: str = "Podcast",
) -> str:
    """A second, independent lineage — for tests that need two APEs."""
    return seed_ape(vps, year=year, subsegment=subsegment, key_field=key_field)


def make_week_item(
    vps: VPSManager,
    ape_id: str,
    start: str = "2026-02-23",
    due: str = "2026-03-01",
    title: str = "Week",
) -> ActionItem:
    """A Weekly Tactic (``item_type='week'``) on the given APE."""
    item = ActionItem(
        who="VSP",
        title=title,
        start_date=start,
        due_date=due,
        item_type="week",
        annual_plan_element_id=ape_id,
    )
    vps.db_manager.create_action_item(item, apply_defaults=False)
    return item


def make_week_action(
    vps: VPSManager,
    start: str,
    end: str,
    title: str = "Week Action",
) -> str:
    """A real ``week_actions`` row, on a real planning lineage.

    Through the creators rather than an INSERT, like the rest of this file, so
    the row carries what the app's own would and the foreign keys hold. The
    chain a week action needs is tl vision -> annual vision -> annual plan ->
    quarter initiative -> month tactic; passing ``annual_plan_id`` lets the
    quarter creator make the annual initiative itself.

    ``auto_create_weeks`` is off: a test that asks for one week action should
    get one, not a month's worth.
    """
    from datetime import date

    when = date.fromisoformat(start)
    segment_id = vps.get_all_segments(active_only=False)[0]["id"]

    tl_vision_id = vps.create_tl_vision(
        segment_description_id=segment_id,
        start_year=when.year,
        end_year=when.year + 5,
        title="TL",
        vision_statement="TL",
    )
    annual_vision_id = vps.create_annual_vision(
        tl_vision_id=tl_vision_id,
        segment_description_id=segment_id,
        year=when.year,
        title="AV",
        vision_statement="AV",
    )
    annual_plan_id = vps.create_annual_plan(
        annual_vision_id=annual_vision_id,
        segment_description_id=segment_id,
        year=when.year,
        theme="Theme",
    )
    initiative_id = vps.create_quarter_initiative(
        annual_plan_id=annual_plan_id,
        segment_description_id=segment_id,
        quarter=(when.month - 1) // 3 + 1,
        year=when.year,
        title="QI",
    )
    tactic_id = vps.create_month_tactic(
        quarter_initiative_id=initiative_id,
        segment_description_id=segment_id,
        month=when.month,
        year=when.year,
        priority_focus="Focus",
        auto_create_weeks=False,
    )
    return vps.create_week_action(
        month_tactic_id=tactic_id,
        segment_description_id=segment_id,
        week_start_date=start,
        week_end_date=end,
        title=title,
    )


def make_linked_week_item(
    vps: VPSManager,
    ape_id: str,
    start: str = "2026-01-19",
    due: str = "2026-01-25",
    title: str = "Linked Week",
    week_action_id: Optional[str] = None,
) -> ActionItem:
    """A Weekly Tactic that carries a ``week_action_id``.

    WAS-M4.1 — the shape no test had before 2026-12-07, which is how four
    defects lived in ``reschedule_item``'s week-action branch: every existing
    week-item fixture leaves ``week_action_id`` unset, so every existing test
    took the other branch.

    Pass ``week_action_id`` to hang a second item off one week action. Note
    that the two items must be on *different* APEs — the unique index is
    ``(annual_plan_element_id, start_date)`` for week rows, so one APE cannot
    hold two week items in the same week.
    """
    if week_action_id is None:
        week_action_id = make_week_action(vps, start, due)

    item = ActionItem(
        who="VSP",
        title=title,
        start_date=start,
        due_date=due,
        item_type="week",
        annual_plan_element_id=ape_id,
        week_action_id=week_action_id,
    )
    vps.db_manager.create_action_item(item, apply_defaults=False)
    return item


def make_daily_item(
    vps: VPSManager,
    title: str = "Task",
    start: str = "2026-02-25",
    due: str = "2026-02-25",
    weekly_tactic_id: Optional[str] = None,
    parent_id: Optional[str] = None,
    refile: bool = True,
) -> ActionItem:
    """An ordinary Action Item.

    ``refile=False`` writes the tactic link exactly as given, without the
    create-time re-file. The dedupe and repair tests need it: they seed the
    dirty state those routines exist to clean up, and the app can no longer
    produce that state through its own paths.
    """
    item = ActionItem(
        who="Self",
        title=title,
        start_date=start,
        due_date=due,
        weekly_tactic_id=weekly_tactic_id,
        parent_id=parent_id,
    )
    vps.db_manager.create_action_item(item, apply_defaults=False, refile=refile)
    return item
