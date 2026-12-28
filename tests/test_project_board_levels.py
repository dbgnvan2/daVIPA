"""The Project Board's SubSegment, Category and Project levels.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from src.getmoredone.app_settings import AppSettings
from src.getmoredone.color_contrast import contrast_ratio
from src.getmoredone.models import (
    ActionItem, ProjectBoard, ProjectBoardStatus, Status)
from src.getmoredone.vps_manager import VPSManager

ctk = pytest.importorskip("customtkinter")

from src.getmoredone.screens import project_boards, taxonomy_dialogs  # noqa: E402
from src.getmoredone.screens.project_boards import ProjectBoardsScreen  # noqa: E402

YEAR = date.today().year


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Two SubSegments, three Categories, and projects in two of them.

    Health: Fitness (Run; pending Swim), Diet (nothing).
    Work:   Admin (Filing).
    """
    monkeypatch.setattr(AppSettings, "get_settings_path",
                        classmethod(lambda cls: tmp_path / "settings.json"))
    vps = VPSManager(str(tmp_path / "levels.db"))
    segment = vps.get_vision_segments_admin()[0]["name"]
    w = SimpleNamespace(vps=vps, dbm=vps.db_manager, segment=segment,
                        sub={}, cat={}, ape={}, project={}, item={})
    for name, color, description, vision in (
            ("Health", "#FFEE88", "Stay well", "Hike at 80"),
            ("Work", "#112244", "", "")):
        w.sub[name] = vps.add_subsegment(segment, name, color, description, vision)
    for sub, name in (("Health", "Fitness"), ("Health", "Diet"), ("Work", "Admin")):
        w.cat[name] = vps.add_category(segment, sub, name, "#224466",
                                       f"about {name}")
        w.ape[name] = w.dbm.get_default_ape_for_category(w.cat[name])
    vps.db.conn.execute("DELETE FROM project_boards")
    vps.db.conn.commit()
    for title, category, status in (
            ("Run", "Fitness", ProjectBoardStatus.ACTIVE),
            ("Swim", "Fitness", ProjectBoardStatus.PENDING),
            ("Filing", "Admin", ProjectBoardStatus.ACTIVE)):
        w.project[title] = w.dbm.create_project_board(ProjectBoard(
            title=title, annual_plan_element_id=w.ape[category], status=status))
    for title, project, status in (
            ("Buy shoes", "Run", Status.OPEN), ("Old race", "Run", Status.COMPLETED),
            ("Sort mail", "Filing", Status.OPEN)):
        w.item[title] = w.dbm.create_action_item(
            ActionItem(who="me", title=title, status=status))
        w.dbm.link_action_item_to_project_board(w.project[project], w.item[title])
    w.item["Stretch"] = w.dbm.create_action_item(ActionItem(
        who="me", title="Stretch", annual_plan_element_id=w.ape["Fitness"]))
    w.dbm.ensure_project_board_for_ape(w.ape["Diet"])  # an untouched starter
    yield w
    vps.close()


@pytest.fixture
def make_screen(world):
    try:
        root = ctk.CTk()
    except Exception as exc:  # pragma: no cover - headless CI guard
        pytest.skip(f"No GUI display available: {exc}")
    root.withdraw()

    def make(vps_manager=world.vps):
        screen = ProjectBoardsScreen(
            root, world.dbm, SimpleNamespace(vps_manager=vps_manager))
        root.update_idletasks()
        return screen
    yield make
    root.destroy()


@pytest.fixture
def screen(make_screen):
    return make_screen()


# -------------------------------------------------------------------- helpers

def _all(widget, kind):
    found = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_all(child, kind))
    return found


def _texts(widget):
    return [w.cget("text") for w in _all(widget, (ctk.CTkLabel, ctk.CTkButton))]


def _button(widget, text, index=0):
    return [b for b in _all(widget, ctk.CTkButton) if b.cget("text") == text][index]


def _pencil(screen, card):
    """The card's one button showing the pencil image."""
    [button] = [b for b in _all(card, ctk.CTkButton)
                if b.cget("image") is screen.edit_icon_image is not None]
    return button


