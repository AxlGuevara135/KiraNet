from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_PORTS = {
    "Minecraft (PaperMC)": "25565",
    "Minecraft (Fabric)": "25565",
    "Minecraft (Forge)": "25565",
    "Minecraft (NeoForge)": "25565",
    "Project Zomboid": "16261",
    "Valheim": "2456",
    "Terraria": "7777",
    "7 Days to Die": "26900",
    "Left 4 Dead 2": "27015",
    "Don't Starve Together": "10999",
}

_MC_ICON = BASE_DIR / "assets" / "img" / "minecraft.png"
_MC_BG = BASE_DIR / "assets" / "img" / "minecraft fondo.png"

GAME_ICONS = {
    "Minecraft (PaperMC)": _MC_ICON,
    "Minecraft (Fabric)": _MC_ICON,
    "Minecraft (Forge)": _MC_ICON,
    "Minecraft (NeoForge)": _MC_ICON,
    "Project Zomboid": BASE_DIR / "assets" / "img" / "zomboid.png",
    "Valheim": BASE_DIR / "assets" / "img" / "valheim.png",
    "Terraria": BASE_DIR / "assets" / "img" / "terraria.png",
    "7 Days to Die": BASE_DIR / "assets" / "img" / "7days.png",
    "Left 4 Dead 2": BASE_DIR / "assets" / "img" / "l4d2.png",
    "Don't Starve Together": BASE_DIR / "assets" / "img" / "dst.png",
}

GAME_BACKGROUNDS = {
    "Minecraft (PaperMC)": _MC_BG,
    "Minecraft (Fabric)": _MC_BG,
    "Minecraft (Forge)": _MC_BG,
    "Minecraft (NeoForge)": _MC_BG,
    "Project Zomboid": BASE_DIR / "assets" / "img" / "zomboid-fondo.png",
    "Valheim": BASE_DIR / "assets" / "img" / "valheim-fondo.png",
    "Terraria": BASE_DIR / "assets" / "img" / "terraria-fondo.png",
    "7 Days to Die": BASE_DIR / "assets" / "img" / "7days-fondo.png",
    "Left 4 Dead 2": BASE_DIR / "assets" / "img" / "l4d2-fondo.png",
    "Don't Starve Together": BASE_DIR / "assets" / "img" / "dst-fondo.png",
}

WELCOME_BG = BASE_DIR / "assets" / "img" / "inicio-fondo.png"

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

_MC_THEME = {
    "primary": "#4C9A2A",
    "hover": "#3B7A20",
    "accent": "#76B900",
    "card_tint": "#1B2118",
    "border": "#3A4F2F",
}

GAME_THEMES = {
    "Minecraft (PaperMC)": dict(_MC_THEME),
    "Minecraft (Fabric)": dict(_MC_THEME),
    "Minecraft (Forge)": dict(_MC_THEME),
    "Minecraft (NeoForge)": dict(_MC_THEME),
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
    "Terraria": {
        "primary": "#16A34A",
        "hover": "#15803D",
        "accent": "#4ADE80",
        "card_tint": "#16211A",
        "border": "#2E5A3E",
    },
    "7 Days to Die": {
        "primary": "#B91C1C",
        "hover": "#991B1B",
        "accent": "#F87171",
        "card_tint": "#231717",
        "border": "#5C2B2B",
    },
    "Left 4 Dead 2": {
        "primary": "#CA8A04",
        "hover": "#A16207",
        "accent": "#FACC15",
        "card_tint": "#221E15",
        "border": "#574923",
    },
    "Don't Starve Together": {
        "primary": "#7C3AED",
        "hover": "#6D28D9",
        "accent": "#C084FC",
        "card_tint": "#1E1926",
        "border": "#48346B",
    },
}

_MINECRAFT_COMMANDS = [
    ("time set", "Cambiar hora del mundo", ["day", "noon", "sunset", "night", "midnight"], True),
    ("weather", "Cambiar clima", ["clear", "rain", "thunder"], True),
    ("gamemode", "Cambiar modo de juego", ["survival <jugador>", "creative <jugador>", "adventure <jugador>", "spectator <jugador>"], True),
    ("difficulty", "Cambiar dificultad", ["peaceful", "easy", "normal", "hard"], True),
    ("save-all", "Guardar el mundo en disco", [], True),
    ("list", "Listar jugadores conectados", [], True),
    ("say", "Enviar anuncio global", ["<mensaje>"], True),
    ("tp", "Teletransportar jugador", ["<jugador1> <jugador2>", "<jugador> <x> <y> <z>"], False),
    ("give", "Entregar ítems a un jugador", ["<jugador> diamond 64", "<jugador> golden_apple 16"], False),
    ("gamerule", "Modificar regla del mundo", ["keepInventory true", "keepInventory false", "mobGriefing false"], False),
    ("op", "Dar permisos de administrador", ["<jugador>"], False),
    ("kick", "Expulsar jugador", ["<jugador> Motivo"], False),
    ("ban", "Banear jugador por nombre", ["<jugador> Motivo"], False),
    ("stop", "Guardar y apagar el servidor", [], False),
]

GAME_COMMANDS = {
    "Minecraft (PaperMC)": list(_MINECRAFT_COMMANDS),
    "Minecraft (Fabric)": list(_MINECRAFT_COMMANDS),
    "Minecraft (Forge)": list(_MINECRAFT_COMMANDS),
    "Minecraft (NeoForge)": list(_MINECRAFT_COMMANDS),
    "Project Zomboid": [
        ("save", "Guardar partida actual", [], True),
        ("players", "Listar jugadores conectados", [], True),
        ("servermsg", "Enviar mensaje global en pantalla", ["<mensaje>"], True),
        ("stoprain", "Detener la lluvia", [], True),
        ("startrain", "Iniciar lluvia", ["50", "100"], True),
        ("setaccesslevel", "Cambiar rango de jugador", ['"<jugador>" admin', '"<jugador>" moderator', '"<jugador>" none'], True),
        ("godmode", "Activar/desactivar modo dios", ['"<jugador>" -true', '"<jugador>" -false'], False),
        ("additem", "Dar ítem a un jugador", ['"<jugador>" Base.Axe 1', '"<jugador>" Base.Katana 1'], False),
        ("createhorde", "Generar horda cerca de jugador", ['50 "<jugador>"', '150 "<jugador>"'], False),
        ("chopper", "Lanzar evento de helicóptero", [], False),
        ("kick", "Expulsar jugador", ['"<jugador>"'], False),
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
    "Terraria": [
        ("save", "Guardar el mundo en disco", [], True),
        ("playing", "Listar jugadores conectados", [], True),
        ("say", "Enviar mensaje al chat global", ["<mensaje>"], True),
        ("dawn", "Cambiar hora al amanecer (4:30 AM)", [], True),
        ("noon", "Cambiar hora al mediodía (12:00 PM)", [], True),
        ("dusk", "Cambiar hora al anochecer (7:30 PM)", [], True),
        ("midnight", "Cambiar hora a medianoche (12:00 AM)", [], False),
        ("time", "Consultar hora actual del mundo", [], False),
        ("maxplayers", "Ver límite máximo de jugadores", [], False),
        ("password", "Cambiar o ver contraseña del servidor", ["<nueva_clave>"], False),
        ("kick", "Expulsar jugador", ["<jugador>"], False),
        ("ban", "Banear jugador", ["<jugador>"], False),
        ("exit", "Guardar y cerrar el servidor", [], False),
    ],
    "7 Days to Die": [
        ("saveworld", "Guardar el mundo inmediatamente", [], True),
        ("listplayers", "Listar jugadores conectados y su ping", [], True),
        ("say", "Enviar anuncio al chat global", ['"<mensaje>"'], True),
        ("settime", "Cambiar día y hora (Día Hora Minuto)", ["1 08 00", "7 18 00", "7 22 00"], True),
        ("gettime", "Mostrar día y hora actual", [], True),
        ("spawnairdrop", "Lanzar suministro aéreo", [], True),
        ("admin add", "Dar permisos de administrador", ["<jugador> 0"], False),
        ("teleportplayer", "Teletransportar jugador a otro", ["<jugador1> <jugador2>"], False),
        ("give", "Entregar ítem a jugador", ["<jugador> gunHandgunT1Pistol 1"], False),
        ("kick", "Expulsar jugador", ['<jugador> "Motivo"'], False),
        ("ban add", "Banear jugador", ['<jugador> 1 days "Motivo"'], False),
        ("shutdown", "Guardar y apagar el servidor", [], False),
    ],
    "Left 4 Dead 2": [
        ("status", "Ver estado, mapa e IP de jugadores", [], True),
        ("say", "Enviar mensaje global al chat", ["<mensaje>"], True),
        ("changelevel", "Cambiar campaña/mapa", ["c1m1_hotel", "c2m1_highway", "c3m1_plankcountry", "c5m1_waterfront", "c8m1_apartment"], True),
        ("mp_gamemode", "Cambiar modo de juego", ["coop", "versus", "survival", "realism", "scavenge"], True),
        ("z_difficulty", "Cambiar dificultad de infectados", ["Easy", "Normal", "Hard", "Impossible"], True),
        ("sv_cheats", "Activar o desactivar trucos", ["1", "0"], False),
        ("director_force_panic_event", "Provocar horda de infectados", [], False),
        ("z_spawn", "Generar infectado especial", ["tank", "witch", "hunter", "smoker", "boomer", "charger"], False),
        ("kick", "Expulsar jugador", ["<jugador>"], False),
        ("banid", "Banear jugador por SteamID", ["0 <steamid> kick"], False),
        ("quit", "Cerrar el servidor", [], False),
    ],
    "Don't Starve Together": [
        ("c_save()", "Guardar el mundo inmediatamente", [], True),
        ("c_announce", "Anunciar mensaje en pantalla", ['("<mensaje>")'], True),
        ("c_listallplayers()", "Listar jugadores conectados", [], True),
        ("TheWorld:PushEvent", "Cambiar fase del día", ['("ms_nextphase")', '("ms_nextcycle")'], True),
        ("c_gonext", "Teletransportarse a entidad", ['("wormhole")', '("multiplayer_portal")'], False),
        ("c_give", "Entregar ítems al jugador", ['("log", 20)', '("rocks", 20)', '("goldnugget", 10)', '("meat", 10)'], False),
        ("c_godmode()", "Activar/desactivar modo dios", [], False),
        ("c_rollback", "Retroceder días guardados", ["(1)", "(2)"], False),
        ("c_regenerateworld()", "Regenerar mundo desde cero", [], False),
        ("TheNet:Kick", "Expulsar jugador por ID", ['("<userid>")'], False),
        ("c_shutdown(true)", "Guardar y apagar servidor", [], False),
    ],
}