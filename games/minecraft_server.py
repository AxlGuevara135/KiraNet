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


MINECRAFT_ENGINES = (
    "Minecraft (PaperMC)",
    "Minecraft (Fabric)",
    "Minecraft (Forge)",
    "Minecraft (NeoForge)",
)

MINECRAFT_MOD_ENGINES = (
    "Minecraft (Fabric)",
    "Minecraft (Forge)",
    "Minecraft (NeoForge)",
)


class MinecraftServerManager:
    """Gestor de descarga, Java portátil y ejecución para PaperMC, Fabric, Forge y NeoForge."""

    FILL_V3_BASE = "https://fill.papermc.io/v3/projects/paper"
    FABRIC_META_BASE = "https://meta.fabricmc.net/v2"
    FORGE_PROMO_URL = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"
    NEOFORGE_META_URL = "https://maven.neoforged.net/api/maven/versions/releases/net/neoforged/neoforge"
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
        "1.16.5",
        "1.12.2",
    ]

    def __init__(
        self,
        server_dir: str,
        game_name: str = "Minecraft (PaperMC)",
        log_callback: Callable[[str], None] = print,
    ):
        self.server_dir = Path(server_dir).resolve()
        self.game_name = game_name if game_name in MINECRAFT_ENGINES else "Minecraft (PaperMC)"
        self.log = log_callback
        self.version = ""
        project_root = Path(__file__).resolve().parent.parent
        self.java_tools_dir = (project_root / "tools" / "java").resolve()
        self.process: subprocess.Popen | None = None

    @staticmethod
    def is_minecraft_engine(game_name: str) -> bool:
        return game_name in MINECRAFT_ENGINES

    @staticmethod
    def supports_minecraft_mods(game_name: str) -> bool:
        return game_name in MINECRAFT_MOD_ENGINES

    def _parse_mc_version(self, version: str) -> tuple[int, ...]:
        nums = [int(x) for x in re.findall(r"\d+", str(version))]
        return tuple(nums) if nums else (1, 21, 0)

    def _required_java_major(self, version: str) -> int:
        parts = self._parse_mc_version(version)
        if not parts:
            return 21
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
        return {"User-Agent": self.USER_AGENT, "Accept": "application/json"}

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

    def _download_file(self, url: str, dest: Path, timeout: int = 150):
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

    def _read_java_major(self, java_exe: str | Path) -> int | None:
        try:
            proc = subprocess.run(
                [str(java_exe), "-version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            output = f"{proc.stdout}\n{proc.stderr}"
            m = re.search(r'version\s+"(\d+)(?:\.(\d+))?', output)
            if not m:
                return None
            first = int(m.group(1))
            second = int(m.group(2)) if m.group(2) else 0
            return second if first == 1 else first
        except Exception:
            return None

    def _ensure_portable_java(self, java_major: int) -> str:
        target_dir = self.java_tools_dir / f"java-{java_major}"
        existing = self._find_java_in_dir(target_dir)
        if existing and self._read_java_major(existing) == java_major:
            return str(existing)

        target_dir.mkdir(parents=True, exist_ok=True)
        zip_path = target_dir / f"temurin-jre-{java_major}.zip"
        download_url = self.ADOPTIUM_API.format(feature_version=java_major)

        self.log(f"[JAVA] Descargando Java {java_major} (Adoptium Temurin JRE x64)...")
        self._download_file(download_url, zip_path, timeout=180)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(target_dir)
        zip_path.unlink(missing_ok=True)

        installed_java = self._find_java_in_dir(target_dir)
        if not installed_java:
            raise RuntimeError(f"No se encontró bin/java.exe tras extraer Java {java_major}.")
        self.log(f"[JAVA LISTO] Java {java_major} listo en: {installed_java}")
        return str(installed_java)

    def _resolve_java_executable(self, version: str) -> str:
        required_major = self._required_java_major(version)
        try:
            jm = importlib.import_module("utils.java_manager")
            for fn_name in (
                "get_java_for_minecraft",
                "ensure_java_for_version",
                "get_java_for_version",
                "get_java_path",
                "install_java",
            ):
                fn = getattr(jm, fn_name, None)
                if callable(fn):
                    for kwargs_try in (
                        {"version": version, "engine": self.game_name, "log_callback": self.log},
                        {"version": version, "log_callback": self.log},
                    ):
                        try:
                            res = fn(**kwargs_try)
                            if res and Path(str(res)).exists():
                                return str(res)
                            break
                        except TypeError:
                            continue
                    for args in ((version, self.log), (required_major, self.log), (version,), (required_major,)):
                        try:
                            res = fn(*args)
                            if res and Path(str(res)).exists():
                                return str(res)
                            break
                        except TypeError:
                            continue
        except Exception:
            pass

        try:
            return self._ensure_portable_java(required_major)
        except Exception:
            env_java = os.environ.get("JAVA_HOME")
            if env_java and (Path(env_java) / "bin" / "java.exe").exists():
                return str(Path(env_java) / "bin" / "java.exe")
            return shutil.which("java") or "java"

    def _run_headless_installer(self, java_exe: str, installer_jar: Path, prefix: str):
        """Ejecuta --installServer sin abrir consola externa y enviando su salida al log de KiraNet."""
        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        proc = subprocess.Popen(
            [java_exe, "-jar", str(installer_jar), "--installServer"],
            cwd=str(self.server_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=creation_flags,
        )
        if proc.stdout:
            for line in proc.stdout:
                clean = line.strip()
                if clean:
                    self.log(f"[{prefix} INSTALL] {clean}")
        proc.wait()

    def _configure_forge_neoforge_launcher(self, java_exe: str, ram_args: str, gui_flag: str):
        """Asegura que user_jvm_args.txt y run.bat usen el Java requerido y modo consola (sin GUI)."""
        java_cmd = f'"{java_exe}"' if " " in java_exe else java_exe
        java_bin_dir = str(Path(java_exe).parent)

        jvm_args_file = self.server_dir / "user_jvm_args.txt"
        base_lines: list[str] = []
        if jvm_args_file.exists():
            base_lines = [
                ln for ln in jvm_args_file.read_text(encoding="utf-8", errors="replace").splitlines()
                if not re.match(r"^\s*-Xm[sx]\d+[GMgm]\s*$", ln)
            ]
        for arg in ram_args.split():
            token = arg.strip()
            if token and token not in base_lines:
                base_lines.append(token)
        jvm_args_file.write_text("\n".join(base_lines).strip() + "\n", encoding="utf-8")

        run_bat = self.server_dir / "run.bat"
        if run_bat.exists():
            content = run_bat.read_text(encoding="utf-8", errors="replace")
            updated_lines = []
            for line in content.splitlines():
                stripped = line.strip()
                if re.search(r'(?i)(^|\s)(?:"[^"]*java\.exe"|java\.exe|java)(\s|$)', stripped) and not stripped.lower().startswith("rem "):
                    line = re.sub(
                        r'(?i)(^|\s)(?:"[^"]*java\.exe"|java\.exe|java)(\s|$)',
                        lambda m: f"{m.group(1)}{java_cmd}{m.group(2)}",
                        line,
                        count=1,
                    )
                updated_lines.append(line)

            header = (
                "@echo off\n"
                f'set "PATH={java_bin_dir};%PATH%"\n'
                f'set "JAVA_HOME={Path(java_exe).parent.parent}"\n'
            )
            new_content = "\n".join(updated_lines)
            if 'set "PATH=' not in new_content:
                new_content = header + new_content
            if "nogui" not in new_content and "--nojline" not in new_content:
                new_content = new_content.replace("%*", f"%* {gui_flag}")
            run_bat.write_text(new_content.rstrip() + "\n", encoding="utf-8")
            self.log(f"[{self.game_name}] run.bat configurado con Java: {java_exe}")

    def _find_forge_win_args(self) -> Path | None:
        matches = sorted(self.server_dir.rglob("win_args.txt"))
        return matches[0] if matches else None

    def _detect_saved_version(self) -> str:
        """Recupera la versión desde self.version, kiranet_meta.json o la ruta de win_args.txt."""
        if self.version and self.version != "N/A":
            return self.version

        meta_file = self.server_dir / "kiranet_meta.json"
        if meta_file.exists():
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                ver = str(data.get("version") or "").strip()
                if ver and ver != "N/A":
                    self.version = ver
                    return ver
            except Exception:
                pass

        win_args = self._find_forge_win_args()
        if win_args is not None:
            m = re.match(r"^(\d+(?:\.\d+)+)", win_args.parent.name)
            if m:
                self.version = m.group(1)
                return self.version

        return ""

    def get_available_versions(self) -> list[str]:
        try:
            if self.game_name == "Minecraft (Fabric)":
                data = self._http_get_json(f"{self.FABRIC_META_BASE}/versions/game", timeout=15)
                stable = [str(x["version"]) for x in data if isinstance(x, dict) and x.get("stable") and x.get("version")]
                if stable:
                    return stable[:25]
            elif self.game_name == "Minecraft (Forge)":
                data = self._http_get_json(self.FORGE_PROMO_URL, timeout=15)
                promos = data.get("promos", {})
                mc_vers = sorted(
                    {k.split("-")[0] for k in promos.keys() if "-" in k and re.match(r"^\d+\.\d+", k.split("-")[0])},
                    key=self._parse_mc_version,
                    reverse=True,
                )
                if mc_vers:
                    return mc_vers[:25]
            elif self.game_name == "Minecraft (NeoForge)":
                data = self._http_get_json(self.NEOFORGE_META_URL, timeout=15)
                raw_vers = data.get("versions", [])
                mc_vers = sorted(
                    {
                        f"1.{v.split('.')[0]}.{v.split('.')[1]}"
                        for v in raw_vers
                        if isinstance(v, str) and len(v.split(".")) >= 2 and v.split(".")[0].isdigit()
                    },
                    key=self._parse_mc_version,
                    reverse=True,
                )
                if mc_vers:
                    return mc_vers[:20]
            else:
                data = self._http_get_json(f"{self.FILL_V3_BASE}/versions", timeout=15)
                raw_versions = data.get("versions", [])
                parsed: list[str] = []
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
            self.log(f"[{self.game_name}] Aviso al consultar versiones ({err}). Usando lista de respaldo.")
        return list(self.FALLBACK_VERSIONS)

    def download_server(self, version: str):
        self.version = str(version).strip()
        self.server_dir.mkdir(parents=True, exist_ok=True)
        java_exe = self._resolve_java_executable(self.version)

        if self.game_name == "Minecraft (Fabric)":
            loaders = self._http_get_json(f"{self.FABRIC_META_BASE}/versions/loader/{self.version}", timeout=15)
            if not loaders:
                raise RuntimeError(f"No hay cargador Fabric disponible para Minecraft {self.version}.")
            loader_ver = str(loaders[0]["loader"]["version"])
            installers = self._http_get_json(f"{self.FABRIC_META_BASE}/versions/installer", timeout=15)
            installer_ver = str(installers[0]["version"]) if installers else "1.0.1"
            jar_url = f"{self.FABRIC_META_BASE}/versions/loader/{self.version}/{loader_ver}/{installer_ver}/server/jar"
            target_jar = self.server_dir / "server.jar"
            self.log(f"[FABRIC] Descargando server.jar (MC {self.version}, Loader {loader_ver})...")
            self._download_file(jar_url, target_jar, timeout=120)
            (self.server_dir / "mods").mkdir(exist_ok=True)
            return

        if self.game_name == "Minecraft (Forge)":
            promo = self._http_get_json(self.FORGE_PROMO_URL, timeout=15).get("promos", {})
            forge_ver = promo.get(f"{self.version}-recommended") or promo.get(f"{self.version}-latest")
            if not forge_ver:
                raise RuntimeError(f"No se encontró versión de Forge para Minecraft {self.version}.")
            full_ver = f"{self.version}-{forge_ver}"
            installer_url = f"https://maven.minecraftforge.net/net/minecraftforge/forge/{full_ver}/forge-{full_ver}-installer.jar"
            installer_jar = self.server_dir / "forge-installer.jar"
            self.log(f"[FORGE] Descargando instalador Forge {full_ver}...")
            self._download_file(installer_url, installer_jar, timeout=120)
            self.log("[FORGE] Ejecutando --installServer...")
            self._run_headless_installer(java_exe, installer_jar, "FORGE")
            (self.server_dir / "mods").mkdir(exist_ok=True)
            return

        if self.game_name == "Minecraft (NeoForge)":
            parts = self._parse_mc_version(self.version)
            prefix = f"{parts[1]}.{parts[2] if len(parts) > 2 else 0}." if len(parts) >= 2 and parts[0] == 1 else ""
            all_nf = self._http_get_json(self.NEOFORGE_META_URL, timeout=15).get("versions", [])
            matching = [v for v in all_nf if prefix and str(v).startswith(prefix)]
            if not matching:
                raise RuntimeError(f"No se encontró versión de NeoForge para Minecraft {self.version}.")
            nf_ver = str(matching[-1])
            installer_url = f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{nf_ver}/neoforge-{nf_ver}-installer.jar"
            installer_jar = self.server_dir / "neoforge-installer.jar"
            self.log(f"[NEOFORGE] Descargando instalador NeoForge {nf_ver}...")
            self._download_file(installer_url, installer_jar, timeout=120)
            self.log("[NEOFORGE] Ejecutando --installServer...")
            self._run_headless_installer(java_exe, installer_jar, "NEOFORGE")
            (self.server_dir / "mods").mkdir(exist_ok=True)
            return

        # PaperMC por defecto
        latest_url = f"{self.FILL_V3_BASE}/versions/{self.version}/builds/latest"
        try:
            build_data = self._http_get_json(latest_url, timeout=20)
        except Exception:
            builds_list = self._http_get_json(f"{self.FILL_V3_BASE}/versions/{self.version}/builds", timeout=20)
            if not isinstance(builds_list, list) or not builds_list:
                raise RuntimeError(f"No se encontraron compilaciones de PaperMC para {self.version}.")
            build_data = builds_list[0]

        downloads = build_data.get("downloads") or {}
        chosen = downloads.get("server:default") or downloads.get("application") or next(
            (v for v in downloads.values() if isinstance(v, dict) and v.get("url")), None
        )
        if not chosen or not chosen.get("url"):
            raise RuntimeError("La respuesta de PaperMC Fill v3 no incluye URL de descarga del JAR.")

        target_jar = self.server_dir / "server.jar"
        self.log(f"[PAPERMC] Descargando {chosen.get('name', 'server.jar')}...")
        self._download_file(str(chosen["url"]), target_jar, timeout=90)
        (self.server_dir / "plugins").mkdir(exist_ok=True)

    def apply_config(self, config: dict):
        self.server_dir.mkdir(parents=True, exist_ok=True)
        version = str(config.get("version") or self._detect_saved_version() or "")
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

        if self.game_name in ("Minecraft (Forge)", "Minecraft (NeoForge)"):
            self._configure_forge_neoforge_launcher(java_exe, ram_args, gui_flag)
            if (self.server_dir / "run.bat").exists():
                return

        java_cmd = f'"{java_exe}"' if " " in java_exe else java_exe
        (self.server_dir / "start.bat").write_text(
            f"@echo off\n{java_cmd} {ram_args} -jar server.jar {gui_flag}\n",
            encoding="utf-8",
        )

    def get_launch_command(self) -> list[str]:
        detected_ver = self._detect_saved_version()
        run_bat = self.server_dir / "run.bat"
        if self.game_name in ("Minecraft (Forge)", "Minecraft (NeoForge)") and run_bat.exists():
            java_exe = self._resolve_java_executable(detected_ver)
            gui_flag = self._get_gui_flag(detected_ver)
            self._configure_forge_neoforge_launcher(java_exe, "", gui_flag)

            win_args = self._find_forge_win_args()
            jvm_args_file = self.server_dir / "user_jvm_args.txt"
            if win_args is not None:
                rel_win_args = win_args.relative_to(self.server_dir).as_posix()
                cmd = [java_exe]
                if jvm_args_file.exists():
                    cmd.append("@user_jvm_args.txt")
                cmd.extend([f"@{rel_win_args}", gui_flag])
                return cmd

            return ["cmd.exe", "/c", str(run_bat), gui_flag]

        jar_file = self.server_dir / "server.jar"
        if not jar_file.exists():
            raise FileNotFoundError(f"No se encontró server.jar ni run.bat en {self.server_dir}")

        start_bat = self.server_dir / "start.bat"
        if start_bat.exists():
            for line in start_bat.read_text(encoding="utf-8", errors="replace").splitlines():
                if "-jar" in line and "server.jar" in line:
                    tokens = shlex.split(line, posix=False)
                    cleaned = [t.strip('"') for t in tokens]
                    idx = cleaned.index("server.jar")
                    cleaned[idx] = str(jar_file)
                    return cleaned

        java_exe = self._resolve_java_executable(detected_ver)
        gui_flag = self._get_gui_flag(detected_ver)
        return [java_exe, "-jar", str(jar_file), gui_flag]

    def start_server(self, config: dict | None = None, **kwargs) -> subprocess.Popen:
        cmd = self.get_launch_command()
        if isinstance(cmd, str):
            cmd = shlex.split(cmd, posix=False)

        creation_flags = 0
        if os.name == "nt":
            creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW

        self.log(f"[{self.game_name}] Ejecutando: {' '.join(cmd)}")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.server_dir),
            stdin=subprocess.PIPE,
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