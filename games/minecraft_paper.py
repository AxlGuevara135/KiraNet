import subprocess
import requests
from pathlib import Path
from games.base_game import BaseGameServer
from utils.java_manager import JavaRuntimeManager


class MinecraftPaperServer(BaseGameServer):
    BASE_URL = "https://fill.papermc.io/v3/projects/paper"
    HEADERS = {"User-Agent": "KiraNet/1.0"}

    def __init__(self, server_dir: str, log_callback=None):
        super().__init__(server_dir)
        self.log_callback = log_callback

    def _log(self, msg: str):
        if self.log_callback:
            self.log_callback(msg)
        else:
            print(msg)

    def get_available_versions(self) -> list[str]:
        response = requests.get(self.BASE_URL, headers=self.HEADERS, timeout=10)
        response.raise_for_status()
        data = response.json()

        all_versions = []
        for group_versions in data.get("versions", {}).values():
            all_versions.extend(group_versions)

        return list(reversed(all_versions))

    def _get_latest_build_info(self, version: str) -> dict:
        url = f"{self.BASE_URL}/versions/{version}/builds"
        response = requests.get(url, headers=self.HEADERS, timeout=10)
        response.raise_for_status()
        builds = response.json()
        return max(builds, key=lambda b: b["id"])

    def download_server(self, version: str) -> Path:
        latest_build = self._get_latest_build_info(version)
        download_info = latest_build["downloads"]["server:default"]
        download_url = download_info["url"]
        file_name = download_info["name"]

        destination = self.server_dir / "server.jar"
        self._log(f"Descargando {file_name}...")

        with requests.get(download_url, headers=self.HEADERS, stream=True, timeout=30) as r:
            r.raise_for_status()
            with open(destination, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)

        return destination

    def apply_config(self, config: dict) -> None:
        mc_version = config.get("version", "1.21.4")
        java_cmd = JavaRuntimeManager.ensure_java_for_minecraft(
            mc_version, log_callback=self.log_callback
        )

        # 1. Generar eula.txt
        eula_path = self.server_dir / "eula.txt"
        eula_path.write_text("eula=true\n", encoding="utf-8")

        # 2. Escribir server.properties con los parámetros del usuario
        props_path = self.server_dir / "server.properties"

        server_ip = config.get("server_ip", "").strip()
        if server_ip == "0.0.0.0":
            server_ip = ""

        properties = {
            "motd": config.get("motd", "Servidor creado con KiraNet"),
            "server-ip": server_ip,
            "max-players": config.get("max_players", 10),
            "difficulty": config.get("difficulty", "normal"),
            "gamemode": config.get("gamemode", "survival"),
            "online-mode": str(config.get("online_mode", True)).lower(),
            "server-port": config.get("port", 25565),
            "pvp": str(config.get("pvp", True)).lower(),
        }

        with open(props_path, "w", encoding="utf-8") as f:
            f.write("# Configuracion generada automaticamente por KiraNet\n")
            for key, value in properties.items():
                f.write(f"{key}={value}\n")

        # 3. Generar start.bat apuntando al Java exacto para esa versión
        ram_gb = config.get("ram_gb", 4)
        bat_path = self.server_dir / "start.bat"
        bat_content = (
            f"@echo off\n"
            f"title Servidor Minecraft - {properties['motd']}\n"
            f"{java_cmd} -Xms{ram_gb}G -Xmx{ram_gb}G -jar server.jar nogui\n"
        )
        bat_path.write_text(bat_content, encoding="utf-8")

        ram_gb = config.get("ram_gb", 4)
        ram_args = config.get("ram_args") or f"-Xms{ram_gb}G -Xmx{ram_gb}G"
        start_bat = self.server_dir / "start.bat"
        start_bat.write_text(
            f'@echo off\njava {ram_args} -jar server.jar --nogui\npause\n',
            encoding="utf-8",
        )

    def start_server(self) -> subprocess.Popen:
        bat_path = self.server_dir / "start.bat"
        if not bat_path.exists():
            raise FileNotFoundError(f"No se encontró {bat_path}. Configura el servidor primero.")

        return subprocess.Popen(
            ["cmd.exe", "/c", "start.bat"],
            cwd=str(self.server_dir.resolve()),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )