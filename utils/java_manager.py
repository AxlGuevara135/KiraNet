import importlib
import json
import os
import shlex
import shutil
import subprocess
import urllib.request
from pathlib import Path
from typing import Callable


class MinecraftPaperServer:
    """Gestor de descarga, configuración y ejecución de servidores Minecraft (PaperMC)."""

    PAPER_API_BASE = "https://api.papermc.io/v2/projects/paper"

    def __init__(
        self,
        server_dir: str,
        log_callback: Callable[[str], None] = print,
    ):
        self.server_dir = Path(server_dir).resolve()
        self.log = log_callback
        self.version = ""

    def _is_legacy_version(self, version: str) -> bool:
        clean_ver = str(version).strip()
        legacy_prefixes = ("1.7", "1.8", "1.9", "1.10", "1.11", "1.12")
        return any(clean_ver.startswith(prefix) for prefix in legacy_prefixes)

    def _get_gui_flag(self, version: str) -> str:
        return "--nojline" if self._is_legacy_version(version) else "--nogui"

    def _resolve_java_executable(self, version: str) -> str:
        """Intenta usar utils.java_manager si expone alguna función, o detecta java en el sistema."""
        try:
            jm = importlib.import_module("utils.java_manager")
            for fn_name in (
                "get_java_for_minecraft",
                "get_java_path",
                "find_java",
                "resolve_java",
            ):
                fn = getattr(jm, fn_name, None)
                if callable(fn):
                    try:
                        res = fn(version, self.log)
                    except TypeError:
                        try:
                            res = fn(version)
                        except TypeError:
                            res = fn()
                    if res and Path(str(res)).exists():
                        return str(res)
        except Exception:
            pass

        env_java = os.environ.get("JAVA_HOME")
        if env_java:
            candidate = Path(env_java) / "bin" / "java.exe"
            if candidate.exists():
                return str(candidate)

        which_java = shutil.which("java")
        if which_java:
            return which_java

        if os.name == "nt":
            try:
                out = subprocess.check_output(
                    ["where.exe", "java"],
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                for line in out.splitlines():
                    p = line.strip()
                    if p and Path(p).exists():
                        return p
            except Exception:
                pass

        return "java"

    def get_available_versions(self) -> list[str]:
        req = urllib.request.Request(
            self.PAPER_API_BASE,
            headers={"User-Agent": "KiraNet-ServerManager/1.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            versions = data.get("versions", [])
            return list(reversed(versions))

    def download_server(self, version: str):
        self.version = version
        self.server_dir.mkdir(parents=True, exist_ok=True)
        headers = {"User-Agent": "KiraNet-ServerManager/1.0"}

        builds_url = f"{self.PAPER_API_BASE}/versions/{version}/builds"
        req_builds = urllib.request.Request(builds_url, headers=headers)
        with urllib.request.urlopen(req_builds, timeout=15) as resp:
            builds_data = json.loads(resp.read().decode("utf-8"))

        builds = builds_data.get("builds", [])
        if not builds:
            raise RuntimeError(f"No se encontraron compilaciones de PaperMC para {version}.")

        latest_build = builds[-1]
        build_num = latest_build["build"]
        download_name = latest_build["downloads"]["application"]["name"]

        jar_url = (
            f"{self.PAPER_API_BASE}/versions/{version}/builds/{build_num}/downloads/{download_name}"
        )
        target_jar = self.server_dir / "server.jar"

        self.log(f"Descargando {download_name}...")
        req_jar = urllib.request.Request(jar_url, headers=headers)
        with urllib.request.urlopen(req_jar, timeout=60) as resp, open(target_jar, "wb") as out_file:
            shutil.copyfileobj(resp, out_file)

    def apply_config(self, config: dict):
        self.server_dir.mkdir(parents=True, exist_ok=True)

        version = str(config.get("version") or self.version or "")
        self.version = version
        ram_gb = int(config.get("ram_gb", 4))
        ram_args = str(config.get("ram_args") or f"-Xms{ram_gb}G -Xmx{ram_gb}G").strip()
        gui_flag = self._get_gui_flag(version)
        java_exe = self._resolve_java_executable(version)

        (self.server_dir / "eula.txt").write_text("eula=true\n", encoding="utf-8")

        props_path = self.server_dir / "server.properties"
        existing_lines = (
            props_path.read_text(encoding="utf-8", errors="replace").splitlines()
            if props_path.exists()
            else []
        )

        desired_props = {
            "motd": str(config.get("motd", "Servidor KiraNet")),
            "server-ip": str(config.get("server_ip", "0.0.0.0")),
            "server-port": str(config.get("port", 25565)),
            "max-players": str(config.get("max_players", 10)),
            "difficulty": str(config.get("difficulty", "normal")),
            "gamemode": str(config.get("gamemode", "survival")),
            "online-mode": "true" if config.get("online_mode", True) else "false",
        }

        updated_keys = set()
        new_lines = []
        for line in existing_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                new_lines.append(line)
                continue
            key = stripped.split("=", 1)[0].strip()
            if key in desired_props:
                new_lines.append(f"{key}={desired_props[key]}")
                updated_keys.add(key)
            else:
                new_lines.append(line)

        for key, val in desired_props.items():
            if key not in updated_keys:
                new_lines.append(f"{key}={val}")

        props_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

        java_cmd = f'"{java_exe}"' if " " in java_exe else java_exe
        (self.server_dir / "start.bat").write_text(
            f"@echo off\n{java_cmd} {ram_args} -jar server.jar {gui_flag}\npause\n",
            encoding="utf-8",
        )

    def get_launch_command(self) -> list[str]:
        jar_file = self.server_dir / "server.jar"
        if not jar_file.exists():
            raise FileNotFoundError(f"No se encontró server.jar en {self.server_dir}")

        start_bat = self.server_dir / "start.bat"
        if start_bat.exists():
            for line in start_bat.read_text(encoding="utf-8", errors="replace").splitlines():
                if "-jar" in line and "server.jar" in line:
                    tokens = shlex.split(line, posix=False)
                    cleaned = [t.strip('"') for t in tokens]
                    idx = cleaned.index("server.jar")
                    cleaned[idx] = str(jar_file)
                    return cleaned

        gui_flag = self._get_gui_flag(self.version)
        return ["java", "-jar", str(jar_file), gui_flag]