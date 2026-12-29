import os
import tkinter as tk
from unittest.mock import MagicMock, patch

import pytest

from core.cloud_sync_ui import apply_cloud_deductions
from core.logic import calculate_net_weight
from core.pdf_exporter import generate_inventory_pdf
from core.print_queue import (
    PrintQueueDialog,
    calculate_job_cost_breakdown,
    is_job_completed,
    recalculate_job_costs,
    recalculate_open_jobs,
    resolve_printer_cost_rates,
)
from core.utils import get_colors_from_text
from filament_gui import FilamentApp


# --- 1. Optionale Drucker-Abschreibung (AfA) & Nachkalkulation ---

def test_resolve_printer_cost_rates_optional_depreciation():
    # Default: depreciation is 0.0 (disabled / optional)
    rates_default = resolve_printer_cost_rates({"kwh_price": 0.30, "printer_watts": 150, "wear_per_hour": 0.20})
    assert rates_default["depreciation_per_hour"] == 0.0

    # Global direct depreciation
    rates_global = resolve_printer_cost_rates({"depreciation_per_hour": 0.50})
    assert rates_global["depreciation_per_hour"] == pytest.approx(0.50)

    # Global computed from purchase price / lifespan hours
    rates_calc = resolve_printer_cost_rates({"printer_purchase_price": 1000.0, "printer_lifespan_hours": 2500.0})
    assert rates_calc["depreciation_per_hour"] == pytest.approx(0.40)

    # Per-printer override wins over global
    printer_custom = {"id": "p1", "depreciation_per_hour": 0.75}
    rates_printer = resolve_printer_cost_rates({"depreciation_per_hour": 0.20}, printer=printer_custom)
    assert rates_printer["depreciation_per_hour"] == pytest.approx(0.75)

    # Per-printer explicit 0.0 disables global depreciation for that printer
    printer_zero = {"id": "p2", "depreciation_per_hour": 0.0}
    rates_zero = resolve_printer_cost_rates({"depreciation_per_hour": 0.50}, printer=printer_zero)
    assert rates_zero["depreciation_per_hour"] == 0.0

    # Per-printer blank (None) falls back to global
    printer_blank = {"id": "p3", "depreciation_per_hour": None}
    rates_fallback = resolve_printer_cost_rates({"depreciation_per_hour": 0.35}, printer=printer_blank)
    assert rates_fallback["depreciation_per_hour"] == pytest.approx(0.35)


def test_print_queue_breakdown_shows_depreciation_only_when_positive(tk_root):
    app = MagicMock()
    app.settings = {
        "kwh_price": 0.30,
        "printer_watts": 150,
        "wear_per_hour": 0.20,
        "depreciation_per_hour": 0.50,
        "profit_margin": 10,
    }
    app.inventory = [
        {"id": 1, "brand": "Bambu", "color": "Red", "price": 20.0, "capacity": 1000.0, "type": "REGAL", "weight_gross": 1200}
    ]
    app.data_manager = MagicMock()
    app.data_manager.load_jobs.return_value = []
    app.data_manager.load_projects.return_value = []

    dialog = PrintQueueDialog(tk_root, app)
    dialog.ent_print_hours.delete(0, tk.END)
    dialog.ent_print_hours.insert(0, "2")
    dialog.ent_print_mins.delete(0, tk.END)
    dialog.ent_print_mins.insert(0, "0")
    dialog.add_spool_row(1, 150.0)
    dialog.recalculate_price()

    # Material 3.00 + Strom 0.09 + Wear 0.40 + Depreciation 1.00 = 4.49
    # VK (+10%) = 4.939 -> 4.94
    assert "4.49" in dialog.lbl_calc_price.cget("text")
    assert "4.94" in dialog.lbl_calc_price.cget("text")
    assert "Abschreibung: 1.00 €" in dialog.lbl_calc_breakdown.cget("text")

    # Disable depreciation -> hidden from breakdown again
    app.settings["depreciation_per_hour"] = 0.0
    dialog.recalculate_price()
    assert "Abschreibung:" not in dialog.lbl_calc_breakdown.cget("text")
    assert "3.49" in dialog.lbl_calc_price.cget("text")

    dialog.destroy()


