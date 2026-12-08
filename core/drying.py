import copy
from datetime import datetime, timedelta

# Standard-Trocknungsprofile je Material (vom Nutzer in den Einstellungen anpassbar)
DEFAULT_DRYING_CONFIG = {
    "PLA": {"temp": 50, "hours": 4.0, "interval_days": 30, "hygroscopic": False},
    "PLA+": {"temp": 50, "hours": 4.0, "interval_days": 30, "hygroscopic": False},
    "PETG": {"temp": 65, "hours": 6.0, "interval_days": 14, "hygroscopic": True},
    "ABS": {"temp": 80, "hours": 4.0, "interval_days": 21, "hygroscopic": False},
    "ASA": {"temp": 80, "hours": 4.0, "interval_days": 21, "hygroscopic": False},
    "TPU": {"temp": 55, "hours": 6.0, "interval_days": 10, "hygroscopic": True},
    "PC": {"temp": 80, "hours": 6.0, "interval_days": 10, "hygroscopic": True},
    "PA": {"temp": 80, "hours": 8.0, "interval_days": 7, "hygroscopic": True},
    "PA-CF": {"temp": 80, "hours": 8.0, "interval_days": 7, "hygroscopic": True},
    "NYLON": {"temp": 80, "hours": 8.0, "interval_days": 7, "hygroscopic": True},
    "PVA": {"temp": 45, "hours": 6.0, "interval_days": 7, "hygroscopic": True},
}

# Abwärtskompatible Hilfstabellen
DRYING_PROFILES = {k: (v["temp"], v["hours"]) for k, v in DEFAULT_DRYING_CONFIG.items()}
HYGROSCOPIC_DAYS = {k: v["interval_days"] for k, v in DEFAULT_DRYING_CONFIG.items()}
HYGROSCOPIC_MATERIALS = {k for k, v in DEFAULT_DRYING_CONFIG.items() if v["hygroscopic"]}


def _norm_material(material):
    return str(material or "").strip().upper()


def _parse_dt(val):
    if not val:
        return None
    clean = str(val).strip().replace("T", " ").split(".")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            continue
    return None


def get_default_drying_profiles():
    """Gibt eine frische Kopie der Standard-Trocknungsprofile zurück."""
    return copy.deepcopy(DEFAULT_DRYING_CONFIG)


def get_effective_drying_profiles(custom_profiles=None):
    """Kombiniert Standard-Profile mit benutzerdefinierten Overrides aus settings['drying_profiles']."""
    merged = get_default_drying_profiles()
    if isinstance(custom_profiles, dict):
        # Case-insensitiven Lookup auf bestehende Standard-Keys aufbauen
        upper_to_key = {k.upper(): k for k in merged.keys()}
        for mat_key, cfg in custom_profiles.items():
            if not isinstance(cfg, dict):
                continue
            mat_clean = str(mat_key).strip()
            if not mat_clean:
                continue
            target_key = upper_to_key.get(mat_clean.upper(), mat_clean)
            base = merged.get(target_key, {"temp": 55, "hours": 4.0, "interval_days": 30, "hygroscopic": False})
            try:
                temp = int(float(str(cfg.get("temp", base["temp"])).replace(",", ".")))
            except (ValueError, TypeError):
                temp = base["temp"]
            try:
                hours = max(0.5, float(str(cfg.get("hours", base["hours"])).replace(",", ".")))
            except (ValueError, TypeError):
                hours = base["hours"]
            try:
                interval_days = max(1, int(float(str(cfg.get("interval_days", base["interval_days"])).replace(",", "."))))
            except (ValueError, TypeError):
                interval_days = base["interval_days"]
            hygroscopic = bool(cfg.get("hygroscopic", base["hygroscopic"]))

            merged[target_key] = {
                "temp": temp,
                "hours": round(hours, 1),
                "interval_days": interval_days,
                "hygroscopic": hygroscopic,
            }
            upper_to_key[target_key.upper()] = target_key
    return merged


def _lookup_profile(material, custom_profiles=None):
    mat = _norm_material(material)
    profiles = get_effective_drying_profiles(custom_profiles)
    upper_map = {k.upper(): v for k, v in profiles.items()}
    if mat in upper_map:
        return upper_map[mat]
    # Längste passende Teilzeichenkette bevorzugen (z. B. "PA-CF" vor "PA")
    for key in sorted(upper_map.keys(), key=len, reverse=True):
        if key and key in mat:
            return upper_map[key]
    return {"temp": 55, "hours": 4.0, "interval_days": 30, "hygroscopic": False}


