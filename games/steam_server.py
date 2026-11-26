import os
import re
import shlex
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable
from xml.sax.saxutils import quoteattr

from utils.source_rcon import RconConnectionError, RconError, rcon_exec
from utils.telnet_client import telnet_exec
from utils.window_hider import hide_process_windows

DEFAULT_SERVER_PASSWORD = "KiraNet123!"


def _clean_quoted_arg(val: str) -> str:
    """Reemplaza comillas dobles para no romper valores entre comillas en .cfg o .bat."""
    return str(val).replace('"', "'").strip()


GAME_FOLDER_SLUGS = {
    "Project Zomboid": "project_zomboid",
    "Minecraft (PaperMC)": "minecraft",
    "Valheim": "valheim",
    "Terraria": "terraria",
    "7 Days to Die": "7_days_to_die",
    "Left 4 Dead 2": "left_4_dead_2",
    "Don't Starve Together": "dont_starve_together",
    "Squad": "squad",
    "Arma III": "arma_3",
    "ARK": "ark",
    "DayZ": "dayz",
    "Rust": "rust",
    "Conan": "conan",
    "The Forest": "the_forest",
    "Sons of the Forest": "sons_of_the_forest",
}

STEAM_GAMES = {
    "Project Zomboid": {
        "app_id": "380870",
        "exe_candidates": ["StartServer64.bat", "ProjectZomboidServer64.exe"],
    },
    "Valheim": {
        "app_id": "896660",
        "exe_candidates": ["valheim_server.exe"],
    },
    "Terraria": {
        "app_id": "105600",
        "exe_candidates": [
            "TerrariaServer.exe",
            "Windows/TerrariaServer.exe",
            "DedicatedServer/TerrariaServer.exe",
        ],
    },
    "7 Days to Die": {
        "app_id": "294420",
        "exe_candidates": ["7DaysToDieServer.exe"],
        # Este servidor escribe su log en un archivo (-logfile) y no en la salida estándar.
        "log_file": "output_log.txt",
    },
    "Left 4 Dead 2": {
        "app_id": "222860",
        "exe_candidates": ["srcds.exe"],
        # srcds dibuja su propia ventana: su salida se lee de console.log (-condebug).
        "log_file": "left4dead2/console.log",
    },
    "Don't Starve Together": {
        "app_id": "343050",
        "exe_candidates": [
            "bin64/dontstarve_dedicated_server_nullrenderer_x64.exe",
            "bin/dontstarve_dedicated_server_nullrenderer.exe",
        ],
    },
    "Squad": {
        "app_id": "403700",
        "exe_candidates": [
            "SquadGameServer.exe",
            "Binaries/Win64/SquadGameServer.exe",
        ],
    },
    "Arma III": {
        "app_id": "233780",
        "exe_candidates": [
            "arma3server_x64.exe",
            "arma3server.exe",
        ],
    },
    "ARK": {
        "app_id": "376030",
        "exe_candidates": [
            "ShooterGame/Binaries/Win64/ShooterGameServer.exe",
            "ShooterGameServer.exe",
        ],
    },
    "DayZ": {
        "app_id": "223350",
        "exe_candidates": [
            "DayZServer_x64.exe",
            "DayZServer.exe",
        ],
    },
    "Rust": {
        "app_id": "258550",
        "exe_candidates": ["RustDedicated.exe"],
    },
    "Conan": {
        "app_id": "443030",
        "exe_candidates": [
            "ConanSandboxServer.exe",
            "ConanSandbox/Binaries/Win64/ConanSandboxServer-Win64-Test.exe",
        ],
    },
    "The Forest": {
        "app_id": "556450",
        "exe_candidates": ["DedicatedServer/TheForestDedicatedServer.exe", "TheForestDedicatedServer.exe"],
    },
    "Sons of the Forest": {
        "app_id": "2465200",
        "exe_candidates": ["SonsOfTheForestDS.exe"],
    },
}


def get_game_folder_name(game_name: str) -> str:
    """Devuelve el nombre de carpeta limpio y específico para cada juego (nunca 'otros')."""
    if game_name in GAME_FOLDER_SLUGS:
        return GAME_FOLDER_SLUGS[game_name]
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", str(game_name).strip().lower()).strip("_")
    return slug or "servidor_juego"


def build_server_path(base_servers_dir: str | Path, game_name: str, server_name: str) -> Path:
    """Construye la ruta: <base>/<carpeta_del_juego>/<nombre_del_servidor>."""
    game_folder = get_game_folder_name(game_name)
    safe_server = re.sub(r'[\\/:*?"<>|]+', "_", str(server_name).strip()) or "Servidor_KiraNet"
    return (Path(base_servers_dir) / game_folder / safe_server).resolve()


