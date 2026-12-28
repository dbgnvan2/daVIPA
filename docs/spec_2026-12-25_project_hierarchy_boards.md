# Spec and plan: SubSegment and Category boards on the Project Board (PHB)

Approved 2026-12-25, with PHB-D1 and PHB-D2 as recommended. Built one step at a
time, in the order below.

## What was asked

See projects by the SubSegment and Category of the Annual Plan Element (APE)
they link to: filter the Project Board by either, and view SubSegments and
Categories as boards of cards, so planning can start at SubSegments and move
down through Categories to Projects and their tasks.

## What the user decided (2026-12-25)

| Topic | Decision |
|---|---|
| Navigation | One screen, three levels: SubSegments, Categories, Projects |
| Click a group card | Right panel lists its projects with their tasks |
| Card content | The fields on the SubSegment / Category record |
| Empty groups | Shown, dimmed |
| Records | Edit, add and delete from the board |
| Card order | Drag to rank, remembered |
| Project ranks when filtered | Overall rank kept; hidden projects keep their places |
| Plan year | All years together |
| Delete | Only when no project or action item is linked |
| Add Category | Also creates the current year's plan elements |
| Tasks with an APE but no project | Listed under "No project" |
| Opening level | Last level and filters used |

## What is there now

- `screens/project_boards.py` (2,279 lines) draws the cards and right panel.
  `get_project_boards` already returns each project's Segment, SubSegment and
  Category.
- `vision_subsegments` and `vision_categories` hold name, color, description
  and vision text. Neither has an order column.
- The user's database, read 2026-12-25: 10 SubSegments, 19 Categories, 17 APEs
  (all 2026), 26 projects (23 active, 3 completed), 2 open action items with
  an APE and no project.
- **Every APE gets a starter project.** Creating an APE makes one, and opening
  or refreshing the Project Board makes any that are missing. (The second half
  was removed by M7.A.)
- **Year rollover deliberately makes no starter projects** (`weekly_tactic.py`,
  "a project spans any timeframe"), but the next Project Board refresh made
  them anyway, until M7.A.
- **Dragging while cards are hidden damages the ranking.** `_reorder_cards`
  sends only the visible projects, and `set_project_board_order` numbers them
  from 0, so they collide with hidden projects. This happens today with a
  search, or with completed projects hidden.
- `delete_vision_subsegment` and `delete_vision_category` have no check. A
  linked project makes SQLite raise an error. A linked action item does not:
  `action_items.annual_plan_element_id` has no foreign key, so the item is left
  pointing at a deleted APE.

## Decisions on starter projects

**PHB-D1: may Delete remove an untouched starter project?**
Under "only when empty" alone, a Category with an APE could never be deleted:
its starter project blocks it, and deleting that project makes the board
create another. **Recommended: yes.** A starter counts as untouched when its
title is still the APE's generated name, its status is active, and it has no
action items, notes, links, next step, dates or importance. The confirmation
names it. Any other project blocks the delete.

**PHB-D2: stop the board making duplicate starters for a new year?**
After rollover to 2027, each group would gain an empty starter beside its 2026
projects. **Recommended: yes.** A starter is made only when no project exists
for the same Segment / SubSegment / Category in any year. Existing projects are
not changed.

## Design

**Grouping** joins project → APE → `vision_elements` → SubSegment / Category by
id, not by name. Categories with the same name in different SubSegments stay
separate.

**Order** is a new nullable `display_order` on both tables, added by migration.
Initial order is segment, then name. A new group goes last.

**Reordering** uses one rule for projects, SubSegments and Categories: visible
cards share out the positions they already hold, and hidden cards keep theirs.

**Screen.** A new row above the board holds the level switch, SubSegment and
Category filters, and breadcrumb. Existing controls do not move.

| Level | Cards | Filters that apply |
|---|---|---|
| SubSegments | All SubSegments | None; both dropdowns disabled |
| Categories | Categories | SubSegment |
| Projects | Projects, as today | SubSegment and Category |

