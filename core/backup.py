import copy
import datetime
import json
import logging
import os
import posixpath
import shutil
import tkinter as tk
import zipfile
from tkinter import filedialog, messagebox, ttk

from core.utils import center_window

logger = logging.getLogger("vibespool.backup")

SENSITIVE_SETTINGS_KEYS = (
    "bambu_access",
    "bambu_cloud_password",
    "bambu_cloud_access_token",
    "bambu_cloud_refresh_token",
    "mqtt_pass",
    "printer_api_key",
)


def sanitize_settings_dict(settings_data):
    """Entfernt sensible Zugangsdaten (Passwörter, Tokens, Access-Codes) aus einer Settings-Kopie."""
    cleaned = copy.deepcopy(settings_data) if isinstance(settings_data, dict) else {}
    for key in SENSITIVE_SETTINGS_KEYS:
        if key in cleaned:
            cleaned[key] = ""
    if isinstance(cleaned.get("printers"), list):
        for printer in cleaned["printers"]:
            if isinstance(printer, dict) and "access_code" in printer:
                printer["access_code"] = ""
    return cleaned


def _is_safe_zip_member(member_name):
    """Prüft einen ZIP-Eintrag auf Path Traversal / Zip-Slip."""
    if not member_name:
        return False
    normalized = member_name.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("~"):
        return False
    if len(normalized) >= 2 and normalized[1] == ":":
        return False
    parts = [p for p in normalized.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return False
    clean = posixpath.normpath(normalized)
    if clean == ".." or clean.startswith("../") or clean.startswith("/"):
        return False
    return True


def _resolve_safe_target(target_root, rel_path):
    """Löst einen relativen Pfad sicher innerhalb von target_root auf."""
    abs_root = os.path.abspath(target_root)
    abs_target = os.path.abspath(os.path.join(abs_root, *rel_path.split("/")))
    if os.path.commonpath([abs_root, abs_target]) != abs_root:
        raise ValueError(f"Unsicherer Pfad im Backup-Archiv: {rel_path}")
    return abs_target


def create_backup_zip(data_manager, zip_path, exclude_secrets=False):
    """Erstellt ein vollständiges ZIP-Backup inkl. Projekte und Modell-Bilder (optional ohne Zugangsdaten)."""
    base_d = getattr(data_manager, "base_dir", "") or ""
    hist_f = os.path.join(base_d, "history.json") if base_d else "history.json"
    mqtt_f = os.path.join(base_d, "mqtt_buffer.json") if base_d else "mqtt_buffer.json"

    default_snap = os.path.join(base_d, "ams_snapshots.json") if base_d else "ams_snapshots.json"
    ams_f = getattr(data_manager, "snapshots_file", default_snap)
    if not (ams_f and os.path.exists(ams_f)) and os.path.exists(default_snap):
        ams_f = default_snap

    projects_f = getattr(data_manager, "projects_file", os.path.join(base_d, "projects.json") if base_d else "projects.json")

    file_entries = [
        (data_manager.data_file, "inventory.json"),
        (data_manager.settings_file, "settings.json"),
        (data_manager.spools_file, "spools.json"),
        (data_manager.jobs_file, "print_jobs.json"),
        (projects_f, "projects.json"),
        (hist_f, "history.json"),
        (mqtt_f, "mqtt_buffer.json"),
        (ams_f, "ams_snapshots.json"),
    ]

    images_dir = data_manager.get_images_dir() if hasattr(data_manager, "get_images_dir") else getattr(data_manager, "images_dir", "")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for src_path, arc_name in file_entries:
            if not (src_path and os.path.exists(src_path)):
                continue
            if exclude_secrets and arc_name == "settings.json":
                try:
                    with open(src_path, "r", encoding="utf-8") as sf:
                        raw_settings = json.load(sf)
                    sanitized = sanitize_settings_dict(raw_settings)
                    z.writestr(arc_name, json.dumps(sanitized, indent=4))
                    continue
                except Exception as e:
                    logger.warning("Konnte settings.json nicht bereinigen, überspringe Datei im sicheren Backup: %s", e)
                    continue
            z.write(src_path, arc_name)

        if images_dir and os.path.isdir(images_dir):
            for root_dir, _, files in os.walk(images_dir):
                for fname in files:
                    full_path = os.path.join(root_dir, fname)
                    rel_path = os.path.relpath(full_path, images_dir).replace("\\", "/")
                    z.write(full_path, f"job_images/{rel_path}")


def restore_backup_zip(data_manager, zip_path):
    """Stellt ein Backup-ZIP sicher und custom_db_path-bewusst wieder her."""
    base_d = getattr(data_manager, "base_dir", "") or os.getcwd()
    projects_f = getattr(data_manager, "projects_file", os.path.join(base_d, "projects.json"))
    snapshots_f = getattr(data_manager, "snapshots_file", os.path.join(base_d, "ams_snapshots.json"))
    images_dir = data_manager.get_images_dir() if hasattr(data_manager, "get_images_dir") else os.path.join(base_d, "job_images")

    direct_file_map = {
        "inventory.json": data_manager.data_file,
        "settings.json": data_manager.settings_file,
        "spools.json": data_manager.spools_file,
        "print_jobs.json": data_manager.jobs_file,
        "projects.json": projects_f,
        "history.json": os.path.join(base_d, "history.json"),
        "mqtt_buffer.json": os.path.join(base_d, "mqtt_buffer.json"),
        "ams_snapshots.json": snapshots_f,
    }

    with zipfile.ZipFile(zip_path, "r") as z:
        members = z.infolist()

        planned_extractions = []
        for info in members:
            if info.is_dir():
                continue
            if not _is_safe_zip_member(info.filename):
                raise ValueError(f"Unsicherer Pfad im Backup-Archiv: {info.filename}")

            norm_name = posixpath.normpath(info.filename.replace("\\", "/"))
            if norm_name in direct_file_map:
                dest_path = os.path.abspath(direct_file_map[norm_name])
            elif norm_name.startswith("job_images/"):
                rel_img = norm_name[len("job_images/"):]
                dest_path = _resolve_safe_target(images_dir, rel_img)
            else:
                dest_path = _resolve_safe_target(base_d, norm_name)

            planned_extractions.append((info, dest_path))

        for info, dest_path in planned_extractions:
            parent_dir = os.path.dirname(dest_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with z.open(info, "r") as src, open(dest_path, "wb") as dst:
                shutil.copyfileobj(src, dst)

    if hasattr(data_manager, "_ams_snapshots_cache"):
        data_manager._ams_snapshots_cache = None
    if hasattr(data_manager, "_last_ams_snapshot"):
        data_manager._last_ams_snapshot = None


def run_daily_auto_backup(data_manager, keep_days=7, backup_date=None):
    """Legt 1× täglich automatisch ein Rolling-Backup im Unterordner backups/ an und löscht ältere Stände."""
    root_dir = getattr(data_manager, "db_dir", None) or getattr(data_manager, "base_dir", "")
    if not root_dir:
        return None

    backups_dir = os.path.join(root_dir, "backups")
    date_str = (backup_date or datetime.date.today()).isoformat()
    target_zip = os.path.join(backups_dir, f"VibeSpool_AutoBackup_{date_str}.zip")

    if os.path.exists(target_zip):
        return None

    try:
        os.makedirs(backups_dir, exist_ok=True)
        create_backup_zip(data_manager, target_zip, exclude_secrets=False)

        prefix = "VibeSpool_AutoBackup_"
        existing = sorted(
            [f for f in os.listdir(backups_dir) if f.startswith(prefix) and f.endswith(".zip")],
            reverse=True,
        )
        for old_file in existing[max(1, int(keep_days)):]:
            try:
                os.remove(os.path.join(backups_dir, old_file))
            except OSError as e:
                logger.warning("Konnte altes Auto-Backup '%s' nicht entfernen: %s", old_file, e)

        logger.info("Tägliches Auto-Backup erstellt: %s", target_zip)
        return target_zip
    except Exception as e:
        logger.warning("Automatisches Tages-Backup fehlgeschlagen: %s", e)
        return None


class BackupDialog(tk.Toplevel):
    def __init__(self, parent, data_manager, app_instance):
        super().__init__(parent)
        self.data_manager = data_manager
        self.app = app_instance
        self.title("Backup & Restore")
        self.geometry("440x255")
        self.configure(bg=parent.cget('bg'))
        center_window(self, parent)
        
        ttk.Label(self, text="Datenbank Backup", font=("Segoe UI", 12, "bold")).pack(pady=(15, 8))

        self.var_exclude_secrets = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            self,
            text="🔒 Zugangsdaten beim Export ausschließen\n(Passwörter, Cloud-Token, API-Keys, Access-Codes)",
            variable=self.var_exclude_secrets,
        ).pack(anchor="w", padx=40, pady=(0, 10))

        ttk.Button(self, text="📥 Backup exportieren", command=self.export_data).pack(fill="x", padx=40, pady=8)
        ttk.Button(self, text="📤 Backup importieren", command=self.import_data).pack(fill="x", padx=40, pady=8)
    
    def export_data(self):
        fp = filedialog.asksaveasfilename(defaultextension=".zip", filetypes=[("ZIP", "*.zip")], initialfile="VibeSpool_Backup.zip")
        if not fp: 
            return
        try:
            create_backup_zip(self.data_manager, fp, exclude_secrets=self.var_exclude_secrets.get())
            messagebox.showinfo("Erfolg", "Backup erstellt!", parent=self)
            self.destroy()
        except Exception as e: 
            messagebox.showerror("Fehler", str(e), parent=self)
    
    def import_data(self):
        fp = filedialog.askopenfilename(filetypes=[("ZIP", "*.zip")])
        if not fp: 
            return
        if messagebox.askyesno("Warnung", "Daten werden überschrieben!", parent=self):
            try:
                restore_backup_zip(self.data_manager, fp)
                self.app.refresh_all_data()
                messagebox.showinfo("Erfolg", "Backup geladen!", parent=self.app.root)
                self.destroy()
            except Exception as e: 
                messagebox.showerror("Fehler", str(e), parent=self)
