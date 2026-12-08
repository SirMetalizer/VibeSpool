# core/shelf_visualizer.py

import tkinter as tk
from tkinter import ttk
from core.utils import center_window, get_colors_from_text, create_color_icon
from core.logic import parse_shelves_string, calculate_net_weight
from core.constants import COLOR_ACCENT
from core.drying import get_drying_status

class ShelfVisualizer(tk.Toplevel):
    def __init__(self, parent, inventory, settings, spools, app_instance=None):
        super().__init__(parent)
        self.inventory = inventory
        self.settings = settings
        self.spools = spools
        self.app = app_instance
        self.title("Regal & AMS Übersicht")
        self.configure(bg=parent.cget('bg'))
        
        geom = self.settings.get("shelf_visualizer_geometry")
        if geom:
            self.geometry(geom)
        else:
            self.geometry("1200x850")
            center_window(self, parent)
            
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        
        # --- Drag & Drop Variablen ---
        self.drag_source = None
        self.drag_window = None

        # Toolbar for pinning and zoom options
        self.toolbar = ttk.Frame(self, padding=(10, 5))
        self.toolbar.pack(side="top", fill="x")
        
        self.var_ams_fixed = tk.BooleanVar(value=self.settings.get("ams_fixed_top", False))
        chk_fixed = ttk.Checkbutton(self.toolbar, text="🤖 AMS & Trockner oben fixieren", variable=self.var_ams_fixed, command=self.toggle_ams_fixed)
        chk_fixed.pack(side="left")
        
        ttk.Label(self.toolbar, text="🔍 Symbolgröße:").pack(side="left", padx=(15, 5))
        zoom_val = self.settings.get("shelf_zoom", "Mittel")
        if zoom_val not in ["Klein", "Mittel", "Groß"]:
            zoom_val = "Mittel"
        self.combo_zoom = ttk.Combobox(self.toolbar, values=["Klein", "Mittel", "Groß"], state="readonly", width=8)
        self.combo_zoom.set(zoom_val)
        self.combo_zoom.pack(side="left")
        self.combo_zoom.bind("<<ComboboxSelected>>", self.on_zoom_change)
        
        self.fixed_ams_container = ttk.LabelFrame(self, text="📌 Angeheftete AMS-Einheiten & Trockner / Externe Quellen", padding=(10, 5))
        
        self.canvas_container = ttk.Frame(self)
        self.canvas_container.pack(side="top", fill="both", expand=True)

        self.canvas = tk.Canvas(self.canvas_container, bg=parent.cget('bg'), highlightthickness=0)
        v_scroll = ttk.Scrollbar(self.canvas_container, orient="vertical", command=self.canvas.yview)
        h_scroll = ttk.Scrollbar(self.canvas_container, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)
        h_scroll.pack(side="bottom", fill="x")
        v_scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        
        self.frame = ttk.Frame(self.canvas)
        self.frame.bind("<Configure>", self.update_scrollregion)
        self.canvas.bind("<Configure>", self.update_scrollregion)
        self.canvas.create_window((0, 0), window=self.frame, anchor="nw")
        
        self.redraw()

        def _on_mousewheel(event):
            try:
                if self.canvas.winfo_exists():
                    self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            except: pass
        self.bind("<MouseWheel>", _on_mousewheel)
        self.canvas.bind("<MouseWheel>", _on_mousewheel)
        self.frame.bind("<MouseWheel>", _on_mousewheel)
        self.toolbar.bind("<MouseWheel>", _on_mousewheel)
        self.fixed_ams_container.bind("<MouseWheel>", _on_mousewheel)

    def update_scrollregion(self, event=None):
        self.canvas.update_idletasks()
        bbox = self.canvas.bbox("all")
        if bbox:
            x1, y1, x2, y2 = bbox
            canvas_width = self.canvas.winfo_width()
            canvas_height = self.canvas.winfo_height()
            
            width = max(x2 - x1, canvas_width)
            height = max(y2 - y1, canvas_height)
            
            self.canvas.configure(scrollregion=(x1, y1, x1 + width, y1 + height))

    def toggle_ams_fixed(self):
        self.settings["ams_fixed_top"] = self.var_ams_fixed.get()
        if self.app:
            self.app.data_manager.save_settings(self.settings)
        self.redraw()

    def on_zoom_change(self, event=None):
        self.settings["shelf_zoom"] = self.combo_zoom.get()
        if self.app:
            self.app.data_manager.save_settings(self.settings)
        self.redraw()

    def redraw(self):
        try:
            saved_xview = self.canvas.xview()
            saved_yview = self.canvas.yview()
        except Exception:
            saved_xview, saved_yview = (0.0, 1.0), (0.0, 1.0)

        for widget in self.frame.winfo_children():
            widget.destroy()
        for widget in self.fixed_ams_container.winfo_children():
            widget.destroy()
            
        self.image_cache = []
        self.widget_data = {} 
        
        zoom = self.settings.get("shelf_zoom", "Mittel")
        if zoom == "Klein":
            m = 0.75
            self.current_font = ("Segoe UI", 7, "bold")
        elif zoom == "Groß":
            m = 1.3
            self.current_font = ("Segoe UI", 10, "bold")
        else:
            m = 1.0
            self.current_font = ("Segoe UI", 8, "bold")
        
        self.parsed_shelves = parse_shelves_string(self.settings.get("shelves", "REGAL|4|8"))
        
        self.shelf_data = {}
        self.ams_data = {}
        self.other_data = {"LAGER": []}
        if self.settings.get("custom_locs", ""):
            for c in self.settings.get("custom_locs", "").split(","):
                if c.strip():
                    self.other_data[c.strip()] = []
        
        for item in self.inventory:
            try:
                t = str(item.get('type', ''))
                loc = str(item.get('loc_id', ''))
                if t in [s['name'] for s in self.parsed_shelves]: self.shelf_data[f"{t}_{loc}"] = item
                elif t.startswith("AMS"): self.ams_data[f"{t}_{loc}"] = item
                elif t and t != "VERBRAUCHT":
                    if t not in self.other_data: self.other_data[t] = []
                    self.other_data[t].append(item)
            except: pass
            
        # Pinned AMS & Custom Locations (Dryers) at the top
        custom_list = [x.strip() for x in self.settings.get("custom_locs", "").split(",") if x.strip()]
        if self.var_ams_fixed.get() and (self.settings.get("num_ams", 1) > 0 or custom_list):
            self.fixed_ams_container.pack(side="top", fill="x", padx=10, pady=(2, 6), before=self.canvas_container)
            ams_wrapper = ttk.Frame(self.fixed_ams_container)
            ams_wrapper.pack(fill="x")
            for a in range(1, self.settings.get("num_ams", 1) + 1):
                ams_name = f"AMS {a}"
                ams_unit_frm = ttk.Frame(ams_wrapper)
                ams_unit_frm.pack(side="left", padx=8, anchor="n")
                
                ttk.Label(ams_unit_frm, text=ams_name, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 1))
                ams_frame = tk.Frame(ams_unit_frm, bg="#444444", padx=4, pady=4)
                ams_frame.pack(anchor="w")
                for i in range(1, 5): 
                    cont = tk.Frame(ams_frame, bg="#444444")
                    cont.pack(side="left", fill="y", padx=3)
                    ttk.Label(cont, text=f"Slot {i}", foreground="white", background="#444444", font=("Segoe UI", 7)).pack(pady=(0, 1))
                    self.draw_slot(cont, str(i), self.ams_data.get(f"{ams_name}_{i}"), True, int(75 * m), int(55 * m), ams_name, str(i))
            for c_loc in custom_list:
                c_unit_frm = ttk.Frame(ams_wrapper)
                c_unit_frm.pack(side="left", padx=8, anchor="n")
                ttk.Label(c_unit_frm, text=f"🔥 {c_loc}", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 1))
                c_frame = tk.Frame(c_unit_frm, bg="#3a332c", padx=4, pady=4)
                c_frame.pack(anchor="w")
                c_items = self.other_data.get(c_loc, [])
                for item in c_items:
                    item_loc_id = item.get("loc_id", "") or "-"
                    cont = tk.Frame(c_frame, bg="#3a332c")
                    cont.pack(side="left", fill="y", padx=3)
                    ttk.Label(cont, text=f"Aktiv", foreground="#ffaa44", background="#3a332c", font=("Segoe UI", 7)).pack(pady=(0, 1))
                    self.draw_slot(cont, item_loc_id, item, True, int(75 * m), int(55 * m), c_loc, item_loc_id)
                cont_add = tk.Frame(c_frame, bg="#3a332c")
                cont_add.pack(side="left", fill="y", padx=3)
                ttk.Label(cont_add, text="Einlegen", foreground="#cccccc", background="#3a332c", font=("Segoe UI", 7)).pack(pady=(0, 1))
                self.draw_slot(cont_add, "➕", None, True, int(75 * m), int(55 * m), c_loc, "-")
        else:
            self.fixed_ams_container.pack_forget()
            
        pad = ttk.Frame(self.frame, padding=20)
        pad.pack(fill="both", expand=True)
        
        lbl_r = self.settings.get("label_row", "Fach")
        lbl_c = self.settings.get("label_col", "Slot")
        logistics = self.settings.get("logistics_order", False)
        all_shelf_names = self.settings.get("shelf_names_v2", {})
        
        for shelf in self.parsed_shelves:
            ttk.Label(pad, text=f"📦 {shelf['name']}", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(10, 10))
            shelf_names = all_shelf_names.get(shelf['name'], {})
            for r in (range(shelf['rows'], 0, -1) if logistics else range(1, shelf['rows'] + 1)):
                row_label = shelf_names.get(str(r), f"{lbl_r} {r}")
                ttk.Label(pad, text=row_label, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(5, 2))
                row_frame = tk.Frame(pad, bg="#8B4513", padx=5, pady=2)
                row_frame.pack(anchor="w", pady=2)
                is_double = self.settings.get("double_depth", False)
                for c in range(1, shelf['cols'] + 1):
                    col_label = shelf_names.get(f"col_{c}", f"{lbl_c} {c}")
                    short_label = col_label.replace(f"{lbl_c} ", "") if col_label.startswith(f"{lbl_c} ") else col_label
                    
                    if is_double:
                        slot_container = tk.Frame(row_frame, bg="#8B4513")
                        slot_container.pack(side="left", padx=2)
                        
                        frm_h = tk.Frame(slot_container, bg="#8B4513")
                        frm_h.pack(side="top", pady=(0, 1))
                        frm_v = tk.Frame(slot_container, bg="#8B4513")
                        frm_v.pack(side="top", pady=(1, 0))
                        
                        slot_name_h = f"{row_label} - {col_label} (H)"
                        self.draw_slot(frm_h, f"{short_label} (H)", self.shelf_data.get(f"{shelf['name']}_{slot_name_h}"), False, int(65 * m), int(35 * m), shelf['name'], slot_name_h)
                        
                        slot_name_v = f"{row_label} - {col_label} (V)"
                        self.draw_slot(frm_v, f"{short_label} (V)", self.shelf_data.get(f"{shelf['name']}_{slot_name_v}"), False, int(65 * m), int(35 * m), shelf['name'], slot_name_v)
                    else:
                        slot_name = f"{row_label} - {col_label}"
                        self.draw_slot(row_frame, short_label, self.shelf_data.get(f"{shelf['name']}_{slot_name}"), False, int(70 * m), int(70 * m), shelf['name'], slot_name)
                    
        if not self.var_ams_fixed.get():
            ttk.Separator(pad, orient="horizontal").pack(fill="x", pady=20)
            for a in range(1, self.settings.get("num_ams", 1) + 1):
                ams_name = f"AMS {a}"
                ttk.Label(pad, text=ams_name, font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(10, 5))
                ams_frame = tk.Frame(pad, bg="#444444", padx=10, pady=10)
                ams_frame.pack(anchor="w")
                for i in range(1, 5): 
                    cont = tk.Frame(ams_frame, bg="#444444")
                    cont.pack(side="left", fill="y", padx=10)
                    ttk.Label(cont, text=f"Slot {i}", foreground="white", background="#444444").pack(pady=(0, 5))
                    self.draw_slot(cont, str(i), self.ams_data.get(f"{ams_name}_{i}"), True, int(120 * m), int(100 * m), ams_name, str(i))
                
        if self.other_data:
            ttk.Separator(pad, orient="horizontal").pack(fill="x", pady=20)
            ttk.Label(pad, text="📦 Weitere Lagerorte (Drag & Drop ins Regal & Lager möglich!)", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(10, 5))
            custom_list = [x.strip() for x in self.settings.get("custom_locs", "").split(",") if x.strip()]
            for loc_name, items in self.other_data.items():
                if not items and loc_name != "LAGER" and loc_name not in custom_list: 
                    continue
                    
                ttk.Label(pad, text=loc_name, font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(10, 2))
                loc_frame = tk.Frame(pad, bg="#333333", padx=5, pady=5)
                loc_frame.pack(anchor="w", pady=2)
                col_count, row_frame = 0, tk.Frame(loc_frame, bg="#333333")
                row_frame.pack(anchor="w")
                
                for item in items:
                    if col_count >= 10: 
                        col_count = 0
                        row_frame = tk.Frame(loc_frame, bg="#333333")
                        row_frame.pack(anchor="w", pady=(5,0))
                        
                    item_loc_id = item.get("loc_id", "") or "-"
                    self.draw_slot(row_frame, item_loc_id, item, False, int(80 * m), int(70 * m), loc_name, item_loc_id)
                    col_count += 1
                    
                if col_count >= 10:
                    row_frame = tk.Frame(loc_frame, bg="#333333")
                    row_frame.pack(anchor="w", pady=(5,0))
                
                self.draw_slot(row_frame, "➕\nAblegen", None, False, int(80 * m), int(70 * m), loc_name, "-")

        try:
            self.update_scrollregion()
            self.canvas.xview_moveto(saved_xview[0])
            self.canvas.yview_moveto(saved_yview[0])
        except Exception:
            pass

    def _compute_slot_visuals(self, label, item, is_ams, w, h):
        bg_colors, fg_col, txt, tooltip = ["#D2B48C"] if not is_ams else ["#666666"], "#555" if not is_ams else "#CCC", f"{label}\nLEER", "Leer"
        if item:
            cols = get_colors_from_text(item.get('color', ''), self.settings.get('colors'))
            bg_colors = cols or ["#FFFFFF"]
            if bg_colors[0].startswith("#"):
                r, g, b = int(bg_colors[0][1:3], 16), int(bg_colors[0][3:5], 16), int(bg_colors[0][5:7], 16)
                fg_col = "white" if (r*0.299 + g*0.587 + b*0.114) < 128 else "black"
            else: fg_col = "black"
            sub = item.get('subtype', '')
            mat = item.get('material', '')
            net = calculate_net_weight(item.get('weight_gross', '0'), item.get('spool_id', -1), self.spools, item.get('empty_weight'))
            abk = {"Standard": "Std.", "High Speed": "HS", "Dual Color": "Dual", "Tri Color": "Tri", "Glow in Dark": "Glow", "Transparent": "Transp.", "Translucent": "Transl.", "Glitzer/Sparkle": "Glitz."}
            sub_short = abk.get(sub, sub[:7])
            mat_short = mat[:5] 
            txt = f"{label}\n{item['brand'][:10]}\n{mat_short} {sub_short}\n{net}g"
            tooltip = f"ID: {item['id']}\n{item['brand']} - {item.get('color', '')}\n{item.get('material', '')} | Rest: {net}g"
            dry_info = get_drying_status(item, custom_profiles=self.settings.get("drying_profiles"))
            if dry_info["state"] in ("drying", "fresh", "due"):
                tooltip += f"\n{dry_info['label']}"
        img = create_color_icon(bg_colors, (w, h), "black")
        self.image_cache.append(img)
        return img, fg_col, txt, tooltip

    def draw_slot(self, parent, label, item, is_ams, w=90, h=80, loc_type=None, loc_id=None):
        img, fg_col, txt, tooltip = self._compute_slot_visuals(label, item, is_ams, w, h)
        font_style = getattr(self, 'current_font', ("Segoe UI", 8, "bold"))
        lbl = tk.Label(parent, image=img, text=txt, compound="center", fg=fg_col, font=font_style, borderwidth=1, relief="flat")
        lbl.pack(side="left", padx=2, fill="y")
        
        if loc_type and loc_id:
            self.widget_data[id(lbl)] = {
                "loc_type": loc_type,
                "loc_id": loc_id,
                "label": label,
                "is_ams": is_ams,
                "w": w,
                "h": h,
                "item": item,
                "img": img,
                "tooltip": tooltip
            }
            lbl.config(cursor="hand2")
            
            lbl.bind("<ButtonPress-1>", self.on_drag_start)
            lbl.bind("<B1-Motion>", self.on_drag_motion)
            lbl.bind("<ButtonRelease-1>", self.on_drag_release)
            
            if item:
                lbl.bind("<Button-3>", lambda event, i=item: self.show_context_menu(event, i))
                lbl.bind("<Double-Button-1>", lambda event, i=item: self.edit_filament(i))
            
        lbl.bind("<Enter>", lambda e, w_id=id(lbl), default_t=tooltip: self.show_tip(e, self.widget_data.get(w_id, {}).get("tooltip", default_t)), add="+")
        lbl.bind("<Leave>", self.hide_tip, add="+")

    def update_slot_widget(self, lbl, new_item):
        data = self.widget_data.get(id(lbl))
        if not data or not lbl.winfo_exists():
            return False
        img, fg_col, txt, tooltip = self._compute_slot_visuals(data["label"], new_item, data["is_ams"], data["w"], data["h"])
        data["item"] = new_item
        data["img"] = img
        data["tooltip"] = tooltip
        lbl.config(image=img, text=txt, fg=fg_col)
        lbl.unbind("<Button-3>")
        lbl.unbind("<Double-Button-1>")
        if new_item:
            lbl.bind("<Button-3>", lambda event, i=new_item: self.show_context_menu(event, i))
            lbl.bind("<Double-Button-1>", lambda event, i=new_item: self.edit_filament(i))
        return True

    def edit_filament(self, item):
        if not self.app or not item:
            return
        spool_id_str = str(item['id'])
        try:
            if not self.app.tree.exists(spool_id_str):
                self.app.reset_filters()
            if self.app.tree.exists(spool_id_str):
                self.app.tree.selection_set(spool_id_str)
                self.app.tree.see(spool_id_str)
                self.app.on_select(None)
                self.app.root.deiconify()
                self.app.root.lift()
                self.app.root.focus_force()
        except Exception:
            pass

    def check_auto_scroll(self):
        if not getattr(self, 'drag_source', None):
            return
        try:
            last_x = getattr(self, 'last_mx_root', None)
            last_y = getattr(self, 'last_my_root', None)
            if last_x is not None and last_y is not None:
                mx = last_x - self.canvas.winfo_rootx()
                my = last_y - self.canvas.winfo_rooty()
                cw = self.canvas.winfo_width()
                ch = self.canvas.winfo_height()
                
                margin = 50
                # Nur scrollen, wenn die Maus horizontal innerhalb des Canvas-Bereichs liegt (mit 20px Toleranz links/rechts)
                if -20 <= mx <= cw + 20:
                    # Y-Scrollen: Nur scrollen, wenn Maus tatsächlich in den Randbereichen des Canvas ist
                    if 0 <= my < margin:
                        self.canvas.yview_scroll(-1, "units")
                    elif ch - margin < my <= ch:
                        self.canvas.yview_scroll(1, "units")
                    
                    # X-Scrollen: Nur scrollen, wenn Maus tatsächlich in den Randbereichen des Canvas ist
                    if 0 <= mx < margin:
                        self.canvas.xview_scroll(-1, "units")
                    elif cw - margin < mx <= cw:
                        self.canvas.xview_scroll(1, "units")
        except Exception:
            pass
        self.after(50, self.check_auto_scroll)

    def on_drag_start(self, event):
        widget = event.widget
        data = self.widget_data.get(id(widget))
        if not data or not data["item"]: return

        if self.app and data["item"]:
            spool_id_str = str(data["item"]['id'])
            try:
                if not self.app.tree.exists(spool_id_str):
                    self.app.reset_filters()
                if self.app.tree.exists(spool_id_str):
                    self.app.tree.selection_set(spool_id_str)
                    self.app.tree.see(spool_id_str)
                    self.app.on_select(None)
            except Exception:
                pass
        
        self.drag_source = widget
        self.last_mx_root = event.x_root
        self.last_my_root = event.y_root
        
        self.drag_window = tk.Toplevel(self)
        self.drag_window.wm_overrideredirect(True)
        self.drag_window.attributes('-alpha', 0.8)
        tk.Label(self.drag_window, image=data["img"], borderwidth=2, relief="solid", bg=COLOR_ACCENT).pack()
        self.drag_window.geometry(f"+{event.x_root + 15}+{event.y_root + 15}")
        
        self.check_auto_scroll()

    def on_drag_motion(self, event):
        self.last_mx_root = event.x_root
        self.last_my_root = event.y_root
        drag_win = getattr(self, 'drag_window', None)
        if drag_win:
            drag_win.geometry(f"+{event.x_root + 15}+{event.y_root + 15}")

    def on_drag_release(self, event):
        drag_win = getattr(self, 'drag_window', None)
        if drag_win:
            drag_win.withdraw()
            drag_win.destroy()
            self.drag_window = None
            
        if not getattr(self, 'drag_source', None): return
        
        target_widget = self.winfo_containing(event.x_root, event.y_root)
        if target_widget and id(target_widget) in self.widget_data:
            
            source_data = self.widget_data[id(self.drag_source)]
            target_data = self.widget_data[id(target_widget)]
            
            s_type = source_data["loc_type"]
            s_id = source_data["loc_id"]
            
            t_type = target_data["loc_type"]
            t_id = target_data["loc_id"]
            
            if s_type == t_type and s_id == t_id:
                self.drag_source = None
                return
                
            source_item = source_data["item"]
            target_item = target_data["item"]
            
            app_inst = getattr(self, 'app', None)
            if app_inst and hasattr(app_inst, '_push_undo_snapshot'):
                app_inst._push_undo_snapshot(f"Drag & Drop #{source_item.get('id')}")

            source_item['type'] = t_type
            source_item['loc_id'] = t_id
            if target_item:
                target_item['type'] = s_type
                target_item['loc_id'] = s_id
                
            can_partial_update = (s_id != "-" and t_id != "-")
            if can_partial_update:
                self.update_slot_widget(self.drag_source, target_item)
                self.update_slot_widget(target_widget, source_item)
                if app_inst:
                    app_inst.data_manager.save_inventory(app_inst.inventory)
                    app_inst.refresh_table(skip_visualizer=True)
            else:
                if app_inst:
                    app_inst.data_manager.save_inventory(app_inst.inventory)
                    app_inst.refresh_table(skip_visualizer=True)
                self.redraw()
            
        self.drag_source = None

    def show_tip(self, event, text): 
        if getattr(self, 'drag_window', None): return
        self.tip = tk.Toplevel(self)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{event.x_root+15}+{event.y_root+10}")
        tk.Label(self.tip, text=text, bg="#FFFFE0", relief="solid", borderwidth=1, padx=5, pady=2).pack()
        
    def hide_tip(self, event):
        if hasattr(self, 'tip'): self.tip.destroy()

    def on_close(self):
        try:
            self.settings["shelf_visualizer_geometry"] = self.geometry()
            app_inst = getattr(self, 'app', None)
            if app_inst:
                app_inst.data_manager.save_settings(app_inst.settings)
        except:
            pass
        self.destroy()

    def show_context_menu(self, event, item):
        if not self.app:
            return
            
        spool_id_str = str(item['id'])
        if not self.app.tree.exists(spool_id_str):
            try:
                self.app.reset_filters()
            except Exception:
                pass
                
        if self.app.tree.exists(spool_id_str):
            self.app.tree.selection_set(spool_id_str)
            self.app.on_select(None)
            
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label="✏️ Filament bearbeiten", command=lambda: self.edit_filament(item))
            menu.add_command(label="⚖️ Schnell-Wiegen (Brutto-Gewicht)", command=self.app.quick_weigh_spool)
            menu.add_separator()
            menu.add_command(label="🛒 Im Shop öffnen", command=self.app.quick_open_shop)
            menu.add_command(label="📜 Spulen-Logbuch öffnen", command=lambda: self.app.show_spool_history(spool_id=spool_id_str))
            menu.add_separator()
            menu.add_command(label="🔄 Quick-Swap (AMS / Trockner)", command=self.app.quick_swap_dialog)
            custom_locs = [x.strip() for x in self.settings.get("custom_locs", "").split(",") if x.strip()]
            for c_loc in custom_locs:
                menu.add_command(
                    label=f"🔥 In '{c_loc}' legen (Direkt-Tausch)",
                    command=lambda loc=c_loc: self.app.quick_move_to_custom_loc(loc),
                )
            menu.add_command(label="⏱️ Trockner-Timer starten", command=self.app.quick_start_drying_timer)
            menu.add_command(label="☀️ Als getrocknet markieren (Heute)", command=self.app.quick_mark_dried)
            menu.add_command(label="🐑 Spule klonen", command=self.app.clone_filament)
            menu.add_separator()
            menu.add_command(label="📦 Ins Lager verschieben", command=self.app.send_to_storage)
            menu.add_command(label="🚮 Als LEER markieren", command=self.app.quick_mark_empty)
            menu.add_command(label="🛒 Auf Einkaufsliste setzen/entfernen", command=self.app.quick_toggle_reorder)
            menu.add_separator()
            menu.add_command(label="📝 Etikett-Vorschau öffnen", command=self.app.quick_open_label)
            menu.add_command(label="❌ Spule löschen", command=self.app.delete_filament)
            
            menu.tk_popup(event.x_root, event.y_root)
