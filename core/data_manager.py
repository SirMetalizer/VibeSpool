import os
import json
import logging
from core.utils import load_json, save_json

logger = logging.getLogger("vibespool.data_manager")

class DataManager:
    def __init__(self, default_settings):
        # 1. Prefer local directory if settings.json already exists there
        local_dir = os.getcwd()
        if os.path.exists(os.path.join(local_dir, "settings.json")) or os.path.exists(os.path.join(local_dir, "inventory.json")):
            self.base_dir = local_dir
        else:
            # 2. Otherwise use Documents folder
            user_home = os.path.expanduser("~")
            self.base_dir = os.path.join(user_home, "VibeSpool_Daten")
            
            possible_docs = [
                os.path.join(user_home, "OneDrive", "Documents"),
                os.path.join(user_home, "OneDrive", "Dokumente"),
                os.path.join(user_home, "Documents"),
                os.path.join(user_home, "Dokumente")
            ]

            for path in possible_docs:
                if os.path.exists(path):
                    self.base_dir = os.path.join(path, "VibeSpool")
                    break
            
            if not os.path.exists(self.base_dir):
                try:
                    os.makedirs(self.base_dir)
                except OSError as e:
                    logger.warning("Konnte Basisverzeichnis '%s' nicht anlegen: %s", self.base_dir, e)

        self.settings_file = os.path.join(self.base_dir, "settings.json")
        
        # Load settings to check for custom db path
        _temp_set = load_json(self.settings_file, default_settings)
        custom_db_path = _temp_set.get("custom_db_path", "")
        
        if custom_db_path and os.path.exists(custom_db_path):
            self.db_dir = custom_db_path
        else:
            self.db_dir = self.base_dir

        self.data_file = os.path.join(self.db_dir, "inventory.json")
        self.spools_file = os.path.join(self.db_dir, "spools.json")
        self.jobs_file = os.path.join(self.db_dir, "print_jobs.json")
        self.projects_file = os.path.join(self.db_dir, "projects.json")
        self.snapshots_file = os.path.join(self.db_dir, "ams_snapshots.json")

        self._ams_snapshots_cache = None
        self._last_ams_snapshot = None

        self.images_dir = os.path.join(os.path.dirname(self.jobs_file), "job_images")
        if not os.path.exists(self.images_dir):
            try:
                os.makedirs(self.images_dir, exist_ok=True)
            except OSError as e:
                logger.warning("Konnte Bilderverzeichnis '%s' nicht anlegen: %s", self.images_dir, e)

    def get_images_dir(self):
        if not hasattr(self, "images_dir") or not self.images_dir:
            if hasattr(self, "jobs_file") and self.jobs_file:
                self.images_dir = os.path.join(os.path.dirname(os.path.abspath(self.jobs_file)), "job_images")
            elif hasattr(self, "base_dir") and self.base_dir:
                self.images_dir = os.path.join(os.path.abspath(self.base_dir), "job_images")
            else:
                self.images_dir = os.path.join(os.getcwd(), "job_images")
        try:
            os.makedirs(self.images_dir, exist_ok=True)
        except Exception:
            pass
        return self.images_dir

    def load_all(self, default_settings):
        self._ams_snapshots_cache = None
        self._last_ams_snapshot = None
        settings = load_json(self.settings_file, default_settings)
        
        # Migrations-Logik für Multi-Drucker
        if "printers" not in settings or not isinstance(settings["printers"], list):
            settings["printers"] = []
            
        # Falls ein alter Bambu- oder Moonraker-Drucker konfiguriert war, migrieren wir ihn
        if not settings["printers"] and (settings.get("bambu_ip") or settings.get("bambu_serial") or settings.get("printer_url")):
            import uuid
            old_printer = {
                "id": str(uuid.uuid4())[:8],
                "name": "Drucker 1",
                "type": "bambu" if settings.get("use_bambu") or settings.get("bambu_ip") else "moonraker",
                "ip": settings.get("bambu_ip") if (settings.get("use_bambu") or settings.get("bambu_ip")) else settings.get("printer_url", ""),
                "access_code": settings.get("bambu_access", ""),
                "serial": settings.get("bambu_serial", ""),
                "ams_ids": list(range(1, settings.get("num_ams", 1) + 1)),
                "external_loc": "P1S 2 Extern" if "P1S 2 Extern" in settings.get("custom_locs", "") else "",
                "use_mqtt": settings.get("use_bambu", False)
            }
            settings["printers"].append(old_printer)
            self.save_settings(settings)
            
        spools = load_json(self.spools_file, [])
        inventory = load_json(self.data_file, [])
        return inventory, settings, spools

    def load_ams_snapshots(self, force_reload=False):
        """Lädt die AMS-Zeitmaschinen-Snapshots aus dem RAM-Cache (mit Fallback auf alten base_dir-Pfad)."""
        if not force_reload and self._ams_snapshots_cache is not None:
            return self._ams_snapshots_cache

        snaps = {}
        target_file = getattr(self, "snapshots_file", os.path.join(self.base_dir, "ams_snapshots.json"))
        legacy_file = os.path.join(self.base_dir, "ams_snapshots.json")

        read_path = target_file if os.path.exists(target_file) else (legacy_file if os.path.exists(legacy_file) else None)
        if read_path:
            try:
                with open(read_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        snaps = loaded
            except Exception as e:
                logger.warning("Konnte ams_snapshots.json nicht laden (%s): %s", read_path, e)

        self._ams_snapshots_cache = snaps
        if snaps:
            last_key = sorted(snaps.keys())[-1]
            self._last_ams_snapshot = snaps[last_key]
        else:
            self._last_ams_snapshot = None
        return self._ams_snapshots_cache

    def save_inventory(self, inventory):
        # --- Smart AMS Snapshot (Die Zeitmaschine) mit In-Memory-Cache ---
        import datetime

        snapshot = {}
        for item in inventory:
            t_val = str(item.get("type", ""))
            if t_val.startswith("AMS"):
                key = f"{t_val}_{item.get('loc_id', '')}"
                snapshot[key] = str(item.get("id"))
            elif t_val and t_val not in ("LAGER", "VERBRAUCHT") and str(item.get("loc_id", "-")) in ("-", ""):
                key = f"EXT_{t_val}"
                if key not in snapshot:
                    snapshot[key] = str(item.get("id"))

        snap_file = getattr(self, "snapshots_file", os.path.join(self.base_dir, "ams_snapshots.json"))
        try:
            snaps = self.load_ams_snapshots()
            if self._last_ams_snapshot != snapshot:
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                snaps[now_str] = dict(snapshot)

                if len(snaps) > 200:
                    keys_to_keep = sorted(snaps.keys())[-200:]
                    snaps = {k: snaps[k] for k in keys_to_keep}

                self._ams_snapshots_cache = snaps
                self._last_ams_snapshot = dict(snapshot)
                save_json(snap_file, snaps)
        except Exception as e:
            logger.error("Zeitmaschinen-Fehler beim Speichern von ams_snapshots.json: %s", e)

        save_json(self.data_file, inventory)

    def save_settings(self, settings):
        save_json(self.settings_file, settings)

    def save_spools(self, spools):
        save_json(self.spools_file, spools)

    def get_filtered_inventory(self, inventory, search_str, filters):
        s = search_str.lower()
        filter_mat = filters.get("material", "Alle Materialien")
        filter_color = filters.get("color", "Alle Farben")
        filter_loc = filters.get("location", "Alle Orte")
        
        result = []
        for i in inventory:
            if filter_mat != "Alle Materialien" and i.get("material") != filter_mat:
                continue
            if filter_color != "Alle Farben" and i.get("color") != filter_color:
                continue
            
            t = i.get("type", "")
            if filter_loc != "Alle Orte":
                if filter_loc.startswith("AMS") and t.startswith("AMS"):
                    if filter_loc != t and filter_loc != "AMS":
                        continue
                elif t != filter_loc:
                    continue
            
            try:
                id_val = str(i.get('id', ''))
                brand = i.get('brand', '')
                color = i.get('color', '')
                material = i.get('material', '')
                if s and s not in f"{id_val} {brand} {color} {material}".lower():
                    continue
            except Exception as e:
                logger.debug("Suchfilter-Fehler bei Spule %s: %s", i.get('id'), e)
            
            result.append(i)
        return result
    
    def load_jobs(self):
        return load_json(self.jobs_file, [])

    def save_jobs(self, jobs):
        from core.utils import save_json
        save_json(self.jobs_file, jobs)

    def load_projects(self):
        return load_json(self.projects_file, [])

    def save_projects(self, projects):
        from core.utils import save_json
        save_json(self.projects_file, projects)
