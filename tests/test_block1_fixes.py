import http.client
import json
import os
import socket
import threading
import zipfile
from types import SimpleNamespace

import pytest

from core.backup import create_backup_zip, restore_backup_zip
from core.bambu_cloud import BambuCloudAPI
from core.printer_sync import (
    fetch_last_print_usage as real_fetch_last_print_usage,
    fetch_recent_jobs as real_fetch_recent_jobs,
)
from core.utils import save_json


def test_filament_gui_uses_real_printer_sync_functions():
    import filament_gui

    assert filament_gui.fetch_last_print_usage is real_fetch_last_print_usage
    assert filament_gui.fetch_recent_jobs is real_fetch_recent_jobs


def test_save_json_atomic_preserves_existing_file_on_error(tmp_path):
    target = tmp_path / "inventory.json"
    original = [{"id": 1, "brand": "Bambu"}]
    save_json(str(target), original)

    assert json.loads(target.read_text(encoding="utf-8")) == original

    # Attempt to save a non-serializable object -> original file must remain intact and no .tmp left behind
    save_json(str(target), {"bad": object()})

    assert json.loads(target.read_text(encoding="utf-8")) == original
    leftover_tmps = [p for p in tmp_path.iterdir() if p.suffix == ".tmp"]
    assert leftover_tmps == []


def test_backup_export_and_restore_with_projects_images_and_custom_db_path(tmp_path):
    base_dir = tmp_path / "base"
    custom_db = tmp_path / "cloud_drive_db"
    images_dir = custom_db / "job_images"
    base_dir.mkdir()
    images_dir.mkdir(parents=True)

    (base_dir / "settings.json").write_text(json.dumps({"custom_db_path": str(custom_db)}), encoding="utf-8")
    (base_dir / "history.json").write_text(json.dumps({"2026-12-08": 42.5}), encoding="utf-8")
    (base_dir / "ams_snapshots.json").write_text(json.dumps({"2026-12-08 08:00:00": {"AMS 1_1": "1"}}), encoding="utf-8")
    (custom_db / "inventory.json").write_text(json.dumps([{"id": 1, "brand": "eSUN"}]), encoding="utf-8")
    (custom_db / "spools.json").write_text(json.dumps([{"id": 1, "weight": 200}]), encoding="utf-8")
    (custom_db / "print_jobs.json").write_text(json.dumps([{"id": "j1", "title": "Benchy"}]), encoding="utf-8")
    (custom_db / "projects.json").write_text(json.dumps([{"id": "p1", "name": "Deko"}]), encoding="utf-8")
    (images_dir / "benchy.png").write_bytes(b"\x89PNG\r\nfakeimage")

    src_dm = SimpleNamespace(
        base_dir=str(base_dir),
        settings_file=str(base_dir / "settings.json"),
        data_file=str(custom_db / "inventory.json"),
        spools_file=str(custom_db / "spools.json"),
        jobs_file=str(custom_db / "print_jobs.json"),
        projects_file=str(custom_db / "projects.json"),
        get_images_dir=lambda: str(images_dir),
    )

    backup_zip = tmp_path / "VibeSpool_Backup.zip"
    create_backup_zip(src_dm, str(backup_zip))

    with zipfile.ZipFile(backup_zip, "r") as z:
        names = set(z.namelist())
        assert "inventory.json" in names
        assert "projects.json" in names
        assert "job_images/benchy.png" in names

    # Restore into a fresh target using a separate custom_db_path
    dst_base = tmp_path / "restore_base"
    dst_custom = tmp_path / "restore_custom"
    dst_images = dst_custom / "job_images"
    dst_base.mkdir()
    dst_custom.mkdir()

    dst_dm = SimpleNamespace(
        base_dir=str(dst_base),
        settings_file=str(dst_base / "settings.json"),
        data_file=str(dst_custom / "inventory.json"),
        spools_file=str(dst_custom / "spools.json"),
        jobs_file=str(dst_custom / "print_jobs.json"),
        projects_file=str(dst_custom / "projects.json"),
        get_images_dir=lambda: str(dst_images),
    )

    restore_backup_zip(dst_dm, str(backup_zip))

    assert json.loads((dst_custom / "inventory.json").read_text(encoding="utf-8")) == [{"id": 1, "brand": "eSUN"}]
    assert json.loads((dst_custom / "projects.json").read_text(encoding="utf-8")) == [{"id": "p1", "name": "Deko"}]
    assert (dst_images / "benchy.png").read_bytes() == b"\x89PNG\r\nfakeimage"
    assert json.loads((dst_base / "history.json").read_text(encoding="utf-8")) == {"2026-12-08": 42.5}
    # Ensure inventory.json was NOT mistakenly dumped into base_dir
    assert not (dst_base / "inventory.json").exists()


