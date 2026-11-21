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

# Catálogo completo de comandos por juego:
# (comando_base, descripcion, lista_de_argumentos_sugeridos, es_frecuente)
GAME_COMMANDS = {
    "Minecraft (PaperMC)": [
        ("time set", "Cambiar hora del mundo", ["day", "noon", "sunset", "night", "midnight"], True),
        ("weather", "Cambiar clima", ["clear", "rain", "thunder"], True),
        ("gamemode", "Cambiar modo de juego", ["survival <jugador>", "creative <jugador>", "adventure <jugador>", "spectator <jugador>"], True),
        ("difficulty", "Cambiar dificultad", ["peaceful", "easy", "normal", "hard"], True),
        ("save-all", "Guardar el mundo en disco", [], True),
        ("list", "Listar jugadores conectados", [], True),
        ("say", "Enviar anuncio global", ["<mensaje>"], True),
        ("tp", "Teletransportar jugador", ["<jugador1> <jugador2>", "<jugador> <x> <y> <z>"], False),
        ("give", "Entregar ítems a un jugador", ["<jugador> diamond 64", "<jugador> golden_apple 16", "<jugador> ender_pearl 16"], False),
        ("effect give", "Aplicar efecto de poción", ["<jugador> speed 60 1", "<jugador> night_vision 300 0", "<jugador> regeneration 30 2"], False),
        ("effect clear", "Quitar todos los efectos", ["<jugador>"], False),
        ("gamerule", "Modificar regla del mundo", ["keepInventory true", "keepInventory false", "mobGriefing false", "doDaylightCycle false", "doWeatherCycle false"], False),
        ("op", "Dar permisos de administrador", ["<jugador>"], False),
        ("deop", "Quitar permisos de administrador", ["<jugador>"], False),
        ("kick", "Expulsar jugador", ["<jugador> Motivo"], False),
        ("ban", "Banear jugador por nombre", ["<jugador> Motivo"], False),
        ("pardon", "Quitar baneo a un jugador", ["<jugador>"], False),
        ("whitelist", "Gestionar lista blanca", ["on", "off", "list", "add <jugador>", "remove <jugador>"], False),
        ("setworldspawn", "Fijar punto de aparición global", ["", "<x> <y> <z>"], False),
        ("seed", "Mostrar semilla del mundo", [], False),
        ("kill", "Eliminar entidades o jugador", ["@e[type=item]", "<jugador>"], False),
        ("stop", "Guardar y apagar el servidor", [], False),
    ],
    "Project Zomboid": [
        ("save", "Guardar partida actual", [], True),
        ("players", "Listar jugadores conectados", [], True),
        ("servermsg", "Enviar mensaje global en pantalla", ["<mensaje>"], True),
        ("stoprain", "Detener la lluvia", [], True),
        ("startrain", "Iniciar lluvia", ["50", "100"], True),
        ("setaccesslevel", "Cambiar rango de jugador", ['"<jugador>" admin', '"<jugador>" moderator', '"<jugador>" gm', '"<jugador>" none'], True),
        ("godmode", "Activar/desactivar modo dios", ['"<jugador>" -true', '"<jugador>" -false'], False),
        ("invisible", "Hacer invisible a un jugador", ['"<jugador>" -true', '"<jugador>" -false'], False),
        ("noclip", "Activar/desactivar atravesar paredes", ['"<jugador>" -true', '"<jugador>" -false'], False),
        ("teleport", "Teletransportar jugador a otro", ['"<jugador1>" "<jugador2>"'], False),
        ("teleportto", "Teletransportar a coordenadas", ["<x>,<y>,<z>"], False),
        ("additem", "Dar ítem a un jugador", ['"<jugador>" Base.Axe 1', '"<jugador>" Base.Katana 1', '"<jugador>" Base.Sledgehammer 1'], False),
        ("addxp", "Añadir experiencia a habilidad", ['"<jugador>" Carpentry=500', '"<jugador>" Aiming=500', '"<jugador>" Mechanics=500'], False),
        ("createhorde", "Generar horda cerca de jugador", ['50 "<jugador>"', '150 "<jugador>"'], False),
        ("chopper", "Lanzar evento de helicóptero", [], False),
        ("gunshot", "Simular disparo lejano", [], False),
        ("alarm", "Activar alarma de edificio", [], False),
        ("kick", "Expulsar jugador", ['"<jugador>"'], False),
        ("banuser", "Banear usuario", ['"<jugador>" -ip -r "Motivo"'], False),
        ("unbanuser", "Desbanear usuario", ['"<jugador>"'], False),
        ("reloadoptions", "Recargar ServerOptions.ini", [], False),
        ("quit", "Guardar y cerrar servidor", [], False),
    ],
    "Valheim": [
        ("save", "Forzar guardado del mundo", [], True),
        ("info", "Mostrar información del servidor", [], True),
        ("kick", "Expulsar jugador por nombre/ID", ["<jugador>"], True),
        ("ban", "Banear jugador", ["<jugador>"], True),
        ("unban", "Desbanear jugador", ["<jugador>"], True),
        ("banned", "Ver lista de baneados", [], True),
        ("help", "Mostrar comandos disponibles", [], False),
    ],
}