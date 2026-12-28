"""The SubSegment / Category dialogs and delete, as Vision Planning uses them.

Spec: docs/spec_2026-12-25_project_hierarchy_boards.md
"""

from types import SimpleNamespace

import pytest

from src.getmoredone.models import ProjectBoard
from src.getmoredone.vps_manager import VPSManager

ctk = pytest.importorskip("customtkinter")

from src.getmoredone.screens import taxonomy_dialogs  # noqa: E402
from src.getmoredone.screens.vision_segments import VisionSegmentsScreen  # noqa: E402


@pytest.fixture
def vps(tmp_path):
    manager = VPSManager(str(tmp_path / "taxonomy_dialogs.db"))
    yield manager
    manager.close()


@pytest.fixture
def segment(vps):
    return vps.get_vision_segments_admin()[0]["name"]


@pytest.fixture
def screen(vps, segment):
    try:
        root = ctk.CTk()
    except Exception as exc:  # pragma: no cover - headless CI guard
        pytest.skip(f"No GUI display available: {exc}")
    root.withdraw()
    panel = VisionSegmentsScreen(root, vps, SimpleNamespace(vps_manager=vps))
    yield panel
    root.destroy()


@pytest.fixture
def asked(monkeypatch):
    """Answer the delete question, and keep what it said."""
    box = SimpleNamespace(answer=True, questions=[])

    def askyesno(title, message, **_kwargs):
        box.questions.append(message)
        return box.answer
    monkeypatch.setattr(taxonomy_dialogs.messagebox, "askyesno", askyesno)
    return box


def _all(widget, kind):
    found = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found.extend(_all(child, kind))
    return found


def _dialog(screen):
    open_dialogs = _all(screen, ctk.CTkToplevel)
    return open_dialogs[-1] if open_dialogs else None


def _save(dialog, name):
    """Type a name and press Save."""
    entry = _all(dialog, ctk.CTkEntry)[0]
    entry.delete(0, "end")
    entry.insert(0, name)
    next(b for b in _all(dialog, ctk.CTkButton) if b.cget("text") == "Save").invoke()


def _texts(widget):
    return [label.cget("text") for label in _all(widget, ctk.CTkLabel)]


def test_phb_m3g_dialog_shows_the_duplicate_refusal(screen, vps, segment):
    vps.add_subsegment(segment, "Health", "#112233", "keep me")
    vps.add_category(segment, "Health", "Fitness", create_plan=False)

    for open_new, name in ((screen.new_subsegment, "health"),
                           (screen.new_category, "fitness")):
        open_new()
        dialog = _dialog(screen)
        _save(dialog, name)
        assert any("already exists" in text for text in _texts(dialog))
        dialog.destroy()

    assert [s["description"] for s in vps.get_subsegment_groups()] == ["keep me"]


def test_phb_m3f_dialog_creates_the_plan_only_when_asked(screen, vps, segment):
    """Vision Planning adds a Category alone; the board adds its plan too."""
    vps.add_subsegment(segment, "Health")

    screen.new_category()
    _save(_dialog(screen), "By hand")
    saved = []
    taxonomy_dialogs.open_category_dialog(
        screen, vps, None, on_saved=lambda: saved.append(1), create_plan=True,
        segment_name=segment, subsegment_name="Health")
    _save(_dialog(screen), "From board")

    assert _dialog(screen) is None
    assert saved == [1]
    plans = {g["name"]: len(vps.get_group_delete_plan(category_id=g["id"])["plan_elements"])
             for g in vps.get_category_groups()}
    assert plans == {"By hand": 0, "From board": 1}


def test_phb_m5e_dialog_edits_every_field(screen, vps, segment):
    vps.add_subsegment(segment, "Health")
    row = vps.get_subsegment_groups()[0]
    screen.edit_subsegment(row)
    dialog = _dialog(screen)
    name, description, color = _all(dialog, ctk.CTkEntry)
    for entry, text in ((description, "what"), (color, "#123456")):
        entry.delete(0, "end")
        entry.insert(0, text)
    _all(dialog, ctk.CTkTextbox)[0].insert("1.0", "why")
    _save(dialog, "Wellbeing")

    after = vps.get_subsegment_groups()[0]
    assert (after["id"], after["name"], after["description"],
            after["color_hex"], after["vision_text"]) == (
        row["id"], "Wellbeing", "what", "#123456", "why")


def test_phb_m5e_which_parents_can_be_chosen(screen, vps, segment):
    """An edit can move a Category within its Segment (M8.C), nothing else."""
    vps.add_subsegment(segment, "Health")
    vps.add_category(segment, "Health", "Fitness")

    def states(opener, row):
        opener(row)
        dialog = _dialog(screen)
        found = [c.cget("state") for c in _all(dialog, ctk.CTkComboBox)]
        dialog.destroy()
        return found

    sub, cat = vps.get_subsegment_groups()[0], vps.get_category_groups()[0]
    assert states(screen.edit_subsegment, None) == ["readonly"]
    assert states(screen.edit_subsegment, sub) == ["disabled"]
    assert states(screen.edit_category, None) == ["readonly", "readonly"]
    assert states(screen.edit_category, cat) == ["disabled", "readonly"]


def test_phb_m8c_the_editor_moves_a_category(screen, vps, segment):
    other = next(s["name"] for s in vps.get_vision_segments_admin()
                 if s["name"] != segment)
    vps.add_subsegment(segment, "Health")
    work = vps.add_subsegment(segment, "Work")
    vps.add_subsegment(other, "Away")
    category = vps.add_category(segment, "Health", "Fitness")
    vps.add_category(segment, "Work", "Admin")

    screen.edit_category(vps.get_vision_categories(segment, "Health")[0])
    dialog = _dialog(screen)
    _segment_box, subsegments = _all(dialog, ctk.CTkComboBox)
    assert subsegments.get() == "Health"
    assert subsegments.cget("values") == ["Health", "Work"]
    subsegments._dropdown_callback("Work")

    _save(dialog, "admin")
    assert any("already exists in Work" in text for text in _texts(dialog))
    _save(dialog, "Exercise")

    assert _dialog(screen) is None
    moved = next(g for g in vps.get_category_groups() if g["id"] == category)
    assert (moved["name"], moved["subsegment_id"]) == ("Exercise", work)


def test_phb_m3e_vision_planning_same_rule(screen, vps, segment, asked):
    """A refusal is shown on the notice line, without asking first."""
    vps.add_subsegment(segment, "Health")
    cat_id = vps.add_category(segment, "Health", "Fitness")
    ape = vps.get_group_delete_plan(category_id=cat_id)["plan_elements"][0]["id"]
    vps.db_manager.create_project_board(
        ProjectBoard(title="Marathon", annual_plan_element_id=ape))
    sub_id = vps.get_subsegment_groups()[0]["id"]

    for delete, group_id in ((screen.delete_category, cat_id),
                             (screen.delete_subsegment, sub_id)):
        screen.set_status("")
        delete({"id": group_id})
        assert "1 project: Marathon" in screen.status_label.cget("text")
    assert asked.questions == []
    assert len(vps.get_category_groups()) == 1


def test_phb_m5f_delete_confirmation(screen, vps, segment, asked):
    vps.add_subsegment(segment, "Health")
    cat_id = vps.add_category(segment, "Health", "Fitness")
    plan = vps.get_group_delete_plan(category_id=cat_id)["plan_elements"][0]
    vps.db.conn.execute("UPDATE vision_elements SET vision_text = 'run far'")
    vps.db.conn.commit()

    asked.answer = False
    screen.delete_category({"id": cat_id})
    assert len(vps.get_category_groups()) == 1
    assert len(vps.db_manager.get_project_boards()) == 1
    question = asked.questions[0]
    assert f"{plan['year']}: {segment}|Health|Fitness" in question
    assert "starter" in question
    assert "Vision Element text deleted with it" in question

    asked.answer = True
    screen.delete_category({"id": cat_id})
    assert vps.get_category_groups() == []
    assert vps.db_manager.get_project_boards() == []


def test_phb_m3e_unexpected_failure_is_reported(screen, vps, segment, asked, monkeypatch):
    vps.add_subsegment(segment, "Health")
    sub_id = vps.get_subsegment_groups()[0]["id"]

    def locked(_id):
        raise RuntimeError("database is locked")
    monkeypatch.setattr(vps, "delete_vision_subsegment", locked)
    screen.delete_subsegment({"id": sub_id})
    assert "database is locked" in screen.status_label.cget("text")
