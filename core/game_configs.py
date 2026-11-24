import re
from pathlib import Path
from typing import Callable
from xml.sax.saxutils import quoteattr
import xml.etree.ElementTree as ET

DEFAULT_SERVER_PASSWORD = "KiraNet123!"
DEFAULT_TELNET_PORT = 8081


def _clean_quoted_arg(val: str) -> str:
    """Reemplaza comillas dobles para no romper valores entre comillas en .cfg o .bat."""
    return str(val).replace('"', "'").strip()


# Esquema completo de parámetros por juego:
# (section, key, label, kind, default, options_or_placeholder)
GAME_PARAM_SCHEMAS: dict[str, list[tuple[str, str, str, str, str, list[str] | str]]] = {
    "Minecraft (PaperMC)": [
        ("General y Red", "motd", "Nombre / MOTD del servidor", "entry", "Servidor KiraNet", "Un mundo de Minecraft"),
        ("General y Red", "port", "Puerto del servidor (server-port)", "entry", "25565", "25565"),
        ("General y Red", "max_players", "Máximo de jugadores (max-players)", "entry", "10", "10"),
        ("General y Red", "online_mode", "Online Mode (verificar cuentas Mojang)", "switch", "false", ""),
        ("Mundo y Generación", "level_name", "Nombre de carpeta de mundo (level-name)", "entry", "world", "world"),
        ("Mundo y Generación", "level_seed", "Semilla del mundo (level-seed)", "entry", "", "Opcional"),
        ("Mundo y Generación", "allow_nether", "Permitir Nether (allow-nether)", "switch", "true", ""),
        ("Mundo y Generación", "view_distance", "Distancia de visión (view-distance)", "combo", "10", ["6", "8", "10", "12", "16", "20"]),
        ("Mundo y Generación", "simulation_distance", "Distancia de simulación (simulation-distance)", "combo", "8", ["4", "6", "8", "10", "12"]),
        ("Jugabilidad y Reglas", "gamemode", "Modo de juego (gamemode)", "combo", "survival", ["survival", "creative", "adventure", "spectator"]),
        ("Jugabilidad y Reglas", "difficulty", "Dificultad (difficulty)", "combo", "normal", ["peaceful", "easy", "normal", "hard"]),
        ("Jugabilidad y Reglas", "pvp", "Combate entre jugadores (pvp)", "switch", "true", ""),
        ("Jugabilidad y Reglas", "hardcore", "Modo Hardcore (hardcore)", "switch", "false", ""),
        ("Jugabilidad y Reglas", "spawn_animals", "Generar animales (spawn-animals)", "switch", "true", ""),
        ("Jugabilidad y Reglas", "spawn_monsters", "Generar monstruos (spawn-monsters)", "switch", "true", ""),
        ("Seguridad y Admin", "white_list", "Lista blanca activa (white-list)", "switch", "false", ""),
        ("Seguridad y Admin", "enable_command_block", "Bloques de comandos (enable-command-block)", "switch", "true", ""),
        ("Seguridad y Admin", "spawn_protection", "Radio protección de spawn (spawn-protection)", "entry", "0", "0"),
    ],
    "7 Days to Die": [
        ("General y Red", "motd", "Nombre del servidor (ServerName)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "server_description", "Descripción (ServerDescription)", "entry", "Servidor alojado con KiraNet", "Descripción"),
        ("General y Red", "port", "Puerto principal (ServerPort)", "entry", "26900", "26900"),
        ("General y Red", "max_players", "Máximo de jugadores (ServerMaxPlayerCount)", "entry", "8", "8"),
        ("General y Red", "password", "Contraseña del servidor (ServerPassword)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "server_visibility", "Visibilidad (0=Oculto, 1=Amigos, 2=Público)", "combo", "2", ["0", "1", "2"]),
        ("General y Red", "allow_crossplay", "Permitir Crossplay (ServerAllowCrossplay)", "switch", "true", ""),
        ("Mundo y Partida", "game_world", "Mapa / Mundo (GameWorld)", "combo", "Navezgane", ["Navezgane", "Pregen04k1", "Pregen06k1", "Pregen08k1", "Pregen10k1", "RWG"]),
        ("Mundo y Partida", "game_name", "Nombre de guardado (GameName)", "entry", "KiraNetSave", "KiraNetSave"),
        ("Mundo y Partida", "world_gen_size", "Tamaño RWG (WorldGenSize)", "combo", "6144", ["4096", "6144", "8192", "10240"]),
        ("Mundo y Partida", "world_gen_seed", "Semilla RWG (WorldGenSeed)", "entry", "", "Opcional para RWG"),
        ("Jugabilidad y Reglas", "game_difficulty", "Dificultad (0=Scavenger .. 5=Insane)", "combo", "2", ["0", "1", "2", "3", "4", "5"]),
        ("Jugabilidad y Reglas", "player_killing_mode", "Modo PvP (0=Sin matar, 1=Aliados, 2=Extraños, 3=Todos)", "combo", "3", ["0", "1", "2", "3"]),
        ("Jugabilidad y Reglas", "max_spawned_zombies", "Máximo de zombis simultáneos (MaxSpawnedZombies)", "entry", "64", "64"),
        ("Seguridad y Telnet", "eac_enabled", "Anti-Cheat EAC activo (EACEnabled)", "switch", "false", ""),
        ("Seguridad y Telnet", "telnet_enabled", "Consola Telnet activa (TelnetEnabled)", "switch", "true", ""),
        ("Seguridad y Telnet", "telnet_port", "Puerto Telnet (TelnetPort)", "entry", str(DEFAULT_TELNET_PORT), "8081"),
        ("Seguridad y Telnet", "telnet_password", "Contraseña Telnet (TelnetPassword)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
    ],
    "Project Zomboid": [
        ("General y Red", "motd", "Nombre público (PublicName)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "public_desc", "Descripción (PublicDescription)", "entry", "Servidor alojado con KiraNet", "Descripción"),
        ("General y Red", "port", "Puerto principal (DefaultPort)", "entry", "16261", "16261"),
        ("General y Red", "udp_port", "Puerto UDP directo (UDPPort)", "entry", "16262", "16262"),
        ("General y Red", "max_players", "Máximo de jugadores (MaxPlayers)", "entry", "16", "16"),
        ("General y Red", "password", "Contraseña de acceso (Password)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "admin_password", "Contraseña de Administrador (-adminpassword)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "open_server", "Registro abierto sin whitelist (Open)", "switch", "true", ""),
        ("General y Red", "public_server", "Listar en navegador público (Public)", "switch", "false", ""),
        ("Mundo y Guardado", "pause_empty", "Pausar mundo sin jugadores (PauseEmpty)", "switch", "true", ""),
        ("Mundo y Guardado", "save_every_minutes", "Autoguardado cada X minutos (SaveWorldEveryMinutes)", "entry", "15", "15"),
        ("Mundo y Guardado", "map_name", "Mapas activos (Map)", "entry", "Muldraugh, KY", "Muldraugh, KY"),
        ("Jugabilidad y Chat", "pvp", "Permitir PvP (PVP)", "switch", "true", ""),
        ("Jugabilidad y Chat", "safety_system", "Sistema de seguridad PvP (SafetySystem)", "switch", "true", ""),
        ("Jugabilidad y Chat", "global_chat", "Chat global habilitado (GlobalChat)", "switch", "true", ""),
        ("Jugabilidad y Chat", "voice_enable", "Chat de voz VOIP (VoiceEnable)", "switch", "true", ""),
        ("Mods y Workshop", "mods", "IDs de Mods separados por ; (Mods)", "entry", "", "mod1;mod2"),
        ("Mods y Workshop", "workshop_items", "IDs de Steam Workshop separados por ; (WorkshopItems)", "entry", "", "12345678;87654321"),
    ],
    "Valheim": [
        ("General y Red", "motd", "Nombre del servidor (-name)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "port", "Puerto UDP (-port)", "entry", "2456", "2456"),
        ("General y Red", "password", "Contraseña (mínimo 5 caracteres, -password)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "public_flag", "Visibilidad pública (-public: 0=Privado, 1=Público)", "combo", "0", ["0", "1"]),
        ("General y Red", "crossplay", "Habilitar Crossplay PlayFab (-crossplay)", "switch", "false", ""),
        ("Mundo y Guardado", "world_name", "Nombre del mundo (-world)", "entry", "KiraNetWorld", "KiraNetWorld"),
        ("Mundo y Guardado", "savedir", "Carpeta personalizada de guardados (-savedir)", "entry", "", "Opcional (ruta absoluta)"),
        ("Modificadores de Mundo", "preset", "Preset de dificultad (-preset)", "combo", "normal", ["normal", "casual", "easy", "hard", "hardcore", "immersive", "hammer"]),
        ("Modificadores de Mundo", "combat", "Modificador de combate (-modifier combat)", "combo", "default", ["default", "veryeasy", "easy", "hard", "veryhard"]),
        ("Modificadores de Mundo", "deathpenalty", "Penalización al morir (-modifier deathpenalty)", "combo", "default", ["default", "casual", "veryeasy", "easy", "hard", "hardcore"]),
        ("Modificadores de Mundo", "resources", "Tasa de recursos (-modifier resources)", "combo", "default", ["default", "muchless", "less", "more", "muchmore", "most"]),
    ],
    "Terraria": [
        ("General y Red", "motd", "Mensaje de bienvenida (motd)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "port", "Puerto TCP (port)", "entry", "7777", "7777"),
        ("General y Red", "max_players", "Máximo de jugadores (maxplayers)", "entry", "8", "8"),
        ("General y Red", "password", "Contraseña (password)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "upnp", "Redirección automática UPnP (upnp)", "switch", "false", ""),
        ("Mundo y Generación", "world_name", "Nombre del mundo (worldname)", "entry", "KiraNetWorld", "KiraNetWorld"),
        ("Mundo y Generación", "autocreate", "Tamaño si no existe (1=Pequeño, 2=Mediano, 3=Grande)", "combo", "2", ["1", "2", "3"]),
        ("Mundo y Generación", "seed", "Semilla del mundo (seed)", "entry", "", "Opcional"),
        ("Jugabilidad y Seguridad", "difficulty", "Dificultad (0=Classic, 1=Expert, 2=Master, 3=Journey)", "combo", "0", ["0", "1", "2", "3"]),
        ("Jugabilidad y Seguridad", "secure", "Protección anti-trampas adicional (secure)", "switch", "true", ""),
        ("Jugabilidad y Seguridad", "npcstream", "Frecuencia de sincronización NPC (npcstream)", "entry", "60", "60"),
    ],
    "Left 4 Dead 2": [
        ("General y Red", "motd", "Nombre del servidor (hostname)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "port", "Puerto UDP/TCP (-port)", "entry", "27015", "27015"),
        ("General y Red", "max_players", "Máximo de jugadores (+maxplayers)", "entry", "4", "4"),
        ("General y Red", "password", "Contraseña de partida (sv_password)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "server_ip", "IP de enlace (-ip, 0.0.0.0 = automática)", "entry", "0.0.0.0", "0.0.0.0"),
        ("General y Red", "sv_lan", "Modo solo LAN (sv_lan)", "switch", "false", ""),
        ("Partida y Mapas", "map_name", "Mapa inicial (+map)", "combo", "c1m1_hotel", [
            "c1m1_hotel",
            "c2m1_highway",
            "c3m1_plankcountry",
            "c4m1_milltown_a",
            "c5m1_waterfront",
            "c6m1_riverbank",
            "c7m1_docks",
            "c8m1_apartment",
            "c9m1_alleys",
            "c10m1_caves",
            "c11m1_greenhouse",
            "c12m1_hilltop",
            "c13m1_alpinecreek",
            "c14m1_junkyard",
        ]),
        ("Partida y Mapas", "game_mode", "Modo de juego (+mp_gamemode)", "combo", "coop", ["coop", "versus", "survival", "scavenge", "realism"]),
        ("Partida y Mapas", "allow_lobby_only", "Solo conectar desde lobby (sv_allow_lobby_connect_only)", "switch", "false", ""),
        ("Consola RCON", "rcon_password", "Contraseña RCON (rcon_password)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("Consola RCON", "alltalk", "Chat de voz entre equipos (sv_alltalk)", "switch", "false", ""),
    ],
    "Don't Starve Together": [
        ("General y Red", "motd", "Nombre del Cluster (cluster_name)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "cluster_description", "Descripción (cluster_description)", "entry", "Servidor KiraNet", "Servidor KiraNet"),
        ("General y Red", "port", "Puerto del servidor (server_port)", "entry", "10999", "10999"),
        ("General y Red", "max_players", "Máximo de jugadores (max_players)", "entry", "6", "6"),
        ("General y Red", "password", "Contraseña del cluster (cluster_password)", "entry", DEFAULT_SERVER_PASSWORD, DEFAULT_SERVER_PASSWORD),
        ("General y Red", "offline_cluster", "Modo offline / LAN sin Klei auth (offline_cluster)", "switch", "false", ""),
        ("Jugabilidad y Reglas", "game_mode", "Modo de juego (game_mode)", "combo", "survival", ["survival", "endless", "wilderness"]),
        ("Jugabilidad y Reglas", "cluster_intention", "Intención del servidor (cluster_intention)", "combo", "cooperative", ["cooperative", "social", "competitive", "madness"]),
        ("Jugabilidad y Reglas", "pvp", "Activar daño entre jugadores (pvp)", "switch", "false", ""),
        ("Jugabilidad y Reglas", "pause_when_empty", "Pausar mundo cuando está vacío (pause_when_empty)", "switch", "true", ""),
        ("Token y Shards", "klei_token", "Token de servidor Klei (cluster_token.txt)", "entry", "", "pds-g-..."),
        ("Token y Shards", "shard_enabled", "Habilitar multi-shard / cuevas (shard_enabled)", "switch", "false", ""),
    ],
}


def get_default_config(game_name: str, overrides: dict | None = None) -> dict[str, str]:
    """Devuelve un diccionario con todos los valores por defecto del juego más overrides opcionales."""
    result: dict[str, str] = {}
    for _sec, key, _label, _kind, default, _opts in GAME_PARAM_SCHEMAS.get(game_name, []):
        result[key] = str(default)
    if overrides:
        for k, v in overrides.items():
            if v is not None and str(v).strip() != "":
                result[k] = str(v).strip()
    return result


def read_game_config(game_name: str, server_dir: Path, fallback: dict | None = None) -> dict[str, str]:
    """Lee la configuración actual desde los archivos en disco del servidor y completa con defaults."""
    values = get_default_config(game_name, fallback)

    if game_name == "Minecraft (PaperMC)":
        props = server_dir / "server.properties"
        if props.exists():
            prop_map = {
                "motd": "motd",
                "server-port": "port",
                "max-players": "max_players",
                "online-mode": "online_mode",
                "level-name": "level_name",
                "level-seed": "level_seed",
                "allow-nether": "allow_nether",
                "view-distance": "view_distance",
                "simulation-distance": "simulation_distance",
                "gamemode": "gamemode",
                "difficulty": "difficulty",
                "pvp": "pvp",
                "hardcore": "hardcore",
                "spawn-animals": "spawn_animals",
                "spawn-monsters": "spawn_monsters",
                "white-list": "white_list",
                "enable-command-block": "enable_command_block",
                "spawn-protection": "spawn_protection",
            }
            for line in props.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" not in line or line.startswith("#"):
                    continue
                k, val = [p.strip() for p in line.split("=", 1)]
                if k in prop_map:
                    values[prop_map[k]] = val.lower() if val.lower() in ("true", "false") else val

    elif game_name == "7 Days to Die":
        xml_path = server_dir / "kiranet_serverconfig.xml"
        if xml_path.exists():
            xml_map = {
                "ServerName": "motd",
                "ServerDescription": "server_description",
                "ServerPort": "port",
                "ServerMaxPlayerCount": "max_players",
                "ServerPassword": "password",
                "ServerVisibility": "server_visibility",
                "ServerAllowCrossplay": "allow_crossplay",
                "GameWorld": "game_world",
                "GameName": "game_name",
                "WorldGenSize": "world_gen_size",
                "WorldGenSeed": "world_gen_seed",
                "GameDifficulty": "game_difficulty",
                "PlayerKillingMode": "player_killing_mode",
                "MaxSpawnedZombies": "max_spawned_zombies",
                "EACEnabled": "eac_enabled",
                "TelnetEnabled": "telnet_enabled",
                "TelnetPort": "telnet_port",
                "TelnetPassword": "telnet_password",
            }
            try:
                root = ET.parse(xml_path).getroot()
                props = {
                    elem.get("name"): (elem.get("value") or "")
                    for elem in root.iter("property")
                    if elem.get("name")
                }
                for prop_name, key in xml_map.items():
                    if prop_name in props:
                        values[key] = props[prop_name]
            except ET.ParseError:
                pass

    elif game_name == "Project Zomboid":
        ini_path = Path.home() / "Zomboid" / "Server" / "kiranet.ini"
        if ini_path.exists():
            ini_map = {
                "PublicName": "motd",
                "PublicDescription": "public_desc",
                "DefaultPort": "port",
                "UDPPort": "udp_port",
                "MaxPlayers": "max_players",
                "Password": "password",
                "Open": "open_server",
                "Public": "public_server",
                "PauseEmpty": "pause_empty",
                "SaveWorldEveryMinutes": "save_every_minutes",
                "Map": "map_name",
                "PVP": "pvp",
                "SafetySystem": "safety_system",
                "GlobalChat": "global_chat",
                "VoiceEnable": "voice_enable",
                "Mods": "mods",
                "WorkshopItems": "workshop_items",
            }
            for line in ini_path.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" not in line:
                    continue
                k, val = [p.strip() for p in line.split("=", 1)]
                if k in ini_map:
                    values[ini_map[k]] = val.lower() if val.lower() in ("true", "false") else val
        bat = server_dir / "start.bat"
        if bat.exists():
            m = re.search(r'-adminpassword\s+"([^"]*)"', bat.read_text(encoding="utf-8", errors="replace"))
            if m:
                values["admin_password"] = m.group(1)

    elif game_name == "Valheim":
        bat = server_dir / "start.bat"
        if bat.exists():
            txt = bat.read_text(encoding="utf-8", errors="replace")
            for pattern, key in [
                (r'-name\s+"([^"]*)"', "motd"),
                (r"-port\s+(\d+)", "port"),
                (r'-password\s+"([^"]*)"', "password"),
                (r"-public\s+(\d+)", "public_flag"),
                (r'-world\s+"([^"]*)"', "world_name"),
                (r'-savedir\s+"([^"]*)"', "savedir"),
                (r"-preset\s+(\S+)", "preset"),
                (r"-modifier\s+combat\s+(\S+)", "combat"),
                (r"-modifier\s+deathpenalty\s+(\S+)", "deathpenalty"),
                (r"-modifier\s+resources\s+(\S+)", "resources"),
            ]:
                m = re.search(pattern, txt)
                if m:
                    values[key] = m.group(1)
            values["crossplay"] = "true" if "-crossplay" in txt else "false"

    elif game_name == "Terraria":
        cfg = server_dir / "serverconfig.txt"
        if cfg.exists():
            t_map = {
                "motd": "motd",
                "port": "port",
                "maxplayers": "max_players",
                "password": "password",
                "worldname": "world_name",
                "autocreate": "autocreate",
                "seed": "seed",
                "difficulty": "difficulty",
                "npcstream": "npcstream",
            }
            for line in cfg.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" not in line:
                    continue
                k, val = [p.strip() for p in line.split("=", 1)]
                if k in t_map:
                    values[t_map[k]] = val
                elif k == "upnp":
                    values["upnp"] = "true" if val == "1" else "false"
                elif k == "secure":
                    values["secure"] = "true" if val == "1" else "false"

    elif game_name == "Left 4 Dead 2":
        cfg = server_dir / "left4dead2" / "cfg" / "server.cfg"
        if cfg.exists():
            txt = cfg.read_text(encoding="utf-8", errors="replace")
            for pattern, key in [
                (r'hostname\s+"([^"]*)"', "motd"),
                (r'sv_password\s+"([^"]*)"', "password"),
                (r'rcon_password\s+"([^"]*)"', "rcon_password"),
            ]:
                m = re.search(pattern, txt)
                if m:
                    values[key] = m.group(1)
            m = re.search(r"sv_lan\s+(\d+)", txt)
            if m:
                values["sv_lan"] = "true" if m.group(1) == "1" else "false"
            m = re.search(r"sv_allow_lobby_connect_only\s+(\d+)", txt)
            if m:
                values["allow_lobby_only"] = "true" if m.group(1) == "1" else "false"
            m = re.search(r"sv_alltalk\s+(\d+)", txt)
            if m:
                values["alltalk"] = "true" if m.group(1) == "1" else "false"
        bat = server_dir / "start.bat"
        if bat.exists():
            txt = bat.read_text(encoding="utf-8", errors="replace")
            for pattern, key in [
                (r"-port\s+(\d+)", "port"),
                (r"\+maxplayers\s+(\d+)", "max_players"),
                (r"\+map\s+(\S+)", "map_name"),
                (r"\+mp_gamemode\s+(\S+)", "game_mode"),
                (r"-ip\s+(\S+)", "server_ip"),
            ]:
                m = re.search(pattern, txt)
                if m:
                    values[key] = m.group(1)

    elif game_name == "Don't Starve Together":
        cluster_ini = server_dir / "KiraNetCluster" / "cluster.ini"
        if cluster_ini.exists():
            dst_map = {
                "cluster_name": "motd",
                "cluster_description": "cluster_description",
                "max_players": "max_players",
                "cluster_password": "password",
                "offline_cluster": "offline_cluster",
                "game_mode": "game_mode",
                "cluster_intention": "cluster_intention",
                "pvp": "pvp",
                "pause_when_empty": "pause_when_empty",
                "shard_enabled": "shard_enabled",
            }
            for line in cluster_ini.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" not in line:
                    continue
                k, val = [p.strip() for p in line.split("=", 1)]
                if k in dst_map:
                    values[dst_map[k]] = val.lower() if val.lower() in ("true", "false") else val
        server_ini = server_dir / "KiraNetCluster" / "Master" / "server.ini"
        if server_ini.exists():
            m = re.search(r"server_port\s*=\s*(\d+)", server_ini.read_text(encoding="utf-8", errors="replace"))
            if m:
                values["port"] = m.group(1)
        token_file = server_dir / "KiraNetCluster" / "cluster_token.txt"
        if token_file.exists():
            raw_token = token_file.read_text(encoding="utf-8", errors="replace").strip()
            values["klei_token"] = "" if "PEGA_AQUI" in raw_token else raw_token

    return values


def write_game_config(
    game_name: str,
    server_dir: Path,
    raw_values: dict[str, str],
    log_callback: Callable[[str], None] | None = None,
):
    """Persiste todos los parámetros del juego en sus archivos oficiales correspondientes."""
    from games.steam_server import SteamGameServer

    server_dir.mkdir(parents=True, exist_ok=True)
    v = get_default_config(game_name, raw_values)

    motd = v.get("motd") or "Servidor KiraNet"
    port = int(v.get("port") or 25565)
    max_players = int(v.get("max_players") or 10)
    password = v.get("password") or DEFAULT_SERVER_PASSWORD

    if game_name == "Minecraft (PaperMC)":
        props_file = server_dir / "server.properties"
        existing = (
            props_file.read_text(encoding="utf-8", errors="replace").splitlines()
            if props_file.exists()
            else []
        )
        updates = {
            "motd": motd,
            "server-port": str(port),
            "max-players": str(max_players),
            "online-mode": v.get("online_mode", "false"),
            "level-name": v.get("level_name", "world"),
            "level-seed": v.get("level_seed", ""),
            "allow-nether": v.get("allow_nether", "true"),
            "view-distance": v.get("view_distance", "10"),
            "simulation-distance": v.get("simulation_distance", "8"),
            "gamemode": v.get("gamemode", "survival"),
            "difficulty": v.get("difficulty", "normal"),
            "pvp": v.get("pvp", "true"),
            "hardcore": v.get("hardcore", "false"),
            "spawn-animals": v.get("spawn_animals", "true"),
            "spawn-monsters": v.get("spawn_monsters", "true"),
            "white-list": v.get("white_list", "false"),
            "enable-command-block": v.get("enable_command_block", "true"),
            "spawn-protection": v.get("spawn_protection", "0"),
        }
        seen = set()
        out_lines = []
        for line in existing:
            if "=" in line and not line.startswith("#"):
                k = line.split("=", 1)[0].strip()
                if k in updates:
                    out_lines.append(f"{k}={updates[k]}")
                    seen.add(k)
                    continue
            out_lines.append(line)
        for k, val in updates.items():
            if k not in seen:
                out_lines.append(f"{k}={val}")
        props_file.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

    elif game_name == "7 Days to Die":
        telnet_port = int(v.get("telnet_port") or DEFAULT_TELNET_PORT)
        telnet_pass = v.get("telnet_password") or password
        xml_lines = [
            '<?xml version="1.0"?>',
            "<ServerSettings>",
            f'  <property name="ServerName" value={quoteattr(motd)}/>',
            f'  <property name="ServerDescription" value={quoteattr(v.get("server_description", "Servidor alojado con KiraNet"))}/>',
            f'  <property name="ServerPort" value={quoteattr(str(port))}/>',
            f'  <property name="ServerMaxPlayerCount" value={quoteattr(str(max_players))}/>',
            f'  <property name="ServerPassword" value={quoteattr(password)}/>',
            f'  <property name="ServerVisibility" value={quoteattr(v.get("server_visibility", "2"))}/>',
            f'  <property name="ServerAllowCrossplay" value={quoteattr(v.get("allow_crossplay", "true"))}/>',
            f'  <property name="GameWorld" value={quoteattr(v.get("game_world", "Navezgane"))}/>',
            f'  <property name="GameName" value={quoteattr(v.get("game_name", "KiraNetSave"))}/>',
        ]
        if v.get("game_world") == "RWG":
            xml_lines.append(f'  <property name="WorldGenSize" value={quoteattr(v.get("world_gen_size", "6144"))}/>')
            if v.get("world_gen_seed"):
                xml_lines.append(f'  <property name="WorldGenSeed" value={quoteattr(v.get("world_gen_seed"))}/>')
        xml_lines.extend([
            f'  <property name="GameDifficulty" value={quoteattr(v.get("game_difficulty", "2"))}/>',
            f'  <property name="PlayerKillingMode" value={quoteattr(v.get("player_killing_mode", "3"))}/>',
            f'  <property name="MaxSpawnedZombies" value={quoteattr(v.get("max_spawned_zombies", "64"))}/>',
            f'  <property name="EACEnabled" value={quoteattr(v.get("eac_enabled", "false"))}/>',
            f'  <property name="TelnetEnabled" value={quoteattr(v.get("telnet_enabled", "true"))}/>',
            f'  <property name="TelnetPort" value={quoteattr(str(telnet_port))}/>',
            f'  <property name="TelnetPassword" value={quoteattr(telnet_pass)}/>',
            "</ServerSettings>\n",
        ])
        (server_dir / "kiranet_serverconfig.xml").write_text("\n".join(xml_lines), encoding="utf-8")
        (server_dir / "start.bat").write_text(
            "@echo off\n"
            'cd /d "%~dp0"\n'
            '"%~dp07DaysToDieServer.exe" -logfile "%~dp0output_log.txt" -quit -batchmode -nographics -configfile="%~dp0kiranet_serverconfig.xml" -dedicated\n',
            encoding="utf-8",
        )

    elif game_name == "Project Zomboid":
        udp_port = int(v.get("udp_port") or (port + 1))
        admin_pass = _clean_quoted_arg(v.get("admin_password") or password)
        ini_dir = Path.home() / "Zomboid" / "Server"
        ini_dir.mkdir(parents=True, exist_ok=True)
        (ini_dir / "kiranet.ini").write_text(
            f"PublicName={motd}\n"
            f"PublicDescription={v.get('public_desc', 'Servidor alojado con KiraNet')}\n"
            f"DefaultPort={port}\n"
            f"UDPPort={udp_port}\n"
            f"MaxPlayers={max_players}\n"
            f"Password={password}\n"
            f"Open={v.get('open_server', 'true')}\n"
            f"Public={v.get('public_server', 'false')}\n"
            f"PauseEmpty={v.get('pause_empty', 'true')}\n"
            f"SaveWorldEveryMinutes={v.get('save_every_minutes', '15')}\n"
            f"Map={v.get('map_name', 'Muldraugh, KY')}\n"
            f"PVP={v.get('pvp', 'true')}\n"
            f"SafetySystem={v.get('safety_system', 'true')}\n"
            f"GlobalChat={v.get('global_chat', 'true')}\n"
            f"VoiceEnable={v.get('voice_enable', 'true')}\n"
            f"Mods={v.get('mods', '')}\n"
            f"WorkshopItems={v.get('workshop_items', '')}\n",
            encoding="utf-8",
        )
        (server_dir / "start.bat").write_text(
            "@echo off\n"
            'cd /d "%~dp0"\n'
            'if exist "StartServer64.bat" (\n'
            f'    call "%~dp0StartServer64.bat" -servername kiranet -adminpassword "{admin_pass}"\n'
            ') else if exist "ProjectZomboidServer64.exe" (\n'
            f'    "%~dp0ProjectZomboidServer64.exe" -servername kiranet -adminpassword "{admin_pass}"\n'
            ") else (\n"
            "    echo No se encontro StartServer64.bat en %~dp0\n"
            "    exit /b 1\n"
            ")\n",
            encoding="utf-8",
        )

    elif game_name == "Valheim":
        clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
        clean_pass = _clean_quoted_arg(password)
        safe_pass = clean_pass if len(clean_pass) >= 5 else DEFAULT_SERVER_PASSWORD
        world_name = _clean_quoted_arg(v.get("world_name") or "KiraNetWorld") or "KiraNetWorld"
        public_flag = v.get("public_flag", "0")
        extra_flags: list[str] = []
        if v.get("crossplay") == "true":
            extra_flags.append("-crossplay")
        if v.get("savedir"):
            extra_flags.append(f'-savedir "{_clean_quoted_arg(v.get("savedir"))}"')
        preset = v.get("preset", "normal")
        if preset and preset != "normal":
            extra_flags.append(f"-preset {preset}")
        for mod_key in ("combat", "deathpenalty", "resources"):
            mod_val = v.get(mod_key, "default")
            if mod_val and mod_val != "default":
                extra_flags.append(f"-modifier {mod_key} {mod_val}")

        flags_str = (" " + " ".join(extra_flags)) if extra_flags else ""
        (server_dir / "start.bat").write_text(
            "@echo off\n"
            'cd /d "%~dp0"\n'
            "set SteamAppId=892970\n"
            f'"%~dp0valheim_server.exe" -nographics -batchmode -name "{clean_motd}" -port {port} -world "{world_name}" -password "{safe_pass}" -public {public_flag}{flags_str}\n',
            encoding="utf-8",
        )

    elif game_name == "Terraria":
        world_name = v.get("world_name") or "KiraNetWorld"
        world_path = (server_dir / "worlds" / f"{world_name}.wld").resolve()
        world_path.parent.mkdir(parents=True, exist_ok=True)
        upnp = "1" if v.get("upnp") == "true" else "0"
        secure = "1" if v.get("secure") == "true" else "0"
        cfg_lines = [
            f"world={world_path}",
            f"autocreate={v.get('autocreate', '2')}",
            f"worldname={world_name}",
            f"difficulty={v.get('difficulty', '0')}",
            f"maxplayers={max_players}",
            f"port={port}",
            f"password={password}",
            f"motd={motd}",
            f"upnp={upnp}",
            f"secure={secure}",
            f"npcstream={v.get('npcstream', '60')}",
        ]
        if v.get("seed"):
            cfg_lines.append(f"seed={v.get('seed')}")
        cfg_file = server_dir / "serverconfig.txt"
        cfg_file.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
        (server_dir / "start.bat").write_text(
            "@echo off\n"
            f'cd /d "{server_dir}"\n'
            f'"{server_dir / "TerrariaServer.exe"}" -config "{cfg_file}"\n',
            encoding="utf-8",
        )

    elif game_name == "Left 4 Dead 2":
        clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
        clean_pass = _clean_quoted_arg(password)
        rcon_pass = _clean_quoted_arg(v.get("rcon_password") or clean_pass)
        sv_lan = "1" if v.get("sv_lan") == "true" else "0"
        lobby_only = "1" if v.get("allow_lobby_only") == "true" else "0"
        alltalk = "1" if v.get("alltalk") == "true" else "0"
        map_name = v.get("map_name") or "c1m1_hotel"
        game_mode = v.get("game_mode") or "coop"
        server_ip = v.get("server_ip") or "0.0.0.0"

        cfg_dir = server_dir / "left4dead2" / "cfg"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "server.cfg").write_text(
            f'hostname "{clean_motd}"\n'
            f'sv_password "{clean_pass}"\n'
            f'rcon_password "{rcon_pass}"\n'
            f"sv_lan {sv_lan}\n"
            f"sv_allow_lobby_connect_only {lobby_only}\n"
            f"sv_alltalk {alltalk}\n",
            encoding="utf-8",
        )
        ip_flag = f"-ip {server_ip} " if server_ip and server_ip != "0.0.0.0" else ""
        (server_dir / "start.bat").write_text(
            "@echo off\n"
            'cd /d "%~dp0"\n'
            f'"%~dp0srcds.exe" -console -condebug -usercon -game left4dead2 {ip_flag}-port {port} +maxplayers {max_players} +mp_gamemode {game_mode} +map {map_name} +exec server.cfg\n',
            encoding="utf-8",
        )

    elif game_name == "Don't Starve Together":
        cluster_dir = server_dir / "KiraNetCluster" / "Master"
        cluster_dir.mkdir(parents=True, exist_ok=True)
        (server_dir / "KiraNetCluster" / "cluster.ini").write_text(
            "[GAMEPLAY]\n"
            f"game_mode = {v.get('game_mode', 'survival')}\n"
            f"max_players = {max_players}\n"
            f"pvp = {v.get('pvp', 'false')}\n"
            f"pause_when_empty = {v.get('pause_when_empty', 'true')}\n\n"
            "[NETWORK]\n"
            f"cluster_name = {motd}\n"
            f"cluster_description = {v.get('cluster_description', 'Servidor KiraNet')}\n"
            f"cluster_password = {password}\n"
            f"cluster_intention = {v.get('cluster_intention', 'cooperative')}\n"
            f"offline_cluster = {v.get('offline_cluster', 'false')}\n\n"
            "[SHARD]\n"
            f"shard_enabled = {v.get('shard_enabled', 'false')}\n",
            encoding="utf-8",
        )
        (cluster_dir / "server.ini").write_text(
            f"[NETWORK]\nserver_port = {port}\n[SHARD]\nis_master = true\n",
            encoding="utf-8",
        )
        token_path = server_dir / "KiraNetCluster" / "cluster_token.txt"
        klei_token = v.get("klei_token", "").strip()
        if klei_token and "PEGA_AQUI" not in klei_token:
            token_path.write_text(klei_token, encoding="utf-8")
        elif not token_path.exists():
            token_path.write_text("PEGA_AQUI_TU_CLUSTER_TOKEN_DE_KLEI", encoding="utf-8")

        (server_dir / "start.bat").write_text(SteamGameServer._dst_start_bat_text(), encoding="utf-8")

    if log_callback:
        log_callback(f"[CONFIG] Parámetros completos guardados para {game_name}.")