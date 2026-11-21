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

GAME_THEMES = {
    "Minecraft (PaperMC)": {
        "primary": "#2E7D32",
        "hover": "#1B5E20",
        "accent": "#4ADE80",
        "card_tint": "#142218",
        "border": "#22543D",
    },
    "Project Zomboid": {
        "primary": "#475569",
        "hover": "#334155",
        "accent": "#CBD5E1",
        "card_tint": "#1B1F26",
        "border": "#475569",
    },
    "Valheim": {
        "primary": "#C2410C",
        "hover": "#9A3412",
        "accent": "#FB923C",
        "card_tint": "#241714",
        "border": "#7C2D12",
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