import tkinter as tk
from unittest.mock import MagicMock

from core.cloud_sync_ui import (
    apply_cloud_deductions,
    show_batch_deduction_panel,
    show_cloud_history_dialog,
    toggle_ignore_cloud_jobs,
)
from core.colors import NAME_TO_HEX
from core.ha_mqtt import build_ha_mqtt_payload
from core.logging_config import setup_logging
from core.utils import COLOR_MAP


def _make_mock_app(tmp_path):
    app = MagicMock()
    app.inventory = [
        {
            "id": 1,
            "brand": "Bambu",
            "material": "PLA",
            "color": "Weiß",
            "type": "AMS 1",
            "loc_id": "1",
            "weight_gross": 1000.0,
            "spool_id": 1,
            "price": 20.0,
            "capacity": 1000.0,
        },
        {
            "id": 2,
            "brand": "eSUN",
            "material": "PETG",
            "color": "Schwarz",
            "type": "AMS 1",
            "loc_id": "2",
            "weight_gross": 800.0,
            "spool_id": 1,
            "price": 25.0,
            "capacity": 1000.0,
        },
    ]
    app.spools = [{"id": 1, "name": "Bambu Reusable", "weight": 250}]
    app.settings = {
        "kwh_price": 0.30,
        "printer_watts": 150,
        "wear_per_hour": 0.20,
        "profit_margin": 0,
        "custom_locs": "Filamenttrockner",
        "printers": [
            {"id": "p1", "name": "Drucker 1", "serial": "01S00A", "ams_ids": [1], "external_loc": ""}
        ],
        "deducted_cloud_jobs": [],
        "ignored_cloud_jobs": ["j2"],
    }
    app.data_manager = MagicMock()
    app.data_manager.base_dir = str(tmp_path)
    return app


def test_apply_cloud_deductions_multi_job_batch(tmp_path):
    app = _make_mock_app(tmp_path)

    job1 = {
        "id": "j1",
        "name": "Cryptex Ring",
        "weight": 33.2,
        "date": "2026-12-07 22:16:37",
        "duration_h": 1.0,
        "mapping": [{"ams": 0, "weight": 33.2}],
    }
    job2 = {
        "id": "j2",
        "name": "Encoder Rings",
        "weight": 15.7,
        "date": "2026-12-07 19:02:31",
        "duration_h": 0.5,
        "mapping": [{"ams": 0, "weight": 10.0}, {"ams": 1, "weight": 5.7}],
    }

    summary = apply_cloud_deductions(
        app,
        [
            {"job": job1, "printer": app.settings["printers"][0], "entries": [("1", 33.2)]},
            {"job": job2, "printer": app.settings["printers"][0], "entries": [("1", 10.0), ("2", 5.7)]},
        ],
    )

    assert summary["jobs_count"] == 2
    assert summary["total_deducted"] == 48.9
    assert summary["total_cost"] > 0

    # Spool weights updated accurately
    assert app.inventory[0]["weight_gross"] == 956.8
    assert app.inventory[1]["weight_gross"] == 794.3

    # History entries appended per job
    assert len(app.inventory[0]["history"]) == 2
    assert len(app.inventory[1]["history"]) == 1
    assert app.inventory[0]["history"][0]["action"] == "Cloud: Cryptex Ring"

    # Both job IDs marked deducted, j2 removed from ignored
    assert "j1" in app.settings["deducted_cloud_jobs"]
    assert "j2" in app.settings["deducted_cloud_jobs"]
    assert "j2" not in app.settings["ignored_cloud_jobs"]

    # Saved once in batch, not N times
    assert app.data_manager.save_inventory.call_count == 1
    assert app.data_manager.save_settings.call_count == 1
    assert app._push_undo_snapshot.call_count == 1
    assert app.log_consumption.call_count == 2


def test_toggle_ignore_cloud_jobs_multi_select(tmp_path):
    app = _make_mock_app(tmp_path)
    app.settings["deducted_cloud_jobs"] = ["j1"]
    app.settings["ignored_cloud_jobs"] = ["j2"]

    # Mixed selection (j1 open/deducted + j2 ignored + j3 open) -> marks ALL as ignored
    now_ignored = toggle_ignore_cloud_jobs(app, ["j1", "j2", "j3"])
    assert now_ignored is True
    assert set(app.settings["ignored_cloud_jobs"]) == {"j1", "j2", "j3"}
    assert "j1" not in app.settings["deducted_cloud_jobs"]

    # All already ignored -> un-ignores ALL
    now_ignored = toggle_ignore_cloud_jobs(app, ["j1", "j2", "j3"])
    assert now_ignored is False
    assert app.settings["ignored_cloud_jobs"] == []


def test_cloud_history_and_batch_panel_ui(tk_root, tmp_path):
    app = _make_mock_app(tmp_path)
    app.root = tk_root
    app.settings["deducted_cloud_jobs"] = ["j_done"]

    jobs = [
        {"id": "j_done", "name": "Already Done", "weight": 5.0, "date": "2026-12-08 07:00:00", "mapping": [{"ams": 0, "weight": 5.0}]},
        {"id": "j_open1", "name": "Open Job 1", "weight": 20.0, "date": "2026-12-07 20:00:00", "mapping": [{"ams": 0, "weight": 20.0}]},
        {"id": "j_open2", "name": "Open Job 2", "weight": 15.0, "date": "2026-12-07 18:00:00", "mapping": [{"ams": 1, "weight": 15.0}]},
    ]

    win = show_cloud_history_dialog(app, jobs)
    try:
        show_batch_deduction_panel(app, jobs, win, None)
        win.update_idletasks()
        assert win.side_panel.winfo_manager() == "pack"
    finally:
        win.destroy()


def test_ha_mqtt_payload_builder():
    inventory = [
        {"id": 1, "brand": "Bambu", "material": "PLA", "color": "Rot", "type": "AMS 1", "loc_id": "1", "weight_gross": 310, "spool_id": 1},
        {"id": 2, "brand": "eSUN", "material": "PETG", "color": "Blau", "type": "LAGER", "loc_id": "-", "weight_gross": 800, "spool_id": 1},
        {"id": 3, "brand": "Old", "material": "PLA", "color": "Grau", "type": "VERBRAUCHT", "loc_id": "-", "weight_gross": 250, "spool_id": 1},
    ]
    spools = [{"id": 1, "weight": 250}]

    payload = build_ha_mqtt_payload(inventory, spools)
    assert payload["total_spools"] == 2
    assert payload["total_weight_g"] == 610
    assert payload["low_spools_count"] == 1
    assert payload["low_spools"][0]["id"] == 1
    assert "AMS_1_Slot_1" in payload["ams"]
    assert payload["ams"]["AMS_1_Slot_1"]["net"] == 60


def test_unified_color_map_and_logging(tmp_path):
    assert COLOR_MAP is NAME_TO_HEX
    logger = setup_logging(str(tmp_path))
    assert logger.name == "vibespool"