def test_backup_restore_rejects_zip_slip(tmp_path):
    base_dir = tmp_path / "safe_dir"
    base_dir.mkdir()
    malicious_zip = tmp_path / "evil.zip"

    with zipfile.ZipFile(malicious_zip, "w") as z:
        z.writestr("inventory.json", "[]")
        z.writestr("../escaped.txt", "pwned")

    dm = SimpleNamespace(
        base_dir=str(base_dir),
        settings_file=str(base_dir / "settings.json"),
        data_file=str(base_dir / "inventory.json"),
        spools_file=str(base_dir / "spools.json"),
        jobs_file=str(base_dir / "print_jobs.json"),
        projects_file=str(base_dir / "projects.json"),
        get_images_dir=lambda: str(base_dir / "job_images"),
    )

    with pytest.raises(ValueError):
        restore_backup_zip(dm, str(malicious_zip))

    # Neither the escaped file nor the preceding inventory.json should have been written
    assert not (tmp_path / "escaped.txt").exists()
    assert not (base_dir / "inventory.json").exists()


def _get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_bambu_oauth_ignores_favicon_and_captures_token():
    api = BambuCloudAPI()
    port = _get_free_port()
    done = threading.Event()
    result = {}

    def on_done(ok, payload):
        result["ok"] = ok
        result["payload"] = payload
        done.set()

    thread = api.login_via_browser(on_done, port=port, timeout_sec=10, open_browser=False)

    # 1. Browser requests /favicon.ico first -> must NOT abort OAuth flow
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/favicon.ico")
        resp = conn.getresponse()
        assert resp.status == 204
        resp.read()
    finally:
        conn.close()

    # 2. Unrelated 404 request -> must NOT abort OAuth flow
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/random")
        resp = conn.getresponse()
        assert resp.status == 404
        resp.read()
    finally:
        conn.close()

    # 3. Actual OAuth redirect with access_token arrives
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/?access_token=tok_secret_123")
        resp = conn.getresponse()
        assert resp.status == 200
        resp.read()
    finally:
        conn.close()

    assert done.wait(timeout=5.0)
    thread.join(timeout=5.0)
    assert result == {"ok": True, "payload": "tok_secret_123"}
    assert api.token == "tok_secret_123"


def test_scrollable_frame_does_not_bind_all_mousewheel(tk_root):
    import tkinter as tk
    from core.utils import ScrollableFrame

    win = tk.Toplevel(tk_root)
    win.withdraw()
    try:
        before_all = win.bind_all("<MouseWheel>")
        sf = ScrollableFrame(win)
        after_all = win.bind_all("<MouseWheel>")
        assert after_all == before_all

        sf._bind_mousewheel()
        assert sf._wheel_bound is True
        assert win.bind("<MouseWheel>") != ""

        sf._unbind_mousewheel()
        assert sf._wheel_bound is False
        assert win.bind("<MouseWheel>") == ""
    finally:
        win.destroy()


def test_isolate_pyinstaller_environment_strips_foreign_mei_paths(monkeypatch, tmp_path):
    import sys
    import filament_gui

    own_mei = str(tmp_path / "_MEI99999")
    old_mei = str(tmp_path / "_MEI11111")
    normal_dir = str(tmp_path / "System32")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", own_mei, raising=False)
    monkeypatch.setenv("PATH", os.pathsep.join([old_mei, own_mei, normal_dir]))
    orig_sys_path = list(sys.path)
    monkeypatch.setattr(sys, "path", [old_mei, own_mei, normal_dir])

    try:
        filament_gui._isolate_pyinstaller_environment()
        path_entries = os.environ["PATH"].split(os.pathsep)
        assert own_mei in path_entries
        assert normal_dir in path_entries
        assert old_mei not in path_entries

        assert own_mei in sys.path
        assert normal_dir in sys.path
        assert old_mei not in sys.path
    finally:
        sys.path[:] = orig_sys_path
