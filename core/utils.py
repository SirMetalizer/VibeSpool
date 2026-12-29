import functools
import json
import logging
import os
import re
import tempfile
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageDraw
from core.colors import COLOR_MODIFIERS, FALLBACK_COLOR_MAP, NAME_TO_HEX

logger = logging.getLogger("vibespool.utils")

# Abwärtskompatibler Alias auf die zentrale Farb-Tabelle in core/colors.py
COLOR_MAP = NAME_TO_HEX

_HEX_RE = re.compile(r'#[0-9a-fA-F]{6}')
_HEX_STRIP_RE = re.compile(r'\s*\(?#[0-9a-fA-F]{6}\)?')
_DEFAULT_UNIFIED_MAP = {**NAME_TO_HEX, **FALLBACK_COLOR_MAP}
_DEFAULT_UNIFIED_KEYS = tuple(sorted(_DEFAULT_UNIFIED_MAP.keys(), key=len, reverse=True))

def load_json(filename, default):
    if not os.path.exists(filename): return default
    try:
        with open(filename, "r", encoding="utf-8") as f: 
            data = json.load(f)
            if isinstance(default, dict) and isinstance(data, dict):
                merged = default.copy(); merged.update(data); return merged
            return data
    except Exception as e:
        logger.warning("Konnte JSON-Datei '%s' nicht laden: %s", filename, e)
        return default

def save_json(filename, data):
    tmp_path = None
    try:
        abs_path = os.path.abspath(filename)
        parent_dir = os.path.dirname(abs_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        base_name = os.path.basename(abs_path)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=parent_dir or ".",
            prefix=f".{base_name}.",
            suffix=".tmp",
            delete=False,
        ) as f:
            tmp_path = f.name
            json.dump(data, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, abs_path)
        tmp_path = None
    except Exception as e:
        logger.error("Fehler beim atomaren Speichern von '%s': %s", filename, e)
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

def _hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip('#')
    return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return '#{:02X}{:02X}{:02X}'.format(*[max(0, min(255, int(c))) for c in rgb])


def _make_darker(hex_val):
    try:
        r, g, b = _hex_to_rgb(hex_val)
        return _rgb_to_hex((r * 0.6, g * 0.6, b * 0.6))
    except Exception:
        return hex_val


def _make_lighter(hex_val):
    try:
        r, g, b = _hex_to_rgb(hex_val)
        return _rgb_to_hex((r * 0.6 + 255 * 0.4, g * 0.6 + 255 * 0.4, b * 0.6 + 255 * 0.4))
    except Exception:
        return hex_val


def _make_jade(hex_val):
    try:
        r, g, b = _hex_to_rgb(hex_val)
        jr, jg, jb = _hex_to_rgb("#00A86B")
        return _rgb_to_hex((r * 0.8 + jr * 0.2, g * 0.8 + jg * 0.2, b * 0.8 + jb * 0.2))
    except Exception:
        return hex_val


def _make_neon(hex_val):
    try:
        r, g, b = _hex_to_rgb(hex_val)
        mx = max(r, g, b)
        if mx == 0:
            return "#39FF14"
        scale = 255.0 / mx
        return _rgb_to_hex((r * scale, g * scale, b * scale))
    except Exception:
        return hex_val


@functools.lru_cache(maxsize=2048)
def _get_colors_from_text_cached(text, presets_tuple):
    if not text:
        return ("#FFFFFF",)

    if presets_tuple:
        color_map = NAME_TO_HEX.copy()
        for preset in presets_tuple:
            hex_match = _HEX_RE.search(preset)
            if hex_match:
                hex_code = hex_match.group(0).upper()
                name_part = _HEX_STRIP_RE.sub('', preset).strip().lower()
                if name_part:
                    color_map[name_part] = hex_code
        unified_map = color_map
        unified_map.update(FALLBACK_COLOR_MAP)
        sorted_keys = sorted(unified_map.keys(), key=len, reverse=True)
    else:
        unified_map = _DEFAULT_UNIFIED_MAP
        sorted_keys = _DEFAULT_UNIFIED_KEYS

    modifiers = COLOR_MODIFIERS
    result_colors = []

    for part in text.split('/'):
        part = part.strip()
        if not part:
            continue

        # Check 1: Hex-Codes finden
        hex_matches = _HEX_RE.findall(part)
        if hex_matches:
            for hm in hex_matches:
                result_colors.append(hm.upper())
            continue

        part_lower = part.lower()

        # Check 1.5: Rainbow / Regenbogen
        if "rainbow" in part_lower or "regenbogen" in part_lower:
            result_colors.extend(["#FF0000", "#FFA500", "#FFFF00", "#008000", "#0000FF", "#4B0082", "#EE82EE"])
            continue

        # Mehrere Farben im String finden
        found_matches = []
        temp_text = part_lower

        for name in sorted_keys:
            start = 0
            while True:
                idx = temp_text.find(name, start)
                if idx == -1:
                    break
                found_matches.append((idx, name, unified_map[name]))
                temp_text = temp_text[:idx] + " " * len(name) + temp_text[idx + len(name):]
                start = idx + len(name)

        if found_matches:
            found_matches.sort()

            part_modifiers = []
            part_base_colors = []
            for idx, name, hex_val in found_matches:
                if name in modifiers:
                    part_modifiers.append(modifiers[name])
                else:
                    part_base_colors.append(hex_val)

            if not part_base_colors and part_modifiers:
                for idx, name, hex_val in found_matches:
                    if name in modifiers:
                        part_base_colors.append(hex_val)
                        part_modifiers.remove(modifiers[name])
                        break

            for base_color in part_base_colors:
                modified_color = base_color
                for mod in part_modifiers:
                    if mod == "dark":
                        modified_color = _make_darker(modified_color)
                    elif mod == "light":
                        modified_color = _make_lighter(modified_color)
                    elif mod == "jade":
                        modified_color = _make_jade(modified_color)
                    elif mod == "neon":
                        modified_color = _make_neon(modified_color)
                result_colors.append(modified_color)
            continue

        result_colors.append("#CCCCCC")

    return tuple(result_colors) if result_colors else ("#FFFFFF",)


def get_colors_from_text(text, custom_presets=None):
    if not text:
        return ["#FFFFFF"]
    presets_tuple = tuple(custom_presets) if custom_presets else ()
    return list(_get_colors_from_text_cached(str(text), presets_tuple))

_ICON_CACHE = {}
_ICON_CACHE_ROOT = None

def _clear_icon_cache_safely():
    for photo in list(_ICON_CACHE.values()):
        try:
            setattr(photo, "_PhotoImage__photo", None)
        except Exception:
            pass
    _ICON_CACHE.clear()

def create_color_icon(hex_list, size=(24, 24), outline_color="#CCCCCC"):
    global _ICON_CACHE_ROOT
    current_root = getattr(tk, "_default_root", None)
    if current_root is not _ICON_CACHE_ROOT:
        _clear_icon_cache_safely()
        _ICON_CACHE_ROOT = current_root

    cache_key = (tuple(hex_list) if hex_list else (), tuple(size), str(outline_color))
    if current_root is not None and cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]

    if not hex_list:
        img = Image.new("RGB", size, "#D2B48C") 
        photo = ImageTk.PhotoImage(img)
        if current_root is not None:
            _ICON_CACHE[cache_key] = photo
        return photo
    img = Image.new("RGB", size, "#FFFFFF")
    draw = ImageDraw.Draw(img); width, height = size; step = width / len(hex_list)
    for i, color in enumerate(hex_list):
        x0 = i * step; x1 = (i + 1) * step
        if not color.startswith("#"): color = "#333" 
        draw.rectangle([x0, 0, x1, height], fill=color)
    draw.rectangle([0, 0, width-1, height-1], outline=outline_color, width=1)
    photo = ImageTk.PhotoImage(img)
    if current_root is not None:
        _ICON_CACHE[cache_key] = photo
    return photo