def test_recalculate_open_jobs_skips_completed_and_preserves_actual_revenue():
    inventory = [
        {"id": "1", "brand": "Bambu", "price": 25.0, "capacity": 1000.0},
    ]
    old_settings = {
        "kwh_price": 0.30,
        "printer_watts": 150,
        "wear_per_hour": 0.20,
        "depreciation_per_hour": 0.0,
        "profit_margin": 20,
    }
    new_settings = {
        "kwh_price": 0.40,
        "printer_watts": 150,
        "wear_per_hour": 0.25,
        "depreciation_per_hour": 0.50,
        "profit_margin": 30,
    }

    open_job = {
        "id": "j1",
        "title": "Offener Auftrag",
        "status": "Geplant",
        "quantity": 2,
        "print_time": 2.0,
        "spool_weights": {"1": 100.0},
        "other_expenses": 1.0,
        "actual_sell_price": 15.0,
    }
    done_job = {
        "id": "j2",
        "title": "Verkaufter Auftrag",
        "status": "Erledigt ✅",
        "quantity": 1,
        "print_time": 2.0,
        "spool_weights": {"1": 100.0},
        "other_expenses": 0.0,
        "actual_sell_price": 12.0,
    }

    recalculate_job_costs(open_job, old_settings, inventory)
    recalculate_job_costs(done_job, old_settings, inventory)
    done_cost_before = done_job["total_cost"]
    done_sell_before = done_job["sell_price"]

    summary = recalculate_open_jobs([open_job, done_job], new_settings, inventory)

    assert summary["recalculated"] == 1
    assert summary["skipped_completed"] == 1
    assert summary["changed"] == 1

    # Erledigter Auftrag MUSS komplett unverändert bleiben!
    assert is_job_completed(done_job)
    assert done_job["total_cost"] == done_cost_before
    assert done_job["sell_price"] == done_sell_before
    assert done_job["actual_sell_price"] == 12.0

    # Offener Auftrag wurde aktualisiert, Ist-Erlös bleibt erhalten
    # 1 Stk: Mat 2.50 + Strom (2 * 0.15 * 0.40 = 0.12) + Wear (0.50) + AfA (1.00) = 4.12
    # 2 Stk + 1.00 Sonstiges = 9.24 EK
    assert open_job["total_cost"] == pytest.approx(9.24, abs=0.01)
    assert open_job["depreciation_cost"] == pytest.approx(2.00, abs=0.01)
    assert open_job["actual_sell_price"] == 15.0


def test_cloud_deduction_includes_optional_depreciation():
    app = MagicMock()
    app.settings = {
        "kwh_price": 0.30,
        "printer_watts": 100,
        "wear_per_hour": 0.20,
        "depreciation_per_hour": 0.60,
        "profit_margin": 0,
        "deducted_cloud_jobs": [],
        "ignored_cloud_jobs": [],
    }
    app.inventory = [
        {"id": "10", "brand": "Bambu", "price": 20.0, "capacity": 1000.0, "weight_gross": 1000.0, "history": []}
    ]
    app.data_manager = MagicMock()

    job = {"id": "c1", "name": "TestPrint", "weight": 100.0, "duration_h": 2.0, "date": "2026-12-29 10:00:00"}
    res = apply_cloud_deductions(app, [{"job": job, "printer": None, "entries": [("10", 100.0)]}])

    # Mat 2.00 + Strom (2*0.1*0.3=0.06) + Wear (0.40) + AfA (1.20) = 3.66
    assert res["jobs_count"] == 1
    assert res["total_cost"] == pytest.approx(3.66, abs=0.01)
    assert app.inventory[0]["history"][-1]["cost"] == "3.66 €"


# --- 2. Kaufdatum: Sortierung & PDF-Export ---

def test_purchase_date_sorting_chronological():
    app = MagicMock(spec=FilamentApp)
    app._parse_date_sort_key = FilamentApp._parse_date_sort_key
    app.settings = {}
    app.spools = []
    app.inventory = [
        {"id": 1, "type": "REGAL", "loc_id": "1", "purchase_date": "15.03.2026"},
        {"id": 2, "type": "REGAL", "loc_id": "2", "purchase_date": "2025-11-01"},
        {"id": 3, "type": "REGAL", "loc_id": "3", "purchase_date": "02.01.2026"},
        {"id": 4, "type": "REGAL", "loc_id": "4", "purchase_date": ""},
    ]
    app.current_sort_col = "purchase_date"
    app.current_sort_reverse = False

    FilamentApp._sort_inventory(app)
    ids = [i["id"] for i in app.inventory]
    # Empty first, then 2025-11-01, 2026-01-02, 2026-03-15
    assert ids == [4, 2, 3, 1]


