import datetime
import json
import os
import zipfile
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from core.backup import create_backup_zip, run_daily_auto_backup, sanitize_settings_dict
from core.constants import DEFAULT_SETTINGS
from core.data_manager import DataManager
from core.statistics import StatisticsDialog


def test_ams_snapshot_caching_and_custom_db_path_consistency(tmp_path, monkeypatch):
    base_dir = tmp_path / "base"
    custom_db = tmp_path / "custom_db"
    base_dir.mkdir()
    custom_db.mkdir()
    (base_dir / "settings.json").write_text(
        json.dumps({"custom_db_path": str(custom_db)}), encoding="utf-8"
    )
    monkeypatch.chdir(base_dir)

    dm = DataManager(DEFAULT_SETTINGS)
    assert dm.snapshots_file == os.path.join(str(custom_db), "ams_snapshots.json")

    inv = [
        {"id": 1, "brand": "Bambu", "type": "AMS 1", "loc_id": "1", "weight_gross": 1000.0},
    ]
    dm.save_inventory(inv)
    assert (custom_db / "ams_snapshots.json").exists()
    assert not (base_dir / "ams_snapshots.json").exists()

    # Subsequent save with ONLY weight change -> must NOT rewrite ams_snapshots.json or re-read it from disk
    inv[0]["weight_gross"] = 950.0
    with patch("core.data_manager.save_json") as mock_save:
        dm.save_inventory(inv)
        saved_paths = [call.args[0] for call in mock_save.call_args_list]
        assert dm.data_file in saved_paths
        assert dm.snapshots_file not in saved_paths


def test_statistics_dialog_preserves_active_tab_and_widgets_without_rebuild(tk_root):
    app = MagicMock()
    app.spools = []
    app.settings = {"theme": "dark", "use_projects": False}
    app.inventory = [
        {
            "id": 1,
            "brand": "Bambu",
            "material": "PLA",
            "color": "Rot",
            "price": 20.0,
            "capacity": 1000.0,
            "type": "LAGER",
            "weight_gross": 1000,
            "empty_weight": 200,
            "history": [],
        },
        {
            "id": 2,
            "brand": "eSUN",
            "material": "PETG",
            "color": "Blau",
            "price": 25.0,
            "capacity": 1000.0,
            "type": "LAGER",
            "weight_gross": 900,
            "empty_weight": 200,
            "history": [],
        },
    ]
    app.data_manager = MagicMock()

    dlg = StatisticsDialog(tk_root, app.inventory, app)
    try:
        notebook_before = dlg.breakdown_notebook
        # Switch to Tab 2 ("Farbe")
        dlg.breakdown_notebook.select(2)
        assert dlg.breakdown_notebook.index("current") == 2

        # Trigger filter change & build_ui (as filament_gui.refresh_table does)
        dlg.filter_brand.set("Bambu")
        dlg.build_ui()

        # Notebook must NOT have been destroyed/recreated and active tab must remain 2!
        assert dlg.breakdown_notebook is notebook_before
        assert dlg.breakdown_notebook.index("current") == 2
        assert dlg.lbl_kpi_spools.cget("text") == "1"
    finally:
        dlg.destroy()


def test_backup_exclude_secrets_sanitizes_only_zip_copy(tmp_path):
    base_dir = tmp_path / "base"
    base_dir.mkdir()
    secret_settings = {
        "theme": "dark",
        "bambu_access": "12345678",
        "bambu_cloud_password": "super_secret_pw",
        "bambu_cloud_access_token": "tok_live_abc",
        "mqtt_pass": "mqtt_pw",
        "printer_api_key": "klipper_key",
        "printers": [{"id": "p1", "name": "P1S", "access_code": "87654321", "ip": "192.168.1.5"}],
    }
    (base_dir / "settings.json").write_text(json.dumps(secret_settings), encoding="utf-8")
    (base_dir / "inventory.json").write_text("[]", encoding="utf-8")

    dm = SimpleNamespace(
        base_dir=str(base_dir),
        db_dir=str(base_dir),
        settings_file=str(base_dir / "settings.json"),
        data_file=str(base_dir / "inventory.json"),
        spools_file=str(base_dir / "spools.json"),
        jobs_file=str(base_dir / "print_jobs.json"),
        projects_file=str(base_dir / "projects.json"),
        snapshots_file=str(base_dir / "ams_snapshots.json"),
        get_images_dir=lambda: str(base_dir / "job_images"),
    )

    zip_safe = tmp_path / "safe.zip"
    create_backup_zip(dm, str(zip_safe), exclude_secrets=True)

    with zipfile.ZipFile(zip_safe, "r") as z:
        exported = json.loads(z.read("settings.json").decode("utf-8"))

    assert exported["theme"] == "dark"
    assert exported["bambu_access"] == ""
    assert exported["bambu_cloud_password"] == ""
    assert exported["bambu_cloud_access_token"] == ""
    assert exported["mqtt_pass"] == ""
    assert exported["printer_api_key"] == ""
    assert exported["printers"][0]["access_code"] == ""
    assert exported["printers"][0]["ip"] == "192.168.1.5"

    # Original settings.json on disk must remain untouched!
    live_settings = json.loads((base_dir / "settings.json").read_text(encoding="utf-8"))
    assert live_settings["bambu_cloud_password"] == "super_secret_pw"
    assert live_settings["printers"][0]["access_code"] == "87654321"


def test_daily_rolling_auto_backup_creates_once_per_day_and_prunes(tmp_path):
    db_dir = tmp_path / "db"
    db_dir.mkdir()
    (db_dir / "inventory.json").write_text(json.dumps([{"id": 1}]), encoding="utf-8")
    (db_dir / "settings.json").write_text(json.dumps({"theme": "dark"}), encoding="utf-8")

    dm = SimpleNamespace(
        base_dir=str(db_dir),
        db_dir=str(db_dir),
        settings_file=str(db_dir / "settings.json"),
        data_file=str(db_dir / "inventory.json"),
        spools_file=str(db_dir / "spools.json"),
        jobs_file=str(db_dir / "print_jobs.json"),
        projects_file=str(db_dir / "projects.json"),
        snapshots_file=str(db_dir / "ams_snapshots.json"),
        get_images_dir=lambda: str(db_dir / "job_images"),
    )

    start_day = datetime.date(2026, 12, 1)
    for offset in range(10):
        day = start_day + datetime.timedelta(days=offset)
        created = run_daily_auto_backup(dm, keep_days=5, backup_date=day)
        assert created is not None

    # Running again for the same day must be a no-op
    assert run_daily_auto_backup(dm, keep_days=5, backup_date=start_day + datetime.timedelta(days=9)) is None

    backups = sorted(os.listdir(db_dir / "backups"))
    assert len(backups) == 5
    assert backups == [
        "VibeSpool_AutoBackup_2026-12-06.zip",
        "VibeSpool_AutoBackup_2026-12-07.zip",
        "VibeSpool_AutoBackup_2026-12-08.zip",
        "VibeSpool_AutoBackup_2026-12-09.zip",
        "VibeSpool_AutoBackup_2026-12-10.zip",
    ]
