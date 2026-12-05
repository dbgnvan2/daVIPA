# Spec: Set Parent dialog shows no items to select

## Bug

On the Edit Action Item screen, clicking **Set Parent** opens `SetParentDialog`
(`src/getmoredone/screens/item_editor_dialogs.py`), but the modal shows no
list of candidate parent items (and no "No Parent" option) — just the header
and Cancel button.

## Root cause

`SetParentDialog.__init__` (line ~345) never sets `self.palette`. Its sibling
class in the same file, `ShowRelatedDialog` (line ~72), does:

```python
self.palette = semantic_colors()
```

`SetParentDialog` is missing that line, even though `semantic_colors` is
already imported in this module (line 21) and `SetParentDialog.refresh()`
immediately references `self.palette["surface_subtle"]` (line 419, building
the column header row) before building the "No Parent" row or any candidate
item row.

Because `refresh()` is called synchronously from `__init__` (line 364), the
`AttributeError: 'SetParentDialog' object has no attribute 'palette'` fires
right after `create_ui()` has already built the header label and the Cancel
button, then unwinds out of `refresh()` — so the dialog is left on screen
half-built: title, "Select Parent for: ..." label, and Cancel, with the
scrollable list area empty. This matches the reported symptom exactly ("a
modal opens to select a parent, but there's nothing there to search/select").

`create_item_row` (line 476) also uses `self.palette` indirectly via
`_priority_cell` → `level_cell_fill`/`build_level_cell`, so even if the header
row were skipped, individual rows would still fail without the attribute.

## Fix

In `SetParentDialog.__init__`, set `self.palette = semantic_colors()` before
`self.create_ui()` is called — same placement/pattern as `ShowRelatedDialog.__init__`
(line 82).

```python
class SetParentDialog(ctk.CTkToplevel):
    def __init__(self, parent, db_manager, current_item_id, current_item_title,
                 vps_manager=None, on_close_callback=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.current_item_id = current_item_id
        self.current_item_title = current_item_title
        self.parent_dialog = parent
        self.vps_manager = vps_manager
        self.on_close_callback = on_close_callback
        self.palette = semantic_colors()   # <-- add this line

        self.title(f"Set Parent for: {current_item_title}")
        ...
```

## Also required: search box to filter the candidate list

Once the palette bug is fixed the dialog shows the *full* unfiltered item
list (`db_manager.get_all_items(...)`), with no way to narrow it — unusable
once there are more than a handful of open items. Add a search box to
`SetParentDialog`:

- A `ctk.CTkEntry` placed in `header_frame` (next to the "Select Parent
  for: ..." label, in `create_ui`), bound to a `ctk.StringVar`, with
  placeholder text e.g. `"Search items..."`.
- Filter is substring, case-insensitive, matched against `item.title` and
  `item.who` (the two fields already rendered per row — see `info_text` in
  `create_item_row`).
- Wire the entry's `StringVar` trace (`trace_add("write", ...)`) to call
  `self.refresh()` on every keystroke, same pattern as other list screens'
  live-filter inputs in this codebase (check `chip_table.py` /
  `item_list_columns.py` for the existing trace idiom to stay consistent).
- `refresh()` must apply the filter text (read from the stored `StringVar`,
  e.g. `self.search_var.get().strip().lower()`) to `available_items` *before*
  the "No Parent" row and the item rows are built. The "No Parent / Clear
  Parent" row is never filtered out — it should always remain visible
  regardless of search text, since clearing parent isn't a record to search
  for.
- Preserve the typed search text across `refresh()` calls triggered by a
  Select/Clear action elsewhere reopening the dialog — not required to
  persist after the dialog closes.
- Empty filtered result: show the existing "No available parent items found"
  label (already present for the zero-items case), rewording if needed to
  distinguish "no items at all" vs. "no items match your search" (e.g.
  `"No items match '<search text>'"` when the unfiltered list is non-empty
  but the filtered one is).
- No change to `select_parent`/`clear_parent`/`_reopen_parent_editor` — the
  filter only affects which rows `refresh()` draws.

This is a required part of this fix, not a follow-up: the user needs this to
actually use the feature, so it ships in the same commit/PR as the crash fix.

## Verification

1. Unit/widget test: build a `SetParentDialog` under the existing mapped-window
   test pattern used in `tests/test_item_editor*.py` (see conftest.py's
   `root`/`manager` fixtures) and assert:
   - no exception is raised during construction,
   - the "No Parent - Make this a root item" row exists,
   - at least one other action item's row exists and its Select button's
     `command` fires `select_parent` with the right item id (`==`, not `is`,
     per repo convention for bound methods).
2. Unit/widget test for the search box: type a substring matching one item's
   title (or `who`), assert `refresh()` renders only matching rows plus the
   "No Parent" row; clear the search box and assert the full list returns;
   type a substring matching nothing and assert the "no match" message shows.
3. Manual walk (restart app from source after the fix, per `start.sh`/`start-demo.sh`
   not hot-reloading): open any Action Item's editor, click **Set Parent**,
   confirm the list of other items plus "Clear Parent" / "No Parent" row
   render, type into the search box and confirm the list narrows live,
   select a filtered item, confirm it persists as parent on reopening the
   editor.
4. Run `GETMOREDONE_NO_MAPPED_WINDOWS=1 ./venv/bin/python -m pytest -m "not meta" -q`
   before finishing, per repo convention (touched-file subset isn't enough).

## Files touched

- `src/getmoredone/screens/item_editor_dialogs.py` (palette fix + search box)
- new/updated tests in `tests/` covering `SetParentDialog` construction and
  the search filter
- `CHANGELOG.md` entry under `[Unreleased]`
