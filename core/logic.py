import json
import logging
import urllib.request

logger = logging.getLogger("vibespool.logic")

def parse_ver(v):
    """Parses a version string into a list of integers for comparison."""
    if not v: return []
    return [int(x) for x in v.lstrip("vV").replace('-', '.').split('.') if x.isdigit()]

def calculate_net_weight(gross, spool_id, spools, custom_empty=None):
    try:
        g = float(str(gross).replace(',', '.'))
        # 1. Prio: Individuelles Einweg-Leergewicht
        if custom_empty is not None and str(custom_empty).strip() != "":
            return max(0, int(g - float(str(custom_empty).replace(',', '.'))))
        # 2. Prio: Datenbank der Leerspulen (O(1)-Fast-Path für Dict-Lookup + Listen-Kompatibilität)
        if isinstance(spools, dict):
            spool_w = spools.get(str(spool_id), spools.get(spool_id, 0))
            return max(0, int(g - (spool_w or 0)))
        s = next((s for s in spools if str(s['id']) == str(spool_id)), None)
        return max(0, int(g - (s['weight'] if s else 0)))
    except (ValueError, TypeError):
        return 0

def check_for_updates(github_repo, current_version):
    try:
        url = f"https://api.github.com/repos/{github_repo}/releases/latest"
        req = urllib.request.Request(url, headers={'User-Agent': 'VibeSpool-App'})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
            latest_tag = data.get("tag_name", "")
            download_url = data.get("html_url", "")
            
            if download_url and parse_ver(latest_tag) > parse_ver(current_version):
                return latest_tag, download_url
    except Exception as e:
        logger.debug("Update-Prüfung fehlgeschlagen: %s", e)
    return None

def get_latest_exe_asset(github_repo, prefer_installer=True):
    try:
        url = f"https://api.github.com/repos/{github_repo}/releases/latest"
        req = urllib.request.Request(url, headers={'User-Agent': 'VibeSpool-App'})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
            assets = data.get("assets", [])
            exe_assets = [
                (a.get("name", ""), a.get("browser_download_url"))
                for a in assets
                if a.get("name", "").lower().endswith(".exe") and a.get("browser_download_url")
            ]
            if not exe_assets:
                return None, None
            if prefer_installer:
                for name, dl_url in exe_assets:
                    low = name.lower()
                    if "setup" in low or "installer" in low:
                        return name, dl_url
            else:
                for name, dl_url in exe_assets:
                    low = name.lower()
                    if "setup" not in low and "installer" not in low:
                        return name, dl_url
            return exe_assets[0]
    except Exception as e:
        logger.debug("Release-Asset-Abfrage fehlgeschlagen: %s", e)
    return None, None

def parse_shelves_string(shelves_str):
    """Parses the comma-separated shelf string into a list of dictionaries."""
    shelves = []
    if not shelves_str:
        return shelves
    for part in shelves_str.split(","):
        if "|" in part:
            sub = [s.strip() for s in part.split("|")]
            if len(sub) >= 3:
                try:
                    shelves.append({
                        "name": sub[0] or "REGAL",
                        "rows": int(sub[1]),
                        "cols": int(sub[2])
                    })
                except (ValueError, IndexError):
                    pass
    return shelves

def serialize_shelves(shelves_list):
    """Serializes a list of shelf dictionaries into the storage string format."""
    return ", ".join([f"{s['name']}|{s['rows']}|{s['cols']}" for s in shelves_list])
