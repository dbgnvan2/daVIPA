"""
Data models for GetMoreDone application.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, Mapping, Optional
from uuid import uuid4


@dataclass
class Contact:
    """Represents a contact/client."""

    name: str
    contact_type: str = "Contact"  # Client, Contact, or Personal
    email: Optional[str] = None
    phone: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool = True
    id: Optional[int] = None  # None for new contacts, set by DB
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ActionItem:
    """Represents a trackable action item."""

    who: str
    title: str
    description: Optional[str] = None
    next_action: Optional[str] = None
    # RP-2.1: the crisp "done = ..." definition of this task — a checkable
    # artifact, not a time-box. "Draft section 2's opening paragraph", not
    # "work on the report for 25 min". Optional; the reward path requires it.
    # Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#21-action_items--add-deliverable
    # Tests: tests/test_reward_protocol_schema.py::test_rp25_deliverable_round_trips_on_create_and_update
    deliverable: Optional[str] = None
    contact_id: Optional[int] = None  # References contacts.id
    parent_id: Optional[str] = None  # References action_items.id for hierarchical relationships
    # WT-D11: the Weekly Tactic link has its own column so it no longer shares
    # parent_id with ordinary subtask nesting. An item may be both a subtask and
    # week-filed. Spec: docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m1d
    weekly_tactic_id: Optional[str] = None  # References action_items.id of an item_type='week' row
    # WT-M1.A / WT-D3: the week this item was *originally* meant to start.
    # Stamped once on first attach, never moved automatically, manually
    # overridable (WT-INV3).
    weekly_tactic_start_date: Optional[str] = None
    start_date: Optional[str] = None
    due_date: Optional[str] = None
    original_due_date: Optional[str] = None  # First due date value, set once
    is_meeting: bool = False
    meeting_start_time: Optional[str] = None  # ISO datetime for when meeting is scheduled
    importance: Optional[int] = None
    urgency: Optional[int] = None
    size: Optional[int] = None
    value: Optional[int] = None
    priority_score: int = 0
    group: Optional[str] = None
    category: Optional[str] = None
    planned_minutes: Optional[int] = None
    # Depth (how much focus this task needs) and Work Block (the time-box to
    # schedule on the calendar). Both are advisory scheduling hints set on the
    # Priority tab; Depth is one of "Deep" | "Medium" | "Shallow", Work Block is
    # a number of minutes (90 | 60 | 30).
    depth: Optional[str] = None
    work_block: Optional[int] = None
    status: str = "open"
    completed_at: Optional[str] = None
    week_action_id: Optional[str] = None  # References week_actions.id for VSP integration
    annual_plan_element_id: Optional[str] = None  # References annual_plan_elements.id for APE linkage
    item_type: str = "daily"  # daily, week
    segment_description_id: Optional[str] = None  # References segment_descriptions.id for VSP integration
    is_habit: bool = False  # VSP: Indicates if this is a habit item
    percent_complete: int = 0  # VSP: Completion percentage (0-100)
    today_pin_rank: Optional[int] = None  # Today list manual pin: higher = nearer top; None = unpinned
    # POC-M1: how many times the Start Date changed, and the first one held.
    # Owned by DatabaseManager._count_put_off and the migration; a full-object
    # save never writes them, so an old copy of the item cannot reset them.
    put_off_count: int = 0
    first_start_date: Optional[str] = None
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def put_off_days(self) -> int:
        """Calendar days from the first Start Date to the current one.

        Purpose: POC-M2.11 -- days is derived, so it cannot disagree with the
                 dates. Negative when the item now starts before its first date.
        Spec:    docs/spec_2026-12-18_put_off_count.md
        Tests:   tests/test_put_off_count.py::test_pocm211_days_is_derived_from_the_two_dates
        """
        if not self.start_date or not self.first_start_date:
            return 0
        try:
            current = date.fromisoformat(self.start_date[:10])
            first = date.fromisoformat(self.first_start_date[:10])
        except ValueError:
            return 0
        return (current - first).days

    def calculate_priority_score(self) -> int:
        """This item's priority score: the capped product of its four factors.

        Purpose: PRI-M2.5 -- the score is computed in exactly one place, so the
                 stored number, the Item Editor's label and the row-click popup
                 cannot disagree about it or about the cap.
        Spec:    docs/unused-docs/implementation_plan_2026-11-08_priority_defaults_and_cap.md#pri-m2
        Tests:   tests/test_priority_floor_and_cap.py::test_prim22_every_factor_combination_is_capped

        Returns 0 when any factor is 0 or None. That is *unscored*, not
        low-scoring: an item nobody has rated, which the bands draw in their
        own grey rather than in the low colour.
        """
        return priority_score_from_factors(
            self.importance, self.urgency, self.size, self.value
        )

    def update_priority_score(self):
        """Update the priority_score field based on current factors."""
        self.priority_score = self.calculate_priority_score()

    def validate_and_adjust_dates(self):
        """
        Validate and adjust dates according to business rules:
        1. Due date must be >= start date
        2. If due date is blank or < start date, set it to start date
        3. Set original_due_date if this is the first time due_date has a value
        """
        # If we have a start date and due date
        if self.start_date and self.due_date:
            # Ensure due date is not before start date
            if self.due_date < self.start_date:
                self.due_date = self.start_date

        # If we have a start date but no due date, set due to start
        elif self.start_date and not self.due_date:
            self.due_date = self.start_date

        # Set original_due_date if it's None and we have a due_date
        if self.original_due_date is None and self.due_date:
            self.original_due_date = self.due_date


@dataclass
class ItemLink:
    """Represents a link/attachment on an action item."""

    item_id: str
    url: str
    label: Optional[str] = None
    link_type: str = "url"  # "url", "file", "obsidian_note"
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ContactLink:
    """Represents a link/attachment on a contact."""

    contact_id: int
    url: str
    label: Optional[str] = None
    link_type: str = "url"  # "url", "file", "obsidian_note"
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ProjectBoard:
    """Represents a project board card linked to an Annual Plan Element."""

    title: str
    annual_plan_element_id: Optional[str] = None
    # WT-M1.B: informational only. Never validated, never auto-derived from the
    # items on the board (WT-D9) — a project may span any timeframe.
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    importance: Optional[int] = None
    next_step: Optional[str] = None
    notes: Optional[str] = None
    display_order: Optional[int] = None
    status: str = "active"
    completed_at: Optional[str] = None
    # RP-2.3: cumulative completed deliverables on this board. Advanced on every
    # "Done", whether or not the savor prompt was shown — the prompt is
    # phase-gated, the counter is not. The phase is derived from this by
    # reward_protocol.phase_for rather than stored alongside it.
    # Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#23-project_boards--add-the-phase-counter
    # Tests: tests/test_reward_protocol_schema.py::test_rp23a_savor_count_round_trips_through_get_project_board
    savor_count: int = 0
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ProjectBoardLink:
    """Represents a link/attachment on a project board (a "Project Note").

    Purpose: Models an Obsidian note linked to a project board, with a
             per-link Status so the same Obsidian doc linked to two projects
             can have independent statuses.
    Spec:    docs/unused-docs/implementation_plan_2026-06-06_project_notes.md#M1.A.1
    Tests:   tests/test_project_notes.py::test_project_board_link_has_status_field
    """

    project_board_id: str
    url: str
    label: Optional[str] = None
    link_type: str = "url"
    status: str = "open"  # M1.A.1 — Open/Completed lifecycle (mirrors action items)
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class Defaults:
    """Represents default values for action item fields."""

    scope_type: str  # "system", "who", or "contact"
    scope_key: Optional[str] = None  # None for system, who value for who-scope
    contact_id: Optional[int] = None  # References contacts.id for contact-scope defaults
    who: Optional[str] = None
    importance: Optional[int] = None
    urgency: Optional[int] = None
    size: Optional[int] = None
    value: Optional[int] = None
    group: Optional[str] = None
    category: Optional[str] = None
    planned_minutes: Optional[int] = None
    start_offset_days: Optional[int] = None
    due_offset_days: Optional[int] = None
    near_term_offset_days: Optional[int] = None
    long_term_offset_days: Optional[int] = None
    next_month_offset_days: Optional[int] = None
    next_quarter_offset_days: Optional[int] = None


@dataclass
class RescheduleHistory:
    """Represents a reschedule event for an action item."""

    item_id: str
    from_start: Optional[str] = None
    from_due: Optional[str] = None
    to_start: Optional[str] = None
    to_due: Optional[str] = None
    reason: Optional[str] = None
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class TimeBlock:
    """Represents a planned time block.

    Purpose: one slot in a planned day -- an action item, or the buffer/break
             padding between them.
    Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_blocks.md#tb-m1
    Tests:   tests/test_time_block_schema.py::test_tbm12_block_type_and_position_round_trip

    ``start_time``/``end_time`` are *derived* values, not user input. The truth
    is ``slot_index``: which half-hour box of the day the block sits in,
    counted from Day Start, so moving Day Start re-times every day without
    writing a single row. The clock times come from
    ``time_block_layout.times_for_slot`` and are stored so a day reads back
    without recomputing it.

    ``end_time`` is the start plus the block's **own** length, not the end of
    the last box it occupies: a 45-minute block fills two boxes and ends at
    09:45, leaving 15 minutes of the second box spare.
    """

    block_date: str  # YYYY-MM-DD
    start_time: str  # HH:MM
    end_time: str  # HH:MM
    planned_minutes: int
    item_id: Optional[str] = None
    label: Optional[str] = None
    # 'item' | 'buffer' | 'break'. See BlockType below.
    block_type: str = "item"
    # Which half-hour box of the day this block sits in, counted from Day
    # Start. ``None`` means the block has never been placed on the grid.
    slot_index: Optional[int] = None
    # Order *within one box*. Lower comes first. A box can hold more than one
    # task, and this is what puts them in a settled order.
    position: int = 0
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    # CE-M1.2 -- the Google Calendar event this block owns, or None for a
    # block that has never been exported. Last field on purpose: a caller
    # constructing a TimeBlock positionally must not have its id shifted.
    #
    # Written by ``create_time_block`` and by
    # ``set_block_calendar_event_id``, and by nothing else:
    # ``update_time_block`` leaves the column alone so an edit made from a
    # block the screen loaded before an export cannot erase the id.
    # Spec:  docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m12
    # Tests: tests/test_time_block_crud.py::test_cem12_calendar_event_id_round_trips
    calendar_event_id: Optional[str] = None

    # CE-M1.2 -- the calendar ``calendar_event_id`` lives on. None means the
    # default calendar, which is the only one the first version of the export
    # could write to. Same writers as the field above.
    # Spec:  docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m12
    # Tests: tests/test_time_block_crud.py::test_cem12b_the_event_calendar_round_trips
    calendar_event_calendar_id: Optional[str] = None


@dataclass
class WorkLog:
    """Represents actual work performed on an action item.

    The five reward-protocol fields are an audit trail, not a control surface:
    they record what the protocol actually did for this session so the history
    can be read back later. Nothing reads them to decide anything.

    Spec:  docs/spec_2026-08-23_dopamine_reward_protocol.md#22-work_logs--add-reward-protocol-audit-columns
    Tests: tests/test_reward_protocol_schema.py::test_rp24_work_log_reward_fields_round_trip
    """

    item_id: str
    started_at: str  # ISO datetime
    minutes: int
    ended_at: Optional[str] = None  # ISO datetime
    note: Optional[str] = None
    # The deliverable as it stood at session start. Snapshotted rather than
    # joined to action_items.deliverable, so editing the action afterwards
    # cannot rewrite what this session was actually for.
    deliverable_snapshot: Optional[str] = None
    # 1 only when the user pressed "Done". A session ended with Stop then
    # Finished is a real session, but it is not a completed deliverable.
    deliverable_completed: bool = False
    # 1 only when the savor step was actually shown, which in Phase 2 is most
    # of the time it was not.
    savor_delivered: bool = False
    celebration_type: Optional[str] = None  # None | 'confetti' | 'balloon' | 'tada'
    phase: Optional[str] = None  # None | 'wiring' | 'maintaining'
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


# Priority factor constants
class PriorityFactors:
    """Constants for priority factor values."""

    IMPORTANCE = {
        "Critical": 20,
        "High": 10,
        "Medium": 5,
        "Low": 1
    }

    URGENCY = {
        "Critical": 20,
        "High": 10,
        "Medium": 5,
        "Low": 1
    }

    SIZE = {
        "XL": 16,
        "L": 8,
        "M": 4,
        "S": 2
    }

    VALUE = {
        "XL": 16,
        "L": 8,
        "M": 4,
        "S": 2
    }

    # The score is the product of all four factors, so the raw product runs
    # 4 .. 102400 -- "P:102400", eight characters, in a list column sized for
    # four digits. The product is capped here so no arithmetic can overflow
    # that column.
    #
    # The cap costs ordering at the top of the scale, which was weighed and
    # accepted when this was built (D1): 33 of the 256 factor combinations are
    # above it, and they collapse onto one flat tier -- 12800, 25600, 51200 and
    # 102400 all read 9999 -- so items up there are no longer ranked against
    # each other and fall through to their list's secondary key. The highest
    # product *below* the cap is 6400, so there is nothing in between.
    MAX_SCORE = 9999

    @staticmethod
    def lowest(scale: Mapping[str, int]) -> int:
        """The lowest value on one factor's scale.

        Read from the scale rather than written out as 1 or 2, so renumbering
        ``PriorityFactors`` moves the floor with it -- the same reasoning
        ``priority_levels`` carries for the level thresholds.
        """
        return min(scale.values())

    @staticmethod
    def floor() -> Dict[str, int]:
        """The lowest value on each of the four factor scales, by field name."""
        return {
            "importance": PriorityFactors.lowest(PriorityFactors.IMPORTANCE),
            "urgency": PriorityFactors.lowest(PriorityFactors.URGENCY),
            "size": PriorityFactors.lowest(PriorityFactors.SIZE),
            "value": PriorityFactors.lowest(PriorityFactors.VALUE),
        }


def priority_score_from_factors(
    importance: Optional[int],
    urgency: Optional[int],
    size: Optional[int],
    value: Optional[int],
) -> int:
    """The one function that turns four priority factors into a score.

    Purpose: PRI-M2 -- the product, capped at ``PriorityFactors.MAX_SCORE``.
             Three copies of this arithmetic existed (the model, the Item
             Editor's live label, the row-click popup's label); a cap added to
             one of them and not its siblings is P5 by construction.
    Spec:    docs/unused-docs/implementation_plan_2026-11-08_priority_defaults_and_cap.md#pri-m2
    Tests:   tests/test_priority_floor_and_cap.py::test_prim22_every_factor_combination_is_capped

    A missing or zero factor returns 0 -- unscored, which is a different
    statement from "scored low" and is deliberately not floored here. The floor
    is a *create-time* rule and lives in ``apply_priority_floor``.
    """
    factors = [importance or 0, urgency or 0, size or 0, value or 0]

    if any(f == 0 for f in factors):
        return 0

    score = 1
    for f in factors:
        score *= f
    return min(score, PriorityFactors.MAX_SCORE)


def priority_score_label(
    importance: Optional[int],
    urgency: Optional[int],
    size: Optional[int],
    value: Optional[int],
) -> str:
    """The score line both priority editors show: ``"n (i x u x s x v)"``.

    Purpose: PRI-M2.6 -- at the cap the breakdown no longer multiplies out to
             the number beside it, so the label has to say it is capped. Both
             editors read this one function rather than formatting their own,
             for the same reason the scoring is one function.
    Spec:    docs/unused-docs/implementation_plan_2026-11-08_priority_defaults_and_cap.md#pri-m2
    Tests:   tests/test_priority_floor_form.py::test_prim26_a_capped_label_says_it_is_capped
    """
    numbers = [importance or 0, urgency or 0, size or 0, value or 0]
    breakdown = "\u00d7".join(str(n) for n in numbers)
    score = priority_score_from_factors(*numbers)

    raw = 1
    for n in numbers:
        raw *= n
    if raw > PriorityFactors.MAX_SCORE:
        return f"{score} (capped \u2014 {breakdown})"
    return f"{score} ({breakdown})"


def apply_priority_floor(item: ActionItem) -> None:
    """Give an item the lowest value on every factor it does not have.

    Purpose: PRI-M1 -- a new Action Item starts at the bottom of the priority
             order rather than outside it. Before this, an item created with no
             Defaults configured was stored unscored: ``priority_score`` 0,
             which sorts below every scored item in every list and draws in the
             unscored grey rather than the low band.
    Spec:    docs/unused-docs/implementation_plan_2026-11-08_priority_defaults_and_cap.md#pri-m1
    Tests:   tests/test_priority_floor_and_cap.py::test_prim12_a_new_item_is_never_unscored

    Create-time only (D3). Nothing calls this on update, so a row that is
    unscored today stays unscored until someone sets its factors by hand --
    back-filling on save would write values the user never chose onto rows they
    only opened to rename (P6).

    A factor already set, by the caller or by the Defaults, is never lowered.
    """
    for field_name, lowest in PriorityFactors.floor().items():
        if getattr(item, field_name) is None:
            setattr(item, field_name, lowest)


class BlockType:
    """The kinds of time block a planned day can hold.

    Purpose: name the three kinds in one place so the screen, the layout
             function and the database agree on the strings.
    Spec:    docs/unused-docs/implementation_plan_2026-11-05_time_blocks.md#tb-m1
    Tests:   tests/test_time_block_schema.py::test_tbm12_block_type_and_position_round_trip

    ITEM blocks carry an ``item_id`` and are coloured by that item's priority.
    BUFFER and BREAK blocks carry none and are not priority-coloured -- they are
    padding, and colouring them by a priority they do not have would be a lie
    the eye reads as information.
    """

    ITEM = "item"
    BUFFER = "buffer"
    BREAK = "break"
    #: PF-M8 -- a lunch the user moved on this date. Absent, lunch is the hour
    #: Day Settings names; present, this block *is* the day's lunch and Day
    #: Settings' lunch does not apply to that date.
    LUNCH = "lunch"

    ALL = (ITEM, BUFFER, BREAK, LUNCH)

    @staticmethod
    def normalize(value: Optional[str]) -> str:
        """Coerce a stored value to a known type, defaulting to ITEM.

        A row hand-edited or written by an older build must not make the
        planner raise; an unrecognised type is treated as an item block.
        """
        candidate = (value or "").strip().lower()
        return candidate if candidate in BlockType.ALL else BlockType.ITEM


# Depth / Work Block option constants
class SchedulingOptions:
    """Valid options for the Depth and Work Block fields."""

    DEPTH = ["Deep", "Medium", "Shallow"]
    WORK_BLOCK_MINUTES = [90, 60, 30]

    @staticmethod
    def format_work_block(minutes: Optional[int]) -> str:
        """Format a Work Block in minutes for display, e.g. ``90 min``."""
        return f"{minutes} min" if minutes is not None else ""

    @staticmethod
    def parse_work_block(text: str) -> Optional[int]:
        """Parse a Work Block combo value back to minutes, or None.

        Tolerates the ``min``/``minutes`` suffix the combo shows (and any stray
        whitespace), so a value typed by hand is read the same as one picked
        from the list.
        """
        cleaned = (text or "").strip().lower().replace("min", "").strip()
        if not cleaned:
            return None
        try:
            return int(cleaned)
        except ValueError:
            return None


# Status constants
#
# The two vocabularies are deliberately NOT the same, and SVU-M1 (user,
# 2026-11-16) is the decision that they stay apart. An action item is open,
# completed or canceled -- a task is not "pending", it is simply not started.
# A *project* is the thing that can be parked, so it is active, pending,
# canceled or completed. A board gained `canceled` in this change; an item
# gained nothing.
class Status:
    """Valid status values for action items."""

    OPEN = "open"
    COMPLETED = "completed"
    CANCELED = "canceled"

    #: Every status, in the order the UI offers them.
    ALL = (OPEN, COMPLETED, CANCELED)

    #: What a list shows unless the user asks for more.
    DEFAULT_VISIBLE = (OPEN,)


class ProjectBoardStatus:
    """Valid status values for project boards."""

    ACTIVE = "active"
    PENDING = "pending"
    CANCELED = "canceled"
    COMPLETED = "completed"

    #: SVU-M1 -- `canceled` is new here; the other three were already stored.
    ALL = (ACTIVE, PENDING, CANCELED, COMPLETED)


@dataclass
class CalendarCommitment:
    """A stretch of a date that a Google Calendar event has already taken.

    Purpose: CIP-M1.2 -- a commitment is *when* something was decided for the
             user. It is not a ``TimeBlock``: it has no item, no priority and
             no colour from one, and it is never exported (spec section 3).
    Spec:    docs/spec_2026-11-08_calendar_into_the_plan.md#4-m1--the-commitment-store
    Tests:   tests/test_calendar_commitments.py::test_cipm12_existing_models_construct_positionally

    ``start_minutes``/``end_minutes`` count from local midnight of
    ``commitment_date``, and are what the grid uses. The ``HH:MM`` pair is the
    same fact for a person reading the row; an event that runs past midnight
    is split per date (D4), so the first part ends at ``24:00``.
    """

    event_id: str
    calendar_id: str
    commitment_date: str
    start_time: str
    end_time: str
    start_minutes: int
    end_minutes: int
    title: str = ""
    is_all_day: bool = False
    response_status: Optional[str] = None
    transparency: Optional[str] = None
    can_edit: bool = False
    is_recurring_instance: bool = False
    dismissed: bool = False
    fetched_at: Optional[str] = None
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    #: CIP-E1 -- attendees other than the user and rooms, as last read.
    guest_count: int = 0
