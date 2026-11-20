import subprocess
import zipfile
import requests
from pathlib import Path
from typing import Callable, Optional
from games.base_game import BaseGameServer

class SteamGameServer(BaseGameServer):
    STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip"
    STEAMCMD_DIR = Path("tools/steamcmd")

    # Catálogo de juegos soportados con su AppID dedicado oficial
    SUPPORTED_GAMES = {
        "Project Zomboid": {
            "app_id": "380870",
            "branches": ["public", "unstable"],
        },
        "Valheim": {
            "app_id": "896660",
            "branches": ["public"],
        },
    }

    def __init__(self, server_dir: str, game_name: str, log_callback: Optional[Callable[[str], None]] = None):
        super().__init__(server_dir)
        self.game_name = game_name
        self.game_info = self.SUPPORTED_GAMES[game_name]
        self.log = log_callback or print

    def get_available_versions(self) -> list[str]:
        # En Steam los servidores se descargan por rama (public, unstable, etc.)
        return self.game_info["branches"]

    def _ensure_steamcmd(self) -> Path:
        exe_path = self.STEAMCMD_DIR / "steamcmd.exe"
        if exe_path.exists():
            return exe_path

        self.STEAMCMD_DIR.mkdir(parents=True, exist_ok=True)
        zip_path = self.STEAMCMD_DIR / "steamcmd.zip"

        self.log("Descargando SteamCMD oficial desde Valve...")
        with requests.get(self.STEAMCMD_URL, stream=True, timeout=30) as r:
            r.raise_for_status()
            with open(zip_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)

        self.log("Extrayendo SteamCMD...")
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            zip_ref.extractall(self.STEAMCMD_DIR)

        zip_path.unlink(missing_ok=True)  # Borramos el .zip tras extraer
        self.log("SteamCMD instalado correctamente.")
        return exe_path

    def download_server(self, version: str = "public") -> Path:
        steamcmd_exe = self._ensure_steamcmd()
        install_dir = str(self.server_dir.resolve())
        app_id = self.game_info["app_id"]

        cmd = [
            str(steamcmd_exe.resolve()),
            "+force_install_dir", install_dir,
            "+login", "anonymous",
            "+app_update", app_id,
        ]
        if version != "public":
            cmd.extend(["-beta", version])
        cmd.extend(["validate", "+quit"])

        self.log(f"Iniciando descarga de {self.game_name} (AppID: {app_id})...")
        self.log("Nota: La primera descarga puede tardar varios minutos según el tamaño del juego.\n")

        # Ejecutamos SteamCMD y leemos su salida línea por línea en vivo
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        for line in process.stdout:
            clean_line = line.strip()
            if clean_line:
                self.log(clean_line)

        process.wait()
        if process.returncode not in (0, 7):  # SteamCMD a veces retorna 7 al actualizarse a sí mismo
            raise RuntimeError(f"SteamCMD finalizó con código de error {process.returncode}")

        self.log(f"\nDescarga de {self.game_name} completada en: {install_dir}")
        return self.server_dir

    def apply_config(self, config: dict) -> None:
        server_name = config.get("motd", "Mi Servidor")
        password = config.get("password", "")
        max_players = config.get("max_players", 8)
        ram_gb = config.get("ram_gb", 4)
        port = config.get("port", 2456 if self.game_name == "Valheim" else 16261)

        if self.game_name == "Project Zomboid":
            # Creamos un script de arranque limpio para Zomboid
            bat_path = self.server_dir / "StartServer_Custom.bat"
            bat_content = (
                f"@echo off\n"
                f"title Servidor Project Zomboid - {server_name}\n"
                f"StartServer64.bat -servername \"{server_name}\" -adminpassword \"{password or 'admin123'}\"\n"
                f"pause\n"
            )
            bat_path.write_text(bat_content, encoding="utf-8")
            self.log(f"Script creado: {bat_path.name} (Admin pass: {password or 'admin123'})")

        elif self.game_name == "Valheim":
            bat_path = self.server_dir / "start_valheim_custom.bat"
            pass_arg = f'-password "{password}"' if len(password) >= 5 else '-password "secret123"'
            bat_content = (
                f"@echo off\n"
                f"set SteamAppId=892970\n"
                f"title Servidor Valheim - {server_name}\n"
                f"valheim_server.exe -nographics -batchmode -name \"{server_name}\" -port {port} -world \"Dedicated\" {pass_arg} -public 1\n"
                f"pause\n"
            )
            bat_path.write_text(bat_content, encoding="utf-8")
            self.log(f"Script creado: {bat_path.name} (Contraseña mínima 5 caracteres aplicada)")

    def start_server(self) -> subprocess.Popen:
        script_name = (
                "StartServer_Custom.bat"
                if self.game_name == "Project Zomboid"
                else "start_valheim_custom.bat"
            )
        bat_path = self.server_dir / script_name
        if not bat_path.exists():
                raise FileNotFoundError(f"No se encontró {bat_path}. Configura el servidor primero.")

        return subprocess.Popen(
                ["cmd.exe", "/c", script_name],
                cwd=str(self.server_dir.resolve()),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )