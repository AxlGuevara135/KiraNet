import os
import shutil
import subprocess
import requests
from pathlib import Path
from games.base_game import BaseGameServer


class MinecraftPaperServer(BaseGameServer):
    BASE_URL = "https://fill.papermc.io/v3/projects/paper"
    HEADERS = {"User-Agent": "KiraNet/1.0"}

    @staticmethod
    def _find_java_executable() -> str:
        # 1. Buscar primero en el PATH del sistema
        java_in_path = shutil.which("java")
        if java_in_path:
            return f'"{java_in_path}"'

        # 2. Buscar en rutas estándar de Windows (Adoptium, Oracle, Microsoft JDK, etc.)
        search_roots = [
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Java",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Eclipse Adoptium",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Microsoft",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "BellSoft",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Zulu",
        ]

        found_javas = []
        for root in search_roots:
            if root.exists():
                found_javas.extend(root.rglob("bin/java.exe"))

        if found_javas:
            # Tomar la versión más reciente encontrada
            latest_java = sorted(found_javas)[-1]
            return f'"{latest_java}"'

        raise RuntimeError(
            "No se encontró Java instalado en el equipo. "
            "Instala Java 21 (Eclipse Temurin / Adoptium) para ejecutar servidores de Minecraft."
        )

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
        print(f"Descargando {file_name}...")

        with requests.get(download_url, headers=self.HEADERS, stream=True, timeout=30) as r:
            r.raise_for_status()
            with open(destination, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)

        return destination

    def apply_config(self, config: dict) -> None:
        java_cmd = self._find_java_executable()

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

        # 3. Generar start.bat usando la ruta exacta de java.exe
        ram_gb = config.get("ram_gb", 4)
        bat_path = self.server_dir / "start.bat"
        bat_content = (
            f"@echo off\n"
            f"title Servidor Minecraft - {properties['motd']}\n"
            f"{java_cmd} -Xms{ram_gb}G -Xmx{ram_gb}G -jar server.jar nogui\n"
        )
        bat_path.write_text(bat_content, encoding="utf-8")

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