- One click selects a card. Double-click or **Open** goes down a level with the
  filter set. A breadcrumb step goes back up.
- Show Pending / Complete / Canceled decide which projects are counted and
  listed. A group with no active project is dimmed.
- Search at a group level keeps a group whose own text matches, or which holds
  a matching project.
- One New button beside the filters adds what the level shows: "+ New
  SubSegment", "+ New Category" or "+ New Project" (changed 2026-12-26 at the
  user's request; "+ New Project" was in the header at every level).
- The right panel follows the Open / Completed / Canceled task checkboxes.
  Project headings have **Open**; tasks have **Edit** and **Complete**.

**Files**

| File | Change |
|---|---|
| `vps_schema.py` | `display_order` migration |
| `vps_manager_groups.py` (new) | Group queries, order, delete check, add Category with plan elements |
| `vps_manager_taxonomy.py` | The two deletes call the shared check |
| `db_manager_project_boards.py` | Rank fix; starter rule (D2) |
| `screens/project_board_levels.py` (new) | Switch, filters, breadcrumb |
| `screens/project_board_groups.py` (new) | Group cards and right panel |
| `screens/taxonomy_dialogs.py` (new) | SubSegment / Category editors, moved from `vision_segments.py` and used by both screens |
| `screens/vision_segments.py` | Uses the moved dialogs; shows delete refusals |
| `screens/project_boards.py` | Connects the above; default APE for a new project |
| `app_settings.py` | Saved level and two filter ids |

No new dependency.

## Acceptance criteria and tests

Data tests go in `tests/test_project_hierarchy_data.py`. Screen tests go in a
second file, added in step 4. Each test name starts with its ID, as in
`test_phb_m1a_...`.

