# core/colors.py

# Zentrale Single Source of Truth für alle Filament-Farbzuordnungen in VibeSpool.

# 1. Hex-Code -> schöner deutscher Farbname (z. B. beim Import / Farb-Picker)
HEX_TO_NAME = {
    # --- Schwarz, Weiß & Grautöne ---
    "#000000": "Schwarz",
    "#1C1C1C": "Anthrazit",
    "#2F4F4F": "Schiefergrau",
    "#696969": "Dunkelgrau",
    "#808080": "Grau",
    "#A9A9A9": "Mittelgrau",
    "#D3D3D3": "Hellgrau",
    "#FFFFFF": "Weiß",
    "#F5F5F5": "Rauchweiß",

    # --- Metall- & Spezialtöne ---
    "#C0C0C0": "Silber",
    "#FFD700": "Gold",
    "#B87333": "Kupfer",
    "#CD7F32": "Bronze",
    "#E5E4E2": "Platin",
    "#B7410E": "Rost",

    # --- Natur, Beige & Braun ---
    "#F5F5DC": "Beige",
    "#FFFFF0": "Elfenbein",
    "#E3DAC9": "Knochenweiß",
    "#D2B48C": "Hellbraun (Tan)",
    "#DEB887": "Holz / Sand",
    "#A52A2A": "Braun",
    "#8B4513": "Sattelbraun",
    "#3D0C02": "Dunkelbraun",
    "#7B3F00": "Schokobraun",

    # --- Rot & Orange ---
    "#FF0000": "Rot",
    "#DC143C": "Karmesinrot",
    "#B22222": "Ziegelrot",
    "#8B0000": "Dunkelrot",
    "#800000": "Weinrot",
    "#E2725B": "Terracotta",
    "#FF4500": "Orangerot",
    "#FFA500": "Orange",
    "#FF8C00": "Dunkelorange",

    # --- Gelb ---
    "#FFFF00": "Gelb",
    "#FFD700": "Sonnengelb",
    "#FFDB58": "Senfgelb",
    "#FFF700": "Zitronengelb",

    # --- Grün ---
    "#008000": "Grün",
    "#00FF00": "Limette",
    "#32CD32": "Hellgrün",
    "#228B22": "Waldgrün",
    "#006400": "Dunkelgrün",
    "#808000": "Olivgrün",
    "#556B2F": "Dunkeloliv",
    "#98FF98": "Mintgrün",
    "#00A86B": "Jade",
    "#50C878": "Smaragdgrün",

    # --- Blau & Cyan ---
    "#0000FF": "Blau",
    "#000080": "Marineblau",
    "#00008B": "Dunkelblau",
    "#4169E1": "Königsblau",
    "#1E90FF": "Dodgerblau",
    "#87CEEB": "Himmelblau",
    "#B0E0E6": "Eisblau",
    "#00FFFF": "Cyan",
    "#40E0D0": "Türkis",
    "#008080": "Krickente (Teal)",
    "#0F52BA": "Saphirblau",

    # --- Pink, Lila & Violett ---
    "#FFC0CB": "Pink",
    "#FF69B4": "Hot Pink",
    "#FF1493": "Tiefpink",
    "#FF00FF": "Magenta",
    "#800080": "Lila",
    "#8A2BE2": "Blauviolett",
    "#9932CC": "Dunkel-Orchidee",
    "#4B0082": "Indigo",
    "#E6E6FA": "Lavendel",
    "#C8A2C8": "Flieder",
    "#8E4585": "Pflaume",
    "#9966CC": "Amethyst",
}

# 2. Farbname (DE/EN) -> Hex-Code (Single Source of Truth für Text-Parsing & Icons)
NAME_TO_HEX = {
    # Schwarz, Grau & Silber
    "black": "#000000", "schwarz": "#000000", "grey": "#808080", "gray": "#808080",
    "grau": "#808080", "silver": "#C0C0C0", "silber": "#C0C0C0", "anthrazit": "#333333",
    "dark": "#222222", "dunkel": "#222222", "ash": "#B2BEB5", "asche": "#B2BEB5",
    "graphit": "#41424C", "graphite": "#41424C", "slate": "#708090", "schiefer": "#708090",

    # Modifiers standalone fallbacks
    "hell": "#E0E0E0", "light": "#E0E0E0", "pale": "#E0E0E0", "blass": "#E0E0E0", "soft": "#E0E0E0",
    "deep": "#222222", "tief": "#222222",

    # Weiß, Natur & Beige
    "white": "#FFFFFF", "weiß": "#FFFFFF", "weiss": "#FFFFFF", "natural": "#F5F5DC",
    "natur": "#F5F5DC", "beige": "#F5F5DC", "ivory": "#FFFFF0", "elfenbein": "#FFFFF0",
    "cream": "#FFFDD0", "creme": "#FFFDD0", "bone": "#E3DAC9", "knochen": "#E3DAC9",
    "sand": "#C2B280", "pearl": "#EAE0C8", "perle": "#EAE0C8",

    # Rot, Rosa & Pink
    "red": "#FF0000", "rot": "#FF0000", "pink": "#FFC0CB", "rosa": "#FFC0CB", "rose": "#FFC0CB",
    "magenta": "#FF00FF", "maroon": "#800000", "weinrot": "#800000", "bordeaux": "#800000",
    "crimson": "#DC143C", "karmesin": "#DC143C", "ruby": "#E0115F", "rubin": "#E0115F",
    "salmon": "#FA8072", "lachs": "#FA8072", "coral": "#FF7F50", "koralle": "#FF7F50",
    "peach": "#FFE5B4", "pfirsich": "#FFE5B4", "plum": "#8E4585", "pflaume": "#8E4585",

    # Gelb, Orange & Braun
    "yellow": "#FFFF00", "gelb": "#FFFF00", "dunkelgelb": "#CC9900", "darkyellow": "#CC9900",
    "orange": "#FFA500", "gold": "#FFD700", "terracotta": "#E2725B", "terrakotta": "#E2725B",
    "mustard": "#FFDB58", "senf": "#FFDB58", "lemon": "#FFF700", "zitrone": "#FFF700",
    "brown": "#A52A2A", "braun": "#A52A2A", "copper": "#B87333", "kupfer": "#B87333",
    "bronze": "#CD7F32", "chocolate": "#7B3F00", "schoko": "#7B3F00", "wood": "#8B5A2B",
    "holz": "#8B5A2B", "caramel": "#FFD59A", "karamell": "#FFD59A", "amber": "#FFBF00",
    "bernstein": "#FFBF00", "rust": "#B7410E", "rost": "#B7410E",

    # Blau & Türkis
    "blue": "#0000FF", "blau": "#0000FF", "navy": "#000080", "marine": "#000080",
    "cyan": "#00FFFF", "turquoise": "#40E0D0", "türkis": "#40E0D0", "tuerkis": "#40E0D0",
    "teal": "#008080", "sky": "#87CEEB", "himmel": "#87CEEB", "azure": "#007FFF",
    "azur": "#007FFF", "sapphire": "#0F52BA", "saphir": "#0F52BA", "cobalt": "#0047AB",
    "kobalt": "#0047AB",

    # Grün
    "green": "#008000", "grün": "#008000", "gruen": "#008000", "mint": "#98FF98",
    "minze": "#98FF98", "olive": "#808000", "oliv": "#808000", "lime": "#00FF00",
    "limette": "#00FF00", "forest": "#228B22", "wald": "#228B22", "jade": "#00A86B",
    "emerald": "#50C878", "smaragd": "#50C878", "neon": "#39FF14",

    # Lila
    "purple": "#800080", "lila": "#800080", "violet": "#EE82EE", "violett": "#EE82EE",
    "lavender": "#E6E6FA", "lavendel": "#E6E6FA", "lilac": "#C8A2C8", "flieder": "#C8A2C8",
    "amethyst": "#9966CC", "aubergine": "#3D0C02",
}

# 3. Finish- & Effekt-Fallbacks (wenn keine echte Basisfarbe genannt wurde)
FALLBACK_COLOR_MAP = {
    "clear": "#E0E0E0", "klar": "#E0E0E0", "transparent": "#E0E0E0", "translucent": "#E0E0E0",
    "glow": "#CCFFCC", "leucht": "#CCFFCC", "glass": "#E0E0E0", "glas": "#E0E0E0",
    "milky": "#F8F8FF", "milchig": "#F8F8FF", "frost": "#E0E0E0", "eis": "#E0E0E0",
    "marble": "#EAEAEA", "marmor": "#EAEAEA", "silk": "#F5F5F5", "seide": "#F5F5F5",
}

# 4. Farb-Modifikatoren (Schattierung / Finish)
COLOR_MODIFIERS = {
    "dunkel": "dark", "dark": "dark", "deep": "dark", "tief": "dark",
    "hell": "light", "light": "light", "pale": "light", "blass": "light", "soft": "light",
    "jade": "jade",
    "neon": "neon",
    "silk": "finish", "seide": "finish", "seiden": "finish",
    "clear": "finish", "klar": "finish", "transparent": "finish", "translucent": "finish",
    "glow": "finish", "leucht": "finish", "glass": "finish", "glas": "finish",
    "milky": "finish", "milchig": "finish", "frost": "finish", "eis": "finish",
    "marble": "finish", "marmor": "finish",
}


def get_color_name_from_hex(hex_code):
    """
    Sucht den passenden Namen zu einem Hex-Code.
    Gibt einen leeren String zurück, wenn der Code nicht bekannt ist.
    """
    if not hex_code:
        return ""

    return HEX_TO_NAME.get(hex_code.upper(), "")