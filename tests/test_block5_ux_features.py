from datetime import datetime, timedelta
from unittest.mock import MagicMock

from PIL import Image, ImageDraw, ImageFont

from core.drying import (
    check_finished_drying_timers,
    get_drying_status,
    get_recommended_drying,
    mark_spool_dried,
    start_drying_timer,
)
from core.label_creator import LabelCreatorDialog, _truncate_text, create_label_image
from core.shelf_visualizer import ShelfVisualizer


def test_drying_profiles_timer_and_moisture_status():
    assert get_recommended_drying("PETG") == (65, 6.0)
    assert get_recommended_drying("PA-CF") == (80, 8.0)

    now = datetime(2026, 12, 8, 10, 0)
    petg = {"id": 1, "material": "PETG", "type": "LAGER"}
    pla = {"id": 2, "material": "PLA", "type": "LAGER"}

    # Undried hygroscopic PETG recommends drying, undried PLA stays neutral
    assert get_drying_status(petg, now=now)["state"] == "due"
    assert get_drying_status(pla, now=now)["state"] == "unknown"

    # Start 6h drying timer
    end_dt, temp, hours = start_drying_timer(petg, hours=6.0, now=now)
    assert temp == 65
    assert hours == 6.0
    assert end_dt == datetime(2026, 12, 8, 16, 0)

    mid_status = get_drying_status(petg, now=now + timedelta(hours=2))
    assert mid_status["state"] == "drying"
    assert mid_status["remaining_minutes"] == 240

    # After 6h timer expires -> check_finished_drying_timers marks completed
    finished = check_finished_drying_timers([petg, pla], now=now + timedelta(hours=6, minutes=1))
    assert len(finished) == 1
    assert finished[0]["id"] == 1
    assert "drying_until" not in petg
    assert get_drying_status(petg, now=now + timedelta(days=2))["state"] == "fresh"

    # After 15 days (> 14-day PETG threshold) -> due again
    assert get_drying_status(petg, now=now + timedelta(days=15))["state"] == "due"

    # Manual mark dried resets to fresh
    mark_spool_dried(petg, now=now + timedelta(days=15))
    assert get_drying_status(petg, now=now + timedelta(days=15))["state"] == "fresh"