def test_pdf_export_supports_purchase_date_column(tmp_path):
    pdf_path = str(tmp_path / "purchase_date_export.pdf")
    app = MagicMock()
    app.spools = [{"id": 1, "name": "Bambu", "weight": 250}]
    app.settings = {"colors": []}
    app.filter_mat_var.get.return_value = "Alle Materialien"
    app.filter_color_var.get.return_value = "Alle Farben"
    app.filter_loc_var.get.return_value = "Alle Orte"
    app.filter_brand_var.get.return_value = "Alle Hersteller"
    app.search_var.get.return_value = ""

    items = [
        {
            "id": "1",
            "brand": "Bambu",
            "material": "PLA",
            "subtype": "Matte",
            "color": "Red",
            "type": "REGAL",
            "loc_id": "Fach 1 - Slot 1",
            "weight_gross": 1250,
            "spool_id": 1,
            "capacity": 1000,
            "purchase_date": "29.12.2026",
        }
    ]

    with patch("core.pdf_exporter.filedialog.asksaveasfilename", return_value=pdf_path), \
         patch("core.pdf_exporter.messagebox.askyesno", return_value=False):
        generate_inventory_pdf(app, items, ["id", "brand", "purchase_date", "net_weight"], orientation="landscape")

    assert os.path.exists(pdf_path)
    assert os.path.getsize(pdf_path) > 1000


# --- 3. Vereinfachtes Anlegen: Freie Slots ---

def test_find_free_slots_shelf_and_ams():
    app = MagicMock(spec=FilamentApp)
    app.settings = {
        "shelves": "REGAL|2|2",
        "label_row": "Fach",
        "label_col": "Slot",
        "logistics_order": False,
        "double_depth": False,
    }
    app.inventory = [
        {"id": "1", "type": "REGAL", "loc_id": "Fach 1 - Slot 1"},
        {"id": "2", "type": "REGAL", "loc_id": "Fach 1 - Slot 2"},
        {"id": "3", "type": "AMS 1", "loc_id": "1"},
    ]

    free_shelf = FilamentApp.find_free_slots(app, "REGAL", count=3)
    assert free_shelf == ["Fach 2 - Slot 1", "Fach 2 - Slot 2"]

    free_ams = FilamentApp.find_free_slots(app, "AMS 1", count=2)
    assert free_ams == ["2", "3"]


# --- 4. Performance-Optimierungen ---

def test_calculate_net_weight_dict_fast_path_matches_list():
    spools_list = [{"id": 1, "weight": 250}, {"id": 2, "weight": 180}]
    spools_dict = {str(s["id"]): s["weight"] for s in spools_list}

    assert calculate_net_weight(1250, 1, spools_dict) == calculate_net_weight(1250, 1, spools_list) == 1000
    assert calculate_net_weight("1180,5", "2", spools_dict) == calculate_net_weight("1180,5", "2", spools_list) == 1000
    assert calculate_net_weight(1200, -1, spools_dict, custom_empty=210) == 990


def test_get_colors_from_text_cache_returns_fresh_copy():
    c1 = get_colors_from_text("Red / Blue")
    assert len(c1) == 2
    # Mutating returned list must NOT poison the lru_cache!
    c1.append("#000000")
    c2 = get_colors_from_text("Red / Blue")
    assert len(c2) == 2
    assert c2 != c1


# --- 5. Spulen-UX, Leergewicht-Sync, Refill & SpoolManager-Fix ---

def test_spool_manager_update_spool_works_with_int_ids(tk_root):
    from core.spool_manager import SpoolManager

    dm = MagicMock()
    spools = [{"id": 1, "name": "Bambu Lab", "weight": 250}]
    dm.load_all.return_value = ([], {}, spools)
    on_close_cb = MagicMock()

    mgr = SpoolManager(tk_root, dm, on_close_cb, prefill_name="Custom", prefill_weight="210")
    assert mgr.ent_name.get() == "Custom"
    assert mgr.ent_weight.get() == "210"

    mgr.tree.selection_set("1")
    mgr.on_select(None)
    mgr.ent_name.delete(0, tk.END)
    mgr.ent_name.insert(0, "Bambu Lab Reusable")
    mgr.ent_weight.delete(0, tk.END)
    mgr.ent_weight.insert(0, "245")
    mgr.update_spool()

    assert spools[0]["name"] == "Bambu Lab Reusable"
    assert spools[0]["weight"] == 245
    dm.save_spools.assert_called()
    mgr.destroy()


def test_shopping_list_shows_refill_badge_and_handles_int_ids(tk_root):
    from core.shopping_list import ShoppingListDialog

    app = MagicMock()
    app.settings = {"use_affiliate": False}
    inventory = [
        {"id": 7, "brand": "Bambu", "color": "Black", "material": "PLA", "reorder": True, "is_refill": True, "price": "19.99", "link": "https://example.com"},
        {"id": 8, "brand": "eSun", "color": "White", "material": "PETG", "reorder": True, "is_refill": False, "price": "22.00"},
    ]

    dlg = ShoppingListDialog(tk_root, inventory, app)
    vals_refill = dlg.tree.item("7", "values")
    vals_normal = dlg.tree.item("8", "values")
    assert "Refill" in vals_refill[-1]
    assert "Refill" not in vals_normal[-1]

    dlg.tree.selection_set("7")
    with patch("core.shopping_list.webbrowser.open") as mock_open:
        dlg.open_shop_link()
        mock_open.assert_called_once_with("https://example.com")

    dlg.destroy()


