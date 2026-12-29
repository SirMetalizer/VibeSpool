import logging
import os
import re
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from core.logic import calculate_net_weight
from core.utils import ScrollableFrame, center_window, get_colors_from_text

logger = logging.getLogger("vibespool.pdf_exporter")


def open_pdf_export_dialog(app):
    items = app.get_filtered_items_for_export()
    if not items:
        messagebox.showwarning(
            "PDF Export",
            "Keine Filamente zum Exportieren vorhanden (Filter aktiv?)",
            parent=app.root,
        )
        return

    dialog = tk.Toplevel(app.root)
    dialog.title("📄 PDF Bestandsexport - Einstellungen")
    dialog.geometry("760x620")
    dialog.configure(bg=app.root.cget("bg"))
    dialog.transient(app.root)
    dialog.grab_set()
    center_window(dialog, app.root)

    # Top Frame: Orientation
    top_frame = ttk.LabelFrame(dialog, text="📐 Seitenausrichtung", padding=10)
    top_frame.pack(fill="x", padx=15, pady=(10, 5))

    saved_orientation = app.settings.get("pdf_export_orientation", "landscape")
    orientation_var = tk.StringVar(value=saved_orientation)

    ttk.Radiobutton(top_frame, text="🖼️ Querformat (DIN A4 - Breit)", variable=orientation_var, value="landscape").pack(side="left", padx=20)
    ttk.Radiobutton(top_frame, text="📱 Hochformat (DIN A4 - Schmal)", variable=orientation_var, value="portrait").pack(side="left", padx=20)

    # Main 2-column layout frame
    main_frame = ttk.Frame(dialog, padding=5)
    main_frame.pack(fill="both", expand=True, padx=15, pady=5)
    main_frame.columnconfigure(0, weight=1)
    main_frame.columnconfigure(1, weight=2)
    main_frame.rowconfigure(0, weight=1)

    # Left column: Column Selection
    lf_cols = ttk.LabelFrame(main_frame, text="📋 Spalten auswählen", padding=10)
    lf_cols.grid(row=0, column=0, sticky="nsew", padx=(0, 5))

    col_hdr_btn_frame = ttk.Frame(lf_cols)
    col_hdr_btn_frame.pack(fill="x", pady=(0, 5))

    available_cols = [
        ("id", "ID (Spulen-ID)"),
        ("brand", "Hersteller / Marke"),
        ("material", "Material (Typ/Subtyp)"),
        ("color", "Farbe (inkl. Symbol)"),
        ("spool_type", "Spulentyp (Leergew.)"),
        ("location", "Lagerort (Regal/Ort)"),
        ("net_weight", "Netto-Restgew. (g/%)"),
        ("gross_weight", "Brutto-Gesamtgew."),
        ("capacity", "Original-Kapazität"),
        ("purchase_date", "Kaufdatum"),
        ("status", "Status (Aktiv/kaufen)"),
    ]

    saved_export_cols = app.settings.get("pdf_export_columns", ["id", "brand", "material", "color", "location", "net_weight"])
    col_vars = {}

    def select_all_cols():
        for var in col_vars.values():
            var.set(True)

    def deselect_all_cols():
        for var in col_vars.values():
            var.set(False)

    ttk.Button(col_hdr_btn_frame, text="☑️ Alle", command=select_all_cols, width=8).pack(side="left", padx=(0, 2))
    ttk.Button(col_hdr_btn_frame, text="☐ Keine", command=deselect_all_cols, width=8).pack(side="left", padx=2)

    frm_checks = ttk.Frame(lf_cols)
    frm_checks.pack(fill="both", expand=True, pady=5)

    for cid, label in available_cols:
        var = tk.BooleanVar(value=(cid in saved_export_cols))
        col_vars[cid] = var
        ttk.Checkbutton(frm_checks, text=label, variable=var).pack(anchor="w", pady=3)

    # Right column: Spool Selection
    lf_spools = ttk.LabelFrame(main_frame, text="🧵 Spulen / Filamente wählen", padding=10)
    lf_spools.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

    spool_hdr_frame = ttk.Frame(lf_spools)
    spool_hdr_frame.pack(fill="x", pady=(0, 5))

    spool_vars = {}
    lbl_spool_count = ttk.Label(spool_hdr_frame, text="", font=("Segoe UI", 9, "bold"))
    lbl_spool_count.pack(side="right", padx=5)

    def update_spool_count():
        selected_cnt = sum(1 for v in spool_vars.values() if v.get())
        lbl_spool_count.config(text=f"({selected_cnt}/{len(items)} gewählt)")

    def select_all_spools():
        for var in spool_vars.values():
            var.set(True)
        update_spool_count()

    def deselect_all_spools():
        for var in spool_vars.values():
            var.set(False)
        update_spool_count()

    ttk.Button(spool_hdr_frame, text="☑️ Alle Spulen", command=select_all_spools).pack(side="left", padx=(0, 2))
    ttk.Button(spool_hdr_frame, text="☐ Keine Spulen", command=deselect_all_spools).pack(side="left", padx=2)

    scroll_spools = ScrollableFrame(lf_spools)
    scroll_spools.pack(fill="both", expand=True)

    for item in items:
        sid = item["id"]
        brand = item.get("brand", "-")
        mat = item.get("material", "-")
        color = item.get("color", "-")
        loc = f"{item.get('type', '')} {item.get('loc_id', '')}".strip()
        label_text = f"#{sid} | {brand} - {mat} ({color}) [{loc}]"

        var = tk.BooleanVar(value=True)
        spool_vars[sid] = var
        ttk.Checkbutton(scroll_spools.inner, text=label_text, variable=var, command=update_spool_count).pack(anchor="w", pady=2, padx=2)

    update_spool_count()

    def on_confirm():
        selected_c = [cid for cid, var in col_vars.items() if var.get()]
        if not selected_c:
            messagebox.showwarning("Warnung", "Bitte wähle mindestens eine Spalte aus!", parent=dialog)
            return

        selected_items = [item for item in items if spool_vars.get(item["id"]) and spool_vars[item["id"]].get()]
        if not selected_items:
            messagebox.showwarning("Warnung", "Bitte wähle mindestens eine Spule aus!", parent=dialog)
            return

        orient = orientation_var.get()
        app.settings["pdf_export_columns"] = selected_c
        app.settings["pdf_export_orientation"] = orient
        app.data_manager.save_settings(app.settings)

        dialog.destroy()
        app.generate_pdf_file(selected_items, selected_c, orientation=orient)

    btn_frm = ttk.Frame(dialog, padding=10)
    btn_frm.pack(fill="x", side="bottom")
    ttk.Button(btn_frm, text="Abbrechen", command=dialog.destroy).pack(side="right", padx=5)
    ttk.Button(btn_frm, text="📄 PDF Generieren ➡️", command=on_confirm, style="Accent.TButton").pack(side="right", padx=5)