def test_label_creator_truncation_and_selective_preselection(tk_root):
    img = Image.new("RGB", (300, 100), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    long_text = "SehrLangerHerstellerNameMitSuperLangerFarbbezeichnungUndEffekt"
    truncated = _truncate_text(draw, long_text, font, max_width=80)
    assert truncated.endswith("…")
    assert len(truncated) < len(long_text)

    rendered = create_label_image(
        {"id": "1", "brand": long_text, "material": "PETG", "color": long_text, "subtype": "Glitzer/Sparkle"},
        width_mm=50,
        height_mm=25,
    )
    assert rendered.size == (500, 250)

    inventory = [
        {"id": 1, "brand": "Bambu", "material": "PLA", "color": "Rot", "type": "LAGER"},
        {"id": 2, "brand": "eSUN", "material": "PETG", "color": "Blau", "type": "LAGER"},
        {"id": 3, "brand": "Sunlu", "material": "TPU", "color": "Schwarz", "type": "LAGER"},
        {"id": 4, "brand": "Leer", "material": "PLA", "color": "Grau", "type": "VERBRAUCHT"},
    ]
    app = MagicMock()
    app.settings = {"label_width_mm": 80, "label_height_mm": 40}
    app.spools = []

    dlg = LabelCreatorDialog(tk_root, inventory, app_instance=app, preselected_ids=[1, 3])
    try:
        selected = dlg.get_selected_items()
        assert [s["id"] for s in selected] == [1, 3]
        assert "(2)" in dlg.btn_pdf_selected.cget("text")
    finally:
        dlg.destroy()


def test_bulk_actions_on_filament_app():
    from filament_gui import FilamentApp

    dummy = MagicMock(spec=FilamentApp)
    dummy.inventory = [
        {"id": 1, "brand": "Bambu", "material": "PETG", "type": "REGAL", "loc_id": "Fach 1 - Slot 1", "reorder": False},
        {"id": 2, "brand": "eSUN", "material": "PLA", "type": "AMS 1", "loc_id": "2", "reorder": True},
        {"id": 3, "brand": "Sunlu", "material": "TPU", "type": "REGAL", "loc_id": "Fach 2 - Slot 1", "reorder": False},
    ]
    dummy.tree = MagicMock()
    dummy.tree.selection.return_value = ("1", "2")
    dummy.data_manager = MagicMock()
    dummy._get_selected_items.side_effect = lambda: FilamentApp._get_selected_items(dummy)

    FilamentApp.bulk_send_to_storage(dummy)
    assert dummy.inventory[0]["type"] == "LAGER" and dummy.inventory[0]["loc_id"] == "-"
    assert dummy.inventory[1]["type"] == "LAGER" and dummy.inventory[1]["loc_id"] == "-"
    assert dummy.inventory[2]["type"] == "REGAL"
    assert dummy.data_manager.save_inventory.call_count == 1
    assert dummy._push_undo_snapshot.call_count == 1

    FilamentApp.bulk_mark_dried(dummy)
    assert "last_dried" in dummy.inventory[0]
    assert "last_dried" in dummy.inventory[1]
    assert "last_dried" not in dummy.inventory[2]

    # Mixed reorder (False, True) -> sets both to True
    FilamentApp.bulk_toggle_reorder(dummy)
    assert dummy.inventory[0]["reorder"] is True
    assert dummy.inventory[1]["reorder"] is True


def test_shelf_visualizer_tooltip_includes_drying_info(tk_root):
    app = MagicMock()
    app.settings = {"shelf_zoom": "Mittel", "shelves": "REGAL|1|1"}
    app.spools = []
    item = {
        "id": 7,
        "brand": "eSUN",
        "material": "PETG",
        "color": "Schwarz",
        "subtype": "Standard",
        "weight_gross": 900,
        "empty_weight": 200,
        "type": "REGAL",
        "loc_id": "Fach 1 - Slot 1",
    }
    mark_spool_dried(item)

    vis = ShelfVisualizer(tk_root, [item], app.settings, [], app)
    try:
        _, _, _, tooltip = vis._compute_slot_visuals("1", item, False, 70, 70)
        assert "Getrocknet am" in tooltip
    finally:
        vis.destroy()


def test_custom_drying_profiles_override_defaults_and_custom_materials():
    custom_profiles = {
        "PETG": {"temp": 70, "hours": 8.0, "interval_days": 5, "hygroscopic": True},
        "PLA": {"temp": 45, "hours": 3.0, "interval_days": 10, "hygroscopic": True},
        "CF-ABS": {"temp": 85, "hours": 6.5, "interval_days": 4, "hygroscopic": True},
    }

    assert get_recommended_drying("PETG", custom_profiles=custom_profiles) == (70, 8.0)
    assert get_recommended_drying("cf-abs", custom_profiles=custom_profiles) == (85, 6.5)

    now = datetime(2026, 12, 8, 10, 0)
    pla = {"id": 10, "material": "PLA", "type": "LAGER"}
    # With user's custom profile marking PLA as hygroscopic, undried PLA now recommends drying with 45°C / 3h
    status = get_drying_status(pla, now=now, custom_profiles=custom_profiles)
    assert status["state"] == "due"
    assert "45°C" in status["label"]
    assert "3h" in status["label"]

    # Timer uses user's custom default hours when hours=None
    end_dt, temp, hours = start_drying_timer(pla, hours=None, now=now, custom_profiles=custom_profiles)
    assert temp == 45
    assert hours == 3.0
    assert end_dt == datetime(2026, 12, 8, 13, 0)


def test_settings_dialog_drying_tab_persists_profiles(tk_root, tmp_path):
    from core.constants import DEFAULT_SETTINGS
    from core.data_manager import DataManager
    from core.settings_dialog import SettingsDialog

    dm = MagicMock(spec=DataManager)
    dm.load_all.return_value = ([], dict(DEFAULT_SETTINGS), [])
    saved_holder = {}

    dlg = SettingsDialog(tk_root, dm, on_save=lambda s: saved_holder.update(s))
    try:
        assert "PETG" in dlg.drying_profiles_edit
        dlg.drying_profiles_edit["PETG"] = {"temp": 68, "hours": 7.5, "interval_days": 12, "hygroscopic": True}
        dlg.do_save()
    finally:
        if dlg.winfo_exists():
            dlg.destroy()

    assert saved_holder["drying_profiles"]["PETG"] == {"temp": 68, "hours": 7.5, "interval_days": 12, "hygroscopic": True}