def _pick(combo, label):
    """Choose a dropdown entry the way the menu does."""
    assert label in combo.cget("values")
    combo._dropdown_callback(label)


def _level(screen, label):
    _button(screen.level_bar.level_switch, label).invoke()


def _shown(screen):
    """The names on the cards, in order."""
    rows = screen.group_rows if screen.on_group_level else screen.board_rows
    assert list(screen._card_frames) == [r["id"] for r in rows]
    return [r.get("name") or r["title"] for r in rows]


def _card(screen, name):
    row = next(r for r in screen.group_rows if r["name"] == name)
    return screen._card_frames[row["id"]]


def _state(combo):
    return combo.cget("state")


# ------------------------------------------------------- M4: levels and filters

def test_phb_m4a_switch_levels(screen, world):
    bar = screen.level_bar
    diet_starter = f"{world.segment}|Health|Diet"
    assert set(_shown(screen)) == {"Run", "Filing", diet_starter}
    assert (_state(bar.subsegment_filter), _state(bar.category_filter)) == (
        "readonly", "readonly")
    assert bar.btn_new.cget("text") == "+ New Project"

    _level(screen, "Categories")
    assert _shown(screen) == ["Fitness", "Diet", "Admin"]
    assert (_state(bar.subsegment_filter), _state(bar.category_filter)) == (
        "readonly", "disabled")
    assert bar.btn_new.cget("text") == "+ New Category"
    assert screen.cards_title.cget("text") == "Categories"

    _level(screen, "SubSegments")
    assert _shown(screen) == ["Health", "Work"]
    assert (_state(bar.subsegment_filter), _state(bar.category_filter)) == (
        "disabled", "disabled")
    assert bar.btn_new.cget("text") == "+ New SubSegment"


def test_phb_m4b_filters(screen, world):
    bar = screen.level_bar
    assert bar.category_filter.cget("values") == [
        "All Categories", "Fitness", "Diet", "Admin"]
    _pick(bar.subsegment_filter, "Health")
    assert set(_shown(screen)) == {"Run", f"{world.segment}|Health|Diet"}
    assert bar.category_filter.cget("values") == [
        "All Categories", "Fitness", "Diet"]
    _pick(bar.category_filter, "Fitness")
    assert _shown(screen) == ["Run"]
    _pick(bar.category_filter, "All Categories")
    _pick(bar.subsegment_filter, "All SubSegments")
    assert len(_shown(screen)) == 3


def test_phb_m4b_repeated_names_show_their_parent(screen, world):
    world.cat["Work Diet"] = world.vps.add_category(world.segment, "Work", "Diet")
    screen.refresh()
    assert f"Diet ({world.segment} / Work)" in (
        screen.level_bar.category_filter.cget("values"))
    _pick(screen.level_bar.category_filter, f"Diet ({world.segment} / Work)")
    assert screen.level_bar.category_id == world.cat["Work Diet"]


def test_phb_m4c_category_resets(screen, world):
    bar = screen.level_bar
    _pick(bar.category_filter, "Fitness")
    _pick(bar.subsegment_filter, "Health")
    assert bar.category_id == world.cat["Fitness"], "it belongs to Health"
    _pick(bar.subsegment_filter, "Work")
    assert bar.category_id is None
    assert bar.category_filter.get() == "All Categories"
    assert _shown(screen) == ["Filing"]


def test_phb_m4d_drill_and_breadcrumb(screen, world):
    bar = screen.level_bar
    _level(screen, "SubSegments")
    # Tk delivers a generated click only to a widget that has been laid out.
    screen.pack(fill="both", expand=True)
    screen.update_idletasks()
    label = _all(_card(screen, "Work"), ctk.CTkLabel)[1]._label
    for when in (1000, 1100):
        label.event_generate("<ButtonPress-1>", time=when)
        label.event_generate("<ButtonRelease-1>", time=when + 40)
    screen.update_idletasks()  # update() never returns once a second root exists
    assert (bar.level, _shown(screen)) == ("categories", ["Admin"])
    _button(_card(screen, "Admin"), "Open").invoke()
    assert (bar.level, _shown(screen)) == ("projects", ["Filing"])
    assert bar.subsegment_filter.get() == "Work"
    assert bar.category_filter.get() == "Admin"
    assert _texts(bar.breadcrumb) == ["SubSegments", "›", "Work", "›", "Admin"]

    _button(bar.breadcrumb, "Work").invoke()
    assert (bar.level, _shown(screen)) == ("categories", ["Admin"])
    _button(bar.breadcrumb, "SubSegments").invoke()
    assert (bar.level, _shown(screen)) == ("subsegments", ["Health", "Work"])
    assert screen.selected_group_id == world.sub["Work"], "back where we were"


