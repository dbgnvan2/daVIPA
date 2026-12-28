# Spec Coverage — Project Notes feature (2026-06-06)

Plan: [`docs/unused-docs/implementation_plan_2026-06-06_project_notes.md`](implementation_plan_2026-06-06_project_notes.md)

**Partly superseded 2026-11-16** by
[`docs/spec_2026-11-16_status_vocabulary.md`](spec_2026-11-16_status_vocabulary.md),
which replaced the single shared Show Completed toggle with three status
checkboxes (`LRP-C1`) and made this section start collapsed (`LRP-A4`). The
status values here are unchanged. The rows below say which criteria that
touched; the criteria themselves still hold in their new form.

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M1.A.1 | `ProjectBoardLink.status: str = "open"` | `src/getmoredone/models.py` (class ProjectBoardLink) | `tests/test_project_notes.py::TestM1DataModel::test_project_board_link_has_status_field` | done |
| M1.A.2 | `project_board_links.status TEXT NOT NULL DEFAULT 'open'` on fresh DBs | `src/getmoredone/database.py` (initialize_schema, line ~285) | `tests/test_project_notes.py::TestM1DataModel::test_project_board_links_table_has_status_column` | done |
| M1.A.3 | Idempotent migration adds `status` to existing DBs | `src/getmoredone/database.py` (_run_migrations) | `tests/test_project_notes.py::TestM1DataModel::test_migration_adds_status_to_existing_db` | done |
| M1.A.4 | `add_project_board_link` / `get_project_board_links` round-trip status | `src/getmoredone/db_manager_project_boards.py::add_project_board_link`, `_row_to_project_board_link` AND `src/getmoredone/db_manager.py::_row_to_project_board_link` (kept in sync — see Adjacent Issues) | `tests/test_project_notes.py::TestM1DataModel::test_link_status_roundtrip` | done |
| M2.A.1 | `complete_project_note(link_id)` sets status='completed' | `src/getmoredone/db_manager_project_boards.py::complete_project_note` | `tests/test_project_notes.py::TestM2DBMethods::test_complete_project_note` | done |
| M2.A.2 | `reopen_project_note(link_id)` sets status='open' | `src/getmoredone/db_manager_project_boards.py::reopen_project_note` | `tests/test_project_notes.py::TestM2DBMethods::test_reopen_project_note` | done |
| M2.A.3 | `get_project_board_links(board_id, include_completed=True)` filters by status, orders newest-first | `src/getmoredone/db_manager_project_boards.py::get_project_board_links` | `tests/test_project_notes.py::TestM2DBMethods::test_get_links_filters_by_status`, `::test_get_links_ordered_newest_first` | done |
| M3.A.1 | "Project Notes" bold section header above Action Items, with the LRP-A4 disclosure triangle beside it | `src/getmoredone/screens/project_boards.py::load_notes` | `tests/test_project_notes.py::TestM3UI::test_project_notes_header_rendered` | done |
| M3.A.2 | Note row: label · status · Open · Complete/Reopen · Unlink (no checkbox, no priority, no dates) | `src/getmoredone/screens/project_boards.py::_render_project_note_row` | `tests/test_project_notes.py::TestM3UI::test_project_note_row_has_status_buttons_no_checkbox`, `::test_completed_note_shows_reopen_not_complete` | done |
| M3.A.3 | Complete/Reopen buttons update status; UI refreshes | `src/getmoredone/screens/project_boards.py::_on_complete_project_note`, `::_on_reopen_project_note` | `tests/test_project_notes.py::TestM3UI::test_complete_button_updates_status`, `::test_reopen_button_updates_status` | done |
| M3.A.4 | Count label: "N note(s) shown" or "N shown • M completed hidden" | `src/getmoredone/screens/project_boards.py::load_notes` (count block) | `tests/test_project_notes.py::TestM3UI::test_notes_count_label` | done |
| M4.A.1 | **Superseded by LRP-C1.** The one shared "Show Completed" box is now three status boxes on the Action Items line; Completed is still OFF by default | `src/getmoredone/screens/project_boards.py` (`item_status_filter_vars`; `_build_item_status_filters`) | `tests/test_project_notes.py::TestM4SharedShowCompleted::test_show_completed_default_off`, `tests/test_project_board_status_filters.py::test_lrpc1_open_is_the_only_default` | done |
| M4.A.2 | Toggle affects BOTH Notes and Action Items lists — under LRP-C1 it is the Completed box that reaches the notes list | `src/getmoredone/screens/project_boards.py::load_notes` (filter) and `_render_detail` (filter for action items) | `tests/test_project_notes.py::TestM4SharedShowCompleted::test_show_completed_filters_both_lists`, `tests/test_project_board_status_filters.py::test_lrpc1_completed_box_also_filters_the_notes` | done |
| M4.A.3 | Select All only selects visible items when filter is on | (Pre-existing behavior preserved) `_on_check_all_changed` uses `item_checkbox_vars`, which only contains rendered rows | `tests/test_project_notes.py::TestM4SharedShowCompleted::test_select_all_still_respects_filter`, `tests/test_project_board_bulk_edit.py::TestShowCompletedToggle::test_select_all_respects_filter` | done |
| M5.A.1 | Old "N notes linked to this project." count-only label removed | Replaced by M3 section header in `load_notes` | `tests/test_project_notes.py::TestM5Cleanup::test_old_count_only_label_removed` | done |
| M5.A.2 | Create Note / Link Note / Open Notes toolbar buttons unchanged | No edits to `create_note`, `link_note`, `open_note_picker` | Visual check (also the prior `add_note_to_project` chooser delegates to these handlers, exercised by `tests/test_project_note_chooser.py::TestAddNoteToProjectHandler::*`) | done |
| M6.A.1 | Purpose/Spec/Tests docstrings on new methods | Docstrings present on: `ProjectBoardLink`, `add_project_board_link`, `get_project_board_links`, `complete_project_note`, `reopen_project_note`, `_row_to_project_board_link` (both copies), `load_notes`, `_render_project_note_row`, `_on_complete_project_note`, `_on_reopen_project_note`, `get_project_notes_folder`, `get_project_notes_subfolder_or_default`, `save_obsidian_settings` (updated) | Manual review (diff) | done |
| M6.A.2 | This file (`docs/spec_coverage.md`) exists and lists every spec ID | This file | `tests/test_project_notes.py::TestM6SpecCoverage::test_spec_coverage_doc_mentions_m1_through_m7` | done |
| M7.A.1 | `AppSettings.project_notes_subfolder = "GetMoreDone/Projects"` | `src/getmoredone/app_settings.py` (class AppSettings) | `tests/test_project_notes.py::TestM7Settings::test_settings_has_project_notes_subfolder` | done |
| M7.A.2 | `AppSettings.get_project_notes_folder()` | `src/getmoredone/app_settings.py::get_project_notes_folder` | `tests/test_project_notes.py::TestM7Settings::test_get_project_notes_folder_returns_path` | done |
| M7.A.3 | save/load round-trip the new field | `AppSettings.load` / `save` (auto via dataclass asdict/fields) | `tests/test_project_notes.py::TestM7Settings::test_settings_roundtrip_project_subfolder` | done |
| M7.A.4 | Settings screen "Project Notes Folder" entry, persisted by save_obsidian_settings | `src/getmoredone/screens/settings.py` (create_obsidian_section + save_obsidian_settings) | `tests/test_project_notes.py::TestM7SettingsScreenUI::test_settings_screen_has_project_notes_folder_field` | done |
| M7.A.5 | `CreateNoteDialog` routes `project_board` entity → project folder | `src/getmoredone/screens/item_editor_note_dialogs.py::create_note` (target_subfolder branch) | `tests/test_project_notes.py::TestM7Routing::test_create_note_for_project_writes_to_project_folder`, `::test_create_note_for_action_item_still_uses_generic_folder` | done |
| M7.A.6 | Blank project subfolder falls back to obsidian_notes_subfolder | `get_project_notes_subfolder_or_default` in `app_settings.py`; called from `create_note` | `tests/test_project_notes.py::TestM7Settings::test_blank_project_subfolder_falls_back`, `TestM7Routing::test_create_note_for_project_falls_back_when_blank` | done |
| M7.A.7 | Folder is created on first use | Already in `obsidian_utils.create_obsidian_note` (`notes_folder.mkdir(exist_ok=True)`) | `tests/test_project_notes.py::TestM7Settings::test_project_notes_folder_created_on_first_note` | done |

## Adjacent issues found, not fixed

Per CLAUDE.md §8 — flagged here for follow-up but **not** changed in this PR:

1. **Duplicate `_row_to_project_board_link`**. There are two copies (one on `DBManagerProjectBoardsMixin`, one on `DatabaseManager` at `db_manager.py:1491`) that hydrate the same row. The subclass version shadows the mixin via Python MRO — only updating the mixin would have silently returned `status='open'` for every link. Found while M1 tests failed unexpectedly. **Both copies are now kept in sync**, but the duplication is a latent footgun. Recommend a follow-up that removes the duplicate from `db_manager.py` and forces the mixin's version to win.
2. **Duplicate `_row_to_project_board`** — same pattern, same risk (status, completed_at). Not exercised in this change but the next person who touches `ProjectBoard` will hit it.
3. **`open_note_picker` and the new in-panel Notes list are functionally redundant.** The toolbar button still opens its own dialog listing the same notes that now appear in the panel as first-class rows. Worth simplifying later.
4. **`ProjectBoard.notes` field (freeform text)** is unrelated to Project Notes (Obsidian links). The naming overlap is long-term technical debt — possibly rename `ProjectBoard.notes` to `description` or `summary`.

## Final test counts

- This file's tests: 18 in `test_project_notes.py` (M1×4, M2×5, M3×7, M4×3, M5×1, M6×1, M7×9)

  Actually the M3 group includes 7 tests, M7 has 9, etc — see the file. Last run: all PASS.
- Full repo suite (last green run): **329 passed, 1 skipped** under `./venv/bin/python -m pytest`.

---

# Spec Coverage — Reward-Contingent Task Chunking (2026-08-24)

Spec: [`docs/spec_2026-08-23_dopamine_reward_protocol.md`](spec_2026-08-23_dopamine_reward_protocol.md)
Plan: [`docs/unused-docs/implementation_plan_2026-08-24_dopamine_reward_protocol.md`](implementation_plan_2026-08-24_dopamine_reward_protocol.md)

The spec numbers its sections but assigns no IDs, so these are the spec's own
section numbers prefixed `RP`: `RP-2.1` is spec §2.1.

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| RP-2.1 | `action_items.deliverable TEXT` on a fresh DB | `src/getmoredone/database.py::initialize_schema` | `tests/test_reward_protocol_schema.py::test_rp21_fresh_db_has_deliverable_column`, `::test_rp2_create_table_alone_declares_every_new_column` | done |
| RP-2.1a | Idempotent migration on an upgrading DB | `src/getmoredone/database.py::_run_migrations` | `tests/test_reward_protocol_schema.py::test_rp21a_migration_adds_deliverable_to_legacy_db_and_is_idempotent` | done |
| RP-2.2 | Five `work_logs` audit columns, spec types and defaults | `src/getmoredone/database.py::initialize_schema` | `tests/test_reward_protocol_schema.py::test_rp22_fresh_db_has_all_five_work_log_reward_columns` | done |
| RP-2.2a | Migration back-fills existing rows to `0`, per-column guards | `src/getmoredone/database.py::_run_migrations` | `tests/test_reward_protocol_schema.py::test_rp22a_migration_backfills_work_log_defaults_on_existing_rows`, `::test_rp22a_a_half_migrated_db_gets_the_rest_of_the_columns` | done |
| RP-2.3 | `project_boards.savor_count INTEGER NOT NULL DEFAULT 0` | `src/getmoredone/database.py` (both halves) | `tests/test_reward_protocol_schema.py::test_rp23_savor_count_column_and_migration` | done |
| RP-2.3a | Counter round-trips; increment is real | `src/getmoredone/db_manager_project_boards.py::increment_project_savor_count`, `db_manager.py::_row_to_project_board` | `tests/test_reward_protocol_schema.py::test_rp23a_savor_count_round_trips_through_get_project_board`, `::test_rp23a_increment_reports_an_unknown_board_instead_of_pretending` | done |
| RP-2.3b | `update_project_board` cannot roll the counter back (not in spec; added in plan §1) | `src/getmoredone/db_manager_project_boards.py::update_project_board` (column deliberately absent) | `tests/test_reward_protocol_schema.py::test_rp23b_update_project_board_cannot_clobber_savor_count` | done |
| RP-2.4 | `WorkLog` carries the five fields and round-trips | `src/getmoredone/models.py::WorkLog`, `db_manager.py::create_work_log`, `::_row_to_work_log` | `tests/test_reward_protocol_schema.py::test_rp24_work_log_reward_fields_round_trip`, `::test_rp24_a_plain_session_records_no_reward` | done |
| RP-2.5 | `ActionItem.deliverable` round-trips on create **and** update | `src/getmoredone/models.py::ActionItem`, `db_manager.py::_write_new_action_item`, `::update_action_item` (this cell named a private `_update_action_item` until 2026-11-08, a method that has never existed — `SSC-7`; the public one is what writes `deliverable` on update. The dead name is not repeated here in `::` form, because `test_sstm5_that_guard_can_fire` counts those references exactly) | `tests/test_reward_protocol_schema.py::test_rp25_deliverable_round_trips_on_create_and_update` | done |
| RP-3.1 | `phase_for`: `< 15 → wiring`, `>= 15 → maintaining` | `src/getmoredone/reward_protocol.py::phase_for` | `tests/test_reward_protocol.py::test_rp31_phase_for_boundary_is_exactly_fifteen` | done |
| RP-3.2 | Phase 1 always savors | `src/getmoredone/reward_protocol.py::decide_reward` | `tests/test_reward_protocol.py::test_rp32_phase_one_always_shows_savor` | done |
| RP-3.3 | Phase 2 savor rate ≈ 40% | `src/getmoredone/reward_protocol.py::decide_reward` | `tests/test_reward_protocol.py::test_rp33_phase_two_savor_rate_is_about_forty_percent` | done |
| RP-3.4 | Celebration ≈ 20% in both phases | `src/getmoredone/reward_protocol.py::decide_reward` | `tests/test_reward_protocol.py::test_rp34_celebration_rate_is_twenty_percent_in_both_phases` | done |
| RP-3.5 | Celebration independent of the savor decision | `src/getmoredone/reward_protocol.py::decide_reward` | `tests/test_reward_protocol.py::test_rp35_celebration_is_independent_of_savor` | done |
| RP-3.6 | Celebration values come from `CELEBRATION_TYPES`, all used | `src/getmoredone/reward_protocol.py::CELEBRATION_TYPES` | `tests/test_reward_protocol.py::test_rp36_celebration_values_come_from_the_declared_tuple` | done |
| RP-3.7 | Never guaranteed in either phase | `src/getmoredone/reward_protocol.py::decide_reward` | `tests/test_reward_protocol.py::test_rp37_celebration_is_never_guaranteed_in_either_phase` | done |
| RP-3.8 | Thresholds are named config, not literals in the logic | `src/getmoredone/reward_protocol.py` (module constants) | `tests/test_reward_protocol.py::test_rp38_decide_reward_body_has_no_magic_numbers` | done |
| RP-3.9 | Deterministic under a seed; the injected rng is the only variation | `src/getmoredone/reward_protocol.py::decide_reward` | `tests/test_reward_protocol.py::test_rp39_same_seed_gives_the_same_sequence` | done |
| RP-4.1 | Deliverable field on the item editor, value reaches the row | `src/getmoredone/screens/item_editor.py`, `item_editor_form.py::build_item_from_form` | `tests/test_ui_presence.py::test_item_editor_ui_elements_presence`, `tests/test_item_editor_new_item_builder.py::test_rp41_deliverable_from_form_reaches_the_saved_item`, `::test_rp41_a_blank_deliverable_is_stored_as_null_not_empty_string`, `tests/test_reward_protocol_timer.py::test_rp41_editor_picks_up_a_deliverable_written_by_the_timer` | done |
| RP-4.2 | Linked start captures deliverable, board and phase | `src/getmoredone/screens/timer_window_reward.py::prepare_reward_session` | `tests/test_reward_protocol_timer.py::test_rp42_linked_start_captures_the_session_deliverable`, `::test_rp42_the_edit_prompt_is_prefilled_and_carries_the_project_context` | done |
| RP-4.2a | Blank deliverable refused, hint verbatim | `src/getmoredone/screens/timer_window_dialogs.py::DeliverableDialog` | `tests/test_reward_celebration.py::test_rp42a_deliverable_dialog_refuses_blank_and_shows_the_hint`, `::test_rp42a_cancel_returns_no_deliverable` | done |
| RP-4.2b | Cancel aborts the start; nothing is written | `src/getmoredone/screens/timer_window.py::start_timer` | `tests/test_reward_protocol_timer.py::test_rp42b_cancelling_the_deliverable_dialog_does_not_start_the_timer`, `::test_rp42b_cancelling_does_not_save_an_edited_time_block` | done |
| RP-4.2c | Unlinked item runs the timer unchanged | `src/getmoredone/screens/timer_window_reward.py::resolve_reward_board` | `tests/test_reward_protocol_timer.py::test_rp42c_unlinked_item_starts_with_no_reward_protocol` | done |
| RP-4.3 | Break end no longer auto-stops | `src/getmoredone/screens/timer_window.py::tick`, `::enter_break_choice` | `tests/test_reward_protocol_timer.py::test_rp43_break_end_does_not_auto_stop` | done |
| RP-4.3a | "Continue focus" starts a fresh cycle | `src/getmoredone/screens/timer_window.py::begin_new_focus_cycle` | `tests/test_reward_protocol_timer.py::test_rp43a_continue_focus_starts_a_fresh_cycle` | done |
| RP-4.3b | Resume after rest does not re-enter a zero-second break | `src/getmoredone/screens/timer_window.py::pause_timer` | `tests/test_reward_protocol_timer.py::test_rp43b_resume_after_rest_does_not_re_enter_a_zero_second_break` | done |
| RP-4.3c | Stop and Finished/Continue preserved (UI-regression guardrail) | `src/getmoredone/screens/timer_window.py::stop_timer` (unchanged behaviour) | `tests/test_reward_protocol_timer.py::test_rp43c_stop_and_completion_frame_survive_the_break_change` | done |
| RP-4.4 | Done visible in every state except stopped | `src/getmoredone/screens/timer_window.py::_sync_done_button` | `tests/test_reward_protocol_timer.py::test_rp44_done_button_visibility_across_every_timer_state` | done |
| RP-4.4a | Done on an unlinked item skips the protocol | `src/getmoredone/screens/timer_window_reward.py::done_action` | `tests/test_reward_protocol_timer.py::test_rp44a_done_on_unlinked_item_skips_the_reward_protocol` | done |
| RP-4.5 | Savor before celebration | `src/getmoredone/screens/timer_window_reward.py::run_reward_sequence` | `tests/test_reward_protocol_timer.py::test_rp45_savor_precedes_celebration`, `::test_rp44_done_runs_the_reward_sequence_and_then_the_completion_flow` | done |
| RP-4.5a | Celebration never substitutes for savor | `src/getmoredone/screens/timer_window_reward.py::run_reward_sequence` | `tests/test_reward_protocol_timer.py::test_rp45a_celebration_never_substitutes_for_savor` | done |
| RP-4.5b | Every reward column written on Done | `src/getmoredone/screens/timer_window.py::save_work_log` | `tests/test_reward_protocol_timer.py::test_rp45b_done_writes_every_reward_column`, `::test_rp45_savor_delivered_records_the_dialog_not_the_decision` | done |
| RP-4.5c | Counter advances even when the savor is not shown | `src/getmoredone/screens/timer_window.py::save_work_log` | `tests/test_reward_protocol_timer.py::test_rp45c_counter_advances_even_when_savor_is_not_shown` | done |
| RP-4.5d | Counter and work log are written together or not at all | `src/getmoredone/screens/timer_window.py::save_work_log` | `tests/test_reward_protocol_timer.py::test_rp45d_counter_never_advances_without_a_work_log`, `::test_rp45d_a_second_save_does_not_count_the_same_completion_twice`, `::test_rp45_a_deleted_project_completes_without_the_protocol` | done |
| RP-4.5e | Savor copy verbatim, no verbal pat | `src/getmoredone/screens/timer_window_dialogs.py::SavorDialog` | `tests/test_reward_celebration.py::test_rp45e_savor_dialog_copy_is_verbatim`, `::test_rp45e_savor_copy_contains_no_verbal_pat`, `::test_rp45e_acknowledging_records_it_and_closing_does_not` | done |
| RP-4.5f | Celebration is non-blocking and self-cancelling | `src/getmoredone/screens/timer_window_celebration.py` | `tests/test_reward_celebration.py::test_rp45f_celebration_cleans_up_on_window_close`, `::test_rp45f_every_celebration_type_draws_and_schedules`, `::test_rp45f_a_second_celebration_does_not_stack_on_the_first`, `::test_rp45f_the_frame_step_stops_once_the_canvas_is_gone`, `::test_rp45f_an_unknown_type_leaves_nothing_running`, `tests/test_reward_protocol_timer.py::test_rp45f_the_timers_cleanup_cancels_a_running_celebration` | done |
| RP-4.5g | Snapshot frozen at session start | `src/getmoredone/screens/timer_window.py::save_work_log` | `tests/test_reward_protocol_timer.py::test_rp45g_snapshot_survives_a_later_edit_of_the_deliverable` | done |
| RP-6.1 | 15 completions all savor | — (integration) | `tests/test_reward_protocol_timer.py::test_rp61_fifteen_completions_all_savor` | done |
| RP-6.2 | Completion 16 is Phase 2, savor intermittent | — (integration) | `tests/test_reward_protocol_timer.py::test_rp62_sixteenth_completion_is_phase_two`, `::test_rp62_phase_two_savors_sometimes_and_not_always` | done |
| RP-6.3 | Multi-board item uses the oldest link (spec §7.1 MVP) | `src/getmoredone/db_manager_project_boards.py::get_project_boards_for_item` | `tests/test_reward_protocol_schema.py::test_rp63_first_linked_board_by_created_at_wins`, `::test_rp63_an_unlinked_item_has_no_boards` | done |
| RP-7 | Local celebration assets, no network | `tools/generate_tada_wav.py`, `assets/audio/tada.wav`, `screens/timer_window_celebration.py` (drawn confetti/balloons) | `tests/test_reward_celebration.py::test_rp7_committed_tada_wav_is_this_scripts_output`, `::test_rp7_the_chime_is_bundled_where_the_app_looks_for_it`, `::test_rp7_the_chime_is_short_small_and_playable` | done |

## Human review required (not code-testable)

| Item | Why it cannot be a test | What is tested instead |
|---|---|---|
| The savor step produces the intended felt sense | Subjective by definition | Copy asserted verbatim; ordering asserted; forbidden "good job" phrasings asserted absent |
| The confetti/balloon overlays look like a celebration | Visual quality | That each type draws items, schedules frames, is non-blocking and tears down cleanly |
| `assets/audio/tada.wav` sounds like "Ta-DA!" | Requires listening | Valid mono 16-bit WAV, 0.69s, 30 KB, non-silent, non-clipping, and byte-for-byte the generator's output |

# Spec Coverage — Time blocks, the Plan screen rebuild (2026-11-05)

Plan: [`docs/unused-docs/implementation_plan_2026-11-05_time_blocks.md`](implementation_plan_2026-11-05_time_blocks.md)

Every row's test was mutation-proved: the line it names deleted or inverted,
the test confirmed red, the verbatim original restored.

| Spec ID | Criterion | Implementation | Test | Status |
|---|---|---|---|---|
| TB-M1.1 | Migration adds `block_type`/`position` to a legacy `time_blocks` table and is idempotent on a second run | `src/getmoredone/database.py` (initialize_schema + _run_migrations), `src/getmoredone/models.py` (TimeBlock, BlockType) | `tests/test_time_block_schema.py::test_tbm11_migration_adds_columns_and_is_idempotent` | done |
| TB-M1.2 | A `TimeBlock` round-trips type and position through create → read | `src/getmoredone/database.py` (initialize_schema + _run_migrations), `src/getmoredone/models.py` (TimeBlock, BlockType) | `tests/test_time_block_schema.py::test_tbm12_block_type_and_position_round_trip` | done |
| TB-M1.3 | **Dirty state (P8)** — a row written before the migration reads back with `block_type='item'`, `position=0`, and does not raise | `src/getmoredone/database.py` (initialize_schema + _run_migrations), `src/getmoredone/models.py` (TimeBlock, BlockType) | `tests/test_time_block_schema.py::test_tbm13_pre_migration_row_reads_with_defaults` | done |
| TB-M2.1 | `update_time_block` persists a changed duration — the row, re-read, holds the new value | `src/getmoredone/db_manager.py` (update_time_block, get_items_for_start_date, get_blocked_item_ids; *`repack_day` and `reorder_time_blocks` were here and are gone*) | `tests/test_time_block_crud.py::test_tbm21_update_persists_duration` | done |
| TB-M2.2 | `reorder_time_blocks` leaves no two blocks on a day sharing a start time, and no gaps | `src/getmoredone/db_manager.py` (update_time_block, get_items_for_start_date, get_blocked_item_ids; *`repack_day` and `reorder_time_blocks` were here and are gone*) | *test removed with the criterion:* `test_tbm22_reorder_yields_unique_contiguous_times` | superseded by the grid — `reorder_time_blocks` is gone — a drag writes one row's box, so there is no day-wide re-timing to make unique. |
| TB-M2.3 | A reorder that fails partway writes **nothing** | `src/getmoredone/db_manager.py` (update_time_block, get_items_for_start_date, get_blocked_item_ids; *`repack_day` and `reorder_time_blocks` were here and are gone*) | *test removed with the criterion:* `test_tbm23_failed_reorder_is_atomic` | superseded by the grid — `reorder_time_blocks` is gone. Atomicity now belongs to `add_block_at`/`place_block_at`/`set_block_length`, each covered under TG-M6.2. |
| TB-M2.4 | `get_items_for_start_date` returns the item starting that day and **not** one starting the day before or after | `src/getmoredone/db_manager.py` (update_time_block, get_items_for_start_date, get_blocked_item_ids; *`repack_day` and `reorder_time_blocks` were here and are gone*) | `tests/test_time_block_crud.py::test_tbm24_start_date_filter_is_exact` | done |
| TB-M3.1 | `pack_day` packs from day start with no gaps | `src/getmoredone/time_block_layout.py` (*`pack_day` was here and is gone*) | *test removed with the criterion:* `test_tbm31_blocks_pack_from_day_start` | superseded by the grid — `pack_day` is gone. The grid derives every time from `slot_index`; see TG-M1.1. |
| TB-M3.2 | **Adversarial (P7)** — a block that fits *up to* lunch start but not through it is pushed whole to after lunch, not split and not overlapped onto lunch | `src/getmoredone/time_block_layout.py` | *test removed with the criterion:* `test_tbm32_block_straddling_lunch_moves_after_lunch` | superseded by the grid — a block is never pushed past lunch now. Lunch is a box that takes no tasks, and a drop that would run into it is refused and says so. See TG-M9.2. |
| TB-M3.3 | **Real scale (P9)** — a day of 14 × 60 min blocks: those past day end are returned and flagged, never dropped | `src/getmoredone/time_block_layout.py` | *test removed with the criterion:* `test_tbm33_overflow_blocks_are_flagged_not_dropped` | superseded by the grid — nothing can be placed past Day End, so there is no overflow to flag. Work the grid cannot hold is surfaced in the *Outside the day* group. See TG-M3.1. |
| TB-M3.4 | `duration_for_item` returns `work_block` when set, 30 when not | `src/getmoredone/time_block_layout.py` | `tests/test_time_block_layout.py::test_tbm34_work_block_wins_over_default` | done |
| TB-M3.5 | `depth_bars` → 3/2/1, and 1 for `None` and for an unrecognised string | `src/getmoredone/time_block_layout.py` | `tests/test_time_block_layout.py::test_tbm35_depth_bars_default_to_one` | done |
| TB-M3.6 | `is_block_day` is False for an unchecked weekday, True for a checked one | `src/getmoredone/time_block_layout.py` | `tests/test_time_block_layout.py::test_tbm36_unchecked_weekday_is_not_a_block_day` | done |
| TB-M4.1 | A settings file with a garbage `plan_day_start` loads with the default rather than raising | `src/getmoredone/app_settings.py` (_normalize_plan_day_settings) | `tests/test_plan_settings.py::test_tbm41_bad_time_falls_back_to_default` | done |
| TB-M4.2 | A `plan_block_weekdays` of the wrong length is coerced to seven booleans | `src/getmoredone/app_settings.py` (_normalize_plan_day_settings) | `tests/test_plan_settings.py::test_tbm42_weekday_list_is_coerced_to_seven` | done |
| TB-M4.3 | Saved day settings survive a save/load cycle | `src/getmoredone/app_settings.py` (_normalize_plan_day_settings) | `tests/test_plan_settings.py::test_tbm43_day_settings_round_trip` | done |
| TB-M5.1 | The modal exposes all four time fields and seven checkboxes, and Save writes them to `AppSettings` | `src/getmoredone/screens/plan_settings_dialog.py` | `tests/test_plan_screen.py::test_tbm51_settings_modal_writes_day_settings` | done |
| TB-M6.1 | Changing the date picker reloads the item list and the block list for the new date | `src/getmoredone/screens/plan.py` (create_header, on_date_changed) | `tests/test_plan_screen.py::test_tbm61_date_change_reloads_both_panes` | done |
| TB-M7.1 | The left pane shows exactly the items whose start date is the selected date | `src/getmoredone/screens/plan.py` (load_items), `screens/plan_blocks.py` (build_item_row) | `tests/test_plan_screen.py::test_tbm71_item_list_matches_selected_date` | done |
| TB-M8.1 | A drop on the day column creates one block in the database, with the item's work block as its length | `src/getmoredone/screens/plan.py` (bind_item_drag, on_drag_release, block_item, _require_block_day) | `tests/test_plan_screen.py::test_tbm81_drop_creates_block_using_work_block` | done |
| TB-M8.2 | A drop on an unchecked weekday creates **no** block and reports why | `src/getmoredone/screens/plan.py` (block_item, _require_block_day) | *(test deleted — the criterion's first half is withdrawn by PD-M13.1; the second half is `::test_pdm131_a_drop_on_a_non_work_day_asks_nothing_and_writes`)* | superseded — PD-M7 softened the refusal to a question, PD-M13.1 removed the question from the drop path |
| TB-M9.1 | Both `<Button-3>` and `<Button-2>` are bound on a block widget | `src/getmoredone/screens/plan.py` (bind_block_handlers, open_block_menu, set_block_minutes) | `tests/test_plan_screen.py::test_tbm91_both_right_click_buttons_are_bound` | done |
| TB-M9.2 | Choosing 60 from the menu updates that block's row to 60 and re-times the blocks after it | `src/getmoredone/screens/plan.py` (bind_block_handlers, open_block_menu, set_block_minutes) | *test removed with the criterion:* `test_tbm92_duration_change_repacks_the_day` | superseded by the grid — The resize no longer re-times the rest of the day — nothing else moves. See TG-M11.2. |
| TB-M10.1 | Add Buffer and Add Break each create a typed block of the right length | `src/getmoredone/screens/plan.py` (add_padding_block), `models.py` (BlockType) | `tests/test_plan_screen.py::test_tbm101_buffer_and_break_blocks_are_typed` | done |
| TB-M11.1 | Dragging block 3 above block 1 leaves the database in that order, by position and by time | `src/getmoredone/screens/plan.py` (start_block_drag; *`drop_index_for_pointer` and `reorder_to` were here and are gone*) | *test removed with the criterion:* `test_tbm111_reorder_persists_new_order` | superseded by the grid — The reorder gesture is gone. A drag moves a block to the box it was dropped on; see TG-M11.1. |
| TB-M12.1 | Block height is proportional to minutes — a 90 is three times a 30 | `src/getmoredone/screens/plan_blocks.py`, `src/getmoredone/theme.py`, `time_block_layout.py` (*`block_height` was here and is gone*) | *test removed with the criterion:* `test_tbm121_block_height_tracks_minutes` | superseded by the grid — `block_height` is gone. A box is half an hour whatever is in it; its height is how many tasks share it. See TG-M10.1. |
| TB-M12.2 | Every band colour clears the contrast minimum against the block background in **both** light and dark themes (via the existing `color_contrast.py`) | `src/getmoredone/screens/plan_blocks.py`, `src/getmoredone/theme.py`, `time_block_layout.py` (*`block_height` was here and is gone*) | `tests/test_time_block_colors.py::test_tbm122_band_colors_meet_contrast_in_both_themes` | done |
| TB-M12.3 | No hard-coded hex outside the `theme.py` band table — parsed from the AST, asserted as an **exact count of zero** | `src/getmoredone/screens/plan_blocks.py`, `src/getmoredone/theme.py`, `time_block_layout.py` (*`block_height` was here and is gone*) | `tests/test_time_block_colors.py::test_tbm123_no_inline_hex_in_plan_screen` | done |

## Human review required (not code-testable)

| Item | Why it cannot be a test | What is tested instead |
|---|---|---|
| That the drag *feels* right — hit-test tolerance, hover feedback, whether a 45-pixel block is grabbable | Subjective, and a function of real pointer travel on a real display | Four event-level tests generate real `<ButtonPress-1>`/`<B1-Motion>`/`<ButtonRelease-1>` at the real row widgets and assert the database result: the item drop, the refused drop, the reorder, the right-click |
| That macOS delivers a right-click to one of the two bound buttons on this machine | The OS decides, not the app | Both `<Button-3>` and `<Button-2>` are asserted bound, from the screen's own `RIGHT_CLICK_SEQUENCES` constant, so adding a sequence without binding it fails |
| How the screen looks at full size | Visual quality | Block height proportionality in real geometry; band and block-type colours measured against the real block surface in both themes; an AST check that no screen module holds a hex colour |

Both human checks are outstanding: `/Applications/daVIPA.app` held the
single-instance lock for the whole batch, so a source launch would have exited
silently. Run `./start-demo.sh`, or quit the packaged app and `./start.sh`.

## Adjacent issues found, not fixed

- The drag hit-test was written out by hand four times in `drag_schedule.py`.
  Factored into one `widget_contains_pointer` in `drag_schedule_support.py`
  rather than adding a fifth and sixth copy; the 38 existing drag-schedule
  tests cover the change. The pre-push sweep then found that its `Tests:` line
  named a test that did not exist anywhere, so the function this batch
  extracted to be shared had no direct coverage at all. Twelve tests now cover
  it, including the named one.
- `delete_action_item` raises on an item that holds a block:
  `time_blocks.item_id` references `action_items(id)` with no `ON DELETE`
  clause and foreign keys are on. Pre-existing, but this batch makes creating a
  block a single drag, so a latent crash becomes reachable in ordinary use.
  Flagged, not fixed, per global rule 10 — the fix is a schema decision, not a
  line. In `BACKLOG.md`.
- Seventeen below-medium items are recorded in `BACKLOG.md` — four deferred
  during the build, eight from the pre-push review passes, four from the
  re-sweep of the fix commits, and one adjacent issue found while proving
  those fixes.

## Final test counts

Collected counts, measured with `--collect-only` rather than counted by hand,
so the parametrised cases are included.

| File | Tests | Needs a display |
|---|---|---|
| `tests/test_time_block_schema.py` | 6 | no |
| `tests/test_time_block_layout.py` | 115 | no |
| `tests/test_time_block_crud.py` | 30 | no |
| `tests/test_plan_settings.py` | 26 | no |
| `tests/test_time_block_colors.py` | 6 | sets the appearance mode; builds no widget |
| `tests/test_drag_schedule_support.py` | 18 (12 new) | one builds a withdrawn Tk root |
| `tests/test_plan_screen.py` | 62 | real Tk; 5 need `mapped_windows` |
| **Total in these files** | **263** | 200 build no Tk widget |

257 of those 263 are new in this batch; the other six predate it. The
*builds no Tk widget* count is 263 less the 62 in `test_plan_screen.py` and the
one withdrawn-root test — measured by which modules construct a widget, not
by which can run headless, since all of them can.

Whole suite after the batch: 1691 behaviour tests and 212 meta.

## Pre-push review passes

| Pass | Lens | Result |
|---|---|---|
| `/code-review` | correctness, reuse, simplification | 5 findings: 1 high, 2 medium, 2 low |
| `learning-qa` | the failure-pattern catalogue (P1–P39) | 12 findings: 2 high, 1 medium-high, 3 medium, 6 below |
| `/security-review` | injection, secrets, path traversal, deserialization | run because the diff adds SQL; no HIGH or MEDIUM findings |
| `learning-qa` over the fix commits | the same catalogue, re-run on the least-reviewed code in the change | 8 findings: 0 high, 4 medium, 4 low |

Everything at medium severity or above was fixed in the same session with a
test, each proved by mutation. Everything below medium is recorded in
`BACKLOG.md` with the pass that found it and the reason it was deferred, per
the review-sweep budget in `CLAUDE.md`: a below-medium fix is new unreviewed
surface that buys none of the safety it costs.

Two of the sweep's findings were about the tests themselves rather than the
code, and both were corrected as such: one expectation encoded the inverse of
the design (that `load_blocks` persists derived times), and one atomicity test
passed against a version with no transaction at all, because its fixture raised
before anything had been written.

The re-sweep of the fix commits found that the second of those corrections was
itself fragile: its replacement fixture raised on the second *read* of a bounds
property, which identifies the second day only while `pack_day` reads that
property exactly once per call. It does — probed rather than assumed — but the
test now counts the per-day repacks instead, and a second test asserts the
first day really is written before the failure, which is the thing that makes
the atomicity assertion mean anything. Because that pass produced no
high-severity finding, the budget in `CLAUDE.md` ends the sweep there.

# Spec Coverage — the Plan screen as a 30-minute grid (2026-11-05)

Plan: [`docs/unused-docs/implementation_plan_2026-11-05_time_grid.md`](implementation_plan_2026-11-05_time_grid.md)

This replaces the **order** model recorded in the section above, which never
shipped: a planned day was a list whose clock times were re-derived on every
edit. A day is now a fixed grid of half hours, and a block stores **which box**
it is in, relative to Day Start. The rows that section marks
*superseded by the grid* are the criteria that went with the old model.

Every row's test was mutation-proved: the line it names deleted or inverted,
the test confirmed red, the verbatim original restored. 27 mutations, 27 reds.

| Spec ID | Criterion | Implementation | Test | Status |
|---|---|---|---|---|
| TG-M1.1 | `day_grid` yields one slot per half hour from Day Start to Day End inclusive of the last whole slot | `src/getmoredone/time_block_layout.py` (day_grid, Slot) | `tests/test_time_grid.py::test_tgm11_grid_covers_the_day_in_half_hours` | done |
| TG-M1.2 | Lunch slots are marked unavailable and are **not** omitted from the grid | `src/getmoredone/time_block_layout.py` (day_grid) | `tests/test_time_grid.py::test_tgm12_lunch_slots_are_marked_not_removed` | done |
| TG-M1.3 | A Day End that is not on a half hour yields no partial trailing slot | `src/getmoredone/time_block_layout.py` (day_grid) | `tests/test_time_grid.py::test_tgm13_a_ragged_day_end_yields_no_partial_slot` | done |
| TG-M2.1 | `slots_for_minutes` rounds up: 30→1, 45→2, 60→2, 1→1 | `src/getmoredone/time_block_layout.py` (slots_for_minutes, slot_span_of) | `tests/test_time_grid.py::test_tgm21_odd_lengths_round_up` | done |
| TG-M2.1a | The minutes a rounded-up block leaves spare in its last box are reported, not rounded away | `src/getmoredone/time_block_layout.py` (spare_minutes_in_last_slot), `screens/plan_blocks.py` (_build_block_chip) | `tests/test_time_grid.py::test_the_spare_minutes_of_the_last_box_are_what_the_task_leaves`, `::test_a_block_with_no_length_leaves_nothing_spare` | done |
| TG-M2.2 | **Adversarial (P7)** — a 2-slot block whose second slot is lunch is refused, not drawn across it | `src/getmoredone/time_block_layout.py` (can_place) | `tests/test_time_grid.py::test_tgm22_a_span_cannot_cross_lunch`, `::test_a_block_may_not_start_on_lunch_either` | done |
| TG-M2.3 | A refusal names its reason; every reason is a distinct named value | `src/getmoredone/time_block_layout.py` (SlotRefusal, SlotRefusedError, can_place) | `tests/test_time_grid.py::test_tgm23_each_refusal_has_its_own_reason` | done |
| TG-M2.4 | **Real scale (P9)** — a 9-hour day fully occupied: the next placement is refused, the placed ones are all returned | `src/getmoredone/time_block_layout.py` (can_place, slot_occupancy, MAX_BLOCKS_PER_SLOT) | `tests/test_time_grid.py::test_tgm24_a_full_day_refuses_the_next_one` | done |
| TG-M3.1 | **P2** — a block whose slot no longer exists is returned flagged, never dropped | `src/getmoredone/time_block_layout.py` (build_day_grid, DayGrid.outside) | `tests/test_time_grid.py::test_tgm31_a_block_with_no_box_is_surfaced`, `tests/test_time_grid.py::test_pdm142_a_block_whose_span_runs_past_midnight_is_surfaced`, `::test_a_never_placed_block_is_surfaced_rather_than_assumed_to_be_at_eight` | done |
| TG-M3.1a | A block sitting in a box lunch has since moved onto is surfaced too — a lunch box draws no tasks, so one left there would vanish | `src/getmoredone/time_block_layout.py` (build_day_grid) | `tests/test_time_grid.py::test_a_block_sitting_in_a_lunch_box_is_surfaced_not_hidden`, `::test_a_span_that_runs_through_lunch_is_surfaced_too` | done |
| TG-M3.1b | The "outside the day" group is **drawn**, and a settings change that creates one says so | `src/getmoredone/screens/plan_blocks.py` (build_outside_group), `screens/plan.py` (load_blocks, on_settings_saved) | `tests/test_plan_screen.py::test_tgm31_an_outside_block_is_drawn` | done |
| TG-M4.1 | Migration adds `slot_index`, is idempotent on a second run | `src/getmoredone/database.py` (initialize_schema + _run_migrations), `models.py` (TimeBlock.slot_index) | `tests/test_time_block_schema.py::test_tgm41_migration_adds_slot_index_idempotently` | done |
| TG-M4.1a | A fresh install gets the column from `CREATE TABLE` too, and it is nullable with no default so "never placed" stays representable | `src/getmoredone/database.py` (initialize_schema) | `tests/test_time_block_schema.py::test_a_fresh_database_has_slot_index_too`, `::test_slot_index_is_nullable_so_never_placed_is_representable` | done |
| TG-M4.2 | The day is indexed by `(block_date, slot_index, position)`, which is the order every read uses | `src/getmoredone/database.py` (_run_migrations, idx_blocks_date_slot) | `tests/test_time_block_schema.py::test_the_day_is_indexed_by_box` | done |
| TG-M5.1 | A row stored at `09:30` under an 08:00 Day Start adopts `slot_index` 3 | `src/getmoredone/db_manager.py` (adopt_legacy_day) | `tests/test_time_block_schema.py::test_tgm51_existing_times_map_to_slots` | done |
| TG-M5.2 | **Dirty state (P8)** — a row with an empty `start_time` adopts the first box that fits and does not raise; adopting twice changes nothing | `src/getmoredone/db_manager.py` (adopt_legacy_day) | `tests/test_time_block_schema.py::test_tgm52_a_timeless_row_migrates_by_position`, `::test_adopting_a_day_twice_changes_nothing_the_second_time` | done |
| TG-M5.3 | A readable start time goes on the box it names **or nowhere** — never slid to the nearest free box | `src/getmoredone/db_manager.py` (adopt_legacy_day) | `tests/test_time_block_schema.py::test_a_legacy_block_the_grid_cannot_hold_keeps_its_null`, `::test_a_legacy_block_before_day_start_keeps_its_null`, `::test_a_legacy_block_whose_own_box_is_full_keeps_its_null` | done |
| TG-M5.4 | The migration runs **only** against a day shape the settings file says was confirmed — not after an unreadable file, not on a file written before Day Settings existed, not on a value the app substituted, and not across a relaunch or a downgrade | `src/getmoredone/app_settings.py` (_day_shape_was_confirmed, load), `src/getmoredone/screens/plan.py` (_day_shape_is_the_users), `src/getmoredone/screens/plan_settings_dialog.py` (save) | `tests/test_plan_settings.py::test_a_settings_file_from_before_day_settings_is_not_a_confirmed_day`, `::test_a_build_that_dropped_the_field_is_not_confirmation`, `::test_a_confirmed_flag_without_the_values_it_describes_is_not_confirmation`, `::test_a_day_shape_the_user_confirmed_is_left_alone`, `::test_a_day_value_the_app_had_to_substitute_is_not_the_users`, `::test_a_lunch_the_app_had_to_clamp_is_not_the_users`, `::test_no_settings_file_is_not_a_confirmed_day`, `::test_a_guessed_day_shape_survives_a_relaunch`, `tests/test_plan_screen.py::test_adoption_does_not_run_on_a_file_from_before_day_settings`, `::test_adoption_does_not_run_on_a_guessed_day_start`, `::test_saving_day_settings_unblocks_adoption` | done |
| TG-M6.1 | Two blocks on one `slot_index` round-trip, ordered by `position` | `src/getmoredone/db_manager.py` (add_block_at, _settle_block_on_slot, get_time_blocks) | `tests/test_time_block_crud.py::test_tgm61_two_blocks_share_a_slot` | done |
| TG-M6.1a | `position` counts **within** a box, not across the day | `src/getmoredone/db_manager.py` (_next_position_in_slot) | `tests/test_time_block_crud.py::test_position_restarts_in_each_box` | done |
| TG-M6.2 | A write settles the box, the position and the derived times in one transaction; a refusal writes nothing | `src/getmoredone/db_manager.py` (add_block_at, place_block_at, set_block_length, _refuse_unless_it_fits) | `tests/test_time_block_crud.py::test_tgm62_a_failed_move_writes_nothing`, `::test_a_move_rewrites_the_times_with_the_slot`, `::test_a_block_can_be_nudged_inside_a_box_that_is_already_full` | done |
| TG-M6.3 | Every written row satisfies `end == start + planned_minutes` | `src/getmoredone/time_block_layout.py` (times_for_slot) | `tests/test_time_block_crud.py::test_tgm63_every_row_says_start_plus_duration`, `::test_a_resize_that_fits_rewrites_the_end_time` | done |
| TG-M6.4 | Day Start changing re-times every day with **no** write to `time_blocks` | `src/getmoredone/time_block_layout.py` (times_for_slot, day_grid) | `tests/test_time_block_crud.py::test_tgm64_a_day_start_change_writes_no_rows` | done at the layout layer; reversed at the dialog by PD-M14.4 (2026-11-13), which renumbers |
| TG-M6.4a | The same through the screen: `on_settings_saved` writes nothing and the grid re-times | `src/getmoredone/screens/plan.py` (on_settings_saved) | `tests/test_plan_screen.py::test_tgm64_the_settings_callback_writes_no_blocks` | done — narrowed by PD-M14.4 (2026-11-13): the dialog now renumbers; the callback still writes nothing |
| TG-M7.1 | Every slot in the grid is drawn, empty ones included | `src/getmoredone/screens/plan.py` (load_blocks), `screens/plan_blocks.py` (build_slot_row, build_empty_day_note) | `tests/test_plan_screen.py::test_tgm71_every_slot_is_drawn` | done |
| TG-M8.1 | A half-hour box is within 8px of its pane's width | `src/getmoredone/screens/plan_blocks.py` (build_slot_row, _configure_slot_columns) | `tests/test_plan_screen.py::test_tgm81_a_block_row_fills_its_pane` *(needs `mapped_windows`)* | done |
| TG-M8.2 | A box's title label is non-empty and mapped | `src/getmoredone/screens/plan_blocks.py` (_build_block_chip) | `tests/test_plan_screen.py::test_tgm82_a_block_row_shows_its_title` *(needs `mapped_windows`)* | done |
| ~~TG-M8.3~~ | **Dropped**, not implemented. The sliver bug it was written for does not reproduce, and `_aim_pointer_at`'s `max(1, …)` floor alters the aim only at widths 0 and 1 | — | — | not done — criterion withdrawn, with the measurement, in the plan's TG-M8 section |
| TG-M9.1 | Dropping an item on the 11:00 box creates a block at `slot_index` 6, not at the end of the day | `src/getmoredone/screens/plan.py` (slot_under_pointer, on_drag_release, block_item) | `tests/test_plan_screen.py::test_tgm91_a_drop_lands_on_the_slot_under_the_pointer` | done |
| TG-M9.2 | A drop on a lunch slot is refused, with the reason on the status line and nothing written | `src/getmoredone/screens/plan.py` (REFUSAL_TEXT, refusal_text, block_item) | `tests/test_plan_screen.py::test_tgm92_a_drop_on_lunch_is_refused_and_says_why` | done |
| TG-M9.3 | A release that lands on no box is a cancelled drag — never "the nearest box" | `src/getmoredone/screens/plan.py` (slot_under_pointer) | `tests/test_plan_screen.py::test_a_drop_that_lands_on_no_box_is_a_cancelled_drag` | done |
| TG-M10.1 | A second item dropped on a filled box joins it; both titles are drawn, and the box is drawn taller | `src/getmoredone/screens/plan_blocks.py` (build_slot_row, slot_row_height) | `tests/test_plan_screen.py::test_tgm101_two_tasks_share_a_box` | done |
| TG-M10.2 | The later boxes of a longer task are marked as continuations and say what they leave spare | `src/getmoredone/screens/plan_blocks.py` (_build_block_chip) | `tests/test_plan_screen.py::test_a_longer_task_marks_the_boxes_it_runs_through` | done |
| TG-M10.3 | A continuation chip carries no drag and no menu — the box a block starts in owns it | `src/getmoredone/screens/plan_blocks.py` (build_slot_row), `screens/plan.py` (load_blocks) | `tests/test_plan_screen.py::test_a_continuation_chip_carries_no_drag` | done |
| TG-M11.1 | A real press-and-release moves a block to the box it was dropped on | `src/getmoredone/screens/plan.py` (bind_block_handlers, on_drag_release, move_block_to_slot) | `tests/test_plan_screen.py::test_tgm111_a_real_drag_moves_a_block_between_slots` *(needs `mapped_windows`)* | done |
| TG-M11.2 | A resize that would not fit from where the block sits is refused and the block does not move | `src/getmoredone/db_manager.py` (set_block_length), `screens/plan.py` (set_block_minutes) | `tests/test_time_block_crud.py::test_tgm112_a_resize_that_does_not_fit_is_refused` | done |
| TG-M12.1 | A 45-minute item in a day reports 2 boxes, 1h 00m occupied, 45m planned — all three | `src/getmoredone/screens/plan.py` (update_day_summary, _clock) | `tests/test_plan_screen.py::test_tgm121_the_summary_separates_occupied_from_planned` | done |

## Human review required (not code-testable)

| Item | Why it cannot be a test | What is tested instead |
|---|---|---|
| Whether the grid *reads* as a day at full size — 18 boxes in the pane, the empty ones legible, the continuation chips distinguishable from the tasks that own them | Pixel judgement, not a predicate | TG-M8.1/8.2 in real geometry: a box fills its pane within 8px and its title label is mapped and wider than a pixel. TG-M10.1 asserts a shared box is drawn taller than a single one |
| Whether macOS delivers right-click as `<Button-3>` or `<Button-2>` on this machine | The OS decides, not the app | Both stay bound, asserted from the screen's own `RIGHT_CLICK_SEQUENCES`, and a real `<Button-3>` on a real chip is asserted to open a menu |
| Whether dragging a chip between boxes *feels* right — the hover outline, the grab target on a 30px chip | Subjective, and a function of real pointer travel | TG-M11.1 and the item-drop test generate real `<ButtonPress-1>`/`<B1-Motion>`/`<ButtonRelease-1>` at real widgets and assert the stored box |

### Walked on screen, 2026-11-06 (`./start-demo.sh`)

- **Right-click** — **done.** A real right-click on a placed chip opened the
  menu: 15 / 30 (default) / 45 / 60 / 90 minutes, Custom…, Delete block.
- **Does the grid read as a day** — **no, and the test that said it did was
  wrong.** At full size all 18 boxes fit one view with lunch shaded, but every
  placed task rendered as a bare 4px stripe: no title, no duration, no depth
  bars. TG-M8.1 and TG-M8.2 passed throughout, because a title laid out below
  the box it is clipped to is still full-width and still `winfo_ismapped()`.
  Cause and fix in
  `docs/unused-docs/implementation_plan_2026-11-06_plan_box_appearance.md` (PB-M2); the
  gap in the two tests is closed by PB-M2.1, which measures the title's
  position inside the box rather than its width.
- **Does a drag feel right** — still outstanding, and now overtaken: PB-M5
  sizes a box from the Drag Schedule box-height setting, so what a 30px chip
  felt like is no longer the question. To be re-walked once PB-M5 is on screen.

### Walked on screen, 2026-11-06, after PB-M6 / PB-M7 (`./start-demo.sh`)

The demo relaunched on the committed code, `drag_schedule_box_height_px = 30`.

- **PB-M6.2, no priority value on a row** — **done.** No score on any of the
  five rows.
- **PB-M6.3, the work-block length under the depth bars** — **done, and since
  superseded by PD-M1.2.** `30m` / `60m` sat directly beneath the three-bar
  stack, right-aligned with it. What the walk did not ask was whether a day box
  puts it there, and it does not: it writes the length beside the bars at the
  right-hand end of the task's one line. The length moved there with PD-M1.
- **PB-M7, the continuation** — **done.** The 10:30 box of the 60-minute
  "Review project proposal" carries the same fill and the same stripe as its
  10:00 box, with the `↳` prefix and `same task` on the right.
- **PB-M6.1, a row the height of the space it takes** — **done, and only
  visible above the floor.** At a box height of 30 a one-box row is 67px and a
  two-box row 70, so the difference is 3px and the demo's own setting hides the
  thing the criterion is about. Set to 86 the left pane shows it plainly: the
  60-minute item is exactly twice the height of each 30-minute item, with its
  text at the top and the slack at the bottom. (This bullet said "its two lines
  of text" until 2026-11-09. The bullet three above it records PD-M1 moving the
  length onto the task's one line, so the two readings contradicted each other
  in one document — found by the cold pass over the CIG batch.)
- **A saved box height did nothing until the next launch** — **found here, and
  fixed.** This is what the walk was for: three review passes and a green suite
  had not touched it, because every test builds a screen from an object it was
  handed. See the Fixed entry in `CHANGELOG.md` and
  `tests/test_plan_settings.py::test_a_saved_box_height_reaches_the_running_app`.
- **Does a drag feel right** — still outstanding. PB-M5 and PB-M6 have changed
  what a chip and a row are, and no drag was performed in this walk.

A source launch exits silently with status 0 while `/Applications/daVIPA.app`
holds the single-instance lock, so use `./start-demo.sh`, or quit the packaged
app and `./start.sh`.

## Adjacent issues found, not fixed

- `PIXELS_PER_MINUTE` and `MIN_BLOCK_HEIGHT_PX` became unreachable with
  `block_height`. Deleted in this batch rather than flagged, since they are
  this change's own orphans and nothing outside `time_block_layout.py` read
  them.
- Three `Tests:` docstring lines named tests that no longer exist, found by
  `tests/test_traceability_refs.py` rather than by review. Repointed in this
  batch. The meta test is the only thing that catches this class, and it caught
  it on the full-suite run, not on the touched files.
- The four items deferred from the time-block rebuild in `BACKLOG.md` are
  unchanged by the grid, except that *"No way to move a block to another day"*
  is now the only way to re-plan work for tomorrow, since a drag within a day
  moves it between boxes.


---

# Spec Coverage — Plan box appearance (2026-11-06)

Plan: [`docs/unused-docs/implementation_plan_2026-11-06_plan_box_appearance.md`](implementation_plan_2026-11-06_plan_box_appearance.md)

Seven changes asked for against the running demo: five after the first
walkthrough, two more after those five were on screen. All tests are in
`tests/test_plan_screen.py` unless named otherwise.

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| PB-M1.1 | `priority_stripe_colors()` returns all five bands in both themes | `src/getmoredone/theme.py` (priority_stripe_colors) | `tests/test_time_block_colors.py::test_pbm11_stripe_colors_cover_every_band` | done |
| PB-M1.2 | Every stripe colour clears 3:1 on `surface_subtle`, both themes | `src/getmoredone/theme.py` (priority_stripe_colors) | `tests/test_time_block_colors.py::test_pbm12_stripe_colors_meet_the_non_text_contrast_bar` | done |
| PB-M1.2 | `priority_band_colors()` is unchanged and still clears 4.5:1 wherever a band sits behind text | `src/getmoredone/theme.py` (priority_band_colors) | `tests/test_time_block_colors.py::test_tbm122_band_colors_meet_contrast_in_both_themes` | done — pre-existing test, carried |
| PB-M1.3 | Every light-theme stripe colour is brighter than the text-safe band of the same name, by relative luminance rather than by eye | `src/getmoredone/theme.py` (priority_stripe_colors) | `tests/test_time_block_colors.py::test_pbm13_stripe_colors_are_brighter_than_the_text_safe_set`, `::test_pbm13_the_dark_stripe_table_is_the_band_table` | done |
| PB-M1.4 | An item row's stripe comes from the brighter table | `src/getmoredone/screens/plan_blocks.py` (stripe_for_item) | `::test_pbm1_an_item_rows_stripe_uses_the_brighter_table` *(pins the appearance mode)* | done — added in the sweep; the criterion was not in the plan |
| PB-M2.1 | A chip's title label lies wholly inside the box it is drawn in | `src/getmoredone/screens/plan_blocks.py` (STRIPE_MIN_HEIGHT_PX, _build_block_chip) | `::test_a_task_chips_title_is_inside_the_box_it_is_drawn_in` *(needs `mapped_windows`; labelled TG-M8.3 in its docstring, written before this plan)* | done |
| PB-M2.2 | An item row is no taller than its two lines of text | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `::test_an_item_row_lays_out_at_the_height_it_asks_for` | superseded by PB-M6.1 — a row is now a multiple of the box height on purpose. The test was rewritten to assert the row lays out at the height it *asks for* rather than at its text's height |
| PB-M3.1 | A chip for an item with depth renders three bars, all inside the box | `src/getmoredone/screens/plan_blocks.py` (_build_block_chip, DepthBarStack) | `::test_pbm31_the_depth_bars_are_inside_the_box` *(needs `mapped_windows`)* | done |
| PB-M4.1 | Every fill tint carries legible text under the colour `pick_text_color` picks for it, both themes | `src/getmoredone/theme.py` (priority_fill_colors, pick_text_color) | `tests/test_time_block_colors.py::test_pbm41_pick_text_color_is_not_what_makes_a_fill_legible`, `::test_pbm41_a_chips_title_is_coloured_for_the_shade_behind_it` | done |
| PB-M4.2 | Every stripe clears 3:1 against its own band's fill tint, both themes | `src/getmoredone/theme.py` (priority_stripe_colors, priority_fill_colors) | `tests/test_time_block_colors.py::test_pbm42_a_stripe_is_visible_on_its_own_fill` | done |
| PB-M4.3 | A chip for a critical item is filled with the critical tint and not `surface_subtle`; padding is left unshaded | `src/getmoredone/screens/plan_blocks.py` (fill_for_item, _build_block_chip) | `::test_pbm43_a_chip_is_filled_by_its_priority` *(pins the appearance mode)* | done |
| PB-M5.1 | `slot_row_height(1, chip_height=86)` is 90; the no-argument form is unchanged | `src/getmoredone/time_block_layout.py` (slot_row_height) | `::test_pbm51_box_height_follows_the_setting` | done |
| PB-M5.2 | A box built with `drag_schedule_box_height_px = 120` is taller than one at the default | `src/getmoredone/screens/plan.py` (box_height), `plan_blocks.py` (build_slot_row) | `::test_pbm52_the_setting_reaches_the_rendered_box` | done |
| PB-M5.3 | An unusable setting (0, negative, non-numeric) falls back to the constant | `src/getmoredone/screens/plan.py` (_positive_setting) | `::test_pbm53_an_unusable_box_height_falls_back` | done |
| PB-M5.4 | The chip's title column requests the Drag Schedule title width | `src/getmoredone/screens/plan.py` (box_title_width), `plan_blocks.py` (_build_block_chip) | `::test_pbm54_the_title_column_follows_the_drag_schedule_width` | done |
| PB-M5.5 | A block outside the day is sized by the same two settings as one in a box | `src/getmoredone/screens/plan_blocks.py` (build_outside_group), `plan.py` (load_blocks) | `::test_pbm55_an_outside_block_is_sized_like_one_in_a_box`, `::test_pbm55_the_settings_reach_the_outside_group_on_screen` | done |
| PB-M5.6 | A box height below one line of text is raised to the 30px floor; a usable value is not floored | `src/getmoredone/screens/plan.py` (_positive_setting, box_height) | `::test_pbm56_a_box_height_below_one_line_of_text_is_raised`, `::test_pbm56_a_usable_box_height_is_not_floored` | done |
| PB-M5.7 | A box height saved in Settings reaches the running app, without a relaunch; a refused write does not, including a refusal after a save that succeeded | `src/getmoredone/screens/settings.py` (`_hand_settings_to_app`, both callers) | `tests/test_plan_settings.py::test_a_saved_box_height_reaches_the_running_app`, `::test_a_refused_write_does_not_hand_the_app_the_unsaved_object`, `::test_a_refused_write_after_a_saved_one_does_not_reach_the_app` | done — found by the walk, the leak by the cold sweep |
| PB-M6.1 | An item row's requested height is the space the day gives those boxes — 30/45/60/90/120 minutes give 90/182/182/274/366px at a box height of 86, asserted as literals, not as an expression over the module's own constants | `src/getmoredone/screens/plan_blocks.py` (item_row_height, SLOT_ROW_GAP_PX) | `::test_pbm61_an_item_row_is_the_height_the_day_would_give_it` | done |
| PB-M6.1 | The row equals the span of the real boxes holding the task, measured from the first box's top edge to the last box's bottom edge on screen | `src/getmoredone/screens/plan_blocks.py` (item_row_height, slot_row_height) | `::test_pbm61_a_row_is_as_tall_as_the_boxes_beside_it` *(needs `mapped_windows`)* | done |
| PB-M6.1 | A row is never shorter than its own text, and at every box height the setting allows it is exactly the day's own height. *The criterion was written for the two-line design: two lines of text, a floor of 63px and then 62, and "from a box height of 62 up". PD-M1.5 made the blocked marker a glyph on one line, and the floor is now `ITEM_ROW_MIN_HEIGHT_PX = 33`, reached only at a box height no setting can produce. The cited test asserts the relationship at the lowest allowed box height and at 86, not a threshold.* | `src/getmoredone/screens/plan_blocks.py` (ITEM_ROW_MIN_HEIGHT_PX) | `tests/test_plan_screen.py::test_pbm61_a_row_is_the_days_own_height_at_every_usable_box_height` (planned as `test_pbm61_a_row_too_short_for_its_text_keeps_its_text`) | done |
| PB-M6.1 | The floor is the height the row's own grid asks for, measured off the widgets rather than restated as a number | `src/getmoredone/screens/plan_blocks.py` (ITEM_ROW_MIN_HEIGHT_PX) | `::test_pbm61_the_floor_is_what_the_rows_own_grid_asks_for` | done |
| PB-M6.1 | Every child of the row is drawn inside it and none is collapsed, at the floor and above it | `src/getmoredone/screens/plan_blocks.py` (build_item_row, grid_rowconfigure) | `::test_pbm61_every_line_of_a_row_is_drawn_inside_it` *(needs `mapped_windows`)* | done |
| PB-M6.1 | A tall row keeps its text at the top of the row, with the slack below it, instead of centring the title in the slack | `src/getmoredone/screens/plan_blocks.py` (build_item_row, grid_rowconfigure) | `::test_pbm61_a_tall_row_keeps_its_slack_below_its_text` *(needs `mapped_windows`)* | done — criterion text and test name both rewritten by CIG-M3.1, 2026-11-09. The old wording said "keeps its two lines together", which PD-M1 had already falsified: the length moved onto the task's one line, so there is one line of text and not two. The traceability guard could not catch the dead `::name`, which is `CIG-A9` |
| PB-M6.1 | The screen passes the setting it draws the day with, read off the rendered row | `src/getmoredone/screens/plan.py` (load_blocks → build_item_row) | `::test_pbm61_the_item_row_height_comes_from_the_setting` | done |
| PB-M6.1 | The row lays out at the height it asks for, against its own text | `src/getmoredone/screens/plan_blocks.py` (build_item_row, grid_propagate) | `::test_an_item_row_lays_out_at_the_height_it_asks_for` *(needs `mapped_windows`)* | done |
| PB-M6.2 | No label on an item row carries the priority score, in any form | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `::test_pbm62_an_item_row_does_not_print_its_priority_score` | done |
| PB-M6.3 | The work-block length sits in the depth bars' column and on a later grid row | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | *(test replaced by `::test_pdm12_the_length_sits_beside_the_depth_bars`)* | superseded by PD-M1.2 — a box writes the length beside the bars, not under them, so mirroring a box properly moved it |
| PB-M7.1 | A continuation chip's fill is the task's fill and its stripe is the task's stripe | `src/getmoredone/screens/plan_blocks.py` (_build_block_chip) | `::test_pbm71_a_continuation_box_is_the_colour_of_its_task` | done |
| PB-M7.2 | A continuation chip still carries the `↳` and names its task | `src/getmoredone/screens/plan_blocks.py` (_build_block_chip) | `::test_pbm71_a_continuation_box_keeps_its_arrow` | done |
| PD-M4.1 | Buffer, break and lunch resolve to one colour, in both appearance modes — asserted as an exact count of distinct values, not as two pairwise equalities | `src/getmoredone/theme.py` (block_type_colors) | `tests/test_time_block_colors.py::test_pdm41_padding_and_lunch_share_one_colour` | done |
| PD-M4.2 | A rendered break, buffer and lunch all draw their stripe in that one colour — lunch had no stripe at all before, so it had no colour to share | `src/getmoredone/screens/plan_blocks.py` (_build_lunch_chip, _build_block_chip) | `tests/test_plan_screen.py::test_pdm42_break_buffer_and_lunch_render_in_the_shared_colour` | done |
| PD-M4.3 | The shared colour meets contrast in both modes | `src/getmoredone/theme.py` (block_type_colors) | `tests/test_time_block_colors.py::test_block_type_colors_meet_contrast_in_both_themes` | done — no new test: that test already walks every key, so the shared value is covered by it |
| PD-M6.1 | A box whose task is completed draws a check, in a column of its own left of the time | `src/getmoredone/screens/plan_blocks.py` (build_slot_row, _configure_slot_columns, SLOT_CHECK_WIDTH_PX, item_is_complete, slot_is_complete) | `tests/test_plan_screen.py::test_pdm61_a_completed_task_shows_a_check_left_of_the_time` | done |
| PD-M6.2 | An open task draws no check | `src/getmoredone/screens/plan_blocks.py` (slot_is_complete) | `::test_pdm62_an_open_task_shows_no_check` | done |
| PD-M6.2 | A box holding one finished and one open task draws no check | `src/getmoredone/screens/plan_blocks.py` (slot_is_complete) | `::test_pdm63_a_box_with_one_task_still_open_shows_no_check` | done |
| PD-M6.3 | The check's colour is the theme's success token, not a literal | `src/getmoredone/screens/plan_blocks.py` (status_text_color) | `::test_pdm61_a_completed_task_shows_a_check_left_of_the_time` (second assertion) | done — the plan said `semantic_colors()["success"]`, which does not exist; `status_text_color("success")` is the token that does |
| PD-M6.4 | A continuation box of a completed task shows the check too — the box is spent either way | `src/getmoredone/screens/plan_blocks.py` (slot_is_complete, over `continued`) | `::test_pdm64_a_continuation_of_a_completed_task_shows_the_check` | done |
| PD-M6.5 | A block whose item has been deleted draws no check and does not raise | `src/getmoredone/screens/plan_blocks.py` (item_is_complete) | `::test_pdm65_a_block_whose_item_is_gone_draws_no_check` | done |
| PD-M6.5 | Padding in the box neither claims a check on its own nor withholds one from a finished task beside it | `src/getmoredone/screens/plan_blocks.py` (slot_is_complete, the `BlockType.ITEM` filter) | `::test_pdm66_a_break_in_the_box_does_not_hold_it_open` | done — added after the first version of this test put the break in a box alone, where a mutation removing the filter stayed green |
| PD-M1.1 | An item row's first line is the chip's four columns in the chip's order at the chip's widths — stripe, title, depth bars, length — read off a real chip rather than restated | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `::test_pdm11_the_item_row_uses_the_chips_column_order` | done |
| PD-M1.1 | The live Drag Schedule title width reaches the left pane, not only the day | `src/getmoredone/screens/plan.py` (load_blocks → build_item_row), `plan_blocks.py` (title_width) | `::test_pdm15_an_item_rows_title_column_follows_the_same_setting` | done |
| PD-M1.2 | The length is on the bars' own grid row, in the next column along | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `::test_pdm12_the_length_sits_beside_the_depth_bars` | done — replaces PB-M6.3 |
| PD-M1.3 | The row is still `item_row_height(span, box_height)` tall, and the floor is still what its own grid asks for (66px now, 67 before the length moved off the second line) | `src/getmoredone/screens/plan_blocks.py` (item_row_height, ITEM_ROW_MIN_HEIGHT_PX) | `::test_pbm61_an_item_row_is_the_height_the_day_would_give_it`, `::test_pbm61_the_floor_is_what_the_rows_own_grid_asks_for` | done — the existing tests, unchanged in substance; the floor change showed up as a failing measurement |
| PD-M1.4 | Every part of the rebuilt row is drawn inside it horizontally, at the real items-column width — four columns on one line make width the risk the two-line row did not have | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `::test_pdm13_every_line_of_the_rebuilt_row_is_drawn_inside_it` *(needs `mapped_windows`)* | done |
| PD-M1.5 | The depth word and the `already blocked` words are both off the row, which is one line. *As written, the criterion kept `already blocked` on a second line; the cited test asserts the opposite — `"blocked"` appears in no text and the row has one line — because PD-S4 replaced the words with a glyph. The wording here is the older design, kept so the row still says what was asked for.* | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `tests/test_plan_screen.py::test_pdm14_the_blocked_marker_is_a_glyph_left_of_the_depth_bars` (replacing `test_pdm14_the_second_line_is_the_blocked_marker_alone`, deleted with the second line) | done |
| PD-M1.6 | The bar stack takes the title's own vertical justification -- no `n` or `s` in its sticky, and the bars fill the stack with no slack at either end | `src/getmoredone/screens/plan_blocks.py` (build_item_row, DepthBarStack) | `tests/test_plan_screen.py::test_pdm16_the_depth_bars_are_justified_like_the_text_on_the_line` | done — three versions, each reported from the screen: `n` floated the stack above the title, `s` sat it under the baseline, no sticky centres it as the label beside it is centred. Measured on the bars rather than on the frame around them, because a frame centres whatever is inside it and a frame-level assertion could not see the trailing gap -- the mutation gate caught that one green |
| PD-M2.1 | A drag of the grip moves the items column by the pointer's delta from the press, both directions | `src/getmoredone/screens/plan.py` (create_divider, on_divider_press/motion) | `::test_pdm21_dragging_the_grip_changes_the_items_column` | done |
| PD-M2.2 | Neither pane can be dragged shut: the items column stops at what one of its rows needs, the day at what one day row needs | `src/getmoredone/screens/plan.py` (items_width_floor, day_width_floor, _clamp_items_width) | `::test_pdm22_the_items_pane_cannot_be_dragged_shut`, `::test_pdm22_the_day_pane_cannot_be_dragged_shut` *(needs `mapped_windows`)* | done The cold sweep added `tests/test_plan_screen.py::test_pdm22_a_narrow_window_takes_the_width_from_the_items_pane`: the clamp ran only while the grip was held, so the window's own size could squeeze the day pane past its floor. |
| PD-M2.3 | Motion writes nothing; release writes once, counted, at the position it was released at; a motion or release that followed no press does nothing | `src/getmoredone/screens/plan.py` (on_divider_motion, on_divider_release) | `::test_pdm23_the_file_is_written_once_on_release_not_per_motion`, `::test_pdm23_a_motion_or_release_without_a_press_does_nothing` | done — the second test and the release-past-the-last-motion drag both came out of the mutation gate, which found the `_divider_from_x is None` guard and the release's own event unprovable as first written |
| PD-M2.4 | A refused write puts the width back on the app's own settings object and on the column, and says so on screen (P41) | `src/getmoredone/screens/plan.py` (on_divider_release) | `::test_pdm24_a_refused_write_leaves_the_old_width` | done |
| PD-M2.5 | The dragged width is on disk, read back with `AppSettings.load()` rather than off the object the drag mutated | `src/getmoredone/screens/plan.py` (on_divider_release) | `::test_pdm25_the_dragged_width_survives_a_rebuild` | done |
| PD-M2.6 | The grip writes the field the Settings entry is built from, so the two surfaces are one value | `src/getmoredone/screens/plan.py` (on_divider_release), `settings.py` (plan_items_col_width_var) | `::test_pdm26_the_grip_and_the_settings_field_are_one_value`, `::test_the_items_column_is_the_width_the_setting_asks_for` | done |
| PD-M2.7 | The items column is never narrower than one of its own rows, by setting, by fallback or by drag | `src/getmoredone/screens/plan.py` (items_col_width, _positive_setting) | `::test_an_unusable_items_column_width_falls_back_rather_than_collapsing`, `::test_pdm13_every_line_of_the_rebuilt_row_is_drawn_inside_it` | done — unplanned: a defect PD-M1 shipped, found while putting a number on the clamp. The 220px title-column default made a row 306px wide inside a 256px pane and the length label was laid out off the right edge, invisible, while `::test_pdm13` was green on the 80px *fallback* width it chose for itself |
| PD-M2.8 | The gap between the panes is 15px and all of it is grip | `src/getmoredone/screens/plan.py` (PLAN_DIVIDER_WIDTH_PX, PLAN_PANE_EDGE_PAD_PX, create_items_pane, create_day_pane) | `::test_pdm28_the_grip_is_the_whole_gap_between_the_panes` | done |
| PD-M2.9 | Both floors are measured against the window less `PLAN_PANE_CHROME_PX` — the grip and the two edge pads | `src/getmoredone/screens/plan.py` (_clamp_items_width) | `::test_pdm29_the_clamp_leaves_room_for_the_grip_and_the_edges` | done — four existing tests moved their patched window width up by the chrome: the behaviour changed intentionally, and a window of both floors plus 40 no longer holds 40px of slack |
| PD-M3.1 | Every item that fits is blocked, in list order, at the earliest box with nothing in it; a multi-box task takes its own boxes and the next item starts after them | `src/getmoredone/screens/plan.py` (autoload_day, first_clear_slot) | `::test_pdm31_autoload_fills_in_list_order`, `::test_pdm31_autoload_gives_a_long_task_its_own_boxes`, `::test_pdm31_a_long_task_does_not_land_on_a_later_occupied_box` | done — the plan said `first_free_slot`, the earliest box that is not *full*; a box holds four tasks, so that would have stacked four items at 08:00. Corrected to `first_clear_slot`, with the reason recorded in the plan |
| PD-M3.2 | An item already blocked today is skipped, not blocked twice | `src/getmoredone/screens/plan.py` (autoload_day) | `::test_pdm32_autoload_skips_an_item_already_blocked` | done |
| PD-M3.3 | Existing blocks are not moved, resized or deleted | `src/getmoredone/screens/plan.py` (autoload_day — `add_block_at` is the only write it makes) | `::test_pdm33_autoload_leaves_existing_blocks_untouched` | done |
| PD-M3.4 | Nothing is placed across lunch or past Day End | `src/getmoredone/screens/plan.py` (first_clear_slot, through `can_place`) | `::test_pdm34_autoload_does_not_straddle_lunch`, `::test_pdm34_autoload_does_not_run_past_the_day_end` | done |
| PD-M3.5 | The status line reports blocked / did not fit / already blocked, all three (P2) | `src/getmoredone/screens/plan.py` (autoload_day) | `::test_pdm35_autoload_reports_all_three_counts` | done The cold sweep added `tests/test_plan_screen.py::test_pdm35_the_counts_cover_the_whole_list_not_just_the_rows_shown` and `::test_pdm35_an_uncapped_run_does_not_mention_the_cap`: the counts were taken against the 60-row cap rather than the list, so items past it were in none of them. |
| PD-M3.6 | On a day with no room, nothing is written and the status says so, in the warning colour | `src/getmoredone/screens/plan.py` (autoload_day) | `::test_pdm36_a_full_day_writes_nothing` | done |
| PD-M3.7 | A refusal part-way rolls the whole run back, and the report says how far it got | `src/getmoredone/screens/plan.py` (autoload_day), `db_manager.transaction` | `::test_pdm37_autoload_is_one_transaction` | done — in `test_plan_screen.py` rather than `test_time_block_crud.py` as planned: `autoload_day` is a screen method and the rollback is only reachable through it |
| PD-M3.8 | Not offered on a non-working day — the `_require_block_day` refusal | `src/getmoredone/screens/plan.py` (autoload_day) | `::test_pdm38_autoload_refuses_a_non_working_day` | done |
| PD-M3.9 | A day with no items says so, not "no room" | `src/getmoredone/screens/plan.py` (autoload_day) | `::test_pdm3_autoload_on_an_empty_list_says_so` | done — unplanned: two different facts about the day, and one sentence for both would hide which one it is |
| PD-M5.1 | A virtual box is drawn above the first slot and below the last, every redraw, on an empty day too | `src/getmoredone/screens/plan_blocks.py` (build_virtual_slot_row), `plan.py` (load_blocks) | `::test_pdm51_a_virtual_box_sits_at_each_end`, `::test_pdm51_the_virtual_boxes_survive_a_redraw_with_blocks_on_the_day`, `::test_pdm51_a_virtual_box_says_which_end_it_is`, `::test_pdm51_a_virtual_box_is_not_a_slot` | done |
| PD-M5.2 | A drop on the top box moves Day Start back by the item's span and blocks it there | **withdrawn** — PD-M14 made the day's hours a template, so a drop on the top box no longer touches the bound; the plan's withdrawn-criteria table names this row (`docs/unused-docs/implementation_plan_2026-11-08_day_hours_are_a_template.md`) | the named tests were deleted with the criterion and are among the dead bare names `BACKLOG.md` PDT-A1 lists. What holds now is asserted by `tests/test_plan_screen.py::test_pdm141_a_drop_on_earlier_writes_no_settings` | **withdrawn** |
| PD-M5.3 | A drop on the bottom box moves Day End forward by the span and blocks it there | **withdrawn** — PD-M14 made the day's hours a template, so a drop on the last box no longer touches the bound; the plan's withdrawn-criteria table names this row (`docs/unused-docs/implementation_plan_2026-11-08_day_hours_are_a_template.md`) | **one** of the two tests named here was deleted with the criterion — `test_pdm53_a_drop_below_moves_day_end_forward`, one of the dead bare names `BACKLOG.md` PDT-A1 lists. `tests/test_plan_screen.py::test_pdm53_a_drop_below_does_not_renumber_the_day` is **live and strengthened**, not deleted: do not remove it. What holds now for this end is asserted by `tests/test_plan_screen.py::test_pdm141_a_drop_on_later_writes_no_settings` | **withdrawn** |
| PD-M5.4 | Extending does **not** clear `plan_day_shape_unconfirmed`, and does not raise it either | `src/getmoredone/screens/plan.py` (extend_day_for — by not touching the flag; `AppSettings.save` does not write it) | `tests/test_plan_settings.py::test_pdm54_extending_the_day_is_not_confirming_it`, `::test_pdm54_an_already_confirmed_day_stays_confirmed` | done — the first version snapshotted the flag and restored it on the failure path; the mutation gate showed that line could never change anything, because no path here sets it, so it was removed rather than left as a line no test can fail on |
| PD-M5.5 | Every existing block keeps its clock time when either bound moves | `screens/plan.py` (extend_day_for) — **not** `db_manager.py` (shift_all_slots), which this row used to name: under PD-M14.1 nothing is renumbered because nothing moves, and `shift_all_slots` has no production caller (PD-M14.4, which would have called it, was not built) | `tests/test_time_block_crud.py::test_pdm55_blocks_keep_their_times_when_the_day_grows`, `::test_pdm55_a_shift_of_zero_writes_nothing`, `::test_pdm55_a_block_outside_the_grid_is_not_given_a_box`, `::test_pdm55_every_date_is_renumbered_not_only_the_one_on_screen`, and `tests/test_plan_screen.py::test_pdm141_existing_blocks_keep_their_box_and_their_time`, `tests/test_plan_screen.py::test_pdm141_a_drop_leaves_every_other_date_alone` | done — in `test_time_block_crud.py` rather than `test_time_block_layout.py` as planned, because keeping the time turned out to need a *write*, not arithmetic: a block is stored by its box index, so moving Day Start back without renumbering slides the whole day earlier. The cold sweep then found that "every existing block" was being read as "every block on the date dropped on": Day Start is a single setting, so the renumber had to cover every date, and the test that asserted otherwise had pinned the defect. **That reasoning was PD-M5's and is no longer how the criterion is kept.** Under PD-M14.1 a drop writes one block and no hours, so nothing moves and nothing is renumbered; the criterion holds without a renumber at all. The four `::test_pdm55_*` tests above still exercise `shift_all_slots` directly and are green, but they are now unit tests of a function no production path calls — PD-M14.4, which would have called it, was not built. The two `::test_pdm141_*` tests are what hold this criterion on the live path |
| PD-M5.6 | A refused settings write leaves the day, the grid and the app as they were, and says so (P41) | **withdrawn** — `extend_day_for` no longer refuses a write, and `_DayNotWritten` was deleted with `extended_day_bound` when PD-M14 made the day's hours a template; see `docs/unused-docs/changes/2026-11-08-day-hours-are-a-template-wip.md` | both named tests (`test_pdm56_a_refused_write_leaves_the_day_unchanged`, `test_pdm56_a_refused_write_is_not_reported_as_a_longer_day`) were deleted with the criterion; they are two of the dead bare names `BACKLOG.md` PDT-A1 lists | **withdrawn** |
| PD-M5.7 | The virtual boxes are not droppable for a *block* drag — a block cannot invent a half hour | `src/getmoredone/screens/plan.py` (on_drag_release) | `::test_pdm57_a_block_drag_onto_a_virtual_box_is_refused` | done |
| PD-M5.8 | Midnight is the floor and the ceiling: the day cannot be extended past either | `src/getmoredone/time_block_layout.py` (`extended_span`, which replaced the PD-M5 `extended_day_bound`; `LAST_DAY_END_MINUTES`) | `tests/test_time_block_layout.py::test_pdm146_neither_end_can_leave_the_date`, `tests/test_time_block_layout.py::test_pdm146_the_ceiling_is_the_last_box_that_ends_at_a_real_time`, `tests/test_time_block_layout.py::test_pdm141_the_span_grows_at_the_end_that_was_dropped_on`, and `tests/test_plan_screen.py::test_pdm146_both_ends_refuse_at_midnight_and_say_which` | done — the ceiling is a Day End of **23:30**, not 24:00: a box running 23:30–24:00 would need a Day End that is not a time of day. Refused rather than clamped, because a clamped bound makes fewer boxes than the item needs |
| PD-M5.9 | A real box always wins over a virtual one, so a box flush against the Earlier box still gets its own drops | `src/getmoredone/screens/plan.py` (on_drag_release — the order of the branches) | `::test_pdm5_a_real_box_wins_over_a_virtual_one` | done — unplanned. The first version computed the edge only when no box had matched, which made the two guards mutually exclusive by construction: the precedence could not be got wrong, so this test could not fail. Both are now read and the branch order is the whole of the rule |
| PD-M5.10 | The drop gesture itself routes to the right end, not only the method | `src/getmoredone/screens/plan.py` (on_drag_release, virtual_under_pointer) | `::test_pdm5_an_item_drag_onto_a_virtual_box_extends_the_day`, `::test_pdm5_a_drop_in_the_day_but_on_no_box_still_does_nothing` | done — unplanned; without the first, the extension is only reachable by calling `extend_day_for`. The second came out of the mutation gate: a release that hit neither box returning an end of the day instead of `None` passed everything else, and would have lengthened the day for a drop on the heading |
| PD-M5.11 | Extending is refused on a non-working day, like every other write on this screen | `src/getmoredone/screens/plan.py` (extend_day_for — `_require_block_day`) | *(test deleted — see `::test_pdm131_a_drop_on_an_end_of_a_non_work_day_extends_the_day`)* | superseded — withdrawn by PD-M13.1 |
| PD-M7.1 | A write onto a day outside the weekday list asks first, naming the date and the days the week allows | `src/getmoredone/screens/plan.py` (_require_block_day) | `tests/test_plan_screen.py::test_pdm132_a_button_still_asks_on_a_non_work_day` | done — narrowed by PD-M13.1 to the gestures that come from a button; a drop warns in the status line instead, because no modal can be raised from a drag release on macOS |
| PD-M7.2 | Yes writes the block | `src/getmoredone/screens/plan.py` (_require_block_day) | `::test_pdm132_a_button_still_asks_on_a_non_work_day` (second half) | done |
| PD-M7.3 | No writes nothing and leaves the refusal's own sentence, weekday list included | `src/getmoredone/screens/plan.py` (_require_block_day) | `::test_pdm132_answering_no_writes_nothing` | done — no patching: conftest's recorder answers `askyesno` False already |
| PD-M7.4 | Asked once per date, not once per drop; the answer is held on the screen only | `src/getmoredone/screens/plan.py` (_work_anyway) | `::test_pdm132_the_question_is_asked_once_per_date` | done |
| PD-M7.5 | A day inside the weekday list asks nothing, and is told nothing | `src/getmoredone/screens/plan.py` (_require_block_day) | `::test_pdm7_a_work_day_says_nothing` | done — renamed with PD-M13.3, which gave the non-work-day paths a note a work day must not see. This is the test that found the `messageboxes` fixture leaking dialogs between tests |
| PD-M8.1 | A header button labelled Clear Day calls `clear_day`, and is not the primary colour AutoLoad uses | `src/getmoredone/screens/plan.py` (create_header) | `tests/test_plan_screen.py::test_pdm8_the_header_has_a_clear_day_button` | done — written after the method, which had no button at all: P25 |
| PD-M8.2 | Every item block on the date is removed, and the status says how many of how many | `src/getmoredone/screens/plan.py` (clear_day) | `::test_pdm8_clear_day_removes_every_item_block` | done |
| PD-M8.3 | Break and buffer blocks stay; the question and the status both account for them | `src/getmoredone/screens/plan.py` (clear_day) | `::test_pdm8_clear_day_leaves_breaks_and_buffers` | done |
| PD-M8.4 | It asks first, with the count and the date in the question; No removes nothing | `src/getmoredone/screens/plan.py` (clear_day) | `::test_pdm8_answering_no_removes_nothing` | done — no patching: conftest's recorder answers `askyesno` False already |
| PD-M8.5 | A day with no items scheduled says so and asks nothing | `src/getmoredone/screens/plan.py` (clear_day) | `::test_pdm8_a_day_with_no_items_says_so_and_asks_nothing` | done — asserted on a day that holds a break, so "nothing to remove" is about items and not about an empty day |
| PD-M8.6 | Clearing asks nothing about the weekday list | `src/getmoredone/screens/plan.py` (clear_day, no `_require_block_day`) | `::test_pdm8_clear_day_asks_nothing_about_the_weekday_list` | done |
| PD-M8.7 | One transaction, so a failure part-way leaves the day as it was | `src/getmoredone/screens/plan.py` (clear_day) | *(none)* | **not separately tested** — `delete_time_block` has no failure mode to inject without patching the connection; the transaction helper itself is covered by `tests/test_weekly_tactic_cascade.py::test_wt_m4d1_cascade_runs_in_one_transaction` |
| PD-M9.1 | A scheduled row draws the check in `scheduled_mark`, an unscheduled row the question mark in `unscheduled_mark`, both in the marker column | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | `tests/test_plan_screen.py::test_pdm9_a_scheduled_item_is_checked_and_an_unscheduled_one_questioned` | done |
| PD-M9.2 | Exactly one mark per row, either way | `src/getmoredone/screens/plan_blocks.py` (build_item_row) | same test | done — asserted as an exact count, so a row carrying both marks fails |
| PD-M9.3 | Both marks clear 4.5:1 against every priority fill in both themes | `src/getmoredone/theme.py` (scheduled_mark, unscheduled_mark) | `tests/test_time_block_colors.py::test_pdm9_the_two_marks_are_legible_on_every_fill` | done — the first pair was measured against `priority_band_colors`, which is not the table a row is filled from; against the real fills `success_strong` is 1.63:1 in the dark theme |
| PD-M9.4 | The colours are theme tokens, not literals in a screen file | `src/getmoredone/theme.py` | the screen reads them by name in `build_item_row` | done |
| PD-M10.1 | `load_blocks` flushes the redraw once after re-gridding the day pane, so a move, a resize or a padding block is on screen without waiting for an event | `src/getmoredone/screens/plan.py` (load_blocks, _flush_redraw) | `tests/test_plan_screen.py::test_pdm101_rebuilding_the_day_pane_flushes_the_redraw` | done |
| PD-M10.2 | `load_items` flushes the same way | `src/getmoredone/screens/plan.py` (load_items) | `::test_pdm102_rebuilding_the_items_pane_flushes_the_redraw` | done |
| PD-M10.3 | A press with no motion builds no drag label | `src/getmoredone/screens/plan.py` (_arm_drag_label) | `::test_pdm103_a_press_without_motion_shows_no_drag_label` | done |
| PD-M10.4 | The first motion shows the label with the dragged thing's name; a later motion moves that label rather than building another | `src/getmoredone/screens/plan.py` (on_drag_motion) | `::test_pdm104_the_first_motion_shows_the_label_and_the_second_moves_it` | done |
| PD-M10.5 | Ending a drag unplaces the label and flushes, so a release that lands on nothing still clears it | `src/getmoredone/screens/plan.py` (_end_drag) | `::test_pdm105_ending_a_drag_hides_the_label_and_flushes` | done |
| PD-M10.6 | A flush on a screen Tk has already torn down does not raise out of the `finally` it is called from | `src/getmoredone/screens/plan.py` (_flush_redraw) | `::test_pdm106_a_flush_on_a_screen_that_is_gone_does_not_raise` | done |
| PD-M10.7 | The panes repaint on the machine that reported it | — | *(not code-testable — superseded by PD-M11.8: the flush was not the cause, the rebuild around it was)* | superseded |
| PD-M11.1 | Both panes are rebuilt in place; neither leaves the grid to be rebuilt, which is what left the day pane blank until the next event | `src/getmoredone/screens/plan.py` (load_blocks, load_items) | `tests/test_plan_screen.py::test_pdm111_a_rebuild_leaves_the_day_pane_in_the_grid`, `::test_pdm111_a_rebuild_leaves_the_items_pane_in_the_grid` | done |
| PD-M11.2 | The two ends of the day are drawn outside the scrolling grid, in holders of their own, so neither can be scrolled off the screen | `src/getmoredone/screens/plan.py` (create_day_pane, load_blocks) | `::test_pdm112_the_two_ends_of_the_day_are_outside_the_scrolling_grid` | done |
| PD-M11.3 | A redraw refills those holders instead of stacking a second box in them | `src/getmoredone/screens/plan.py` (load_blocks) | `::test_pdm113_a_redraw_does_not_leave_a_second_box_at_either_end` | done |
| PD-M11.4 | A drop on an end is recognised with the pointer nowhere near the scrolling grid | `src/getmoredone/screens/plan.py` (virtual_under_pointer) | `::test_pdm114_a_drop_on_an_end_needs_no_pointer_in_the_scrolling_grid` | done |
| PD-M11.5 | A drag held at the top or bottom edge of the day's viewport scrolls the day, on its own clock, the same distance per tick on any platform | `src/getmoredone/screens/plan.py` (_day_canvas, _autoscroll_direction, _autoscroll_steps, _tick_autoscroll, _pump_autoscroll) | `::test_pdm115_the_day_canvas_is_the_scroll_frames_master`, `::test_pdm115_the_pointer_at_the_bottom_edge_scrolls_down`, `::test_pdm115_the_pointer_at_the_top_edge_scrolls_up`, `::test_pdm115_the_pointer_in_the_middle_scrolls_nothing`, `::test_pdm115_a_pointer_beside_the_day_scrolls_nothing`, `::test_pdm115_a_tick_is_the_same_distance_on_any_platform`, `::test_pdm115_a_drag_held_at_the_bottom_edge_scrolls_the_day` | done |
| PD-M11.6 | A tick with the pointer out of the edge zone, or with no drag in progress, scrolls nothing and schedules nothing | `src/getmoredone/screens/plan.py` (_tick_autoscroll) | `::test_pdm116_a_tick_outside_the_edge_zone_stops_the_scroll`, `::test_pdm116_a_tick_with_no_drag_scrolls_nothing` | done |
| PD-M11.7 | Ending a drag cancels the pending tick rather than forgetting it | `src/getmoredone/screens/plan.py` (_stop_autoscroll, _end_drag) | `::test_pdm117_ending_a_drag_cancels_the_scroll` | done |
| PD-M11.8 | On the running app: the day pane is on screen as soon as a block moves; an item dropped on Earlier and on Later lengthens the day; *Schedule anyway* shows the block it wrote | — | *(not code-testable — no test can see the screen; human review on the running app)* | partial — the repaint and the drag-edge scroll confirmed on the machine that reported them 2026-11-07; the two drops were still broken, for the reason PD-M12 gives, and are PD-M13.4 — PD-M12.5 was the second attempt at them and hung the app |
| PD-M12.1 | The non-work-day question is asked with the app's own dialog; `messagebox` is not on the drop path, where macOS raises `TclError` from it | `src/getmoredone/widgets/confirm_dialog.py`, `src/getmoredone/screens/plan.py` (_require_block_day) | *(tests deleted)* | superseded by PD-M13 — the app's own dialog hung the application from the drop path; `confirm_dialog.py` is deleted |
| PD-M12.2 | A question that cannot be put on the screen schedules the work, logs why, and says so in the status line, once, for the gesture it happened to | `src/getmoredone/screens/plan.py` (_require_block_day, _take_unasked_note, block_item, extend_day_for) | *(tests deleted)* | superseded by PD-M13 — replaced by PD-M13.2 and PD-M13.3, which keep the fallback and move it onto the paths that still ask |
| PD-M12.3 | A drop on either end of a non-work day lengthens the day and blocks the item | `src/getmoredone/screens/plan.py` (extend_day_for) | *(tests deleted)* | superseded by PD-M13 — replaced by PD-M13.1 |
| PD-M12.4 | No test can open a real confirm dialog; the suite records the question and answers no | `conftest.py` (_confirm_dialogs_never_block, confirms) | *(tests deleted)* | superseded by PD-M13 — the conftest guard is removed with the dialog it guarded |
| PD-M12.5 | On the running app: the dialog appears on a Saturday drop, *Schedule anyway* writes the block, and a drop on Earlier and on Later lengthens the day | — | *(not code-testable — nothing in this suite can build a visible window, which is how this fault reached the user)* | superseded by PD-M13 — the walk it describes is PD-M13.4 |
| PD-M13.1 | A drop on a half hour of a non-work day asks nothing and writes the block | `src/getmoredone/screens/plan.py` (block_item, _require_block_day) | `tests/test_plan_screen.py::test_pdm131_a_drop_on_a_non_work_day_asks_nothing_and_writes` | done |
| PD-M13.1 | A drop on an end of a non-work day lengthens the day and blocks the item | `src/getmoredone/screens/plan.py` (extend_day_for) | `::test_pdm131_a_drop_on_an_end_of_a_non_work_day_extends_the_day` | done |
| PD-M13.2 | A button gesture still asks on a non-work day, once per date | `src/getmoredone/screens/plan.py` (_require_block_day, autoload_day) | `::test_pdm132_a_button_still_asks_on_a_non_work_day`, `::test_pdm132_the_question_is_asked_once_per_date` | done |
| PD-M13.2 | Answering no writes nothing and leaves the reason on screen | `src/getmoredone/screens/plan.py` (_require_block_day) | `::test_pdm132_answering_no_writes_nothing` | done |
| PD-M13.2 | A question that raises does not take the gesture with it | `src/getmoredone/screens/plan.py` (_require_block_day — `except tk.TclError`) | `::test_pdm132_a_question_that_raises_does_not_take_the_gesture`, `::test_pdm132_a_break_added_after_a_failed_question_says_the_day` | done |
| PD-M13.3 | The note is said for the gesture it was raised for, and then cleared; all four status lines carry it | `src/getmoredone/screens/plan.py` (_take_non_work_note, block_item, extend_day_for, autoload_day, add_padding_block) | `::test_pdm133_the_note_belongs_to_the_gesture`, `::test_pdm7_a_work_day_says_nothing` | done |
| PD-M13.4 | On the running app: a Saturday drop writes a block, a drop on **Earlier** and on **Later** lengthens the day, and the app keeps responding | — | *(not code-testable — nothing in this suite can build a visible window, which is how both earlier remedies reached the user)* | human review |

## PD-S — the six corrections from the built screen (2026-11-06)

Asked for against a screenshot of the finished batch, so each row is a defect
in what PD-M1 … PD-M6 shipped rather than a new feature.

| ID | Criterion | Where | Test | Status |
|---|---|---|---|---|
| PD-S1 | An item row is exactly the boxes the day will give it, at every box height the setting allows | `src/getmoredone/screens/plan_blocks.py` (ITEM_ROW_MIN_HEIGHT_PX, item_row_height) | `tests/test_plan_screen.py::test_pbm61_a_row_is_the_days_own_height_at_every_usable_box_height` | done — the 66px floor PD-M1 left was two boxes' worth at any realistic box height, so every row was drawn at it and PB-M6.1's purpose was defeated on screen while its tests stayed green: they asserted the floor, which was correct, and never that a 60-minute row is taller than a 30-minute one |
| PD-S2 | Every block ends `CHIP_RIGHT_INSET_PX` short of its right edge, in both panes, and the inset is counted into the pane's width floor | `src/getmoredone/screens/plan_blocks.py` (CHIP_RIGHT_INSET_PX, chip_column_minsizes) | `::test_pd2_every_block_ends_short_of_its_right_edge` | done |
| PD-S3 | The `NNm` length is the size of the title beside it, in both panes | `src/getmoredone/screens/plan_blocks.py` (build_item_row, _build_block_chip) | `::test_pd3_the_length_is_body_size_in_both_panes` | done — asserted against the title's own font, because the complaint is a relationship between two labels on one line, not a value |
| PD-S4 | The blocked marker is a glyph in its own column left of the depth bars, and the row is one line | `src/getmoredone/screens/plan_blocks.py` (PD_BLOCKED_TEXT, CHIP_MARKER_COLUMN, build_item_row) | `::test_pdm14_the_blocked_marker_is_a_glyph_left_of_the_depth_bars` | done — replaces `test_pdm14_the_second_line_is_the_blocked_marker_alone`. The marker column is in `chip_column_minsizes`, so the day pane carries it too and a blocked row's bars and length stay in line with every other row |
| PD-S5 | A box holding only break or buffer is drawn on the same surface as a lunch box; an empty box is not | `src/getmoredone/screens/plan_blocks.py` (slot_is_padding, build_slot_row) | `::test_pdm42_a_padding_box_is_drawn_like_the_lunch_box` | done — PD-M4 matched the three stripes and left the box fills apart, which is the comparison a user makes. The empty-box assertion is there because without it the test passes for an implementation that fills every non-task box alike |
| PD-S6 | The word "Lunch" is the size and colour of a break's word | `src/getmoredone/screens/plan_blocks.py` (_build_lunch_chip) | `::test_pdm42_the_lunch_word_is_body_text_like_a_breaks` | done — it was 11pt muted text on the lunch surface, within a few values of its own background |

Fifteen mutations over these six, fourteen red on the first run. The fifteenth
found a dead line: with one text row and a floor equal to that row's height,
`grid_rowconfigure(1, weight=1)` could no longer change anything, because the
shortfall it was written for cannot occur. Removed rather than left as a line
no test can fail on.

## Human review required (not code-testable)

| Item | Why it cannot be a test | What is tested instead |
|---|---|---|
| Whether the brighter stripes read as brighter on this screen | A judgement about a display, not a predicate | PB-M1.3 asserts the stripe table's relative luminance exceeds the band table's, per band, in both themes |
| Whether a priority-shaded day reads as a column of priorities rather than as noise | Pixel judgement | PB-M4.1 asserts the fill is the band's and PB-M4.3 asserts every fill is readable under the text colour chosen for it |
| Whether a row that is three boxes tall reads as "this needs three boxes" rather than as an oversized row | Subjective | PB-M6.1 asserts the exact height in boxes, and that it lays out at that height on a real window |

### Walked on screen, 2026-11-06 (`./start-demo.sh`)

- **Does the grid read as a day** — **done, and the earlier answer is
  superseded.** PB-M2 was walked on screen: titles, durations and depth bars
  are drawn inside their boxes. The 2026-11-05 walkthrough row above
  ("no, and the test that said it did was wrong") describes the state before
  this batch.
- **Does a drag feel right** — **still outstanding.** PB-M5 makes a box as
  tall as the Drag Schedule box height, so the 30px grab target the question
  was about no longer exists at the default. To be re-walked; the question is
  now whether an 86px box is an easy target, not whether a 30px one is.
- **Do the item rows read at their new heights** — see the status report for
  this batch. The known consequence is stated in the plan under PB-M6: at a box
  height near the 30px floor a one-box row clips its second line.

## Pre-push review passes

Every row names the range it covered. The first version of this table did not,
and read as though the three passes over PB-M1 to PB-M5 had also covered PB-M6
and PB-M7 — which the handoff note, in the same commit, said plainly they had
not. That is the P6 failure the catalogue is about, in a document whose whole
job is to say what has been checked.

| Pass | Range | Lens | Result |
|---|---|---|---|
| `learning-qa` (cold) | `99d438f...2e4add9` | the failure-pattern catalogue (P1–P40) | 8 findings: 0 high, 3 medium, 5 below |
| `/code-review` (cold) | `99d438f...2e4add9` | correctness, reuse, simplification | 4 findings: 0 high, 2 medium, 2 below |
| `/security-review` | `99d438f...2e4add9` | injection, secrets, path traversal, deserialization | not applicable, established by grep of the added lines rather than by judgement: no SQL, no subprocess, no HTTP, no deserializer, no path handling |
| `learning-qa` (cold) | `2e4add9...HEAD` (PB-M6/PB-M7) | the same catalogue | 5 medium, 0 high, 4 below. Of the catalogue, 5 patterns genuinely applied; it said so rather than stretching the rest |
| `/code-review` (cold) | `2e4add9...HEAD` (PB-M6/PB-M7) | correctness, reuse, simplification | 5 findings: 0 high, 2 medium, 3 below |
| `/security-review` | `2e4add9...HEAD` | — | not applicable, by the same grep over this range's added lines |

Every pass was cold — given the range and the diff, not the session's
narrative. On the second range the two lenses converged on four of the same
findings, which is the evidence two lenses are for, and the useful ones came
from the two families the pattern catalogue only partly covers: test quality and
the UI-as-contract lens in `~/.claude/standards/ui-regression.md`.

Everything at medium or above was fixed with a test, each proved by mutation:
8/8 red for the PB-M1–M5 sweep fixes, 9/9 for PB-M6/PB-M7 as first written, 7/7
for the fixes to those. Everything below medium is in `BACKLOG.md` with the pass
that found it.

What the second sweep found is worth stating plainly, because three of the five
were in code and tests written in the same session that then reviewed them warm:

- The row height was 2px per box short of the day it claimed to match, and its
  acceptance test asserted the same formula the code used.
- The title collapsed to one pixel at the lowest box-height setting, and floated
  mid-row at the default on any multi-box row. Neither had a test, because every
  height assertion was `cget` and none measured a child.
- Four colour assertions and one score assertion compared the unscored tint
  with itself, because `_item(..., priority_score=N)` is recomputed to 0 by
  `create_action_item` and `_one_slot_pane` rendered with an empty
  `items_by_id`. The mutation gate came back 9/9 red over them and could not
  have caught it: mutating the lines the diff touched does not produce the
  mutant that fills every chip with the unscored tint. A green gate there was
  expected, not reassuring.
- Three of them were tests from the earlier batch — PB-M1.4's, PB-M4.1's and
  PB-M4.3's. Fixed rather than left, and said so here, because leaving them
  means this table claims those three criteria are verified when they were not.
  The fourth of that family, PB-M3.1's, passed no `items_by_id` at all, so its
  `depth` never reached the renderer.
- A further pass was not run: neither sweep produced a high-severity finding,
  which is the repo's condition for one. The re-sweep of the fix commits over
  `b6b1daa...HEAD` found no correctness defect in `src/`, one medium (the fourth
  assertion above) and five low.

The most useful finding was one neither pass reported as severe: a colour test
was passing only because this Mac is in light mode. Forced to dark it failed
against correct code, because the stripe and band tables are deliberately
identical there. On Mac Mini1, which runs dark, it would have gone red.

## Adjacent issues found, not fixed

- `src/getmoredone/screens/drag_schedule.py:115` reads the same two settings
  with its own inline fallbacks rather than through a shared helper. Flagged,
  not fixed: it is the sibling of the reader this batch added, and changing it
  is a second screen's worth of surface.
- The four size controls live under **Settings ▸ Date Increment Settings**,
  which is not where a user would look for them. Relocating a shipped control
  needs approval, so it is in `BACKLOG.md`.

---

## APC — APE quarter/month consistency (2026-11-07)

Spec and full per-criterion status report:
[`docs/spec_2026-11-07_ape_period_consistency.md`](spec_2026-11-07_ape_period_consistency.md)
§5.3. Kept there rather than inlined here because that batch (PD-*) was still
open in the tree when APC landed, and two batches editing one table is how a
status line ends up describing neither.

All of APC-M1 through APC-M6: **done**, 53 tests in
`tests/test_ape_period_consistency.py`, every behavioural claim proved by
mutation — twenty-five mutations in all, twelve for the original criteria
(§5.4 of that spec), eight for the pre-push sweep's four fixes (§5.9) and five
for the re-sweep of those fixes (§5.11). The criteria grew with the sweeps:
APC-M2.4, M4.4, M5.4 and M6.2 came from the sweep, and APC-M2.5, M2.6, M5.5,
M6.3 and M6.4 from the re-sweep over its own fix commits.

---

## AWA — APE Week Assignment, and the week's Action Items (2026-11-07)

Spec and full per-criterion status report:
[`docs/spec_2026-11-07_ape_week_actions.md`](spec_2026-11-07_ape_week_actions.md)
§6. Kept there for the same reason APC's is: the PD-* batch was again open in
this tree while AWA landed, and a status table that two batches both edit
describes neither of them.

AWA-M1 through AWA-M6: **done**, except the one criterion §3 flagged as not
code-testable — "works like the Today tab", on screen, which carries no ID
because it is a window rather than a function. That one is `not done` and stays
that way until the nine-step checklist at the end of that §6 has been walked at
the keyboard. 33 tests in
`tests/test_ape_week_actions.py`, plus one in
`tests/test_weekly_tactic_dedupe.py` and four in
`tests/test_weekly_tactic_link_migration.py`, every behavioural claim proved by
mutation: 28 mutations for the batch, 10 for the sweep's fixes, 7 for the
re-sweep's and 6 for the third pass's, each the verbatim original line, each run
alone, each file restored and sha256-compared.

A seventh mutation in that last round came back **green**, and that is how the
batch found it had fixed a non-defect: the outer parentheses added to
`LINK_PREDICATE_SQL` change no result, because `AND` binds tighter than `OR` in
SQL and the predicate's trailing clause is an `AND`. Confirmed on an in-memory
table: `WHERE x OR {p}`, `WHERE {p} OR x` and `WHERE x AND {p}` return identical
rows with and without them. The test written for the claim was removed as
vacuous — (c), and in the stronger sense that no test could exist for it — the
parentheses were kept for readability, and the claim is retracted in the spec's
§6, in `BACKLOG.md` and in the predicate's own comment.

Three criteria were corrected after the pre-push sweep, and two of them again
after the cold re-sweep of that sweep's own fix commits. The corrections are in
§3 and §6 of the spec with their reasons:

- **AWA-M2.1** said the predicate was a plain `weekly_tactic_id = ? OR
  parent_id = ?`. An item can hold a different tactic in each column, and a
  plain `OR` listed that one item under both. `weekly_tactic_id` now wins when
  it is set. Corrected a second time after the re-sweep: that rule has to
  survive a restart, and it did not. `migrate_parent_links_to_weekly_tactic`
  runs from `Database.initialize_schema` on every `DatabaseManager`
  construction and overwrote an explicit `weekly_tactic_id` with the
  `parent_id` one, so the next launch replaced the user's last choice and the
  invariant repair then moved the item's dates. The criterion is now asserted
  across a real reopen — the dirty-state case (P8) the first round's test could
  not reach. This was the re-sweep's one high, and none of the three earlier
  passes saw it.
- **AWA-M2.3** asserted the predicate had one home while it had two: the scan
  covered `screens/` and `vps_manager.py`, and the second copy was in
  `weekly_tactic_maintenance._child_count`, which feeds the dedupe that deletes
  a duplicate tactic — and had already drifted. The scan now covers all of
  `src/getmoredone`. This was the batch's one high finding and it was found by a
  cold pass, not by the context that wrote the test. Corrected a second time
  after the re-sweep: the matcher behind the scan was case-sensitive, required
  `parent_id` to be the second branch and matched only `= ?`, so the criterion's
  claim that any reintroduced copy fails the test was itself false. It now
  matches either order, any case, and `= ?` / `= :name` / `IN (?)`, and the
  criterion states what it still cannot see.
- **AWA-M5.4** did not require the create's cascade report to be reported.
  Thirteen other screens report it; this one dropped it, so an item saved
  un-re-filed looked identical to one that was filed. The re-sweep then found
  that the notice it now shows could be an old one: `last_week_collision` is
  cleared on every update save but was only ever *set* on the create path, and
  AWA-M5.4 was its first create-path reader.

**AWA-M4.1** gained two tests rather than a correction: nothing checked that
the screen reads the user's `first_day_of_week` at all, and nothing exercised
`_existing_week_starts`, whose P2 claim is that a tactic filed against an older
week stays reachable in the picker.

Two of those mutations did not come back red first time, and both are recorded
in §6's mutation table:

- `test_awam56` was a harness error on my side (the source holds real curly
  quotes, the mutation script held escapes) — the test was fine.
- `test_awam25` was genuinely vacuous. It deleted the tactic with an ordinary
  `DELETE`, but both link columns are `ON DELETE SET NULL` and the connection
  runs with `PRAGMA foreign_keys = ON`, so the delete cleared the link itself
  and the test asserted an outcome the schema already guaranteed. Reason given
  before rewriting: (c) the test was over-specified or vacuous. It now seeds
  the dangling link with foreign keys off and asserts the dirty state really is
  dirty before asserting the helper's answer.


---

# Spec Coverage — one panel design across the VSP tabs (2026-11-07)

Spec: [`docs/spec_2026-11-07_unified_panel_design.md`](spec_2026-11-07_unified_panel_design.md)

Tests all live in `tests/test_unified_panel_design.py`.

## UPD-M1 — one splitter, not four

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M1.1 | `screens/split_panel.py` owns the ratio, the clamp and the handlers | `src/getmoredone/screens/split_panel.py::SplitPanel` | `::test_updm11_split_panel_module_owns_the_divider` | done |
| M1.2 | A drag right widens the left and narrows the right by the same pixels | `SplitPanel.on_press`, `SplitPanel.on_drag` | `::test_updm12_drag_moves_both_panels_by_the_same_amount` | done |
| M1.3 | Neither panel goes below its minimum, at any body width | `SplitPanel.clamp_left`, `SplitPanel.apply` | `::test_updm13_neither_panel_can_be_crushed` | done |
| M1.4 | A body width of 0 or less is a no-op | `SplitPanel._usable_width` | `::test_updm14_zero_width_body_is_a_noop` | done |
| M1.5 | No screen keeps its own splitter — exact count from the AST | all four screens adopted: `ape_assignment.py` (M1), `ape_period_view.py` and `annual_vision_segments.py` (M4), `weekly_items.py` (M5) | `::test_updm15_no_screen_keeps_its_own_splitter` | **done at UPD-M5** — `SPLITTER_HOLDOUTS` is empty and the guard asserts it. `project_boards.py` is the only file left with a splitter and is out of scope by UPD-A5, named in `SPLITTER_OUT_OF_SCOPE`. |
| M1.6 | The ratio persists across a rebuild | `SplitPanel._load_ratio`, `SplitPanel._persist`, `AppSettings.ape_quarter_split_ratio` | `::test_updm16_split_ratio_survives_a_relaunch`, `::test_updm16_the_ratio_has_a_settings_field_to_land_in`, `::test_updm16_a_prefix_with_no_settings_field_says_so` | done |

One deliberate behaviour change against D1, and the measurement behind it, are
in the spec's §10: the four copies held only the left panel at the minimum, so
a narrow body gave the right panel a negative grid minsize, which Tk accepts
without complaint. `apply()` holds both sides now.

## UPD-M2 — one row-drag, not four

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M2.1 | The press is bound on every widget the row is given; the release on the toplevel | `src/getmoredone/screens/row_drag.py::RowDragSource.bind_row`, `::start` | `::test_updm21_every_widget_in_the_row_is_a_drag_handle` | done — the criterion's original wording ("press/motion/release on every widget") is corrected in the spec's §1.2 and §3: there is no motion handler on any of the four copies and no drag ghost to need one |
| M2.2 | A release inside the target calls the screen's handler once, with the row | `RowDragSource.finish`, `ape_assignment.py::_assign_dragged_row` | `::test_updm22_drop_inside_the_target_assigns_once`, `::test_updm22_the_quarter_screen_routes_its_drop_through_the_module` | done |
| M2.3 | A release outside the target calls nothing | `RowDragSource.finish`, `row_drag.is_descendant` | `::test_updm23_drop_outside_the_target_does_nothing` | done |
| M2.4 | A release with no drag in progress does nothing (P7) | `RowDragSource.finish` guard | `::test_updm24_release_without_a_press_does_nothing`, `::test_updm24_is_descendant_walks_up_and_stops` | done |
| M2.5 | No screen keeps its own `_start_row_drag` or `_is_descendant` — exact count from the AST | all four screens adopted, `weekly_items.py` last at UPD-M5 | `::test_updm25_no_screen_keeps_its_own_drag` | **done at UPD-M5** — a plain emptiness assertion, with no out-of-scope file beside it: `project_boards.py` has a splitter but never had a row drag. |

No behaviour change in this extraction, unlike UPD-M1's. Two mutations came
back green and both were findings about the tests, not the code — a false
docstring claim about the lambda's default argument, and a missing
`refresh_lists()` assertion in APC-M6.2 that predates this step (P5). The
spec's §10 has both.

One test moved rather than deleted, case (b):
`tests/test_ape_period_consistency.py::test_apcm62_quarter_drag_path_reaches_the_same_reporting`
drove `_finish_row_drag`; it drives `_assign_dragged_row` now.

## UPD-M3 — one chip table

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M3.1 | Header and N rows from a column spec list | `src/getmoredone/screens/chip_table.py::ChipTable.build_header`, `::add_row` | `::test_updm31_table_renders_header_and_rows` | done |
| M3.2 | Every resizable column has a header handle | `ChipTable.build_header` via `ColumnResizer.build_dividers` | `::test_updm32_every_resizable_column_has_a_handle` | done |
| M3.3 | Resizing one column leaves the others | `ColumnResizer` | `::test_updm33_resizing_one_column_leaves_the_others` | done |
| M3.4 | A width is clamped to the column's min and max | `ColumnResizer._clamp` | `::test_updm34_column_width_is_clamped` | done |
| M3.5 | Chip text follows the column width | `ChipTable._apply_live` | `::test_updm35_chip_text_follows_the_column_width` | done |
| M3.6 | Widths persist per panel prefix | `ColumnResizer._setting_attr` | `::test_updm36_panels_keep_their_own_widths` | done |
| M3.7 | Missing lineage renders without raising | `ChipTable` fallback palette | `::test_updm37_missing_lineage_falls_back_instead_of_raising`, `::test_updm37_the_fallback_chip_does_not_measure_a_named_colour` | done |

**Adopted by six panels across three screens** at UPD-M4; the docstring that
said nothing used it was rewritten there. AWA-S5 and AWA-S6 in `BACKLOG.md`
were its review findings and both were settled at UPD-M4, before the first
screen adopted — see the UPD-M4 rows below.

Two defects in this module's config only surfaced when a screen adopted it, and
both are covered now:
`::test_updm31_every_shipped_column_declares_a_width_it_can_have` holds that no
shipped column declares a `default_width` its own `min_width` would clamp, and
the single `APE_COLUMNS` set — which described no panel that exists, because no
panel has both a checkbox and an Actions column — is replaced by
`APE_LEFT_COLUMNS`, `APE_RIGHT_COLUMNS` and `ANNUAL_RIGHT_COLUMNS`.

## UPD-M4 — the three tabs, on the shared modules

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M4.1 | The three screens each still build two panels, a divider and the same column order | `annual_vision_segments.py`, `ape_assignment.py`, `ape_period_view.py` | `::test_updm41_*` (12 tests) | done — the six for APE Month and Annual were green against the untouched screens before a line of either was removed (spec §5) |
| M4.2 | Their existing test files pass unchanged | — | `tests/test_ape_period_consistency.py`, `tests/test_vps_ape_deletion_ui.py`, `tests/test_ape_week_actions.py` | **partial** — one test changed, case (b): `::test_apcm23_drag_path_reaches_the_same_reporting` drove `_finish_row_drag`, which the screen no longer has; it drives `_assign_dragged_row` now, as its APE Quarter sibling already did, and gained the same `refresh` assertion. "Unchanged" is false and is recorded as such. |
| M4.3 | Assign-by-drag still assigns on all three | `RowDragSource` + each screen's `_assign_dragged_row` / `_create_from_row` | `::test_updm43_a_drop_assigns_on_each_tab`, `::test_updm43_a_drop_outside_the_target_assigns_nothing_on_each_tab` | done |
| M4.4 | Each panel's columns are resizable and persist | `ChipTable` over `ColumnResizer`, six prefixes in `AppSettings` | `::test_updm44_ape_quarter_columns_resize_and_persist`, `::test_updm44_ape_month_columns_resize_and_persist`, `::test_updm44_annual_columns_resize_and_persist`, `::test_updm44_every_panel_prefix_has_a_settings_field`, `::test_updm44_the_panels_a_screen_builds_use_those_prefixes` | done — none of the three tabs had resizable columns before this step |

AWA-S5 is fixed in `ColumnResizer.chars` / `.cell_text`, which now take the
`width_delta` that `register_row` already took, so a chip's character budget is
measured from the pill and not from the column it sits inside. Four of AWA-S6's
five are enforced (`clear_header()`, the container's column weight, and two
`add_row` guards); the fifth — the table owning its container outright — is
stated in the class docstring instead, because destroying only the table's own
widgets would leave a stale label behind for a screen that added one.

Gate: 13 mutations, each the verbatim original, each run alone, all 13 red on
the first pass.

## UPD-M5 — APE Week Assignment matches the image

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M5.1 | The right panel renders `#` / Segment / SubSegment / Category / Actions | `weekly_items.py::_render_right_rows` over `APE_RIGHT_COLUMNS` | `::test_updm51_right_panel_has_the_actions_column` | done |
| M5.2 | Each right row carries a Delete that deletes that row's tactic | `weekly_items.py::delete_weekly_row` | `::test_updm52_a_row_delete_removes_that_row_not_the_selection` | done — driven with a different row selected |
| M5.3 | Delete asks first, and a refused confirmation deletes nothing | `weekly_items.py::delete_weekly_row` | `::test_updm53_delete_is_confirmed_before_it_happens` | done — the row's Delete refused; the second entry point went with VTF-A2 (2026-11-12) |
| M5.4 | The selection still drives the editor; the bottom row is `Add Weekly Tactic` alone (VTF-M5) | `open_selected_weekly_item` | `::test_updm54_the_bottom_row_is_one_add_and_the_selection_still_works` | done — superseded in part; the two selection methods went with VTF-A2 (2026-11-12) |
| M5.5 | The left header's first cell is empty, not "Pick" | `APE_LEFT_COLUMNS` | `::test_updm55_left_header_matches_the_other_tabs` | done — text and pixels |
| M5.6 | Both panels use the shared table, with their own prefixes | `ChipTable`, `SplitPanel`, `RowDragSource`, `AppSettings.week_assignment_*` | `::test_updm56_week_assignment_uses_the_shared_table_and_module_wiring`, `::test_updm56_week_assignment_columns_resize_and_persist`, `::test_updm56_the_week_assignment_prefixes_have_settings_fields`, `::test_updm56_a_left_row_is_a_drag_source_on_this_tab_too`, `::test_updm56_both_panels_still_say_when_they_are_empty`, `::test_updm56_a_row_with_no_category_colour_takes_the_subsegments` | done |
| M5.7 | Selection tint and double-click-to-open survive the rewrite | `_render_right_rows`'s re-bind | `::test_updm57_clicking_a_right_row_selects_it_and_double_click_opens_it`, `::test_updm57_selecting_a_row_repaints_the_panel_instead_of_stacking_it` | done |

A defect in the screen as it stood, found while writing M5.7's test:
`on_select_weekly_item` re-rendered the right panel without destroying what
was there, so a fresh header and a fresh set of rows were gridded into the
same cells as the old ones and every selection click added another set — three
clicks on a two-row week took the panel from 3 children to 12. Adopting the
shared table fixes it, because `build_header` clears its container. The test
was written and proved red against the old screen first.

The spec's own two statements about `Delete Weekly` disagreed (D5 implies it
goes, §5's risk list says it stays). Resolved by keeping it, and by making the
row's Delete and the selection's Delete one method with two callers, so the
confirmation exists once. The reasoning is in the spec's §10.

Gate: 17 mutations, each the verbatim original, each run alone. 15 red first
pass; the 2 green were weaknesses in the tests and both were strengthened
until red — details in the spec's §10.

## UPD-M6 — APE Week Actions gets the design it can take

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| M6.1 | A draggable divider between the tactic list and the Actions panel | `week_actions.py::create_ui` over `SplitPanel`, prefix `week_actions`; `AppSettings.week_actions_split_ratio` | `::test_updm61_week_actions_has_a_divider`, `::test_updm61_the_divider_position_survives_a_relaunch` | done — the body was `minsize=380` / `weight=1` before |
| M6.2 | The left panel is the shared chip table, not a stack of buttons | `week_actions.py::_render_tactics` over `chip_table.WEEK_ACTIONS_LEFT_COLUMNS` | `::test_updm62_left_panel_is_the_shared_table`, `::test_updm62_a_long_title_is_clipped_to_its_column`, `::test_updm62_a_row_with_no_category_colour_takes_the_subsegments` | done — and no `CTkButton` is left in the panel |
| M6.3 | Clicking a left row still selects that tactic and reloads the right panel | `_render_tactics`'s per-cell `<Button-1>` → `select_tactic` | `::test_updm63_clicking_a_row_still_selects`, `::test_updm63_selecting_a_row_repaints_the_panel_instead_of_stacking_it` | done — a real event on the widget's canvas, every cell bound |
| M6.4 | Segment / SubSegment / Category filters that filter the left list | `screens/lineage_filters.py::LineageFilters`, `week_actions.py::on_filters_changed` | `::test_updm64_filters_narrow_the_tactic_list`, `::test_updm64_the_combos_offer_only_the_values_the_week_has`, `::test_updm64_a_filter_that_hides_the_selected_row_clears_the_panel` | done |
| M6.5 | A filter that matches nothing says so and says how many it hid (P2) | `week_actions.py::_empty_text`, `_report_counts`, `chip_table.show_list_or_message` | `::test_updm65_an_empty_filter_result_says_what_it_hid`, `::test_updm65_an_empty_week_says_that_instead` | done — asserts which widget is gridded, not the label's text |
| M6.6 | The right panel is still a `TodayScreen` subclass on the `week_actions` prefix | `WeekTacticActionsPanel` untouched; the left table takes `week_actions_left` | `::test_updm66_right_panel_is_untouched`, `::test_updm66_the_left_panel_columns_resize_and_persist` | done — pin written and run green before the rewrite |
| M6.7 | No drop target and no drag source on this tab — exact count 0 | nothing in `week_actions.py` | `::test_updm67_no_dead_drop_target` | done — from the AST; pin written before the rewrite |

Three rules moved out rather than being copied a sixth time:
`screens/lineage_filters.py` (new) for the filter triple and the two lineage
row readers, `segment_color_utils.load_category_color_map` /
`resolve_chip_colors` for the category chip colour, and
`chip_table.show_list_or_message` for the list-or-message rule UPD-M5 wrote
inline. `weekly_items.py` moved onto all three in the same change. The five
remaining copies are UPD-A9 in `BACKLOG.md`.

A defect in the shared table, found while writing M6.2's test: `add_row` gave
a non-chip cell its raw text, so a Title column opened with one row pushing
every column out of line and corrected itself the moment the handle was
touched. A resizable plain column is clamped in `add_row` now; a fixed-width
one keeps its raw text, because the resizer never re-clamps a column with no
handle.

Gate: 20 mutations, each the verbatim original, each run alone, every file
restored and sha256-compared. 20 red, no finding.

## UPD-M7 — it holds together on screen

| ID | Status | Evidence |
|---|---|---|
| M7.1 | `done` | `tests/test_unified_panel_design.py::test_updm71_screens_construct_withdrawn` builds all five rewritten screens and asserts no `Toplevel` was opened anywhere beneath the root — an exact zero, walked to the bottom of each widget tree. The withdrawn/unmapped assertions beside it are held by `conftest.py`, not by this test, and are stated as such in its docstring; `tests/test_tk_offscreen.py` is the guard on that patching (P24). `::test_updm71_no_test_here_needs_a_mapped_window` reads this file's AST and asserts exactly zero tests take the `mapped_windows` fixture, so the 22 in `CLAUDE.md` that `tests/test_ci_contract.py::test_the_documented_mapped_window_count_is_the_real_one` checks did not move. |
| M7.2 | `partial` | walked 2026-11-08. The six tabs read as one design in header card, divider, row height and chip style. Two exceptions: the filter area's depth differs on Annual Plan Elements (UPD-F2), and Week Assignment's checkbox column should be headed "Pick" (UPD-F3). |
| M7.3 | `not done` | walked 2026-11-08. A column drag moves only its own column, in both panels, on every tab — but **no width or divider position survived the walk's relaunch** (UPD-F1, **built afterwards and merged at `2fac9b3`**; the step is owed a re-walk, not a fix). The divider itself passes, with a request that the columns rescale with it (UPD-F4). |

**Walked on 2026-11-08.** Steps 1, 2, 5, 6, 8 and 9 pass. Step 3 passes except the filter area, step 4 asks for a "Pick" heading, step 7 passes and asks for the columns to rescale with the divider, and **step 10 failed at the walk: no width or divider position survived a relaunch** (UPD-F1, built afterwards and merged at `2fac9b3`; owed a re-walk). The four items are `docs/unused-docs/implementation_plan_2026-11-08_unified_panel_followups.md` (UPD-F1 to UPD-F4).

M7.2 and M7.3 are deliberately not tests: both are about how six tabs read
beside each other at a real window size with real data, and about whether a
width a user set is still there the next morning. The spec's §11 says why and
holds the ten steps.

Mutation gate: 4 mutations, each the verbatim original, one at a time, every
file restored and sha256-compared. 4 red, no finding.

## Verified on screen 2026-11-08

§11 of the unified panel spec was walked in the running app. UPD-M7.2 is
`partial` and UPD-M7.3 is `not done`; the per-step verdict is in the UPD-M7
table above. UPD-M4's renderer, splitter and row drag across three tabs have
now been looked at and the drag behaviour holds — what does not is
persistence, on every tab, which was `UPD-F1` — built afterwards and merged
at `2fac9b3`, so this is owed a re-walk rather than a fix — in
`docs/unused-docs/implementation_plan_2026-11-08_unified_panel_followups.md`. Every test
above still builds its screen on a withdrawn root, which is why a relaunch
was the one thing none of them could check.

---

## UPD-F1 to UPD-F4 — the on-screen walk's four items (2026-11-08)

Plan: `docs/unused-docs/implementation_plan_2026-11-08_unified_panel_followups.md`.
Spec: `docs/spec_2026-11-07_unified_panel_design.md` §10, §11.

| ID | Status | Proof |
|---|---|---|
| UPD-F1 | `done` | Built on `refs/heads/claude/elegant-neumann-ab55c9` and merged into `main` 2026-11-08. `AppSettings.save()` merges over the file rather than writing the whole object, so a screen holding an older snapshot no longer reverts another object's fields. Criteria broken out in the UPD-F1 section below; UPD-F1.5 is still `not done`. Superseded text: "Not built. `src/getmoredone/app_settings.py` carries the calendar-export batch's uncommitted hunk and `CLAUDE.md` forbids a second writer in one index; proposed as its own worktree session. The defect stands: `AppSettings.save()` writes the whole object, so a screen holding an older snapshot reverts fields another object changed." |
| UPD-F2.1 | `done` | `tests/test_unified_panel_design.py::test_updf21_the_filters_are_on_their_own_row` — every combo is a child of `screen.filter_row` and every header control sits above it, on all four tabs that filter. |
| UPD-F2.2 | `done` | `::test_updf22_the_header_card_is_three_rows_deep` — title on row 0, filter row on row 2, on all five tabs. |
| UPD-F2.3 | `done` | `::test_updf23_every_tab_puts_its_filter_row_in_the_same_place` — the five tabs' (title row, filter row) pairs collapse to one pair, `{(0, 2)}`. |
| UPD-F2.4 | `done` | `::test_updf24_the_tab_with_no_filters_is_the_same_depth` — Annual Plan Elements' filter row holds nothing, is `FILTER_ROW_HEIGHT` high, has grid propagation off, and that height is the height a real combo on APE Week Assignment reports. |
| UPD-F2.5 | `done` | `::test_updf25_the_status_line_moved_below_the_filters` — the five button sets verbatim, and the status label at row 3 column 0 on the four tabs that have one. |
| UPD-F2.6 | `not done` | On screen. Spec §11 step 11 and step 12. |
| UPD-F3.1 | `done` | `::test_updf31_the_checkbox_column_is_headed_pick` — the rendered first header cell of Week Assignment's left panel reads `Pick` at grid column 0. |
| UPD-F3.2 | `done` | `::test_updf32_the_pick_column_fits_its_heading_and_has_no_handle` — `CTkFont(weight="bold").measure("Pick")` is 28px against a 34px column, `resizable is False`, and no handle in grid column 0. The plan's guess of "about 40 plus padding" was wrong and no width moved. |
| UPD-F3.3 | `done` | `::test_updf33_the_checkbox_still_toggles_in_the_same_column` — the real `CTkCheckBox.toggle()` flips `screen.left_checks`, in grid column 0. |
| UPD-F3.4 | `done` | `::test_updf34_every_ape_left_panel_says_pick` — the exact adopter list `["annual_vision_segments.py", "ape_assignment.py", "ape_period_view.py", "weekly_items.py"]`, four panels, then all four rendered. |
| UPD-F3.5 | `not done` | On screen. Spec §11 step 11. |
| UPD-F4.1 | `done` | `::test_updf41_a_divider_move_rescales_every_resizable_column` (proportions kept, panel filled exactly) and `::test_updf41_the_divider_is_wired_to_both_panels` (`SplitPanel.apply` calls `on_apply(600, 600)`; the five screens' `panel_fitter(...)` lines asserted verbatim; `available_width` checked against the `padx` the rendered header and cells actually carry). |
| UPD-F4.2 | `done` | `::test_updf42_a_fixed_column_keeps_its_width_when_the_panel_moves` — Pick, `#` and Actions unchanged at 1600px and at 500px, in both panels. |
| UPD-F4.3 | `done` | `::test_updf43_no_column_goes_below_five_characters` — `MIN_COLUMN_CHARS == 5`, `min_column_width() == 5 * CHAR_PX == 40`, and at a **251px** panel one column lands exactly on the floor while another stays above it. It read 300px until the csdp sweep: that left a 174px budget against a 120px floor total, so the floor never bound and `MIN_COLUMN_CHARS = 1` left the test green. |
| UPD-F4.3 | `done` | `::test_updf43b_the_floor_suspends_the_shape_it_does_not_destroy_it` — a floored fit remembers the shape instead of overwriting it, re-entering the floor does not re-remember the floors, the shape comes back on the next wide fit, and a drag made while floored survives the restore. 4 of 4 mutations red. |
| UPD-F4.4 | `done` | `::test_updf44_a_panel_too_narrow_for_the_floor_surfaces_it` — P7: a 1px panel returns the exact shortfall (three floors plus 68px of fixed columns), pins every column to the floor, and `panel_fitter` logs "too narrow". A zero-width panel returned 0 before this test was written; that was the silence the criterion exists to catch. The shortfall is asserted as the literal 188, with its three parts asserted separately: derived as `len(resizable) * min_column_width() + fixed_px` it moved with the constant it was pinning, and `MIN_COLUMN_CHARS = 1` left it green until the csdp sweep's mutation found it. |
| UPD-F4.5 | `done` | `::test_updf45_a_drag_still_moves_only_its_own_column` — a drag taken *after* a fit moves only its own column and is what lands in settings. |
| UPD-F4.6 | `done` | `::test_updf46_stored_widths_survive_a_different_window_size` — a width set at a 900px panel comes back and, fitted to 1200px, keeps the segment/category ratio to within 0.05. Verifiable without UPD-F1 because the test seeds the settings double the resizer reads. |
| UPD-F4.7 | `not done` | On screen. Spec §11 step 13. |

Mutation gates, each mutation the verbatim original, applied one at a time to
a pristine copy and compared back byte-for-byte:

- UPD-F3: **6 of 6 red** over `chip_table.py` and `weekly_items.py`.
- UPD-F2: **7 of 7 red** over `weekly_items.py`, `ape_assignment.py`,
  `annual_vision_segments.py` and `week_actions.py`.
- UPD-F4: **9 of 9 red** over `column_resize.py`, `chip_table.py` and
  `split_panel.py`. One mutation — dropping the spare pixels left by integer
  shares — survived the first gate, because the assertion allowed one pixel
  per column of slack. The assertion was tightened to an exact fill and the
  mutation re-run red.

**Not covered.** APE Week Actions' right panel is a `TodayScreen` subclass
with its own `ColumnResizer`, not a `ChipTable`, so UPD-F4 does not fit its
columns and no test claims it does. Nothing here exercises a real relaunch:
UPD-F1 is why.
## UPD-F1 — a width or divider position survives a relaunch (2026-11-08)

Plan: [`docs/unused-docs/implementation_plan_2026-11-08_unified_panel_followups.md`](implementation_plan_2026-11-08_unified_panel_followups.md) §2

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| UPD-F1.1 | A second `AppSettings` object's `save()` does not revert a field the first wrote | `src/getmoredone/app_settings.py::save`, `::_merge_over_file` | `tests/test_settings_merge_on_save.py::test_updf11_a_second_settings_object_does_not_revert_the_first` | done |
| UPD-F1.2 | A VSP tab's column width survives a `TodayScreen`-derived panel's save in the same session | `src/getmoredone/app_settings.py::_merge_over_file` | `tests/test_settings_merge_on_save.py::test_updf12_a_today_save_does_not_wipe_a_vsp_width` | done |
| UPD-F1.3 | Every column width and split ratio on all five tabs is in the file afterwards | `src/getmoredone/app_settings.py::save` (unchanged `ColumnResizer._persist` / `SplitPanel._persist`) | `tests/test_settings_merge_on_save.py::test_updf13_all_five_tabs_persist_their_own_widths` | done |
| UPD-F1.4 | A resizer reports the stored widths, not the spec defaults | `src/getmoredone/screens/column_resize.py::ColumnResizer._load_widths` (unchanged; this criterion pins it) | `tests/test_settings_merge_on_save.py::test_updf14_stored_widths_are_what_the_resizer_reports` | done |
| UPD-F1.5 | P2 — a stored width outside its bounds is clamped **and** the clamp is surfaced | not built: the clamp is in `screens/column_resize.py`, outside this batch's file scope (UPD-F4 is building there) | `test_updf15_a_stored_width_outside_its_bounds_is_surfaced` — not written | **not done** |
| UPD-F1.6 | P8 — a file holding another session's widths is merged with, not overwritten by, this object's values | `src/getmoredone/app_settings.py::_merge_over_file`, `::__setattr__` | `tests/test_settings_merge_on_save.py::test_updf16_a_file_with_foreign_widths_is_merged_not_replaced` | done |

Three further tests in the same file are not criteria. They hold the lines the
criteria lean on, and each exists because the mutation that breaks it left
every criterion above green:
`::test_a_setting_turned_back_to_its_default_still_persists` (the regression
that sent the first build of this merge back — see §2's "What was actually
built"), `::test_the_merge_does_not_put_an_unconfirmed_day_shape_back` and
`::test_every_field_is_written_even_when_the_file_has_never_held_it`.

Mutation gate: 8 mutations, each the verbatim original, one at a time, every
file restored and sha256-compared. 8 red, no finding.

UPD-F1 was **not** verified on screen. The app was not launched: a relaunch is
what §11 step 10 walks, and it is the one thing no test can do. Step 10 should
be re-walked once UPD-F2 to UPD-F4 are in.

---

## PDT — the plan-day tests follow PD-M14 (2026-11-08)

Plan: [`docs/unused-docs/implementation_plan_2026-11-08_plan_day_tests_follow_pd_m14.md`](implementation_plan_2026-11-08_plan_day_tests_follow_pd_m14.md)

The brief was to port `outside` from `refs/heads/claude/plan-day-range-pdm13`.
There was nothing to port: `outside` is implemented on `main` at both layers.
The nine red tests reached their subject through mechanisms PD-M14 withdrew, so
each changes its vehicle under repo test rule case (b). Six keep every
assertion they had. **Three do not**: `test_pdm131` lost
`bounds.day_start < started_at` and both `test_pdm54` tests lost a withdrawn
`plan_day_start` / `plan_day_end` precondition, because PD-M14 withdrew the
behaviour those lines asserted. The three are tabulated in
`docs/unused-docs/changes/2026-11-08-plan-day-tests-follow-pd-m14.md`. No `src/` behaviour
changed in this batch.

| Spec ID | Description | Implementation | Test | Status |
|---|---|---|---|---|
| PDT-M1.1 | An outside block is drawn, reached by lunch over its box instead of a tighter Day End | unchanged `src/getmoredone/time_block_layout.py::build_day_grid` (lunch branch) | `tests/test_plan_screen.py::test_tgm31_an_outside_block_is_drawn` | done |
| PDT-M1.2 | A descendant of an outside row starts a drag — the test takes the title label's inner `tkinter.Label`, the deepest child the walk reaches, and asserts the binding is on it, not that every descendant has one and not that a drag begins | unchanged `src/getmoredone/screens/plan.py` (PD-M13 binding walk) | `tests/test_plan_screen.py::test_every_part_of_an_outside_row_starts_a_drag` | done |
| PDT-M1.3 | The screen passes `drag_schedule_box_height_px` through to the outside holder, and the test proves the holder is an outside one | `src/getmoredone/screens/plan_blocks.py::build_outside_group` (`height=chip_height`, unchanged) | `tests/test_plan_screen.py::test_pbm55_the_settings_reach_the_outside_group_on_screen` | done |
| PDT-M1.4 | The group does not outlive the day that had one | unchanged `src/getmoredone/screens/plan.py::load_blocks` (the `else` branch) | `tests/test_plan_screen.py::test_the_outside_group_does_not_outlive_the_day_that_had_one` | done |
| PDT-M1.5 | Eight outside blocks scroll rather than push the item list off the pane | unchanged `src/getmoredone/screens/plan.py` (`outside_frame` as `CTkScrollableFrame` at `OUTSIDE_GROUP_HEIGHT_PX`) | `tests/test_plan_screen.py::test_the_outside_group_scrolls_instead_of_growing_past_the_pane` | done |
| PDT-M1.6 | The group takes no room on a day without one | unchanged `src/getmoredone/screens/plan.py::load_blocks` (`grid()` / `grid_remove()`) | `tests/test_plan_screen.py::test_the_outside_group_takes_no_room_on_a_day_without_one` | done |
| PDT-M2.1 | A drop on an end of a non-work day asks nothing and writes the block | unchanged `src/getmoredone/screens/plan.py::extend_day_for`, `::_require_block_day` | `tests/test_plan_screen.py::test_pdm131_a_drop_on_an_end_of_a_non_work_day_extends_the_day` | done |
| PDT-M2.2 | The block lands at a negative box, earlier than the day start, at this date only | unchanged `src/getmoredone/time_block_layout.py::extended_span` | same test (`slot_index == -1`, `start_time == "07:30"`, and `_grid.span.first == -1` for the day it draws). **"At this date only" is not asserted there** — no other date's blocks are read; it is held by `tests/test_plan_screen.py::test_pdm141_a_drop_leaves_every_other_date_alone` | done |
| PDT-M2.3 | The status names the day it now shows and that it is not a regular work day | unchanged `src/getmoredone/screens/plan.py::extend_day_for` status | same test | done |
| PDT-M2.4 | The withdrawn `bounds.day_start` assertion is recorded as withdrawn, not silently dropped | — | **no test.** The record is a docstring in `tests/test_plan_screen.py`, and `tests/test_traceability_refs.py` scans `src`, `tools`, `conftest.py` and this file only — never `tests/` — so nothing enforces that pointer | done by review, not by test |
| PDT-M3.1 | A drop writes no Day Settings hours, in both directions, so `plan_day_shape_unconfirmed` cannot change through this path | unchanged `src/getmoredone/screens/plan.py::extend_day_for` (writes no settings) | `tests/test_plan_settings.py::test_pdm54_extending_the_day_is_not_confirming_it`, `tests/test_plan_settings.py::test_pdm54_an_already_confirmed_day_stays_confirmed` | done — **the falsifiable content is the hours and the file**, which the mutation gate turned red. The two `plan_day_shape_unconfirmed` assertions restate their own preconditions: no path reachable from `extend_day_for` writes that flag, the Day Settings dialog being its only writer. They are kept as a tripwire for a reintroduced settings write, not as this criterion's proof |
| PDT-M3.2 | The settings file is not written at all by a drop | — | `tests/test_plan_settings.py::test_pdm54_extending_the_day_is_not_confirming_it` (the file is unchanged byte for byte). The plan asked that **each** of the two `test_pdm54_*` docstrings name the stricter guard; one does and the second says only "see the test above", which is a fourth departure from the plan and is not in its list of three | done — the stricter guard is `tests/test_plan_screen.py::test_pdm141_a_drop_on_earlier_never_calls_save`, which asserts `save` was not called rather than that the bytes survived |
| PDT-M4.1 | `test_every_referenced_test_name_exists` passes; 8 references repointed and 1 dropped across 3 rows of this file, and 3 `Tests:` lines in 2 source files | `src/getmoredone/screens/plan.py`, `src/getmoredone/time_block_layout.py`, this file | `tests/test_traceability_refs.py::test_every_referenced_test_name_exists` | done |
| PDT-M4.2 | `test_every_referenced_test_file_exists` passes | **CLOSED 2026-11-08 by the PRIT batch**, the way it had to be: `src/getmoredone/models.py` named two test files and three tests for PRI-M1/M2 that had never existed, and the two files were written (`750afe6`) rather than the `Tests:` lines deleted. It was recorded `not done` in this batch because closing it was another batch's work, not because it was unclosable. | `tests/test_traceability_refs.py::test_every_referenced_test_file_exists` — green | done |
| PDT-M5.1 | `BACKLOG.md`'s "What `main` needs" section is rewritten to the real state | — | **not code-testable** — `BACKLOG.md` items 1, 2 and 4 | done (by review) |
| PDT-M5.2 | `docs/spec_coverage.md` gains the PDT rows and loses the dead references | — | **not code-testable** for the rows; the references are held by `tests/test_traceability_refs.py::test_every_referenced_test_name_exists` | done (by review) |
| PDT-M5.3 | The handoff note exists, from the template, with its required fields | — | **not code-testable** — `docs/unused-docs/changes/2026-11-08-plan-day-tests-follow-pd-m14.md` | done (by review) |
| PDT-M5.4 | `docs/DOCUMENTATION_INDEX.md` lists this plan and the handoff note | — | **not code-testable**, and nothing enforces the index (PLC-A5). The note is listed inside the plan's entry rather than as an entry of its own, as every handoff note is | done (by review) |
| PDT-M5.5 | `NOTES.md`'s "Where `main` stands" is updated to the real red count | — | **not code-testable** — `NOTES.md`. It read ten closed / ten left in three groups when this criterion was met; the PRIT batch closed the eleventh and rewrote it to eleven closed / nine left in two groups (`f3937d3`). The criterion is "updated to the real count", so it stays `done` against the current file rather than against that snapshot | done (by review) |
| PDT-N1 | `refs/heads/claude/plan-day-range-pdm13` is superseded, not merged or lost | a git ref at `c8125af` | **not code-testable** — recorded in `BACKLOG.md` item 1 and the handoff note | done (by review) |
| PDT-N2 | Each rewrite still protects what the test it replaced protected | — | **not code-testable** — the old-vehicle/new-vehicle table in `docs/unused-docs/changes/2026-11-08-plan-day-tests-follow-pd-m14.md`, read by the cold sweep | done (by review) |

## PRIT — the tests PRI-M1 and PRI-M2 shipped without (2026-11-08)

Plan: [`docs/unused-docs/implementation_plan_2026-11-08_pri_tests.md`](implementation_plan_2026-11-08_pri_tests.md)
Spec: [`docs/unused-docs/implementation_plan_2026-11-08_priority_defaults_and_cap.md`](implementation_plan_2026-11-08_priority_defaults_and_cap.md)

The criterion IDs are the spec's own, verbatim. The implementation was already
on `main` (`9420927`) with no test of any kind, so every row below is a test
written against code that was not changed — the `Where` column names what the
test reaches, and nothing in it moved in this batch except two comments.

PRI-M3 is **not built** and has no rows here. It is a feature change — one
shared width constant threaded through five list screens and `today.py`'s
header — filed as `PRIT-N1`, not a test gap.

| ID | Criterion | Where | Test | Status |
|---|---|---|---|---|
| PRI-M1.1 | The floor is the minimum of each factor's own scale, not a literal; renumbering a scale moves it | unchanged `src/getmoredone/models.py::PriorityFactors.lowest`, `::floor` | `tests/test_priority_floor_and_cap.py::test_prim11_the_floor_is_the_minimum_of_each_scale` (4 cases) and `::test_prim11_renumbering_a_scale_moves_its_floor` (4 cases, a scale whose minimum is 7). **The second is the one that holds the criterion**: with the scales as shipped every floor is 1 or 2, so hard-coding `1,1,2,2` leaves the first green — mutation D | done |
| PRI-M1.2 | A create with no factors and no Defaults stores `1, 1, 2, 2` and score 4 | unchanged `src/getmoredone/db_manager.py::create_action_item` | `::test_prim12_a_new_item_is_never_unscored` (read back from the database, not from the in-memory object) | done |
| PRI-M1.3 | A who default and a system default both outrank the floor | unchanged `src/getmoredone/db_manager.py::_apply_defaults` | `::test_prim13_defaults_outrank_the_floor` | done |
| PRI-M1.4 | A partial default fills only what it names; the floor fills the rest | same | `::test_prim14_the_floor_fills_only_what_is_missing` | done |
| PRI-M1.5 | An explicitly set factor is never lowered, including on `apply_defaults=False` | unchanged `src/getmoredone/models.py::apply_priority_floor` | `::test_prim15_an_explicit_factor_survives_the_floor` | done |
| PRI-M1.6 | `update_action_item` on a row whose factors are `None` leaves them `None` and the score 0 (D3) | the **absence** of a second `apply_priority_floor` call site — `grep -rn 'apply_priority_floor(' src/` returns two lines, the definition in `models.py` and one call, `src/getmoredone/db_manager.py:172`, on the create path. So: one definition, one call, that call on create. (This cell has carried two wrong versions of the measurement: first that a bare grep of `db_manager.py` returns one line, when it returns the import and the call; then that the call-only grep returns one line, when it also matches the `def`.) | `::test_prim16_editing_an_unscored_row_does_not_backfill` — a dirty-state test (P8): written, re-read, cleared, updated, re-read, updated again | done |
| PRI-M1.7 | The new-item editor shows the floor before the first save | unchanged `src/getmoredone/screens/item_editor.py::apply_defaults_to_form` | `tests/test_priority_floor_form.py::test_prim17_the_new_item_form_shows_the_lowest_factors` and `::test_prim17_a_default_still_shows_instead_of_the_floor` | done |
| PRI-M1.8 | The editor on an **existing** unscored row leaves its comboboxes empty | unchanged `src/getmoredone/screens/item_editor.py::load_item_data` | `::test_prim18_an_existing_row_is_not_shown_a_floor_it_does_not_have` | done |
| PRI-M2.1 | `MAX_SCORE == 9999`, four digits, above the top `PRIORITY_BANDS` threshold | unchanged `src/getmoredone/models.py::PriorityFactors.MAX_SCORE`, `src/getmoredone/time_block_layout.py::PRIORITY_BANDS` | `tests/test_priority_floor_and_cap.py::test_prim21_the_cap_is_four_digits_and_leaves_every_band_reachable` | done |
| PRI-M2.2 | All 256 combinations are `min(product, MAX_SCORE)`: 223 unchanged, 33 clamped | unchanged `src/getmoredone/models.py::priority_score_from_factors` | `::test_prim22_every_factor_combination_is_capped` — exact counts, not floors; also asserts the four distinct capped raws, that 6400 is the highest below and that no raw equals the cap, which is what makes a stored 9999 mean "capped" | done |
| PRI-M2.3 | A missing or zero factor is still 0 — not the cap, not the floor | same | `::test_prim23_a_missing_factor_is_still_unscored` (8 cases: `None` and `0` in each of the four positions) | done |
| PRI-M2.4 | The **stored** row is capped on create and on update | unchanged `::create_action_item` and `::update_action_item`, both via `update_priority_score` | `::test_prim24_the_stored_score_is_capped_on_create_and_on_update` | done |
| PRI-M2.5 | One function computes the score; no module multiplies the four factors itself | `src/getmoredone/models.py`, `screens/item_editor.py`, `screens/inline_editors.py` | `::test_prim25_only_one_function_multiplies_the_factors` — AST walk over the whole module, **exact count of 0**, parsed not grepped, and **not filtered by operand name**. The first version matched only operands named `importance`/`urgency`/`size`/`value`, which left it blind at the one site PRI-M2 exists to protect: `screens/inline_editors.py::update_score` already names its factors `i`, `u`, `s`, `v`, so a re-introduced `i * u * s * v` kept the guard green at 0. Measured: the three modules hold no four-operand product of any kind, so the strict form is achievable. **Five** positive controls — `::test_prim25_the_product_detector_finds_a_product` at four namings, including the single letters, and `::test_prim25_the_product_detector_excuses_the_one_scorer`; mutations F, G and H confirm all five load-bearing. **What the walk still cannot see is the larger half**, and the criterion does not rest on it: the real scorer accumulates in a loop, so a copied loop, a `reduce`, a `math.prod`, intermediate variables, `*=`, or any `/` in the chain is not a four-operand product and is invisible. PRI-M2.5 is actually held by PRI-M2.6's behavioural test at both render sites; this walk is the cheap structural check beside it | done |
| PRI-M2.6 | Both score labels say when the score was capped | unchanged `src/getmoredone/models.py::priority_score_label`, and both render sites | the model boundary in `::test_prim26_the_label_says_capped_only_above_the_cap` (6400 and 12800, the two numbers either side of the cap), and both sites driven as behaviour in `tests/test_priority_floor_form.py::test_prim26_a_capped_label_says_it_is_capped` | done |

PRI-M2.7 is **retired**, not done: it asserted that `time_block_layout.py::priority_band` still classified pre-cap rows, and PBG-M5 deleted that function. The reason is filed in `docs/unused-docs/implementation_plan_2026-11-12_plan_priority_badge.md`.

### Human review required (not code-testable)

| ID | What | Status |
|---|---|---|
| SSC-1 (spec half) | The PRI plan and `docs/DOCUMENTATION_INDEX.md` both headed themselves "awaiting approval; no implementation code written" over code on `main` since `9420927`. Both now name what is built and what is not | done (by review) — `PRI-A1`–`PRI-A4` are still filed nowhere, so `SSC-1` stays open for that part |
| PRIT-N1 | PRI-M3, the four-digit column, filed rather than built | **not done, by decision** — `BACKLOG.md` |

### Final test counts

35 tests across the two new files. `tests/test_priority_floor_and_cap.py` 31
(the parametrized rows counted individually), `tests/test_priority_floor_form.py` 4.
It was 27 + 4 until the cold pass's medium 2 added four more controls to the
PRI-M2.5 walk.
Measure rather than trust this number:
`GETMOREDONE_NO_MAPPED_WINDOWS=1 nice -n 19 taskpolicy -b ./venv/bin/python -m pytest tests/test_priority_floor_and_cap.py tests/test_priority_floor_form.py -q`.

### Mutation gate

Eight mutations, each restored verbatim and the suite re-run. A–F were run
when the tests were first written; G and H when the cold pass's medium 1 was
fixed.

| | mutation | result |
|---|---|---|
| A | the `min(score, MAX_SCORE)` cap removed from the scorer | 4 failed |
| B | `apply_priority_floor` made a no-op | 8 failed |
| C | the capped branch removed from `priority_score_label` | 2 failed |
| D | `floor()` hard-coded to `1,1,2,2` | 4 failed — all four renumber cases; the plain minimum test stayed green, which is why PRI-M1.1 needs both |
| E | the form's floor loop disabled in `apply_defaults_to_form` | 2 failed |
| F | the AST product detector made blind | 1 failed — the positive control |
| G | the detector's operand-name filter reinstated (the cold pass's medium 2) | 4 failed — the three controls whose operands are not the field names, plus the `skip_functions` control. This is the direct proof the name filter was the hole: `i * u * s * v` is how `inline_editors.update_score` already writes its factors |
| H | `skip_functions` made a no-op | 1 failed — `::test_prim25_the_product_detector_excuses_the_one_scorer`, the only caller that passes it. **The guard itself excuses nothing**, because the real scorer holds no four-way product to excuse; the parameter is covered so it is not silently broken for whoever first needs it |

A–E were restored with `git checkout --` and confirmed byte-identical by
`git diff --quiet`. F mutated a file still untracked at the time, where
`git checkout --` has nothing to restore from and `git diff --quiet` passes
trivially: it reported success and restored nothing. That file was put back by
an exact-match replace of the verbatim original and the suite re-run. Recorded
because the harness's report was wrong, not because the restore was.

---

## SST — the status claims no one checks (2026-11-08)

Spec and plan: `docs/unused-docs/implementation_plan_2026-11-08_status_claims.md`.
Note: `docs/unused-docs/changes/2026-11-08-status-claims.md`.
Closes `BACKLOG.md`'s `SSC-1` (second clause) through `SSC-10`, nine filings.

No file under `src/` is touched. Every row below is a document or a guard.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| SST-M1 | every stale "no implementation code written" status line states what is built, and names the evidence | seventeen lines in sixteen documents under `docs/` | `tests/test_doc_status_claims.py::test_sstm1_no_document_claims_unwritten_code_outside_the_register` | done |
| SST-M2 | a document may claim unwritten code only from an explicit register, and a register entry must still carry the claim | `DRAFTS_NOT_BUILT`, one entry: the CIP spec | `::test_sstm1_no_document_claims_unwritten_code_outside_the_register` (set equality both ways), `::test_sstm2_the_register_guard_can_fire` | done |
| SST-M3 | the WTP count stated once and correctly wherever it is stated | `docs/spec_2026-11-08_weekly_tactic_as_parent.md` §6, `BACKLOG.md`'s header paragraph | `::test_sstm3_the_wtp_criterion_count_is_what_the_spec_lists` — recounts the spec's rows, asserts the prose figure matches | done |
| SST-M4 | the WTP spec does not deny its own outstanding items | same file, §6 summary | `::test_sstm4_the_wtp_spec_does_not_deny_its_own_outstanding_items` | done |
| SST-M5 | every `file::symbol` in a coverage Implementation column resolves | the `RP-2.5` row, repointed at `db_manager.py::update_action_item` | `::test_sstm5_every_implementation_reference_resolves`, `::test_sstm5_that_guard_can_fire` | done |
| SST-M6 | `PLC-A5` no longer asserts a footer that was rewritten | the `PLC-A5` filing in `BACKLOG.md` | none — prose; verified by reading, and the index records what the footer used to say | done |
| SST-M7 | `UPD-A13` and `PLC-A5` name each other | both filings in `BACKLOG.md` | `::test_sstm7_the_two_filings_of_the_index_gap_cross_reference` | done |
| SST-M8 | no markdown cites the four chronic documents by line number | twelve cites in nine documents | `::test_sstm8_the_chronic_documents_are_not_cited_by_line_number`, `::test_sstm8_that_guard_can_fire` | done |
| SST-M9 | `PRI-A1`–`PRI-A4` are filed | a new section in `BACKLOG.md`, with two of the plan's four descriptions corrected | `::test_sstm9_every_promised_pri_adjacent_item_is_filed` | done |
| SST-M10 | the batch's records exist | this section, the note, the `BACKLOG.md` closure table, `NOTES.md`, `docs/DOCUMENTATION_INDEX.md` | `::test_sstm10_every_record_of_this_batch_exists_and_names_it` | done |

### Not code-testable

| | item | status |
|---|---|---|
| SST-N1 | **That a corrected status line is true.** The register guard proves no document claims unwritten code outside the register; it cannot prove the replacement sentence describes the code. The evidence is named per document in the plan's §1.1 and was measured there — a coverage file's `done` count, or the module. | **not done**, as foreseen. Re-readable from §1.1 without rebuilding the measurement. |

### Test counts

Collect them rather than trusting this sentence: run the suite's collection
over `tests/test_doc_status_claims.py` with `--collect-only -q` and read the
last line.

Eleven tests: **eight guards and three companions** proving a guard can fire.
First corrected 2026-11-09 by the first cold pass, which counted them (this
said six and four), then again by the second, which added SST-M10's guard. The
five guards without a companion — SST-M4, SST-M7, SST-M9, SST-M10 and the
second half of SST-M3 — each assert on a named anchor in a named file, so one
that stopped finding its subject fails on the anchor rather than passing
vacuously. That is weaker than a companion and is filed as `SST-A4`.

Two counts are exact rather than floors (35 plan/spec documents, 186
implementation references), for the reason `SST-A1` files. The markdown walk
is checked by membership — the four chronic documents, `NOTES.md`, and one file
from each directory markdown lives in — rather than by a count: it held a floor
of 200 against 245 files, which is the defect `SST-A1` files, and an exact
count there would go red on every batch, because every batch adds a handoff
note.

The reference count went 185 → 186 when this section was written, because the
`SST-M5` row above names the method it repointed to, and that row is itself one
of the references the guard reads. An exact count announces that; a floor would
have absorbed it silently, which is the whole argument in `SST-A1`. (It is not
named again in this paragraph for the same reason — each mention in `::` form
is another reference, and the count is the point.)

### Mutations

Twenty, each restored with the verbatim original and confirmed
byte-identical by sha256 rather than by `git diff` — two of the files were
untracked when the first mutations ran, which is the state that made a
`git checkout --` restore report success while restoring nothing in the PRIT
batch. A to H were run as the guards were written, I to L on 2026-11-09 against
the assertions the first cold pass changed, M to R the same day against the
assertions the second one changed, and S and T against
`tests/test_traceability_refs.py`, which the third one changed.

| | mutation | result |
|---|---|---|
| A | a stale status line returns to the time-blocks plan | 1 failed (SST-M1) |
| B | the register loses its one true entry | 1 failed (SST-M1, the first direction) |
| C | the WTP count goes back to 38 in `BACKLOG.md` | 1 failed (SST-M3) |
| D | the denial of outstanding items returns to the WTP spec | 1 failed (SST-M4) |
| E | the dead `_update_action_item` name returns to `RP-2.5` | 1 failed (SST-M5) |
| F | a line cite returns to the time-blocks plan | 1 failed (SST-M8) |
| G | `### PRI-A3` renamed to `### PRI-A3x` | **passed before the fix**, 1 failed after. SST-M9 matched the name as a substring of a longer heading |
| H | `_filing_body` left taking its slice from the first mention of a name | **passed before the fix**, 1 failed after. The slice began at byte 0 and the guard asserted the whole file contains both names |
| I | a `## Status` heading with "awaiting approval; no code written" on the line below it, in the time-grid plan | 1 failed (SST-M1). Before the cold pass widened the guard this was **green**: the claim did not begin the line |
| J | §6's summary alone goes back to "all 40 criteria" | 1 failed (SST-M3). Before the cold pass this was **green**: the assertion was a whole-file substring, and the spec's corrected status line also states the count, so §6 could rot untouched |
| K | the WTP handoff note alone goes back to 38 | 1 failed (SST-M3). Before the cold pass the note was not in any guard's domain, and it had kept 38 after every other document was corrected |
| L | the markdown walk stops reaching `docs/unused-docs/changes/` | 1 failed (SST-M8's companion). Before the cold pass the companion asserted a floor of 200 against 245 files, so losing a whole directory was **green** |
| M | a claim on the third non-blank line of a `## Status` section | 1 failed (SST-M1). Green until the second cold pass: the heading rule read a two-line window, and a status section longer than two lines is the normal shape here |
| N | `BACKLOG.md`'s WTP sentence goes back to 40 | 1 failed (SST-M3). Green before: the only `BACKLOG.md` assertion was that the string "all 38 criteria" was absent, so every other wrong figure passed |
| O | the index's WTP entry goes to "39 of 39" | 1 failed (SST-M3). Green before: `docs/DOCUMENTATION_INDEX.md` was in no guard's domain, and it was one of the three documents that disagreed in the original defect |
| P | a line cite written as a bare basename plus a line number — no `docs/` prefix — added to `NOTES.md` (described, not written out: the widened pattern reads this file) | 1 failed (SST-M8). Green before: the pattern required the `docs/` prefix for three of the four chronic documents. No such cite existed, so the hole was latent |
| Q | `NOTES.md` stops naming any `SST-…` id | 1 failed (SST-M10) — the guard that replaced "the docs-sync gate" |
| S | a dead test name returns to a coverage sidecar | 1 failed (`test_every_referenced_test_name_exists`). Green before the third cold pass widened `SCANNED` to the whole `docs/spec_coverage*.md` family: two such names were live on rows marked `done`, one of them a test that has never existed |
| T | `SCANNED`'s coverage entry narrows back to the single file | 1 failed (`test_this_guard_can_actually_fire`). The floor of 140 it replaced passed this. First attempt proved nothing — the string occurred twice, so the mutation narrowed the guard and its own check together; re-run against the `SCANNED` line alone |
| R | the PRI plan names all four `PRI-A` items instead of its two endpoints | 1 **passed**, which is the point: SST-M9 asserted the set of names equalled the two endpoints, so the natural edit now that the four are filed turned it red with nothing wrong. It now checks that every name is inside the promised range |
| U | `BACKLOG.md`'s WTP figure goes back to 40 | 1 failed (SST-M3). Still red after the fourth cold pass loosened the assertion from a seven-word prose fragment to the figure alone |
| V | `_status_documents()` narrows to the plan family, dropping `docs/spec_*.md` | 1 failed (SST-M2's companion). The exact count of 35 it replaced also failed this; what the count *additionally* failed on was a new plan document, which is not a defect |
| W | `_implementation_references()` narrows to `docs/spec_coverage.md` alone | 1 failed (SST-M5's companion). Same shape as V: the count of 186 caught this too, and also caught every new coverage row |
| X | §6's summary goes back to "all 40 criteria" (the status line left correct) | 1 failed (SST-M3). First attempt skipped — the string occurs twice in the file — and re-run against the §6 slice by offset |
| Y | the index's WTP entry goes to "41 of 39 criteria" | 1 failed (SST-M3), after the assertion was loosened to accept the `m of n` phrasing a part-built spec needs |


G and H are the two guards that shipped unable to fail. Both were found by
asking what the assertion would accept, not by running it, and both are the
batch's own subject appearing in the batch's own tooling.

**Twelve of the twenty-five were green when first run** against the assertion as it
then stood: G and H as shipped, I to L against the assertions the first cold
pass had to change, M to P against the assertions the second one had to change,
and S and T against the one the third one had to. R is the opposite failure —
an assertion red on a correct edit. U to Y found nothing new, which is what the
fourth cold pass's family predicts: it looked for assertions that fire on
*correct* future work, and a mutation cannot show that. Those were measured
against git history instead — the document count took three values over the last
40 first-parent commits, and the reference count four values over the last 30 —
and U to Y exist to prove the loosened assertions still fail on the defect. That is thirteen of twenty-five mutations
finding something, in a batch whose subject is claims nothing checks.

The pattern is not that the guards were careless; each was green when written,
and each was written by someone who had just read the defect it was for. It is
that a guard is worth only the question "what would this accept?", and that
question is answered badly by whoever wrote the assertion. Every one of the four cold
passes found its defects by asking it, not by running anything. The fourth
added a second question: what would this *reject*?

## CIG — the nine tests CI has been red on (2026-11-09)

Spec and plan: `docs/unused-docs/implementation_plan_2026-11-09_ci_green.md`.
Note: `docs/unused-docs/changes/2026-11-09-ci-green.md`.
Closes `BACKLOG.md`'s `WTP-A11`, its item 3 and its item 5.

No file under `src/` is touched. Every row below is a test or a document.

The nine are the failures of run 42586742228 at `1eb6ef4`, which are the same
nine names as run 42574953009 at `a2c3124`: the SST batch changed none of them.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| CIG-M1.1 | one shared probe for whether a window this display never maps still reports `-topmost` back, asked once per session against a real window | `tests/display_capabilities.py` (`_PROBES`, `_ask_the_display`, `honours`) | `tests/test_display_capabilities.py::test_cigm11_cigm12_the_probe_agrees_with_the_display` (parametrised; one test carries both IDs) | done |
| CIG-M1.2 | the same for `-alpha` | same module, the `-alpha` row of `_PROBES` | same test, the `-alpha` parameter | done |
| CIG-M1.3 | a missing capability is a **skip naming the attribute**, never a pass; and an unknown attribute is an error, not a skip | `tests/display_capabilities.py` (`require`, and `honours` raising `KeyError` off `_PROBES`) | `::test_cigm13_the_precondition_skips_rather_than_passing`, `::test_cigm13_an_unknown_attribute_is_an_error_not_a_skip` | done |
| CIG-M1.4 | the eight display-dependent tests use the shared precondition, and the one private copy is gone | `require("-topmost")` in `tests/test_timer_session_endings.py` (T5.1, T5.2, T5.6, T5.7), `tests/test_weekly_tactic_surfaces.py` (WT-M6b.6), `tests/test_weekly_tactic_completion_widgets.py` (in place of its own skip block); `require("-alpha")` in `tests/test_tk_offscreen.py` (two) | `::test_cigm14_the_private_copy_of_the_precondition_is_gone` (the registry half is superseded -- see CGH below) | superseded 2026-11-11 by `CGH-M4.1`, which detects read-backs instead of listing the tests that already ask (`CIG-A1`). `EXPECTED_CALLERS` and its set-equality test are deleted |
| CIG-M1.5 | the precondition must not become a way to skip on a machine that honours the attribute | same module | `::test_cigm15_the_precondition_does_not_skip_where_the_attribute_works` | done |
| CIG-M2.1 | `test_updm14_zero_width_body_is_a_noop` forces the one number the code reads, rather than resizing a real widget and hoping every display agrees | `tests/test_unified_panel_design.py` — `body.winfo_width = lambda: body_width`, against `src/getmoredone/screens/split_panel.py:132` which reads `self.body.winfo_width()` | `::test_updm14_zero_width_body_is_a_noop` | done — **and twice built on an unmeasured cause before this.** A fixed-width holder was withdrawn when the body turned out to report 1px whatever the holder did; cancelling the root's `wm geometry` was withdrawn when the cold pass pointed out the root is set to 1400x900 by `_root()` and 1208 is the body's own request. The X11 cause is still undiagnosed: `CIG-A8` |
| CIG-M2.2 | that test still fails loudly if the narrow reading does not take | same test — the precondition assertion is kept, now against the stub | same test | done — mutation AE |
| CIG-M3.1 | PB-M6.1's row test measures the surviving design: the text at the top, the slack below it | `tests/test_plan_screen.py::test_pbm61_a_tall_row_keeps_its_slack_below_its_text` (renamed), asserting `title.winfo_y() + title.winfo_height() <= row.winfo_height() // 4` | that test | done — repo test rule (b) and (c), stated in its docstring: the behaviour changed with PD-M1, and the floor it replaced was satisfied by the broken layout |
| CIG-M3.2 | the rewritten test fails on the defect PB-M6.1 was written for | — | proved by mutation AD below | done |
| CIG-M4.1 | `conftest`'s documented count of tests that build real windows stays true after the rename | unchanged `conftest.py` and `CLAUDE.md` — the rename does not change the count | `tests/test_ci_contract.py::test_the_documented_mapped_window_count_is_the_real_one` (existing) | done |

### Not code-testable

| | item | status |
|---|---|---|
| CIG-N1 | **That CI is green.** No test can assert the state of a GitHub run from inside the suite. | **done** — run 42592428542 at `abf0125`: 2654 passed, 10 skipped on each of 3.11, 3.12 and 3.13. The first green run of this workflow since at least `3f705b4`. Recorded by run id in `docs/unused-docs/changes/2026-11-09-ci-green.md`, which is the only place it can be. |

### Test counts

324 passed, 4 skipped over the six touched test files plus the new one, with
`GETMOREDONE_NO_MAPPED_WINDOWS=1`; 134 passed, 3 skipped over the three files
the cold pass's own fixes touched. The full suite was not run locally, by the
standing throttle; CI runs it.

### Mutations

Seven, each restored with the **verbatim** original and the restore confirmed by
sha256. Two were green on the first attempt and both were instructive rather
than incidental.

| | mutation | result |
|---|---|---|
| Z | `frame.grid_rowconfigure(0, weight=1)` back into `build_item_row` — the defect PB-M6.1 was written for | 1 failed — the test as a whole. What it did **not** show is that the assertion it was aimed at discriminates: the cold pass then measured the broken state and found the title at y=100 in a 274px row, which leaves 154px below it and satisfies the `below >= height // 2` floor. The assertion was replaced and the same mutation re-run as AD |
| AA | `PD_BLOCKED_TEXT = "already blocked"` in place of the glyph | **green — proved nothing.** The test reads `PD_BLOCKED_TEXT` too, so the mutation moved the expectation with the code. Re-run by moving the marker to `row=1`, which is the thing the assertion is about: 1 failed |
| AB | `require("-topmost")` deleted from T5.1 | 1 failed (`::test_cigm14_every_display_dependent_test_uses_the_shared_precondition`) |
| AC | the fixed-width holder stopped forcing the width | **green twice, and withdrawn with the fix it tested.** `body.grid_forget()` is a no-op before `grid(in_=…)`, and `holder.grid_propagate(True)` changed nothing either — measurement then showed the body reports 1px whatever the holder does, so the holder passed for a reason nobody had established. Replaced by the stub, measured by AE |
| AD | Z's mutation against CIG-M3.1's replacement assertion | 1 failed, 10 passed |
| AE | `body.winfo_width = lambda: body_width` removed | 1 failed — the precondition, which is CIG-M2.2 |
| AF | `require("-topmost")` deleted from WT-M6b.6 | 1 failed (the registry) |

### CGH — what replaced CIG-M1.4, and the three items beside it (2026-11-11)

Plan: `docs/unused-docs/implementation_plan_2026-11-11_ci_guard_honesty.md`.
Closes `BACKLOG.md`'s `CIG-A1` to `CIG-A4`. No file under `src/` is touched.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| CGH-M1 | the real-data guard's verdict is a function of the fingerprints and whether an app process is up; a verdict blames a test exactly when it fails the run | `conftest.py` (`_user_data_fingerprint` — both files hashed, `guard_verdicts`, `app_is_running`, `GUARD_EXPLANATIONS`, `GUARD_FAILING_VERDICTS`, `guard_report`, `guard_should_fail`) | `tests/test_settings_isolation.py::test_cghm11_the_guard_verdict_is_a_function_of_the_fingerprints` (10 cases, both keys), `::test_cghm12_a_verdict_blames_a_test_exactly_when_it_fails_the_run`, `::test_cghm12_a_timestamp_move_leaves_the_run_green`, `::test_cghm13_a_content_change_with_the_app_up_is_reported_not_failed`, `::test_cghm13_the_database_is_hashed_not_just_sized`, `::test_cghm14_the_app_pattern_does_not_match_the_suites_own_launches`, `::test_cghm14_app_detection_cannot_hang_or_raise` | done — mutation-proved nine ways. The cold pass reversed the plan's third decision: see the amendment in the plan file |
| CGH-M2 | T5.6 and T5.7 measure the depth counter without a window manager | `tests/test_timer_session_endings.py` (`_TopmostSpy`) | `::test_t56_a_second_modal_does_not_hand_the_flag_back_early`, `::test_t57_an_unbalanced_resume_does_not_break_the_next_modal` | done — both red against the original bugs (no depth count; no clamp) |
| CGH-M3 | the two `-alpha` read-backs assert on CI instead of skipping | `tests/test_tk_offscreen.py` — both mapped; WL-5's withdraw assertions split from its read-back | `::test_alpha_still_passes_through_the_attributes_wrapper`, `::test_a_raw_tkinter_window_is_transparent_when_mapped`, count via `tests/test_ci_contract.py::test_the_documented_mapped_window_count_is_the_real_one` (25) | done — CI run 43162159433 on `1faf21a`, 2862 passed / 6 skipped on each of three Python versions, no failures. 5 display skips, exactly as predicted: 4 `-topmost` read-backs plus the `-topmost`-honouring one. Both `-alpha` skips gone |
| CGH-M4 | a detector in place of the registry, and the display-dependent count asserted exactly | `tests/test_display_capabilities.py` (`_scan`, `_read_backs`, `EXEMPT_FROM_THE_PRECONDITION`) | `::test_cghm41_every_real_read_back_asks_or_maps`, `::test_cghm42_a_new_offender_is_detected` (4 shapes), `::test_cghm43_the_display_dependent_count_is_exact` | done — found three unguarded read-backs the registry could not: T5.3 and both `-topmost` silencing tests, each asserting a negative a display reporting nothing satisfies for free. A helper that builds its own window was invisible to the first version (cold pass, 2026-11-11): 8 read-backs became 9, and the one that must not ask is now named, with its reason, and counted |

## SAG — the status guard as an allow-list, and the gate that never ran (2026-11-09)

Spec and plan: `docs/unused-docs/implementation_plan_2026-11-09_status_allow_list.md`.
Note: `docs/unused-docs/changes/2026-11-09-status-allow-list.md`.
Closes `BACKLOG.md`'s `SST-A3` (high) and `SST-A8` (medium).

No file under `src/` is touched. `tools/agents/check_docs_sync.py` is the one
module changed, and the change is an extraction: the decision moved out of
`main()` into a function the suite can call.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| SAG-M1.1 | a document's first status claim must **match** a recognised form; an unrecognised sentence fails | `tests/test_doc_status_claims.py` (`_STATUS_FORMS`, **four** named forms — `superseded`, `draft`, `not-built`, `built`, in that order — with `_BUILT_SHAPES`, `_NEGATION`, `_CANCELLED`, `registered_claim_is_unbuilt`, `classify_status_claim`) | `::test_sagm11_every_status_claim_matches_a_recognised_form` | done — and **rewritten twice by cold passes**. It was five forms: `built`, `approved-and-built` and `partly-built`, one rule written three times, each with a prefix enumerating the punctuation an ID list may contain; the enumeration had been widened once and still rejected `&` and `:`, so the third pass replaced the three with a built word anywhere in the first sentence. The fourth pass measured that as **two highs**: `"Spec complete, implementation not started."` and `"Design done, no code yet."` classified as `built`, which the deny-list this guard replaces would have caught, and an unanchored form tried first shadowed the three anchored ones, so `"Draft — design complete, awaiting approval"` was `built` as well. The form is anchored again, as four named shapes in `_BUILT_SHAPES` — leads with the state, digits and punctuation only before it, a predicate after `is/are/was/were`, or an approval and a build in one sentence — and the unbuilt forms are tried first. Nothing else is a built claim |
| SAG-M1.2 | the sentences a deny-list cannot reach are rejected: an approval state, a question, silence, a built word the next word negates | same | `::test_sagm12_an_unrecognised_status_claim_is_rejected` — 19 rejected and 29 accepted (counted by AST over the test's two loops; it was 13 and 15 before the third and fourth cold passes added their measured cases), each a sentence this repo has written or would write | done |
| SAG-M1.3 | an unbuilt claim must be registered, and a registered document whose claim became a built form must leave the register | `DRAFTS_NOT_BUILT`, unchanged, now read through `registered_claim_is_unbuilt` | `::test_sagm13_the_draft_register_holds_both_directions`, and `::test_sstm2_…`, which asked the **deny-list** the same question until the third cold pass found the double bind | done — a document headed `Status: Draft.` classified as `draft`, so `SAG-M1.3` required it to be registered, and registering it made `test_sstm2` red, because `_NOT_BUILT` does not accept "Draft." alone. Two vocabularies, neither written down, and the repo's own first step — commit the plan, wait for approval — unable to satisfy both. The register's contract is now one function both guards call |
| SAG-M1.4 | a document with **no** status claim fails | `_status_claim` returning `None` | `::test_sagm14_a_document_with_no_status_claim_fails` | done — the failure mode no phrase list can have, and `docs/unused-docs/implementation_plan_2026-06-22.md` had it for five months |
| SAG-M1.5 | the patterns asserted against text, in both directions, including the label stripper and the cancellation check | same | `::test_sagm15_the_forms_reject_a_built_word_after_a_negation` | done — it also asserts the **limitation**: "Complete rewrite proposed." still classifies as a built claim, and that assertion is what will go red when `SAG-A8` is closed |
| SAG-M2.1 | the docs-sync decision is a pure function of changed paths, asserted over fixtures | `tools/agents/check_docs_sync.py::verdict` | `tests/test_docs_sync_rule.py::test_sagm21_the_docs_sync_rule_decides_on_paths_alone` (10 cases) | done |
| SAG-M2.2 | `requirements-dev.txt` alone is a dependency change — the miss the tool's own comment records | same, reading `DEPENDENCY_FILES` | `::test_sagm22_a_dev_dependency_alone_is_a_code_change` (iterates the enumeration, so it cannot go stale against it) | done |
| SAG-M2.3 | an unreadable git range is reported as **skipped**, not as a verdict | `main`, unchanged in behaviour and now explicit about why | `::test_sagm23_an_unavailable_range_is_skipped_not_passed` | done |
| SAG-M2.4 | every outcome `verdict` can return has a fixture, and `verdict` returns the declared constants rather than inline strings | `OUTCOMES` in the tool; `_returned_outcome_names()` walks `verdict`'s return statements | `::test_sagm24_every_outcome_the_tool_can_return_has_a_fixture` | done — **and inverted on its first attempt.** It carried its own hardcoded list of five names and filtered the walk by it, so a sixth outcome was invisible to both sides: it passed with the sixth unfixtured and failed once the fixture was added. Found cold; mutations AO and AO2 are the two directions |
| SAG-M3.1 | the six documents of the plan's §1.1 carry a claim one of the four forms recognises | the six documents | `SAG-M1.1` (which calls `classify_status_claim` on every document in the family, and asserts nothing else) | done — **narrowed from its first wording**, "each naming its evidence", which the second cold pass measured as neither tested nor true: `test_sagm11` asserts the form only, and two of the six name no module, test or section — `docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md` gives dates, `docs/unused-docs/implementation_plan_2026-11-06_plan_day_controls.md` gives IDs and dates. The other four do name evidence because a claim is more useful that way, not because anything checks it; making that a criterion would need a guard, and there is none |
| SAG-M3.2 | `docs/unused-docs/implementation_plan_2026-06-22.md`'s new status line is true | `screens/column_resize.py`, `drag_schedule_col_widths` in `app_settings.py` | `tests/test_column_resize.py::test_persist_round_trips_over_dirty_state`, `::test_legacy_title_scalar_is_honoured_when_dict_missing`, `::test_width_is_clamped_to_spec_bounds_on_load` (existing; they are the evidence the line names) | done — the modules were verified, but **the citation was wrong when first written**: it named two `tests/test_settings_merge_on_save.py` tests which iterate the five VSP panel prefixes and reach `drag_schedule_col_widths` nowhere (`grep -n drag_schedule tests/test_settings_merge_on_save.py` returns nothing). Found by the second cold pass; corrected in all four places. It is `SST-M5`'s own defect class — a row naming evidence that does not reach its subject — committed by the batch that exists to close it |

| SAG-M4.1 | A citation **written as a path** — `tests/…py::name` — in a plan, spec or handoff note must resolve, not only one in a coverage row. The fifth cold pass's high was invisible to the traceability guard because the guard's scan stopped at `docs/spec_coverage*.md` | `tests/test_traceability_refs.py` (`SCANNED` gains `docs/unused-docs/implementation_plan_*.md`, `docs/spec_*.md` and `docs/unused-docs/changes/*.md`; the walk deduplicates, because two of those globs overlap) | `::test_every_referenced_test_name_exists`, `::test_every_referenced_test_file_exists`, and `::test_this_guard_can_actually_fire` for the membership of each new arm | done, **for the path form only.** Measured over `HEAD`: the widened scan brought **26** dead path-form references into view (25 distinct, in 17 documents), and the resolver below brought that to **14** (13 distinct, in 9 documents); 27 and 15 counting this batch's own plan, which is where the fifth pass's citation was. Every one is repaired here. The bare `::name` continuation form — about a third of the citations in these documents — is still outside the guard, and widening the scan widened that gap too: `SAG-A17` |
| SAG-M4.2 | The resolver must accept the two citation forms these documents really use — a module constant or helper (`::GENERATED_AUDIO`, `::_make_screen`) and a spec-ID prefix of a family (`::test_wt_m6b1_`, `::test_cem444a`) — while still rejecting a truncation of a name that does not exist (`::test_updf13_`) | `_defined_names` and `_resolves` in the same file | `::test_this_guard_can_actually_fire`, which asserts both directions against this file itself rather than against a document that could stop using the form | done — a prefix must stop at a word boundary, which is what keeps the fifth pass's own citation failing |
| SAG-M4.3 | The 15 dead path-form references are repaired honestly: a renamed test is re-cited, and one that no longer exists is named in plain backticks **without** its path, which is the convention this guard's docstring already stated | 11 documents, listed in the handoff note | `::test_every_referenced_test_name_exists` | done — three renames (`…_m1_through_m5` → `_m7`, `test_b51_messagebox_never_blocks_a_run` → `test_b51_a_messagebox_records_instead_of_blocking`, `test_pdm42_the_three_…` → `test_pdm42_break_buffer_and_lunch_…`), one wrong file (`test_settings_screen_has_project_notes_folder_field` lives in `tests/test_project_notes.py`, not in the separate file the plan intended), and the rest named without paths, in **10** documents. The first edit stripped the path from two files that do exist, on a reason that applied only to the third; the sixth cold pass measured that and it is corrected |

### Not code-testable

| | item | status |
|---|---|---|
| SAG-N1 | **That a recognised built claim is true.** Inverting the check does not change what `SST-N1` said: the guard proves the claim is a recognised form, not that the work exists. A document that says "built and on `main`" over nothing passes. | **not done**, as foreseen. What changed is the default — silence, an approval state, and an unrecognised sentence now fail. Per-document evidence is in the plan's §1.1. |

### Test counts

9 new tests over two files — 5 `SAG-M1` tests added to
`tests/test_doc_status_claims.py` (16 tests in that file now) and the 4 of the
new `tests/test_docs_sync_rule.py`. The four meta files this batch touches run
`144 passed, 1 skipped` locally. Suite-wide, measured with
`-m <marker> --collect-only -q` after the batch: **243 meta** and **2439 app**
tests, against 225 and 2432 when the SST batch last measured them.
**Only the meta figure moved with this batch** — every test here is in a
meta-marked file, so the batch adds no app test; the app delta is `c190b9f`'s
seven, already on `main`. `CLAUDE.md` carries the new figures and says so.

### Mutations

Thirty-one, each restored with the **verbatim** original and the restore
confirmed by sha256. Seven cover the criteria; the rest cover the cold passes'
own fixes — six for the first pass, five for the third, five for the fourth,
five for the fifth, three for the sixth — which is the rule that every in-loop
fix is in scope for the next pass. Two of
those sixteen were worth more than the fourteen that went red first time: AX
did not move what it claimed to move, and BB was green because a fix had been
written without a test.

One mutation was **wrong and is recorded as wrong**: AW2 added `never approved`
to the `draft` form expecting a dead alternative, and left the guard green —
correctly, because the draft form is exempt from the negation check now, so
that alternative is reachable. AW3 is the mutation that does make the point.

| | mutation | result |
|---|---|---|
| AG | the negation check removed from `classify_status_claim` | 1 failed — "Nothing is built yet" becomes a recognised built claim |
| AH | SST's own plan back to "approved to proceed" over shipped work | 1 failed (`::test_sagm11_…`) — the document the inversion exists for |
| AI | a missing status claim answered with `"built"` instead of `None` | 1 failed (`::test_sagm14_…`) |
| AJ | the dependency enumeration back to the literal `"requirements.txt"` | 1 failed (`::test_sagm22_…`) |
| AK | a code change with documents and no handoff note reported as a pass | 2 failed (`::test_sagm21_…`) |
| AL | an unreadable range announced as `docs-sync: PASS` | 1 failed (`::test_sagm23_…`) |
| AM | an outcome returned as an inline string rather than the constant | 1 failed (`::test_sagm24_…`) |
| AN | `tests/test_docs_sync_rule.py` out of the CI contract's `META_TEST_FILES` | 1 failed (`tests/test_ci_contract.py::test_meta_marker_covers_exactly_the_repo_assertion_files`) — the cold pass's first finding, which had left the suite red on an unrelated guard |
| AO | a sixth outcome in `OUTCOMES` with no fixture | 1 failed — what the inverted guard passed on |
| AO2 | an outcome returned inline while `OUTCOMES` still declares the constant | 1 failed — the other direction of the same guard |
| AP | the `partly-built` prefix narrowed back to word characters | 1 failed — "M1, M2 and M3 are built." is how this repo writes a partial state |
| AQ | the label stripper's separator strip removed | 1 failed — four spellings of this repo's commonest status style |
| AR | the cancellation check removed | 1 failed — "Done nothing yet." and "Shipped? not yet." |
| AS | the built form's sentence prefix back to the enumerated punctuation class | 1 failed — "SAG-M1 & SAG-M2 are built." and three more claims correct work would write |
| AT | the negation check applied to the unbuilt forms as well | 1 failed — it is what made `not approved` an alternative nothing could reach |
| AU | the `not-built` form removed | 2 failed — the twelve phrasings the register accepts stop being recognised, which is the two guards disagreeing again |
| AV2 | the register's contract back on the deny-list | 1 failed (`::test_sagm15_…`) — the double bind, over a document the test writes, because the one really registered document satisfies both vocabularies and so cannot show it |
| AW3 | a dead alternative (`shipped`) added to the `draft` form | 1 failed — the per-alternative reachability loop, which reads the alternatives out of the pattern rather than a retyped list |
| AX2 | the `built` form tried first, where it shadows the three anchored forms | 1 failed — the order assertion, and the three claims that lead with their state |
| AY | the `built` form unanchored again (the third pass's own fix) | 1 failed — the fourth pass's two highs, as fixtures |
| AZ | the fenced-block skip removed | 1 failed — a quoted status convention becomes the document's own claim |
| BA | the list-marker strip removed | 1 failed — "- **Status:** Draft." keeps its label and matches no anchored form |
| BB | the table-row skip removed | 1 failed — a criterion/state table's header row becomes the claim. This mutation was **GREEN on its first run**, because the table fix had been written with no test; the test above is what that green run bought |
| BC | the traceability scan back to `("src", "tools", "conftest.py", "docs/spec_coverage*.md")` | 1 failed (`::test_this_guard_can_actually_fire`) — the state the guard was in when the fifth cold pass had to find a dead plan citation by hand |
| BD | the prefix form without its word boundary | 1 failed — `test_every_referenced_test_nam` starts resolving, so the form would accept truncations of names that do not exist, which is the citation the fifth pass found |
| BE | the resolver back to `test_*` functions and `Test*` classes only | 2 failed — the plans' `::GENERATED_AUDIO` and `::_make_screen` citations stop resolving, and the guard cries wolf on correct prose |
| BF | the file walk's deduplication removed | 1 failed — `docs/spec_*.md` and `docs/spec_coverage*.md` overlap, so a reference is reported twice and two arms of the scan read as alive when one is |
| BG | the fifth cold pass's own dead citation put back into this batch's plan | 1 failed (`::test_every_referenced_test_name_exists`) — **the mutation that matters**: it proves the widened scan catches the class, not just the instance it was written for |
| BH | the prefix form's word boundary removed again, against the probe the test now writes | 1 failed — `BD` proved the same thing against the guard's own file, which the sixth cold pass showed an ordinary rename could silence |
| BI | `_resolves` accepting every name | 1 failed — both citation checks would be inert, and nothing else in the file notices |
| BJ | the class arm dropped from `_defined_names` | 2 failed — the probe's `TestGroup` class and a test defined inside it stop resolving |

### Cold passes

Five, each in a different failure family, and the budget's rule — a further
pass only if the previous produced a high — is what carried it that far. No
pass was run for its own sake.

| pass | family | findings | what it cost |
|---|---|---|---|
| 1 | test quality | 2 high | the new test file was outside `META_TEST_FILES`, which had left an unrelated guard red |
| 2 | citation truth | 1 high, 4 medium, 5 low | `SAG-M3.2`'s status line named tests that reach its subject nowhere |
| 3 | classifier coverage | 4 medium | ten of twelve registerable phrasings unrecognised; a dead alternative; a double bind |
| 4 | the third pass's own fix | 2 high, 3 medium | four "spec complete, nothing written" claims classified as built, and an unanchored form shadowing three anchored ones |
| 5 | records against artifacts | 1 high, 5 medium, 5 low | a half-corrected citation, six records saying "five forms" where the code has four, and three counts that were wrong |
| 6 | the widened guard on real content | 3 medium, 4 low | the bare-name blind spot the widened scan tripled (`SAG-A17`), two live paths stripped on a reason that fitted a third file, and recorded counts that did not reconcile |

The fifth pass's high is the one worth naming: the citation was wrong in a
**plan**, and the repo's traceability guard could not see plans. The instance
was fixed in the fourth place it appeared; the class is `SAG-M4`. That is the
answer to the question this batch kept asking of other people's checks — a
check that cannot fail on the thing it was written for — asked of its own.

The sixth pass then asked it of `SAG-M4`, and the answer was the same one
again: the widened guard reads the path form and not the bare `::name` form,
so repairing every dead path in four document families left about fifty dead
bare names beside them, two of them on the rows directly above one this batch
repaired. Those two are fixed; the class is `SAG-A17`, and it is filed rather
than built because resolving a bare name means deciding which file it belongs
to, which is a design decision and not a widening. The pass produced no high,
so the sweep closes here by the budget's own rule.

It also found the sixth pass's most useful kind of finding — a guard whose
sensor had been wired to itself. `::test_this_guard_can_actually_fire` probed
the resolver against **its own file's** test names, so an ordinary rename in
that file would have made two assertions falsely red and left the one
assertion proving the mid-word rejection passing against a prefix that matched
nothing. The probe is now a file the test writes.

## SBN — the bare `::name` citation form brought into the guard (2026-11-09)

Spec and plan: `docs/unused-docs/implementation_plan_2026-11-09_bare_name_citations.md`.
Note: `docs/unused-docs/changes/2026-11-09-bare-name-citations.md`.
Closes `BACKLOG.md`'s `SAG-A17` (medium), and with it the scope note on
`PDT-A1`.

No file under `src/` is touched, and no file under `tools/`. One test file
changes — `tests/test_traceability_refs.py` — and fourteen documents are
repaired against the arm it adds.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| SBN-M1.1 | a bare `::name` citation whose name looks like a test is in the guard's domain, and fails when the name is defined nowhere under `tests/` | `tests/test_traceability_refs.py` (`_BARE`, `_TESTISH`, `bare_names`, `_suite_names`, `_resolves_in_suite`) | `::test_sbnm11_a_bare_name_citation_is_checked` | done |
| SBN-M1.2 | a `::name` belonging to a full citation is not read as bare — not the trailing name of a path citation, not the method of a path-plus-class-plus-method chain, not the continuation of a `src/…py::func` citation | `tests/test_traceability_refs.py` (`_BARE`'s lookbehind) | `::test_sbnm12_a_name_in_a_full_citation_is_not_bare` | done — a mask over whole path-form matches was written first and deleted: removing it changed no outcome anywhere in the repo, because every citation carrying a file puts a word character immediately before its `::`. Dropping the lookbehind instead fails three tests. The mask was dead code and is gone rather than left as untested protection |
| SBN-M1.3 | a bare name that is not a test name is out of the domain, by construction rather than by omission | `tests/test_traceability_refs.py` (`_TESTISH`) | `::test_sbnm13_a_bare_non_test_name_is_out_of_the_domain` | done |
| SBN-M1.4 | the arm cannot go inert: bare citations are being found in each document family and resolved, and an invented name fails | `tests/test_traceability_refs.py` | `::test_this_guard_can_actually_fire` (extended) | done — membership per family, not a count: a count goes red on every batch that writes a criterion row, and a floor is forbidden here |
| SBN-M2.1 | every dead bare citation repaired — a renamed test re-cited by its real name, a retired one named with neither the path nor the `::`, so it reads as history | 14 documents | `::test_sbnm21_every_bare_name_citation_resolves`, over the real documents | done — 68 occurrences, 59 distinct names, 0 remaining |
| SBN-M2.2 | a repair that re-cites a different test is true — the named test asserts the criterion in that row | the 14 documents | review, per row | done — and the cold pass found **eight** rows where it was not: see below |
| SBN-N1 | **not code-testable:** that a resolving bare name is the right test for its row, or even in the file the reader would open | — | human-verified for the rows this batch touches | not code-testable — §1.2 of the plan is the measurement that says why no rule available here can check it. Residue: `SBN-A1` |

### Mutations

| # | Mutation | Result |
|---|---|---|
| BK | `_TESTISH` dropped, so every bare `::name` is in the domain | 4 failed — the `src/` function continuations enter the domain and resolve against nothing |
| BL | the `_FULL` mask removed | **GREEN** — and the finding: the mask changed no outcome in the repo, so it was deleted. `BQ` is what proves the behaviour is actually held |
| BM | `_resolves_in_suite` accepting every name | 2 failed — the arm would pass everything |
| BN | the per-family membership assertion deleted | **GREEN**, and the mutation was wrong-shaped: deleting an assertion cannot fail a test. Replaced by `BO`, which breaks what the assertion guards |
| BO | `bare_names()` returns nothing, so the whole arm goes inert | 4 failed — the per-family membership is what catches it |
| BQ | the lookbehind dropped from `_BARE` | 3 failed — this is the mechanism that keeps a full citation out of the arm |
| BR | the suite-wide prefix form dropped from `_resolves_in_suite` | 2 failed — the `::test_wt_m6b1_` style citation stops resolving |

Nine mutations run in all, each restored from the verbatim original and
confirmed by sha256; `BK`, `BM`, `BO`, `BQ` and `BR` were re-run against the
file after `_FULL` was deleted and all five still fire. Two came back green and
both are recorded above, one as a defect in the code and one as a defect in the
mutation.

### The cold pass

One cold pass, in the family this batch's own plan named as its risk: whether
a repaired row says something true. It produced **no high and eight mediums**,
so the sweep closes here by the budget's own rule. Every one was confirmed by
re-measurement before it was fixed:

- Two in the guard's own prose. The module docstring still told a future author
  that a retired test is named "without the `tests/` path" — which the new arm
  makes red — and the `COVERAGE_WITHOUT_PATHS` comment claimed the bare arm had
  brought `docs/unused-docs/spec_coverage_2026-08-19_rename_safe_links.md` into the domain
  and credited `SST-A2`. That file contains one `::` in the whole document, in
  a line of prose, so it is outside both arms; and `SST-A2` is a third form.
- Six where a repair's own sentence was false. CE-M2.2 described an assertion
  against `plan_blocks._block_title` that a cold pass had deliberately removed;
  T5.3's "the raising-handler case is covered by `::test_t57_…`" named a test
  that drives a stray resume and nothing that raises; WL-4 recorded a rename
  that never happened (`git log -S` finds the old name in no commit) against a
  test that asserts a different property; TB-M11.1 cited a *creation* as the
  successor to a move; the PD-M14 note's "no test under any name" was measured
  only over the `test_pdm14` prefix and missed two tests covering PD-M14.5 and
  one covering half of PD-M14.3; and two `docs/spec_coverage.md` rows marked
  `done` kept criterion sentences the new evidence contradicts — PB-M6.1's
  two-line design and 62px threshold against a 33px floor, and PD-M1.5's
  second line against a test asserting the row has one.

The in-loop fixes are prose and comments only; no logic changed, so the
mutations above still stand against the file as pushed.

**CI run `42646001919` on `617b1a1` is green on all three Python versions** —
`2676 passed, 10 skipped` each, 2686 collected, which reconciles with the
marker counts: 2439 app plus 247 meta, the meta figure having moved by this
batch's four tests.


## GSF — the gate that never ran, and the spec filename that does not exist (2026-11-09)

Spec and plan: `docs/unused-docs/implementation_plan_2026-11-09_dead_gate_and_dead_spec_name.md`.
Note: `docs/unused-docs/changes/2026-11-09-dead-gate-and-dead-spec-name.md`.
Closes `BACKLOG.md`'s `SAG-A3` (low) and `SAG-A7` (low).

No file under `src/` is touched and none under `tools/`. One workflow is
deleted, two test files gain a guard each, and nine documents are repaired.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| GSF-M1.1 | the pull-request-only docs gate deleted, and no live document describing it as an enforcement a reader gets | workflow deleted; `AGENTS.md`, `CLAUDE.md`, docs/MULTI_AGENT_WORKFLOW.md, `NOTES.md` corrected | `::test_gsfm11_no_document_cites_a_workflow_that_does_not_exist` | done — the four live claims corrected, eight path-carrying mentions rewritten to the path-free form, records under `docs/unused-docs/changes/`, `docs/spec_*` and `docs/unused-docs/implementation_plan_*` left as written |
| GSF-M1.2 | the deletion cannot be undone silently: a document citing a `.github/workflows/<name>.yml` that is not there fails, proved against a fixture rather than against today's prose | `tests/test_ci_contract.py` (`_WORKFLOW_CITATION`, `workflow_citations`, `dangling_workflow_citations`) | same test, over a `tmp_path` `PROBE.md` | done — the helper takes `(label, text)` pairs precisely so the fixture can drive it; the repo scan alone is green once the repair lands |
| GSF-M2.1 | every live citation of the master spec names the file that exists, and the index has no entry for a root document the repo does not contain | 11 citations in 7 documents | `::test_gsfm21_no_document_cites_a_root_doc_that_does_not_exist` | done — including a `###` entry heading in `docs/DOCUMENTATION_INDEX.md`, which is why the guard has a heading arm |
| GSF-M2.2 | the four exempted names are exempt for a stated reason, checked in both directions | `tests/test_repo_hygiene.py` (`ROOT_DOC_CITATION_EXEMPTIONS`) | same test | done — one reason covers all four (`~/.claude/standards/`, outside any repo); a name that starts resolving has to leave the list |
| GSF-M1.3 | the set of documents scanned cannot be narrowed by hand, and covers every document this batch repaired | `tests/test_ci_contract.py` (`_tracked_root_markdown`, `DOCS_DIR_LIVE_DOCS`, `LIVE_DOCS`) | `::test_gsfm11_no_document_cites_a_workflow_that_does_not_exist` | done — added by the cold pass, which measured seven of the ten originally-listed names as deletable with both guards still green, and two repaired documents never in the set at all |
| GSF-N1 | **not code-testable:** whether the file should instead be renamed to daVIPA_MasterSpec_SQLite_v1.md — written without backticks because the rename was not made, so the name is still not a file — the app's current name, which eleven documents assumed | — | human | not code-testable — a branding decision, raised and not taken. Residue: `GSF-N1` in `BACKLOG.md` |

### Mutations

Two rounds. The first round discriminated on one of six, and the fixes it
forced — the `(label, text)` extraction, the `LIVE_DOCS` existence and
membership assertions, the heading-arm and shell-command fixtures — are what
the second round measures. Every mutation was restored with the verbatim
original and confirmed by sha256.

| # | Mutation | Result |
|---|---|---|
| GA' | the workflow citation regex loses its `.github/workflows/` anchor | 1 failed |
| GB' | `CLAUDE.md` and `AGENTS.md` cut out of `LIVE_DOCS` | 1 failed |
| GC' | the dangling comparison removed from `dangling_workflow_citations` | 1 failed |
| GG' | a `LIVE_DOCS` entry naming a document that does not exist | 1 failed |
| GE' | an exemption added for a name that does exist | 1 failed |
| GF' | the heading arm dropped from the root-doc scan | 1 failed |
| GD' | the root-doc regex made path-blind | **GREEN** — and so was `GD2'`, which removed the `"/" in name` filter instead. `GD3'`, removing both together, fails. Two mechanisms for one rule means neither is observable: the redundant filter is deleted and the patterns are the mechanism. `GD''` and `GH''` (each pattern made path-blind, with the filter gone) both fail |
| GI'' | the dotfile filter removed | 1 failed — after a fixture was added for the form, which no live document writes. It was green before that line existed |

### The cold pass

One cold pass, the batch's first, run on the full diff with the lens "can
either guard pass while reading nothing, and does every rewritten sentence say
something true". It produced **no high and four mediums**, so the sweep closes
here by the budget's own rule. Each was confirmed by re-measurement before it
was fixed:

- **The scanned set was both narrowable and incomplete.** Seven of the ten
  listed names could be deleted with both guards still green — the two
  backstops survived because `AGENTS.md` cites `tests.yml` and `CLAUDE.md`
  cites `BACKLOG.md` — and two of the seven documents this batch repaired,
  `docs/action-timer-requirements.md` and the Get Started guide, were never in
  the set, so `SAG-A7`'s defect could have returned to either unnoticed. Fixed
  as `GSF-M1.3`: the root half is derived from `git ls-files`, the `docs/` half
  is asserted name by name.
- **`BACKLOG.md` cited a handoff note that did not exist** — this batch's own,
  in both closure entries, which is the exact class the batch exists to close.
  No guard covers it: the root-doc arm excludes anything with a directory part
  by design. Fixed by writing the note.
- **docs/MULTI_AGENT_WORKFLOW.md reinstated the false enforcement claim**
  the batch had just removed from three other documents: it said the rule runs
  with the suite on every push and then described it failing on an
  undocumented change. What runs is `verdict` over fixtures; nothing diffs the
  branch. The caveat `CLAUDE.md` and `AGENTS.md` both carry was absent, so a
  reader concluded CI would catch them. Fixed in both that document and the
  loose merge-gate bullet in `AGENTS.md`.
- **Four lows in the batch's own new text**, fixed rather than filed because
  they are errors in sentences this batch wrote: the plan said nine documents
  where it enumerated seven, cited the wrong line for the `--base`/`--head`
  driver, recorded §1.3's class size with no resolution rule beside it (now
  restated with the rule, and re-measured at 55 occurrences / 25 distinct over
  the 21 documents), and left the two adopted citation conventions discoverable
  only by turning a test red (now in `CLAUDE.md`, under "Naming a thing that no
  longer exists"). The re-measurement turned up one genuine defect of the same
  class in `BACKLOG.md`, filed as `GSF-A5`.

The fix for the first of those changed guard logic rather than prose, so it is
new unreviewed surface; no high-severity finding means the budget allows no
further pass, and it is recorded here rather than swept.

**CI run `42656944129` on `1d05a4c` is green on all three Python versions** —
`2678 passed, 10 skipped` each, 2688 collected, which reconciles with the
marker counts: 2439 app plus 249 meta, the meta figure having moved by this
batch's two tests. It also answers the one thing the cold pass could not
assess: a depth-1 CI checkout collects both guards with the cross-module
`from test_ci_contract import …` intact.


## MAW — the retired three-agent apparatus (2026-11-09)

Spec and plan: `docs/unused-docs/implementation_plan_2026-11-09_retired_agent_apparatus.md`.
Note: `docs/unused-docs/changes/2026-11-09-retired-agent-apparatus.md`.
Closes `BACKLOG.md`'s `GSF-A1` (medium), `GSF-A2` (low), and the 2026-08-20
filing "The retired multi-agent workflow is still described in four places" —
the third filing of one surface in three months.

No file under `src/` is touched. Six files are deleted, four guards are added
across three test files (`tests/test_repo_hygiene.py` gains two), and six
documents are repaired.

| Criterion | What it required | Implementation | Tests | Status |
|---|---|---|---|---|
| MAW-M1.1 | the retired-workflow document gone, and no live document describing the three-agent workflow, the per-role branches or the worktree bootstrap as current | document deleted; `AGENTS.md`, `BACKLOG.md`, `docs/DOCUMENTATION_INDEX.md`, `docs/GEMINI.md` repaired | `::test_mawm11_no_document_cites_a_docs_path_that_does_not_exist` for the pointers; prose review for the descriptions | done, at the second attempt — deleted rather than rewritten, and §1.2 of the plan is the measurement for why: 35 of its 70 lines were a third copy of rules `CLAUDE.md` and `AGENTS.md` each carry in full, and the one list only it held had drifted unnoticed until the GSF batch repaired it hours earlier. `docs/GEMINI.md` was missed by the first cold pass and found by the second: it described the split between Code, Docs and GitHub agents under its own *Multi-Agent Workflow* heading, and it is in the scanned set |
| MAW-M1.2 | the apparatus that served only that document gone — the bootstrap script and the three role prompts — and nothing citing them | 5 files deleted | `::test_mawm12_the_retired_agent_apparatus_is_absent` | done — the script created `codex/agent-{code,docs,github}` and a worktree on each; two of those three branches were never created by anything else |
| MAW-M2.1 | the pull request template gone, and a live document citing any `.github/` file that is not tracked failing, proved against a fixture | `tests/test_ci_contract.py` (`_GITHUB_FILE_CITATION`, `github_file_citations`, `dangling_github_citations`) | `::test_mawm21_no_document_cites_a_github_file_that_does_not_exist` | done — `GSF-M1.1` reads only `.github/workflows/`, so it would not have caught this one |
| MAW-M3.1 | a live document citing a `docs/` path that is not tracked failing, with exemptions carrying a stated reason and checked both ways | `tests/test_repo_hygiene.py` (`_DOCS_PATH_CITATIONS`, `DOCS_PATH_CITATION_EXEMPTIONS`, `docs_path_citations`, `dangling_docs_path_citations`) | `::test_mawm11_no_document_cites_a_docs_path_that_does_not_exist` | done — **five** arms, after the cold pass: backticked, with a line number, a heading, a markdown link, a list item. It shipped with the first alone, which would not have read this repo's own index |
| MAW-M4.1 | `AGENTS.md` no longer permitting a second concurrent build in a worktree, which `CLAUDE.md` withdrew on 2026-11-08 | `AGENTS.md`, *One build batch at a time* | `::test_mawm41_agents_and_claude_agree_on_concurrent_builds` | done — `AGENTS.md` had pointed at `CLAUDE.md` for the detail of the rule it contradicted |
| MAW-N1 | **not code-testable:** whether `origin/codex/agent-code` should be deleted | — | human | not code-testable — and the cold pass corrected the question: the branch is an ancestor of `main`, 624 commits behind and 0 ahead, so nothing would be lost. Residue: `MAW-N1` in `BACKLOG.md` |

### Mutations

Three rounds, twelve in all — the twelfth covers the second cold pass's one
code fix. The first round discriminated on five of ten; the other five came
back green and every one was the same shape — a repo-state assertion that
cannot fail once the repo is clean, which is the lesson the GSF batch recorded
one batch earlier and this one had to learn again. Each was restored with the
verbatim original and confirmed by sha256.

| # | Mutation | Result |
|---|---|---|
| MA | the `.github` citation regex loses its path anchor | 1 failed |
| MB | the `.github` dangling comparison removed | 1 failed |
| MC | the `.github` filename requirement dropped, so a directory becomes a citation | 1 failed |
| MD | the `docs/` regex loses its subdirectory reach | 1 failed |
| MF | an exemption added for a `docs/` path that does exist | 1 failed |
| ME | the `docs/` dangling comparison removed | **GREEN** → fixed. `dangling_docs_path_citations` extracted and driven over a `PROBE.md` fixture; `ME'` fails |
| MG | the apparatus tuple emptied of the bootstrap script | **GREEN** → fixed. A list of things that must be absent cannot fail by shrinking, so the tuple's own contents are now asserted against a literal; `MG'` fails |
| MH | the apparatus presence comparison made a no-op | **GREEN** → fixed. `present_apparatus` extracted and driven over a listing written in the test; `MH'` fails |
| MI | the concurrent-build phrase list emptied | **GREEN** → fixed. `permissive_build_phrases` extracted and driven over text written in the test; `MI'` fails |
| MJ | the positive "AGENTS.md states the rule" assertion deleted | **GREEN**, and wrong-shaped: deleting an assertion cannot fail a test. Re-run as `MJ'`, a *document* mutation renaming the heading — which passed, because the assertion matched the bare phrase anywhere in the file and `AGENTS.md` also names the rule in a cross-reference. Anchored to the heading; `MJ'` now fails |
| MK' | the permissive sentence put back into `AGENTS.md` | passed at first — the scan was case-sensitive and the sentence began a line, so it began with a capital. Lowered before matching; `MK'` now fails |
| ML | `_DOCS_PATH` made greedy again, as it shipped | 1 failed, at `tests/test_repo_hygiene.py:567` — the two-paths-on-one-line assertion the second cold pass's fix needed. Restored verbatim, confirmed by sha256 |

### The cold passes

**First cold pass**, on the full diff, with the lens "can any of the four
guards pass while reading nothing, and is every claim in the new prose true".
It produced **three highs and three mediums**.

- **High — the `docs/` guard had no heading arm.** It read the backticked form
  alone. The deleted document's entry in `docs/DOCUMENTATION_INDEX.md` was
  a `###` heading naming it with no backticks, and that
  index names 26 documents that way; markdown links, list items and
  backticked-with-line-number paths were also unread. So the guard would not
  have caught the single citation this batch repaired by hand, and `GSF-M2.1`
  has the same arm one directory up, added for the same reason one batch
  earlier. Four arms added; all four were measured free, with zero new
  dangling citations.
- **High — "131 commits behind `main`" was false, and `MAW-N1`'s premise with
  it.** Re-measured: 624 behind, 0 ahead, and
  `git merge-base --is-ancestor origin/codex/agent-code main` succeeds. The
  131 was an 2026-08-19 figure copied forward without re-measurement. Four
  documents carry it at `097acf3`, of which two are live — `CLAUDE.md` and
  `AGENTS.md` — and two are dated records accurate as of their own date, left
  alone. This batch's plan, note and a test comment copied it again. Both live
  copies and every new one are corrected. The question put to the user changed with it:
  nothing is lost by deleting that ref.
- **High — the handoff note claimed two records that did not exist.** It
  listed `docs/spec_coverage.md` and `NOTES.md` as changed; neither was
  touched and neither mentioned MAW, so the batch's five criteria were
  recorded nowhere. This section and the `NOTES.md` bullet are the fix. It is
  the second batch running to commit this exact defect, having written the
  guard for its sibling.
- **Mediums**: the plan was the only November plan missing from the
  documentation index; a `BACKLOG.md` closure note attributed to `CLAUDE.md` a
  backtick convention that was not in it, and the two conventions these guards
  imply were not added to the section that exists so that a convention is not
  learned by turning a test red; and two post-change counts in the note were
  pre-change figures (21 scanned documents, now 17; and a count of `docs/`
  files that no stated definition reproduced — measured, it is 28 of the 33
  documents one level under `docs/` whose names carry no date). All fixed. Writing the convention down then caught a third
  instance of itself: dropping the `.github/` path from a deleted `.md` leaves
  a backticked bare name, which is what `GSF-M2.1` reads, so the rule for any
  deleted Markdown file is no backticks at all.

**Second cold pass**, required because the first produced highs, run on the
whole diff with a different lens: the in-loop fixes themselves — the five
`docs/` arms, the four helper extractions and the convention rewrite — and
every number in the new prose, each re-measured. It produced **two highs, five
mediums and eight lows**.

- **High — docs/GEMINI.md still described the three-agent split as current.**
  Under its own *Multi-Agent Workflow* heading: "Work is typically split
  between Code, Docs, and GitHub agents", plus a pointer to `AGENTS.md` for
  "detailed multi-agent rules" that `AGENTS.md` no longer carries. It is a
  member of `DOCS_DIR_LIVE_DOCS`, so the batch's own scanned set held it the
  whole time; what the guards resolve is *pointers*, and a description is not a
  pointer. MAW-M1.1 had been recorded `done` on a prose review that did not
  reach it. Rewritten to the surviving agreements; the class is filed as
  `MAW-A3`.
- **High — the justification for deleting rather than rewriting was false as
  written.** Six documents said the one list only that file held "had gone
  stale". It had drifted, but it was repaired in `1d05a4c` — by the GSF batch,
  hours earlier the same day — so it was current at the moment of deletion. All
  six corrected to what is true: a third copy drifted unnoticed until a cold
  pass went looking, which is the argument for two copies rather than a
  repaired third.
- **Medium — the `docs/` path regex merged two citations on one line.** The
  character class admits a space, because `docs/daVIPA - Get Started.md` is a
  real document; greedy, a heading naming two documents was read as the single
  path "docs/a.md and docs/b.md", tracked nowhere, so the guard would have
  failed on correct prose. Non-greedy now, which stops at the first `.md`: no
  false positive, at the cost of reading only the first path on such a line.
- **Medium — the handoff-note template was the apparatus, kept and asserted.**
  Its `- Agent: Code | Docs | GitHub` line offered a choice among three roles
  whose prompts this batch deleted, and the batch's own note filled it in. Line
  removed from the template and from this batch's note; past notes keep theirs
  as records.
- **Mediums, in the prose**: the plan still gave the pre-change scanned count;
  a `docs/` file count no stated definition reproduced (measured: 28 of 33);
  the provenance of the 131 figure was wrong in three ways (`BACKLOG.md` never
  carried it; four documents do at `097acf3`, two live and two dated records);
  and the mutation paragraph's arithmetic did not match its own table.
- **Lows**, all in text this batch wrote, all fixed rather than filed bar one:
  "Three conventions" over four bullets and a closing sentence pointing at the
  wrong one; an overstatement that `MAW-M2.1` holds the whole of `.github/`
  when it reads the backticked, dotted-extension form alone; 25 index headings
  where there are 26; an identifier named in the note that does not exist;
  "three test files gain a guard each" where one gains two; and three counts in
  `docs/DOCUMENTATION_INDEX.md` edited without re-measuring (82, 42, 234). The
  one filed is `MAW-A2`, a phrase in `PERMISSIVE_BUILD_PHRASES` that exists
  only to feed the test's own fixture. The sharpest of them: this batch's own
  documents named the deleted Markdown files in backticks, breaking the
  convention it had just written into `CLAUDE.md`. 17 names unwrapped. They
  passed only because the plan, the note and this file are outside the scanned
  set — which is exactly `GSF-A3`.

Both highs are corrections to claims rather than to code, and no guard changed
behaviour except the non-greedy regex. A third pass is not run: the budget
allows one after a high, and that was this one.

## LDS — the live document set is derived, and retired vocabulary is guarded

Plan: `docs/unused-docs/implementation_plan_2026-11-09_derived_live_document_set.md`.
Handoff note: `docs/unused-docs/changes/2026-11-09-derived-live-document-set.md`.

| ID | Criterion | Status | Evidence |
|---|---|---|---|
| LDS-M1.1 | The `docs/` half of the live set is derived from a stated path rule, with no hand-kept list of names | done | `tests/test_ci_contract.py` — `_derived_docs_dir_live_docs` is the rule as a pure function, `_docs_dir_live_docs` applies it to `git ls-files`, and `DOCS_DIR_LIVE_DOCS = tuple(_docs_dir_live_docs())` |
| LDS-M1.2 | The rule is asserted over a listing written in the test, both directions per exclusion | done | `test_ldsm11_the_docs_half_of_the_live_set_is_derived`; mutations MA, MB, MC |
| LDS-M1.3 | The live set covers every name the hand-kept tuple held, so widening cannot narrow | done | `FORMERLY_HAND_KEPT_DOCS` is asserted as a subset of the derived set; mutations MD, ME |
| LDS-M3.1 | No live document in the widened set cites a bare document name that cannot be resolved | done | the existing `test_gsfm21_no_document_cites_a_root_doc_that_does_not_exist`, now over 41 documents rather than 17. It was red on four citations when the set widened; the four were `docs/AGENT_UI_REGRESSION_POLICY.md` (TOOL.md, `GSF-A4`) and the `GSF-N1` row below, both repaired, plus two `PROBE.md` mentions in the MAW batch's prose in this file, which are exempt with their reason rather than repaired — `PROBE.md` is a fixture label, not a file. A cold pass caught this row claiming all four as repairs, and claiming the two as this batch's prose when `git log -S'PROBE.md'` puts them in `fd68c28` |
| LDS-M3.2 | A filename proposed but not created is a named form in the conventions | done | `CLAUDE.md`, the fifth bullet of "Naming a thing that no longer exists"; `test_ldsm32_the_conventions_name_every_form_a_guard_reads` asserts the bullet count against the section's own stated number and that every id in `PROSE_CITATION_GUARD_IDS` is named there; mutations MF, MG |
| LDS-M4.1 | A live document using the vocabulary of a retired concept fails, with the vocabulary read from config | done | `tools/agents/retired_vocabulary.json`; `test_ldsm41_no_live_document_uses_retired_vocabulary`; mutations MH, MI |
| LDS-M4.2 | The config is valid JSON, dated, with a reason and at least one phrase per concept | done | the shape assertions at the head of the same test, which run before the scan so a malformed concept cannot read zero phrases silently |
| LDS-M4.3 | The scan is driven over text written in the test, case-insensitively | done | `retired_vocabulary_hits` takes concepts and `(label, text)` pairs; mutations MJ, MK, ML, MM, MN |
| LDS-N1 | **Not code-testable:** whether the 4 prompt documents and the dated records deserve a weaker rule | filed | `LDS-A2` in `BACKLOG.md`; the user's call |

### LDS-M2 was dropped, not deferred

The plan's `LDS-M2` would have resolved a bare document name against the citing
document's own directory before failing. Measured against both document sets,
it changed no outcome: the existing guard's basename fallback already resolves
every form this repo writes, and the arm would have been a second path to the
same answer. The function's docstring records deleting one such redundancy
already. It is dropped with the measurement rather than carried as a follow-up,
because a follow-up implies work that is still owed.

### Mutations

Twenty, re-measured after the cold pass's fixes. All twenty red.

| # | File | Mutation | Verdict |
|---|---|---|---|
| MA | `tests/test_ci_contract.py` | the derived set stops excluding dated records | red |
| MB | `tests/test_ci_contract.py` | the derived set stops excluding prompts | red |
| MC | `tests/test_ci_contract.py` | the derived set stops requiring one level under `docs/` | red |
| MD | `tests/test_ci_contract.py` | `DOCS_DIR_LIVE_DOCS` goes back to the hand-kept tuple | red |
| ME | `tests/test_ci_contract.py` | the derivation drops one name the tuple held | red |
| MF | `CLAUDE.md` | the conventions section miscounts itself, as MAW's did | red |
| MG | `CLAUDE.md` | a guard that reads prose is no longer named in the section | red |
| MH | `docs/GEMINI.md` | the sentence two batches missed is put back | red |
| MI | `tools/agents/retired_vocabulary.json` | a marker is added that exempts the real sentence | red |
| MJ | `tests/test_repo_hygiene.py` | the vocabulary scan becomes case-sensitive | red |
| MK | `tests/test_repo_hygiene.py` | the marker window becomes the whole document | red |
| ML | `tests/test_repo_hygiene.py` | the window stops flattening hard-wrapped prose | red |
| MM | `tests/test_repo_hygiene.py` | the window stops stripping inline code spans | red |
| MN | `tools/agents/retired_vocabulary.json` | the past-tense reporting markers are removed | red |
| MO | `tests/test_repo_hygiene.py` | the block window goes back to the flattened document | red |
| MP | `tests/test_repo_hygiene.py` | a table row no longer bounds a block, in either regex | red |
| MQ | `tools/agents/retired_vocabulary.json` | the present-tense blockers are removed | red |
| MR | `tests/test_repo_hygiene.py` | a reporting verb exempts whatever precedes it | red |
| MS | `tools/agents/retired_vocabulary.json` | a marker is added that ordinary prose contains | red |
| MT | `.gitignore` | the config is untracked, as the blanket `*.json` rule left it | red |
| MU | `tests/test_repo_hygiene.py` | a heading no longer ends its own block | red |

MT was applied by hand (`git rm --cached`) rather than by the runner, which
edits file contents. MP and ML were re-pointed after coming back green: MP's
first form removed `|` from one of the two regexes that bound a table row, and
ML's removed a flattening step that `prose_blocks` had made redundant by
joining a block's lines itself. A mutation that a second mechanism covers
measures nothing, so both were rewritten to defeat the behaviour rather than
one expression of it.

Every mutation was restored with the verbatim original and the restoration
confirmed by sha256 before the next one was applied.

**MH came back GREEN in the first round, and that is the finding of this
batch.** It puts back the exact sentence `MAW-A3` was filed for —
`Work is typically split between Code, Docs, and GitHub agents.` — into
`docs/GEMINI.md`, and the guard passed. That quotation is in a code span
because this guard reads prose: quoted text is a specimen, not a description,
which is the same reason the window strips code spans. The retirement window was the paragraph, and the bullet
below the reinserted sentence said "retired", so the window exempted the
defect it was written to catch. A guard whose exemption is wider than the
defect reports a clean document and has read nothing.

The window is the sentence now, over text with inline code spans stripped (a
quoted `git grep -i "docs agent"` is a command, not a description of current
practice) and newlines flattened (hard-wrapped prose must be read as one
sentence, not as four lines). MJ, MK, ML, MM and MN were written for the
narrower window; all five fail. Two of the test's own fixtures had also been
passing for the wrong reason, because they contained the word "retired", which
is itself a marker — rewritten to name a concept that does not exist.

The window had been the paragraph for a reason: the sentence window made the
guard fail on three documents' honest history, `AGENTS.md` and `docs/GEMINI.md`
among them. The repair was not to widen the window but to say what a retirement
marker is, including the past-tense reporting verbs — "described", "said",
"wrote" — that honest history uses and current practice does not.

### The cold pass

One pass, run over the whole staged diff with no narrative. **One high, four
mediums, eleven lows.** The high is the important one, and it is the second
time this guard's exemption window has been measured too wide.

**High — the sentence window was not a sentence.** `prose_sentences` flattened
the whole document and split on terminal punctuation. A markdown table row, a
bullet and a heading end at a newline and carry no full stop, so each table
became one "sentence" and one `retired` anywhere in it exempted every row.
The cold pass drove the real config through the real logic and got the exact
MH defect passing in three forms — as a bullet beside a marked bullet, as a
table row, and under a heading reading "What was retired" — and measured the
live scan at 11 raw phrase matches, 11 exemptions, 0 findings, with
`docs/spec_coverage.md` exempted by markers rows away in the same flattened
table. This is mutation MH again: the first build's window was the paragraph,
the second was a sentence over flattened text, and both were wider than the
defect. The window is now one markdown block, then one sentence inside it;
a heading and a table row also end their own block, which a fourth form of the
defect forced after the first fix (`prose_blocks`). MO, MP, MU cover it.

The fixtures written for it came back green at first, and that was the
fixtures' fault: every one ended in a full stop, so the sentence split
separated them without the block boundary doing anything. They are
unpunctuated now, which is how a table cell is actually written.

**Medium — nothing bounded the marker list.** The markers are the guard's
entire exemption surface, and the only assertion on them was mutation MI,
which constrains a marker only if it occurs in the one fixture sentence. The
cold pass added `"the "` as a marker and all eight fixture assertions stayed
green while the guard would have exempted nearly every sentence in the repo.
Bounded now: a marker must be at least 5 characters, must not occur in any of
five ordinary current-tense sentences written in the test, and must not contain
another marker (MS, and three dead `was/are/is deleted` entries removed).

**Medium — three markers exempted present-tense prose.** `described`, `said`
and `wrote` were markers so that honest history could report what a document
said. They also exempt "The Docs agent **is** described in AGENTS.md and owns
every document." Deleting them would have forced real history to be rewritten,
so they are anchored instead: `sentence_is_history` reads them from
`reporting_markers` and ignores an occurrence immediately preceded by
`reporting_marker_blockers` (`is `, `are `, `being `, …). Both counterexamples
are assertions now; MQ and MR cover the mechanism.

**Medium — the config contradicted itself and the code.** `_comment` said the
window was the paragraph while `_retirement_markers_comment` said the
sentence, and three messages in the test still said "paragraph". The test
asserts `_comment` is non-empty but cannot assert it is true, so this was
invisible. All four corrected.

**Medium — the LDS-M3.1 row above claimed four repairs where two are
exemptions**, and attributed the two `PROBE.md` mentions to this batch when
`git log -S'PROBE.md'` puts them in `fd68c28`. Corrected in the row.

**Medium — two counts in `docs/DOCUMENTATION_INDEX.md` were stale inside the
sentence this batch edited** (82 and 234, now 83 and 236, moved by this batch's
own two new files). Re-measured with the definition written inline; a third
figure that could not be reproduced is dropped rather than restated.

**Lows fixed** — all in text or tests this batch wrote: the `>` count floor on
the derived set (now a strict-superset assertion, the shape `CLAUDE.md`'s test
rules require); a loop over `DOCS_DIR_LIVE_DOCS` in `test_gsfm11` that became
tautological once both sides derived from the same function (deleted, with a
comment saying where the check now lives); three `@pytest.mark.meta`
decorators redundant under each file's module-level `pytestmark`; `LDS-A2`
calling 50 dated documents "82 dated"; the handoff note omitting `.gitignore`;
`allowed_in_comment` offering a field the test forbids (reconciled); and the
plan's §3 numbering.

**Lows filed, not fixed** — `LDS-A3` to `LDS-A6` in `BACKLOG.md`.

A second cold pass is not run. The budget allows a further pass after a high,
and the four code fixes the high produced are real new surface — but they are
each covered by a mutation written after the fix, and the pass that found the
high also read every count and claim in the prose. The honest statement is
that the fixes are mutation-tested and not independently reviewed.

### CI

Run **42685705728** at `0f69d3e`, green on 3.11, 3.12 and 3.13:
`2685 passed, 10 skipped`. That reconciles with the marker counts this batch
re-measured — 256 meta + 2439 app = 2695 collected — so nothing in the derived
set or the new guards behaves differently on a blank machine, which is the one
thing a local run cannot establish for a guard that reads `git ls-files` and a
config file the repo had been ignoring.

---

**2026-11-09, after this record was written.** The guards named above as
evidence for the GSF, MAW and LDS criteria are deleted, along with
`tests/test_doc_status_claims.py` and the retired-vocabulary config. They read
the prose of this repo's own records, and records are filed now rather than
tested — `CLAUDE.md`, *Working agreements → Records are filed, not tested*.
The rows above are kept as what verified each criterion on its date. They are
history, not a current pointer; the criteria themselves were met.

## PF — the Plan screen's header and its drops (2026-11-10)

Plan: `docs/unused-docs/implementation_plan_2026-11-10_plan_walk_followups.md`

The four asks and one report that came out of the 2026-11-10 walk of the Plan
screen. PF-M1 is the one to watch: a dialog on a path that has eaten two of
them already, asked at a different moment than either.

| Criterion | Implementation | Test |
|---|---|---|
| PF-M1.1 | A single item dropped on a non-work day asks before it writes | `plan.py::on_drag_release` (`_require_block_day()` before the idle write) | `tests/test_plan_screen.py::test_pfm11_the_drop_asks_on_a_non_work_day` |
| PF-M1.2 | Declining writes nothing and names the day | `plan.py::_require_block_day` | `::test_pfm12_declining_the_drop_writes_nothing` |
| PF-M1.3 | The drop asks once per date | `plan.py::_work_anyway` | `::test_pfm13_the_drop_asks_once_per_date` |
| PF-M1.4 | A work day's drop asks nothing | `plan.py::on_drag_release` | `::test_pfm14_a_work_day_drop_never_asks` |
| PF-M1.5 | A question that raises still schedules | `plan.py::_require_block_day` (`try/except tk.TclError`) | `::test_pfm15_a_question_that_raises_still_schedules` |
| PF-M1.6 | On the running app: the question appears for a single item | — (walk step 4) | *(not code-testable)* |
| PF-M2.1 | A second drop of the same item writes no second block | `plan.py::block_item` (`_blocked_today`) | `::test_pfm21_a_second_drop_of_the_same_item_writes_nothing` |
| PF-M2.2 | The refusal names the box the block is in | `plan.py::block_item` | `::test_pfm22_the_refusal_says_where_the_block_is` |
| PF-M2.3 | A different item still lands on that box | `plan.py::block_item` | `::test_pfm23_a_different_item_still_lands` |
| PF-M2.4 | Breaks and buffers stay repeatable | `plan.py::_blocked_today` (item blocks only) | `::test_pfm24_a_break_is_not_an_item_to_refuse` |
| PF-M3.1 | A child lands directly after its parent | `plan.py::_linked_block_in_slot`, `db_manager.py::add_block_at(after_block_id=)`, `::_move_behind` | `::test_pfm31_a_child_lands_after_its_parent` |
| PF-M3.2 | A Weekly Tactic sibling is not a link | `plan.py::_linked_block_in_slot` (parent/child only) | `::test_pfm32_a_weekly_tactic_sibling_is_not_a_link` |
| PF-M3.5 | A continuation whose parent is in another box lands at the top | `plan.py::_continues_a_block`, `db_manager.py::add_block_at(at_top=)` | `::test_pfm35_a_continuation_lands_on_top` |
| PF-M3.3 | An unlinked drop joins the end of the box | same | `::test_pfm33_an_unlinked_drop_joins_the_end` |
| PF-M3.4 | A link with no partner in the box is no rule | `plan.py::_linked_block_in_slot` | `::test_pfm34_a_link_with_no_block_in_the_box_is_no_rule` |
| PF-M4.1 | The header is two rows, controls split as asked | `plan.py::create_header` | `tests/test_plan_screen_pf_header.py::test_pfm41_the_header_is_two_rows` |
| PF-M4.2 | Every control survives the move | `plan.py::create_header` | `::test_pfm42_every_control_survives_the_move` |
| PF-M4.3 | The status line stays outside the header | `plan.py::create_header` | `::test_pfm43_the_status_line_stays_out_of_the_header` |
| PF-M4.4 | The header still fits the default window | `plan.py::create_header` | `tests/test_plan_screen_calendar_export.py::test_cem441b_the_header_fits_the_window_it_opens_in` |
| PF-M5.1 | Every button shares a weighted, uniform column group | `plan.py::create_header` | `tests/test_plan_screen_pf_header.py::test_pfm51_the_buttons_share_one_column_group` |
| PF-M5.2 | Widening the window widens all four equally | `plan.py::create_header` | `::test_pfm52_widening_the_window_keeps_them_equal` (mapped window) |
| PF-M5.3 | The tools row fits the narrowest window | `plan.py::create_header` | `::test_pfm53_the_buttons_fit_the_narrowest_window` |
| PF-M6.1 | A box above Day Start, left by an Earlier drop, accepts a later drop | `plan.py::block_item` (`day_span=self._grid.span`) | `::test_pfm61_a_box_the_day_grew_into_accepts_a_drop` |
| PF-M6.2 | A box past Day End accepts a later drop | same | `::test_pfm62_a_box_the_day_grew_into_at_the_end_accepts_a_drop` |

### PF-M7 and PF-M8 — a continuation's place, and a lunch of the day's own (2026-11-10)

| Criterion | Implementation | Test |
|---|---|---|
| PF-M7.1 | A continuation chip is drawn above the tasks that start in the box | `plan_blocks.py::build_slot_row` (continuations drawn first) | `tests/test_plan_screen.py::test_pfm71_a_continuation_sits_above_what_starts_in_that_box` |
| PF-M8.1 | A lunch block replaces the settings' lunch for that date only | `models.py::BlockType.LUNCH`, `time_block_layout.py::lunch_window`, `::day_grid(lunch=)`, `::build_day_grid` | `tests/test_plan_screen.py::test_pfm81_a_lunch_block_moves_the_lunch_for_that_date` |
| PF-M8.2 | A lunch box takes no tasks wherever it moved to | `time_block_layout.py::can_place` (lunch from `lunch_window`) | `::test_pfm82_a_task_cannot_land_on_the_moved_lunch` |
| PF-M8.4 | Dragging the settings' lunch writes this date's block | `plan_blocks.py::build_slot_row` (`lunch_chip`), `plan.py::bind_lunch_handlers`, `::place_lunch_at` | `::test_pfm84_dragging_the_lunch_chip_gives_this_date_a_lunch_block` |
| PF-M8.5 | A second drag moves that block | `plan.py::place_lunch_at` → `db_manager.py::place_block_at` | `::test_pfm85_a_second_drag_moves_that_block` |
| PF-M8.6 | Clear Day keeps the lunch block | `plan.py::clear_day` (item blocks only) | `::test_pfm86_clear_day_keeps_the_lunch_block` |
| PF-M8.7 | Deleting the block returns the date to Day Settings' lunch | `plan.py::delete_block`, `time_block_layout.py::lunch_window` | `::test_pfm87_deleting_the_lunch_block_returns_the_date_to_the_settings` |

### LRR — the five list screens' row rendering (2026-11-10)

Plan: [`docs/unused-docs/implementation_plan_2026-11-10_list_row_rendering.md`](unused-docs/implementation_plan_2026-11-10_list_row_rendering.md).
Closes `PRI-A1` and `PLC-A1`, both medium, both filed 2026-11-08. Tests are in
`tests/test_priority_level_colors.py`.

| Criterion | Implementation | Test | Status |
|---|---|---|---|
| LRR-M1.1 | The five screens ask the authority for the `P:` chip; no priority factor is compared to a literal anywhere in `screens/` | `today.py`, `upcoming.py`, `all_items.py`, `hierarchical.py`, `completed.py` (`is_priority_critical`, replaced by `level_cell_fill` in PCC-M3 below) | `::test_lrrm11_no_screen_tests_importance_against_a_literal` | done |
| LRR-M1.2 | An importance of 25, and one stored as the string `"20"`, are critical to the chip | `priority_levels.py::priority_level_for_item` → `::_at_least` | `::test_lrrm12_an_off_scale_critical_is_still_critical` | done |
| LRR-M2.1 | A segment fill carries a text colour derived with `pick_text_color`; an unreadable colour keeps the theme's | `priority_levels.py::row_fill` | `::test_lrrm21_a_segment_fill_carries_its_own_text_colour`, `::test_lrrm21_an_unreadable_segment_colour_keeps_the_themes_text` | done |
| LRR-M2.2 | A pale segment colour gets dark text and a dark one light text, both over 4.5:1 | same | `::test_lrrm22_the_segment_text_colour_follows_the_fill` | done |
| LRR-M2.3 | The completed tint still returns `None`, and the segment fill still does not | same | `::test_lrrm23_the_completed_tint_keeps_the_themes_text_colour` | done |

Not code-testable: how the change looks on the user's own segment colours.
That went to the manual checklist in the plan's §5, reported with the batch
rather than asserted.

Three further rows from the cold `learning-qa` pass, all medium, all fixed in
the same batch. They are criteria the plan did not have, so they carry the
finding rather than a plan ID:

| Criterion | Implementation | Test | Status |
|---|---|---|---|
| LRR-M1.1 (second half) | The first guard required an `importance`/`urgency` attribute beside an `int` literal, so it could not see the factor chips' `str(value).strip() == "20"` over a tuple-bound factor — four surviving copies under a test named for banning them | a second AST walk, over every comparison against `20` or `"20"` in `screens/` | `::test_lrr_cold_no_screen_compares_anything_to_twenty` | done |
| LRR-M1.2 (second half) | The I and U factor chips ask the authority per factor, each against its own scale | `priority_levels.py::is_critical_factor`, `::LEVEL_FACTOR_SCALES`; four call sites (Hierarchical draws no factor row) | `::test_lrr_cold_the_factor_chips_ask_the_authority_too` | done |
| LRR-M2.1 (consequence) | A segment-filled row's checkbox and grip follow the fill, as the row text now does; `row_control_kwargs` no longer gates on `source == SOURCE_LEVEL` | `priority_levels.py::row_control_kwargs` | `::test_lrr_cold_a_segment_fill_carries_its_controls_too` | done |

Three below-medium findings were dropped under the sweep budget in
`CLAUDE.md`, and one — a silent fallback — was taken anyway because it shared
an edit with the above: `row_fill` now warns once per unreadable segment
colour. The remaining two are noted in the batch's commit message. One
medium finding was pre-existing rather than a regression and was filed as
`BACKLOG.md`'s `LRR-A1` instead of being swept; it was closed on 2026-11-11 by
the SCV batch below, and the `LRR-A1` entry is gone from `BACKLOG.md`.

### SCV — one authority for a segment colour (2026-11-11)

Plan: [`docs/unused-docs/implementation_plan_2026-11-11_segment_colour_validation.md`](unused-docs/implementation_plan_2026-11-11_segment_colour_validation.md).
Closes `LRR-A1`, medium, filed 2026-11-10. Tests are in
`tests/test_segment_colour_validation.py` except where named otherwise.

| Criterion | Implementation | Test | Status |
|---|---|---|---|
| SCV-M1.1 | Both validators answer from `color_contrast`; a colour is sliced into `int(..., 16)` in `color_contrast.hex_to_rgb` and in the two modules `SCV-A1`/`SCV-A3` name, and nowhere else | `color_contrast.py::hex_to_rgb`, `vps_manager.py::VPSManager._is_valid_hex_color`, `screens/vps_segment_editor.py::VPSSegmentEditorDialog.validate_color` | `::test_scvm11_no_hand_rolled_hex_validator_survives` | done |
| SCV-M1.2 | `#0X1234`, `#1_2345` and `#+12345` are refused by both validators and by the authority; `#0b1010` still passes | same | `::test_scvm12_the_validators_refuse_what_int_base_16_allows`, `::test_scvm12_a_six_digit_colour_that_looks_like_a_literal_still_passes` | done |
| SCV-M1.3 | The editor stores the normalised form, so `#abc` lands as `#AABBCC` | `screens/vps_segment_editor.py::VPSSegmentEditorDialog.save_segment` | `::test_scvm13_the_editor_stores_the_normalised_form`, `tests/test_vps_segments.py::test_scvm13_validate_color_accepts_what_the_normaliser_reads` | done |
| SCV-M2.1 | `_derive_subsegment_color` raises for nothing a caller can hold, and falls back to `#64748B` where it cannot read a base | `vps_manager.py::VPSManager._derive_subsegment_color` | `::test_scvm21_deriving_from_a_malformed_colour_falls_back`, `::test_scvm21_deriving_answers_for_anything_a_caller_can_hold`, `::test_scvm21_a_valid_colour_still_derives_what_it_always_did` | done |
| SCV-M2.2 | `#+12345` falls back rather than deriving `#0B368D` from a misread slice | same | `::test_scvm22_a_colour_that_parses_wrongly_is_not_derived_from` | done |
| SCV-M3.1 | The repair pass repairs a row holding `#0X1234` instead of skipping it, the repair persists, and the three taxonomy writers store the normalised form | `vps_manager_taxonomy.py::get_vision_subsegments`, `::get_vision_categories`, `::update_vision_subsegment_color`, `::update_vision_subsegment`, `::update_vision_category` | `::test_scvm31_the_repair_pass_sees_a_malformed_stored_colour`, `::test_scvm31_the_taxonomy_writers_store_the_normalised_form` | done |
| SCV-M4.1 | `row_fill` returns a `#RRGGBB` fill or none at all, never the raw stored value | `priority_levels.py::row_fill` | `tests/test_priority_level_colors.py::test_scvm41_a_malformed_segment_colour_does_not_become_a_fill` | done |
| SCV-M5.1 | `segment_descriptions.color_hex` is gated where it is written, not only in the dialog; the shipped seeds are already normalised | `vps_manager.py::VPSManager._segment_color_to_store`, called from `::create_segment` and `::update_segment` | `::test_scvm51_the_segment_writers_refuse_and_normalise_a_colour`, `::test_scvm51_the_vsp_admin_writers_cannot_store_a_bad_colour`, `::test_scvm51_the_seeded_segments_are_already_normalised` | done |

| SCV-M6.1 | `_create_or_get_vision_subsegment` / `_create_or_get_vision_category` store the normalised colour rather than the text as typed | `vps_manager_taxonomy.py::_create_or_get_vision_subsegment`, `::_create_or_get_vision_category` | `::test_scvm61_the_create_helpers_store_a_normalised_colour`, `::test_scvm61_the_category_helper_stores_a_normalised_colour` | done |
| SCV-M6.2 | The segment editor opens on a malformed stored colour, with the stored text in the entry and a readable swatch | `screens/vps_segment_editor.py::VPSSegmentEditorDialog.__init__`, `::load_segment_data` | `::test_scvm62_the_segment_editor_opens_on_a_malformed_stored_colour` | done |
| SCV-M6.3 | Every remaining site that hands a stored colour to `ctk.CTkFrame(fg_color=…)` is gated: the accent stripe, the screens' colour owner, the category chip and the Vision Elements swatch | `theme.py::apply_segment_accent`, `screens/segment_color_utils.py::_normalize_color`, `::resolve_chip_colors`, `screens/vision_segments.py::VisionSegmentsScreen._color_input` | `::test_scvm63_the_accent_stripe_refuses_an_unreadable_colour`, `::test_scvm63_the_colour_maps_normalise_what_they_hand_out`, `::test_scvm63_the_colour_dialogs_open_on_a_malformed_stored_colour` | done |
| SCV-M6.5 | A repair pass logs what it rewrote, "N of M", naming the replaced values | `vps_manager_taxonomy.py::VPSTaxonomyMixin._report_colour_repair` | `::test_scvm65_the_repair_pass_says_what_it_rewrote` | done |
| SCV-M6.6 | The category pass queries the subsegments and the colour map at most once per call, not once per bad row | `vps_manager_taxonomy.py::get_vision_categories`, `::get_vision_subsegments` | `::test_scvm66_the_category_pass_does_not_requery_per_row` | done |
| SCV-M6.7 | A colour guessed for a segment with no Settings entry is shown and not stored | `vps_manager.py::VPSManager.match_segment_color`, `vps_manager_taxonomy.py::get_vision_subsegments` | `::test_scvm67_an_unloaded_segment_colour_is_not_persisted` | done |

| SCV-M7.1 | The Vision Elements lists render on a malformed stored segment colour, so the row's Edit button exists | `screens/vision_segments.py::_chip_color`, `::refresh_segments`, `::refresh_subsegments`, `::refresh_categories` | `::test_scvm71_the_vision_elements_segment_list_renders_a_malformed_colour` | done |
| SCV-M7.2 | The Pick button opens the colour chooser on a readable colour, not on the stored text | `screens/vision_segments.py::VisionSegmentsScreen._color_input` | `::test_scvm72_the_colour_picker_opens_on_a_malformed_stored_colour` | done |
| SCV-M7.3 | A colour derived from a segment whose *own* colour is malformed is shown and not stored | `vps_manager_taxonomy.py::get_vision_subsegments`, `::get_vision_categories` | `::test_scvm73_a_malformed_parent_segment_colour_is_not_persisted` | done |
| SCV-M7.4 | Settings → VSP Life Segments renders on a malformed stored colour | `screens/settings_vsp_segments.py::SettingsVSPSegmentsMixin.create_segment_row` | `::test_scvm74_the_settings_segment_list_renders_a_malformed_colour` | done |

One item is not code-testable and is reported as a five-step manual
checklist instead: what the segment editor and the VSP screens do on screen
(plan §6). Two adjacent issues are filed rather than swept, as `BACKLOG.md`'s
`SCV-A1` and `SCV-A2`. A third is `SCV-A3`, which the plan's §5 recorded as
"correct already" and which is not: `_text_color_for_background` misreads the
same sign/prefix family, with a cosmetic consequence and no live caller that
reaches it. Filed with that correction rather than fixed.

**SCV-M5.1 was not in the approved plan.** It is a medium finding from a cold
pass over the plan and the working tree, run by another session on 2026-11-11,
and it is in this batch because `CLAUDE.md` fixes medium-or-higher findings in
the session that finds them. The same pass found two other mediums that are
corrections to the plan's own text rather than to the code, and they are
recorded here rather than by editing a dated record: §7's verification command
names `tests/test_vps_integration.py`, which references nothing this batch
touches, while the three files that do reference it are absent (the batch was
verified against those, named in the handoff note); and SCV-M1.1's "exact count
0" is unsatisfiable as worded and contradicts §5 of the same plan — there are
11 such sites in `src/` and this batch's scope removes 5. The criterion as
tested is the per-module exact counts in the row above, which is what
`test_scvm11_no_hand_rolled_hex_validator_survives` asserts.

Three existing tests changed, each with its reason stated in its own docstring
and all three reason (b), the behaviour changed intentionally:
`tests/test_priority_level_colors.py::test_lrrm21_an_unreadable_segment_colour_keeps_the_themes_text`
no longer asserts the raw value is the fill (SCV-M4.1), and
`tests/test_vps_segments.py::test_bc3_validate_color_rejects_everything_else`
no longer lists `#abc` and `aabbcc` as refusals (SCV-M1.3, plan §4), and
`::test_bc3_the_editor_seeds_its_colour_from_the_segment` asserts the stored
`#0A1B2C` rather than the `#0a1b2c` it was created with (SCV-M5.1).

**SCV-M6 is the cold pass's own findings.** The required cold `learning-qa`
pass over `1b23d92` returned seven, two of them high, and `CLAUDE.md` fixes
medium-or-higher in the session that finds them. SCV-M6.4 has no row because
that finding was a docstring overclaim, not a defect: `hex_to_rgb` said it was
"the one place in the app" that slices a colour, and `row_fill` said it was
"the last gate before `ctk.CTkFrame(fg_color=…)`". Both are corrected in
place, and SCV-M6.3 is what the second one being false actually cost.

Two further tests changed for SCV-M6.3, both reason (b):
`tests/test_unified_panel_design.py::test_updm56_a_row_with_no_category_colour_takes_the_subsegments`
and `::test_updm62_a_row_with_no_category_colour_takes_the_subsegments` now
expect the canonical `#RRGGBB` from the chip resolver. No consumer in `src/`
compares one of those values by equality; the repair pass's own `color ==
stored` compares against the database, not against a resolved colour.

**SCV-M7 is a second cold pass's findings.** The sweep budget requires a
further pass when one produces a high, and prefers a different failure family:
this one took test quality and the UI contract where the first took the
failure patterns. One high, three mediums and two lows, all six fixed, because
the two lows were a vacuous assertion and a correctness hole in SCV-M6.7
itself rather than cosmetic.

Its high is the one worth recording. SCV-M6.2 and SCV-M6.3 made every colour
dialog openable on a malformed stored value, and both screens that *list* a
segment still raised before the row's Edit button was created — so the dialogs
could not be reached, on the screen
`priority_levels._warn_unreadable_segment_color` names as the place to go.
`settings_vsp_segments.py` is not in the SCV diff and is fixed here anyway
rather than filed under global rule 10: it is the screen the batch's own
manual checklist items 1 and 2 use, so with it raising those items cannot be
performed at all.

Two tests in `tests/test_segment_colour_validation.py` were corrected by the
same pass, both of them this batch's own:
`::test_scvm31_the_taxonomy_writers_store_the_normalised_form` read back
through the SCV-M3.1 repair pass, which canonicalises on read, and passed with
all three writers reverted to `.strip().upper()`; it now asserts the table and
was mutation-proved red at `#ABC`. `::test_scvm66_the_category_pass_does_not_requery_per_row`
asserted a colour-map ceiling that could not fail, because the parent
subsegment's colour was readable and the branch was never entered; it is now
an exact count with the parent seeded malformed.

### PCC — the priority scheme moves from the row to the Priority cell (2026-11-11)

Plan: [`docs/unused-docs/implementation_plan_2026-11-11_priority_cell_colour.md`](unused-docs/implementation_plan_2026-11-11_priority_cell_colour.md).
Closes `PLC-A3`, low, filed 2026-11-08 — the `P:` chip's hard-coded `danger`,
which that filing called "worth a decision rather than leaving it implicit".
The decision was the user's, taken 2026-11-11, and the entry is gone from
`BACKLOG.md`. Tests are in `tests/test_priority_level_colors.py`.

| Criterion | Implementation | Test | Status |
|---|---|---|---|
| PCC-M1 | A priority level is no longer one of `row_fill`'s branches; precedence is segment, then completed, then nothing | `priority_levels.py::row_fill` | `::test_pccm1_a_level_no_longer_fills_a_row`, `::test_pccm1_segment_and_completed_still_fill_a_row` | done |
| PCC-M1 (visible) | No rendered row in any of the five screens carries a priority tint | the five row builders | `::test_pccm1_a_rendered_row_has_no_priority_tint` | done |
| PCC-M1 (signature) | `row_fill` no longer takes `settings` or `item`, the two it needed only to reach the level | same | `::test_pccm1_row_fill_no_longer_takes_the_settings_or_the_item` | done |
| PCC-M2 | One authority for what colour a level draws, deriving the text with `pick_text_color` | `priority_levels.py::fill_for_level`, `::level_cell_fill` | `::test_pccm2_the_priority_cell_takes_its_level_colour` | done |
| PCC-M2 | A cleared level, and "No high or critical", give no fill **and** no text colour | same | `::test_pccm2_an_unset_level_means_no_cell_fill` | done |
| PCC-M2 | The cell's text clears 4.5:1 against the fill, over six colours spanning the range | same, with `color_contrast.py::pick_text_color` | `::test_pccm2_the_cell_text_clears_the_contrast_bar` | done |
| PCC-M3 | Exactly one `level_cell_fill` call in each of the five row builders, five in total | `today.py`, `upcoming.py`, `all_items.py`, `hierarchical.py`, `completed.py` | `::test_pccm3_every_priority_cell_calls_the_helper` | done |
| PCC-M3 | The cell's `fg_color`, `text_color` and `corner_radius` come from that fill, with the fallbacks that keep an uncoloured cell drawable | same | `::test_pccm3_the_cell_options_come_from_the_helper` | done |
| PCC-M3 (rendered) | The colour CustomTkinter actually holds on the widget, per screen and per level | same | `::test_pccm3_a_rendered_priority_cell_carries_the_level_colour` | done |
| PCC-M3 (rendered) | A colour the *user* saved, not a shipped default, reaches the real widget with its derived text — the positive twin the fallback-to-default render needs | same | `::test_pccm3_a_saved_colour_reaches_the_real_widget` | done |
| PCC-M3 (rendered) | An uncoloured cell draws in the row's own text colour, asserted against a sibling label in the same row | same | `::test_pccm3_an_uncoloured_cell_keeps_the_rows_text` | done |
| PCC-M3 (harness) | The render subprocess resolves no path in the user's real application-support directory | `tests/render_priority_cells.py` | `::test_rlsm1_neither_render_helper_touches_the_real_data_dir[render_priority_cells.py]` — superseded 2026-11-12: the single-helper guard was replaced by the parametrised one when RLS-M1 found the second helper had the same defect | done |
| PCC-M4 | A critical I/U factor chip takes the Any Critical colour; four screens, Hierarchical having no factor row | `today.py`, `upcoming.py`, `all_items.py`, `completed.py` | `::test_pccm4_the_chip_options_come_from_the_level`, `::test_pccm4_a_rendered_critical_chip_carries_the_level_colour` | done |
| PCC-M5 | `palette["danger"]` is read in none of the five row builders, as an exact count scoped to the builder | same five | `::test_pccm5_no_row_builder_reaches_for_the_danger_palette` | done |
| PCC-D1 | `AGENTS.md`'s *Semantic color rules* says what satisfies the derived-foreground rule now | `AGENTS.md` | none — no test reads prose (`effort-budget.md` §5) | done |
| PCC-D2 | `docs/USER_GUIDE.md`'s *Priority Colours* describes the cell, not the row | `docs/USER_GUIDE.md` | none, same reason | done |
| PCC-D3 | This section | this file | none, same reason | done |
| PCC-D4 | `BACKLOG.md` gains `PCC-A1` and `PCC-A3`, and loses `PLC-A3`, closed by this batch | `BACKLOG.md` | none, same reason | done |

Not code-testable: how the change looks on a **VSP-segment-coloured row**,
where an uncoloured Priority cell inherits the text colour that row derived,
and on a **completed row**, whose measurement is `PCC-A3`. The helper creates
no segment and renders no filled row, so neither composition is built by any
assertion. Both are in the plan's §8 checklist, reported with the batch.

Two things that paragraph deferred to a human on 2026-11-11 are now asserted,
after the cold passes of 2026-11-12 pointed out that neither was: a colour the
user saved reaching the real widget (`::test_pccm3_a_saved_colour_reaches_the_real_widget`
— the render of the shipped defaults could not tell a working settings read
from a broken one, since `level_color` falls back to the same value), and an
uncoloured cell keeping the row's text (`::test_pccm3_an_uncoloured_cell_keeps_the_rows_text`,
which the plan listed as an acceptance test and the build did not write).

**Five tests were retired or rewritten, all because the behaviour changed
intentionally** (`CLAUDE.md`, *Test rules*, clause (b)). Each disposition is
recorded where the test was or in the replacement's docstring, not only here:

| Was | Now |
|---|---|
| `::test_plcm41_a_row_takes_its_level_colour` | **Retired.** Its claim is the one reversed. A comment stands where it was. |
| `::test_plcm42_segment_and_completed_still_win` | **Rewritten** as `::test_pccm1_segment_and_completed_still_fill_a_row`, minus the level clause. |
| `::test_plcm43_an_unset_level_means_no_fill` | **Moved** to `::test_pccm2_an_unset_level_means_no_cell_fill`, keeping the `None`-not-`""` reason and adding the text-colour clause. |
| `::test_plcm44_level_fill_text_clears_the_contrast_bar` | **Moved** to `::test_pccm2_the_cell_text_clears_the_contrast_bar`, same six colours. |
| `::test_plcm49_controls_follow_a_level_fill` | **Retired.** It built a `RowFill` by hand so it would have stayed green while guarding a state the app can no longer reach. `row_control_kwargs` is unchanged and still covered for segment fills. |

Three more were retargeted rather than re-aimed: `::test_plcm45` lost two dead
locals, `::test_plcm46` reaches the level colour through `fill_for_level`
instead of `row_fill`, and `::test_plcm4_a_completed_row_in_all_items_still_uses_the_status_check`
dropped the two arguments. `_chip_condition` became
`_cell_fill_expression`: it read the local `is_priority_critical`, which the
five screens kept beside the cell while the cell was red-or-nothing, and now
compiles the `level_cell_fill` call that replaced it.
`::test_lrrm12_an_off_scale_critical_is_still_critical` asks the same question
of the colour that it asked of the flag, over the same four inputs.

Adjacent, found and not fixed (global rule 10). Both are low, so
`effort-budget.md` §3 would drop them; the user was asked on 2026-11-12 and
chose to file one:

- **`PCC-A1`, filed in `BACKLOG.md`** — `screens/item_editor_dialogs.py:257`
  and `:476` draw a `P:` score with no colour at all in the parent/child
  picker dialogs, the only other list-shaped place a score appears.
- **Not filed** — the score column's magic widths, already open as `PRI-A2`,
  sit on the exact lines this batch edited and were deliberately left alone.
  Filing it again would put two items in `BACKLOG.md` for one width problem.
- **`PCC-A3`, filed in `BACKLOG.md`, medium** — the two cold passes of
  2026-11-12 both found that a completed row's Priority cell measures 1.02:1
  against the row in light mode, where the red it replaced was 5.77:1. The
  colours were approved knowing they are pale; the composition was not part of
  that approval, so the numbers were put to the user, who chose to ship and
  file rather than alter the colours or add a border. Dark mode improves
  (13.4:1 against 2.27:1). No assertion covers it; it is the plan's §8 item 4.
  **Fixed 2026-11-12:** bordered cell, `screens/priority_cell.py`; guard
  `test_pcca3_a_filled_cell_has_an_edge_on_every_row_surface`.

## LM — lunch moves to any box, in either direction (2026-11-12)

No plan file: six criteria, one screen, one afternoon. Reported from the
running screen — lunch could be dragged away from where it starts and not
back. Root cause at `time_block_layout.py::can_place`: `ignore_lunch=True`
passed `lunch = None`, which `day_grid` reads as the window Day Settings
names — the one hour a lunch block is always leaving. The flag is now
`placing_lunch` and passes the `NO_LUNCH = (0, 0)` sentinel.

| Criterion | Implementation | Test | Status |
|---|---|---|---|
| LM-1 | The move is not one-way: the settings hour, away, and back, repeatedly, with the status naming the time lunch arrived at rather than the one it left | `time_block_layout.py` (`NO_LUNCH`, `can_place`), `db_manager.py::place_block_at`, `screens/plan.py::place_lunch_at` | `tests/test_plan_screen.py::test_lmm1_lunch_moves_off_the_settings_hour_and_back_again` | done |
| LM-2 | A box full of tasks does not refuse the day's lunch; the tasks it displaces are surfaced under "Outside the day" | `time_block_layout.py::can_place` (the `placing_lunch` early return) | `tests/test_time_block_crud.py::test_lmm2_lunch_is_not_refused_by_a_box_that_is_full_of_tasks` | done |
| LM-3 | The move says how many Time Blocks it displaced | `screens/plan.py::_outside_ids`, `::_displaced_note` | `tests/test_plan_screen.py::test_lmm3_a_lunch_move_says_how_many_blocks_it_displaced` | done |
| LM-4 | Choosing a length for a lunch sitting on the settings hour is not refused | `db_manager.py::set_block_length` (passes `placing_lunch`) | `tests/test_time_block_crud.py::test_lmm4_a_lunch_block_can_be_lengthened_on_the_settings_hour` | done |
| LM-5 | The resize gesture announces what the move gesture announces, through the same helper | `screens/plan.py::set_block_minutes` | `tests/test_plan_screen.py::test_lmm5_a_lunch_resize_says_how_many_it_displaced` | done |
| LM-6 | The move path checks the day being drawn, as the add path does, so a box "Earlier"/"Later" drew takes the lunch on every gesture and not only the first | `screens/plan.py::place_lunch_at` (`day_span=self._grid.span`) | `tests/test_plan_screen.py::test_lmm6_lunch_moves_onto_a_box_the_extended_day_drew` | done |

LM-5 and LM-6 are the two medium findings of the cold pass of 2026-11-12,
fixed in loop (`01c042a`). The four lows it found were dropped under
`effort-budget.md` §3, except the wording: the displaced clause said "moved
below the day" for a group headed **Outside the day**, and now names it.

`outside_grid` for a slot the drawn day does not contain is correct and was
kept — the refusal the user reported was never that one.

Adjacent, found and not fixed (global rule 10): `LMM-A1` (medium), `LMM-A2`
and `LMM-A3` (low), filed in `BACKLOG.md` on 2026-11-12. `LMM-A1` is the same
stale-day-shape bug one call site along, in `move_block_to_slot`.

## PBG — the priority badge replaces the Plan screen's band colouring (2026-11-12)

Plan: `docs/unused-docs/implementation_plan_2026-11-12_plan_priority_badge.md`

Requirement, as given: *"On the plan screen show the priority badge in the
action item listing. Remove the current priority level coloring."* Both panes,
and the badge carries the level scheme — the two answers settled with the user
before the plan was written.

| Criterion | Implementation | Test | Status |
|---|---|---|---|
| PBG-M1 | A badge column is added to `chip_column_minsizes`, so it reaches both panes or neither; the item row draws in it and a day box leaves it empty | `plan_blocks.py` (`SLOT_BADGE_WIDTH_PX`, `CHIP_BADGE_COLUMN`, `chip_column_minsizes`) | `tests/test_plan_screen.py::test_pdm11_the_item_row_uses_the_chips_column_order`, `::test_pdm12_the_length_sits_beside_the_depth_bars` | done |
| PBG-M2 | The badge reads `P:<score>` on `level_cell_fill`, its text colour from the same `RowFill`, falling back to the row's text when the level has no colour | `plan_blocks.py::build_item_row`, `plan.py` (passes `settings`) | `tests/test_plan_screen.py::test_pbgm2_the_item_rows_badge_carries_the_level_colour` | done |
| PBG-M3 | An item row is drawn on the theme's surface and its bar carries no colour | `plan_blocks.py::build_item_row` | `tests/test_plan_screen.py::test_pbgm3_an_item_row_is_the_themes_surface_with_a_neutral_bar` | done |
| PBG-M4 | A task's day chip likewise, continuations included; padding keeps its `block_type_colors` bar. Its surface is no longer transparent: PBG-A7 made every chip's fill the surface token its box does not use | `plan_blocks.py::_build_block_chip` | `::test_pbgm4_padding_keeps_its_neutral_and_a_task_does_not`, `::test_pbgm4_a_continuation_box_is_the_same_surface_as_its_first_box`, `::test_pbga7_a_chip_is_not_the_colour_of_the_box_it_sits_in` | done |
| PBG-M5 | The band scheme is deleted, not left dead: six helpers from `plan_blocks.py`, three tables from `theme.py`, `priority_band` from `time_block_layout.py` | those three files | `::test_pbgm5_the_band_scheme_is_gone_from_every_module_that_held_it` | done |
| PBG-M6 | `docs/ui_color_inventory.md` regenerated, since PBG-M5 removes colour literals from `src/` | `tools/color_audit.py` | `tests/test_color_inventory_sync.py` | done |

Three things the plan did not foresee, found by running it:

- **PB-M6.2 is reversed.** The row deliberately did not print its score,
  because the band said it twice already. The user asked for the badge, so
  `test_pbm62_an_item_row_does_not_print_its_priority_score` is retired and
  PBG-M2's guard is its inverse. Case (b) of the test rule: the behaviour
  changed intentionally.
- **The red mark went under the contrast bar.** PD-M9's question mark sat on a
  pale band tint and now sits on `surface_subtle`, which is darker: `#B91C1C`
  measured 4.15:1 there against the 4.5:1 a glyph needs. Light-mode
  `unscheduled_mark` is `#991B1B`, 5.33:1, and
  `test_pdm9_the_two_marks_are_legible_on_the_row_surface` measures it against
  the surface it is actually on.
- **The empty-list note's wrap floor is now out of reach.** The badge widens
  the narrowest items column to 225px, which leaves 169px to wrap in against a
  120px floor. The first cut kept `NOTE_MIN_WRAP_PX` "as defence" and rewrote
  its test to assert that the floor was dead; the sweep called that P27, and it
  was right — a guard nothing can trip is not a guard, and a test named for a
  floor that asserts the floor's unreachability is worse than no test.
  `NOTE_MIN_WRAP_PX` and its `max()` are deleted, and
  `test_the_empty_item_note_wraps_to_the_narrowest_column_there_is` asserts
  what actually keeps the note wrapping: the floor on the column itself.

The bar was going to be the theme's neutral and is **transparent** instead: with
the band gone it carries nothing, and 6px of grey in its place is ink that says
nothing. The widget stays because its height is what holds a title inside its
box. Padding's bar is then the only bar drawn, which is what tells a buffer from
a task now that both surfaces are flat.

Adjacent, found and not fixed (global rule 10): `PRIORITY_BANDS` survives in
`time_block_layout.py` with no reader in `src/` — `test_priority_floor_and_cap`
measures the score's cap against the top threshold, which is why it was kept
rather than deleted with `priority_band`; `UNSCORED_BAND` had no reader at all
and was deleted in the sweep. Filed as PBG-A9 (the level fills are close in
value to the row surface, which is true on all six screens and so is not a
Plan-screen defect) and PBG-A10 (a pre-cap score of five or six digits is wider
than the 60px every screen reserves for it). Four imports in `tests/` were
unused before this batch and still are (`CHIP_BARS_COLUMN`,
`SLOT_MARKER_WIDTH_PX`, `MAX_BLOCKS_PER_SLOT` in `test_plan_screen.py`,
`SchedulingOptions` in `time_block_layout.py`).

### What the cold sweep changed (2026-11-12)

Four cold passes ran over this batch and the LMM fix commits before the push:
one against `learnings.md`'s P1–P44, one against `ui-regression.md` and the
repo's test rules, one over the LMM fixes alone, and a fourth over the in-loop
fixes themselves — the least-reviewed code in any change. Two highs and ten
mediums were fixed in loop; below-medium findings were dropped, bar four that
were plainly false statements this batch had written. The fourth pass produced
no high, which is where the repo's rule stops the sweep. Ten new mutations were
run, each red where expected, every mutated file restored byte-exact.

| Finding | What was wrong | Fix | Guard |
|---|---|---|---|
| badge width | `SLOT_BADGE_WIDTH_PX` was 44px, justified as "wide enough for `P:100`". The scale's top is `MAX_SCORE` = 9999, and a *filled* badge spends `corner_radius` as padding on each side: `P:9999` asks for 57px, overflowing into the title column, which at the pane's floor has no slack | 60px, the same the five list screens reserve, with the measurement in the comment | `::test_pbga5_the_badge_fits_the_column_reserved_for_it` |
| settings not proven | `plan.py` passes `settings=self.settings`, but the only badge test called the builder with `settings=None` and compared against `level_cell_fill(None, item)` — both sides default, so deleting the screen's argument left the suite green while Settings → Priority Colours stopped reaching the screen | a `test_pdm15`-shaped guard: a colour no default uses, set in settings, read off the real row | `::test_pbga2_the_plan_screen_passes_the_users_own_priority_colours` |
| chips had no edge | With the tint gone a task chip and the box holding tasks are both `surface_subtle`, and a padding chip's `"transparent"` resolves to the `surface` its own box is filled with — 1.0:1 either way, and two tasks in one box with nothing between them | **two attempts.** A 1px `border` was fixed first; the fourth pass measured it at 1.34:1 in `davipa` and found it drawn beneath the children, so the stripe and the labels paint over it on three sides. Replaced by `_build_block_chip(..., box_fill=)`: the chip takes whichever surface token its box does not use | `::test_pbga7_a_chip_is_not_the_colour_of_the_box_it_sits_in`, measured against the chip's real parent |
| row/pane not measured | A reviewer predicted the item row was the exact colour of the pane behind it, reasoning from `CTkScrollableFrame`'s source. Measured on the built screen it is not — `items_scroll` resolves to `surface` and the row is `surface_subtle` — but nothing asserted the pair, and a first attempt at the "fix" did cause the collision | the relationship is measured through `PlanScreen`, not restated | `::test_pbga4_an_item_row_is_not_the_colour_of_the_pane_behind_it` |
| `day_span`, five sites | LM-6 passed the drawn day on the lunch-move path and left its siblings. `move_block_to_slot` took its box index off `_slot_frames`, which is built over the drawn day, and checked against the template; `set_block_length` had no `day_span` parameter at all, so a resize on a box the drawn day added was refused whatever length was asked for | both pass the drawn span; `set_block_length` gains the parameter. `add_padding_block` and AutoLoad still omit it, deliberately — `template_span` names the template as what they may fill — and that line is now drawn in `BACKLOG.md` | `::test_pbga8_an_ordinary_block_moves_onto_a_box_the_extended_day_drew`, `tests/test_time_block_crud.py::test_pbga3_a_block_on_a_drawn_box_can_be_resized` |
| false docstring | `_refuse_unless_it_fits` told every caller that omitting `day_span` checks "the template's hours stretched to this date's own blocks". `can_place` does no stretching. That sentence is what made all five omissions look safe | corrected, and it says where the argument may be omitted on purpose | — (prose) |
| mark contrast, one theme | `test_pdm9` measured the two marks against whichever theme the test process had loaded. `surface_subtle` is `CTkFrame.top_fg_color`, which each theme file sets for itself | measured against all ten bundled themes in both modes, read out of the JSON. All twenty surfaces clear 4.5:1 | `tests/test_time_block_colors.py::test_pdm9_the_two_marks_are_legible_on_the_row_surface` |
| wrap floor | above | above | above |
| stale prose | four statements this batch had written that were false: `_scored_item` said it produced 51200 when the cap makes it 9999; the marker's comment explained its colours as "a mark on a priority fill"; `chip_column_minsizes` said "the same four columns"; a `priority_levels` docstring had a broken line wrap | corrected | — (prose) |
| dead on arrival | `UNSCORED_BAND`, and `MIN_NON_TEXT_CONTRAST` / `MIN_TINT_CONTRAST` / `_luminance_of` in `test_time_block_colors.py`, left behind by the deleted tests — constants naming bars nothing enforces | deleted | — |
| test asserted an unreachable span | `test_pbga3` resized with `DaySpan(0, 20)`; `span_for_blocks` returns `DaySpan(0, 18)` for that fixture, and with it a 60-minute length on box 18 is **still** refused. The test, the docstring and a guide sentence read as though lengthening now worked | the test asserts the reachable span, the write at an equal length, and the refusal past the last drawn box as intended; the docstring and the guide say the same | `tests/test_time_block_crud.py::test_pbga3_a_block_on_a_drawn_box_can_be_resized` |
| two `day_span` docstrings left behind | `place_block_at` still said the fit is checked against "the day that will exist rather than the one on screen", the claim `_refuse_unless_it_fits` was corrected to remove; `add_block_at` documented the parameter not at all | both point at `_refuse_unless_it_fits` | — (prose) |
| a `done` row for deleted code | PRI-M2.7 cited `time_block_layout.py::priority_band` and a test row, both deleted by PBG-M5 | retired, not restated; reason filed in the batch's implementation plan | — |
| two guards a shade loose | `test_pdm9` asserted `len(themes) >= 10`, the kind of floor the test rules forbid; `test_pbgm5`'s gone-map named `priority_band` but not the `UNSCORED_BAND` deleted beside it | an exact count, and both names | both tests above |

The guide changed with the code: the item row's parts, the continuation box
(its shared *colour* said which task owned the half hour, and that colour is
gone), the items-column floor (384px → 444px), the three refusal strings it
quoted verbatim and had wrong, and the resize sentence — the length menu works
on a box the drawn day added, up to the last box on the day; a length past it
is still refused, because widening the day is **Later**'s job.

### What CI caught that the sweep did not (2026-11-12)

The push went red on all three Python versions. Three tests failed, none of
them locally: two measured global theme state they did not set, and one
asserted a floor the badge had moved. Nothing was wrong with the code the sweep
had fixed.

| Finding | What was wrong | Fix | Guard |
|---|---|---|---|
| theme leaked into two colour guards | `test_pbga4` and `test_pbga7` compared `surface` against `surface_subtle` as resolved colours, pinning only the appearance mode. `apply_theme` is global, so they measured whichever theme the suite had left loaded: this file alone leaves CustomTkinter's built-in `blue`, and the full suite leaves `apple_grey` or `black_white`, which set the two tokens to one colour. Green on the touched files, red on CI, same commit | a `two_tone_theme` fixture beside `light_appearance`, same shape and same reason — it loads `themes/blue.json`, asserts the two tokens differ, and restores the previous theme dict | both tests above; proved by pointing the fixture at `apple_grey`, which it refuses |
| the collapse itself | on `apple_grey` and `black_white` a list row was the colour of its pane and a Plan chip the colour of its box, whichever token the code picks. App-wide and older than this batch — PBG-M3 only made the Plan screen join it by taking away the priority tint | **open** — SEP's theme fix was backed out; PBG-A11 is in `BACKLOG.md` | `tests/test_time_block_colors.py::test_pbga11_two_bundled_themes_have_one_surface_where_the_app_wants_two` — an exact set |
| a precondition the badge put out of reach | `test_the_empty_item_note_fits_the_column_it_is_drawn_in` made its narrow column with a 60px title and `plan_items_col_width = 240`; PBG-M1's badge puts that pair's floor at 284. A mapped-window test, so it is skipped on the machine and only CI runs it | case (c), over-specified: both settings go below the floor and the precondition names `items_width_floor()` rather than a literal | the test itself, on CI |

The lesson is the one `light_appearance` was written for and did not finish:
a colour assertion that reads the loaded theme is measuring suite order. Either
pin the theme or read every theme out of its JSON, as `test_pdm9` does.

## Surface separation (SEP, 2026-11-12)

`docs/unused-docs/implementation_plan_2026-11-12_surface_separation.md`.
Backed out the same day: changing the two themes landed differently on each
screen, because an unnamed frame takes its surface from nesting depth. Only
SEP-M5 remains; PBG-A11 is open again.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| SEP-M1 – M4, M6, M7, D1 | the two themes' subtle surface, its guards and records | **backed out** | `themes/`, `tools/generate_ctk_themes.py` restored to `bab64ee` | `::test_pbga11_…` restored |
| **SEP-M5** | the Plan panes name their surfaces, as the theme's light/dark pair, so the row/pane pair does not depend on nesting depth and follows a mode change | done | `src/getmoredone/screens/plan.py` — `create_items_pane`, `create_day_pane` | `tests/test_plan_screen.py::test_pbga4` at app depth; `::test_sepm5_the_named_panes_follow_a_mode_change`, red with the resolved string |

Not covered: the Plan screen is not walked in the running app. Check: both
panes repaint when macOS switches light/dark with Plan open.


## RLS — test harness isolation (2026-11-12)

The six findings of the PCC cold pass of 2026-11-12, accepted by the user and
deferred so the PCC, LMM and PBG work could be pushed first. All six were
re-verified against `ea91971` before the plan was written, not taken from the
review report. Nothing here changes application behaviour: five are in
`tests/`, one is in `conftest.py`.

Tier: **Light** (`effort-budget.md` §1 — the changed paths are `tests/` and
`conftest.py`; `CLAUDE.md`'s *Review sweeps* resolves the same way, "tests,
config or a document alone earns no sweep at all"). So no cold pass ran, and
`/csdp`'s `/code-review` and `/security-review` passes do not apply — its own
guardrail gives a test-only batch the first alone. `effort-budget.md` §9 counts
a findings-fix batch by findings, not lines: six findings, so at most six
guards; this batch adds four. RLS-M2's guard then produced two findings of
its own on CI (RLS-M7, RLS-M8), each with one guard — see *What RLS-M2's
guard caught* below.

| ID | Criterion | Where | Test | Status |
|---|---|---|---|---|
| RLS-M1 | Neither render helper resolves a path in the user's real application-support directory, and each removes the temporary directory it makes | `tests/render_list_screen.py`, `tests/render_priority_cells.py` | `::test_rlsm1_neither_render_helper_touches_the_real_data_dir` (parametrised over both) | done |
| RLS-M2 | The live-data fingerprint covers `weekly_tactic_debug.log`; `app.lock` is excluded, with the reason in the docstring | `conftest.py::_user_data_fingerprint` | `tests/test_settings_isolation.py::test_rlsm2_the_weekly_log_is_fingerprinted` | done |
| RLS-M3 | One `LBL` parser, used by both call sites, tolerant of the separator inside a label's own text | `tests/test_priority_level_colors.py::parse_label_line` | `::test_rlsm3_a_piped_title_parses_to_three_fields` | done |
| RLS-M4 | The unconsumed `.frame_fill` channel is gone, and the fixture docstring describes only what the fixture provides | `tests/render_priority_cells.py`, `tests/test_priority_level_colors.py` | none — see below | done |
| RLS-M5 | The data-directory guard does not create the directory it guards, and asserts positively that the helper's workspace is under the temp root | `::test_rlsm1_…` | the same guard, both halves mutation-proved separately | done |
| RLS-M6 | Each render helper refuses to be imported, since importing one sets `GETMOREDONE_DATA_DIR` process-wide | both helpers | `::test_rlsm6_a_render_helper_refuses_to_be_imported` (parametrised over both) | done |
| RLS-M7 | A `run.py --selftest` child given only `GETMOREDONE_DB` also gets `GETMOREDONE_DATA_DIR`, so its weekly log lands in the temp directory | `tests/test_selftest_cli.py::_run_selftest_subprocess`, `tests/test_first_run.py::_run_selftest` | `tests/test_selftest_cli.py::test_rlsm7_the_selftest_child_keeps_its_weekly_log_out_of_the_real_data_dir` | done |
| RLS-M8 | A handler is attached to the weekly-tactic logger in `pytest_sessionstart`, before collection imports the six modules that build it at module scope, and before the fingerprint is taken | `conftest.py::_preattach_weekly_tactic_log` | `tests/test_settings_isolation.py::test_rlsm8_a_preattached_handler_stops_the_real_log_being_created` | done |
| RLS-D1 | This section | this file | none — no test reads prose (`effort-budget.md` §5) | done |

**RLS-M1 was one environment variable, not two transplants.** The relayed
description of the finding said to copy both the environment block and the
`AppSettings.get_settings_path` patch from `render_priority_cells.py`.
Re-reading showed the patch unnecessary: `get_settings_path` →
`paths.default_settings_path` → `app_data_dir_path() / "settings.json"`, so one
variable redirects the settings file, the weekly log, `app.lock` and the
database together. The other helper needs the classmethod patch only because it
*writes* a chosen settings file. This does not breach the suite's policy of
running with that variable unset (`conftest.py`, guarded by
`test_demo_install.py::test_d1_the_suite_runs_with_no_data_dir_override`): that
policy is about the test-runner process, and a child process sets its own.

**RLS-M6 was applied to both helpers, not the one the finding named.** RLS-M1
gave `render_list_screen.py` the same module-scope side effect
`render_priority_cells.py` had, so guarding only the file the review quoted
would have left the defect in the file this batch created it in — the
inconsistency `CLAUDE.md`'s rule 10 is about.

**RLS-M4 got no guard, deliberately.** It is a deletion plus a docstring
correction; `effort-budget.md` §5 forbids asserting on prose, and a test that a
symbol is absent guards against re-adding something nobody is adding. Finishing
the assertion instead was rejected: equality against the theme's frame fill is
false on Upcoming, whose date-group header frame uses `surface_subtle` and is
reported as a row by the label walk. The weakness the reviewer inferred from
the dead channel — a row tinted `palette["danger"]` passing the
not-a-level-colour check — is already caught by
`::test_pccm5_no_row_builder_reaches_for_the_danger_palette`, an AST check with
an exact count of zero.

Every new guard was mutation-proved against the verbatim original, restored
from a byte-for-byte copy: nine mutations, each red where expected. The M1
proof resolved the real data directory and named it in the failure, which is
the only way to observe that redirect from outside.

Not in scope and still unverified by anything: the CustomTkinter UI contract
(`~/.claude/standards/ui-regression.md`) that PCC's subject matter sits in. The
manual checklist in
`docs/unused-docs/implementation_plan_2026-11-11_priority_cell_colour.md` §8
remains unwalked — no pass has run the application.


### What RLS-M2's guard caught (2026-11-12)

RLS-M2 put `weekly_tactic_debug.log` into the session-end fingerprint, and the
first CI run to carry it — 43286853100 — went red with **2865 passed, 6
skipped and no test failing**. The non-zero exit was the guard reporting that
`/home/runner/.local/share/GetMoreDone/weekly_tactic_debug.log` had changed.
Two separate writers, fixed as RLS-M7 and RLS-M8:

- **RLS-M7, the children.** `run.py --selftest` was given `GETMOREDONE_DB`
  only. `paths.app_data_dir_path`'s own docstring says that variable "isolates
  only the first of those", so the child resolved the real application-support
  directory for everything else, and `get_weekly_tactic_logger` builds a
  `logging.FileHandler` with the default `delay`, which opens — and therefore
  creates — the file on construction. Both helpers that spawn that child now
  pass `GETMOREDONE_DATA_DIR` as well.
- **RLS-M8, the parent.** Six modules call `get_weekly_tactic_logger()` at
  module scope (`db_manager.py`, `vps_schema.py`, `weekly_tactic.py`,
  `weekly_tactic_migrations.py`, `weekly_tactic_maintenance.py`,
  `screens/weekly_items.py`), so the real log existed as soon as collection
  imported any of them. The existing `_isolate_weekly_tactic_log` fixture
  cannot prevent that and says so in its own docstring: a fixture runs after
  collection. `_preattach_weekly_tactic_log` runs in `pytest_sessionstart`
  instead and works through `get_weekly_tactic_logger`'s documented
  idempotence — a logger that already has handlers is returned untouched, so
  the real path is never handed to a `FileHandler`.

**Why CI saw this and the local suite did not.** Creating a file that already
exists changes neither its mtime nor its contents, so on any machine that has
run the application the escape is invisible to a fingerprint. A fresh CI runner
has no such file. Reproducing it locally therefore needed `HOME` redirected to
an empty directory; with that, seven targeted files fired the guard before the
fix and 202 tests pass with no log under the fake data directory after it.

**RLS-M7 is guarded on one of its two call sites.** The guard drives
`tests/test_selftest_cli.py::_run_selftest_subprocess`, and mutating the
override out of that helper turns it red. The identical one-line override in
`tests/test_first_run.py::_run_selftest` has no guard of its own:
`effort-budget.md` §9 allows one guard per finding, and a second copy of the
same assertion would buy the second call site at the cost of the ratio.

## Plan item rows take the Category colour (PSC, 2026-11-12)

User-reported: Plan's item rows ignored the Vision Planning Category colour the
five list screens draw. No plan file; this table is the record.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **PSC-M1** | a Plan item row linked to a Category is filled with its colour, text derived from the fill; unlinked rows unchanged | done | `screens/plan.py::_segment_color_resolver`, `screens/plan_blocks.py::build_item_row` | `tests/test_plan_screen.py::test_pscm1_a_category_colour_fills_the_item_row`, `::test_pscm1_the_plan_screen_passes_each_items_category_colour`; red with the hand-off removed |
| **PSC-M2** | the ✓/? mark and the depth bars follow a Category fill (mark ≥3:1; bars in the row text and a blend toward it) | done | `screens/plan_blocks.py::_mark_color`, `DepthBarStack(colors=)` | `::test_pscm1_a_category_colour_fills_the_item_row`; red with either removed |
| **PSC-M3** | a day-pane task chip (and its continuations) takes its item's Category colour; text and bars follow | done | `screens/plan_blocks.py::_build_block_chip`, `plan.py::load_blocks` | `::test_pscm3_a_day_chip_takes_its_items_category_colour`; red with the fill removed |
| **PSC-M4** | a day-pane task chip draws the item row's priority badge, in the badge column | done | `screens/plan_blocks.py::_build_block_chip` | `::test_pscm4_the_day_badge_carries_the_level_colour`; red with the badge ungridded. `test_pdm11_…` now compares the badge column too (case b) |

## Backlog small fixes (BSF, 2026-11-13)

Plan: `docs/unused-docs/implementation_plan_2026-11-13_backlog_small_fixes.md`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **BSF-M1** | `drag_index` and `_create_from_index` deleted (UPD-A7) | done | `screens/annual_vision_segments.py` | deletion; `tests/test_vsp_tab_adds.py` green |
| **BSF-M2** | unused `tkinter` import deleted (UPD-A8) | done | `screens/weekly_items.py` | deletion; `tests/test_weekly_item_filters.py` green |
| **BSF-M3** | `run` times out after 60s and breaks its error line (SAG-A5, SAG-A11) | done | `tools/agents/check_docs_sync.py::run` | `tests/test_docs_sync_rule.py::test_bsfm3_a_hung_git_is_an_error_with_its_output_on_its_own_line` |
| **BSF-M4** | `-topmost` dropped anywhere in a call, and as a 3.13 keyword (CGH-A1) | done | `conftest.py` | `tests/test_tk_offscreen.py::test_bsfm4_topmost_is_silenced_inside_a_call_that_sets_several` |
| **BSF-M5** | the last two hex parses go through `color_contrast` (SCV-A1, SCV-A3) | done | `screens/drag_schedule_support.py`, `screens/item_editor_weekly_tactic_dialog.py` | `tests/test_segment_colour_validation.py::test_bsfm5_the_two_last_hand_parses_go_through_the_authority` |
| **BSF-M6** | a second LUNCH block on one date is refused (LMM-A2) | done | `db_manager.py::add_block_at` | `tests/test_time_block_crud.py::test_bsfm6_a_second_lunch_block_on_one_date_is_refused` |
| **BSF-M7** | apt retries inside a step time limit (CI-A1) | done | `.github/workflows/tests.yml` | `tests/test_ci_contract.py::test_bsfm7_every_apt_call_retries_inside_a_time_limit` |

## Filter label wording (UPD-A12, 2026-11-13)

Backlog item UPD-A12, settled for the long forms. No plan file; this table is the record.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **UPD-A12** | every lineage filter row labels its filters Segment / SubSegment / Category | done | `screens/weekly_items.py`, `screens/lineage_filters.py::build_combos` | `tests/test_vsp_tab_filters.py::test_upda12_weekly_items_writes_the_filter_labels_out`, `::test_upda12_the_shared_filter_combos_write_the_labels_out` |

## Break and Buffer buttons (PBB, 2026-11-13)

The plan day-controls note "`+ Break` and `+ Buffer` place at the first box that is not full", settled. No plan file; this table is the record.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **PBB-M1** | the buttons place in the first empty box; with none empty, in the first box with room | done | `screens/plan.py::add_padding_block` | `tests/test_plan_screen.py::test_pbbm1_the_break_button_takes_an_empty_half_hour`, `::test_pbbm1_a_day_with_no_empty_box_still_takes_the_break` |

## List pane rebuild (LPR, 2026-11-13)

Backlog item "Six other screens rebuild a scrolling pane by taking it out of the grid". No plan file; this table is the record.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **LPR-M1** | the six list screens' refresh rebuilds rows with the scroll pane left in the grid | partial — not walked on screen | `screens/today.py`, `upcoming.py`, `all_items.py`, `completed.py`, `hierarchical.py`, `vps_planning.py` | `tests/test_list_pane_rebuild.py::test_lprm1_a_refresh_leaves_the_list_pane_in_the_grid` |

## Plan and Scheduler drops (LM3, 2026-11-13)

Backlog items LMM-A3, AWA-A4 and "The Scheduler asks through the platform's dialog inside a drag release". No plan file; this table is the record.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **LM3-M1** | the lunch chip dropped on Earlier/Later writes nothing and sets a warning saying why | done | `screens/plan.py::on_drag_release`, `LUNCH_EDGE_TEXT` | `tests/test_plan_screen.py::test_lm3m1_lunch_dropped_on_an_end_of_the_day_says_why_it_did_nothing` |
| **AWA2-M1** | APE Week Actions rows build no pin grip; Today keeps it | done | `screens/today.py::PIN_DRAG_ENABLED`, `screens/week_actions.py` | `tests/test_ape_week_actions.py::test_awa2m1_the_week_actions_rows_have_no_pin_grip` |
| **DRP-M1** | the Scheduler drag label is hidden and drag state cleared even when the drop raises | done | `screens/drag_schedule.py::on_drag_release` | `tests/test_project_multi_link.py::test_drpm2_a_refused_dialog_on_a_project_drop_writes_nothing_and_ends_the_drag` |
| **DRP-M2** | a `TclError` from the relink question writes nothing and says so on the status line; one from the tactic notice is logged and the drop continues | partial — not walked on screen | `screens/drag_schedule.py::_drop_onto_project` | same test |
| **DRP-M3** | a `TclError` from a date drop's notice leaves what was written, redraws the list, and puts the notice's own text on the status line (a refused week included); the Move Failed error is guarded the same way | partial — not walked on screen | `screens/drag_schedule.py::_apply_drop`, `set_status` | `tests/test_weekly_tactic_surfaces.py::test_drpm3_a_refused_notice_on_a_date_drop_still_refreshes_and_says_so` |

## Priority column (PRC, 2026-11-13)

Backlog items PBG-A10, PRI-A2, PRI-A3 and PCC-A1. No plan file; this table is the record.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **PRC-M1** | a stored score above the cap is set to the cap when the database opens; others untouched | done | `database.py::_run_migrations` | `tests/test_priority_floor_and_cap.py::test_prcm1_a_pre_cap_score_is_capped_when_the_database_opens` |
| **PRC-M2** | all five list screens write `P:n` through `score_text`; widths are named constants shared with the Plan badge | done | `screens/priority_cell.py`, the five row builders, `screens/plan_blocks.py` | `tests/test_priority_level_colors.py::test_prcm2_every_screen_writes_the_score_as_p_n` |
| **PRC-M3** | the Set Parent and Show Related pickers colour the score cell by level | done | `screens/item_editor_dialogs.py::_priority_cell` | `tests/test_priority_level_colors.py::test_prcm3_a_picker_row_draws_the_level_colour` |

## Day Start keeps clock times (PD-M14.4, PD-M14.7, 2026-11-13)

Backlog item SBN-A3. Plan: `docs/unused-docs/implementation_plan_2026-11-13_day_start_keeps_clock_times.md`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **PD-M14.4a** | 09:00→08:00 on three dates: every block keeps its time, slot +2 | done | `db_manager.py::shift_day_start` | `tests/test_time_block_crud.py::test_pdm144_changing_the_hours_keeps_clock_times` |
| **PD-M14.4b** | a settings write that fails or raises rolls the renumber back; the dialog says so and restores the hours | done | `db_manager.py::shift_day_start`, `screens/plan_settings_dialog.py::save` | `tests/test_time_block_crud.py::test_pdm144_a_renumber_that_fails_leaves_the_hours_alone`, `tests/test_plan_screen.py::test_pdm144_a_failed_settings_write_renumbers_nothing` |
| **PD-M14.4c** | a part-box move is refused while blocks have boxes | done | same | `tests/test_time_block_crud.py::test_pdm144_a_part_box_move_is_refused_while_blocks_are_planned`, `tests/test_plan_screen.py::test_pdm144_a_part_box_move_is_refused_in_the_dialog` |
| **PD-M14.4d** | the dialog renumbers and the status line counts the blocks | partial — not walked on screen | `screens/plan.py::open_settings`, `on_settings_saved` | `tests/test_plan_screen.py::test_pdm144_the_dialog_keeps_planned_work_on_its_clock` |
| **PD-M14.7a** | a box that disagrees with its recorded time goes back to that time, negative before Day Start | done | `db_manager.py::repair_slots_from_times` | `tests/test_time_block_crud.py::test_pdm147_a_block_is_put_back_on_the_time_it_was_planned_at` |
| **PD-M14.7b** | a day that agrees is not written, on any load | done | same | `tests/test_time_block_crud.py::test_pdm147_a_day_that_agrees_is_not_touched` |
| **PD-M14.7c** | a repair that would not fit writes nothing and says why | done | same | `tests/test_time_block_crud.py::test_pdm147_a_repair_that_does_not_fit_writes_nothing` |
| **PD-M14.7d** | an unconfirmed day shape repairs nothing | done | `screens/plan.py` load path | `tests/test_plan_screen.py::test_pdm147_an_unconfirmed_day_shape_repairs_nothing` |
| **PD-M14.7e** | opening a day repairs it and the status line counts the blocks | partial — not walked on screen | same | `tests/test_plan_screen.py::test_pdm147_opening_a_day_puts_blocks_back_and_says_so` |
| **PD-M14.7f** | a recorded time no box starts at is left and counted, not floored | done | `db_manager.py::repair_slots_from_times`, `screens/plan.py::repair_status` | `tests/test_time_block_crud.py::test_pdm147_a_time_no_box_starts_at_is_left_and_counted` |
| **PD-M14.7g** | a lunch put back over a block that stays writes nothing | done | `db_manager.py::repair_slots_from_times` | `tests/test_time_block_crud.py::test_pdm147_lunch_put_back_over_a_block_that_stays_writes_nothing` |
| **PD-M14.7h** | after a save, a refused repair is said as a warning, not covered by "saved" | done | `screens/plan.py::on_settings_saved` | `tests/test_plan_screen.py::test_pdm147_a_refused_repair_is_not_covered_by_saved` |
| **PD-M14.7i** | an off-box time is counted even when its box matches the floor; adoption's one-time notice keeps a repair warning beside it | done | `db_manager.py::repair_slots_from_times`, `screens/plan.py` load path | `tests/test_time_block_crud.py::test_pdm147_an_off_box_time_is_counted_even_when_the_floor_agrees`, `tests/test_plan_screen.py::test_pdm147_adoption_is_still_said_beside_a_repair_warning` |
| **PD-M14.4e** | a failed restore says the file holds the new hours; any other error restores the hours in memory | done | `screens/plan_settings_dialog.py::save` | `tests/test_plan_screen.py::test_pdm144_a_failed_restore_says_the_file_holds_the_new_hours`, `::test_pdm144_an_unexpected_error_puts_the_hours_back_in_memory` |

Review: learning-qa and a cold correctness pass, both over `4aef168...61d86fb`/`194211e`. Medium findings fixed above (status overwritten, restore unchecked, floor to an unrecorded time, lunch over a block that stays). A cold pass over the fix commit found two more (PD-M14.7i), fixed. Dropped as low: the renumber count covers all dates; repaired blocks keep their old `position`; one historic block refuses a part-box Day Start move.

## Google Calendar into the Plan, read half (CIP batch 1, 2026-11-13)

Spec: `docs/spec_2026-11-08_calendar_into_the_plan.md`. Plan, with decisions D1 to D13: `docs/unused-docs/implementation_plan_2026-11-13_calendar_into_the_plan_read_half.md`. `TC` is `tests/test_calendar_commitments.py`, `TS` is `tests/test_plan_screen_commitments.py`, `TG` is `tests/test_time_grid.py`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **CIP-M0.1** | one event is both an action item and a commitment | done | `calendar_importer.py`, `calendar_commitments.py` | `TC::test_cipm01_one_event_is_both_an_item_and_a_commitment` |
| **CIP-M0.3a** | deleting the item leaves the commitment | done | `db_manager_commitments.py` | `TC::test_cipm03_deleting_the_item_leaves_the_commitment` |
| **CIP-M1.1** | table on a fresh and a migrated database, twice | done | `database.py::ensure_calendar_commitment_tables` | `TC::test_cipm11_the_table_exists_fresh_and_migrated`, `TC::test_cipm11_the_migration_runs_twice_safely` |
| **CIP-M1.2** | `CalendarCommitment` appended; existing models unchanged | done | `models.py` | `TC::test_cipm12_existing_models_construct_positionally` |
| **CIP-M1.3** | never read, read and empty, read and failed | done | `db_manager_commitments.py` | `TC::test_cipm13_three_states_of_a_date` |
| **CIP-M1.4** | only the fetched dates change, in one transaction | done | `replace_commitments_for_dates` | `TC::test_cipm14_only_the_fetched_dates_change`, `TC::test_cipm14_a_failure_part_way_writes_nothing` |
| **CIP-M1.5** | dismissal survives a refetch, keeps its row id, lapses when the meeting becomes editable, and is not lost to a concurrent read | done | same | `TC::test_cipm15_dismissal_survives_a_refetch`, `TC::test_cipm15_a_row_keeps_its_id_across_reads`, `TC::test_cipm15_an_ignored_meeting_that_becomes_editable_holds_again`, `TC::test_cipm15_a_read_holds_the_write_lock_before_it_reads_dismissals` |
| **CIP-M2.1** | one paginated call per calendar for the range | done | `calendar_commitments.py::fetch_commitments`, `google_calendar.py::list_events_between` | `TC::test_cipm21_seven_days_is_one_call_per_calendar`, `TC::test_cipm21_every_page_is_read` |
| **CIP-M2.2** | a lapsed sign-in is reported, not raised | done | `refresh_commitments`, `screens/plan_commitments.py::refresh_status` | `TS::test_cipm22_a_lapsed_sign_in_is_reported`, `TC::test_cipm22_a_lapsed_sign_in_is_recorded_not_raised` |
| **CIP-M2.3** | offset times stored as local wall clock; split at midnight (D4, D5) | done | `parse_event` | `TC::test_cipm23_an_offset_time_is_stored_as_local_wall_clock`, `TC::test_cipm23_an_event_over_midnight_is_two_commitments` |
| **CIP-M2.4** | all-day events hold no box | done | same | `TC::test_cipm24_an_all_day_event_holds_no_slot` |
| **CIP-M2.5** | four exclusions, each counted | done | `exclusion_of` | `TC::test_cipm25_each_exclusion_is_counted` |
| **CIP-M2.6** | an unparseable event is named, not guessed | done | `fetch_commitments` | `TC::test_cipm26_an_unparseable_event_is_named_not_guessed` |
| **CIP-M2.7** | a failed read keeps the cache and records the failure | done | `refresh_commitments` | `TC::test_cipm27_a_failed_fetch_keeps_what_was_known` |
| **CIP-M2.8** | one event on two calendars is one commitment; the first-listed calendar's copy decides (changed from "most permissive", see the spec) | done | `fetch_commitments` | `TC::test_cipm28_one_event_on_two_calendars_is_one_commitment`, `TC::test_cipm28_declined_on_my_calendar_is_left_out_whatever_a_shared_copy_says` |
| **CIP-M3.1** | an exported day read back holds no box | done (fake calendar) — partial live, walk item 4 | `exclusion_of` | `TC::test_cipm31_an_exported_day_read_back_holds_no_slot` |
| **CIP-M3.2** | a commitment holds every box it touches | done | `calendar_commitments.py::slots_held_by` | `TG::test_cipm32_a_commitment_holds_every_slot_it_touches` |
| **CIP-M3.3** | `SLOT_COMMITTED` on every write path, worded, and in the finders | done | `time_block_layout.py::can_place`, `db_manager.py` | `TC::test_cipm33_every_write_path_refuses_a_committed_slot`, `TC::test_cipm33_adoption_does_not_put_a_block_under_a_meeting`, `TS::test_cipm33_every_refusal_has_a_sentence`, `TS::test_cipm33_the_free_slot_finders_skip_committed_slots`, `TG::test_tgm23_each_refusal_has_its_own_reason` |
| **CIP-M3.4** | someone else's meeting can be ignored for a date; editable ones cannot | done | `set_commitment_dismissed`, `commitment_menu_entries` | `TC::test_cipm34_dismissing_frees_the_slots_locally`, `TC::test_cipm34_can_edit_comes_from_the_event`, `TS::test_cipm34_an_editable_commitment_offers_no_dismiss`, `TS::test_cipm34_a_dismissed_commitment_is_drawn_as_ignored`, `TS::test_cipm34_an_ignored_meeting_before_the_day_is_listed_and_can_be_held_again` |
| **CIP-M3.5** | not counted in the summary or the box's occupants | done | `build_day_grid` | `TS::test_cipm35_the_day_summary_does_not_count_a_commitment`, `TG::test_cipm35_slot_occupancy_does_not_count_a_commitment` |
| **CIP-M3.6** | drawn with its times, in its own colour token | partial — not walked, walk item 1 | `screens/plan_blocks.py::build_slot_row`, `build_commitment_chip` | `TS::test_cipm36_a_commitment_is_drawn_with_its_times`, `TS::test_cipm36_its_colour_is_the_commitment_token_not_a_priority_fill` |
| **CIP-M3.7** | an early commitment widens the day (D8) | done | `span_for_blocks` | `TG::test_cipm37_an_early_commitment_widens_the_day` |
| **CIP-M3.8** | all-day events in the strip | done | `strip_entries` | `TS::test_cipm38_all_day_events_are_in_the_strip` |
| **CIP-M3.9** | overlapping commitments both drawn, union held | done | `committed_slots` | `TG::test_cipm39_overlaps_hold_the_union`, `TS::test_cipm39_both_overlapping_commitments_are_drawn` |
| **CIP-D4** | range edge, and past the last box | done | `parse_event`, `is_off_grid` | `TC::test_cipd4_a_date_before_the_range_is_not_written`, `TS::test_cipd4_a_commitment_past_the_last_box_is_listed_in_the_strip` |
| **CIP-D6** | a forbidden calendar is skipped and named; its known meetings, and an unreadable event's, stay; the date records a warning; a 403 with no readable reason is not "forbidden" | done | `fetch_commitments`, `replace_commitments_for_dates`, `age_text`, `google_calendar.py::_with_retry` | `TC::test_cipd6_a_forbidden_calendar_is_skipped_and_named`, `TC::test_cipd6_a_non_retryable_403_is_forbidden`, `TC::test_cipd6_a_skipped_calendar_keeps_its_known_meetings`, `TC::test_cipd6_an_unparseable_event_keeps_its_known_row`, `TC::test_cipd6_a_403_with_no_readable_reason_is_not_forbidden` |
| **CIP-D7** | a malformed setting falls back to the default | done | `app_settings.py::_normalize_commitment_settings` | `tests/test_plan_settings.py::test_cipd7_a_string_calendar_list_falls_back` |
| **CIP-D12** | planned work under a new meeting stays, is marked, counted, movable, exported | done | `held_by_block`, `DayGrid.overlapping` | `TC::test_cipd12_a_block_under_a_new_commitment_can_still_be_shortened`, `TS::test_cipd12_an_overlapping_block_is_marked_and_counted`, `TS::test_cipd12_the_export_still_sends_it` |
| **CIP-M5.1** | the Plan paints with no network call | done | `load_commitments` | `TS::test_cipm51_opening_plan_makes_no_call` |
| **CIP-M5.2** | Refresh disabled first, back on success and refusal; a rebuilt screen sees a read in flight | done | `refresh_calendar`, `sync_refresh_button` | `TS::test_cipm52_refresh_disables_first`, `TS::test_cipm52_a_rebuilt_screen_sees_the_fetch_in_flight` |
| **CIP-M5.3** | one read per database at a time | done | `claim_refresh` | `TS::test_cipm53_a_second_fetch_of_the_same_range_is_refused` |
| **CIP-M5.4** | the age of the answer is shown, dated when not today, with a partial read's warning | partial — failure case not walked, walk item 2 | `age_text`, `draw_commitment_strip` | `TS::test_cipm54_the_age_of_the_answer_is_shown`, `TC::test_cipm54_an_answer_from_another_day_shows_its_date` |
| **CIP-M5.5** | a stale date is read once, behind the D13 gate | done | `maybe_auto_refresh`, `_auto_refresh_due` | `TS::test_cipm55_a_stale_day_refreshes_once`, `TS::test_cipm55_no_credentials_means_no_auto_refresh`, `TS::test_cipm55_a_failed_auto_refresh_is_not_retried` |
| **CIP-M7.1** | docs | done | `USER_GUIDE.md`, `google-calendar-setup.md`, `CHANGELOG.md`, `NOTES.md`, `DOCUMENTATION_INDEX.md`, the spec's status, `BACKLOG.md` | no test (no guard reads prose) |

## Google Calendar into the Plan, editing (CIP batch 2, 2026-11-13)

Spec: `docs/spec_2026-11-08_calendar_into_the_plan.md` §7. Plan, with decisions E1 to E10: `docs/unused-docs/implementation_plan_2026-11-13_calendar_into_the_plan_editing.md`. `TE` is `tests/test_calendar_commitment_edits.py`, `TP` is `tests/test_plan_screen_commitment_edits.py`. Nothing here has written to live Google; the walk is in `docs/unused-docs/changes/2026-11-13-cip-editing.md`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **CIP-M4.1** | an uneditable meeting has no drag and no edit, and is refused before any call | done | `plan_commitment_edits.py::bind_commitment_drag`, `commitment_edit_entries`; `calendar_commitment_edits.py::check_request` | `TP::test_cipm41_an_uneditable_chip_has_no_drag_binding`, `TP::test_cipm41_the_menu_of_an_uneditable_meeting_offers_no_edit`, `TP::test_cipm41_a_drop_of_an_uneditable_meeting_makes_no_call` |
| **CIP-M4.2** | a move or new length writes start and end through `update_event`; refused onto a block, lunch or meeting (E5), and for all-day or over-midnight (E2) | done (fake client) | `edit_commitment`, `move_refusal`, `drop_commitment`, `plan.py::on_drag_release` | `TE::test_cipm42_a_move_writes_the_new_start_and_the_same_length`, `TE::test_cipm42_a_resize_writes_the_new_end`, `TE::test_cipm42_a_move_onto_a_block_is_refused_before_any_call`, `TE::test_cipm42_a_move_onto_another_meeting_is_refused`, `TE::test_cipm42_a_split_or_all_day_meeting_cannot_be_moved`, `TP::test_cipm42_a_drop_moves_the_meeting_on_the_grid`, `TP::test_cipm42_releasing_a_dragged_meeting_on_a_box_starts_the_move`, `TP::test_cipm42_a_click_on_a_meeting_off_the_half_hour_moves_nothing` |
| **CIP-M4.3** | a rename writes the summary only; an empty title is refused | done | `check_request`, `edit_commitment` | `TE::test_cipm43_retitle_changes_the_summary_only`, `TE::test_cipm43_an_empty_title_is_refused` |
| **CIP-M4.4** | a delete asks first, naming the event; Cancel calls nothing; a gone event counts as deleted | done (fake client) | `confirm_commitment_change`, `delete_commitment` | `TP::test_cipm44_delete_asks_first_and_names_the_event`, `TP::test_cipm44_cancel_makes_no_call`, `TE::test_cipm44_a_gone_event_counts_as_deleted`, `TE::test_cipm44_delete_removes_the_event_and_the_row`, `TE::test_cipm44_an_event_over_several_days_is_not_changed_from_one_day`, `TP::test_cipm44_a_meeting_over_midnight_offers_no_change` |
| **CIP-M4.5** | the cache is never ahead of Google: a failed write changes nothing, a changed event is not overwritten or deleted (E6), the cache takes Google's reply (E9) | done | `write_commitment_edit`, `verify_unchanged`, `update_event(check=)` | `TE::test_cipm45_a_failed_write_leaves_the_cache_and_grid_as_they_were`, `TE::test_cipm45_a_changed_event_is_not_overwritten`, `TE::test_cipm45_a_changed_event_is_not_deleted`, `TE::test_cipm45_the_cache_takes_googles_reply_not_the_request`, `TE::test_cipm45_a_database_that_will_not_open_after_the_write_says_google_changed`, `TP::test_cipm45_a_failed_write_is_logged`, `TP::test_cipm45_the_result_is_handed_over_after_the_claim_and_the_log` |
| **CIP-M4.6** | one occurrence only, said first; attendees, conferencing, reminders, recurrence, description carried through | done (fake service); live walk item 3 | `confirm_commitment_change`, `google_calendar.py::update_event` | `TP::test_cipm46_a_recurring_occurrence_is_confirmed_as_this_one_only`, `TE::test_cipm46_attendees_conference_reminders_recurrence_description_survive`, `TE::test_cipm46_a_check_that_refuses_stops_the_real_update` |
| **CIP-M4.7** | one calendar write or read per database, outside the screen (E8) | done | `change_commitment`, `claim_refresh` | `TP::test_cipm47_a_write_is_refused_while_a_refresh_runs`, `TP::test_cipm47_refresh_is_refused_while_a_write_runs`, `TP::test_cipm47_the_claim_outlives_the_screen` |
| **CIP-M4.8** | no libraries, credentials or token, or a lapsed sign-in: refused or reported, UI re-enabled | done | `change_commitment`, `_finish_commitment_write` | `TP::test_cipm48_each_missing_prerequisite_refuses_and_reenables`, `TP::test_cipm48_a_lapsed_sign_in_is_reported_and_reenables` |
| **CIP-E1** | guests asked by number; the answer is Google's `sendUpdates`; the export still sends `none` | done (fake client); live walk item 2 | `confirm_commitment_change`, `calendar_commitments.py::guest_count`, `update_event` / `delete_event(send_updates=)` | `TP::test_cipe1_guests_are_asked_and_the_answer_reaches_send_updates`, `TP::test_cipe1_cancel_on_the_guest_question_makes_no_call`, `TE::test_cipe1_the_export_still_sends_none`, `TE::test_cipe1_guests_are_counted_without_self_or_rooms` |
| **CIP-M1.6** | `apply_commitment_edit` replaces one event on one date, keeps its id | done | `db_manager_commitments.py::apply_commitment_edit` | `TE::test_cipm16_apply_commitment_edit_replaces_only_that_event_on_that_date` |
| **CIP-M0.3b** | deleting a meeting leaves its action item | done | `delete_commitment` | `TE::test_cipm03b_deleting_a_commitment_leaves_its_action_item` |
| **CIP-M7.1** | docs | done | `USER_GUIDE.md`, `google-calendar-setup.md`, `CHANGELOG.md`, `NOTES.md`, `DOCUMENTATION_INDEX.md`, the spec, `BACKLOG.md` | no test (no guard reads prose) |

## Google Calendar into the Plan, week view (CIP batch 3, 2026-11-13)

Spec: `docs/spec_2026-11-08_calendar_into_the_plan.md` §8. Plan, with decisions W1 to W8: `docs/unused-docs/implementation_plan_2026-11-13_calendar_into_the_plan_week.md`. `TW` is `tests/test_plan_week.py`, `TV` is `tests/test_plan_screen_week.py`. Not walked on screen: `docs/unused-docs/changes/2026-11-13-cip-week.md`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **CIP-M6.1** | seven days from the selected date; meetings and free time per day; one read over the range under the shared claim; unread and closed days have no free count; a click opens the day | done | `plan_week.py`, `screens/plan_week_view.py`, `plan_commitments.py::refresh_range`, `maybe_auto_refresh` | `TV::test_cipm61_the_week_is_seven_days_from_the_selected_date`, `TW::test_cipm61_free_excludes_meetings_lunch_and_blocks`, `TW::test_cipm61_a_box_with_a_meeting_and_a_block_counts_once`, `TV::test_cipm61_refresh_fetches_the_range_once`, `TV::test_cipm61_week_refresh_is_refused_while_an_edit_runs`, `TW::test_cipm61_an_unread_day_has_no_free_count`, `TV::test_cipm61_an_unread_day_says_so`, `TW::test_cipm61_a_non_block_day_has_no_free_count`, `TV::test_cipm61_a_non_block_day_says_no_blocks`, `TV::test_cipm61_a_click_on_a_day_opens_it`, `TV::test_cipm61_the_toggle_returns_to_the_same_day`, `TV::test_cipm61_the_arrows_move_by_a_week`, `TV::test_cipm61_opening_the_week_makes_no_call`, `TV::test_cipm61_a_stale_week_is_read_once`, `TV::test_cipm61_a_day_read_does_not_stand_for_the_week`, `TV::test_cipm61_leaving_the_week_cancels_its_automatic_read` |
| **CIP-M6.2** | a week column and the day grid agree box for box | done | `plan_week.py::read_week` | `TV::test_cipm62_the_week_column_matches_the_day_grid` |
| **CIP-M6.3** | the week's columns share the pane's width and its boxes follow its height, above 40 px wide and a title line plus the drag outline high; leaving restores the day | done | `screens/plan_week_view.py::fit_week_boxes`, `week_box_height`, `week_box_floor`, `week_box_min_height`, `week_title_font`, `week_scaling`, `_draw_week_grid` | `TV::test_cipm63_columns_follow_the_pane_width`, `TV::test_cipm63_boxes_follow_the_pane_height_to_a_floor`, `TV::test_cipm63_an_unchanged_size_sets_nothing`, `TV::test_cipm63_no_column_is_narrower_than_its_text`, `TV::test_cipm63_a_longer_total_widens_the_columns`, `TV::test_cipm63_the_pane_floor_holds_the_week`, `TV::test_cipm63_the_divider_gives_way_to_the_week_and_comes_back`, `TV::test_cipm63_a_narrower_week_gives_width_back`, `TV::test_cipm63_leaving_the_week_restores_the_columns`, `TV::test_cipm63_the_floor_is_the_title_line_and_the_outline`, `TV::test_cipm63_at_the_floor_a_title_clears_the_drag_outline`, `TV::test_cipm63_the_floor_is_in_scaled_units`, `TV::test_cipm63_at_150_percent_the_title_scales_and_fits` |
| **CIP-M6.4** | an item's box is its Category colour; padding, lunch and an uncoloured item keep the planned colour | done | `plan_week.py::box_item_id`, `screens/plan_week_view.py::_week_fill_resolver` | `TW::test_cipm64_a_box_names_its_earliest_item`, `TW::test_cipm64_padding_first_colours_nothing`, `TV::test_cipm64_an_item_box_has_its_category_colour`, `TV::test_cipm64_uncoloured_and_padding_keep_the_planned_token` |
| **CIP-M6.6** | the box a block starts in shows its item's current title, cut to the box, contrast-coloured, "+N" for others | done | `plan_week.py::box_start`, `screens/plan_week_view.py::fit_text`, `fit_title`, `_draw_week_title` | `TW::test_cipm66_the_title_goes_on_the_box_the_block_starts_in`, `TW::test_cipm66_others_starting_in_the_box_are_counted`, `TW::test_cipm66_padding_first_has_no_title`, `TV::test_cipm66_fit_text_cuts_to_the_width_with_an_ellipsis`, `TV::test_cipm66_an_item_box_shows_its_title_cut_to_the_box`, `TV::test_cipm66_a_wider_box_shows_more_of_the_title`, `TV::test_cipm66_the_title_colour_is_derived_from_the_fill`, `TV::test_cipm66_the_title_is_the_items_current_title`, `TV::test_cipm66_more_than_one_block_says_how_many`, `TV::test_cipm66_the_count_survives_the_cut`, `TV::test_cipm66_a_long_title_on_screen_keeps_its_count` |
| **CIP-M6.5** | an Action Item dropped on a week box is blocked on that date through that date's checks | done | `screens/plan_week_view.py::drop_on_week`, `_placement_for`; `screens/plan.py::block_item`, `_drop_refusal`, `_require_block_day` | `TV::test_cipm65_a_drop_writes_on_the_boxs_date`, `TV::test_cipm65_the_refusal_reads_the_boxs_date`, `TV::test_cipm65_a_meeting_box_refuses`, `TV::test_cipm65_the_week_stays_and_names_the_date`, `TV::test_cipm65_an_unread_date_is_said`, `TV::test_cipm65_a_drop_on_no_box_writes_nothing`, `TV::test_cipm65_the_question_is_about_the_boxs_date`, `TV::test_cipm65_the_box_under_the_pointer_is_outlined` |
| **CIP-M6.7** | a Time Block dragged in the week moves to the dropped box's date through that date's checks; lunch stays; a move to another date forgets its Google event | done | `db_manager.py::move_block_to_date`; `plan_week.py::box_first_block`; `screens/plan_week_view.py::drop_block_on_week`, `move_block_to_day`, `_block_move_refusal`, `_item_on_date_refusal`, `_export_refusal`, `_bind_week_block_drag`; `screens/plan.py::export_in_flight`, `on_drag_release` | `test_time_block_crud.py::test_cipm67_a_block_moves_to_another_date`, `test_time_block_crud.py::test_cipm67_lunch_does_not_move_to_another_date`, `test_time_block_crud.py::test_cipm67_a_move_that_does_not_fit_writes_nothing`, `test_time_block_crud.py::test_cipm67_the_fit_is_checked_on_the_target_date`, `test_time_block_crud.py::test_cipm67_a_move_to_another_date_forgets_its_event`, `TW::test_cipm67_a_box_gives_up_its_earliest_block`, `TW::test_cipm67_padding_is_picked_up_and_lunch_is_not`, `TV::test_cipm67_a_press_picks_up_the_boxs_first_block`, `TV::test_cipm67_a_bound_press_starts_a_block_drag`, `TV::test_cipm67_lunch_and_meeting_boxes_pick_nothing_up`, `TV::test_cipm67_a_drop_moves_the_block_to_that_date`, `TV::test_cipm67_the_target_dates_rules_refuse`, `TV::test_cipm67_the_write_rechecks_the_item_on_that_date`, `TV::test_cipm67_a_non_work_date_asks_first`, `TV::test_cipm67_a_move_within_the_date_asks_nothing`, `TV::test_cipm67_the_status_names_the_old_date_when_an_event_is_forgotten`, `TV::test_cipm67_a_drop_on_no_box_writes_nothing`, `TV::test_cipm67_a_click_on_a_box_is_not_a_move`, `TV::test_cipm67_a_day_with_unplaced_blocks_refuses_a_block`, `TV::test_cipm67_a_move_waits_for_an_export_of_either_date`, `TV::test_cipm67_a_deleted_block_is_reported_not_raised` |
| **CIP-M6.8** | in the week only the date heading opens the day | done | `screens/plan_week_view.py::_draw_week_grid` | `TV::test_cipm68_only_the_date_heading_opens_the_day` |
| **CIP-M7.1** | docs | done | `USER_GUIDE.md`, `google-calendar-setup.md`, `CHANGELOG.md`, `NOTES.md`, `DOCUMENTATION_INDEX.md`, the spec, `BACKLOG.md` | no test (no guard reads prose) |

## Modeless notices, phase 1 (MOD, 2026-11-16)

Plan: `docs/unused-docs/implementation_plan_2026-11-16_modeless_notices.md`.
Record: `docs/unused-docs/changes/2026-11-16-modeless-notices-phase1.md`.
`TMN` = `tests/test_modeless_notices.py`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **MOD-M1** | one notice contract — `set_status(text, kind)` in a shared module; `plan.py` and `drag_schedule.py` adopt it, the other screens gain it | done | `screens/status_notice.py::StatusNoticeMixin`, `create_status_line`, `report_on`, `notify_owner`, `inline_list` | `TMN::test_modm1_every_reporting_screen_sets_text_and_semantic_colour`, `TMN::test_modm1_the_two_existing_screens_keep_their_signature`, `TMN::test_modm1_the_scheduler_still_reports_on_its_own_line`, `TMN::test_modm1_a_screen_with_no_notice_line_says_so`, `TMN::test_modm2_report_on_finds_the_nearest_line`, `TMN::test_modm2_report_on_says_when_nothing_took_it`, `TMN::test_modm2_a_dialog_that_closes_reports_on_its_opener`, `TMN::test_modm2_the_walk_skips_an_ancestor_whose_line_has_gone`, `TMN::test_modm1_every_class_that_reports_has_a_line_to_report_on`, `TMN::test_modm1_every_opener_of_a_reporting_dialog_has_a_line`, `TMN::test_modm1_a_shared_notice_line_has_exactly_one_writer`, `TMN::test_modm1_a_muted_write_takes_the_previous_colour_back_off`, `TMN::test_modm2_report_on_does_not_claim_a_write_that_did_not_land` |
| **MOD-M2** | every telling site moves to the notice line; exactly two allowlisted in `app.py` | done | 25 modules under `screens/`; allowlist `app.py::main` (`showwarning`, no window yet) and `app.py::show_settings` (`showerror`, the screen that would carry the notice is the one that failed to build) | `TMN::test_modm2_no_screen_tells_the_user_through_the_platform` (exact AST set, keyed by enclosing function, never a floor), `TMN::test_modm2_an_inline_list_is_capped`, `TMN::test_modm2_an_orphan_notice_is_logged`, `TMN::test_modm2_the_allowlist_describes_calls_that_exist`, `TMN::test_modm2_a_dialog_does_not_close_inside_the_try_that_reports_for_it` |
| **MOD-M3** | `error`/`warning` persist; `info`/`success` clear after `notice_dismiss_ms`; an unknown kind persists | done | `status_notice.py::TRANSIENT_KINDS`, `set_status` (incl. `persist=`), `dismiss_delay_ms`, `_schedule_dismiss`, `_cancel_pending_dismiss`, `destroy`; `app_settings.py::notice_dismiss_ms`; the three persisting sites in `plan.py` and `plan_week_view.py` | `TMN::test_modm3_an_error_survives_a_refresh`, `TMN::test_modm3_an_info_notice_clears_itself`, `TMN::test_modm3_a_later_notice_cancels_the_earlier_dismissal`, `TMN::test_modm3_an_unknown_kind_persists`, `TMN::test_modm3_the_dismiss_delay_is_configurable`, `TMN::test_modm3_an_unusable_delay_falls_back_to_the_default`, `tests/test_weekly_tactic_surfaces.py::test_wt_m6b5_a_cascade_notice_never_takes_itself_down`, `TMN::test_modm3_a_notice_carrying_required_action_can_be_made_to_persist`, `TMN::test_modm3_destroy_cancels_a_pending_dismissal` |
| **MOD-M4** | a notice drawn from an idle callback is logged, never raised | done | `status_notice.py::set_status` (try/except round `label.configure`, `logger.exception`) | `TMN::test_modm4_a_notice_from_an_idle_callback_does_not_raise`, `TMN::test_modm4_a_notice_onto_a_destroyed_label_is_logged_not_raised` |
| **MOD-M5** | no question takes the gesture with it | not done | — | phase 2, not started |
| **MOD-M6** | `grab_set` only on a true modal | not done | — | phase 2, not started |
| **MOD-M7** | the on-screen walk | not done | not code-testable; the program is never launched from a session here | fourteen-step checklist in `docs/unused-docs/changes/2026-11-16-modeless-notices-phase1.md`, for the user to run; step 11 is the one finding no test can settle (BACKLOG MOD-A3) |
| **MOD-R1** | the nine findings of the pre-push review, fixed with one guard each | done | `week_actions.py`, `manage_contacts.py`, `week_collision_notice.py`, `plan.py`, `plan_week_view.py`, `status_notice.py`, the four shared-label screens, the six destroy-in-try sites | the 13 guards named against MOD-M1 to M3 above, each mutation-checked red; the round is recorded in `docs/unused-docs/changes/2026-11-16-modeless-notices-phase1.md` |
| **MOD-R2** | the fix commits re-swept on their own; three more findings fixed, three filed | done | `calendar_dialog.py`, `item_editor_note_dialogs.py` (two sites), `tests/test_modeless_notices.py` | `test_modm2_a_dialog_does_not_close_inside_the_try_that_reports_for_it` and `test_modm1_a_shared_notice_line_has_exactly_one_writer` restated over all of `src/` with no file list, both mutation-checked red; `test_modm3_destroy_cancels_a_pending_dismissal` gains `assert not made.winfo_exists()`, mutation-checked red against a `destroy` that omits `super()`. Left unfixed with the reason written at the time: `BACKLOG.md` MOD-A4, MOD-A5, MOD-A6 |
| **MOD-A2** | the mapped-window guard asks for the pair, not the token | done | `tests/display_capabilities.py`, `tests/test_tk_offscreen.py` | `test_every_test_that_needs_a_mapped_window_asks_for_one` rewritten as a per-test AST check over `needs_a_mapped_window`, and `test_the_mapped_window_detector_asks_for_the_pair_not_the_token` added over a synthetic module as an exact set. Three mutations red: the fixture dropped from a test that needs it, the detector back to the token alone, and helper resolution removed. No test gained or lost the fixture, so the count stays 29. Cold pass on the fix: four findings, one demonstrated silent pass (the walk seeded by name, not by node), all four fixed, five further mutations red, and the other two readers of the fixture request brought along -- the count in `tests/test_ci_contract.py` and the read-back detector in `tests/test_display_capabilities.py` -- so all three ask it the same way. A second cold pass on those fixes found three more, every one of them a silent pass, and they are fixed too: a callee collision discarded the hazardous body, a module-level `pytestmark` was unread, and the third reader had been missed. Left unfixed with the reason written at the time: `BACKLOG.md` MOD-A7. Recorded in `docs/unused-docs/changes/2026-11-16-mod-a2-mapped-window-guard.md` |
| **MOD-D1** | docs | done | `USER_GUIDE.md` (the status line, under Core concepts), `CHANGELOG.md`, `DOCUMENTATION_INDEX.md`, this file, `BACKLOG.md`, `docs/ui_color_inventory.md` (regenerated) | no test (no guard reads prose) |

## Editor text panels: resizable, and poppable out (TBR/TPO, 2026-12-03)

Spec: `docs/spec_2026-12-03_editor_text_panels.md`.
`TTP` = `tests/test_item_editor_text_panels.py`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **TBR-M1** | a drag handle between the two boxes, vertical-resize cursor, drag moves the split in the direction dragged | done | `screens/item_editor_text_panels.py::create_text_split_handle`, `_start_text_drag`, `_do_text_drag`, `_end_text_drag`; `screens/item_editor.py::create_form` | `TTP::test_tbrm1_a_drag_handle_sits_between_the_two_text_boxes`, `TTP::test_tbrm1_dragging_the_handle_moves_the_ratio_in_the_direction_dragged`, `TTP::test_tbrm1_a_motion_event_with_no_press_before_it_changes_nothing`, `tests/test_ui_presence.py::test_item_editor_ui_elements_presence` |
| **TBR-M2** | the split is row weights, so a taller window still grows both boxes | done | `screens/text_split.py::weights_for_ratio`, `item_editor_text_panels.py::apply_text_split` | `TTP::test_tbrm2_the_split_is_applied_as_row_weights_that_sum_to_one_hundred`, `TTP::test_tbrm2_both_text_rows_keep_a_non_zero_weight`, `TTP::test_tbrm2_each_text_row_carries_the_minimum_height` |
| **TBR-M3** | neither box below `MIN_TEXT_HEIGHT`; the clamp is pure | done | `screens/text_split.py::ratio_after_drag`, `MIN_TEXT_HEIGHT = 60` | `TTP::test_tbrm3_neither_box_can_be_dragged_below_the_minimum`, `TTP::test_tbrm3_a_zero_or_negative_total_height_returns_the_ratio_unchanged`, `TTP::test_tbrm3_a_drag_inside_the_range_moves_by_exactly_the_pixels_dragged`, `TTP::test_tbrm3_weights_for_ratio_rounds_to_the_nearer_hundredth` |
| **TBR-M4** | the ratio persists; an impossible stored value falls back | done | `app_settings.py::item_editor_text_split_ratio`, `text_split.py::clamp_text_ratio`, `item_editor_text_panels.py::persist_text_split`, `init_text_panels` | `TTP::test_tbrm4_the_ratio_is_saved_on_release_and_read_back_when_the_editor_opens`, `TTP::test_tbrm4_a_stored_ratio_outside_the_open_unit_interval_falls_back_to_the_default`, `TTP::test_tbrm4_a_valid_stored_ratio_is_not_quietly_replaced` |
| **TPO-M1** | a Pop Out button on each field's label row | done | `item_editor_text_panels.py::create_text_field_header`, `TEXT_FIELDS` | `TTP::test_tpom1_each_text_field_has_a_pop_out_button`, `tests/test_ui_presence.py::test_item_editor_ui_elements_presence` |
| **TPO-M2** | a resizable window holding that field, named after it | done | `screens/text_popout.py::TextPopoutWindow` | `TTP::test_tpom2_the_pop_out_opens_with_the_fields_current_text_and_names_the_field`, `TTP::test_tpom2_an_untitled_new_item_is_named_rather_than_left_blank` |
| **TPO-M3** | the pop-out writes nothing to the database; the inline box stays the source of truth | done | `text_popout.py` (no db manager at all), `item_editor_text_panels.py::_write_inline_text`, `sync_text_popouts`; called from `item_editor_form.py::build_item_from_form`, `item_editor.py::create_sub_item`, `item_editor.py::_current_timer_field_values`, `item_editor_notes.py::_build_note_seed_content` | `TTP::test_tpom3_editing_in_the_pop_out_reaches_the_inline_textbox`, `TTP::test_tpom3_the_pop_out_writes_nothing_to_the_database`, `TTP::test_tpom3_the_saved_item_carries_text_typed_only_in_the_pop_out`, `TTP::test_tpom3_create_sub_item_sees_pop_out_text`, `TTP::test_tpom3_sync_drops_a_pop_out_that_has_been_destroyed`, `TTP::test_tpom3_the_note_seed_reads_an_open_pop_out` |
| **TPO-M4** | one editable copy: the inline box is read-only while popped out; a second click reuses the window | done | `item_editor_text_panels.py::open_text_popout`, `_set_inline_state`, `_popout_alive` | `TTP::test_tpom4_the_inline_box_is_read_only_while_its_pop_out_is_open_and_editable_after`, `TTP::test_tpom4_the_other_fields_box_stays_editable`, `TTP::test_tpom4_a_second_click_reuses_the_open_window`, `TTP::test_tpom4_a_field_whose_window_was_destroyed_can_be_popped_out_again` |
| **TPO-M5** | *every* path that tears the editor down syncs and closes a pop-out; a timer reload refreshes one | done | `item_editor_text_panels.py::close_text_popouts`, `refresh_text_popout`; `item_editor.py::ItemEditorDialog.destroy` (the one choke point every route ends in), `_reload_editable_notes` | `TTP::test_tpom5_closing_the_editor_syncs_and_destroys_an_open_pop_out`, `TTP::test_tpom5_every_path_that_tears_the_editor_down_closes_its_pop_outs`, `TTP::test_tpom5_a_timer_reload_refreshes_an_open_pop_out`, `TTP::test_tpom5_a_reload_does_not_leave_a_popped_out_box_editable`, `TTP::test_tpom5_the_cancel_button_closes_the_pop_outs_with_the_editor`, `TTP::test_tpom5_set_parent_reopening_the_editor_closes_its_pop_outs`, `TTP::test_tpom5_destroying_the_window_behind_the_editor_closes_its_pop_outs`, `tests/test_editor_teardown_routes.py` (3 rules) |
| **TPO-M6** | the pop-out's size persists; it opens centred on the editor | done | `app_settings.py::item_editor_popout_width`/`_height`, `text_popout.py::size_from_geometry`, `_apply_initial_geometry`, `_persist_size`, `close` | `TTP::test_tpom6_the_pop_out_size_is_saved_on_close_and_used_on_the_next_open`, `TTP::test_tpom6_a_size_below_the_minimum_is_not_written_back`, `TTP::test_tpom6_closing_twice_reports_once`, `TTP::test_tpom6_the_window_stands_alone_without_settings` |
| **TBR/TPO-D1** | docs | done | `docs/USER_GUIDE.md` (the two Edit Action Item entries plus the divider and Pop Out entries), this file, `docs/DOCUMENTATION_INDEX.md` | no test (no guard reads prose) |

Two things no test here settles, both in the spec's §7 checklist: how the drag
feels, and that a real keystroke in the pop-out fires the mirror. Tk will not
deliver a keyboard event to a withdrawn window, and every window in this suite
is withdrawn, so the mirror is tested by calling the handler and asserting that
both sequences are bound to it.

The pre-push gate (`learning-qa-sweep`, Hermes, cold) rejected the first state
of this batch over TPO-M5: `view_parent_item` and
`apply_weekly_tactic_selection` destroy the editor without going through
`on_dialog_close`, and Tk's cascade takes a child window without running its
close handler. Both fixed here, with the test above covering all three
tear-down paths. It ran three rounds in all -- round 2 rejected for a stale
test double against the round-1 fix, round 3 approved -- and the report is
`docs/unused-docs/changes/2026-12-03-editor-text-panels-qa-gate.md`.

Because round 1 produced a high-severity finding, AGENTS.md requires a further
cold pass in a **different failure family**; that was `/code-review` over the
same range, and it is where the last two defects came from. Both were the shape
the three failure-pattern rounds had been chasing, and both were invisible to
how those rounds checked it:

- **Cancel was a fourth tear-down path.** `btn_cancel` held
  `command=self.destroy` -- the bound method, no parentheses -- so a grep for
  `self.destroy()` reported three sites and missed it, three times. Fixed at
  the time with a `cancel_dialog` method; since replaced by the choke point
  below, which is why the guard now reads the callable off the button and
  invokes it rather than comparing it to a method name.
- **The note seed was a fourth read site.** `_build_note_seed_content` read the
  inline box without syncing, so on an existing item a note was seeded from the
  pre-pop-out string -- masked on a new item, where `build_item_from_form`
  syncs on the way through.

Round 4 approved both and was asked to resolve callables for a fifth site; it
found none, because it was looking for a dialog destroying itself. The fifth
and sixth were `SetParentDialog.select_parent` and `.clear_parent`, which do
`self.parent_dialog.destroy()` -- the editor torn down by another object, from
another module, where neither `self.destroy()` nor `command=self.` can see it.
One `_reopen_parent_editor` helper now holds the close, the destroy and the
reopen that those two methods each held a copy of.

20 mutations were run against these tests, every one red: the sync call in the
form builder, the state lift and the disable-on-open, the weight floor, the
drag clamp, the ratio persistence, the reload refresh, the editor-close sync,
`apply_text_split` in `create_form`, `init_text_panels`, the close-twice guard,
the two tear-down paths the gate found, the three from the cold pass (the
Cancel close, the Cancel wiring, the note-seed sync), and the Set Parent
reopen.

The question that would have found all six at once -- who can destroy an
editor, and do they close its pop-outs first -- became
`tests/test_editor_teardown_routes.py`, closing `BACKLOG.md` TXP-A6
(`docs/unused-docs/backlog_archive_2026-12-03.md`). Its first form was four
AST rules each asserting the exact set of call sites it found, and nine
mutations went red against it -- one of them a hole the guard had when
written: watching `self.parent_dialog.destroy()`, it could not see the fix it
was protecting, because that fix works through a local alias.

That was the argument for making the rule unnecessary. `ItemEditorDialog`
now overrides `destroy` to close the pop-outs before delegating to `super()`,
and the six explicit calls are gone. Tk has one way to take a widget down from
Python and `tkinter.BaseWidget.destroy` calls each child's Python `destroy` in
turn, so every route ends there -- including the window behind the editor
closing, which no explicit call ever covered. The guard is three rules now:
the method exists and calls the close, the close cannot be reordered after the
delegation, and nothing under `src/getmoredone/` reaches past it to Tcl's own
`destroy`. Four structural mutations and all six routes are red against the
pair.

One behaviour moved with it: `on_dialog_close` fires `on_close_callback`
before the pop-outs close rather than after. That method saves nothing and only
refreshes the list behind the editor, so the order does not matter; it is
recorded because it changed.

## The editor opens the Edit Start Date modal, and the ladder reaches 90 (ESD, 2026-12-05)

Spec: `docs/spec_2026-12-05_editor_start_date_modal.md`.
`IDO` = `tests/test_inline_date_offsets.py`; `ESD` = `tests/test_editor_start_date_modal.py`; `IPD` = `tests/test_inline_priority_dismissal.py`.

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **ESD-M1.1** | the ladder is `[1,2,3,4,5,6,7,10,14,21,30,60,90]` | done | `screens/inline_editors.py::TODAY_OFFSET_BUTTONS` | `IDO::test_esdm11_the_ladder_is_the_thirteen_requested_offsets` |
| **ESD-M1.2** | a button per rung, each setting a weekend-aware today + N | done | `inline_editors.py::InlineDateDialog.set_today` (unchanged; via `increment_date`) | `IDO::test_esdm12_every_rung_sets_a_weekend_aware_date`, `IDO::test_esdm12_the_ladder_ignores_whatever_is_in_the_field` |
| **ESD-M1.3** | the offsets row fits inside the dialog | done | `inline_editors.py::DATE_DIALOG_WIDTH_PX = 640` | `IDO::test_esdm13_the_ladder_fits_inside_the_dialog` |
| **ESD-M2.1** | the Start row gains the button and loses nothing | done | `screens/item_editor.py::_setup_dates_tab` (`btn_start_date_modal`) | `ESD::test_esdm21_the_start_row_gains_a_button_and_loses_none`, `ESD::test_esdm21_the_due_row_is_left_alone`, `tests/test_ui_presence.py::test_item_editor_ui_elements_presence` |
| **ESD-M2.2** | it opens the modal titled `Edit Start Date`, seeded from the field | done | `item_editor.py::open_start_date_dialog` | `ESD::test_esdm22_the_button_opens_the_named_modal_seeded_from_the_field`, `ESD::test_esdm22_an_empty_field_seeds_the_modal_with_nothing` |
| **ESD-M2.3** | a saved date reaches the field and not the database | done | `item_editor.py::open_start_date_dialog` (no db call on that path) | `ESD::test_esdm23_a_saved_date_reaches_the_field_and_not_the_database` |
| **ESD-M2.4** | Cancel changes nothing | done | same method, the `"__cancel__"` guard | `ESD::test_esdm24_cancel_changes_nothing` |
| **ESD-M2.5** | Clear empties the field | done | same method, the `None` branch | `ESD::test_esdm25_clear_empties_the_field` |
| **ESD-M2.6** | the due-date rule runs after | done | same method, `validate_and_adjust_due_date()` | `ESD::test_esdm26_the_due_date_rule_runs_after_the_modal`, `ESD::test_esdm26_a_blank_due_takes_the_new_start`, `ESD::test_esdm26_a_later_due_is_left_where_it_is` |
| **ESD-M3.1** | USER_GUIDE states the button and the offsets | done | `docs/USER_GUIDE.md` (the Dates entry; the quick-date-edit entry) | `tools/agents/check_docs_sync.py` PASS; no test (no guard reads prose) |
| **ESD-M3.2** | CHANGELOG `[Unreleased]` carries both halves | done | `CHANGELOG.md` | no test |
| **ESD-F1.1** | an unanswered dialog reports `"__cancel__"`, not `None` | done | `inline_editors.py::InlineDateDialog.__init__` | `IDO::test_esdf1_dismissing_the_dialog_is_a_cancel_not_a_clear` |
| **ESD-F1.2** | the `WM_DELETE_WINDOW` handler is the dialog's own `cancel` | done | same, `self.protocol(...)` | `IDO::test_esdf1_the_window_close_button_runs_cancel` |
| **ESD-F1.3** | real Clear still reports `None`; Save still reports the date | done | `inline_editors.py::save` (unchanged) | `IDO::test_esdf1_clear_then_save_still_clears`, `IDO::test_esdf1_saving_a_date_still_reports_it` |
| **ESD-A1.1** | an unanswered priority dialog reports `"__cancel__"`, not `None` | done | `inline_editors.py::InlinePriorityDialog.__init__` | `IPD::test_esda1_an_unanswered_dialog_reports_the_sentinel` |
| **ESD-A1.2** | its `WM_DELETE_WINDOW` handler is the dialog's own `cancel` | done | same, `self.protocol(...)` | `IPD::test_esda1_the_window_close_button_runs_cancel` |
| **ESD-A1.3** | the close path end to end, `cancel` unpatched | done | `inline_editors.py::InlinePriorityDialog.cancel` | `IPD::test_esda1_the_close_button_leaves_the_sentinel_behind_it` |
| **ESD-A1.4** | Save still reports the four factors as a mapping | done | `InlinePriorityDialog.save` (unchanged) | `IPD::test_esda1_saving_still_reports_the_four_factors` |
| **ESD-A1.5** | a dismissal leaves the row alone instead of raising | done | `today.py::edit_priority_inline` (unchanged guard) + the new default | `IPD::test_esda1_a_dismissed_dialog_leaves_the_row_alone` |
| **ESD-H1** | the modal reads right on screen from the editor | **not done** | — | no automated test is possible: every window in this suite is withdrawn, so the glyph's rendering, the centring over the editor and the crowding of thirteen rungs cannot be measured. The user's manual walk, in the spec's last section |

ESD-M1.3 is the one criterion that moved a number the plan had left open.
Thirteen rungs measure 568px, and a 600px window leaves 580. Twelve pixels is
not a margin when font metrics differ by platform and CI renders on Linux,
where the measurement could not be taken, so the dialog is 640. It removes no
control.

ESD-F1 was not in the approved plan. It is the cold sweep's high-severity
finding on this batch, fixed inside it rather than filed because the batch
added a fourth consumer of the tri-state `result` that the hole ran through.
ESD-A1 is the same hole in `InlinePriorityDialog`, where the consumers
subscript `result` and so a dismissal was a `TypeError` rather than a silent
clear. It was filed rather than fixed, being sideways of the batch, and then
fixed on the user's explicit go-ahead once the second cold pass confirmed it —
which is why its criteria sit in this table under a batch that did not plan
them. `ESD-A2` (the editor's Save does not move a Weekly Tactic's week range;
a list row's Start edit does) is still open in `BACKLOG.md`.

One assertion in this batch was found vacuous and replaced. ESD-F1.2 first
asserted that `protocol("WM_DELETE_WINDOW")` was truthy, which it is without
the fix — Tk's own handler measures as `<id>destroy`. The mutation that dropped
the registration stayed green, which is how it was caught; the test now patches
`cancel` on the class and asserts it runs.

## One way to move a Weekly Tactic's week (WAS, 2026-12-07)

Spec: `docs/spec_2026-12-07_week_action_date_sync.md`. Opened as `ESD-A2` in
`BACKLOG.md`, now retired to `docs/unused-docs/backlog_archive_2026-12-07.md`.
`WAS` = `tests/test_week_action_date_sync.py` (every row below).

| ID | Criterion | Status | Where | Proof |
|---|---|---|---|---|
| **WAS-M1.1** | after `update_action_item` moves a linked week item, `week_actions` holds its new start and end | done | `db_manager.py::_sync_week_action_range`, called from `_save_action_item` | `WAS::test_wasm11_the_editors_save_moves_the_week_action` |
| **WAS-M1.2** | the sibling week items on other Annual Plan Elements move with it | done | same method, the second `UPDATE` | `WAS::test_wasm12_the_siblings_move_too` |
| **WAS-M1.3** | an ordinary item, and a week item with no `week_action_id`, touch no `week_actions` row | done | same method, the guard on `item_type`/`week_action_id` | `WAS::test_wasm13_an_unlinked_item_syncs_nothing` |
| **WAS-M1.4** | saving a linked week item without changing its dates rewrites nothing | done | same method, the equal-dates early return | `WAS::test_wasm14_an_unchanged_week_is_left_alone` |
| **WAS-M2.1** | a move onto a week the Annual Plan Element already holds returns `False` and sets `last_week_collision` instead of raising | done | the sync runs inside `_save_action_item`'s existing `try`, so `_handle_week_collision` catches it | `WAS::test_wasm21_a_taken_week_is_refused_not_raised` |
| **WAS-M2.2** | after that refusal the `week_actions` row and every item's dates are unchanged | done | `db_manager.py::_handle_week_collision` re-runs the sync after restoring the original dates | `WAS::test_wasm22_a_refused_move_writes_nothing` |
| **WAS-M2.3** | a sibling's own collision refuses the whole save, leaving nothing half-written | done | one `UPDATE` for all siblings; the handler's re-sync puts the week action back | `WAS::test_wasm23_a_sibling_collision_rolls_the_save_back` |
| **WAS-M2.4** | `reschedule_item`'s documented contract now holds for a linked item too | done | the week branch is deleted; a week item takes the ordinary path | `WAS::test_wasm24_the_linked_item_honours_the_documented_contract` |
| **WAS-M2.5** | a save that fails part way leaves the `week_actions` row where it was, on the `refile=False` path too | done | `db_manager.py::update_action_item` wraps both branches in one `transaction()` | `WAS::test_wasm25_a_save_that_fails_part_way_leaves_the_week_action_alone` |
| **WAS-M2.6** | a save that changed no date does not revert a deliberate Week Action editor edit — the *move* propagates, not the disagreement | done | `_sync_week_action_range` takes `previous_dates` and returns unless this save moved the item | `WAS::test_wasf4_a_title_only_save_does_not_revert_a_week_action_edit` |
| **WAS-M2.7** | clearing a week item's dates touches no `week_actions` row and is not reported as an occupied week | done | `_sync_week_action_range`, the empty-dates guard | `WAS::test_wasf5_clearing_the_dates_is_not_reported_as_an_occupied_week` |
| **WAS-M2.8** | when the recovery re-sync fails too, the refusal is reported rather than raised | done | `_handle_week_collision`, the re-sync's own `except` | `WAS::test_wasf6_a_sibling_that_cannot_move_back_is_reported_not_raised` |
| **WAS-M2.9** | a clash in another plan element is not blamed on the user's own | done | `screens/week_collision_notice.py::describe_week_collision`, the `source` branch | `WAS::test_wasf5_the_notice_names_the_right_plan_element` |
| **WAS-M2.10** | an `IntegrityError` naming another constraint comes back out instead of becoming "that week is taken" | done | `db_manager.py::WEEK_UNIQUE_CONSTRAINT`, checked in `_handle_week_collision` | `WAS::test_wasf5_another_constraint_is_not_dressed_up_as_an_occupied_week` |
| **WAS-M2.11** | the attribution of a refusal comes from the refusal, not from the last one | done | `db_manager.py::SiblingWeekRefused`, replacing an instance flag | `WAS::test_wasf8_a_sibling_refusal_does_not_relabel_the_next_one` |
| **WAS-M2.12** | the Item Editor does not write "✓ Saved" over a refused week | done | `screens/item_editor.py::save_item`, the discarded return value captured | `WAS::test_wasf3_the_editor_does_not_write_saved_over_a_refused_week` |
| **WAS-M3.1** | a linked week item rescheduled to a Wednesday snaps to its week start | done | the deleted branch skipped `_normalize_week_item_dates`; the ordinary path does not | `WAS::test_wasm31_a_linked_week_item_snaps_like_any_other` |
| **WAS-M3.2** | `week_actions` receives the snapped dates, never the raw request | done | the sync runs after the item's own row is written, so it reads the snapped dates off `item` | `WAS::test_wasm32_the_week_action_takes_the_snapped_dates` |
| **WAS-M3.3** | `reschedule_history` records the snapped dates for a linked item | done | `db_manager.py::reschedule_item` re-reads the saved item before `_record_reschedule` | `WAS::test_wasm33_history_records_where_a_linked_item_landed` |
| **WAS-M3.4** | a `None` new start keeps the week action's current start rather than clearing it | done | `reschedule_item`, the defaulting carried across from the deleted branch | `WAS::test_wasm34_a_none_start_keeps_the_week_actions_own_start` |
| **WAS-M4.1** | `make_linked_week_item` makes a linked week item in one call | done | `tests/weekly_tactic_fixtures.py::make_week_action`, `::make_linked_week_item` | used by every row above |
| **WAS-M4.2** | no `UPDATE week_actions` setting dates exists outside the new helper — exact count, not a floor | done | `_sync_week_action_range` is the only writer | `WAS::test_wasm42_one_place_writes_a_week_actions_date_range` |
| **WAS-M4.3** | the "hook lives at one layer" assertions still pass unchanged | done | — | `tests/test_weekly_tactic_surfaces.py` (whole file, unchanged) |
| **WAS-M4.4** | the records | done | this section, `CHANGELOG.md`, the spec's Status section, `BACKLOG.md` → `docs/unused-docs/backlog_archive_2026-12-07.md` | `tools/agents/check_docs_sync.py`; no test (no guard reads prose) |
| **WAS-H1** | the VPS planning screens show the tactic in its new week after an editor Save | **not done, and not performable** | — | no automated test is possible: every window in this suite is withdrawn, so a redraw of the Vision Planning Hub and the Set Wk Tactic label cannot be measured. The manual walk cannot be done either — it starts by finding a Weekly Tactic that belongs to a week action, and no code in the app links the two (1022 action items in the user's database, 25 of them week items, 0 linked, 0 `week_actions` rows). See the spec's WAS-F4 section; the open question is `WAS-A4` |

WAS-M2.11 and WAS-M2.12 came from a **second** cold pass, in a different
failure family (test quality and the surface contract), required by
`AGENTS.md` because the first pass produced high-severity findings. It
returned eight, and two were defects of the first round of fixes rather than
of the plan:

- The fact "a sibling is what the index refused" was kept on the manager,
  which `app.py` builds once per session, and the sync is not entered at all
  when the item's own write is what failed — so there was no moment at which
  it was cleared. One sibling clash relabelled every later clash in the user's
  own plan element as somebody else's: the misdirection WAS-M2.9 exists to
  remove, inverted. It is now carried on a `SiblingWeekRefused` exception, so
  there is no instance state to go stale. WAS-M2.11.
- `ItemEditorDialog.save_item` discarded `update_action_item`'s return value,
  wrote "✓ Saved" and returned True, so Save & Close tore down the status line
  the refusal had just been written to and the user saw nothing (P6). The
  editor is the surface `ESD-A2` named, and this batch is what made a refusal
  reachable there for a linked Weekly Tactic, so it is in scope rather than a
  follow-up. WAS-M2.12.

That pass also found four test defects, all repaired: `WAS-M1.3`'s claim to
cover an unlinked week item is **unfalsifiable** and now says so (SQL `WHERE
id = NULL` matches no row, so the guard half cannot be reddened); the
`source == "sibling"` assertion in the WAS-F6 test was true by construction
from the stale flag, which the exception removes; the AST guard parsed only
`db_manager.py` while `DatabaseManager` is composed of two mixins in other
files, and now parses all three while naming the two holes it cannot close;
and the two class-level stand-ins for `_sync_week_action_range` are now
`patch.object(..., autospec=True)`, which binds them to the real signature —
one had already drifted during the build. That change surfaced a fifth
problem of its own: this test file imported `getmoredone.db_manager` while the
fixtures import `src.getmoredone.db_manager`, which are two module objects
with two different classes, so patching the imported one patched a class no
fixture instantiates. The file now uses one spelling throughout.

Three of that pass's findings are not this batch's code and are filed as
`WAS-A1` to `WAS-A3` in `BACKLOG.md`: a multi-item drag reports at most one
refused week, the notice label has no `wraplength`, and a moved sibling gets no
`reschedule_history` row.

WAS-M2.6 to WAS-M2.10 were not in the approved plan either. They are the cold
pass's findings on this batch, fixed inside it: four defects the first round of
work introduced, each reproduced against a temp database before it was
believed, and each now carrying a mutation that reddens the test that names it.
WAS-F4 is the worst of them — syncing whenever the `week_actions` row merely
differed from the item meant a save that changed only a title reverted the
user's own edit in the Week Action editor and reported it as a clean `True`.
The Week Action editor and the startup normaliser (`backfill_action_item_segments`,
which re-snaps every week item to the current `first_day_of_week` and leaves
`week_actions` alone) are both live producers of that disagreement, so it was
not hypothetical. WAS-F7 is the related test defect: `WAS-M1.3`'s original body
could not fail for the `item_type` half of the sync's guard, and that half is
load-bearing, because every item
`vps_manager_planning.auto_create_action_items_from_steps` creates is an
ordinary item carrying a `week_action_id`.

WAS-M2.5 was not in the approved plan. The plan's step 3 decided to wrap every
caller's save in one transaction, not only the re-filing branch; the mutation
check then found that reverting that left all thirteen tests green, so the
decision had nothing asserting it. The criterion was added rather than the
decision dropped — without the wrapper the sync's two `UPDATE`s sit in
SQLite's implicit transaction after a failure, uncommitted but not rolled
back, and the next commit from anywhere flushes them.

One mutation stayed green and no test was written for it: including the item's
own row in the sibling `UPDATE`. It writes the dates that row already holds, so
there is no behaviour to assert, and the comment in the code says so rather
than claiming the exclusion is load-bearing.

Why four defects lived in the deleted branch undetected: every existing week
item fixture leaves `week_action_id` unset, so every existing test took the
other path. `test_weekly_tactic_schema.py`'s two assertions on
`reschedule_item`'s refusal contract passed, and were true, only on the path
the tests happened to take.

## The Hierarchical tree is ordered by date (HSD, 2026-12-07)

Spec: `docs/spec_2026-12-07_hierarchy_sort_by_date.md`. Tests:
`tests/test_hierarchical_sort.py`, a new file — the screen had no test file of
its own, only ten files reaching it side-on while testing something else.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **HSD-M1** | `hierarchy_sort_key` is pure: dated items ascending, ties on `priority_score` descending then `created_at` ascending | done | `test_hsdm1_the_key_puts_earlier_dates_first`, `test_hsdm1b_the_tie_break_is_priority_then_creation` |
| **HSD-M2** | `due_date` is read when `start_date` is absent, and a blank or whitespace string counts as absent | done | `test_hsdm2_the_date_read_is_start_then_due` (4 cases) |
| **HSD-M3** | dateless items are drawn after every dated one | done | `test_hsdm3_dateless_items_sort_after_every_dated_one` |
| **HSD-M4** | the roots are drawn earliest first, an overdue root above a higher-scored future one | done | `test_hsdm4_hsdm5_the_tree_draws_roots_and_children_by_date` |
| **HSD-M5** | the children under a root take the same order | done | same test — one window renders both levels |
| **HSD-M6** | the flat search-results list takes the same order | done | `test_hsdm6_search_results_take_the_same_order` |
| **HSD-M7** | `get_root_items` and `get_children` are untouched, so their other six callers see no change | done | `test_hsdm7_the_shared_readers_keep_their_own_order` |
| **HSD-M8** | the header's Search, Status and + New Item survive; the child indent still reads | done | `test_hsdm8_the_header_controls_all_survive`, and `test_weekly_tactic_parent.py::test_wtpm35_tree_nests_week_filed_items` for the indent |
| **HSD-M9** | open work sorts above everything that is not open, on the `all` filter and among a parent's children | done | `test_hsdm9_open_work_leads_whatever_the_dates_say`, `test_hsdm9_a_completed_child_sits_below_its_open_siblings` |
| **HSD-M10** | a stored date that is not ISO sorts with the undated items, and is logged | done | `test_hsdm10_an_unusable_date_sorts_with_the_undated` (4 cases), `test_hsdm10_an_unusable_date_is_logged_not_swallowed` |
| **HSD-H1** | the manual walk: five steps on a real scroll of the user's own hundred roots | **not done** | none — what "reads as starting today" looks like on screen is not measurable in a withdrawn window |

Mutation record: eleven mutations, all eleven red. Section 9 of the spec has
the detail.

Two things worth knowing before writing another test here. First,
`create_action_item` recomputes `priority_score` from the four factors, so a
score passed to the constructor never reaches the row; the DB-backed tests set
`importance` instead. A test that set `priority_score` directly would have
passed for the wrong reason — both items scoring 0 and `created_at` deciding
the order. Second, and this one cost a finding: every screen test in the first
draft ran the Status box's `open` default, so nothing exercised `completed` or
`all`, and the key's blindness to status went unseen through eleven tests, a
mutation gate and a 508-test run. HSD-M9 is that gap closed. Section 10 of the
spec has the measurement.

## A status filter on the Set Parent picker (SPF, 2026-12-07)

Spec: `docs/spec_2026-12-07_set_parent_status_filter.md`. Tests:
`tests/test_set_parent_dialog.py` — the dialog's existing file, whose nine
earlier tests are unchanged in meaning because `_item`'s new `status`
parameter defaults to `Status.OPEN`.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **SPF-M1** | the dialog has a Status control on its header row and opens showing `open` | done | `test_spfm1_spfm2_the_control_opens_on_open_and_offers_the_model_words` |
| **SPF-M2** | the control offers exactly `Status.ALL` + `"all"`, and `Status.DEFAULT_VISIBLE` is asserted to hold exactly one member | done | `test_spfm1_spfm2_the_control_opens_on_open_and_offers_the_model_words` |
| **SPF-M3** | `matches_parent_status` is pure: a member of `Status.ALL` matches exactly, anything else matches every status | done | `test_spfm3_the_status_rule_is_exact_or_everything` (8 cases) |
| **SPF-M4** | changing the choice redraws: a hidden completed candidate appears under `completed`, and all three under `all` | done | `test_spfm5_spfm4_the_default_hides_the_other_two_and_a_choice_brings_them_back` |
| **SPF-M5** | at the default a completed and a canceled candidate are both absent — the narrowing of what the picker did before | done | `test_spfm5_spfm4_the_default_hides_the_other_two_and_a_choice_brings_them_back` |
| **SPF-M6** | the status filter and the search box compose, and neither touches the `[No Parent]` row | done | `test_spfm6_status_and_search_compose` |
| **SPF-M7** | three empty states, each naming its own cause, with the status message taking precedence over the search one | done | `test_spfm7_each_empty_list_says_why` (4 cases) |
| **SPF-M8** | every control the dialog had is still present and wired: search box, five headings, `[No Parent]` + Clear Parent, Select per row, Cancel — buttons asserted as an exact set | done | `test_spfm8_every_existing_control_survives` |
| **SPF-D7** | one dropdown selection redraws the list once, driven through the widget's own callback rather than the variable | done | `test_spfd7_one_dropdown_selection_redraws_the_list_once` |
| **SPF-D8** | the Status combo is `readonly`, so no value outside the vocabulary can be typed in | done | `test_spfd8_the_status_box_cannot_be_typed_into` |
| **SPF-D9** | the title is the last child packed into the header, so a narrow row starves the title rather than the Status box | done | `test_spfd9_the_title_is_packed_last_so_it_yields_the_header_row` |
| **SPF-H1** | the manual walk: six steps, including the on-screen fit of four header controls behind a long Immediate Step | **not done** | none — needs a mapped window, which this suite does not build |

Mutation record: 27 valid mutations over three rounds, all 27 red, plus two
invalid ones recorded as invalid rather than as passes. Section 11 of the spec
has the detail, including the green mutation that turned out to test something
other than what it claimed, and the gap in the pack-order test that finding
closed.

## A calendar on the Edit Start Date modal (IDC, 2026-12-07)

Spec: `docs/spec_2026-12-07_inline_date_calendar.md`. Tests:
`tests/test_inline_date_calendar.py`, plus `tests/test_date_picker.py`
unmodified — that suite was written against the month grid while the grid still
lived inside `DatePickerButton`, so it is the extraction's real guard.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **IDC-M1.1** | `MonthCalendarPopup` reports a picked day as `YYYY-MM-DD` through `on_pick`, and closes | done | `test_idcm11_picking_a_day_reports_it_as_an_iso_date`, `test_idcm11_today_is_a_pick_like_any_other` |
| **IDC-M1.2** | `‹` and `›` cross a year boundary in both directions and choose nothing | done | `test_idcm12_month_navigation_crosses_a_year_in_both_directions` |
| **IDC-M1.3** | the weekday headers honour `first_day_of_week`, and a corrupt setting falls back to Monday | done | `test_idcm13_headers_honour_first_day_of_week` (3 cases), `test_idcm13_a_corrupt_first_day_setting_falls_back_to_monday` (4 cases) |
| **IDC-M1.4** | the popup opens on the month of the date it is given; an unusable value opens on today | done | `test_idcm14_the_popup_opens_on_the_month_it_was_given`, `test_idcm14_an_unusable_initial_date_opens_on_today` (4 cases), `test_idcm14_a_date_object_is_accepted_as_well_as_a_string` |
| **IDC-M2.1** | `DatePickerButton`'s public interface is exactly the ten names its callers use — an exact set, not a floor | done | `test_idcm21_the_pickers_public_interface_is_exactly_this`, and `test_date_picker.py::test_rm2b1_date_picker_public_interface_unchanged` |
| **IDC-M2.2** | the existing picker surfaces still pick a date end to end, and a delegation with no popup open is a no-op | done | `test_idcm22_the_button_still_picks_a_date_through_the_popup`, `test_idcm22_navigation_on_a_closed_popup_is_a_no_op`, and `test_date_picker.py` (30 tests, unmodified) |
| **IDC-M3.1** | the modal gains a 📅 button and keeps `Today`, `-1`, `Clear`, `Save`, `Cancel` | done | `test_idcm31_the_modal_gains_a_calendar_and_keeps_every_control` |
| **IDC-M3.2** | a picked day fills the Entry and the `StringVar` and commits nothing | done | `test_idcm32_picking_a_day_fills_the_field_and_saves_nothing` |
| **IDC-M3.3** | the picked date survives `Save` | done | `test_idcm33_a_calendar_date_survives_the_save` |
| **IDC-M3.4** | dismissing the calendar changes nothing and the modal still reports a cancel; a second open reuses the window | done | `test_idcm34_dismissing_the_calendar_changes_nothing`, `test_idcm34_a_second_open_reuses_the_calendar` |
| **IDC-M3.5** | the grab goes back to whoever held it, on all three exits, and never to a window that is gone | done | `test_idcm15_the_grab_goes_back_to_whoever_held_it`, `test_idcm15_a_dead_opener_is_not_grabbed`, `test_idcm15_closing_twice_reports_once` |
| **IDC-M3.6** | the top row still fits inside `DATE_DIALOG_WIDTH_PX` with the button added | done | `test_idcm36_the_top_row_still_fits_inside_the_modal` |
| **IDC-M4.1** | the guide and the spec describe the calendar | done | `docs/USER_GUIDE.md` (Dates, Quick date edit), `CHANGELOG.md`, the spec's Status section |
| **IDC-H1** | the 📅 opens the calendar on all seven call sites and a picked date saves | **not done** | what cannot be measured here is on-screen placement and what the user sees: every window in this suite is withdrawn. Modality *is* asserted, at call level — `conftest` silences the real `grab_set` for the run, so IDC-M3.5 asserts the hand-back itself through a fake owner. An earlier version of this row said modality could not be measured either, which was wrong (F10, cold pass). The user's manual walk, in the spec's last section |

One measurement, taken not assumed: the top row asks for its width from the
geometry manager rather than from arithmetic, so the fit is checked on whatever
platform the suite runs on — the ESD-M1.3 lesson, where a 12px margin computed
on one machine was not a margin at all.

## The calendar sign-in that froze the app (GCH, 2026-12-08)

Spec: `docs/spec_2026-12-07_calendar_oauth_hang.md`. Tests:
`tests/test_calendar_oauth_bounds.py` (the bounded consent and the Gmail
siblings), `tests/test_calendar_item_events.py` (the extracted create),
`tests/test_calendar_dialog_worker.py` (the dialog's worker and its poll).
Thirty-four tests, every one proved able to fail by mutating the verbatim
original line it names.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **GCH-M1.1** | `_authenticate` passes `timeout_seconds=OAUTH_CONSENT_TIMEOUT_SECONDS` to `run_local_server`, and the value is positive | done | `test_gchm11_the_consent_wait_carries_a_timeout` |
| **GCH-M1.2** | a consent that times out raises `ConsentNotCompleted` out of `__init__` and never reaches a console prompt | done | `test_gchm12_an_abandoned_consent_is_reported_not_waited_on`, `test_gchm12a_a_timed_out_consent_saves_no_token` |
| **GCH-M1.3** | the manual authorization-code path is gone — an AST walk finds exactly zero calls to `input` in `google_calendar.py` | done | `test_gchm13_no_console_prompt_remains` |
| **GCH-M1.4** | both of `gmail_importer._load_creds`'s sign-in branches wait through the same bounded `_consent` helper | done | `test_gchm14_the_gmail_consent_wait_is_bounded_on_both_paths`, `test_gchm14a_a_gmail_consent_that_times_out_is_reported`, `test_gchm14b_both_load_creds_branches_reach_the_bounded_helper` |
| **GCH-M1.5** | the Gmail service is built on an `AuthorizedHttp` carrying `REQUEST_TIMEOUT_SECONDS`, given as `http=`, not `credentials=` | done | `test_gchm15_the_gmail_transport_carries_a_timeout` |
| **GCH-M2.1** | pressing Create disables the Create button before anything fallible runs | done | `test_gchm21_the_button_disables_before_the_work_starts` |
| **GCH-M2.2** | the client is built and the event created on a worker thread, never the caller's; a success closes the dialog and hands back the link | done | `test_gchm22_the_create_runs_off_the_tk_thread`, `test_gchm22a_a_created_event_closes_the_dialog_and_hands_back_the_link` |
| **GCH-M2.3** | every pre-flight refusal re-enables the button and sets the error label with no worker started | done | `test_gchm23_each_refusal_gives_the_button_back` (4 cases), `test_gchm23a_missing_credentials_refuse_before_any_worker` |
| **GCH-M2.4** | the worker touches no widget and calls no `after`; the poll is scheduled on the Tk thread | done | `test_gchm24_the_worker_touches_no_widget`, `test_gchm24a_the_poll_is_scheduled_on_the_tk_thread` |
| **GCH-M2.5** | a worker that dies without a result is reported, and a result landing between the poll's two reads is not a failure | done | `test_gchm25_a_worker_that_vanishes_is_reported`, `test_gchm25a_a_result_that_lands_between_the_two_reads_is_not_a_failure` |
| **GCH-M2.6** | a timed-out consent reaches the error label unprefixed and the dialog stays open; an ordinary failure keeps its prefix | done | `test_gchm26_an_abandoned_consent_reaches_the_error_label`, `test_gchm26a_an_ordinary_calendar_failure_keeps_its_prefix` |
| **GCH-M3.1** | `create_event_for_item` writes one `google_calendar` `ItemLink` and sets `is_meeting` and `meeting_start_time`, asserted on the `tmp_path` row | done | `test_gchm31_the_link_and_the_meeting_flags_reach_the_database`, `test_gchm31a_the_event_body_is_the_request` |
| **GCH-M3.2** | an event created with no `htmlLink` writes no link and reports a failure | done | `test_gchm32_a_response_without_a_link_is_a_failure` |
| **GCH-M3.3** | a client that raises writes nothing; a deleted item refuses before an event exists | done | `test_gchm33_a_failed_create_leaves_the_item_untouched`, `test_gchm33a_a_deleted_item_refuses_before_anything_is_created` |
| **GCH-M3.4** | the function opens and closes its own `DatabaseManager` from the path it is given | done | `test_gchm34_the_worker_owns_its_connection` |
| **GCH-M3.5** | closing the dialog before the worker finishes still leaves the link in the database, and a pending poll is cancelled | done | `test_gchm35_an_early_close_does_not_lose_the_link`, `test_gchm35a_the_poll_of_a_closed_dialog_writes_to_nothing`, `test_gchm35b_destroy_cancels_a_pending_poll` |
| **GCH-M4.1** | the dialog's client stays interactive — the one sign-in surface is not closed off | done | `test_gchm41_the_dialog_may_still_sign_in` |
| **GCH-M4.2** | `plan.py`'s client and the commitments refresh remain `allow_interactive=False` | done | `test_gchm42_background_paths_still_refuse_to_sign_in` |
| **GCH-M5.1** | `consent_timed_out_message()` is module-level, names the sign-in as what did not finish, and says it can be retried | done | `test_gchm51_the_timeout_message_says_what_to_do` |
| **GCH-M5.2** | `docs/USER_GUIDE.md` §6, `README.md`, `INSTALL.md` and `docs/google-calendar-setup.md` describe the bounded sign-in and the background create | partial | `tools/agents/check_docs_sync.py` passes over the batch; the §5 manual walk is outstanding (`BACKLOG.md`) |

### The fix round (2026-12-08)

Four findings from the pre-push sweep closed in the same batch. Spec §9.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **GCH-M1.6** | the `except ImportError` fallback reports a timeout, and assigns exactly `AttributeError` | done | `test_gchm16_the_import_fallback_still_reports_a_timeout`, `test_gchm16a_the_fallback_is_the_base_class_the_library_derives_from`, `test_gchm16b_the_fallback_assigns_the_librarys_own_base_class` |
| **GCH-M2.7** | a poll that cannot be scheduled re-enables the button and says so, instead of being swallowed | done | `test_gchm27_a_poll_that_cannot_be_scheduled_gives_the_button_back` |
| **GCH-M3.6** | one create per item across dialogs: the second is refused with no worker and no call to the calendar | done | `test_gchm36_a_second_dialog_cannot_create_the_same_event`, `test_gchm36_a_second_claim_on_the_same_item_is_refused` |
| **GCH-M3.6a** | the slot is per item and per database, and comes back when the create finishes | done | `test_gchm36a_the_slot_is_per_item_and_per_database`, `test_gchm36a_the_slot_comes_back_when_the_create_finishes` |
| **GCH-M3.6b** | a create that never starts a worker gives the slot back, and the refusal names what is running | done | `test_gchm36b_a_refused_create_does_not_consume_the_slot`, `test_gchm36b_the_refusal_names_the_create_that_is_already_running` |
| **GCH-M3.7** | a write that fails after Google accepted the event carries the link and says not to retry | done | `test_gchm37_a_write_that_fails_after_the_event_says_do_not_retry` |
| **GCH-M3.7a** | the link and the meeting flags are one transaction | done | `test_gchm37a_a_half_written_record_is_rolled_back` |
| **GCH-M3.8** | the poll outlives the dialog, is hosted on the parent, and reports a landed create to the opener | done | `test_gchm38_a_create_landing_after_the_close_reaches_the_opener`, `test_gchm35b_destroy_leaves_the_poll_running`, `test_gchm35c_the_poll_is_scheduled_on_the_parent` |
| **GCH-M3.8a** | a landed failure reaches the opener too, and no widget of the closed dialog is touched | done | `test_gchm38a_a_failure_after_the_close_reaches_the_opener_too`, `test_gchm35a_the_poll_of_a_closed_dialog_touches_no_widget` |
| **GCH-M3.8b** | the editor re-reads the row and re-syncs its widgets, and writes to nothing when it is closed or the row is gone | done | `test_gchm38a_a_landed_create_refreshes_the_editor`, `test_gchm38b_a_landed_failure_reaches_the_error_label`, `test_gchm38c_a_closed_editor_is_not_written_to`, `test_gchm38d_a_deleted_row_is_reported_not_assumed` |

GCH-M3.8 is the one regression this batch introduced and then closed, and
closing it reversed GCH-M3.5's first implementation: `destroy` used to cancel
the poll, which is what left the item editor holding a copy of the item it had
loaded. Two tests changed to say the opposite, under AGENTS.md's case (b).

The one `partial` is honest, not a shortfall in the code: GCH-M5.2's second
half is a seven-step walk through the real dialog, and this checkout never puts
a window on screen. The walk is filed in `BACKLOG.md` under *Outstanding — the
GCH manual walk*.

Two criteria from the spec grew a second test during the build, both for a
reason worth recording. `test_gchm25a` exists because the first write of the
poll read `_create_result` once, which loses a result that arrives between the
liveness check and the read — `plan.py:2050-2062` had already learned that and
reads twice. `test_gchm33a` exists because the extracted create reads the item
*before* it asks the client for an event, so a row deleted while the dialog was
open refuses without leaving an event in the user's calendar that nothing
points at.

### The second fix round (2026-12-08)

Five findings from the cold pass over the fix commits, closed in the same
batch. Spec §10. One filed (`GCH-A12`), one dropped below the bar — both named
there.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **GCH-M3.6c** | a widget failure before the worker exists frees the item's slot | done | `test_gchm36c_a_widget_failure_before_the_worker_frees_the_slot` |
| **GCH-M3.9** | a locked database is retried with backoff, and the row lands | done | `test_gchm39_a_locked_database_is_retried_before_it_is_terminal` |
| **GCH-M3.9a** | a lock that never clears is bounded, then terminal | done | `test_gchm39a_a_lock_that_never_clears_is_terminal_in_the_end` |
| **GCH-M3.9b** | a failure that cannot clear is not retried at all | done | `test_gchm39b_a_failure_that_cannot_clear_is_not_retried` |
| **GCH-M3.10** | an edit saved during a create is not reverted by it | done | `test_gchm310_a_concurrent_edit_is_not_reverted` |
| **GCH-M3.11** | an unrecorded event reaches the log with its URL and item id | done | `test_gchm311_an_event_that_could_not_be_recorded_is_logged` |
| **GCH-M3.11a** | the worker logs the URL of every event it creates | done | `test_gchm311a_the_worker_logs_the_event_it_created` |
| **GCH-M3.11b** | a callback that raises is logged with its traceback | done | `test_gchm311b_a_broken_opener_is_logged_rather_than_swallowed` |

### The third round (2026-12-08)

A cold test-quality pass over the second round's fix commits, plus the step
that runs the program rather than reviewing it. Spec §11. Six low findings
dropped with their reasons stated there.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **GCH-M3.12** | the calendar logger owns its handler: INFO, a file in the data folder, no propagation, built once | done | `test_gchm312_the_logger_writes_somewhere_that_outlives_the_process` |
| **GCH-M3.9c** | a lock at the commit is retried and leaves exactly one link | done | `test_gchm39c_a_lock_at_the_commit_does_not_duplicate_the_link` |
| **GCH-M3.6d** | a refused create leaves the holder's claim in place | done | `test_gchm36d_a_refused_create_leaves_the_holders_slot_alone` |

`test_gchm38b_a_record_failure_carries_its_link_to_the_opener` is not listed as
a criterion of the second round, which an earlier version of this file did
claim. It drives the orphan-event sentence through the real worker, poll and
opener chain, and it passes with every second-round change reverted — so it is
coverage of **GCH-M3.7**, carried forward, and not of the round that added it.

# Spec Coverage — Put-off count (2026-12-18)

Spec: `docs/spec_2026-12-18_put_off_count.md`. Tests are
`tests/test_put_off_count.py` (M1, M2) and `tests/test_put_off_count_editor.py`
(M3). Every row's test was proved able to fail by breaking the line it names.

| ID | Criterion | Status | Test |
|---|---|---|---|
| **POC-M1.1** | both columns on a new database, with their types | done | `tests/test_put_off_count.py::test_pocm11_new_database_has_both_columns` |
| **POC-M1.2** | migration adds them and changes no other column | done | `tests/test_put_off_count.py::test_pocm12_migration_adds_columns_and_leaves_rows_alone` |
| **POC-M1.3** | backfill counts history and takes the earliest `from_start` | done | `tests/test_put_off_count.py::test_pocm13_backfill_counts_history_and_takes_the_earliest_start` |
| **POC-M1.4** | system, null and unchanged rows are skipped | done | `tests/test_put_off_count.py::test_pocm14_backfill_skips_system_null_and_unchanged_rows` |
| **POC-M1.5** | no history: count 0, first date is the current start | done | `tests/test_put_off_count.py::test_pocm15_backfill_without_history_uses_the_current_start` |
| **POC-M1.6** | the backfill runs once, and a failed one is retried | done | `tests/test_put_off_count.py::test_pocm16_reopening_does_not_backfill_again`, `tests/test_put_off_count.py::test_pocm16_a_failed_backfill_is_retried_on_the_next_open` |
| **POC-M1.7** | the backfill logs N of M | done | `tests/test_put_off_count.py::test_pocm17_backfill_logs_n_of_m` |
| **POC-M2.1** | a new item starts at 0 | done | `tests/test_put_off_count.py::test_pocm21_a_new_item_starts_at_zero` |
| **POC-M2.2** | the user's example reads (1, 4), (2, 9), (3, 14) | done | `tests/test_put_off_count.py::test_pocm22_the_requested_example` |
| **POC-M2.3** | the editor's and bulk edit's paths count | done | `tests/test_put_off_count.py::test_pocm23_editor_and_bulk_paths_count_too` |
| **POC-M2.4** | a save that leaves Start alone counts nothing | done | `tests/test_put_off_count.py::test_pocm24_an_unrelated_save_counts_nothing` |
| **POC-M2.5** | first date and clearing are not changes | done | `tests/test_put_off_count.py::test_pocm25_first_date_and_clear_are_not_changes` |
| **POC-M2.6** | an earlier move counts and lowers days | done | `tests/test_put_off_count.py::test_pocm26_an_earlier_move_counts_and_shortens_days` |
| **POC-M2.7** | a stale copy cannot reset the counter | done | `tests/test_put_off_count.py::test_pocm27_a_stale_copy_cannot_reset_the_counter` |
| **POC-M2.8** | a week snap-back or refused week counts nothing | done | `tests/test_put_off_count.py::test_pocm28_a_snap_back_or_refused_week_counts_nothing` |
| **POC-M2.9** | completion re-file and Calendar import count nothing | done | `tests/test_put_off_count.py::test_pocm29_app_made_moves_are_not_counted`, `tests/test_put_off_count.py::test_pocm29_the_importer_passes_the_opt_out` |
| **POC-M2.10** | a duplicate, or any new item built from a counted one, starts at 0 | done | `tests/test_put_off_count.py::test_pocm210_a_duplicate_starts_at_zero` |
| **POC-M2.11** | days is derived from the two dates | done | `tests/test_put_off_count.py::test_pocm211_days_is_derived_from_the_two_dates` |
| **POC-M3.1** | Put off is the new last row; the other five stay | done | `tests/test_put_off_count_editor.py::test_pocm31_the_plan_panel_gains_a_row_and_loses_none` |
| **POC-M3.2** | the row's wording, on open and after Save | done | `tests/test_put_off_count_editor.py::test_pocm32_the_row_wording`, `tests/test_put_off_count_editor.py::test_pocm32_the_editor_shows_the_items_count`, `tests/test_put_off_count_editor.py::test_pocm32_a_new_item_reads_never`, `tests/test_put_off_count_editor.py::test_pocm32_save_refreshes_the_row` |
| **POC-M3.3** | the row is a label, not an entry | done | `tests/test_put_off_count_editor.py::test_pocm33_the_row_is_read_only` |
| **POC-M4.1** | User Guide describes the row and its rules | done | `docs/USER_GUIDE.md` (Action Plan, **Put off**), read in review |
| **POC-M4.2** | master spec lists the two columns | done | `GetMoreDone_MasterSpec_SQLite_v1.md` (action_items), read in review |
| **POC-M4.3** | this table | done | this file |

The next occurrence of a recurring item is not tested on its own: it is a new
`ActionItem` through `create_action_item`, the path POC-M2.10 covers.

## GC-T — no Tk object is freed on a worker thread in the suite (2026-12-19)

CI crashed natively in 18 of 90 jobs: SIGSEGV, or a Tcl_Panic abort, inside
`Tk_DestroyWindow` or `update`. Worker threads in the Plan and calendar tests
freed dead Tk objects off the Tk thread. With GC-T1 and GC-T2, 5 of 57 jobs
still crashed, mostly at `tests/test_screen_resize_spc.py:546`; with the five
worker-thread files outside the main process, 0 of 72 (GC-T3). What those
files leave behind that damages Tk is not identified.

| ID | Criterion | Status | Evidence |
|---|---|---|---|
| **GC-T1** | automatic collection is off for the run; each test's garbage is collected at its teardown, on the main thread | done | `conftest.py` (`_no_collection_on_a_worker_thread`, `_destroy_windows_left_behind_by_this_test`); `tests/test_gc_on_tk_thread.py::test_automatic_collection_is_off_while_tests_run`, `::test_a_worker_thread_allocating_does_not_collect`, `::test_garbage_left_by_a_test_is_collected_at_its_teardown` |
| **GC-T2** | a thread's target and arguments are released on the main thread at teardown, never by the worker | done | `conftest.py` (`_hold_thread_targets`, `_release_thread_targets`); `tests/test_gc_on_tk_thread.py::test_a_finished_worker_releases_nothing_off_the_main_thread` |
| **GC-T3** | CI runs the tests that start worker threads in a second process; the two processes together run every test | done | `.github/workflows/tests.yml`, `pytest.ini` (`worker_threads`); `tests/test_ci_contract.py::test_gct3_worker_threads_marker_covers_exactly_the_worker_files`, `::test_gct3_ci_runs_both_halves_of_the_split` |

## WR — app workers never free a widget off the Tk thread (2026-12-21)

GC-T guards the suite only. In the app, each calendar worker's target closed
over its screen (or over a bound `self.calendar_client`), so `Thread.run`'s
closing `del self._target` could drop the last path to a screen the user had
left; and automatic collection could run on a worker and free a destroyed
screen's cycles there. Both free Tk objects off the Tk thread.

| ID | Criterion | Status | Evidence |
|---|---|---|---|
| **WR-1** | the Plan export, calendar-event create, commitments read and commitment edit run a module-level worker given plain values and a `WorkerResult`; nothing it holds reaches a widget | done | `src/getmoredone/screens/worker_result.py`; `tests/test_plan_screen_calendar_export.py::test_wr1_the_export_worker_reaches_no_widget`, `tests/test_calendar_dialog_worker.py::test_wr1_the_create_worker_reaches_no_widget`, `tests/test_plan_screen_commitments.py::test_wr1_the_read_worker_reaches_no_widget`, `tests/test_plan_screen_commitment_edits.py::test_wr1_the_edit_worker_reaches_no_widget` |
| **WR-2** | the Settings Gmail and calendar imports make no Tk call from the worker, reach no widget, and a failure reaches the label | done | `src/getmoredone/screens/settings_integrations.py`; `tests/test_worker_release.py::test_wr2_a_failed_email_import_reaches_the_label`, `::test_wr2_a_calendar_import_reports_its_counts`, `::test_wr2_the_import_workers_reach_no_widget` |
| **WR-3** | the app turns automatic collection off at start-up and collects on the Tk thread every `TK_GC_INTERVAL_MS` | done | `src/getmoredone/utils/tk_gc.py`, `app.main`; `tests/test_worker_release.py::test_wr3_the_app_collects_only_on_the_tk_thread`, `::test_wr3_main_starts_the_collection_before_the_loop` |

No test shows a screen being freed on a worker before the fix: a screen keeps
its child widgets as attributes, so it is always in a cycle, and with
collection off (GC-T1) only the main thread frees it. The reach tests are the
ones that fail on a regression.

## PHB — Project Board levels for SubSegments and Categories (2026-12-26)

Spec: [`docs/spec_2026-12-25_project_hierarchy_boards.md`](spec_2026-12-25_project_hierarchy_boards.md).
The look of the cards and of the dimming is not tested; it needs a person.

| ID | Criterion | Status | Code (`src/getmoredone/`) | Tests |
|---|---|---|---|---|
| **PHB-M1.A** | Migration adds `display_order` to both tables, keeps all rows, and is safe to run twice | done | `rank_order.py`, `vps_schema.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m1a_migration_keeps_rows_and_repeats` |
| **PHB-M1.B** | Initial order is segment then name; a new group goes last | done | `rank_order.py`, `vps_schema.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m1b_initial_and_new_order` |
| **PHB-M1.C** | Reordering visible projects leaves hidden projects' ranks unchanged and creates no duplicate rank | done | `rank_order.py`, `vps_schema.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m1c_hidden_projects_keep_rank`, `::test_phb_m1c_reading_tidy_ranks_takes_no_lock`, `::test_phb_m1c_unranked_and_unknown_ids` |
| **PHB-M1.D** | The same holds for SubSegments and Categories, and the order survives reopening | done | `rank_order.py`, `vps_schema.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m1d_group_order_persists` |
| **PHB-M2.A** | Each group returns its record fields, Segment name and project count for the ticked statuses | done | `vps_manager_groups.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m2a_group_fields_and_counts`, `::test_phb_m2a_groups_come_in_rank_order` |
| **PHB-M2.B** | Same-named Categories in two SubSegments are separate groups | done | `vps_manager_groups.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m2b_same_name_stays_separate` |
| **PHB-M2.C** | 2026 and 2027 projects appear in one group | done | `vps_manager_groups.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m2c_years_together` |
| **PHB-M2.D** | Groups with no projects or no APE are returned | done | `vps_manager_groups.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m2d_empty_groups_returned` |
| **PHB-M2.E** | An item with an APE and no project is returned as "No project" in its own group only | done | `vps_manager_groups.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m2e_loose_items` |
| **PHB-M2.F** | (D2) No starter is made when that lineage has a project in any year; one is made when it has none | done | `vps_manager_groups.py`, `db_manager_project_boards.py` | `tests/test_project_hierarchy_data.py::test_phb_m2f_annual_delete_keeps_a_lone_real_project`, `::test_phb_m2f_no_second_year_starter`, `::test_phb_m2f_two_empty_years_get_one_starter` |
| **PHB-M3.A** | Delete is refused while a project of any status is linked; the message names it | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_project_hierarchy_data.py::test_phb_m3a_delete_refused_for_project` |
| **PHB-M3.B** | Delete is refused while an action item of any status is linked; the message gives the count and first 10 titles | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_project_hierarchy_data.py::test_phb_m3b_delete_refused_for_item` |
| **PHB-M3.C** | (D1) An untouched starter does not block and is deleted too; changing any one listed field makes it block | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_project_hierarchy_data.py::test_phb_m3c_a_renamed_groups_starter_still_goes_with_it`, `::test_phb_m3c_a_touched_starter_blocks`, `::test_phb_m3c_plan_lists_vision_elements_with_text`, `::test_phb_m3c_starter_rule` |
| **PHB-M3.D** | An allowed delete removes the group and its plan elements together, or nothing if a step fails | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_project_hierarchy_data.py::test_phb_m3d_delete_is_all_or_nothing` |
| **PHB-M3.E** | Vision Planning's deletes give the same refusal, shown on its notice line | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_taxonomy_dialogs.py::test_phb_m3e_unexpected_failure_is_reported`, `::test_phb_m3e_vision_planning_same_rule` |
| **PHB-M3.F** | Adding a Category creates its Vision and Annual Plan Elements for the current calendar year, or nothing if a step fails | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_project_hierarchy_data.py::test_phb_m3f_add_category_creates_plan`, `tests/test_taxonomy_dialogs.py::test_phb_m3f_dialog_creates_the_plan_only_when_asked` |
| **PHB-M3.G** | Adding a name that already exists in that parent is refused | done | `vps_manager_groups.py`, `vps_manager_taxonomy.py`, `screens/taxonomy_dialogs.py` | `tests/test_project_hierarchy_data.py::test_phb_m3g_duplicate_refused`, `tests/test_taxonomy_dialogs.py::test_phb_m3g_dialog_shows_the_duplicate_refusal` |
| **PHB-M4.A** | The switch shows each level's cards; dropdowns are enabled per the table above | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4a_switch_levels` |
| **PHB-M4.B** | SubSegment, Category and ALL filter the projects; Category lists only the chosen SubSegment's | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4b_filters`, `::test_phb_m4b_repeated_names_show_their_parent` |
| **PHB-M4.C** | Changing SubSegment resets a Category that does not belong to it | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4c_category_resets` |
| **PHB-M4.D** | Double-click and Open go down with the filter set; the breadcrumb goes up | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4d_a_click_keeps_the_card`, `::test_phb_m4d_drill_and_breadcrumb` |
| **PHB-M4.E** | Level and filters are restored on reopening; a deleted group falls back to ALL | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4e_no_planning_manager`, `::test_phb_m4e_restore_and_stale_id` |
| **PHB-M4.F** | Search works at each level as described | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4f_opening_a_found_group_shows_its_contents`, `::test_phb_m4f_search_per_level` |
| **PHB-M4.G** | A selected project hidden by a filter is deselected | done | `screens/project_board_levels.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m4g_hidden_selection_clears` |
| **PHB-M5.A** | A card shows rank, name, Segment or SubSegment, project count, description and vision text; blank fields are absent | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5a_card_fields` |
| **PHB-M5.B** | Groups with no active project are dimmed; text contrast is at least 4.5:1 on every card, dimmed or not | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5b_dimmed_contrast` |
| **PHB-M5.C** | The panel lists projects in rank order, their tasks, then "No project"; the task checkboxes filter it | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5c_panel_contents` |
| **PHB-M5.D** | Edit, Complete and Open in the panel act on the right record and the panel refreshes | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5d_panel_actions` |
| **PHB-M5.E** | The pencil saves all fields; renaming keeps projects in the group | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5e_add_from_the_board`, `::test_phb_m5e_edit_and_rename`, `::test_phb_m5e_same_pencil_as_projects`, `tests/test_taxonomy_dialogs.py::test_phb_m5e_dialog_edits_every_field`, `::test_phb_m5e_which_parents_can_be_chosen` |
| **PHB-M5.F** | Delete shows a confirmation naming the plan elements and any starter; Cancel changes nothing | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5f_delete_on_the_board`, `tests/test_taxonomy_dialogs.py::test_phb_m5f_delete_confirmation` |
| **PHB-M5.G** | Dragging a group card reorders it | done | `screens/project_board_groups.py` | `tests/test_project_board_levels.py::test_phb_m5g_drag_groups`, `tests/test_project_hierarchy_data.py::test_phb_m5g_drop_position` |
| **PHB-M6.A** | Every existing Project Board control is present and works at the Projects level | done | `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m6a_existing_controls_kept` |
| **PHB-M6.B** | "+ New Project" defaults to the filtered Category's APE: current year, else latest; with no Category filter, the existing catch-all | done | `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m6b_one_new_button`, `::test_phb_m6b_a_category_without_a_plan_is_refused`, `::test_phb_m6b_a_hidden_new_project_is_reported`, `::test_phb_m6b_new_project_default`, `::test_phb_m6b_the_editor_uses_the_default` |
| **PHB-M7.A** | A deleted project stays deleted; drawing the board makes no starters | done | `screens/project_boards.py`, `screens/project_delete_dialog.py` | `tests/test_project_delete.py::test_phb_m7a_deleted_project_stays_deleted` |
| **PHB-M7.B** | The dialog gives the counts and offers delete items, detach items, or cancel; no items is a yes or no | done | `db_manager_project_boards.py`, `screens/project_delete_dialog.py` | `tests/test_project_delete.py::test_phb_m7b_plan_counts`, `tests/test_project_delete.py::test_phb_m7b_dialog_choices`, `tests/test_project_delete.py::test_phb_m7b_question_states_the_counts` |
| **PHB-M7.C** | Delete items removes them, except those in another project and Weekly Tactics | done | `db_manager_project_boards.py` | `tests/test_project_delete.py::test_phb_m7c_delete_items` |
| **PHB-M7.D** | Detached items stay in their Category under "No project" | done | `db_manager_project_boards.py` | `tests/test_project_delete.py::test_phb_m7d_detach_items` |
| **PHB-M7.E** | A failure changes nothing and is shown | done | `db_manager_project_boards.py`, `screens/project_delete_dialog.py` | `tests/test_project_delete.py::test_phb_m7e_all_or_nothing`, `tests/test_project_delete.py::test_phb_m7e_failure_is_reported` |
| **PHB-M7.F** | Deleting an action item removes its time blocks | done | `db_manager.py` | `tests/test_project_delete.py::test_phb_m7f_item_with_time_blocks` |
| **PHB-M8.A** | Moving a Category keeps its projects, tasks and plan elements, and updates their SubSegment everywhere | done | `vps_manager_taxonomy.py` | `tests/test_project_lineage_moves.py::test_phb_m8a_move_keeps_everything_attached` |
| **PHB-M8.B** | A move is refused if that SubSegment already has a Category of that name, or is in another Segment; a failure changes nothing | done | `vps_manager_taxonomy.py` | `tests/test_project_lineage_moves.py::test_phb_m8b_a_taken_name_is_refused`, `tests/test_project_lineage_moves.py::test_phb_m8b_another_segment_is_refused`, `tests/test_project_lineage_moves.py::test_phb_m8b_a_failure_changes_nothing` |
| **PHB-M8.C** | The Category editor saves the move together with its other fields; Segment stays read-only | done | `screens/taxonomy_dialogs.py` | `tests/test_taxonomy_dialogs.py::test_phb_m8c_the_editor_moves_a_category`, `tests/test_taxonomy_dialogs.py::test_phb_m5e_which_parents_can_be_chosen` |
| **PHB-M8.D** | The project editor's Category list shows only the chosen SubSegment's Categories; a lone one is selected, otherwise the user chooses | done | `screens/project_lineage_picker.py` | `tests/test_project_board_levels.py::test_phb_m8d_categories_follow_the_subsegment` |
| **PHB-M8.E** | The two dropdowns and the plan element list always agree. A project keeps its plan year if the new Category has it, else this year's plan element, else the latest | done | `screens/project_lineage_picker.py` | `tests/test_project_board_levels.py::test_phb_m8e_the_three_dropdowns_agree`, `tests/test_project_board_levels.py::test_phb_m8e_a_new_project_uses_this_year` |
| **PHB-M8.F** | A Category with no plan element is listed, but saving is refused with the reason | done | `screens/project_lineage_picker.py` | `tests/test_project_board_levels.py::test_phb_m8f_a_category_without_a_plan_is_refused` |
| **PHB-M8.G** | Tasks that had the project's old plan element move with it; other tasks, Weekly Tactics and tasks filed under one do not, and the last are counted on the notice line | done | `db_manager_project_boards.py` | `tests/test_project_lineage_moves.py::test_phb_m8g_tasks_follow_their_project`, `tests/test_project_lineage_moves.py::test_phb_m8g_other_edits_leave_tasks_alone`, `tests/test_project_lineage_moves.py::test_phb_m8g_all_or_nothing`, `tests/test_project_lineage_moves.py::test_phb_m8g_week_filed_tasks_stay`, `tests/test_project_lineage_moves.py::test_phb_m8g_week_filed_tasks_are_counted_in_any_year`, `tests/test_project_board_levels.py::test_phb_m8g_the_notice_counts_tasks_left_behind` |
| **PHB-M8.H** | If a filter hides the moved card, the notice line says so | done | `screens/project_board_groups.py`, `screens/project_boards.py` | `tests/test_project_board_levels.py::test_phb_m8h_a_category_moved_out_of_view`, `tests/test_project_board_levels.py::test_phb_m8h_a_project_moved_out_of_view` |
