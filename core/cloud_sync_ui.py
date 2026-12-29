import json
import logging
import os
import re
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk

from core.bambu_cloud import BambuCloudAPI
from core.logic import calculate_net_weight
from core.utils import ScrollableFrame, center_window

from core.print_queue import resolve_printer_cost_rates

logger = logging.getLogger("vibespool.cloud_sync")


def _parse_job_datetime(job_date_str):
    if not job_date_str:
        return datetime.now()
    clean = str(job_date_str).strip().replace("T", " ").replace("Z", "").split(".")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            continue
    return datetime.now()


def _load_ams_snapshots(app):
    dm = getattr(app, "data_manager", None)
    if dm is not None and hasattr(dm, "load_ams_snapshots"):
        try:
            loaded = dm.load_ams_snapshots()
            if isinstance(loaded, dict):
                return loaded
        except Exception as e:
            logger.warning("Konnte AMS-Snapshots über DataManager nicht laden: %s", e)

    candidates = []
    if dm is not None:
        snap_attr = getattr(dm, "snapshots_file", None)
        if isinstance(snap_attr, str) and snap_attr:
            candidates.append(snap_attr)
        base_d = getattr(dm, "base_dir", "") or ""
        if isinstance(base_d, str) and base_d:
            candidates.append(os.path.join(base_d, "ams_snapshots.json"))

    for snap_file in candidates:
        if os.path.exists(snap_file):
            try:
                with open(snap_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data if isinstance(data, dict) else {}
            except Exception as e:
                logger.warning("Konnte ams_snapshots.json nicht lesen: %s", e)
    return {}


def _find_closest_snapshot(snaps, job_date_str):
    if not snaps:
        return None
    job_dt = _parse_job_datetime(job_date_str)
    closest_key = None
    min_diff = None
    for snap_time_str in snaps.keys():
        try:
            snap_dt = datetime.strptime(snap_time_str, "%Y-%m-%d %H:%M:%S")
            diff = abs((job_dt - snap_dt).total_seconds())
            if min_diff is None or diff < min_diff:
                min_diff = diff
                closest_key = snap_time_str
        except ValueError:
            continue
    return snaps.get(closest_key) if closest_key else None


def resolve_cloud_job_source(app, job, override_source=None):
    """Ermittelt für einen Cloud-Druckauftrag den zugehörigen Drucker bzw. externen Lagerort (z. B. Filamenttrockner)."""
    job_dev_id = str(job.get("deviceId", "")).strip()
    job_dev_name = str(job.get("deviceName", "")).strip()
    printers = app.settings.get("printers", [])
    custom_locs = [x.strip() for x in app.settings.get("custom_locs", "").split(",") if x.strip()]
    cloud_map = app.settings.get("cloud_device_map", {})

    if override_source:
        source_key = override_source
    elif job_dev_id and job_dev_id in cloud_map:
        source_key = cloud_map[job_dev_id]
    else:
        source_key = "AUTO"

    printer = None
    ams_ids = []
    ext_loc = ""
    force_external = False
    display_label = job_dev_name or "Standard"

    if source_key.startswith("LOC:"):
        loc_name = source_key[4:]
        ext_loc = loc_name
        force_external = True
        display_label = f"📍 {loc_name}"
        return printer, ams_ids, ext_loc, force_external, source_key, display_label

    if source_key.startswith("PRN:"):
        p_id = source_key[4:]
        printer = next((p for p in printers if str(p.get("id")) == p_id), None)
        if printer:
            ams_ids = printer.get("ams_ids", [])
            ext_loc = printer.get("external_loc", "")
            if not ams_ids and not ext_loc and custom_locs:
                ext_loc = custom_locs[0]
            force_external = len(ams_ids) == 0
            display_label = f"{printer.get('name', 'Drucker')}" + (f" ({ext_loc})" if force_external and ext_loc else "")
            return printer, ams_ids, ext_loc, force_external, source_key, display_label

    # AUTO-Erkennung anhand Seriennummer oder Name
    if job_dev_id:
        printer = next((p for p in printers if str(p.get("serial", "")).strip().upper() == job_dev_id.upper()), None)
    if not printer and job_dev_name:
        printer = next((p for p in printers if str(p.get("name", "")).strip().lower() == job_dev_name.lower()), None)

    if printer:
        ams_ids = printer.get("ams_ids", [])
        ext_loc = printer.get("external_loc", "")
        if not ams_ids and not ext_loc and custom_locs:
            ext_loc = custom_locs[0]
        force_external = len(ams_ids) == 0
        source_key = f"PRN:{printer.get('id')}"
        display_label = f"{printer.get('name', 'Drucker')}" + (f" ({ext_loc})" if force_external and ext_loc else "")
        return printer, ams_ids, ext_loc, force_external, source_key, display_label

    # Falls job_dev_id vorhanden ist, aber nicht auf Drucker 1 (mit Seriennummer) passt -> Zweitdrucker!
    printers_with_serial = [p for p in printers if str(p.get("serial", "")).strip()]
    if job_dev_id and printers_with_serial:
        unassigned_prn = next(
            (p for p in printers if not str(p.get("serial", "")).strip() and (p.get("external_loc") or not p.get("ams_ids"))),
            None,
        )
        if not unassigned_prn:
            unassigned_prn = next((p for p in printers if not str(p.get("serial", "")).strip()), None)
        if unassigned_prn:
            printer = unassigned_prn
            ams_ids = printer.get("ams_ids", [])
            ext_loc = printer.get("external_loc", "") or (custom_locs[0] if (not ams_ids and custom_locs) else "")
            force_external = len(ams_ids) == 0
            source_key = f"PRN:{printer.get('id')}"
            display_label = f"{printer.get('name', 'Drucker')}" + (f" ({ext_loc})" if force_external and ext_loc else "")
            return printer, ams_ids, ext_loc, force_external, source_key, display_label

        if any(1 in p.get("ams_ids", []) for p in printers_with_serial):
            ext_loc = custom_locs[0] if custom_locs else ""
            force_external = True
            source_key = f"LOC:{ext_loc}" if ext_loc else "AUTO"
            display_label = f"📍 {ext_loc}" if ext_loc else (job_dev_name or "Zweitdrucker (Extern)")
            return None, [], ext_loc, force_external, source_key, display_label

    # Allgemeiner Fallback
    if len(printers) == 1:
        printer = printers[0]
        ams_ids = printer.get("ams_ids", [])
        ext_loc = printer.get("external_loc", "") or (custom_locs[0] if (not ams_ids and custom_locs) else "")
        force_external = len(ams_ids) == 0
        display_label = printer.get("name", "Drucker")
    else:
        ext_loc = custom_locs[0] if custom_locs else ""
        if job_dev_name:
            display_label = job_dev_name
        elif len(job_dev_id) >= 4:
            display_label = f"Gerät ...{job_dev_id[-4:]}"
        else:
            display_label = "Standard"

    return printer, ams_ids, ext_loc, force_external, source_key, display_label


def find_best_external_spool(app, ext_loc, job_date_str=None, mapping_entry=None, snaps=None):
    """Sucht die passende Spule im externen Halter / Filamenttrockner (inkl. Zeitmaschine & Material-Abgleich)."""
    custom_locs = [x.strip() for x in app.settings.get("custom_locs", "").split(",") if x.strip()]
    search_locs = []
    if ext_loc:
        search_locs.append(ext_loc)
    for c in custom_locs:
        if c not in search_locs:
            search_locs.append(c)

    # 1. Aktuell dort liegende Spulen prüfen
    for loc in search_locs:
        candidates = [s for s in app.inventory if s.get("type") == loc and s.get("type") != "VERBRAUCHT"]
        if len(candidates) == 1:
            return candidates[0], loc
        if len(candidates) > 1:
            if mapping_entry:
                f_type = str(mapping_entry.get("filamentType", "")).strip().upper()
                if f_type:
                    mat_match = next(
                        (s for s in candidates if str(s.get("material", "")).strip().upper() == f_type),
                        None,
                    )
                    if mat_match:
                        return mat_match, loc
            return candidates[0], loc

    # 2. Zeitmaschine (ams_snapshots.json) prüfen
    if job_date_str and search_locs:
        loaded_snaps = snaps if snaps is not None else _load_ams_snapshots(app)
        closest_snap = _find_closest_snapshot(loaded_snaps, job_date_str)
        if closest_snap:
            for loc in search_locs:
                spool_id = closest_snap.get(f"EXT_{loc}")
                if spool_id:
                    found = next(
                        (s for s in app.inventory if str(s.get("id")) == str(spool_id) and s.get("type") != "VERBRAUCHT"),
                        None,
                    )
                    if found:
                        return found, loc

    return None, (ext_loc or (custom_locs[0] if custom_locs else ""))


def find_best_ams_spool(app, ams_name, slot_num, job_date_str=None, snaps=None):
    """Findet die passende AMS-Spule anhand der Zeitmaschine (ams_snapshots.json) oder der aktuellen Belegung."""
    loaded_snaps = snaps if snaps is not None else _load_ams_snapshots(app)
    closest_snap = _find_closest_snapshot(loaded_snaps, job_date_str) if job_date_str else None
    if closest_snap:
        spool_id = closest_snap.get(f"{ams_name}_{slot_num}")
        if spool_id:
            found = next((s for s in app.inventory if str(s.get("id")) == str(spool_id)), None)
            if found:
                return found

    return next(
        (s for s in app.inventory if s.get("type") == ams_name and str(s.get("loc_id")) == str(slot_num)),
        None,
    )


def compute_job_cost_params(app, job, printer=None):
    """Berechnet Druckzeit, Watt, Verschleiß und Stromkosten für einen Cloud-Druckauftrag."""
    try:
        duration = float(job.get("duration_h", 0.0) or 0.0)
    except (ValueError, TypeError):
        duration = 0.0

    try:
        kwh_price = float(app.settings.get("kwh_price", 0.30))
    except (ValueError, TypeError):
        kwh_price = 0.30

    watts = 150
    if printer and printer.get("printer_watts") not in (None, ""):
        try:
            watts = int(printer.get("printer_watts"))
        except (ValueError, TypeError):
            watts = int(app.settings.get("printer_watts", 150))
    else:
        try:
            watts = int(app.settings.get("printer_watts", 150))
        except (ValueError, TypeError):
            watts = 150

    wear_price = 0.20
    if printer and printer.get("wear_per_hour") not in (None, ""):
        try:
            wear_price = float(printer.get("wear_per_hour"))
        except (ValueError, TypeError):
            wear_price = float(app.settings.get("wear_per_hour", 0.20))
    else:
        try:
            wear_price = float(app.settings.get("wear_per_hour", 0.20))
        except (ValueError, TypeError):
            wear_price = 0.20

    strom_kosten = duration * (watts / 1000.0) * kwh_price
    return duration, watts, wear_price, kwh_price, strom_kosten


def apply_cloud_deductions(app, deduction_batches):
    """
    Führt einen oder mehrere Cloud-Abzüge atomar in einem Rutsch durch.
    deduction_batches: Liste von Dicts:
        {"job": dict, "printer": dict|None, "entries": [(spool_id_str, weight_float), ...]}
    """
    valid_batches = []
    for batch in deduction_batches:
        clean_entries = []
        for spool_id, w_val in batch.get("entries", []):
            try:
                w = float(w_val)
            except (ValueError, TypeError):
                continue
            if w > 0 and spool_id:
                clean_entries.append((str(spool_id), w))
        if clean_entries:
            valid_batches.append((batch["job"], batch.get("printer"), clean_entries))

    if not valid_batches:
        return {"jobs_count": 0, "total_deducted": 0.0, "total_cost": 0.0}

    undo_fn = getattr(app, "_push_undo_snapshot", None) or getattr(app, "_push_undo", None)
    if callable(undo_fn):
        undo_label = (
            f"Cloud-Abzug ({len(valid_batches)} Aufträge)"
            if len(valid_batches) > 1
            else f"Cloud-Abzug: {valid_batches[0][0].get('name', 'Druck')}"
        )
        try:
            undo_fn(undo_label)
        except Exception as e:
            logger.debug("Undo-Snapshot konnte nicht erstellt werden: %s", e)

    margin_percent = 0
    try:
        margin_percent = int(app.settings.get("profit_margin", 0))
    except (ValueError, TypeError):
        margin_percent = 0

    deducted_jobs = list(app.settings.get("deducted_cloud_jobs", []))
    ignored_jobs = list(app.settings.get("ignored_cloud_jobs", []))

    grand_total_deducted = 0.0
    grand_total_cost = 0.0
    processed_jobs = 0

    for job, printer, clean_entries in valid_batches:
        job_id = str(job.get("id", ""))
        model = job.get("name", "Unbekannt")
        total_weight = float(job.get("weight", 0.0) or 0.0)
        job_date_str = job.get("date") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        job_day = str(job_date_str).split(" ")[0].split("T")[0]
        duration, _, wear_price, _, strom_kosten = compute_job_cost_params(app, job, printer)
        rates = resolve_printer_cost_rates(app.settings, printer)
        depreciation_kosten = duration * rates["depreciation_per_hour"]

        job_deducted = 0.0
        job_cost = 0.0

        for spool_id, w_val in clean_entries:
            item = next((i for i in app.inventory if str(i.get("id")) == spool_id), None)
            if not item:
                continue

            old_gross = float(item.get("weight_gross", 0.0) or 0.0)
            item["weight_gross"] = round(max(0.0, old_gross - w_val), 1)

            mat_cost = 0.0
            try:
                sp_price = float(str(item.get("price", "0")).replace(",", ".")) or 0.0
                sp_cap = float(str(item.get("capacity", "1000"))) or 1000.0
                if sp_cap > 0:
                    mat_cost = w_val * (sp_price / sp_cap)
            except (ValueError, TypeError):
                pass

            anteil = (w_val / total_weight) if total_weight > 0 else 1.0
            echte_kosten = (
                mat_cost
                + (strom_kosten * anteil)
                + ((duration * wear_price) * anteil)
                + (depreciation_kosten * anteil)
            )
            vk_preis = echte_kosten * (1 + (margin_percent / 100.0))

            item.setdefault("history", []).append({
                "date": job_date_str,
                "action": f"Cloud: {model}",
                "change": f"-{w_val}g",
                "cost": f"{echte_kosten:.2f} €",
                "sell_price": f"{vk_preis:.2f} €" if margin_percent > 0 else "-",
            })

            job_deducted += w_val
            job_cost += echte_kosten

        if job_deducted > 0:
            processed_jobs += 1
            grand_total_deducted += job_deducted
            grand_total_cost += job_cost

            if hasattr(app, "log_consumption"):
                app.log_consumption(job_deducted, specific_date=job_day)

            if job_id:
                if job_id not in deducted_jobs:
                    deducted_jobs.append(job_id)
                if job_id in ignored_jobs:
                    ignored_jobs.remove(job_id)

    if processed_jobs > 0:
        app.data_manager.save_inventory(app.inventory)
        app.settings["deducted_cloud_jobs"] = deducted_jobs
        app.settings["ignored_cloud_jobs"] = ignored_jobs
        app.data_manager.save_settings(app.settings)

        if hasattr(app, "refresh_table"):
            app.refresh_table()
        if hasattr(app, "broadcast_mqtt"):
            app.broadcast_mqtt()

    return {
        "jobs_count": processed_jobs,
        "total_deducted": round(grand_total_deducted, 1),
        "total_cost": round(grand_total_cost, 2),
    }


def toggle_ignore_cloud_jobs(app, job_ids):
    """Schaltet den Ignorieren-Status für einen oder mehrere Cloud-Aufträge um."""
    clean_ids = [str(jid) for jid in job_ids if str(jid)]
    if not clean_ids:
        return False

    ignored = list(app.settings.get("ignored_cloud_jobs", []))
    deducted = list(app.settings.get("deducted_cloud_jobs", []))

    all_already_ignored = all(jid in ignored for jid in clean_ids)
    if all_already_ignored:
        for jid in clean_ids:
            if jid in ignored:
                ignored.remove(jid)
    else:
        for jid in clean_ids:
            if jid not in ignored:
                ignored.append(jid)
            if jid in deducted:
                deducted.remove(jid)

    app.settings["ignored_cloud_jobs"] = ignored
    app.settings["deducted_cloud_jobs"] = deducted
    app.data_manager.save_settings(app.settings)
    return not all_already_ignored


def _build_source_options(app):
    source_options = []
    source_key_map = {}

    auto_lbl = "🤖 Automatisch erkennen"
    source_options.append(auto_lbl)
    source_key_map[auto_lbl] = "AUTO"

    for p in app.settings.get("printers", []):
        p_ams = p.get("ams_ids", [])
        p_ext = p.get("external_loc", "")
        if p_ams:
            ams_txt = ", ".join(f"AMS {a}" for a in p_ams)
            desc = f"{ams_txt}" + (f" / {p_ext}" if p_ext else "")
        elif p_ext:
            desc = f"Extern: {p_ext}"
        else:
            desc = "Ohne AMS / Extern"
        lbl = f"🖨️ {p.get('name', 'Drucker')} ({desc})"
        source_options.append(lbl)
        source_key_map[lbl] = f"PRN:{p.get('id')}"

    custom_locs = [x.strip() for x in app.settings.get("custom_locs", "").split(",") if x.strip()]
    for loc in custom_locs:
        lbl = f"📍 Direkt aus: {loc} (Externe Spule)"
        source_options.append(lbl)
        source_key_map[lbl] = f"LOC:{loc}"

    return source_options, source_key_map, auto_lbl


def _format_spool_item(app, s):
    net = calculate_net_weight(s.get("weight_gross", "0"), s.get("spool_id", -1), app.spools, s.get("empty_weight"))
    color_clean = re.sub(r"\s*\(\s*#[0-9a-fA-F]{6}\s*\)", "", s.get("color", "")).strip()
    s_type = str(s.get("type", "LAGER"))
    s_loc = str(s.get("loc_id", "-"))
    if s_type.startswith("AMS"):
        loc_info = f"{s_type}-{s_loc}"
    elif s_loc and s_loc != "-":
        loc_info = f"{s_type} {s_loc}"
    else:
        loc_info = s_type
    return f"[{s['id']}] {s.get('brand')} {color_clean} ({net}g) [{loc_info}]"


def _build_mapping_rows(app, container, job, printer, ams_ids, ext_loc, force_external, active_spools, spool_list, custom_locs, snaps):
    """Erstellt die Spulen-Zuweisungszeilen für einen Druckauftrag und liefert die Entry-Referenzen zurück."""
    total_weight = float(job.get("weight", 0.0) or 0.0)
    job_date_str = job.get("date") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mappings = job.get("mapping", []) or [{"ams": -1, "weight": total_weight}]
    valid_mappings = [m for m in mappings if float(m.get("weight", 0) or 0) > 0]
    if not valid_mappings:
        valid_mappings = [{"ams": -1, "weight": total_weight}]

    entries = []
    for m in valid_mappings:
        row = ttk.Frame(container)
        row.pack(fill="x", pady=3)

        raw_ams = m.get("ams", -1)
        ams_id_field = m.get("amsId", -1)
        slot_id_field = m.get("slotId", -1)
        weight = round(float(m.get("weight", 0.0) or 0.0), 1)
        best_match = None

        local_ams_idx = raw_ams // 4 if raw_ams >= 0 else -1
        is_external = (
            force_external
            or raw_ams in (-1, 254, 255)
            or ams_id_field in (254, 255)
            or slot_id_field in (254, 255)
            or (printer is not None and local_ams_idx >= len(ams_ids))
        )

        row_spool_list = list(spool_list)

        if not is_external:
            if printer and local_ams_idx < len(ams_ids):
                global_ams_id = ams_ids[local_ams_idx]
            else:
                global_ams_id = local_ams_idx + 1
            slot_num = (raw_ams % 4) + 1
            ams_name = f"AMS {global_ams_id}"
            lbl_text = f"{ams_name} Slot {slot_num}:"
            best_match = find_best_ams_spool(app, ams_name, slot_num, job_date_str=job_date_str, snaps=snaps)
        else:
            best_match, matched_loc = find_best_external_spool(
                app, ext_loc, job_date_str=job_date_str, mapping_entry=m, snaps=snaps
            )
            lbl_text = f"Extern ({matched_loc}):" if matched_loc else "Extern/Trockner:"
            ext_priority = [_format_spool_item(app, s) for s in active_spools if s.get("type") == matched_loc or s.get("type") in custom_locs]
            ext_rest = [_format_spool_item(app, s) for s in active_spools if not (s.get("type") == matched_loc or s.get("type") in custom_locs)]
            row_spool_list = ext_priority + ext_rest

        ttk.Label(row, text=lbl_text, width=15, font=("Segoe UI", 8, "bold")).pack(side="left")

        combo = ttk.Combobox(row, values=row_spool_list, width=24, font=("Segoe UI", 8))
        combo.pack(side="left", padx=4, fill="x", expand=True)

        if best_match:
            target_prefix = f"[{best_match['id']}] "
            for sp_item in row_spool_list:
                if sp_item.startswith(target_prefix):
                    combo.set(sp_item)
                    break
        elif row_spool_list:
            combo.current(0)

        ent_w = ttk.Entry(row, width=6, justify="right", font=("Segoe UI", 8, "bold"))
        ent_w.pack(side="left")
        ent_w.insert(0, str(weight))
        ttk.Label(row, text="g", font=("Segoe UI", 8)).pack(side="left")

        entries.append({"combo": combo, "weight_entry": ent_w})

    return entries


def _extract_entries_from_widgets(widget_entries):
    parsed = []
    for e in widget_entries:
        sel = e["combo"].get()
        try:
            w_val = float(e["weight_entry"].get().replace(",", "."))
        except ValueError:
            continue
        if w_val <= 0:
            continue
        if sel and sel.startswith("[") and "]" in sel:
            spool_id = sel.split("]")[0][1:]
            parsed.append((spool_id, w_val))
    return parsed


def show_smart_deduction_panel(app, job, parent_win, tree_widget, refresh_tree=None, override_source=None):
    """Öffnet das Smart-Match Side-Panel für einen einzelnen Cloud-Druckauftrag."""
    side_panel = getattr(parent_win, "side_panel", None)
    main_content = getattr(parent_win, "main_content", None)
    if not side_panel or not main_content:
        return

    for widget in side_panel.winfo_children():
        widget.destroy()

    side_panel.pack(side="right", fill="y", before=main_content)

    header = ttk.Frame(side_panel)
    header.pack(fill="x", pady=10, padx=10)
    ttk.Label(header, text="🧠 Smart-Match", font=("Segoe UI", 12, "bold")).pack(side="left")
    ttk.Button(header, text="❌", width=3, command=side_panel.pack_forget).pack(side="right")
    ttk.Separator(side_panel, orient="horizontal").pack(fill="x")

    content_frm = ttk.Frame(side_panel, padding=15)
    content_frm.pack(fill="both", expand=True)

    model = job.get("name", "Unbekannt")
    total_weight = float(job.get("weight", 0.0) or 0.0)
    job_dev_id = str(job.get("deviceId", "")).strip()

    ttk.Label(content_frm, text=f"{model}", font=("Segoe UI", 11, "bold"), wraplength=410, justify="center").pack(pady=(5, 5))

    printer, ams_ids, ext_loc, force_external, active_source_key, _ = resolve_cloud_job_source(
        app, job, override_source=override_source
    )
    duration, _, _, _, strom_kosten = compute_job_cost_params(app, job, printer)

    info_str = f"Verbrauch: {total_weight:.1f}g"
    if duration > 0:
        info_str += f"\nZeit: {duration:.1f}h | Strom: {strom_kosten:.2f} €"
    ttk.Label(content_frm, text=info_str, font=("Segoe UI", 9), foreground="#0078D7", justify="center").pack(pady=5)

    # Drucker / Quelle Schnellauswahl
    src_frm = ttk.LabelFrame(content_frm, text="🖨️ Drucker / Material-Quelle", padding=6)
    src_frm.pack(fill="x", pady=(4, 10))

    source_options, source_key_map, auto_lbl = _build_source_options(app)
    combo_src = ttk.Combobox(src_frm, values=source_options, state="readonly", font=("Segoe UI", 9))
    combo_src.pack(fill="x")
    selected_src_lbl = next((lbl for lbl, k in source_key_map.items() if k == active_source_key), auto_lbl)
    combo_src.set(selected_src_lbl)

    def on_source_change(event=None):
        chosen_lbl = combo_src.get()
        chosen_key = source_key_map.get(chosen_lbl, "AUTO")
        if job_dev_id:
            cloud_map = app.settings.get("cloud_device_map", {})
            if chosen_key == "AUTO":
                cloud_map.pop(job_dev_id, None)
            else:
                cloud_map[job_dev_id] = chosen_key
            app.settings["cloud_device_map"] = cloud_map
            if chosen_key.startswith("PRN:"):
                p_id = chosen_key[4:]
                for p in app.settings.get("printers", []):
                    if str(p.get("id")) == p_id and not str(p.get("serial", "")).strip():
                        p["serial"] = job_dev_id
            app.data_manager.save_settings(app.settings)
            if refresh_tree:
                try:
                    refresh_tree()
                except Exception:
                    pass
        show_smart_deduction_panel(app, job, parent_win, tree_widget, refresh_tree, override_source=chosen_key)

    combo_src.bind("<<ComboboxSelected>>", on_source_change)

    active_spools = [s for s in app.inventory if s.get("type") != "VERBRAUCHT"]
    spool_list = [_format_spool_item(app, s) for s in active_spools]
    custom_locs = [x.strip() for x in app.settings.get("custom_locs", "").split(",") if x.strip()]
    snaps = _load_ams_snapshots(app)

    entries = _build_mapping_rows(
        app, content_frm, job, printer, ams_ids, ext_loc, force_external, active_spools, spool_list, custom_locs, snaps
    )

    def confirm():
        parsed_entries = _extract_entries_from_widgets(entries)
        summary = apply_cloud_deductions(app, [{"job": job, "printer": printer, "entries": parsed_entries}])
        if summary["jobs_count"] > 0:
            if refresh_tree:
                try:
                    refresh_tree()
                except Exception:
                    pass
            side_panel.pack_forget()
            if hasattr(app, "show_custom_toast"):
                app.show_custom_toast(
                    "💰 Filament verrechnet",
                    f"Verbrauch: {summary['total_deducted']:.1f}g\nGesamtkosten: {summary['total_cost']:.2f} €",
                )
        else:
            messagebox.showerror("Fehler", "Es wurden keine gültigen Gewichte eingetragen.", parent=parent_win)

    ttk.Button(content_frm, text="✅ Jetzt Abziehen", style="Accent.TButton", command=confirm).pack(side="bottom", pady=15)


def show_batch_deduction_panel(app, jobs, parent_win, tree_widget, refresh_tree=None, override_source=None):
    """Öffnet das Sammel-Abzug Side-Panel für mehrere gleichzeitig ausgewählte Cloud-Druckaufträge."""
    side_panel = getattr(parent_win, "side_panel", None)
    main_content = getattr(parent_win, "main_content", None)
    if not side_panel or not main_content:
        return

    for widget in side_panel.winfo_children():
        widget.destroy()

    side_panel.pack(side="right", fill="y", before=main_content)

    # Header
    header = ttk.Frame(side_panel)
    header.pack(fill="x", pady=10, padx=10)
    ttk.Label(header, text=f"🧠 Sammel-Abzug ({len(jobs)} Aufträge)", font=("Segoe UI", 12, "bold")).pack(side="left")
    ttk.Button(header, text="❌", width=3, command=side_panel.pack_forget).pack(side="right")
    ttk.Separator(side_panel, orient="horizontal").pack(fill="x")

    # Footer zuerst packen, damit Buttons immer unten sichtbar bleiben
    footer = ttk.Frame(side_panel, padding=10)
    footer.pack(side="bottom", fill="x")
    lbl_summary = ttk.Label(footer, text="", font=("Segoe UI", 9, "bold"), foreground="#0078D7")
    lbl_summary.pack(fill="x", pady=(0, 6))

    # Optionaler globaler Quellen-Override für alle markierten Jobs
    top_ctrl = ttk.Frame(side_panel, padding=(10, 8, 10, 4))
    top_ctrl.pack(fill="x")
    src_frm = ttk.LabelFrame(top_ctrl, text="🖨️ Quelle für alle markierten Aufträge (optional)", padding=5)
    src_frm.pack(fill="x")

    source_options, source_key_map, auto_lbl = _build_source_options(app)
    combo_src = ttk.Combobox(src_frm, values=source_options, state="readonly", font=("Segoe UI", 9))
    combo_src.pack(fill="x")
    selected_src_lbl = next((lbl for lbl, k in source_key_map.items() if k == (override_source or "AUTO")), auto_lbl)
    combo_src.set(selected_src_lbl)

    def on_batch_source_change(event=None):
        chosen_key = source_key_map.get(combo_src.get(), "AUTO")
        show_batch_deduction_panel(
            app,
            jobs,
            parent_win,
            tree_widget,
            refresh_tree=refresh_tree,
            override_source=(None if chosen_key == "AUTO" else chosen_key),
        )

    combo_src.bind("<<ComboboxSelected>>", on_batch_source_change)

    # Scrollbarer Bereich für alle Job-Karten
    scroll_area = ScrollableFrame(side_panel)
    scroll_area.pack(fill="both", expand=True, padx=6, pady=4)

    deducted_ids = set(str(x) for x in app.settings.get("deducted_cloud_jobs", []))
    active_spools = [s for s in app.inventory if s.get("type") != "VERBRAUCHT"]
    spool_list = [_format_spool_item(app, s) for s in active_spools]
    custom_locs = [x.strip() for x in app.settings.get("custom_locs", "").split(",") if x.strip()]
    snaps = _load_ams_snapshots(app)

    job_controls = []

    def update_summary():
        selected_cnt = 0
        total_g = 0.0
        for jc in job_controls:
            if jc["var_include"].get():
                selected_cnt += 1
                for e in jc["entries"]:
                    try:
                        total_g += max(0.0, float(e["weight_entry"].get().replace(",", ".")))
                    except ValueError:
                        pass
        lbl_summary.config(text=f"Aktiv: {selected_cnt} / {len(jobs)} Aufträge  |  Gesamt: {total_g:.1f} g")
        btn_confirm.config(
            text=f"✅ {selected_cnt} Aufträge jetzt abziehen" if selected_cnt != 1 else "✅ 1 Auftrag jetzt abziehen",
            state=("normal" if selected_cnt > 0 else "disabled"),
        )

    for idx, job in enumerate(jobs, start=1):
        job_id = str(job.get("id", ""))
        already_done = job_id in deducted_ids
        model = job.get("name", "Unbekannt")
        total_w = float(job.get("weight", 0.0) or 0.0)
        date_short = str(job.get("date", "")).replace("Z", "")

        printer, ams_ids, ext_loc, force_external, _, src_label = resolve_cloud_job_source(
            app, job, override_source=override_source
        )

        card_title = f"#{idx} {model[:36]}{'…' if len(model) > 36 else ''}"
        card = ttk.LabelFrame(scroll_area.inner, text=card_title, padding=6)
        card.pack(fill="x", padx=4, pady=4)

        var_inc = tk.BooleanVar(value=(not already_done))
        meta_row = ttk.Frame(card)
        meta_row.pack(fill="x", pady=(0, 4))

        chk_text = f"{total_w:.1f}g  •  {src_label}  •  {date_short}"
        if already_done:
            chk_text += "  (bereits abgezogen)"
        ttk.Checkbutton(meta_row, text=chk_text, variable=var_inc, command=update_summary).pack(side="left", anchor="w")

        entries = _build_mapping_rows(
            app, card, job, printer, ams_ids, ext_loc, force_external, active_spools, spool_list, custom_locs, snaps
        )
        for e in entries:
            e["weight_entry"].bind("<KeyRelease>", lambda _ev: update_summary())

        job_controls.append({"job": job, "printer": printer, "var_include": var_inc, "entries": entries})

    def confirm_batch():
        batches = []
        for jc in job_controls:
            if not jc["var_include"].get():
                continue
            parsed_entries = _extract_entries_from_widgets(jc["entries"])
            if parsed_entries:
                batches.append({"job": jc["job"], "printer": jc["printer"], "entries": parsed_entries})

        if not batches:
            messagebox.showerror("Fehler", "Bitte mindestens einen Auftrag mit gültigem Gewicht auswählen.", parent=parent_win)
            return

        summary = apply_cloud_deductions(app, batches)
        if summary["jobs_count"] > 0:
            if refresh_tree:
                try:
                    refresh_tree()
                except Exception:
                    pass
            side_panel.pack_forget()
            if hasattr(app, "show_custom_toast"):
                app.show_custom_toast(
                    f"💰 {summary['jobs_count']} Aufträge verrechnet",
                    f"Gesamtverbrauch: {summary['total_deducted']:.1f}g\nGesamtkosten: {summary['total_cost']:.2f} €",
                )
        else:
            messagebox.showerror("Fehler", "Es konnten keine gültigen Spulen/Gewichte verbucht werden.", parent=parent_win)

    btn_confirm = ttk.Button(footer, text="", style="Accent.TButton", command=confirm_batch)
    btn_confirm.pack(fill="x")
    update_summary()


def show_cloud_history_dialog(app, history_data, login_dialog=None):
    """Zeigt die Cloud-Historie mit Status-Tracking, Mehrfachauswahl (Sammel-Abzug & Mehrfach-Ignorieren) und Filter an."""
    if login_dialog:
        login_dialog.destroy()

    win = tk.Toplevel(app.root)
    win.title("📋 Cloud Historie - Zuweisen oder Ignorieren")
    win.geometry("1180x680")
    win.configure(bg=app.root.cget("bg"))
    win.attributes("-topmost", True)
    center_window(win, app.root)

    master_frame = ttk.Frame(win)
    master_frame.pack(fill="both", expand=True)
    setattr(win, "master_frame", master_frame)

    side_panel = ttk.Frame(master_frame, width=490, relief="solid", borderwidth=1)
    side_panel.pack_propagate(False)
    setattr(win, "side_panel", side_panel)

    main_content = ttk.Frame(master_frame)
    main_content.pack(side="left", fill="both", expand=True)
    setattr(win, "main_content", main_content)

    # Kopfzeile
    header = ttk.Frame(main_content)
    header.pack(fill="x", padx=10, pady=10)
    ttk.Label(header, text="Letzte erfolgreiche Druckaufträge aus der Cloud:", font=("Segoe UI", 12, "bold")).pack(side="left")

    app.var_hide_completed = tk.BooleanVar(value=app.settings.get("hide_completed_cloud_jobs", False))

    def toggle_filter():
        app.settings["hide_completed_cloud_jobs"] = app.var_hide_completed.get()
        app.data_manager.save_settings(app.settings)
        refresh_tree()

    ttk.Checkbutton(
        header,
        text="Erledigte/Ignorierte ausblenden",
        variable=app.var_hide_completed,
        command=toggle_filter,
    ).pack(side="right", padx=10)

    # Tabelle mit Mehrfachauswahl
    columns = ("status", "printer", "name", "weight", "date")
    tree = ttk.Treeview(main_content, columns=columns, show="headings", height=15, selectmode="extended")
    tree.heading("status", text="Status")
    tree.heading("printer", text="Drucker / Quelle")
    tree.heading("name", text="Modell")
    tree.heading("weight", text="Verbrauch")
    tree.heading("date", text="Datum/Zeit")

    tree.column("status", width=110, anchor="center")
    tree.column("printer", width=160, anchor="w")
    tree.column("name", width=310)
    tree.column("weight", width=80, anchor="e")
    tree.column("date", width=140)

    tree.tag_configure("done", foreground="#28a745")
    tree.tag_configure("ignored", foreground="#6c757d")

    app.current_cloud_jobs = {str(job.get("id", "")): job for job in history_data if "id" in job}

    def refresh_tree():
        for i in tree.get_children():
            tree.delete(i)

        deducted = app.settings.get("deducted_cloud_jobs", [])
        ignored = app.settings.get("ignored_cloud_jobs", [])
        hide = app.var_hide_completed.get()

        for job in history_data:
            job_id = str(job.get("id", ""))
            if not job_id:
                continue

            is_done = job_id in deducted
            is_ignored = job_id in ignored
            if hide and (is_done or is_ignored):
                continue

            if is_done:
                stat, tags = "✅ Abgezogen", ("done",)
            elif is_ignored:
                stat, tags = "🚫 Ignoriert", ("ignored",)
            else:
                stat, tags = "Offen", ("open",)

            _, _, _, _, _, prn_disp = resolve_cloud_job_source(app, job)
            tree.insert(
                "",
                "end",
                iid=job_id,
                values=(stat, prn_disp, job["name"], f"{job['weight']:.1f} g", job["date"]),
                tags=tags,
            )
        update_action_buttons()

    btn_frame = ttk.Frame(main_content)
    btn_frame.pack(fill="x", side="bottom", padx=10, pady=15)

    def update_action_buttons(event=None):
        count = len(tree.selection())
        if count > 1:
            btn_deduct.config(text=f"✅ Abziehen ({count})")
            btn_ignore.config(text=f"🚫 Ignorieren ({count})")
        else:
            btn_deduct.config(text="✅ Abziehen")
            btn_ignore.config(text="🚫 Ignorieren")

    def on_deduct_click(event=None):
        sel = tree.selection()
        if not sel:
            return
        selected_jobs = [app.current_cloud_jobs[jid] for jid in sel if jid in app.current_cloud_jobs]
        if not selected_jobs:
            return
        if len(selected_jobs) == 1:
            show_smart_deduction_panel(app, selected_jobs[0], win, tree, refresh_tree)
        else:
            show_batch_deduction_panel(app, selected_jobs, win, tree, refresh_tree)

    def on_ignore_toggle():
        sel = tree.selection()
        if not sel:
            return
        toggle_ignore_cloud_jobs(app, list(sel))
        refresh_tree()

    def select_all_open():
        open_ids = [iid for iid in tree.get_children() if "open" in tree.item(iid, "tags")]
        tree.selection_set(open_ids)
        update_action_buttons()

    def select_all_visible(event=None):
        tree.selection_set(tree.get_children())
        update_action_buttons()
        return "break"

    tree.bind("<<TreeviewSelect>>", update_action_buttons)
    tree.bind("<Double-1>", on_deduct_click)
    tree.bind("<Control-a>", select_all_visible)

    btn_deduct = ttk.Button(btn_frame, text="✅ Abziehen", style="Accent.TButton", command=on_deduct_click)
    btn_deduct.pack(side="left", padx=5)
    btn_ignore = ttk.Button(btn_frame, text="🚫 Ignorieren", command=on_ignore_toggle)
    btn_ignore.pack(side="left", padx=5)
    ttk.Button(btn_frame, text="☑️ Alle offenen", command=select_all_open).pack(side="left", padx=5)
    ttk.Button(btn_frame, text="Schließen", command=win.destroy).pack(side="right", padx=5)

    tree.pack(fill="both", expand=True, padx=10, pady=(10, 0))
    refresh_tree()
    return win


def show_cloud_login_dialog(app):
    """Öffnet den Login-Dialog für die Bambu Cloud mit Passwort-Speicher-Option."""
    dialog = tk.Toplevel(app.root)
    dialog.title("☁️ Bambu Cloud Login")
    dialog.geometry("450x550")
    dialog.configure(bg=app.root.cget("bg"))
    center_window(dialog, app.root)

    ttk.Label(dialog, text="Bambu Cloud Login", font=("Segoe UI", 16, "bold"), foreground="#0078d7").pack(pady=(15, 5))

    frm = ttk.Frame(dialog, padding=20)
    frm.pack(fill="both", expand=True)

    ttk.Label(frm, text="Bambu E-Mail:").pack(anchor="w")
    ent_email = ttk.Entry(frm, width=40)
    ent_email.pack(fill="x", pady=(0, 10))
    ent_email.insert(0, app.settings.get("bambu_cloud_email", ""))

    ttk.Label(frm, text="Passwort:").pack(anchor="w")
    ent_pass = ttk.Entry(frm, width=40, show="*")
    ent_pass.pack(fill="x", pady=(0, 5))
    ent_pass.insert(0, app.settings.get("bambu_cloud_password", ""))

    app.var_save_pass = tk.BooleanVar(value=bool(app.settings.get("bambu_cloud_password")))
    ttk.Checkbutton(frm, text="Passwort lokal speichern", variable=app.var_save_pass).pack(anchor="w", pady=(0, 15))

    lbl_status = ttk.Label(frm, text="", foreground="#bbb", wraplength=350)
    lbl_status.pack(pady=5)

    def perform_sync():
        email = ent_email.get().strip()
        password = ent_pass.get().strip()
        if not email or not password:
            lbl_status.config(text="Bitte Daten eingeben!", foreground="red")
            return

        app.settings["bambu_cloud_email"] = email
        app.settings["bambu_cloud_password"] = password if app.var_save_pass.get() else ""
        app.data_manager.save_settings(app.settings)
        lbl_status.config(text="Verbindung wird aufgebaut...", foreground="#0078d7")

        def cloud_thread(auth_code=None):
            cloud = BambuCloudAPI()
            success, tokens = cloud.login(email, password, auth_code)
            if success and isinstance(tokens, dict):
                app.settings["bambu_cloud_access_token"] = tokens.get("access", "")
                app.data_manager.save_settings(app.settings)
                app.root.after(0, lambda: lbl_status.config(text="Lade Historie...", foreground="#0078d7"))
                h_success, h_data = cloud.fetch_print_history(limit=15)
                if h_success:
                    app.root.after(0, lambda: show_cloud_history_dialog(app, h_data, dialog))
            else:
                msg_str = str(tokens).lower()
                if tokens == "2FA_REQUIRED" or "code" in msg_str:
                    app.root.after(0, ask_for_2fa)
                else:
                    app.root.after(0, lambda: lbl_status.config(text=f"Fehler: {tokens}", foreground="red"))

        def ask_for_2fa():
            code = simpledialog.askstring("🔒 Bambu 2FA", "Code aus der E-Mail eingeben:", parent=dialog)
            if code:
                lbl_status.config(text="Prüfe Code...", foreground="#0078d7")
                threading.Thread(target=lambda: cloud_thread(code), daemon=True).start()

        threading.Thread(target=lambda: cloud_thread(None), daemon=True).start()

    ttk.Button(frm, text="🔄 Login mit E-Mail & Passwort", command=perform_sync, style="Accent.TButton").pack(fill="x", pady=10)

    ttk.Separator(frm, orient="horizontal").pack(fill="x", pady=15)
    ttk.Label(frm, text="Alternative: Sicherer Browser-Login", font=("Segoe UI", 9, "bold")).pack(pady=(0, 5))

    def start_browser_login():
        lbl_status.config(text="🌐 Bitte im Browser anmelden...", foreground="#0078d7")

        def on_complete(success, message):
            if success:
                app.settings["bambu_cloud_access_token"] = message
                app.data_manager.save_settings(app.settings)
                app.root.after(0, lambda: lbl_status.config(text="✅ Login erfolgreich! Lade Daten...", foreground="green"))
                cloud = BambuCloudAPI()
                cloud.set_auth_token(message)
                h_success, h_data = cloud.fetch_print_history(limit=15)
                if h_success:
                    app.root.after(0, lambda: show_cloud_history_dialog(app, h_data, dialog))
            else:
                app.root.after(0, lambda: lbl_status.config(text=f"❌ Fehler: {message}", foreground="red"))

        cloud_api = BambuCloudAPI()
        cloud_api.login_via_browser(on_complete)

    ttk.Button(frm, text="🌐 Anmelden via MakerWorld / Bambu Lab", command=start_browser_login).pack(fill="x", pady=5)


def open_bambu_cloud_sync(app):
    """Versucht erst den direkten Token-Login, sonst Login-Maske."""
    saved_access_token = app.settings.get("bambu_cloud_access_token")
    if saved_access_token:
        app.show_custom_toast("☁️ Bambu Cloud", "Lade Druckhistorie im Hintergrund...")

        def auto_login_thread():
            cloud = BambuCloudAPI()
            cloud.set_auth_token(saved_access_token)
            h_success, h_data = cloud.fetch_print_history(limit=15)
            if h_success:
                app.root.after(0, lambda: show_cloud_history_dialog(app, h_data, None))
            else:
                app.root.after(0, lambda: show_cloud_login_dialog(app))

        threading.Thread(target=auto_login_thread, daemon=True).start()
    else:
        show_cloud_login_dialog(app)