def test_phb_m4d_a_click_keeps_the_card(screen):
    """Redrawing on the first click would break the double-click."""
    _level(screen, "SubSegments")
    card = _card(screen, "Work")
    event = SimpleNamespace(x_root=5, y_root=5)
    work = next(g["id"] for g in screen.group_rows if g["name"] == "Work")
    screen._on_card_press(event, work)
    screen._on_card_release(event, work)
    assert _card(screen, "Work") is card and card.winfo_exists()
    assert screen.detail_title.cget("text") == "Work"
    assert card.cget("border_width") == 3
    assert _card(screen, "Health").cget("border_width") == 1


def test_phb_m4e_restore_and_stale_id(make_screen, world):
    first = make_screen()
    _pick(first.level_bar.subsegment_filter, "Health")
    _pick(first.level_bar.category_filter, "Fitness")
    second = make_screen()
    assert _shown(second) == ["Run"]
    _level(second, "Categories")
    third = make_screen()
    assert third.level_bar.level == "categories"
    assert _shown(third) == ["Fitness", "Diet"]

    # The Category filter is still saved; its Category goes away.
    _level(third, "Projects")
    world.vps.db.conn.execute(
        "UPDATE project_boards SET annual_plan_element_id = NULL")
    world.vps.db.conn.execute("DELETE FROM vision_categories WHERE id = ?",
                              (world.cat["Fitness"],))
    world.vps.db.conn.commit()
    fourth = make_screen()
    assert fourth.level_bar.category_filter.get() == "All Categories"
    assert fourth.level_bar.subsegment_filter.get() == "Health"


def test_phb_m4e_no_planning_manager(make_screen):
    """The board still opens on its projects, with nothing to filter by."""
    screen = make_screen(vps_manager=None)
    assert screen.level_bar.level == "projects"
    assert "Run" in _shown(screen)
    assert _state(screen.level_bar.subsegment_filter) == "disabled"


@pytest.mark.parametrize("level, query, expected", [
    ("SubSegments", "hike", ["Health"]),       # the group's own vision text
    ("SubSegments", "filing", ["Work"]),       # a project it holds
    ("SubSegments", "swim", []),               # that project is not shown
    ("Categories", "about diet", ["Diet"]),
    ("Categories", "health", ["Fitness", "Diet"]),
    ("Projects", "filing", ["Filing"]),
])
def test_phb_m4f_search_per_level(screen, level, query, expected):
    _level(screen, level)
    screen.search_entry.insert(0, query)
    screen.perform_search()
    assert _shown(screen) == expected


def test_phb_m4f_opening_a_found_group_shows_its_contents(screen):
    _level(screen, "SubSegments")
    screen.search_entry.insert(0, "hike")
    screen.perform_search()
    _button(_card(screen, "Health"), "Open").invoke()
    assert _shown(screen) == ["Fitness", "Diet"]
    assert screen.search_entry.get() == ""


def test_phb_m4g_hidden_selection_clears(screen, world):
    screen.select_project(world.project["Filing"])
    _pick(screen.level_bar.subsegment_filter, "Health")
    assert screen.selected_board_id != world.project["Filing"]
    assert screen.detail_title.cget("text") != "Filing"
    _pick(screen.level_bar.subsegment_filter, "All SubSegments")
    screen.select_project(world.project["Filing"])
    _pick(screen.level_bar.category_filter, "Fitness")
    assert screen.selected_board_id == world.project["Run"]


