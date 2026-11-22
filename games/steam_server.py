import os
import shlex
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

STEAM_GAMES = {
    "Project Zomboid": {
        "app_id": "380870",
        "exe_candidates": ["StartServer64.bat"],
    },
    "Valheim": {
        "app_id": "896660",
        "exe_candidates": ["valheim_server.exe"],
    },
    "Terraria": {
        "app_id": "105600",
        "exe_candidates": ["TerrariaServer.exe"],
    },
    "7 Days to Die": {
        "app_id": "294420",
        "exe_candidates": ["7DaysToDieServer.exe"],
    },
    "Left 4 Dead 2": {
        "app_id": "222860",
        "exe_candidates": ["srcds.exe"],
    },
    "Don't Starve Together": {
        "app_id": "343050",
        "exe_candidates": [
            "bin64/dontstarve_dedicated_server_nullrenderer_x64.exe",
            "bin/dontstarve_dedicated_server_nullrenderer.exe",
        ],
    },
}


class SteamGameServer:
    """Gestor de descarga, configuración y ejecución de servidores dedicados vía SteamCMD."""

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

    def get_available_versions(self) -> list[str]:
        return ["public (Última Estable)", "beta"]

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

    def download_server(self, version: str = "public (Última Estable)"):
        game_info = STEAM_GAMES.get(self.game_name)
        if not game_info:
            raise ValueError(f"Juego no soportado en SteamCMD: {self.game_name}")

        self._ensure_steamcmd()
        self.server_dir.mkdir(parents=True, exist_ok=True)

        app_id = game_info["app_id"]
        cmd = [
            str(self.steamcmd_exe),
            "+force_install_dir",
            str(self.server_dir),
            "+login",
            "anonymous",
            "+app_update",
            app_id,
        ]
        if "beta" in version.lower():
            cmd.extend(["-beta", "beta"])
        cmd.extend(["validate", "+quit"])

        self.log(f"[STEAMCMD] Descargando/actualizando {self.game_name} (AppID {app_id})...")
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

        if process.stdout:
            for line in process.stdout:
                clean = line.strip()
                if clean:
                    self.log(f"  {clean}")

        exit_code = process.wait()
        if exit_code not in (0, 7):
            raise RuntimeError(f"SteamCMD finalizó con código de error {exit_code}.")

        self.log(f"[STEAMCMD] Archivos de {self.game_name} verificados en {self.server_dir}")

    def apply_config(self, config: dict):
        self.server_dir.mkdir(parents=True, exist_ok=True)

        motd = config.get("motd", "Servidor KiraNet")
        port = int(config.get("port", 2456))
        max_players = int(config.get("max_players", 10))
        password = config.get("password", "")
        server_ip = config.get("server_ip", "0.0.0.0")
        start_bat = self.server_dir / "start.bat"

        if self.game_name == "Project Zomboid":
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
            admin_pass = str(password).strip() if str(password).strip() else "KiraNetAdmin123"
            start_bat.write_text(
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

        elif self.game_name == "Valheim":
            safe_pass = password if len(password) >= 5 else "kiranet123"
            if len(password) < 5:
                self.log("[AVISO VALHEIM] La contraseña debe tener mín. 5 caracteres. Se usó 'kiranet123'.")
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                "set SteamAppId=892970\n"
                f'"%~dp0valheim_server.exe" -nographics -batchmode -name "{motd}" -port {port} -world "KiraNetWorld" -password "{safe_pass}" -public 0\n',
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
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                '"%~dp0TerrariaServer.exe" -config "%~dp0serverconfig.txt"\n',
                encoding="utf-8",
            )

        elif self.game_name == "7 Days to Die":
            cfg_file = self.server_dir / "kiranet_serverconfig.xml"
            cfg_file.write_text(
                '<?xml version="1.0"?>\n<ServerSettings>\n'
                f'  <property name="ServerName" value="{motd}"/>\n'
                f'  <property name="ServerDescription" value="Servidor alojado con KiraNet"/>\n'
                f'  <property name="ServerPort" value="{port}"/>\n'
                f'  <property name="ServerMaxPlayerCount" value="{max_players}"/>\n'
                f'  <property name="ServerPassword" value="{password}"/>\n'
                '  <property name="GameWorld" value="Navezgane"/>\n'
                '  <property name="GameName" value="KiraNetSave"/>\n'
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
            cfg_dir = self.server_dir / "left4dead2" / "cfg"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "server.cfg").write_text(
                f'hostname "{motd}"\n'
                f'sv_password "{password}"\n'
                f"sv_lan 0\n"
                f"sv_allow_lobby_connect_only 0\n",
                encoding="utf-8",
            )
            ip_flag = f"-ip {server_ip} " if server_ip and server_ip != "0.0.0.0" else ""
            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0"\n'
                f'"%~dp0srcds.exe" -console -game left4dead2 {ip_flag}-port {port} +maxplayers {max_players} +map c1m1_hotel +exec server.cfg\n',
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

            start_bat.write_text(
                "@echo off\n"
                'cd /d "%~dp0bin64"\n'
                '"%~dp0bin64\\dontstarve_dedicated_server_nullrenderer_x64.exe" -persistent_storage_root "%~dp0" -conf_dir . -cluster KiraNetCluster -shard Master\n',
                encoding="utf-8",
            )

        self.log(f"[CONFIG] Configuración y start.bat generados para {self.game_name}.")

    def get_launch_command(self) -> list[str]:
        start_bat = self.server_dir / "start.bat"
        if start_bat.exists():
            return ["cmd.exe", "/c", str(start_bat)]

        game_info = STEAM_GAMES.get(self.game_name, {})
        for rel_exe in game_info.get("exe_candidates", []):
            candidate = self.server_dir / rel_exe
            if candidate.exists():
                return [str(candidate)]

        raise FileNotFoundError(
            f"No se encontró el ejecutable del servidor para {self.game_name} en {self.server_dir}"
        )

    def start_server(self, config: dict | None = None, **kwargs) -> subprocess.Popen:
        """Inicia el servidor dedicado usando start.bat o el ejecutable detectado."""
        cmd = self.get_launch_command()
        if isinstance(cmd, str):
            cmd = shlex.split(cmd, posix=False)

        creation_flags = 0
        if os.name == "nt":
            creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW

        self.log(f"[STEAMCMD] Ejecutando: {' '.join(cmd)}")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.server_dir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=creation_flags,
        )
        self.process = proc
        return proc