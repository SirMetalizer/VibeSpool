# core/settings_dialog.py

import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, filedialog
import os
import re
from core.utils import center_window, ScrollableFrame
from core.logic import parse_shelves_string, serialize_shelves
from core.drying import get_default_drying_profiles, get_effective_drying_profiles
from core.constants import (
    DEFAULT_SETTINGS, MATERIALS, SUBTYPES, COMMON_COLORS, THEMES,
    COLOR_ACCENT, COLOR_DELETE, FONT_MAIN, FONT_BOLD
)

class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, data_manager, on_save, start_tab=0, app_instance=None):
        super().__init__(parent)
        self.configure(bg=parent.cget('bg'))
        self.data_manager = data_manager
        self.on_save = on_save
        self.app = app_instance
        _, self.settings, _ = self.data_manager.load_all(DEFAULT_SETTINGS)
        self.title("VibeSpool Einstellungen") 
        self.transient(parent)
        self.grab_set()
        
        geom = self.settings.get("settings_dialog_geometry")
        if geom:
            self.geometry(geom)
        else:
            self.geometry("950x650") 
            center_window(self, parent)
            
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # --- NEU: PanedWindow für die Einstellungen ---
        self.main_paned = ttk.PanedWindow(self, orient="horizontal")
        self.main_paned.pack(fill="both", expand=True)

        # Linke Seite: Das Notebook (Tabs)
        self.notebook_frame = ttk.Frame(self.main_paned)
        self.main_paned.add(self.notebook_frame, weight=1)

        footer_frm = ttk.Frame(self.notebook_frame)
        footer_frm.pack(side="bottom", fill="x", pady=(0, 10), padx=10)
        ttk.Button(footer_frm, text="Abbrechen", command=self.on_close).pack(side="right", padx=5)
        ttk.Button(footer_frm, text="💾 Änderungen Speichern", command=self.do_save, style="Accent.TButton").pack(side="right", padx=5)

        self.nb = ttk.Notebook(self.notebook_frame)
        self.nb.pack(fill="both", expand=True, padx=10, pady=10)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.toggle_side_panel(force_close=True))

        # Rechte Seite: Das Side-Panel (Initial versteckt)
        self.side_panel = ttk.Frame(self.main_paned, width=350, relief="solid", borderwidth=1)
        self.side_panel.pack_propagate(False)
        self.side_panel_open = False
        self.current_side_title = ""
        
        # TAB 1: LAGER
        tab_lager = ttk.Frame(self.nb, padding=15)
        self.nb.add(tab_lager, text="📦 Lager")
        ttk.Label(tab_lager, text="Regal-Konfiguration", font=FONT_BOLD).pack(anchor="w")
        self.var_shelves = tk.StringVar(value=self.settings.get("shelves", "REGAL|4|8"))
        self.shelf_list = tk.Listbox(tab_lager, height=6, font=("Segoe UI", 9))
        self.shelf_list.pack(fill="x", pady=10)
        self.refresh_settings_shelf_list()
        
        # NEU: Wenn ein neues Regal angeklickt wird und das Panel rechts offen ist -> Live aktualisieren!
        def on_shelf_list_select(event):
            if self.side_panel_open:
                title = self.current_side_title
                # Kleiner Trick: Wir leeren den Titel kurz, damit toggle_side_panel denkt, es sei ein neuer Aufruf
                self.current_side_title = "" 
                if title == "Regal-Konfigurator":
                    self.toggle_side_panel(title, self.build_shelf_planner_ui)
                elif title == "Fächer individuell benennen":
                    self.toggle_side_panel(title, self.build_shelf_names_ui)
                    
        self.shelf_list.bind("<<ListboxSelect>>", on_shelf_list_select)

        btn_frm_lager = ttk.Frame(tab_lager)
        btn_frm_lager.pack(fill="x", pady=(5, 0))
        
        # Löschen Button (Direkt an der Liste)
        def delete_selected_shelf():
            sel = self.shelf_list.curselection()
            if not sel:
                messagebox.showinfo("Info", "Bitte wähle erst ein Regal aus der Liste aus!", parent=self)
                return
            if messagebox.askyesno("Löschen", "Soll dieses Regal wirklich gelöscht werden?", parent=self):
                current_shelves = parse_shelves_string(self.var_shelves.get())
                del current_shelves[sel[0]]
                self.var_shelves.set(serialize_shelves(current_shelves))
                self.refresh_settings_shelf_list()

        ttk.Button(btn_frm_lager, text="🗑️ Löschen", command=delete_selected_shelf).pack(side="left", padx=(0, 5))
        
        ttk.Button(btn_frm_lager, text="➕ Neu / Ändern", 
                   command=lambda: self.toggle_side_panel("Regal-Konfigurator", self.build_shelf_planner_ui)).pack(side="left", fill="x", expand=True, padx=2)
        
        ttk.Button(btn_frm_lager, text="🏷️ Fächer benennen", 
                   command=lambda: self.toggle_side_panel("Fächer individuell benennen", self.build_shelf_names_ui)).pack(side="left", fill="x", expand=True, padx=(2, 0))

        f_names = ttk.Frame(tab_lager)
        f_names.pack(fill="x", pady=5)
        ttk.Label(f_names, text="Reihen-Name:").grid(row=0, column=0, sticky="w")
        self.ent_row = ttk.Entry(f_names, width=15)
        self.ent_row.insert(0, self.settings.get("label_row", "Fach"))
        self.ent_row.grid(row=0, column=1, sticky="w", pady=2, padx=5)
        ttk.Label(f_names, text="Spalten-Name:").grid(row=1, column=0, sticky="w")
        self.ent_col = ttk.Entry(f_names, width=15)
        self.ent_col.insert(0, self.settings.get("label_col", "Slot"))
        self.ent_col.grid(row=1, column=1, sticky="w", pady=2, padx=5)
        
        # --- NEU: Zusatz-Orte sind jetzt hier, wo sie hingehören! ---
        ttk.Separator(tab_lager, orient="horizontal").pack(fill="x", pady=15)
        ttk.Label(tab_lager, text="Zusatz-Orte (kommagetrennt, z.B. Trockenbox, Verliehen):", font=FONT_BOLD).pack(anchor="w", pady=(0, 5))
        self.ent_custom = ttk.Entry(tab_lager)
        self.ent_custom.insert(0, self.settings.get("custom_locs", "Filamenttrockner"))
        self.ent_custom.pack(fill="x", pady=2)
        self.var_double = tk.BooleanVar(value=self.settings.get("double_depth", False))
        
        self.var_logistics = tk.BooleanVar(value=self.settings.get("logistics_order", False))
        ttk.Checkbutton(tab_lager, text="Logistik-Modus (unten = Reihe 1)", variable=self.var_logistics).pack(anchor="w", pady=5)
        ttk.Checkbutton(tab_lager, text="Doppeltiefe Regale (2 Rollen pro Slot)", variable=self.var_double).pack(anchor="w", pady=5)
        self.var_ams_fixed = tk.BooleanVar(value=self.settings.get("ams_fixed_top", False))
        ttk.Checkbutton(tab_lager, text="AMS oben fixieren (Regal-Ansicht)", variable=self.var_ams_fixed).pack(anchor="w", pady=5)
        
        # TAB 3: DRUCKER
        tab_prn = ttk.Frame(self.nb, padding=15)
        self.nb.add(tab_prn, text="🤖 Drucker")
        
        # Globale AMS Anzahl
        ttk.Label(tab_prn, text="Globale AMS Einheiten (Gesamtzahl im System):", font=FONT_BOLD).pack(anchor="w")
        self.ent_ams = ttk.Entry(tab_prn, width=10)
        self.ent_ams.insert(0, str(self.settings.get("num_ams", 1)))
        self.ent_ams.pack(anchor="w", pady=(2, 10))
        
        ttk.Separator(tab_prn, orient="horizontal").pack(fill="x", pady=10)
        
        ttk.Label(tab_prn, text="Drucker-Liste", font=FONT_BOLD).pack(anchor="w", pady=(0, 5))
        
        # Treeview für Drucker
        columns = ("name", "type", "ip", "serial", "sync")
        self.printer_tree = ttk.Treeview(tab_prn, columns=columns, show="headings", height=5)
        self.printer_tree.heading("name", text="Name")
        self.printer_tree.heading("type", text="Typ / Hersteller")
        self.printer_tree.heading("ip", text="IP / Host")
        self.printer_tree.heading("serial", text="Seriennummer")
        self.printer_tree.heading("sync", text="Live-Sync")
        
        self.printer_tree.column("name", width=120)
        self.printer_tree.column("type", width=80, anchor="center")
        self.printer_tree.column("ip", width=130)
        self.printer_tree.column("serial", width=150)
        self.printer_tree.column("sync", width=80, anchor="center")
        
        self.printer_tree.pack(fill="x", pady=5)
        
        # Buttons für Drucker-Liste
        btn_frm = ttk.Frame(tab_prn)
        btn_frm.pack(fill="x", pady=5)
        
        ttk.Button(btn_frm, text="🗑️ Löschen", command=self.delete_printer).pack(side="left", padx=5)
        ttk.Button(btn_frm, text="➕ Hinzufügen", command=self.add_printer).pack(side="right", padx=5)
        ttk.Button(btn_frm, text="✏️ Bearbeiten", command=self.edit_printer).pack(side="right", padx=5)
        
        self.refresh_printer_tree()
        
        # --- NEU: Bambu Cloud API Block ---
        ttk.Separator(tab_prn, orient="horizontal").pack(fill="x", pady=15)
        ttk.Label(tab_prn, text="Bambu Lab Cloud API", font=FONT_BOLD).pack(anchor="w")
        self.var_cloud = tk.BooleanVar(value=self.settings.get("use_bambu_cloud", True))
        ttk.Checkbutton(tab_prn, text="Cloud-Historie & Smart-Match aktivieren", variable=self.var_cloud).pack(anchor="w", pady=(5, 5))

        # --- NEU: TAB (DRUCKKOSTEN-RECHNER) ---
        tab_fin = ttk.Frame(self.nb, padding=15)
        self.nb.add(tab_fin, text="💰 Druckkosten-Rechner")

        ttk.Label(tab_fin, text="Druckkosten & Gewerbe-Kalkulation", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 10))
        ttk.Label(tab_fin, text="VibeSpool nutzt diese Werte, um bei jedem Druck die exakten Gesamtkosten (Material + Strom + Verschleiß + optionale Abschreibung) zu berechnen.", foreground="gray", wraplength=480).pack(anchor="w", pady=(0, 15))

        frm_calc = ttk.Frame(tab_fin, padding=10)
        frm_calc.pack(fill="x")

        ttk.Label(frm_calc, text="Strompreis pro kWh (€):").grid(row=0, column=0, sticky="w", pady=5)
        self.ent_kwh = ttk.Entry(frm_calc, width=15)
        self.ent_kwh.insert(0, str(self.settings.get("kwh_price", "0.30")))
        self.ent_kwh.grid(row=0, column=1, sticky="w", padx=10, pady=5)

        ttk.Label(frm_calc, text="Drucker-Stromverbrauch (Watt):").grid(row=1, column=0, sticky="w", pady=5)
        self.ent_watts = ttk.Entry(frm_calc, width=15)
        self.ent_watts.insert(0, str(self.settings.get("printer_watts", "150")))
        self.ent_watts.grid(row=1, column=1, sticky="w", padx=10, pady=5)
        
        ttk.Label(frm_calc, text="Richtwerte: Bambu A1 Mini ~80W | A1 ~100W | P1S/X1C ~250W", font=("Segoe UI", 8), foreground="gray").grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 10))
        
        ttk.Separator(frm_calc, orient="horizontal").grid(row=3, column=0, columnspan=2, sticky="ew", pady=10)

        # --- NEU: Maschinenverschleiß & Marge ---
        ttk.Label(frm_calc, text="Maschinenverschleiß pro Stunde (€):").grid(row=4, column=0, sticky="w", pady=5)
        self.ent_wear = ttk.Entry(frm_calc, width=15)
        self.ent_wear.insert(0, str(self.settings.get("wear_per_hour", "0.20")))
        self.ent_wear.grid(row=4, column=1, sticky="w", padx=10, pady=5)
        
        ttk.Label(frm_calc, text="Gewinnmarge / Aufschlag (%):").grid(row=5, column=0, sticky="w", pady=5)
        self.ent_margin = ttk.Entry(frm_calc, width=15)
        self.ent_margin.insert(0, str(self.settings.get("profit_margin", "0")))
        self.ent_margin.grid(row=5, column=1, sticky="w", padx=10, pady=5)

        ttk.Separator(frm_calc, orient="horizontal").grid(row=6, column=0, columnspan=2, sticky="ew", pady=10)

        # --- NEU: Optionale Drucker-Abschreibung (AfA) ---
        ttk.Label(frm_calc, text="Drucker-Abschreibung / AfA (optional):", font=("Segoe UI", 10, "bold")).grid(row=7, column=0, columnspan=2, sticky="w", pady=(0, 4))

        ttk.Label(frm_calc, text="Anschaffungspreis Drucker (€):").grid(row=8, column=0, sticky="w", pady=4)
        self.ent_purchase_price = ttk.Entry(frm_calc, width=15)
        p_price_val = self.settings.get("printer_purchase_price", 0.0)
        self.ent_purchase_price.insert(0, f"{float(p_price_val):g}" if p_price_val else "")
        self.ent_purchase_price.grid(row=8, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(frm_calc, text="Erwartete Nutzungsdauer (Druckstunden):").grid(row=9, column=0, sticky="w", pady=4)
        self.ent_lifespan_hours = ttk.Entry(frm_calc, width=15)
        life_val = self.settings.get("printer_lifespan_hours", 0.0)
        self.ent_lifespan_hours.insert(0, f"{float(life_val):g}" if life_val else "")
        self.ent_lifespan_hours.grid(row=9, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(frm_calc, text="Abschreibung pro Stunde (€/h):").grid(row=10, column=0, sticky="w", pady=4)
        self.ent_depreciation = ttk.Entry(frm_calc, width=15)
        dep_val = self.settings.get("depreciation_per_hour", 0.0)
        self.ent_depreciation.insert(0, f"{float(dep_val):.2f}" if dep_val else "")
        self.ent_depreciation.grid(row=10, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(
            frm_calc,
            text="Optional (leer oder 0 = deaktiviert). Wird aus Preis ÷ Stunden berechnet oder direkt eingetragen.\nIndividuelle Werte pro Drucker lassen sich im Tab 'Drucker & Sync' hinterlegen.",
            font=("Segoe UI", 8),
            foreground="gray",
            wraplength=460,
        ).grid(row=11, column=0, columnspan=2, sticky="w", pady=(2, 0))

        def _auto_calc_global_dep(event=None):
            try:
                p_str = self.ent_purchase_price.get().strip().replace(",", ".")
                h_str = self.ent_lifespan_hours.get().strip().replace(",", ".")
                if p_str and h_str:
                    p_v = float(p_str)
                    h_v = float(h_str)
                    if p_v > 0 and h_v > 0:
                        self.ent_depreciation.delete(0, tk.END)
                        self.ent_depreciation.insert(0, f"{(p_v / h_v):.2f}")
            except ValueError:
                pass

        self.ent_purchase_price.bind("<KeyRelease>", _auto_calc_global_dep)
        self.ent_lifespan_hours.bind("<KeyRelease>", _auto_calc_global_dep)
        
        # TAB 5: SYSTEM
        tab_sys = ttk.Frame(self.nb, padding=15)
        self.nb.add(tab_sys, text="⚙ System")
        self.var_affiliate = tk.BooleanVar(value=self.settings.get("use_affiliate", True))
        ttk.Checkbutton(tab_sys, text="Entwickler unterstützen (Affiliate)", variable=self.var_affiliate).pack(anchor="w", pady=2)
        self.var_rfid = tk.BooleanVar(value=self.settings.get("rfid_mode", False))
        ttk.Checkbutton(tab_sys, text="RFID-Reader Modus aktiv", variable=self.var_rfid).pack(anchor="w", pady=2)
        self.var_projects = tk.BooleanVar(value=self.settings.get("use_projects", False))
        ttk.Checkbutton(tab_sys, text="Projektverlauf / Projektverwaltung aktivieren", variable=self.var_projects).pack(anchor="w", pady=2)
        self.var_split_shelves = tk.BooleanVar(value=self.settings.get("split_shelves_columns", False))
        ttk.Checkbutton(tab_sys, text="Lagerort-Spalte in 'Regal', 'Reihe', 'Platz' aufteilen", variable=self.var_split_shelves).pack(anchor="w", pady=2)
        
        ttk.Separator(tab_sys, orient="horizontal").pack(fill="x", pady=10)
        
        # --- NEU: Echten Standard-Pfad ermitteln und anzeigen ---
        default_path = getattr(self.data_manager, 'base_dir', os.getcwd())
        custom_path = self.settings.get("custom_db_path", "")
        
        path_show = custom_path if custom_path else f"{default_path} (Standard)"
        
        self.lbl_path = ttk.Label(tab_sys, text=f"Daten-Pfad:\n{path_show}", font=("Segoe UI", 8, "italic"), wraplength=450)
        self.lbl_path.pack(fill="x", pady=5)
        
        p_btn_frm = ttk.Frame(tab_sys)
        p_btn_frm.pack(fill="x", pady=5)
        
        def change_path():
            d = filedialog.askdirectory(title="Datenbank-Ordner wählen")
            if d: 
                self.settings["custom_db_path"] = d
                self.lbl_path.config(text=f"Daten-Pfad:\n{d}")
                
        def set_standard():
            self.settings["custom_db_path"] = ""
            self.lbl_path.config(text=f"Daten-Pfad:\n{default_path} (Standard)")
            
        ttk.Button(p_btn_frm, text="Ordner ändern", command=change_path).pack(side="left", padx=2)
        ttk.Button(p_btn_frm, text="Standard", command=set_standard).pack(side="left")

        ttk.Separator(tab_sys, orient="horizontal").pack(fill="x", pady=10)
        
        # --- NEU: HOME ASSISTANT / MQTT ---
        ttk.Label(tab_sys, text="🏡 Smart Home / Home Assistant", font=FONT_BOLD).pack(anchor="w")
        self.var_mqtt = tk.BooleanVar(value=self.settings.get("mqtt_enable", False))
        
        frm_mqtt = ttk.Frame(tab_sys, padding=10)
        
        def toggle_mqtt():
            if self.var_mqtt.get(): frm_mqtt.pack(fill="x", pady=5)
            else: frm_mqtt.pack_forget()
            
        ttk.Checkbutton(tab_sys, text="MQTT Broadcasting aktivieren", variable=self.var_mqtt, command=toggle_mqtt).pack(anchor="w", pady=2)
        
        ttk.Label(frm_mqtt, text="Broker IP / Host:").grid(row=0, column=0, sticky="w", pady=2)
        self.ent_mqtt_host = ttk.Entry(frm_mqtt, width=25)
        self.ent_mqtt_host.insert(0, self.settings.get("mqtt_host", ""))
        self.ent_mqtt_host.grid(row=0, column=1, sticky="w", padx=5)
        
        ttk.Label(frm_mqtt, text="Port:").grid(row=1, column=0, sticky="w", pady=2)
        self.ent_mqtt_port = ttk.Entry(frm_mqtt, width=10)
        self.ent_mqtt_port.insert(0, self.settings.get("mqtt_port", "1883"))
        self.ent_mqtt_port.grid(row=1, column=1, sticky="w", padx=5)
        
        ttk.Label(frm_mqtt, text="Benutzer:").grid(row=2, column=0, sticky="w", pady=2)
        self.ent_mqtt_user = ttk.Entry(frm_mqtt, width=25)
        self.ent_mqtt_user.insert(0, self.settings.get("mqtt_user", ""))
        self.ent_mqtt_user.grid(row=2, column=1, sticky="w", padx=5)
        
        ttk.Label(frm_mqtt, text="Passwort:").grid(row=3, column=0, sticky="w", pady=2)
        self.ent_mqtt_pass = ttk.Entry(frm_mqtt, width=25, show="*")
        self.ent_mqtt_pass.insert(0, self.settings.get("mqtt_pass", ""))
        self.ent_mqtt_pass.grid(row=3, column=1, sticky="w", padx=5)
        
        # Initialer Zustand der Checkbox
        if self.var_mqtt.get(): 
            frm_mqtt.pack(fill="x", pady=5)

        # TAB 5: LISTEN (Materialien & Farben)
        tab_lists = ttk.Frame(self.nb, padding=15)
        self.nb.add(tab_lists, text="📋 Listen")
        ttk.Label(tab_lists, text="Eigene Dropdown-Listen verwalten", font=FONT_BOLD).pack(anchor="w", pady=(0, 10))
        
        list_container = ttk.Frame(tab_lists)
        list_container.pack(fill="both", expand=True)

        # Helper-Funktion baut uns Listen-Manager (mit Spezial-Feature für Farben)
        self.list_vars = {}
        def create_list_manager(parent, title, key, default_list):
            frm = ttk.LabelFrame(parent, text=title, padding=5)
            frm.pack(side="left", fill="both", expand=True, padx=2)
            
            lb = tk.Listbox(frm, height=12, font=("Segoe UI", 9), selectmode=tk.SINGLE, cursor="hand2")
            lb.pack(fill="both", expand=True, pady=2)
            
            drag_state = {"idx": None}

            def on_b1_press(event):
                lb.selection_clear(0, tk.END)
                idx = lb.nearest(event.y)
                lb.selection_set(idx)
                drag_state["idx"] = idx

            def on_b1_motion(event):
                start_idx = drag_state["idx"]
                if start_idx is None: return
                
                new_idx = lb.nearest(event.y)
                if new_idx != start_idx:
                    item_text = lb.get(start_idx)
                    lb.delete(start_idx)
                    lb.insert(new_idx, item_text)
                    lb.selection_clear(0, tk.END)
                    lb.selection_set(new_idx)
                    drag_state["idx"] = new_idx

            def on_b1_release(event):
                drag_state["idx"] = None
                self.list_vars[key] = list(lb.get(0, tk.END))

            lb.bind("<ButtonPress-1>", on_b1_press)
            lb.bind("<B1-Motion>", on_b1_motion)
            lb.bind("<ButtonRelease-1>", on_b1_release)
            
            # Aktuelle Daten laden
            current_data = self.settings.get(key, default_list)
            self.list_vars[key] = current_data.copy()
            for item in self.list_vars[key]: 
                lb.insert(tk.END, item)
            
            # Eingabebereich aufteilen
            input_frm = ttk.Frame(frm)
            input_frm.pack(fill="x", pady=2)
            
            ent_new = ttk.Entry(input_frm)
            ent_new.pack(side="left", fill="x", expand=True)
            
            # NEU: Color-Picker NUR für die Farben-Liste einblenden!
            if key == "colors":
                def pick_list_color():
                    color_code = colorchooser.askcolor(title="Farbe für Liste wählen", parent=self)[1]
                    if color_code:
                        # Alten Hex-Code (falls vorhanden) rausfiltern und neuen sauber anhängen
                        current_text = re.sub(r'\s*\(?#[0-9a-fA-F]{6}\)?', '', ent_new.get().strip()).strip()
                        ent_new.delete(0, tk.END)
                        ent_new.insert(0, f"{current_text} ({color_code.upper()})" if current_text else color_code.upper())
                        
                ttk.Button(input_frm, text="🎨", width=3, command=pick_list_color).pack(side="left", padx=(2, 0))
            
            btn_frm = ttk.Frame(frm)
            btn_frm.pack(fill="x")
            
            def add_item():
                val = ent_new.get().strip()
                if val and val not in self.list_vars[key]:
                    self.list_vars[key].append(val)
                    lb.insert(tk.END, val)
                    ent_new.delete(0, tk.END)
            
            def del_item():
                sel = lb.curselection()
                if sel:
                    idx = sel[0]
                    del self.list_vars[key][idx]
                    lb.delete(idx)
                    
            ttk.Button(btn_frm, text="➕ Hinzufügen", command=add_item).pack(side="left", expand=True, fill="x", padx=(0, 1))
            ttk.Button(btn_frm, text="❌ Löschen", command=del_item).pack(side="left", expand=True, fill="x", padx=(1, 0))

        create_list_manager(list_container, "Materialien", "materials", DEFAULT_SETTINGS["materials"])
        create_list_manager(list_container, "Farben", "colors", DEFAULT_SETTINGS["colors"])
        create_list_manager(list_container, "Effekt / Typ", "subtypes", DEFAULT_SETTINGS["subtypes"])
        create_list_manager(list_container, "Hersteller", "brands", DEFAULT_SETTINGS["brands"])

        # TAB 6: TROCKNUNG (Individuelle Trocknungs-Defaults je Material)
        tab_dry = ttk.Frame(self.nb, padding=15)
        self.nb.add(tab_dry, text="🔥 Trocknung")

        ttk.Label(tab_dry, text="Standard-Trocknungsprofile je Material", font=FONT_BOLD).pack(anchor="w")
        ttk.Label(
            tab_dry,
            text="Definiere hier deine eigenen Standardwerte für Temperatur, Trocknungsdauer, Intervall und Feuchtigkeits-Warnung.",
            foreground="gray",
        ).pack(anchor="w", pady=(2, 8))

        self.drying_profiles_edit = get_effective_drying_profiles(self.settings.get("drying_profiles"))

        dry_tree_frm = ttk.Frame(tab_dry)
        dry_tree_frm.pack(fill="both", expand=True, pady=(0, 8))

        dry_cols = ("mat", "temp", "hours", "interval", "hygro")
        self.dry_tree = ttk.Treeview(dry_tree_frm, columns=dry_cols, show="headings", height=9, selectmode="browse")
        self.dry_tree.heading("mat", text="Material")
        self.dry_tree.heading("temp", text="Temp (°C)")
        self.dry_tree.heading("hours", text="Dauer (Std)")
        self.dry_tree.heading("interval", text="Intervall (Tage)")
        self.dry_tree.heading("hygro", text="Warnung bei Neu")

        self.dry_tree.column("mat", width=150, anchor="w")
        self.dry_tree.column("temp", width=95, anchor="center")
        self.dry_tree.column("hours", width=95, anchor="center")
        self.dry_tree.column("interval", width=115, anchor="center")
        self.dry_tree.column("hygro", width=130, anchor="center")

        dry_scroll = ttk.Scrollbar(dry_tree_frm, orient="vertical", command=self.dry_tree.yview)
        self.dry_tree.configure(yscrollcommand=dry_scroll.set)
        self.dry_tree.pack(side="left", fill="both", expand=True)
        dry_scroll.pack(side="right", fill="y")

        # Bearbeitungsformular unterhalb der Tabelle
        dry_edit_frm = ttk.LabelFrame(tab_dry, text="Profil bearbeiten / neu anlegen", padding=10)
        dry_edit_frm.pack(fill="x", pady=(4, 0))

        row1 = ttk.Frame(dry_edit_frm)
        row1.pack(fill="x", pady=3)
        ttk.Label(row1, text="Material:").pack(side="left")
        self.ent_dry_mat = ttk.Combobox(row1, values=self.list_vars["materials"], width=14)
        self.ent_dry_mat.pack(side="left", padx=(4, 12))

        ttk.Label(row1, text="Temp (°C):").pack(side="left")
        self.ent_dry_temp = ttk.Entry(row1, width=6)
        self.ent_dry_temp.pack(side="left", padx=(4, 12))

        ttk.Label(row1, text="Dauer (Std):").pack(side="left")
        self.ent_dry_hours = ttk.Entry(row1, width=6)
        self.ent_dry_hours.pack(side="left", padx=(4, 12))

        ttk.Label(row1, text="Intervall (Tage):").pack(side="left")
        self.ent_dry_interval = ttk.Entry(row1, width=6)
        self.ent_dry_interval.pack(side="left", padx=(4, 0))

        row2 = ttk.Frame(dry_edit_frm)
        row2.pack(fill="x", pady=(6, 2))
        self.var_dry_hygro = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            row2,
            text="💧 Hygroskopisch (Warnung anzeigen, wenn noch nie getrocknet)",
            variable=self.var_dry_hygro,
        ).pack(side="left")

        row3 = ttk.Frame(dry_edit_frm)
        row3.pack(fill="x", pady=(8, 0))

        def refresh_dry_tree():
            self.dry_tree.delete(*self.dry_tree.get_children())
            for mat_name in sorted(self.drying_profiles_edit.keys(), key=str.lower):
                cfg = self.drying_profiles_edit[mat_name]
                self.dry_tree.insert(
                    "",
                    "end",
                    iid=mat_name,
                    values=(
                        mat_name,
                        f"{cfg['temp']} °C",
                        f"{cfg['hours']:g} h",
                        f"{cfg['interval_days']} Tage",
                        "Ja 💧" if cfg.get("hygroscopic") else "Nein",
                    ),
                )

        def on_dry_select(event=None):
            sel = self.dry_tree.selection()
            if not sel:
                return
            mat_name = sel[0]
            cfg = self.drying_profiles_edit.get(mat_name)
            if not cfg:
                return
            self.ent_dry_mat.set(mat_name)
            self.ent_dry_temp.delete(0, tk.END)
            self.ent_dry_temp.insert(0, str(cfg["temp"]))
            self.ent_dry_hours.delete(0, tk.END)
            self.ent_dry_hours.insert(0, f"{cfg['hours']:g}")
            self.ent_dry_interval.delete(0, tk.END)
            self.ent_dry_interval.insert(0, str(cfg["interval_days"]))
            self.var_dry_hygro.set(bool(cfg.get("hygroscopic", False)))

        def save_dry_profile():
            mat_name = self.ent_dry_mat.get().strip()
            if not mat_name:
                messagebox.showwarning("Eingabe fehlt", "Bitte ein Material angeben.", parent=self)
                return
            try:
                temp_val = int(float(self.ent_dry_temp.get().strip().replace(",", ".")))
                hours_val = float(self.ent_dry_hours.get().strip().replace(",", "."))
                interval_val = int(float(self.ent_dry_interval.get().strip().replace(",", ".")))
                if temp_val <= 0 or hours_val <= 0 or interval_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning(
                    "Ungültige Werte",
                    "Bitte gültige positive Zahlen für Temperatur, Dauer und Intervall eingeben.",
                    parent=self,
                )
                return

            # Bestehenden Key case-insensitiv ersetzen, damit keine Duplikate entstehen
            existing_key = next((k for k in self.drying_profiles_edit if k.upper() == mat_name.upper()), mat_name)
            self.drying_profiles_edit[existing_key] = {
                "temp": temp_val,
                "hours": round(hours_val, 1),
                "interval_days": interval_val,
                "hygroscopic": self.var_dry_hygro.get(),
            }
            refresh_dry_tree()
            self.dry_tree.selection_set(existing_key)

        def delete_dry_profile():
            sel = self.dry_tree.selection()
            if not sel:
                return
            mat_name = sel[0]
            if mat_name in self.drying_profiles_edit:
                del self.drying_profiles_edit[mat_name]
                refresh_dry_tree()

        def reset_dry_profiles():
            if messagebox.askyesno("Standardwerte", "Alle Trocknungsprofile auf Standardwerte zurücksetzen?", parent=self):
                self.drying_profiles_edit = get_default_drying_profiles()
                refresh_dry_tree()

        self.dry_tree.bind("<<TreeviewSelect>>", on_dry_select)
        ttk.Button(row3, text="💾 Profil übernehmen", command=save_dry_profile, style="Accent.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(row3, text="🗑️ Löschen", command=delete_dry_profile).pack(side="left", padx=(0, 6))
        ttk.Button(row3, text="🔄 Standardwerte", command=reset_dry_profiles).pack(side="right")

        refresh_dry_tree()
        
        self.nb.select(start_tab)

    def toggle_side_panel(self, title=None, build_func=None, force_close=False):
        # Wenn wir schon offen sind und den GLEICHEN Titel klicken -> Schließen
        if force_close or (self.side_panel_open and self.current_side_title == title):
            try: self.main_paned.forget(self.side_panel)
            except: pass
            self.side_panel_open = False
            self.current_side_title = ""
            return

        # Ansonsten: Panel leeren und neu aufbauen
        for widget in self.side_panel.winfo_children():
            widget.destroy()

        # Sicherstellen, dass es im PanedWindow ist (verhindert den "already added" Crash)
        try:
            self.main_paned.add(self.side_panel, weight=0)
        except tk.TclError:
            pass
        self.side_panel_open = True
        self.current_side_title = title

        # Header
        header = ttk.Frame(self.side_panel)
        header.pack(fill="x", pady=10, padx=10)
        ttk.Label(header, text=title or "", font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Button(header, text="❌", width=3, command=lambda: self.toggle_side_panel(force_close=True)).pack(side="right")
        ttk.Separator(self.side_panel, orient="horizontal").pack(fill="x")

        content = ttk.Frame(self.side_panel, padding=10)
        content.pack(fill="both", expand=True)
        
        if build_func:
            build_func(content)

    def build_shelf_planner_ui(self, parent):
        sel = self.shelf_list.curselection()
        current_shelves = parse_shelves_string(self.var_shelves.get())
        edit_idx = sel[0] if sel else None
        
        existing_data = current_shelves[edit_idx] if edit_idx is not None else {"name": "NEU", "rows": 4, "cols": 8}

        ttk.Label(parent, text="Regal hinzufügen oder bearbeiten:", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 10))
        
        ttk.Label(parent, text="Name:").pack(anchor="w")
        ent_name = ttk.Entry(parent)
        ent_name.insert(0, existing_data["name"])
        ent_name.pack(fill="x", pady=(0, 10))

        ttk.Label(parent, text="Reihen (Y):").pack(anchor="w")
        ent_rows = ttk.Spinbox(parent, from_=1, to=50)
        ent_rows.set(existing_data["rows"])
        ent_rows.pack(fill="x", pady=(0, 10))

        ttk.Label(parent, text="Spalten (X):").pack(anchor="w")
        ent_cols = ttk.Spinbox(parent, from_=1, to=50)
        ent_cols.set(existing_data["cols"])
        ent_cols.pack(fill="x", pady=(0, 15))

        def save_shelf():
            new_shelf = {"name": ent_name.get().strip() or "Regal", "rows": int(ent_rows.get()), "cols": int(ent_cols.get())}
            
            if edit_idx is not None:
                current_shelves[edit_idx] = new_shelf
            else:
                current_shelves.append(new_shelf)
                
            new_val = serialize_shelves(current_shelves)
            self.var_shelves.set(new_val)
            self.settings["shelves"] = new_val
            
            # WICHTIG: App Settings live injizieren!
            app = getattr(self, 'app', None)
            if app is not None:
                app.settings["shelves"] = new_val
                app.update_locations_dropdown()
                app.update_slot_dropdown()
                
            self.refresh_settings_shelf_list()
            messagebox.showinfo("Erfolg", "Regal gespeichert!", parent=self)
            self.toggle_side_panel(force_close=True)

        ttk.Button(parent, text="💾 Speichern / Übernehmen", style="Accent.TButton", command=save_shelf).pack(fill="x")

    def build_shelf_names_ui(self, parent):
        sel = self.shelf_list.curselection()
        if not sel:
            ttk.Label(parent, text="⚠️ Bitte wähle erst links ein Regal aus!", foreground="red", wraplength=250).pack(pady=20)
            return
            
        current_shelves = parse_shelves_string(self.var_shelves.get())
        target_shelf = current_shelves[sel[0]]
        target_name = target_shelf["name"]
        
        ttk.Label(parent, text=f"Fächer & Slots für '{target_name}':", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        
        sf = ScrollableFrame(parent)
        sf.pack(fill="both", expand=True, pady=10)
        
        all_custom_names = self.settings.get("shelf_names_v2", {})
        my_names = all_custom_names.get(target_name, {})
        
        app = getattr(self, 'app', None)
        
        ui_lbl_r = self.ent_row.get().strip() or "Fach"
        ui_lbl_c = self.ent_col.get().strip() or "Slot"
        
        db_lbl_r = app.settings.get('label_row', 'Fach') if app else "Fach"
        db_lbl_c = app.settings.get('label_col', 'Slot') if app else "Slot"

        # --- Reihen (Rows) ---
        ttk.Label(sf.inner, text=f"--- {ui_lbl_r} (Reihen) ---", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(5, 5))
        entries_r = {}
        for r in range(1, int(target_shelf["rows"]) + 1):
            row_frm = ttk.Frame(sf.inner)
            row_frm.pack(fill="x", pady=2)
            ttk.Label(row_frm, text=f"{ui_lbl_r} {r}:", width=10).pack(side="left")
            ent = ttk.Entry(row_frm)
            ent.insert(0, my_names.get(str(r), f"{ui_lbl_r} {r}"))
            ent.pack(side="left", fill="x", expand=True)
            entries_r[str(r)] = ent

        # --- Spalten (Cols) ---
        ttk.Label(sf.inner, text=f"--- {ui_lbl_c} (Spalten) ---", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(15, 5))
        entries_c = {}
        for c in range(1, int(target_shelf["cols"]) + 1):
            row_frm = ttk.Frame(sf.inner)
            row_frm.pack(fill="x", pady=2)
            ttk.Label(row_frm, text=f"{ui_lbl_c} {c}:", width=10).pack(side="left")
            ent = ttk.Entry(row_frm)
            ent.insert(0, my_names.get(f"col_{c}", f"{ui_lbl_c} {c}"))
            ent.pack(side="left", fill="x", expand=True)
            entries_c[str(c)] = ent

        def save():
            new_map = {}
            for k, v in entries_r.items(): new_map[str(k)] = v.get().strip()
            for k, v in entries_c.items(): new_map[f"col_{k}"] = v.get().strip()
            
            changes_made = 0
            
            if app is not None:
                for r in range(1, int(target_shelf["rows"]) + 1):
                    for c in range(1, int(target_shelf["cols"]) + 1):
                        old_r_val = my_names.get(str(r), f"{db_lbl_r} {r}")
                        new_r_val = new_map.get(str(r), f"{ui_lbl_r} {r}")
                        
                        old_c_val = my_names.get(f"col_{c}", f"{db_lbl_c} {c}")
                        new_c_val = new_map.get(f"col_{c}", f"{ui_lbl_c} {c}")
                        
                        if old_r_val != new_r_val or old_c_val != new_c_val:
                            search_str = f"{old_r_val} - {old_c_val}"
                            replace_str = f"{new_r_val} - {new_c_val}"
                            
                            for item in app.inventory:
                                if item.get("type") == target_name:
                                    loc = str(item.get("loc_id", ""))
                                    if loc == search_str or loc.startswith(f"{search_str} "):
                                        item["loc_id"] = loc.replace(search_str, replace_str, 1)
                                        changes_made += 1

            all_custom_names[target_name] = new_map
            self.settings["shelf_names_v2"] = all_custom_names
            self.data_manager.save_settings(self.settings)
            
            if app is not None:
                app.settings["shelf_names_v2"] = all_custom_names
                if changes_made > 0:
                    app.data_manager.save_inventory(app.inventory)
                    app.refresh_table()
                if hasattr(app, 'update_slot_dropdown'):
                    app.update_slot_dropdown()
                
            messagebox.showinfo("Erfolg", f"Raster-Namen für '{target_name}' gespeichert!\n\n{changes_made} Spulen wurden automatisch umgebucht.", parent=self)
            self.toggle_side_panel(force_close=True)

        ttk.Button(parent, text="💾 Namen übernehmen & Speichern", style="Accent.TButton", command=save).pack(fill="x")

    def refresh_settings_shelf_list(self):
        self.shelf_list.delete(0, tk.END)
        for s in parse_shelves_string(self.var_shelves.get()): 
            self.shelf_list.insert(tk.END, f"📦 {s['name']} ({s['rows']}x{s['cols']})")

    def do_save(self):
        try:
            old_label_row = self.settings.get("label_row", "Fach")
            old_label_col = self.settings.get("label_col", "Slot")
            
            new_label_row = self.ent_row.get().strip() or "Fach"
            new_label_col = self.ent_col.get().strip() or "Slot"
            
            app_inst = getattr(self, 'app', None)
            
            if app_inst:
                inventory_changed = False
                
                # --- MIGRATION 0: Doppeltiefe Umschaltung ---
                old_double = self.settings.get("double_depth", False)
                new_double = self.var_double.get()
                
                if old_double != new_double:
                    for item in app_inst.inventory:
                        t = str(item.get("type", ""))
                        loc = str(item.get("loc_id", ""))
                        if t and t not in ["LAGER", "VERBRAUCHT"] and not t.startswith("AMS") and loc and loc != "-":
                            if new_double: # Von Einzel auf Doppel
                                if not loc.endswith("(V)") and not loc.endswith("(H)"):
                                    item["loc_id"] = f"{loc} (V)"
                                    inventory_changed = True
                            else: # Von Doppel zurück auf Einzel
                                if loc.endswith(" (V)") or loc.endswith(" (H)"):
                                    item["loc_id"] = loc[:-4] # Schneidet " (V)" ab
                                    inventory_changed = True
                
                # --- MIGRATION 1: Gelöschte Regale retten ---
                old_shelves_str = self.settings.get("shelves", "REGAL|4|8")
                old_shelf_names = [s['name'] for s in parse_shelves_string(old_shelves_str)]
                new_shelf_names = [s['name'] for s in parse_shelves_string(self.var_shelves.get())]
                
                deleted_shelves = [name for name in old_shelf_names if name not in new_shelf_names]
                moved_to_lager = 0
                
                if deleted_shelves:
                    for item in app_inst.inventory:
                        if item.get("type") in deleted_shelves:
                            item["type"] = "LAGER"
                            item["loc_id"] = "-"
                            moved_to_lager += 1
                            inventory_changed = True
                            
                    if moved_to_lager > 0:
                        messagebox.showinfo("Regal abgebaut", f"Info: Es wurden {moved_to_lager} Spulen aus den gelöschten Regalen sicher ins 'LAGER' verschoben.", parent=self)

                # --- MIGRATION 2: Wording (Fach/Slot) anpassen ---
                if new_label_row != old_label_row or new_label_col != old_label_col:
                    for item in app_inst.inventory:
                        loc = item.get("loc_id", "")
                        if loc and " - " in loc:
                            parts = loc.split(" - ")
                            if len(parts) == 2:
                                r_part, c_part = parts[0], parts[1]
                                if c_part.startswith(old_label_col + " "):
                                    c_part = c_part.replace(old_label_col + " ", new_label_col + " ", 1)
                                if r_part.startswith(old_label_row + " "):
                                    r_part = r_part.replace(old_label_row + " ", new_label_row + " ", 1)
                                new_loc = f"{r_part} - {c_part}"
                                if new_loc != loc:
                                    item["loc_id"] = new_loc
                                    inventory_changed = True
                                    
                    all_shelf_names = self.settings.get("shelf_names_v2", {})
                    for shelf_key, names_dict in all_shelf_names.items():
                        for k, v in names_dict.items():
                            if str(k).startswith("col_"):
                                if v.startswith(old_label_col + " "):
                                    all_shelf_names[shelf_key][k] = v.replace(old_label_col + " ", new_label_col + " ", 1)
                            else:
                                if v.startswith(old_label_row + " "):
                                    all_shelf_names[shelf_key][k] = v.replace(old_label_row + " ", new_label_row + " ", 1)
                    self.settings["shelf_names_v2"] = all_shelf_names

                if inventory_changed:
                    app_inst.data_manager.save_inventory(app_inst.inventory)

            # --- NEU: Finanzen auslesen ---
            try: kwh_val = float(self.ent_kwh.get().replace(',', '.'))
            except: kwh_val = 0.30
            try: watts_val = int(self.ent_watts.get())
            except: watts_val = 150
            try: wear_val = float(self.ent_wear.get().replace(',', '.'))
            except: wear_val = 0.0
            try: margin_val = int(self.ent_margin.get())
            except: margin_val = 0
            try:
                p_price_str = self.ent_purchase_price.get().strip().replace(',', '.')
                purchase_price_val = max(0.0, float(p_price_str)) if p_price_str else 0.0
            except: purchase_price_val = 0.0
            try:
                life_str = self.ent_lifespan_hours.get().strip().replace(',', '.')
                lifespan_hours_val = max(0.0, float(life_str)) if life_str else 0.0
            except: lifespan_hours_val = 0.0
            try:
                dep_str = self.ent_depreciation.get().strip().replace(',', '.')
                depreciation_val = max(0.0, float(dep_str)) if dep_str else 0.0
            except: depreciation_val = 0.0
            if depreciation_val == 0.0 and purchase_price_val > 0 and lifespan_hours_val > 0 and not self.ent_depreciation.get().strip():
                depreciation_val = round(purchase_price_val / lifespan_hours_val, 4)

            # Kompatibilitätswerte für alten Code ermitteln
            printers = self.settings.get("printers", [])
            first_bambu = next((p for p in printers if p.get("type") == "bambu"), None)
            first_moonraker = next((p for p in printers if p.get("type") == "moonraker"), None)
            
            bambu_ip = first_bambu.get("ip", "") if first_bambu else ""
            bambu_acc = first_bambu.get("access_code", "") if first_bambu else ""
            bambu_ser = first_bambu.get("serial", "") if first_bambu else ""
            use_bambu = first_bambu.get("use_mqtt", False) if first_bambu else False
            
            use_moonraker = first_moonraker.get("use_mqtt", False) if first_moonraker else False
            printer_url = first_moonraker.get("ip", "") if first_moonraker else ""

            self.settings.update({
                "ams_fixed_top": self.var_ams_fixed.get(),
                "kwh_price": kwh_val,         
                "printer_watts": watts_val,   
                "wear_per_hour": wear_val,    
                "profit_margin": margin_val,
                "printer_purchase_price": purchase_price_val,
                "printer_lifespan_hours": lifespan_hours_val,
                "depreciation_per_hour": depreciation_val,
                "double_depth": self.var_double.get(),
                "shelves": self.var_shelves.get(),
                "logistics_order": self.var_logistics.get(),
                "label_row": new_label_row,
                "label_col": new_label_col,
                "num_ams": int(self.ent_ams.get()),
                "custom_locs": self.ent_custom.get().strip(),
                "use_affiliate": self.var_affiliate.get(),
                "rfid_mode": self.var_rfid.get(),
                "use_moonraker": use_moonraker,
                "printer_url": printer_url,
                "printer_api_key": self.settings.get("printer_api_key", ""), 
                "use_bambu": use_bambu,
                "use_bambu_cloud": self.var_cloud.get(),
                "use_projects": self.var_projects.get(),
                "split_shelves_columns": self.var_split_shelves.get(),
                "bambu_ip": bambu_ip,
                "bambu_access": bambu_acc,
                "bambu_serial": bambu_ser,
                "printers": printers,
                "mqtt_enable": self.var_mqtt.get(),
                "mqtt_host": self.ent_mqtt_host.get().strip(),
                "mqtt_port": self.ent_mqtt_port.get().strip(),
                "mqtt_user": self.ent_mqtt_user.get().strip(),
                "mqtt_pass": self.ent_mqtt_pass.get().strip(),
                "materials": self.list_vars["materials"],
                "colors": self.list_vars["colors"],
                "subtypes": self.list_vars["subtypes"],
                "brands": self.list_vars["brands"],
                "drying_profiles": dict(self.drying_profiles_edit),
            })
            
            self.settings["settings_dialog_geometry"] = self.geometry()
            self.on_save(self.settings)
            
            if app_inst:
                if hasattr(app_inst, 'var_ams_fixed_main'):
                    app_inst.var_ams_fixed_main.set(self.var_ams_fixed.get())
                app_inst.refresh_table() 
                if hasattr(app_inst, 'update_slot_dropdown'):
                    app_inst.update_slot_dropdown()
                if hasattr(app_inst, 'shelf_visualizer') and app_inst.shelf_visualizer and app_inst.shelf_visualizer.winfo_exists():
                    app_inst.shelf_visualizer.redraw()
                if hasattr(app_inst, 'refresh_sidebar'):
                    app_inst.refresh_sidebar()
                else:
                    if self.settings.get("use_bambu_cloud", True):
                        app_inst.btn_cloud.pack(fill="x")
                    else:
                        app_inst.btn_cloud.pack_forget()
                
            self.destroy()
            
        except ValueError: 
            messagebox.showerror("Fehler", "AMS Anzahl muss eine Zahl sein.", parent=self)
        except Exception as e:
            messagebox.showerror("Fehler", f"Ein unerwarteter Fehler ist aufgetreten:\n{e}", parent=self)

    def on_close(self):
        try:
            self.settings["settings_dialog_geometry"] = self.geometry()
            self.on_save(self.settings)
        except:
            pass
        self.destroy()

    def refresh_printer_tree(self):
        self.printer_tree.delete(*self.printer_tree.get_children())
        printers = self.settings.get("printers", [])
        for p in printers:
            p_conn = p.get("type", "bambu")
            if p_conn == "bambu":
                conn_disp = "Bambu Lab"
                sync_status = "Aktiv" if p.get("use_mqtt", False) else "Aus"
            elif p_conn == "moonraker":
                conn_disp = "Klipper"
                sync_status = "-"
            else:
                conn_disp = "Manuell"
                sync_status = "-"
                
            default_manufacturer = "Bambu Lab" if p_conn == "bambu" else "Klipper"
            m_val = p.get("manufacturer", default_manufacturer)
            type_disp = f"{m_val} ({conn_disp})"
            
            self.printer_tree.insert("", "end", iid=p.get("id"), values=(
                p.get("name", "Unbekannt"),
                type_disp,
                p.get("ip", ""),
                p.get("serial", ""),
                sync_status
            ))

    def delete_printer(self):
        sel = self.printer_tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Bitte wähle erst einen Drucker aus!", parent=self)
            return
        if messagebox.askyesno("Löschen", "Soll dieser Drucker wirklich gelöscht werden?", parent=self):
            printers = self.settings.get("printers", [])
            self.settings["printers"] = [p for p in printers if p.get("id") != sel[0]]
            self.data_manager.save_settings(self.settings)
            if hasattr(self, 'on_save') and self.on_save:
                self.on_save(self.settings)
            self.refresh_printer_tree()
            self.toggle_side_panel(force_close=True)

    def add_printer(self):
        if self.printer_tree.selection():
            self.printer_tree.selection_remove(self.printer_tree.selection())
        self.toggle_side_panel("Drucker hinzufügen", self.build_printer_editor_ui)

    def edit_printer(self):
        sel = self.printer_tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Bitte wähle erst einen Drucker aus!", parent=self)
            return
        self.toggle_side_panel("Drucker bearbeiten", self.build_printer_editor_ui)

    def build_printer_editor_ui(self, parent):
        sel = self.printer_tree.selection()
        printers = self.settings.get("printers", [])
        edit_idx = next((i for i, p in enumerate(printers) if p.get("id") == sel[0]), None) if sel else None
        
        import uuid
        existing_data = printers[edit_idx] if edit_idx is not None else {
            "id": str(uuid.uuid4())[:8],
            "name": "",
            "manufacturer": "Bambu Lab",
            "type": "bambu",
            "ip": "",
            "access_code": "",
            "serial": "",
            "ams_ids": [],
            "external_loc": "",
            "use_mqtt": True
        }
        
        sf = ScrollableFrame(parent)
        sf.pack(fill="both", expand=True, pady=5)
        
        ttk.Label(sf.inner, text="Name (Anzeige):").pack(anchor="w")
        ent_name = ttk.Entry(sf.inner)
        ent_name.insert(0, existing_data.get("name", ""))
        ent_name.pack(fill="x", pady=(0, 10))
        
        ttk.Label(sf.inner, text="Hersteller / Modell:").pack(anchor="w")
        combo_manufacturer = ttk.Combobox(sf.inner, values=["Bambu Lab", "Creality", "Prusa", "Elegoo", "Anycubic", "Voron", "Phrozen", "UltiMaker", "Qidi Tech"])
        default_manufacturer = "Bambu Lab" if existing_data.get("type") == "bambu" else "Klipper / Moonraker"
        combo_manufacturer.set(existing_data.get("manufacturer", default_manufacturer))
        combo_manufacturer.pack(fill="x", pady=(0, 10))
        
        ttk.Label(sf.inner, text="Verbindung / Schnittstelle:").pack(anchor="w")
        combo_type = ttk.Combobox(sf.inner, values=["Bambu Lab MQTT", "Klipper / Moonraker API", "Manuell (Kein Live-Sync)"], state="readonly")
        
        p_type_init = existing_data.get("type", "bambu")
        if p_type_init == "bambu":
            combo_type.set("Bambu Lab MQTT")
        elif p_type_init == "moonraker":
            combo_type.set("Klipper / Moonraker API")
        else:
            combo_type.set("Manuell (Kein Live-Sync)")
        combo_type.pack(fill="x", pady=(0, 10))
        
        lbl_ip = ttk.Label(sf.inner, text="IP-Adresse / Host:")
        ent_ip = ttk.Entry(sf.inner)
        ent_ip.insert(0, existing_data.get("ip", ""))
        
        lbl_acc = ttk.Label(sf.inner, text="Access Code (LAN):")
        ent_acc = ttk.Entry(sf.inner)
        ent_acc.insert(0, existing_data.get("access_code", ""))
        
        lbl_ser = ttk.Label(sf.inner, text="Seriennummer (für Bambu Cloud & Live-Sync):")
        ent_ser = ttk.Entry(sf.inner)
        ent_ser.insert(0, existing_data.get("serial", ""))
        
        lbl_ams = ttk.Label(sf.inner, text="Zugeordnete AMS Einheiten:", font=FONT_BOLD)
        lbl_ams_hint = ttk.Label(sf.inner, text="(Kein Haken = Drucker nutzt nur externe Spule / Trockner)", font=("Segoe UI", 8), foreground="gray")
        ams_frame = ttk.Frame(sf.inner)
        
        try: num_ams_global = int(self.ent_ams.get())
        except: num_ams_global = 1
        
        ams_vars = {}
        for a in range(1, num_ams_global + 1):
            var = tk.BooleanVar(value=a in existing_data.get("ams_ids", []))
            chk = ttk.Checkbutton(ams_frame, text=f"AMS {a}", variable=var)
            chk.pack(anchor="w", pady=2)
            ams_vars[a] = var
            
        var_sync = tk.BooleanVar(value=existing_data.get("use_mqtt", True))
        chk_sync = ttk.Checkbutton(sf.inner, text="Live-Sync (MQTT) aktivieren", variable=var_sync)
        
        def toggle_fields(event=None):
            sel_type = combo_type.get()
            if sel_type == "Bambu Lab MQTT":
                lbl_ip.pack(anchor="w")
                ent_ip.pack(fill="x", pady=(0, 10))
                lbl_acc.pack(anchor="w")
                ent_acc.pack(fill="x", pady=(0, 10))
                lbl_ser.pack(anchor="w")
                ent_ser.pack(fill="x", pady=(0, 10))
                lbl_ams.pack(anchor="w", pady=(5, 0))
                lbl_ams_hint.pack(anchor="w", pady=(0, 2))
                ams_frame.pack(fill="x", pady=(0, 10))
                chk_sync.pack(anchor="w", pady=(5, 15))
            elif sel_type == "Klipper / Moonraker API":
                lbl_ip.pack(anchor="w")
                ent_ip.pack(fill="x", pady=(0, 10))
                lbl_acc.pack_forget()
                ent_acc.pack_forget()
                lbl_ser.pack_forget()
                ent_ser.pack_forget()
                lbl_ams.pack_forget()
                lbl_ams_hint.pack_forget()
                ams_frame.pack_forget()
                chk_sync.pack_forget()
            else: # Manuell
                lbl_ip.pack_forget()
                ent_ip.pack_forget()
                lbl_acc.pack_forget()
                ent_acc.pack_forget()
                lbl_ser.pack(anchor="w")
                ent_ser.pack(fill="x", pady=(0, 10))
                lbl_ams.pack(anchor="w", pady=(5, 0))
                lbl_ams_hint.pack(anchor="w", pady=(0, 2))
                ams_frame.pack(fill="x", pady=(0, 10))
                chk_sync.pack_forget()
                
        combo_type.bind("<<ComboboxSelected>>", toggle_fields)
        toggle_fields()
        
        ttk.Label(sf.inner, text="Lagerort für externe Spule / Trockner:", font=FONT_BOLD).pack(anchor="w", pady=(5, 2))
        
        loc_options = ["-", "LAGER"]
        if self.ent_custom.get().strip():
            loc_options.extend([x.strip() for x in self.ent_custom.get().split(",") if x.strip()])
            
        combo_ext_loc = ttk.Combobox(sf.inner, values=loc_options, state="readonly")
        combo_ext_loc.set(existing_data.get("external_loc") or "-")
        combo_ext_loc.pack(fill="x", pady=(0, 2))
        ttk.Label(sf.inner, text="(Z.B. Filamenttrockner – wird für Drucke ohne AMS verwendet)", font=("Segoe UI", 8), foreground="gray").pack(anchor="w", pady=(0, 10))
        
        ttk.Label(sf.inner, text="Stromverbrauch (Watt):", font=FONT_BOLD).pack(anchor="w", pady=(5, 2))
        ent_watts = ttk.Entry(sf.inner)
        w_val = existing_data.get("printer_watts")
        ent_watts.insert(0, str(w_val) if w_val is not None else "")
        ent_watts.pack(fill="x", pady=(0, 2))
        ttk.Label(sf.inner, text="(Leer lassen für globalen Standard)", font=("Segoe UI", 8), foreground="gray").pack(anchor="w", pady=(0, 10))
        
        ttk.Label(sf.inner, text="Maschinenverschleiß (€/h):", font=FONT_BOLD).pack(anchor="w", pady=(5, 2))
        ent_wear = ttk.Entry(sf.inner)
        wear_val = existing_data.get("wear_per_hour")
        ent_wear.insert(0, str(wear_val).replace('.', ',') if wear_val is not None else "")
        ent_wear.pack(fill="x", pady=(0, 2))
        ttk.Label(sf.inner, text="(Leer lassen für globalen Standard)", font=("Segoe UI", 8), foreground="gray").pack(anchor="w", pady=(0, 10))

        ttk.Separator(sf.inner, orient="horizontal").pack(fill="x", pady=(2, 8))
        ttk.Label(sf.inner, text="Abschreibung / AfA (optional):", font=FONT_BOLD).pack(anchor="w", pady=(2, 4))

        frm_afa_row = ttk.Frame(sf.inner)
        frm_afa_row.pack(fill="x", pady=(0, 4))
        frm_afa_left = ttk.Frame(frm_afa_row)
        frm_afa_left.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Label(frm_afa_left, text="Kaufpreis (€):").pack(anchor="w")
        ent_p_price = ttk.Entry(frm_afa_left)
        pp_val = existing_data.get("purchase_price")
        ent_p_price.insert(0, str(pp_val).replace('.', ',') if pp_val not in (None, "") else "")
        ent_p_price.pack(fill="x")

        frm_afa_right = ttk.Frame(frm_afa_row)
        frm_afa_right.pack(side="left", fill="x", expand=True, padx=(4, 0))
        ttk.Label(frm_afa_right, text="Nutzungsdauer (Std):").pack(anchor="w")
        ent_p_life = ttk.Entry(frm_afa_right)
        pl_val = existing_data.get("lifespan_hours")
        ent_p_life.insert(0, str(pl_val).replace('.', ',') if pl_val not in (None, "") else "")
        ent_p_life.pack(fill="x")

        ttk.Label(sf.inner, text="Abschreibung (€/h):").pack(anchor="w", pady=(2, 2))
        ent_dep = ttk.Entry(sf.inner)
        dep_val = existing_data.get("depreciation_per_hour")
        ent_dep.insert(0, str(dep_val).replace('.', ',') if dep_val not in (None, "") else "")
        ent_dep.pack(fill="x", pady=(0, 2))
        ttk.Label(sf.inner, text="(Leer = globaler Standard; wird aus Preis ÷ Std berechnet)", font=("Segoe UI", 8), foreground="gray").pack(anchor="w", pady=(0, 10))

        def _auto_calc_printer_dep(event=None):
            try:
                p_s = ent_p_price.get().strip().replace(",", ".")
                h_s = ent_p_life.get().strip().replace(",", ".")
                if p_s and h_s:
                    pv = float(p_s)
                    hv = float(h_s)
                    if pv > 0 and hv > 0:
                        ent_dep.delete(0, tk.END)
                        ent_dep.insert(0, f"{(pv / hv):.2f}".replace(".", ","))
            except ValueError:
                pass

        ent_p_price.bind("<KeyRelease>", _auto_calc_printer_dep)
        ent_p_life.bind("<KeyRelease>", _auto_calc_printer_dep)
        
        def save_printer():
            name = ent_name.get().strip() or "Drucker"
            manufacturer = combo_manufacturer.get().strip() or "Anderer"
            
            sel_type = combo_type.get()
            if sel_type == "Bambu Lab MQTT":
                p_type = "bambu"
            elif sel_type == "Klipper / Moonraker API":
                p_type = "moonraker"
            else:
                p_type = "custom"
                
            ip = ent_ip.get().strip() if p_type != "custom" else ""
            acc = ent_acc.get().strip() if p_type == "bambu" else ""
            ser = ent_ser.get().strip() if p_type in ("bambu", "custom") else ""
            ext_loc = combo_ext_loc.get()
            if ext_loc == "-": ext_loc = ""
            
            watts_str = ent_watts.get().strip()
            watts_val = None
            if watts_str:
                try:
                    watts_val = int(watts_str)
                except ValueError:
                    messagebox.showerror("Fehler", "Stromverbrauch muss eine Ganzzahl sein.", parent=self)
                    return
            
            wear_str = ent_wear.get().strip().replace(',', '.')
            wear_val = None
            if wear_str:
                try:
                    wear_val = float(wear_str)
                except ValueError:
                    messagebox.showerror("Fehler", "Verschleiß muss eine Dezimalzahl sein.", parent=self)
                    return

            pp_str = ent_p_price.get().strip().replace(',', '.')
            pp_num = None
            if pp_str:
                try:
                    pp_num = max(0.0, float(pp_str))
                except ValueError:
                    messagebox.showerror("Fehler", "Kaufpreis muss eine Zahl sein.", parent=self)
                    return

            pl_str = ent_p_life.get().strip().replace(',', '.')
            pl_num = None
            if pl_str:
                try:
                    pl_num = max(0.0, float(pl_str))
                except ValueError:
                    messagebox.showerror("Fehler", "Nutzungsdauer muss eine Zahl sein.", parent=self)
                    return

            dep_str = ent_dep.get().strip().replace(',', '.')
            dep_num = None
            if dep_str:
                try:
                    dep_num = max(0.0, float(dep_str))
                except ValueError:
                    messagebox.showerror("Fehler", "Abschreibung (€/h) muss eine Dezimalzahl sein.", parent=self)
                    return
            elif pp_num and pl_num and pl_num > 0:
                dep_num = round(pp_num / pl_num, 4)
            
            sel_ams = [a for a, var in ams_vars.items() if var.get()] if p_type in ("bambu", "custom") else []
            
            printer_data = {
                "id": existing_data["id"],
                "name": name,
                "manufacturer": manufacturer,
                "type": p_type,
                "ip": ip,
                "access_code": acc,
                "serial": ser,
                "ams_ids": sel_ams,
                "external_loc": ext_loc,
                "use_mqtt": var_sync.get() if p_type == "bambu" else False,
                "printer_watts": watts_val,
                "wear_per_hour": wear_val,
                "purchase_price": pp_num,
                "lifespan_hours": pl_num,
                "depreciation_per_hour": dep_num,
            }
            
            if edit_idx is not None:
                printers[edit_idx] = printer_data
            else:
                printers.append(printer_data)
                
            self.settings["printers"] = printers
            
            # Save settings back to file immediately
            if hasattr(self, 'on_save') and self.on_save:
                self.on_save(self.settings)
                
            self.refresh_printer_tree()
            messagebox.showinfo("Erfolg", "Drucker gespeichert!", parent=self)
            self.toggle_side_panel(force_close=True)
            
        ttk.Button(parent, text="💾 Drucker Speichern", style="Accent.TButton", command=save_printer).pack(fill="x", side="bottom", pady=10)