def generate_inventory_pdf(app, items, selected_cols, orientation="landscape"):
    fp = filedialog.asksaveasfilename(
        defaultextension=".pdf",
        filetypes=[("PDF-Dokument", "*.pdf")],
        initialfile="VibeSpool_Bestand.pdf",
        title="Filament-Bestand als PDF speichern",
    )
    if not fp:
        return

    try:
        from PIL import Image, ImageDraw, ImageFont

        try:
            font_title = ImageFont.truetype("arialbd.ttf", 60)
            font_subtitle = ImageFont.truetype("arial.ttf", 36)
            font_header = ImageFont.truetype("arialbd.ttf", 40)
            font_body = ImageFont.truetype("arial.ttf", 34)
            font_body_bold = ImageFont.truetype("arialbd.ttf", 34)
            font_footer = ImageFont.truetype("arial.ttf", 28)
        except Exception:
            font_title = font_subtitle = font_header = font_body = font_body_bold = font_footer = ImageFont.load_default()

        pages = []
        if orientation == "portrait":
            pw, ph = 2480, 3508
        else:
            pw, ph = 3508, 2480

        margin_left = 100
        right_x = pw - 100
        content_width = right_x - margin_left
        max_page_y = ph - 208
        footer_x = pw // 2
        footer_y = ph - 108

        col_weights = {
            "id": 0.6,
            "brand": 1.8,
            "material": 1.5,
            "color": 2.2,
            "spool_type": 1.8,
            "location": 1.8,
            "net_weight": 1.2,
            "gross_weight": 1.2,
            "capacity": 1.0,
            "purchase_date": 1.1,
            "status": 1.0,
        }
        col_titles = {
            "id": "ID",
            "brand": "Hersteller",
            "material": "Material",
            "color": "Farbe",
            "spool_type": "Spulentyp",
            "location": "Lagerort",
            "net_weight": "Netto-Rest",
            "gross_weight": "Brutto-Gew.",
            "capacity": "Kapazität",
            "purchase_date": "Kaufdatum",
            "status": "Status",
        }
        col_align = {
            "id": "center",
            "brand": "left",
            "material": "left",
            "color": "left",
            "spool_type": "left",
            "location": "left",
            "net_weight": "right",
            "gross_weight": "right",
            "capacity": "right",
            "purchase_date": "center",
            "status": "center",
        }

        total_weight = sum(col_weights[cid] for cid in selected_cols)
        running_x = margin_left
        col_x_map = {}
        for cid in selected_cols:
            w = (col_weights[cid] / total_weight) * content_width
            col_x_map[cid] = (running_x, w)
            running_x += w

        def draw_color_swatch(draw_obj, x, y, colors):
            swatch_w, swatch_h = 60, 40
            rect = [x, y, x + swatch_w, y + swatch_h]
            if not colors:
                draw_obj.rectangle(rect, fill="white", outline="gray", width=2)
                return
            num_cols = len(colors)
            col_w = swatch_w / num_cols
            for idx, col in enumerate(colors):
                cx1 = x + idx * col_w
                cx2 = x + (idx + 1) * col_w
                draw_obj.rectangle([cx1, y, cx2, y + swatch_h], fill=col)
            draw_obj.rectangle(rect, fill=None, outline="black", width=2)

        def start_new_page(is_first):
            pg = Image.new("RGB", (pw, ph), "white")
            d = ImageDraw.Draw(pg)

            if is_first:
                d.text((margin_left, 100), "VibeSpool Filament-Bestand", fill="#111111", font=font_title)
                total_spools = len(items)
                total_net_weight_kg = (
                    sum(
                        calculate_net_weight(i.get("weight_gross", "0"), i.get("spool_id", -1), app.spools, i.get("empty_weight"))
                        for i in items
                    )
                    / 1000.0
                )
                stats_text = f"Spulen: {total_spools}   |   Bestand: {total_net_weight_kg:.2f} kg"
                d.text((right_x, 120), stats_text, fill="#555555", font=font_subtitle, anchor="rt")
                d.rectangle([margin_left, 190, right_x, 196], fill="#0078d7")

                filter_text = f"Erstellt am: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
                active_filters = []
                if app.filter_mat_var.get() != "Alle Materialien":
                    active_filters.append(app.filter_mat_var.get())
                if app.filter_color_var.get() != "Alle Farben":
                    active_filters.append(app.filter_color_var.get())
                if app.filter_loc_var.get() != "Alle Orte":
                    active_filters.append(app.filter_loc_var.get())
                if app.filter_brand_var.get() != "Alle Hersteller":
                    active_filters.append(app.filter_brand_var.get())
                if app.search_var.get().strip():
                    active_filters.append(f"Suche: '{app.search_var.get().strip()}'")

                if active_filters:
                    filter_text += f"   |   Filter: {', '.join(active_filters)}"
                d.text((margin_left, 220), filter_text, fill="#777777", font=font_subtitle)
                header_y = 300
            else:
                d.text((margin_left, 80), "VibeSpool Filament-Bestand", fill="#333333", font=font_subtitle)
                d.text((right_x, 80), f"Erstellt am: {datetime.now().strftime('%d.%m.%Y')}", fill="#777777", font=font_subtitle, anchor="rt")
                d.line([margin_left, 140, right_x, 140], fill="#e0e0e0", width=2)
                header_y = 160

            d.rectangle([margin_left, header_y, right_x, header_y + 80], fill="#0078d7")

            th_y = header_y + 20
            for col_id in selected_cols:
                x, w = col_x_map[col_id]
                title = col_titles[col_id]
                align = col_align[col_id]
                if align == "center":
                    d.text((x + w / 2, th_y), title, fill="white", font=font_header, anchor="mt")
                elif align == "right":
                    d.text((x + w - 20, th_y), title, fill="white", font=font_header, anchor="rt")
                else:
                    d.text((x + 20, th_y), title, fill="white", font=font_header, anchor="lt")

            return pg, d, header_y + 80

        pg, d, page_y = start_new_page(is_first=True)

        for idx, item in enumerate(items):
            if page_y + 80 > max_page_y:
                pages.append(pg)
                pg, d, page_y = start_new_page(is_first=False)

            if idx % 2 == 1:
                d.rectangle([margin_left, page_y, right_x, page_y + 80], fill="#f8fafc")
            d.line([margin_left, page_y + 80, right_x, page_y + 80], fill="#e2e8f0", width=1)

            for col_id in selected_cols:
                x, w = col_x_map[col_id]
                align = col_align[col_id]
                val = ""

                if col_id == "id":
                    val = str(item["id"])
                elif col_id == "brand":
                    val = item.get("brand", "-")
                elif col_id == "material":
                    mat = item.get("material", "-")
                    subtype = item.get("subtype", "Standard")
                    val = f"{mat} ({subtype})" if subtype and subtype != "Standard" else mat
                elif col_id == "color":
                    display_color = re.sub(r"\s*\(\s*#[0-9a-fA-F]{6}\s*\)", "", item.get("color", "")).strip()
                    cols = get_colors_from_text(
                        item.get("color", ""),
                        app.settings.get("colors") if hasattr(app, "settings") else None,
                    )
                    draw_color_swatch(d, x + 20, page_y + 20, cols)
                    val = display_color
                    x += 80
                    w -= 80
                elif col_id == "spool_type":
                    sp_id = item.get("spool_id", -1)
                    empty_weight = item.get("empty_weight")
                    sp_preset = next((s for s in app.spools if s["id"] == sp_id), None)
                    if sp_preset:
                        val = f"{sp_preset.get('name', 'Standard')} ({sp_preset.get('weight', 0)}g)"
                    elif empty_weight is not None:
                        val = f"Custom ({empty_weight}g)"
                    else:
                        val = "-"
                elif col_id == "location":
                    val = f"{item['type']} {item.get('loc_id', '')}".strip()
                elif col_id == "net_weight":
                    net = calculate_net_weight(item.get("weight_gross", "0"), item.get("spool_id", -1), app.spools, item.get("empty_weight"))
                    capacity = float(item.get("capacity", 1000))
                    pct = int(round((net / capacity) * 100)) if capacity > 0 else 0
                    val = f"{net}g ({pct}%)"
                elif col_id == "gross_weight":
                    try:
                        val = f"{float(item.get('weight_gross', 0)):.1f}g"
                    except (ValueError, TypeError):
                        val = "-"
                elif col_id == "capacity":
                    try:
                        val = f"{float(item.get('capacity', 1000)):.0f}g"
                    except (ValueError, TypeError):
                        val = "-"
                elif col_id == "purchase_date":
                    val = str(item.get("purchase_date", "") or "-")
                elif col_id == "status":
                    val = "VERBRAUCHT" if item.get("type") == "VERBRAUCHT" else "KAUFEN" if item.get("reorder") else "Aktiv"

                if align == "center":
                    d.text((x + w / 2, page_y + 20), val, fill="#1e293b", font=font_body, anchor="mt")
                elif align == "right":
                    d.text(
                        (x + w - 20, page_y + 20),
                        val,
                        fill="#1e293b",
                        font=font_body_bold if col_id in ["net_weight", "gross_weight"] else font_body,
                        anchor="rt",
                    )
                else:
                    d.text((x + 20, page_y + 20), val, fill="#1e293b", font=font_body, anchor="lt")

            page_y += 80

        pages.append(pg)
        total_pages = len(pages)
        for p_idx, page in enumerate(pages):
            p_draw = ImageDraw.Draw(page)
            footer_text = f"Seite {p_idx + 1} von {total_pages}   |   Erstellt mit VibeSpool"
            p_draw.text((footer_x, footer_y), footer_text, fill="#94a3b8", font=font_footer, anchor="mt")

        pages[0].save(fp, "PDF", resolution=300.0, save_all=True, append_images=pages[1:])

        if messagebox.askyesno(
            "Export erfolgreich",
            f"Die PDF-Datei wurde erfolgreich gespeichert unter:\n{fp}\n\nMöchtest du die Datei jetzt öffnen?",
            parent=app.root,
        ):
            try:
                if hasattr(os, "startfile"):
                    os.startfile(fp)
                else:
                    webbrowser.open(f"file://{os.path.abspath(fp)}")
            except Exception as ex:
                messagebox.showerror("Fehler", f"Datei konnte nicht geöffnet werden:\n{ex}", parent=app.root)
    except Exception as e:
        logger.exception("Fehler beim PDF-Export")
        messagebox.showerror("Fehler beim PDF-Export", f"Es gab ein Problem beim Generieren der PDF-Datei:\n{e}", parent=app.root)