| ID | Criterion | Test |
|---|---|---|
| **M1** | **Order** | |
| M1.A | Migration adds `display_order` to both tables, keeps all rows, and is safe to run twice | `test_phb_m1a_migration_keeps_rows_and_repeats` |
| M1.B | Initial order is segment then name; a new group goes last | `test_phb_m1b_initial_and_new_order` |
| M1.C | Reordering visible projects leaves hidden projects' ranks unchanged and creates no duplicate rank | `test_phb_m1c_hidden_projects_keep_rank` |
| M1.D | The same holds for SubSegments and Categories, and the order survives reopening | `test_phb_m1d_group_order_persists` |
| **M2** | **Group data** | |
| M2.A | Each group returns its record fields, Segment name and project count for the ticked statuses | `test_phb_m2a_group_fields_and_counts` |
| M2.B | Same-named Categories in two SubSegments are separate groups | `test_phb_m2b_same_name_stays_separate` |
| M2.C | 2026 and 2027 projects appear in one group | `test_phb_m2c_years_together` |
| M2.D | Groups with no projects or no APE are returned | `test_phb_m2d_empty_groups_returned` |
| M2.E | An item with an APE and no project is returned as "No project" in its own group only | `test_phb_m2e_loose_items` |
| M2.F | (D2) No starter is made when that lineage has a project in any year; one is made when it has none | `test_phb_m2f_no_second_year_starter` |
| **M3** | **Add and delete** | |
| M3.A | Delete is refused while a project of any status is linked; the message names it | `test_phb_m3a_delete_refused_for_project` |
| M3.B | Delete is refused while an action item of any status is linked; the message gives the count and first 10 titles | `test_phb_m3b_delete_refused_for_item` |
| M3.C | (D1) An untouched starter does not block and is deleted too; changing any one listed field makes it block | `test_phb_m3c_starter_rule` |
| M3.D | An allowed delete removes the group and its plan elements together, or nothing if a step fails | `test_phb_m3d_delete_is_all_or_nothing` |
| M3.E | Vision Planning's deletes give the same refusal, shown on its notice line | `test_phb_m3e_vision_planning_same_rule` |
| M3.F | Adding a Category creates its Vision and Annual Plan Elements for the current calendar year, or nothing if a step fails | `test_phb_m3f_add_category_creates_plan` |
| M3.G | Adding a name that already exists in that parent is refused | `test_phb_m3g_duplicate_refused` |
| **M4** | **Levels and filters** | |
| M4.A | The switch shows each level's cards; dropdowns are enabled per the table above | `test_phb_m4a_switch_levels` |
| M4.B | SubSegment, Category and ALL filter the projects; Category lists only the chosen SubSegment's | `test_phb_m4b_filters` |
| M4.C | Changing SubSegment resets a Category that does not belong to it | `test_phb_m4c_category_resets` |
| M4.D | Double-click and Open go down with the filter set; the breadcrumb goes up | `test_phb_m4d_drill_and_breadcrumb` |
| M4.E | Level and filters are restored on reopening; a deleted group falls back to ALL | `test_phb_m4e_restore_and_stale_id` |
| M4.F | Search works at each level as described | `test_phb_m4f_search_per_level` |
| M4.G | A selected project hidden by a filter is deselected | `test_phb_m4g_hidden_selection_clears` |
| **M5** | **Cards and panel** | |
| M5.A | A card shows rank, name, Segment or SubSegment, project count, description and vision text; blank fields are absent | `test_phb_m5a_card_fields` |
| M5.B | Groups with no active project are dimmed; text contrast is at least 4.5:1 on every card, dimmed or not | `test_phb_m5b_dimmed_contrast` |
| M5.C | The panel lists projects in rank order, their tasks, then "No project"; the task checkboxes filter it | `test_phb_m5c_panel_contents` |
| M5.D | Edit, Complete and Open in the panel act on the right record and the panel refreshes | `test_phb_m5d_panel_actions` |
| M5.E | The pencil saves all fields; renaming keeps projects in the group | `test_phb_m5e_edit_and_rename` |
| M5.F | Delete shows a confirmation naming the plan elements and any starter; Cancel changes nothing | `test_phb_m5f_delete_confirmation` |
| M5.G | Dragging a group card reorders it | `test_phb_m5g_drag_groups` |
| **M6** | **Existing behavior** | |
| M6.A | Every existing Project Board control is present and works at the Projects level | `test_phb_m6a_existing_controls_kept`, plus the existing `test_project_board*` files |
| M6.B | "+ New Project" defaults to the filtered Category's APE: current year, else latest; with no Category filter, the existing catch-all; a filtered Category with no APE is refused with a notice | `test_phb_m6b_new_project_default`, `test_phb_m6b_one_new_button`, `test_phb_m6b_a_category_without_a_plan_is_refused` |

**Not testable by code:** whether the cards read well and dimming looks right.
The user checks this with a short written checklist at the end.

## Build order

Tests come first in each step, and each step is its own commit.

1. **Order and rank fix** (M1). Useful alone: it fixes the dragging fault.
2. **Group data and starter rule** (M2). Needs step 1.
3. **Add and delete rules** (M3). Needs step 2.
4. **Levels and filters** (M4, M6). Needs step 2.
5. **Cards, right panel, dialogs** (M5). Needs steps 3 and 4.
6. **Finish.** User guide, `spec_coverage.md`, documentation index and color
   inventory; then the checkpoint before final tests.

Review tier: Full, since this changes a migration, deletes and `src/`. Local
runs use only the touched test files; CI runs the whole suite.

## Risks

- **Migration on the real database.** It only adds nullable columns. Tests use
  temporary databases.
- **Moving the dialogs** could change Vision Planning. Its existing tests must
  pass unchanged.
- **Longer panels.** A large group draws many rows. If it is slow with the
  user's data, that will be reported at the checkpoint, not hidden by a cap.

## M7: deleting a project (added 2026-12-26)

The trash can looked broken: the project was deleted, and the redraw then made
a new starter for the now empty Category.