def test_manual_empty_weight_switches_dropdown_to_custom():
    app = MagicMock(spec=FilamentApp)
    app.CUSTOM_SPOOL_OPTION = "— Eigenes —"
    app._empty_weight_sync_guard = False
    app.combo_spool = MagicMock()
    app.combo_spool.get.return_value = "1 - Bambu Lab (250g)"
    app.get_selected_spool_id = lambda: FilamentApp.get_selected_spool_id(app)

    FilamentApp._on_manual_empty_weight_key(app)

    app.combo_spool.set.assert_called_once_with("— Eigenes —")
    assert app.last_selected_spool_id == -1
    app._auto_update_gross_for_new_spool.assert_called_once()
    app.update_net_weight_display.assert_called_once()


def test_auto_derive_empty_from_gross_on_new_spool(tk_root):
    app = MagicMock(spec=FilamentApp)
    app.CUSTOM_SPOOL_OPTION = "— Eigenes —"
    app._auto_gross_guard = False
    app._empty_weight_sync_guard = False
    app._empty_auto_derived = False
    app._is_new_spool_mode = lambda: True
    app.get_selected_spool_id = lambda: -1
    app.var_capacity = tk.StringVar(master=tk_root, value="1000")
    app.var_gross = tk.StringVar(master=tk_root, value="1222")
    app.var_custom_empty = tk.StringVar(master=tk_root, value="")
    app._set_empty_weight_field = lambda val: FilamentApp._set_empty_weight_field(app, val)

    FilamentApp._auto_derive_empty_from_gross(app)
    assert app.var_custom_empty.get() == "222"
    assert app._empty_auto_derived is True

    # Editing gross live updates auto-derived empty weight
    app.var_gross.set("1240")
    FilamentApp._auto_derive_empty_from_gross(app)
    assert app.var_custom_empty.get() == "240"

    # Dropping below capacity clears auto-derived empty weight
    app.var_gross.set("850")
    FilamentApp._auto_derive_empty_from_gross(app)
    assert app.var_custom_empty.get() == ""
    assert app._empty_auto_derived is False


def test_select_next_free_slot_auto_switches_from_lager_to_first_free_shelf():
    app = MagicMock(spec=FilamentApp)
    app.settings = {
        "shelves": "REGAL|1|2",
        "label_row": "Fach",
        "label_col": "Slot",
        "logistics_order": False,
        "double_depth": False,
    }
    app.inventory = [
        {"id": "1", "type": "REGAL", "loc_id": "Fach 1 - Slot 1"},
    ]
    app.combo_type = MagicMock()
    app.combo_type.get.return_value = "LAGER"
    app.combo_loc_id = MagicMock()
    app.combo_loc_id.get.return_value = "-"
    app.find_free_slots = lambda loc, count=1, start_slot=None: FilamentApp.find_free_slots(app, loc, count, start_slot)

    FilamentApp.select_next_free_slot(app)

    app.combo_type.set.assert_called_once_with("REGAL")
    app.update_slot_dropdown.assert_called_once()
    app.combo_loc_id.set.assert_called_once_with("Fach 1 - Slot 2")
    app.show_custom_toast.assert_called_once()


def test_get_latest_exe_asset_prefers_installer_or_portable():
    import io
    import json
    from core.logic import get_latest_exe_asset

    payload = json.dumps({
        "assets": [
            {"name": "VibeSpool_Win.exe", "browser_download_url": "https://example.com/VibeSpool_Win.exe"},
            {"name": "VibeSpool_Setup.exe", "browser_download_url": "https://example.com/VibeSpool_Setup.exe"},
            {"name": "VibeSpool_Mac.zip", "browser_download_url": "https://example.com/VibeSpool_Mac.zip"},
        ]
    }).encode("utf-8")

    class _Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    with patch("core.logic.urllib.request.urlopen", side_effect=lambda *a, **k: _Resp(payload)):
        name_setup, url_setup = get_latest_exe_asset("SirMetalizer/VibeSpool", prefer_installer=True)
        name_port, url_port = get_latest_exe_asset("SirMetalizer/VibeSpool", prefer_installer=False)

    assert name_setup == "VibeSpool_Setup.exe"
    assert url_setup.endswith("/VibeSpool_Setup.exe")
    assert name_port == "VibeSpool_Win.exe"
    assert url_port.endswith("/VibeSpool_Win.exe")