def get_recommended_drying(material, custom_profiles=None):
    """Liefert (Temperatur °C, Dauer in Stunden) für das angegebene Material."""
    profile = _lookup_profile(material, custom_profiles)
    return int(profile["temp"]), float(profile["hours"])


def get_hygroscopic_threshold_days(material, custom_profiles=None):
    profile = _lookup_profile(material, custom_profiles)
    return int(profile["interval_days"])


def is_hygroscopic(material, custom_profiles=None):
    profile = _lookup_profile(material, custom_profiles)
    return bool(profile["hygroscopic"])


def mark_spool_dried(item, now=None):
    """Markiert eine Spule als frisch getrocknet und beendet einen ggf. laufenden Timer."""
    ts = now or datetime.now()
    item["last_dried"] = ts.strftime("%Y-%m-%d %H:%M")
    item.pop("drying_until", None)
    return item["last_dried"]


def start_drying_timer(item, hours=None, now=None, custom_profiles=None):
    """Startet einen Trocknungs-Timer für eine Spule und liefert (Ende, Temp °C, Stunden)."""
    ts = now or datetime.now()
    rec_temp, rec_hours = get_recommended_drying(item.get("material", ""), custom_profiles=custom_profiles)
    duration_h = float(hours) if hours is not None else rec_hours
    if duration_h <= 0:
        duration_h = rec_hours
    end_dt = ts + timedelta(hours=duration_h)
    item["last_dried"] = ts.strftime("%Y-%m-%d %H:%M")
    item["drying_until"] = end_dt.strftime("%Y-%m-%d %H:%M")
    return end_dt, rec_temp, duration_h


def get_drying_status(item, now=None, custom_profiles=None):
    """Berechnet den aktuellen Trocknungs- & Feuchtigkeitsstatus einer Spule."""
    ts = now or datetime.now()
    mat = str(item.get("material", "") or "").strip()

    until_dt = _parse_dt(item.get("drying_until"))
    if until_dt is not None and until_dt > ts:
        rem_min = max(1, int(round((until_dt - ts).total_seconds() / 60.0)))
        h, m = divmod(rem_min, 60)
        rem_txt = f"{h}h {m:02d}m" if h > 0 else f"{m} Min."
        return {
            "state": "drying",
            "label": f"⏱️ Trocknet noch {rem_txt} (bis {until_dt.strftime('%H:%M')})",
            "remaining_minutes": rem_min,
            "days_since": 0,
        }

    last_dt = _parse_dt(item.get("last_dried"))
    threshold = get_hygroscopic_threshold_days(mat, custom_profiles=custom_profiles)

    if last_dt is not None:
        days_since = max(0, (ts - last_dt).days)
        if days_since >= threshold:
            return {
                "state": "due",
                "label": f"💧 Trocknen empfohlen (vor {days_since} Tagen getrocknet)",
                "remaining_minutes": 0,
                "days_since": days_since,
            }
        date_disp = last_dt.strftime("%d.%m.%Y")
        return {
            "state": "fresh",
            "label": f"☀️ Getrocknet am {date_disp}",
            "remaining_minutes": 0,
            "days_since": days_since,
        }

    if is_hygroscopic(mat, custom_profiles=custom_profiles):
        rec_t, rec_h = get_recommended_drying(mat, custom_profiles=custom_profiles)
        return {
            "state": "due",
            "label": f"💧 Noch nicht getrocknet ({mat}: {rec_t}°C / {rec_h:g}h empf.)",
            "remaining_minutes": 0,
            "days_since": None,
        }

    return {
        "state": "unknown",
        "label": "—",
        "remaining_minutes": 0,
        "days_since": None,
    }


def check_finished_drying_timers(inventory, now=None):
    """Prüft alle aktiven Spulen auf abgelaufene Trocknungs-Timer und liefert fertige Spulen zurück."""
    ts = now or datetime.now()
    finished = []
    for item in inventory:
        if item.get("type") == "VERBRAUCHT":
            continue
        until_dt = _parse_dt(item.get("drying_until"))
        if until_dt is not None and until_dt <= ts:
            item["last_dried"] = until_dt.strftime("%Y-%m-%d %H:%M")
            item.pop("drying_until", None)
            finished.append(item)
    return finished