# ------------------------------------------------------------------ M5: cards

def test_phb_m5a_card_fields(screen, world):
    _level(screen, "SubSegments")
    assert _texts(_card(screen, "Health"))[:6] == [
        "1", world.segment, "Health", "2 projects", "Stay well", "Hike at 80"]
    # No description or vision text: straight on to the buttons.
    assert _texts(_card(screen, "Work"))[:5] == [
        "2", world.segment, "Work", "1 project", "Open"]
    _level(screen, "Categories")
    assert _texts(_card(screen, "Admin"))[:5] == [
        "3", "Work", "Admin", "1 project", "about Admin"]


@pytest.mark.parametrize("color", [
    "#FFFFFF", "#000000", "#777777", "#FACC15", "#0000FF", "#0X1234", None])
@pytest.mark.parametrize("active", [0, 1])
def test_phb_m5b_dimmed_contrast(screen, world, color, active):
    group = {"id": "g", "name": "G", "segment_name": "S", "color_hex": color,
             "project_count": active, "active_project_count": active,
             "description": "words", "vision_text": "more"}
    card = screen._create_group_card(screen.cards_frame, group)
    fill = card.cget("fg_color")
    labels = _all(card, ctk.CTkLabel)[1:]  # the rank badge has its own fill
    assert len(labels) == 5
    for label in labels:
        assert contrast_ratio(fill, label.cget("text_color")) >= 4.5
    assert ("0 projects, none active" in _texts(card)) is (active == 0)
    if color == "#FACC15":
        assert (fill == color) is (active == 1), "only the empty one is faded"


def test_phb_m5c_panel_contents(screen, world):
    second = world.dbm.create_project_board(ProjectBoard(
        title="Climb", annual_plan_element_id=world.ape["Fitness"]))
    world.dbm.set_project_board_order(
        [second, world.project["Swim"], world.project["Run"]])
    _level(screen, "Categories")
    screen.select_group(world.cat["Fitness"])

    def rows():
        return [t for t in _texts(screen.items_frame) if t in (
            "Climb", "Run", "Swim (pending)", "No project", "Buy shoes",
            "Old race  •  completed", "Stretch", "Sort mail")]
    assert rows() == ["Climb", "Run", "Buy shoes", "No project", "Stretch"]
    assert "1 shown • 1 hidden" in _texts(screen.items_frame)

    completed = next(b for b in _all(screen.items_frame, ctk.CTkCheckBox)
                     if b.cget("text") == "Completed")
    completed.toggle()
    assert rows() == ["Climb", "Run", "Buy shoes", "Old race  •  completed",
                      "No project", "Stretch"]
    screen.show_pending_var.set(True)
    screen.refresh()
    assert rows()[:3] == ["Climb", "Swim (pending)", "Run"], "by rank"


def test_phb_m5d_panel_actions(screen, world, monkeypatch):
    _level(screen, "SubSegments")
    edited = []
    monkeypatch.setattr(screen, "edit_item", edited.append)
    _button(screen.items_frame, "Edit").invoke()
    assert edited == [world.item["Buy shoes"]]
    _button(screen.items_frame, "Complete").invoke()
    assert world.dbm.get_action_item(world.item["Buy shoes"]).status == "completed"
    assert "Buy shoes" not in _texts(screen.items_frame)

    # The second project: the first would be selected without being asked for.
    starter = f"{world.segment}|Health|Diet"
    assert [t for t in _texts(screen.items_frame)
            if t in ("Run", starter)] == ["Run", starter]
    _button(screen.items_frame, "Open", 1).invoke()
    assert screen.level_bar.level == "projects"
    assert screen.detail_title.cget("text") == starter
    assert len(_shown(screen)) == 2


def _dialog(screen):
    return _all(screen, ctk.CTkToplevel)[-1]


def _fill_and_save(dialog, name, vision="new vision"):
    entry = _all(dialog, ctk.CTkEntry)[0]
    entry.delete(0, "end")
    entry.insert(0, name)
    box = _all(dialog, ctk.CTkTextbox)[0]
    box.delete("1.0", "end")
    box.insert("1.0", vision)
    _button(dialog, "Save").invoke()


