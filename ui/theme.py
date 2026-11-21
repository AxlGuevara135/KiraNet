from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_PORTS = {
    "Minecraft (PaperMC)": "25565",
    "Project Zomboid": "16261",
    "Valheim": "2456",
}

GAME_ICONS = {
    "Minecraft (PaperMC)": BASE_DIR / "assets" / "img" / "minecraft.png",
    "Project Zomboid": BASE_DIR / "assets" / "img" / "zomboid.png",
    "Valheim": BASE_DIR / "assets" / "img" / "valheim.png",
}

GAME_BACKGROUNDS = {
    "Minecraft (PaperMC)": BASE_DIR / "assets" / "img" / "minecraft fondo.png",
    "Project Zomboid": BASE_DIR / "assets" / "img" / "zomboid-fondo.png",
    "Valheim": BASE_DIR / "assets" / "img" / "valheim-fondo.png",
}

# Tokens estructurales inspirados en NVIDIA Broadcast
NV_STYLE = {
    "bg_root": "#141414",
    "bg_surface": "#1C1C1C",
    "bg_control": "#262626",
    "bg_control_hover": "#323232",
    "border_subtle": "#333333",
    "text_primary": "#F2F2F2",
    "text_secondary": "#9E9E9E",
    "radius_card": 4,
    "radius_control": 4,
}

GAME_THEMES = {
    "Minecraft (PaperMC)": {
        "primary": "#4C9A2A",
        "hover": "#3B7A20",
        "accent": "#76B900",
        "card_tint": "#1B2118",
        "border": "#3A4F2F",
    },
    "Project Zomboid": {
        "primary": "#475569",
        "hover": "#334155",
        "accent": "#94A3B8",
        "card_tint": "#1B1E23",
        "border": "#3B4252",
    },
    "Valheim": {
        "primary": "#C2410C",
        "hover": "#9A3412",
        "accent": "#FB923C",
        "card_tint": "#231916",
        "border": "#573226",
    },
}

QUICK_ACTIONS = {
    "Minecraft (PaperMC)": [
        ("💾 Guardar Mundo", "save-all"),
        ("☀️ Hacer de Día", "time set day"),
        ("🌤️ Despejar Clima", "weather clear"),
        ("📋 Listar Jugadores", "list"),
    ],
    "Project Zomboid": [
        ("💾 Guardar Partida", "save"),
        ("👥 Ver Jugadores", "players"),
        ("🌦️ Detener Lluvia", "stoprain"),
        ("📢 Anuncio Global", "servermsg Bienvenidos al servidor KiraNet"),
    ],
    "Valheim": [
        ("💾 Guardar Mundo", "save"),
        ("ℹ️ Info del Servidor", "info"),
    ],
}