def center_window(window, parent):
    window.update_idletasks()
    x = parent.winfo_x() + (parent.winfo_width() // 2) - (window.winfo_width() // 2)
    y = parent.winfo_y() + (parent.winfo_height() // 2) - (window.winfo_height() // 2)
    window.geometry(f"+{x}+{y}")

# --- NEUE UI-KOMPONENTEN FÜR KLAPPMENÜS (ACCORDIONS) ---
class ScrollableFrame(ttk.Frame):
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        
        # --- NEU: Kugelsicheres Ermitteln der Hintergrundfarbe ---
        try:
            bg_color = container.cget('bg')
        except tk.TclError:
            # Falls es ein modernes ttk-Widget ist, nimm die Farbe vom Hauptfenster
            bg_color = container.winfo_toplevel().cget('bg')
            
        # Canvas für das Scroll-Verhalten
        self.canvas = tk.Canvas(self, highlightthickness=0, bg=bg_color)
        
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind('<Configure>', self._on_canvas_configure)
        
        self.canvas_window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._wheel_bound = False
        self.bind("<Enter>", self._bind_mousewheel)
        self.bind("<Leave>", self._unbind_mousewheel)
        self.bind("<Destroy>", self._unbind_mousewheel)

    def _on_canvas_configure(self, event):
        # Passt die Breite des inneren Frames dynamisch ans Fenster an
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    def _bind_mousewheel(self, event=None):
        if self._wheel_bound:
            return
        try:
            top = self.winfo_toplevel()
            top.bind("<MouseWheel>", self._on_mousewheel)
            top.bind("<Button-4>", self._on_mousewheel_linux)
            top.bind("<Button-5>", self._on_mousewheel_linux)
            self._wheel_bound = True
        except Exception:
            pass

    def _unbind_mousewheel(self, event=None):
        if not self._wheel_bound:
            return
        self._wheel_bound = False
        try:
            top = self.winfo_toplevel()
            top.unbind("<MouseWheel>")
            top.unbind("<Button-4>")
            top.unbind("<Button-5>")
        except Exception:
            pass

    def _on_mousewheel(self, event):
        try:
            # Prüfen, ob das Element überhaupt noch existiert, bevor wir scrollen!
            if self.canvas.winfo_exists():
                delta = event.delta
                if abs(delta) >= 120:
                    units = int(-1 * (delta / 120))
                else:
                    units = -1 if delta > 0 else 1
                self.canvas.yview_scroll(units, "units")
        except Exception:
            pass

    def _on_mousewheel_linux(self, event):
        try:
            if self.canvas.winfo_exists():
                units = -1 if event.num == 4 else 1
                self.canvas.yview_scroll(units, "units")
        except Exception:
            pass

class CollapsibleFrame(ttk.Frame):
    def __init__(self, parent, title="", *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.show = tk.BooleanVar(value=False)
        
        self.frm_header = ttk.Frame(self)
        self.frm_header.pack(fill="x", pady=(5,0))
        
        # Der Toggle-Button
        self.btn_toggle = ttk.Checkbutton(
            self.frm_header, text=f"▶  {title}", 
            command=self.toggle, variable=self.show, style="Toolbutton"
        )
        self.btn_toggle.pack(fill="x", expand=True, ipady=5)
        
        # Container für den Inhalt
        self.content = ttk.Frame(self, padding=15)
        
    def toggle(self):
        if self.show.get():
            self.btn_toggle.config(text=self.btn_toggle.cget("text").replace("▶", "▼"))
            self.content.pack(fill="both", expand=True)
        else:
            self.btn_toggle.config(text=self.btn_toggle.cget("text").replace("▼", "▶"))
            self.content.pack_forget()