@pytest.mark.parametrize("level, old", [
    ("SubSegments", "Health"), ("Categories", "Fitness")])
def test_phb_m5e_edit_and_rename(screen, level, old):
    _level(screen, level)
    count = next(g["project_count"] for g in screen.group_rows if g["name"] == old)
    _pencil(screen, _card(screen, old)).invoke()
    _fill_and_save(_dialog(screen), "Renamed")
    group = next(g for g in screen.group_rows if g["name"] == "Renamed")
    assert group["vision_text"] == "new vision"
    assert group["project_count"] == count >= 1
    assert old not in _shown(screen)


@pytest.mark.parametrize("level", ["SubSegments", "Categories"])
def test_phb_m5e_same_pencil_as_projects(screen, level):
    def look():
        pencil = _pencil(screen, next(iter(screen._card_frames.values())))
        return {option: pencil.cget(option) for option in (
            "text", "image", "width", "height", "fg_color", "hover_color",
            "text_color", "border_width")}
    _level(screen, "Projects")
    project = look()
    assert project["image"] is not None
    _level(screen, level)
    assert look() == project


def test_phb_m5e_add_from_the_board(screen, world):
    _level(screen, "SubSegments")
    screen.level_bar.btn_new.invoke()
    _fill_and_save(_dialog(screen), "Home")
    assert _shown(screen) == ["Health", "Work", "Home"]

    _button(_card(screen, "Work"), "Open").invoke()
    screen.level_bar.btn_new.invoke()
    _fill_and_save(_dialog(screen), "Travel")
    assert _shown(screen) == ["Admin", "Travel"], "it starts in the filtered one"
    travel = screen.group_rows[1]["id"]
    assert world.dbm.get_default_ape_for_category(travel)


def test_phb_m5f_delete_on_the_board(screen, world, monkeypatch):
    questions = []
    answers = iter([False, True])

    def ask(_title, message, **_kw):
        questions.append(message)
        return next(answers)
    monkeypatch.setattr(taxonomy_dialogs.messagebox, "askyesno", ask)
    _level(screen, "Categories")
    for expected in (["Fitness", "Diet", "Admin"], ["Fitness", "Admin"]):
        _button(_card(screen, "Diet"), screen.ICON_DELETE).invoke()
        assert _shown(screen) == expected
    assert f"{YEAR}: {world.segment}|Health|Diet" in questions[0]
    assert "starter" in questions[0]

    _button(_card(screen, "Fitness"), screen.ICON_DELETE).invoke()
    assert len(questions) == 2, "a refused delete does not ask"
    screen.update_idletasks()
    one_line = screen.status_label.winfo_reqheight()
    screen.set_status("Cannot delete Fitness. " + "A long project title, " * 20, "error")
    screen.update_idletasks()
    assert screen.status_label.winfo_reqheight() > one_line, "a long refusal wraps"
    _button(_card(screen, "Fitness"), screen.ICON_DELETE).invoke()
    assert "Run" in screen.status_label.cget("text")
    assert "Fitness" in _shown(screen)


@pytest.mark.parametrize("level, table", [
    ("SubSegments", "vision_subsegments"), ("Categories", "vision_categories")])
def test_phb_m5g_drag_groups(screen, world, monkeypatch, level, table):
    _level(screen, level)
    first, last = screen.group_rows[0]["id"], screen.group_rows[-1]["id"]
    monkeypatch.setattr(screen, "_board_id_at_pointer", lambda: last)
    screen._on_card_press(SimpleNamespace(x_root=0, y_root=0), first)
    screen._on_card_release(SimpleNamespace(x_root=90, y_root=0), first)
    assert screen.group_rows[-1]["id"] == first
    stored = [r["id"] for r in world.vps.db.conn.execute(
        f"SELECT id FROM {table} ORDER BY display_order")]
    assert stored == [r["id"] for r in screen.group_rows]


# ------------------------------------------------------ M6: existing behaviour