class SteamGameServer:
    """Gestor de descarga, configuración y ejecución de servidores dedicados vía SteamCMD y paquetes oficiales."""

    STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip"

    def __init__(
        self,
        server_dir: str,
        game_name: str,
        log_callback: Callable[[str], None] = print,
    ):
        self.server_dir = Path(server_dir).resolve()
        self.game_name = game_name
        self.log = log_callback
        project_root = Path(__file__).resolve().parent.parent
        self.steamcmd_dir = (project_root / "tools" / "steamcmd").resolve()
        self.steamcmd_exe = self.steamcmd_dir / "steamcmd.exe"
        self.process: subprocess.Popen | None = None
        self.default_password: str = DEFAULT_SERVER_PASSWORD

    def get_available_versions(self) -> list[str]:
        if self.game_name == "Terraria":
            return ["public (Oficial terraria.org)"]
        return ["public (Última Estable)", "beta"]

    def _find_game_executable(self) -> Path | None:
        game_info = STEAM_GAMES.get(self.game_name, {})
        for rel_exe in game_info.get("exe_candidates", []):
            candidate = (self.server_dir / rel_exe).resolve()
            if candidate.exists():
                return candidate

        for rel_exe in game_info.get("exe_candidates", []):
            exe_name = Path(rel_exe).name
            if not exe_name:
                continue
            for match in self.server_dir.rglob(exe_name):
                if match.is_file():
                    return match.resolve()

        return None

    def _resolve_password(self, config: dict | None = None) -> str:
        raw = ""
        if isinstance(config, dict) and "password" in config:
            raw = str(config.get("password") or "").strip()
        if not raw:
            ini_file = Path.home() / "Zomboid" / "Server" / "kiranet.ini"
            if self.game_name == "Project Zomboid" and ini_file.exists():
                for line in ini_file.read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.startswith("Password="):
                        val = line.split("=", 1)[1].strip()
                        if val:
                            raw = val
                        break
        if not raw:
            raw = self.default_password or DEFAULT_SERVER_PASSWORD
        self.default_password = raw
        return raw

    def _ensure_steamcmd(self):
        if self.steamcmd_exe.exists():
            return

        self.steamcmd_dir.mkdir(parents=True, exist_ok=True)
        zip_path = self.steamcmd_dir / "steamcmd.zip"
        self.log("[STEAMCMD] Descargando SteamCMD oficial de Valve...")
        urllib.request.urlretrieve(self.STEAMCMD_URL, zip_path)

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(self.steamcmd_dir)
        zip_path.unlink(missing_ok=True)
        self.log("[STEAMCMD] SteamCMD listo.")

    def _find_terraria_zip_urls(self) -> list[str]:
        """Busca enlaces de descarga del servidor dedicado de Terraria desde terraria.org."""
        urls: list[str] = []
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }

        for page_url in ("https://terraria.org/", "https://terraria.org/server"):
            try:
                req = urllib.request.Request(page_url, headers=headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    html = resp.read().decode("utf-8", errors="replace")

                found = re.findall(
                    r'https?://terraria\.org/[^\s"\'<>]*terraria-server[^\s"\'<>]*\.zip|/[^\s"\'<>]*terraria-server[^\s"\'<>]*\.zip',
                    html,
                    flags=re.IGNORECASE,
                )
                for match in found:
                    full_url = match if match.startswith("http") else f"https://terraria.org{match}"
                    if full_url not in urls:
                        urls.append(full_url)
            except Exception:
                continue

        # Candidatos conocidos del endpoint oficial de descarga de PC Dedicated Server
        for build_code in ("1458", "1457", "1456", "1455", "1450", "1449"):
            candidate = f"https://terraria.org/api/download/pc-dedicated-server/terraria-server-{build_code}.zip"
            if candidate not in urls:
                urls.append(candidate)

        return urls

    def _download_terraria_official(self):
        """Descarga y extrae el servidor dedicado oficial de Windows desde terraria.org."""
        self.server_dir.mkdir(parents=True, exist_ok=True)

        if self._find_game_executable() is not None:
            self.log("[TERRARIA] TerrariaServer.exe ya existe en la carpeta del servidor.")
            return

        self.log("[TERRARIA] Buscando paquete oficial PC Dedicated Server en terraria.org...")
        candidate_urls = self._find_terraria_zip_urls()

        zip_path = self.server_dir / "terraria-server.zip"
        extract_dir = self.server_dir / "_tmp_terraria_extract"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }

        downloaded_url = None
        for url in candidate_urls:
            try:
                self.log(f"[TERRARIA] Probando descarga: {url}...")
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=60) as resp:
                    content_type = (resp.headers.get("Content-Type") or "").lower()
                    if "text/html" in content_type:
                        continue
                    with open(zip_path, "wb") as out_f:
                        shutil.copyfileobj(resp, out_f)

                if zip_path.exists() and zip_path.stat().st_size > 100_000 and zipfile.is_zipfile(zip_path):
                    downloaded_url = url
                    break
                zip_path.unlink(missing_ok=True)
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
                zip_path.unlink(missing_ok=True)
                continue

        if not downloaded_url or not zip_path.exists():
            raise RuntimeError(
                "No se pudo descargar el paquete oficial de Terraria automáticamente desde terraria.org. "
                "Descarga el ZIP 'PC Dedicated Server' desde https://terraria.org y copia TerrariaServer.exe "
                f"a {self.server_dir}."
            )

        self.log(f"[TERRARIA] Paquete descargado desde {downloaded_url}. Extrayendo archivos...")
        if extract_dir.exists():
            shutil.rmtree(extract_dir, ignore_errors=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        win_exe = next(extract_dir.rglob("TerrariaServer.exe"), None)
        if not win_exe:
            zip_path.unlink(missing_ok=True)
            shutil.rmtree(extract_dir, ignore_errors=True)
            raise RuntimeError("El archivo ZIP descargado no contiene TerrariaServer.exe.")

        for item in win_exe.parent.iterdir():
            dest = self.server_dir / item.name
            if item.is_dir():
                if dest.exists():
                    shutil.rmtree(dest, ignore_errors=True)
                shutil.copytree(item, dest)
            else:
                shutil.copy2(item, dest)

        zip_path.unlink(missing_ok=True)
        shutil.rmtree(extract_dir, ignore_errors=True)
        self.log(f"[TERRARIA LISTO] Servidor dedicado instalado en {self.server_dir}")

    def download_server(self, version: str = "public (Última Estable)"):
        game_info = STEAM_GAMES.get(self.game_name)
        if not game_info:
            raise ValueError(f"Juego no soportado en SteamCMD: {self.game_name}")

        if self.game_name == "Terraria":
            self._download_terraria_official()
            return

        self._ensure_steamcmd()
        self.server_dir.mkdir(parents=True, exist_ok=True)

        app_id = game_info["app_id"]
        base_cmd = [
            str(self.steamcmd_exe),
            "+force_install_dir",
            str(self.server_dir),
            "+login",
            "anonymous",
            "+app_update",
            app_id,
        ]
        if "beta" in version.lower():
            base_cmd.extend(["-beta", "beta"])
        base_cmd.extend(["validate", "+quit"])

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            self.log(
                f"[STEAMCMD] Descargando/actualizando {self.game_name} (AppID {app_id}) "
                f"[Intento {attempt}/{max_attempts}]..."
            )
            process = subprocess.Popen(
                base_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )

            saw_retryable_issue = False
            if process.stdout:
                for line in process.stdout:
                    clean = line.strip()
                    if clean:
                        self.log(f"  {clean}")
                        lower = clean.lower()
                        if (
                            "missing configuration" in lower
                            or "downloading update" in lower
                            or "bajando actualización" in lower
                            or "actualización completa, iniciando steamcmd" in lower
                            or "timed out" in lower
                            or "bailing" in lower
                        ):
                            saw_retryable_issue = True

            exit_code = process.wait()
            if exit_code not in (0, 7):
                raise RuntimeError(f"SteamCMD finalizó con código de error {exit_code}.")

            found_exe = self._find_game_executable()
            if found_exe is not None:
                self.log(f"[STEAMCMD] Ejecutable detectado en: {found_exe}")
                break

            if attempt < max_attempts and saw_retryable_issue:
                self.log(
                    "[STEAMCMD] SteamCMD se actualizó, faltaba configuración o agotó el tiempo de espera; "
                    "reintentando descarga del servidor..."
                )
                continue

            existing_items = [p.name for p in self.server_dir.iterdir()] if self.server_dir.exists() else []
            raise RuntimeError(
                f"SteamCMD terminó sin descargar los archivos esperados de {self.game_name} "
                f"en {self.server_dir} (contenido actual: {existing_items}). "
                f"Revisa tu conexión o si el AppID {app_id} requiere cuenta con el juego en Steam."
            )

        self.log(f"[STEAMCMD] Archivos de {self.game_name} verificados en {self.server_dir}")

    def apply_config(self, config: dict):
        self.server_dir.mkdir(parents=True, exist_ok=True)

        motd = config.get("motd", "Servidor KiraNet")
        port = int(config.get("port", 2456))
        max_players = int(config.get("max_players", 10))
        password = self._resolve_password(config)
        server_ip = config.get("server_ip", "0.0.0.0")
        start_bat = self.server_dir / "start.bat"

        if not str(config.get("password") or "").strip():
            self.log(f"[CONFIG] Sin contraseña indicada; se asignó por defecto: '{password}'")

        if self.game_name == "Project Zomboid":
            clean_pass = _clean_quoted_arg(password)
            ini_dir = Path.home() / "Zomboid" / "Server"
            ini_dir.mkdir(parents=True, exist_ok=True)
            ini_file = ini_dir / "kiranet.ini"
            ini_file.write_text(
                f"PublicName={motd}\n"
                f"PublicDescription=Servidor alojado con KiraNet\n"
                f"DefaultPort={port}\n"
                f"UDPPort={port + 1}\n"
                f"MaxPlayers={max_players}\n"
                f"Password={password}\n"
                f"PauseEmpty=true\n"
                f"Open=true\n",
                encoding="utf-8",
            )
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                'if exist "StartServer64.bat" (\n'
                f'    call "%~dp0StartServer64.bat" -servername kiranet -adminpassword "{clean_pass}"\n'
                ') else if exist "ProjectZomboidServer64.exe" (\n'
                f'    "%~dp0ProjectZomboidServer64.exe" -servername kiranet -adminpassword "{clean_pass}"\n'
                ") else (\n"
                "    echo No se encontro StartServer64.bat en %~dp0\n"
                "    exit /b 1\n"
                ")\n",
                encoding="utf-8",
            )

        elif self.game_name == "Valheim":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            safe_pass = clean_pass if len(clean_pass) >= 5 else DEFAULT_SERVER_PASSWORD
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                "set SteamAppId=892970\n"
                f'"%~dp0valheim_server.exe" -nographics -batchmode -name "{clean_motd}" -port {port} -world "KiraNetWorld" -password "{safe_pass}" -public 0\n',
                encoding="utf-8",
            )

        elif self.game_name == "Terraria":
            world_path = (self.server_dir / "worlds" / "KiraNetWorld.wld").resolve()
            world_path.parent.mkdir(parents=True, exist_ok=True)
            cfg_file = self.server_dir / "serverconfig.txt"
            cfg_file.write_text(
                f"world={world_path}\n"
                f"autocreate=2\n"
                f"worldname={motd}\n"
                f"difficulty=0\n"
                f"maxplayers={max_players}\n"
                f"port={port}\n"
                f"password={password}\n"
                f"motd={motd}\n"
                f"upnp=0\n",
                encoding="utf-8",
            )
            found_terraria = self._find_game_executable()
            exe_target = str(found_terraria) if found_terraria else "%~dp0TerrariaServer.exe"
            start_bat.write_text(
                "@echo off\n"
                f'cd /d "{found_terraria.parent if found_terraria else self.server_dir}"\n'
                f'"{exe_target}" -config "{cfg_file}"\n',
                encoding="utf-8",
            )

        elif self.game_name == "7 Days to Die":
            cfg_file = self.server_dir / "kiranet_serverconfig.xml"
            cfg_file.write_text(
                '<?xml version="1.0"?>\n<ServerSettings>\n'
                f'  <property name="ServerName" value={quoteattr(motd)}/>\n'
                f'  <property name="ServerDescription" value={quoteattr("Servidor alojado con KiraNet")}/>\n'
                f'  <property name="ServerPort" value={quoteattr(str(port))}/>\n'
                f'  <property name="ServerMaxPlayerCount" value={quoteattr(str(max_players))}/>\n'
                f'  <property name="ServerPassword" value={quoteattr(password)}/>\n'
                '  <property name="GameWorld" value="Navezgane"/>\n'
                '  <property name="GameName" value="KiraNetSave"/>\n'
                '  <property name="TelnetEnabled" value="true"/>\n'
                f'  <property name="TelnetPort" value={quoteattr(str(self.TELNET_PORT))}/>\n'
                f'  <property name="TelnetPassword" value={quoteattr(password)}/>\n'
                "</ServerSettings>\n",
                encoding="utf-8",
            )
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                '"%~dp07DaysToDieServer.exe" -logfile "%~dp0output_log.txt" -quit -batchmode -nographics -configfile="%~dp0kiranet_serverconfig.xml" -dedicated\n',
                encoding="utf-8",
            )

        elif self.game_name == "Left 4 Dead 2":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            cfg_dir = self.server_dir / "left4dead2" / "cfg"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "server.cfg").write_text(
                f'hostname "{clean_motd}"\n'
                f'sv_password "{clean_pass}"\n'
                f'rcon_password "{clean_pass}"\n'
                f"sv_lan 0\n"
                f"sv_allow_lobby_connect_only 0\n",
                encoding="utf-8",
            )
            ip_flag = f"-ip {server_ip} " if server_ip and server_ip != "0.0.0.0" else ""
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0srcds.exe" -console -condebug -usercon -game left4dead2 {ip_flag}-port {port} +maxplayers {max_players} +map c1m1_hotel +exec server.cfg\n',
                encoding="utf-8",
            )

        elif self.game_name == "Don't Starve Together":
            cluster_dir = self.server_dir / "KiraNetCluster" / "Master"
            cluster_dir.mkdir(parents=True, exist_ok=True)
            (self.server_dir / "KiraNetCluster" / "cluster.ini").write_text(
                "[GAMEPLAY]\n"
                "game_mode = survival\n"
                f"max_players = {max_players}\n"
                "pvp = false\n"
                "pause_when_empty = true\n\n"
                "[NETWORK]\n"
                f"cluster_name = {motd}\n"
                "cluster_description = Servidor KiraNet\n"
                f"cluster_password = {password}\n"
                "cluster_intention = cooperative\n\n"
                "[SHARD]\n"
                "shard_enabled = false\n",
                encoding="utf-8",
            )
            (cluster_dir / "server.ini").write_text(
                f"[NETWORK]\nserver_port = {port}\n[SHARD]\nis_master = true\n",
                encoding="utf-8",
            )
            token_path = self.server_dir / "KiraNetCluster" / "cluster_token.txt"
            if not token_path.exists():
                token_path.write_text("PEGA_AQUI_TU_CLUSTER_TOKEN_DE_KLEI", encoding="utf-8")

            start_bat.write_text(self._dst_start_bat_text(), encoding="utf-8")

        elif self.game_name == "Squad":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            cfg_dir = self.server_dir / "SquadGame" / "ServerConfig"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "Server.cfg").write_text(
                f"ServerName={clean_motd}\n"
                f"MaxPlayers={max_players}\n"
                f"ServerPassword={clean_pass}\n"
                "ShouldAdvertise=true\n",
                encoding="utf-8",
            )
            exe_rel = "SquadGameServer.exe" if (self.server_dir / "SquadGameServer.exe").exists() else "Binaries\\Win64\\SquadGameServer.exe"
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0{exe_rel}" Port={port} QueryPort={port + 1} FIXEDMAXPLAYERS={max_players} -log\n',
                encoding="utf-8",
            )

        elif self.game_name == "Arma III":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            cfg_file = self.server_dir / "kiranet_server.cfg"
            cfg_file.write_text(
                f'hostname = "{clean_motd}";\n'
                f'password = "{clean_pass}";\n'
                f'passwordAdmin = "{clean_pass}";\n'
                f"maxPlayers = {max_players};\n"
                "persistent = 1;\n"
                "class Missions {};\n",
                encoding="utf-8",
            )
            exe_name = "arma3server_x64.exe" if (self.server_dir / "arma3server_x64.exe").exists() else "arma3server.exe"
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0{exe_name}" -port={port} -config="kiranet_server.cfg" -world=empty\n',
                encoding="utf-8",
            )

        elif self.game_name == "ARK":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            exe_rel = (
                "ShooterGame\\Binaries\\Win64\\ShooterGameServer.exe"
                if (self.server_dir / "ShooterGame" / "Binaries" / "Win64" / "ShooterGameServer.exe").exists()
                else "ShooterGameServer.exe"
            )
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0{exe_rel}" TheIsland?listen?SessionName="{clean_motd}"?ServerPassword={clean_pass}?ServerAdminPassword={clean_pass}?MaxPlayers={max_players}?Port={port}?QueryPort={port + 1} -server -log\n',
                encoding="utf-8",
            )

        elif self.game_name == "DayZ":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            cfg_file = self.server_dir / "kiranet_dayz.cfg"
            cfg_file.write_text(
                f'hostname = "{clean_motd}";\n'
                f'password = "{clean_pass}";\n'
                f'passwordAdmin = "{clean_pass}";\n'
                f"maxPlayers = {max_players};\n"
                "verifySignatures = 2;\n"
                "forceSameBuild = 1;\n"
                "disableVoN = 0;\n"
                "vonCodecQuality = 10;\n"
                "class Missions {\n"
                "  class DayZ {\n"
                '    template = "dayzOffline.chernarusplus";\n'
                "  };\n"
                "};\n",
                encoding="utf-8",
            )
            exe_name = "DayZServer_x64.exe" if (self.server_dir / "DayZServer_x64.exe").exists() else "DayZServer.exe"
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0{exe_name}" -port={port} -config="kiranet_dayz.cfg" -profiles=KiraNetProfile -dologs -adminlog -netlog\n',
                encoding="utf-8",
            )

        elif self.game_name == "Rust":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0RustDedicated.exe" -batchmode -nographics +server.port {port} +server.maxplayers {max_players} +server.hostname "{clean_motd}" +server.worldsize 3000 +server.seed 12345 +rcon.port {port + 15} +rcon.password "{clean_pass}" +rcon.web 1\n',
                encoding="utf-8",
            )

        elif self.game_name == "Conan":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            exe_rel = (
                "ConanSandbox\\Binaries\\Win64\\ConanSandboxServer-Win64-Test.exe"
                if (self.server_dir / "ConanSandbox" / "Binaries" / "Win64" / "ConanSandboxServer-Win64-Test.exe").exists()
                else "ConanSandboxServer.exe"
            )
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0{exe_rel}" ConanSandbox?ServerName="{clean_motd}"?AdminPassword={clean_pass}?MaxPlayers={max_players} -Port={port} -QueryPort={port + 1} -log\n',
                encoding="utf-8",
            )

        elif self.game_name == "The Forest":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            clean_pass = _clean_quoted_arg(password)
            exe_rel = (
                "DedicatedServer\\TheForestDedicatedServer.exe"
                if (self.server_dir / "DedicatedServer" / "TheForestDedicatedServer.exe").exists()
                else "TheForestDedicatedServer.exe"
            )
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0{exe_rel}" -batchmode -nographics -serverip {server_ip if server_ip and server_ip != "0.0.0.0" else "0.0.0.0"} -serversteamport {port + 1} -servergameport {port} -serverqueryport {port + 2} -servername "{clean_motd}" -serverplayers {max_players} -serverpassword "{clean_pass}" -serversteamaccount "" -savefolderpath "%~dp0Saves"\n',
                encoding="utf-8",
            )

        elif self.game_name == "Sons of the Forest":
            clean_motd = _clean_quoted_arg(motd) or "Servidor KiraNet"
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0SonsOfTheForestDS.exe" -batchmode -nographics\n',
                encoding="utf-8",
            )

        self.log(f"[CONFIG] Configuración y start.bat generados para {self.game_name}.")

    # Token de Klei: es obligatorio para servidores dedicados y no se puede generar sin su cuenta.
    DST_TOKEN_URL = "https://accounts.klei.com/account/game/servers?game=DontStarveTogether"

    @staticmethod
    def _dst_start_bat_text() -> str:
        # %~dp0 termina en "\", y dentro de comillas ("...\") Windows lo toma como comilla
        # escapada y se come el resto de los argumentos. Por eso se quita la barra final.
        return (
            "@echo off\n"
            'set "ROOT=%~dp0"\n'
            'if "%ROOT:~-1%"=="\\" set "ROOT=%ROOT:~0,-1%"\n'
            'cd /d "%ROOT%\\bin64"\n'
            '"%ROOT%\\bin64\\dontstarve_dedicated_server_nullrenderer_x64.exe" '
            '-persistent_storage_root "%ROOT%" -conf_dir . -cluster KiraNetCluster -shard Master\n'
        )

    def _ensure_dst_token(self):
        """Falla con instrucciones claras si el servidor no tiene un token de Klei válido."""
        token_path = self.server_dir / "KiraNetCluster" / "cluster_token.txt"
        token = ""
        if token_path.exists():
            token = token_path.read_text(encoding="utf-8", errors="replace").strip()
        if not token or "PEGA_AQUI" in token or len(token) < 20:
            raise RuntimeError(
                "Don't Starve Together necesita un token de servidor de Klei.\n\n"
                f"1. Entra a {self.DST_TOKEN_URL} con tu cuenta de Klei (debes tener el juego).\n"
                "2. Crea un servidor y copia el token que te dan.\n"
                f"3. Pégalo, solo el texto, en este archivo y guarda:\n{token_path}\n\n"
                "Después vuelve a iniciar el servidor."
            )

    def get_launch_command(self) -> list[str]:
        start_bat = self.server_dir / "start.bat"
        if start_bat.exists():
            return ["cmd.exe", "/c", str(start_bat)]

        found_exe = self._find_game_executable()
        if found_exe is not None:
            return [str(found_exe)]

        raise FileNotFoundError(
            f"No se encontró el ejecutable del servidor para {self.game_name} en {self.server_dir}"
        )

    def _feed_pz_admin_password(self, proc: subprocess.Popen, admin_pass: str):
        """Envía la contraseña de admin por stdin si Project Zomboid la solicita en primer arranque."""
        if not proc.stdin:
            return
        try:
            deadline = time.monotonic() + 45.0
            sent = False
            while proc.poll() is None and time.monotonic() < deadline:
                time.sleep(1.0)
                if not sent and time.monotonic() > (deadline - 37.0):
                    proc.stdin.write(f"{admin_pass}\n{admin_pass}\n")
                    proc.stdin.flush()
                    sent = True
                    self.log("[PZ] Contraseña de administrador enviada automáticamente por consola.")
                    break
        except Exception:
            pass

    # Juegos cuya consola acepta comandos por stdin (el resto se lanza sin entrada).
    STDIN_GAMES = {"Project Zomboid", "Terraria", "Don't Starve Together"}
    # Juegos que abren su propia ventana y hay que ocultarla.
    HIDE_WINDOW_GAMES = {
        "7 Days to Die",
        "Left 4 Dead 2",
        "Squad",
        "Arma III",
        "ARK",
        "DayZ",
        "Rust",
        "Conan",
        "The Forest",
        "Sons of the Forest",
    }

    TELNET_PORT = 8081

    def _normalize_7days_config(self):
        """Activa el telnet y limpia propiedades obsoletas en configuraciones de 7 Days to Die."""
        cfg = self.server_dir / "kiranet_serverconfig.xml"
        if not cfg.exists():
            return
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
            cleaned = re.sub(
                r'[ \t]*<property\s+name="ControlPanelEnabled"[^/]*/>\r?\n?',
                "",
                text,
            )
            if "TelnetPassword" in cleaned:
                if cleaned != text:
                    cfg.write_text(cleaned, encoding="utf-8")
                    self.log("[CONFIG] Propiedad obsoleta ControlPanelEnabled eliminada.")
                return
            match = re.search(r'name="ServerPassword"\s+value="([^"]*)"', cleaned)
            password = (match.group(1) if match else "") or DEFAULT_SERVER_PASSWORD
            extra = (
                '  <property name="TelnetEnabled" value="true"/>\n'
                f'  <property name="TelnetPort" value={quoteattr(str(self.TELNET_PORT))}/>\n'
                f'  <property name="TelnetPassword" value={quoteattr(password)}/>\n'
            )
            cfg.write_text(cleaned.replace("</ServerSettings>", extra + "</ServerSettings>"), encoding="utf-8")
            self.log("[CONFIG] Telnet activado en la configuración de 7 Days to Die.")
        except OSError as e:
            self.log(f"[AVISO] No se pudo actualizar la configuración: {e}")

    def _normalize_launch_script(self):
        """Actualiza archivos de servidores ya creados con una versión anterior de KiraNet."""
        if self.game_name == "7 Days to Die":
            self._normalize_7days_config()
            return
        start_bat = self.server_dir / "start.bat"
        if self.game_name == "Don't Starve Together":
            try:
                if start_bat.exists() and '-persistent_storage_root "%~dp0"' in start_bat.read_text(
                    encoding="utf-8", errors="replace"
                ):
                    start_bat.write_text(self._dst_start_bat_text(), encoding="utf-8")
                    self.log("[CONFIG] start.bat de Don't Starve Together corregido (ruta con comillas).")
            except OSError as e:
                self.log(f"[AVISO] No se pudo actualizar start.bat: {e}")
            return
        if self.game_name != "Left 4 Dead 2" or not start_bat.exists():
            return
        try:
            text = start_bat.read_text(encoding="utf-8", errors="replace")
            new = text.replace("-textmode", "-console")
            for flag in ("-condebug", "-usercon"):
                if flag not in new:
                    new = new.replace("-console", f"-console {flag}", 1)
            if new != text:
                start_bat.write_text(new, encoding="utf-8")
                self.log("[CONFIG] start.bat actualizado (-console -condebug -usercon).")

            # RCON necesita contraseña: si el server.cfg no la tiene, se reutiliza sv_password.
            cfg = self.server_dir / "left4dead2" / "cfg" / "server.cfg"
            if cfg.exists():
                cfg_text = cfg.read_text(encoding="utf-8", errors="replace")
                if "rcon_password" not in cfg_text:
                    match = re.search(r'sv_password\s+"([^"]*)"', cfg_text)
                    rcon_pass = _clean_quoted_arg((match.group(1) if match else "") or DEFAULT_SERVER_PASSWORD)
                    if cfg_text and not cfg_text.endswith("\n"):
                        cfg_text += "\n"
                    cfg.write_text(cfg_text + f'rcon_password "{rcon_pass}"\n', encoding="utf-8")
                    self.log("[CONFIG] rcon_password añadido a server.cfg.")
        except OSError as e:
            self.log(f"[AVISO] No se pudo actualizar la configuración: {e}")

    def get_command_sender(self):
        """Función para enviar comandos si el juego no usa stdin (RCON); None si no aplica."""
        if self.game_name == "Left 4 Dead 2":
            return self._l4d2_rcon
        if self.game_name == "7 Days to Die":
            return self._7days_telnet
        return None

    def _7days_telnet(self, command: str) -> str:
        password = DEFAULT_SERVER_PASSWORD
        port = self.TELNET_PORT
        cfg = self.server_dir / "kiranet_serverconfig.xml"
        if cfg.exists():
            text = cfg.read_text(encoding="utf-8", errors="replace")
            m = re.search(r'name="TelnetPassword"\s+value="([^"]*)"', text)
            if m:
                password = m.group(1)
            m = re.search(r'name="TelnetPort"\s+value="(\d+)"', text)
            if m:
                port = int(m.group(1))

        tried: list[str] = []
        for host in self._rcon_candidate_hosts(None):
            try:
                return telnet_exec(host, port, password, command)
            except RconConnectionError as e:
                tried.append(str(e))
        raise RconError(
            "No se pudo conectar al telnet de 7 Days to Die. Direcciones probadas: "
            + "; ".join(tried)
            + ". El servidor tarda en abrirlo mientras carga el mundo."
        )

    def _l4d2_rcon(self, command: str) -> str:
        bat_text = ""
        bat = self.server_dir / "start.bat"
        if bat.exists():
            bat_text = bat.read_text(encoding="utf-8", errors="replace")
        port_match = re.search(r"-port\s+(\d+)", bat_text)
        ip_match = re.search(r"-ip\s+(\S+)", bat_text)
        port = int(port_match.group(1)) if port_match else 27015

        password = DEFAULT_SERVER_PASSWORD
        cfg = self.server_dir / "left4dead2" / "cfg" / "server.cfg"
        if cfg.exists():
            m = re.search(r'rcon_password\s+"([^"]*)"', cfg.read_text(encoding="utf-8", errors="replace"))
            if m:
                password = m.group(1)

        # srcds abre RCON solo en una interfaz concreta (a veces no es 127.0.0.1),
        # así que se prueban varias direcciones hasta que una acepte la conexión.
        hosts = self._rcon_candidate_hosts(ip_match.group(1) if ip_match else None)
        tried: list[str] = []
        for host in hosts:
            try:
                return rcon_exec(host, port, password, command)
            except RconConnectionError as e:
                tried.append(str(e))
        raise RconError(
            "No se pudo conectar a RCON. Direcciones probadas: "
            + "; ".join(tried)
            + ". ¿El servidor terminó de iniciar?"
        )

    @staticmethod
    def _rcon_candidate_hosts(explicit_ip: str | None) -> list[str]:
        hosts: list[str] = []
        if explicit_ip:
            hosts.append(explicit_ip)
        hosts.append("127.0.0.1")
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            hosts.append(s.getsockname()[0])
            s.close()
        except OSError:
            pass
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                hosts.append(info[4][0])
        except OSError:
            pass
        return list(dict.fromkeys(hosts))

    def get_log_file_path(self) -> Path | None:
        """Archivo de log que debe leerse en vivo si el juego no escribe en la salida estándar."""
        rel = STEAM_GAMES.get(self.game_name, {}).get("log_file")
        return (self.server_dir / rel) if rel else None

    def start_server(self, config: dict | None = None, **kwargs) -> subprocess.Popen:
        """Inicia el servidor dedicado usando start.bat o el ejecutable detectado."""
        self._normalize_launch_script()
        if self.game_name == "Don't Starve Together":
            self._ensure_dst_token()
        cmd = self.get_launch_command()
        if isinstance(cmd, str):
            cmd = shlex.split(cmd, posix=False)

        creation_flags = 0
        startupinfo = None
        if os.name == "nt":
            creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            # Fuerza a que cualquier ventana que el servidor intente abrir arranque oculta.
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

        # Evita releer el log de una ejecución anterior.
        log_path = self.get_log_file_path()
        if log_path is not None:
            try:
                log_path.unlink(missing_ok=True)
            except OSError:
                pass

        is_pz = self.game_name == "Project Zomboid"
        stdin_mode = subprocess.PIPE if self.game_name in self.STDIN_GAMES else subprocess.DEVNULL

        self.log(f"[STEAMCMD] Ejecutando: {' '.join(cmd)}")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.server_dir),
            stdin=stdin_mode,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=creation_flags,
            startupinfo=startupinfo,
        )
        self.process = proc

        if self.game_name in self.HIDE_WINDOW_GAMES:
            hide_process_windows(proc)

        if is_pz:
            admin_pass = self._resolve_password(config)
            threading.Thread(
                target=self._feed_pz_admin_password,
                args=(proc, admin_pass),
                daemon=True,
            ).start()

        return proc