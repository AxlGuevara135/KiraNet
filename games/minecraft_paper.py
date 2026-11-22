import importlib
import json
import os
import re
import shlex
import shutil
import ssl
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

try:
    import requests
except ImportError:
    requests = None

try:
    import certifi
except ImportError:
    certifi = None


class MinecraftPaperServer:
    """Gestor de descarga, configuración, Java portátil automático y ejecución de PaperMC."""

    FILL_V3_BASE = "https://fill.papermc.io/v3/projects/paper"
    ADOPTIUM_API = "https://api.adoptium.net/v3/binary/latest/{feature_version}/ga/windows/x64/jre/hotspot/normal/eclipse"
    USER_AGENT = "KiraNet-ServerManager/1.0 (contact@kiranet.local)"

    FALLBACK_VERSIONS = [
        "26.3",
        "1.21.11",
        "1.21.4",
        "1.21.1",
        "1.20.6",
        "1.20.4",
        "1.19.4",
        "1.18.2",
        "1.17.1",
        "1.16.5",
        "1.12.2",
        "1.8.8",
        "1.7.10",
    ]

    def __init__(
        self,
        server_dir: str,
        log_callback: Callable[[str], None] = print,
    ):
        self.server_dir = Path(server_dir).resolve()
        self.log = log_callback
        self.version = ""
        project_root = Path(__file__).resolve().parent.parent
        self.java_tools_dir = (project_root / "tools" / "java").resolve()
        self.process: subprocess.Popen | None = None

    def _parse_mc_version(self, version: str) -> tuple[int, ...]:
        nums = [int(x) for x in re.findall(r"\d+", str(version))]
        return tuple(nums) if nums else (1, 21, 0)

    def _required_java_major(self, version: str) -> int:
        parts = self._parse_mc_version(version)
        if not parts:
            return 21
        # Nuevo esquema de versiones de Minecraft (26.1+) requiere Java 25+
        if parts[0] >= 26:
            return 25
        major = parts[0]
        minor = parts[1] if len(parts) > 1 else 0
        patch = parts[2] if len(parts) > 2 else 0

        if major == 1:
            if minor <= 16:
                return 8
            if minor <= 19:
                return 17
            if minor == 20 and patch <= 4:
                return 17
            return 21
        return 21

    def _is_legacy_version(self, version: str) -> bool:
        parts = self._parse_mc_version(version)
        return len(parts) >= 2 and parts[0] == 1 and parts[1] <= 12

    def _get_gui_flag(self, version: str) -> str:
        return "--nojline" if self._is_legacy_version(version) else "--nogui"

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.USER_AGENT,
            "Accept": "application/json",
        }

    def _http_get_json(self, url: str, timeout: int = 15):
        headers = self._headers()
        if requests is not None:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            return resp.json()

        req = urllib.request.Request(url, headers=headers)
        try:
            ctx = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            unverified_ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=timeout, context=unverified_ctx) as resp:
                return json.loads(resp.read().decode("utf-8"))

    def _download_file(self, url: str, dest: Path, timeout: int = 120):
        dest.parent.mkdir(parents=True, exist_ok=True)
        headers = {"User-Agent": self.USER_AGENT}
        if requests is not None:
            with requests.get(url, headers=headers, stream=True, timeout=timeout, allow_redirects=True) as resp:
                resp.raise_for_status()
                with open(dest, "wb") as out_file:
                    shutil.copyfileobj(resp.raw, out_file)
            return

        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as out_file:
            shutil.copyfileobj(resp, out_file)

    def _find_java_in_dir(self, base_dir: Path) -> Path | None:
        if not base_dir.exists():
            return None
        direct = base_dir / "bin" / "java.exe"
        if direct.exists():
            return direct
        for candidate in base_dir.rglob("java.exe"):
            if candidate.parent.name.lower() == "bin":
                return candidate
        return None

    def _ensure_portable_java(self, java_major: int) -> str:
        target_dir = self.java_tools_dir / f"java-{java_major}"
        existing = self._find_java_in_dir(target_dir)
        if existing:
            return str(existing)

        target_dir.mkdir(parents=True, exist_ok=True)
        zip_path = target_dir / f"temurin-jre-{java_major}.zip"
        download_url = self.ADOPTIUM_API.format(feature_version=java_major)

        self.log(f"[JAVA] Descargando Java {java_major} (Adoptium Temurin JRE x64) automáticamente...")
        self._download_file(download_url, zip_path, timeout=180)

        self.log(f"[JAVA] Extrayendo Java {java_major} en {target_dir}...")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(target_dir)
        zip_path.unlink(missing_ok=True)

        installed_java = self._find_java_in_dir(target_dir)
        if not installed_java:
            raise RuntimeError(f"No se encontró bin/java.exe tras extraer Java {java_major}.")

        self.log(f"[JAVA LISTO] Java {java_major} configurado en {installed_java}")
        return str(installed_java)

    def _resolve_java_executable(self, version: str) -> str:
        required_major = self._required_java_major(version)

        # 1. Intentar primero con utils.java_manager si existe
        try:
            jm = importlib.import_module("utils.java_manager")
            for fn_name in (
                "ensure_java_for_version",
                "get_java_for_minecraft",
                "get_java_for_version",
                "get_java_path",
                "install_java",
            ):
                fn = getattr(jm, fn_name, None)
                if callable(fn):
                    for args in ((version, self.log), (required_major, self.log), (version,), (required_major,)):
                        try:
                            res = fn(*args)
                            if res and Path(str(res)).exists():
                                return str(res)
                            break
                        except TypeError:
                            continue
        except Exception as err:
            self.log(f"[JAVA] Aviso en utils.java_manager ({err}), usando gestor integrado...")

        # 2. Descargar / usar el Java portátil exacto en tools/java/java-<major>
        try:
            return self._ensure_portable_java(required_major)
        except Exception as dl_err:
            self.log(f"[JAVA ERROR] No se pudo descargar Java {required_major} ({dl_err}). Buscando Java local...")

        # 3. Fallback a Java local instalado
        env_java = os.environ.get("JAVA_HOME")
        if env_java:
            candidate = Path(env_java) / "bin" / "java.exe"
            if candidate.exists():
                return str(candidate)

        which_java = shutil.which("java")
        if which_java:
            return which_java

        return "java"

    def get_available_versions(self) -> list[str]:
        try:
            data = self._http_get_json(f"{self.FILL_V3_BASE}/versions", timeout=15)
            raw_versions = data.get("versions", [])
            parsed: list[str] = []

            if isinstance(raw_versions, list):
                for item in raw_versions:
                    if isinstance(item, dict):
                        ver_obj = item.get("version")
                        if isinstance(ver_obj, dict) and ver_obj.get("id"):
                            parsed.append(str(ver_obj["id"]))
                        elif item.get("id"):
                            parsed.append(str(item["id"]))
                    elif isinstance(item, str):
                        parsed.append(item)

            if parsed:
                return parsed
        except Exception as err:
            self.log(f"[PAPERMC] Aviso al consultar Fill v3 ({err}). Usando lista de respaldo.")

        return list(self.FALLBACK_VERSIONS)

    def _extract_download_info(self, build_data: dict) -> tuple[str, str, str]:
        build_id = str(build_data.get("id") or build_data.get("build") or "latest")
        downloads = build_data.get("downloads") or {}

        chosen = None
        if isinstance(downloads, dict):
            if "server:default" in downloads and isinstance(downloads["server:default"], dict):
                chosen = downloads["server:default"]
            elif "application" in downloads and isinstance(downloads["application"], dict):
                chosen = downloads["application"]
            else:
                for val in downloads.values():
                    if isinstance(val, dict) and val.get("url"):
                        chosen = val
                        break

        if not chosen or not chosen.get("url"):
            raise RuntimeError("La respuesta de PaperMC Fill v3 no incluye URL de descarga del JAR.")

        jar_url = str(chosen["url"])
        jar_name = str(chosen.get("name") or Path(jar_url.split("?")[0]).name or "server.jar")
        return build_id, jar_name, jar_url

    def download_server(self, version: str):
        self.version = str(version).strip()
        self.server_dir.mkdir(parents=True, exist_ok=True)

        latest_url = f"{self.FILL_V3_BASE}/versions/{self.version}/builds/latest"
        try:
            build_data = self._http_get_json(latest_url, timeout=20)
        except Exception:
            builds_url = f"{self.FILL_V3_BASE}/versions/{self.version}/builds"
            builds_list = self._http_get_json(builds_url, timeout=20)
            if not isinstance(builds_list, list) or not builds_list:
                raise RuntimeError(f"No se encontraron compilaciones de PaperMC para {self.version}.")
            build_data = builds_list[0]

        build_id, jar_name, jar_url = self._extract_download_info(build_data)
        target_jar = self.server_dir / "server.jar"

        self.log(f"Descargando {jar_name} (Build #{build_id}) desde Fill v3...")
        self._download_file(jar_url, target_jar, timeout=90)
        self.log(f"[PAPERMC] server.jar descargado en {target_jar}")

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
            f"@echo off\n{java_cmd} {ram_args} -jar server.jar {gui_flag}\n",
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

        java_exe = self._resolve_java_executable(self.version)
        gui_flag = self._get_gui_flag(self.version)
        return [java_exe, "-jar", str(jar_file), gui_flag]

    def start_server(self, config: dict | None = None, **kwargs) -> subprocess.Popen:
        cmd = self.get_launch_command()
        if isinstance(cmd, str):
            cmd = shlex.split(cmd, posix=False)

        creation_flags = 0
        if os.name == "nt":
            creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW

        self.log(f"[PAPERMC] Ejecutando: {' '.join(cmd)}")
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