def test_phb_m6a_existing_controls_kept(screen):
    present = _texts(screen) + [
        b.cget("text") for b in _all(screen, ctk.CTkCheckBox)]
    for text in ("+ New Project", "Refresh", "Show Pending", "Show Complete",
                 "Show Canceled", "Note Size", "Compact Height", "Search",
                 "Clear", "Project Items", "Bulk Edit"):
        assert text in present, text
    screen.show_pending_var.set(True)
    screen.refresh()
    assert "Swim" in _shown(screen)
    run, filing = (screen.board_rows[0]["id"], screen.board_rows[1]["id"])
    screen._reorder_cards(run, filing)
    assert [r["id"] for r in screen.board_rows][:2] == [filing, run]


def test_phb_m6b_new_project_default(screen, world, monkeypatch):
    conn = world.vps.db.conn
    asked = []

    class Dialog:
        def __init__(self, _parent, _db, _board=None, default_ape_id=None):
            asked.append(default_ape_id)
            self.result = None
    monkeypatch.setattr(project_boards, "ProjectBoardEditorDialog", Dialog)
    monkeypatch.setattr(screen, "wait_window", lambda _dialog: None)

    screen.add_project()
    _pick(screen.level_bar.category_filter, "Admin")
    screen.add_project()
    assert asked == [None, world.ape["Admin"]]

    pick = world.dbm.get_default_ape_for_category
    other = world.ape["Fitness"]
    conn.execute(
        "UPDATE annual_plan_elements SET year = ?, vision_element_id = "
        "(SELECT vision_element_id FROM annual_plan_elements WHERE id = ?) "
        "WHERE id = ?", (YEAR + 1, world.ape["Admin"], other))
    assert pick(world.cat["Admin"]) == world.ape["Admin"], "this year first"
    conn.execute("UPDATE annual_plan_elements SET year = ? WHERE id = ?",
                 (YEAR - 1, world.ape["Admin"]))
    assert pick(world.cat["Admin"]) == other, "else the latest"
    assert pick(world.cat["Fitness"]) is None


def test_phb_m6b_one_new_button(screen, monkeypatch):
    """One button, in one place, adds what the level shows."""
    added = []
    monkeypatch.setattr(screen, "add_project", lambda: added.append("project"))
    monkeypatch.setattr(screen, "add_group",
                        lambda: added.append(screen.level_bar.level))
    places = []
    for level in ("Projects", "Categories", "SubSegments"):
        _level(screen, level)
        [button] = [b for b in _all(screen, ctk.CTkButton)
                    if b.cget("text").startswith("+ New ")]
        places.append(button.grid_info())
        button.invoke()
    assert added == ["project", "categories", "subsegments"]
    assert places[0] == places[1] == places[2]


def test_phb_m6b_a_category_without_a_plan_is_refused(screen, world, monkeypatch):
    """The editor would have filed the project in an unrelated Category."""
    world.vps.add_category(world.segment, "Work", "NoPlan", create_plan=False)
    screen.refresh()
    opened = []
    monkeypatch.setattr(project_boards, "ProjectBoardEditorDialog",
                        lambda *a, **k: opened.append(a) or SimpleNamespace(result=None))
    monkeypatch.setattr(screen, "wait_window", lambda _dialog: None)
    _pick(screen.level_bar.category_filter, "NoPlan")
    screen.add_project()
    assert opened == []
    assert "NoPlan has no plan element" in screen.status_label.cget("text")

    _pick(screen.level_bar.category_filter, "Admin")
    screen.add_project()
    assert len(opened) == 1
    assert screen.status_label.cget("text") == ""


def test_phb_m6b_the_editor_uses_the_default(screen, world):
    dialog = project_boards.ProjectBoardEditorDialog(
        screen, world.dbm, default_ape_id=world.ape["Admin"])
    assert dialog.ape_label_to_id[dialog.ape_var.get()] == world.ape["Admin"]


def test_phb_m6b_a_hidden_new_project_is_reported(screen, world, monkeypatch):
    class Dialog:
        def __init__(self, *_args, **_kwargs):
            self.result = ProjectBoard(
                title="Elsewhere", annual_plan_element_id=world.ape["Fitness"])
    monkeypatch.setattr(project_boards, "ProjectBoardEditorDialog", Dialog)
    monkeypatch.setattr(screen, "wait_window", lambda _dialog: None)
    _pick(screen.level_bar.subsegment_filter, "Work")
    screen.add_project()
    assert "Elsewhere" in screen.status_label.cget("text")


# ------------------------------------------- M8: changing where things belong

def _save_dialog(screen):
    """Press Save in the open dialog."""
    _button(_all(screen, ctk.CTkToplevel)[-1], "Save").invoke()


def test_phb_m8h_a_category_moved_out_of_view(screen, world):
    """It vanishes from a filtered board, so the notice line says why."""
    _level(screen, "Categories")
    _pick(screen.level_bar.subsegment_filter, "Health")
    screen.edit_group(world.cat["Diet"])
    _save_dialog(screen)
    assert "Diet" in _shown(screen)
    assert screen.status_label.cget("text") == ""

    screen.edit_group(world.cat["Diet"])
    subsegments = _all(_all(screen, ctk.CTkToplevel)[-1], ctk.CTkComboBox)[1]
    _pick(subsegments, "Work")
    _save_dialog(screen)
    assert _shown(screen) == ["Fitness"]
    assert "filter or search hides it" in screen.status_label.cget("text")

    _pick(screen.level_bar.subsegment_filter, "Work")
    assert set(_shown(screen)) == {"Admin", "Diet"}


def _editor(screen, world, title=None, **kwargs):
    board = title and world.dbm.get_project_board(world.project[title])
    return project_boards.ProjectBoardEditorDialog(
        screen, world.dbm, board or None, **kwargs)


def _lineage(dialog):
    """What the SubSegment, Category and plan element dropdowns say."""
    return (dialog.lineage.subsegment_combo.get(),
            dialog.lineage.category_combo.get(),
            dialog.ape_label_to_id.get(dialog.ape_combo.get()))


def test_phb_m8d_categories_follow_the_subsegment(screen, world):
    w = world
    dialog = _editor(screen, w, "Filing")
    picker = dialog.lineage
    health, work = f"{w.segment} / Health", f"{w.segment} / Work"
    assert picker.subsegment_combo.cget("values") == [health, work]
    assert _lineage(dialog) == (work, "Admin", w.ape["Admin"])
    assert picker.category_combo.cget("values") == ["Admin"]

    # Several Categories: the user has to say which.
    _pick(picker.subsegment_combo, health)
    assert picker.category_combo.cget("values") == ["Diet", "Fitness"]
    assert _lineage(dialog) == (health, "", None)
    dialog.save()
    assert dialog.result is None
    assert dialog.status_label.cget("text") == "Choose a Category before saving."
    _pick(picker.category_combo, "Diet")
    assert _lineage(dialog) == (health, "Diet", w.ape["Diet"])

    # The Category alone, then a SubSegment with only one.
    _pick(picker.category_combo, "Fitness")
    assert _lineage(dialog) == (health, "Fitness", w.ape["Fitness"])
    _pick(picker.subsegment_combo, work)
    assert _lineage(dialog) == (work, "Admin", w.ape["Admin"])
    dialog.save()
    assert dialog.result.annual_plan_element_id == w.ape["Admin"]


def _plan_for(world, category, year):
    element = world.vps.db.conn.execute(
        "SELECT id FROM vision_elements WHERE category_id = ?",
        (world.cat[category],)).fetchone()["id"]
    return world.vps.create_annual_records_from_vision_element(
        year, element, ensure_project_board=False)["annual_plan_element_id"]


def test_phb_m8e_the_three_dropdowns_agree(screen, world):
    w = world
    health, work = f"{w.segment} / Health", f"{w.segment} / Work"
    admin_next = _plan_for(w, "Admin", YEAR + 1)
    fitness_next = _plan_for(w, "Fitness", YEAR + 1)
    dialog = _editor(screen, w, "Run")
    labels = {v: k for k, v in dialog.ape_label_to_id.items()}
    picker = dialog.lineage

    # This year's project stays in this year, though a later plan exists.
    _pick(picker.subsegment_combo, work)
    assert _lineage(dialog) == (work, "Admin", w.ape["Admin"])

    # Picking a plan element moves the dropdowns and the year.
    _pick(dialog.ape_combo, labels[fitness_next])
    assert _lineage(dialog) == (health, "Fitness", fitness_next)
    # Diet has no plan next year, so this year's; Admin has, so next year's.
    _pick(picker.category_combo, "Diet")
    assert _lineage(dialog) == (health, "Diet", w.ape["Diet"])
    _pick(picker.subsegment_combo, work)
    assert _lineage(dialog) == (work, "Admin", admin_next)

    # Typing nonsense is still refused with the message it always had.
    dialog.ape_combo.set("nonsense")
    dialog.save()
    assert dialog.result is None
    assert "valid Annual Plan Element" in dialog.status_label.cget("text")


def test_phb_m8e_a_new_project_uses_this_year(screen, world):
    later = _plan_for(world, "Admin", YEAR + 1)
    dialog = _editor(screen, world, default_ape_id=later)
    assert _lineage(dialog)[2] == later
    _pick(dialog.lineage.category_combo, "Admin")
    assert _lineage(dialog)[2] == world.ape["Admin"]


def test_phb_m8f_a_category_without_a_plan_is_refused(screen, world):
    world.vps.add_category(world.segment, "Work", "NoPlan", create_plan=False)
    world.vps.add_subsegment(world.segment, "Empty")
    dialog = _editor(screen, world, "Filing")
    picker = dialog.lineage
    _pick(picker.category_combo, "NoPlan")
    assert _lineage(dialog)[1:] == ("NoPlan", None)
    dialog.save()
    assert dialog.result is None
    assert "NoPlan has no plan element" in dialog.status_label.cget("text")

    _pick(picker.subsegment_combo, f"{world.segment} / Empty")
    assert picker.category_combo.cget("values") == []
    dialog.save()
    assert dialog.result is None


def test_phb_m8h_a_project_moved_out_of_view(screen, world, monkeypatch):
    def choose(category):
        def wait(dialog):
            _pick(dialog.lineage.category_combo, category)
            dialog.save()
        monkeypatch.setattr(screen, "wait_window", wait)

    _level(screen, "Projects")
    _pick(screen.level_bar.subsegment_filter, "Health")
    _pick(screen.level_bar.category_filter, "Fitness")
    choose("Fitness")
    screen.edit_project(world.project["Run"])
    assert screen.status_label.cget("text") == ""
    choose("Diet")
    screen.edit_project(world.project["Run"])
    assert "Run" not in _shown(screen)
    assert "Saved 'Run'. The current filters" in screen.status_label.cget("text")
    _pick(screen.level_bar.category_filter, "Diet")
    assert "Run" in _shown(screen)


def test_phb_m8g_the_notice_counts_tasks_left_behind(screen, world, monkeypatch):
    def add(title, **fields):
        item_id = world.dbm.create_action_item(ActionItem(
            who="me", title=title, annual_plan_element_id=world.ape["Fitness"],
            **fields))
        world.dbm.link_action_item_to_project_board(world.project["Run"], item_id)
        return item_id
    # Inside this year, so the task keeps the fixture's plan element.
    monday = date(YEAR, 6, 15)
    monday -= timedelta(days=monday.weekday())
    week = add("Week", item_type="week", start_date=monday.isoformat(),
               due_date=(monday + timedelta(days=6)).isoformat())
    add("Planned", weekly_tactic_id=week,
        start_date=(monday + timedelta(days=1)).isoformat())

    def wait(dialog):
        _pick(dialog.lineage.category_combo, "Diet")
        dialog.save()
    monkeypatch.setattr(screen, "wait_window", wait)
    _level(screen, "Projects")
    screen.edit_project(world.project["Run"])
    assert screen.status_label.cget("text") == (
        "Saved 'Run'. Action items kept in their Weekly Tactic's Category: 1.")