| ID | Criterion | Test |
|---|---|---|
| M7.A | A deleted project stays deleted. Starters are made when a plan element is created, never when the board is drawn; a Category may have no project | `test_phb_m7a_deleted_project_stays_deleted` |
| M7.B | With action items, the dialog gives open and finished counts and offers delete items, detach items, or cancel. Without any, it is a yes or no | `test_phb_m7b_plan_counts`, `test_phb_m7b_dialog_choices`, `test_phb_m7b_question_states_the_counts` |
| M7.C | Delete items removes them, finished ones too. Items also in another project, and Weekly Tactics, are kept. Sub-items outside the project are kept and lose their parent | `test_phb_m7c_delete_items` |
| M7.D | Detached items stay in their Category under "No project"; one with no APE takes the project's | `test_phb_m7d_detach_items` |
| M7.E | A failure changes nothing and is shown on the notice line | `test_phb_m7e_all_or_nothing`, `test_phb_m7e_failure_is_reported` |
| M7.F | Deleting an action item, here or in the item editor, removes its time blocks | `test_phb_m7f_item_with_time_blocks` |

## M8: changing where a Category or project belongs (added 2026-12-28)

A Category's editor can change its SubSegment, and the project editor has
SubSegment and Category dropdowns above the Annual Plan Element list, which
stays. The user chose: a Category moves only within its Segment, because
initiatives, tactics and tasks store their Segment; and tasks follow their
project.

| ID | Criterion | Test |
|---|---|---|
| M8.A | Moving a Category keeps its projects, tasks and plan elements, and updates their SubSegment everywhere | `test_phb_m8a_move_keeps_everything_attached` |
| M8.B | A move is refused if that SubSegment already has a Category of that name, or is in another Segment; a failure changes nothing | `test_phb_m8b_a_taken_name_is_refused`, `test_phb_m8b_another_segment_is_refused`, `test_phb_m8b_a_failure_changes_nothing` |
| M8.C | The Category editor saves the move together with its other fields; Segment stays read-only | `test_phb_m8c_the_editor_moves_a_category`, `test_phb_m5e_which_parents_can_be_chosen` |
| M8.D | The project editor's Category list shows only the chosen SubSegment's Categories; a lone one is selected, otherwise the user chooses | `test_phb_m8d_categories_follow_the_subsegment` |
| M8.E | The two dropdowns and the plan element list always agree. A project keeps its plan year if the new Category has it, else this year's plan element, else the latest | `test_phb_m8e_the_three_dropdowns_agree`, `test_phb_m8e_a_new_project_uses_this_year` |
| M8.F | A Category with no plan element is listed, but saving is refused with the reason | `test_phb_m8f_a_category_without_a_plan_is_refused` |
| M8.G | Tasks that had the project's old plan element move with it; other tasks, Weekly Tactics and tasks filed under one do not, and the last are counted on the notice line | `test_phb_m8g_tasks_follow_their_project`, `test_phb_m8g_other_edits_leave_tasks_alone`, `test_phb_m8g_all_or_nothing`, `test_phb_m8g_week_filed_tasks_stay`, `test_phb_m8g_week_filed_tasks_are_counted_in_any_year`, `test_phb_m8g_the_notice_counts_tasks_left_behind` |
| M8.H | If a filter hides the moved card, the notice line says so | `test_phb_m8h_a_category_moved_out_of_view`, `test_phb_m8h_a_project_moved_out_of_view` |

A task filed under a Weekly Tactic stays in that tactic's Category, and the
notice line gives the count. Every save re-files such a task from its tactic, so
a move would be undone. Weekly Tactics keep the titles they were made with.

## Adjacent issues found, not fixed

- `action_items.annual_plan_element_id` has no foreign key. M3 protects these
  two deletes; other routes that delete an APE were not checked.
- `project_boards.py` is well over the 700-line refactor mark. New code goes in
  new files; the file itself is not split here.
- The project card's pencil button uses hard-coded colors.
