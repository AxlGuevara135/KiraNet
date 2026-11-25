import json
import re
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


ADOPTIUM_JRE_API = (
    "https://api.adoptium.net/v3/binary/latest/{major}/ga/windows/x64/jre/hotspot/normal/eclipse"
)
USER_AGENT = "KiraNet-ServerManager/1.0"


class JavaManager:
    """Descarga, instala y resuelve versiones de Java portátiles según versión y motor de Minecraft."""

    def __init__(self, tools_root: Path | None = None, log_callback: Callable[[str], None] = print):
        project_root = Path(__file__).resolve().parent.parent
        self.java_dir = (tools_root or (project_root / "tools" / "java")).resolve()
        self.log = log_callback

    @staticmethod
    def parse_version(version: str) -> tuple[int, ...]:
        nums = [int(x) for x in re.findall(r"\d+", str(version or ""))]
        return tuple(nums) if nums else (1, 21, 0)

    @classmethod
    def required_java_major(cls, version: str, engine: str = "") -> int:
        parts = cls.parse_version(version)
        eng = (engine or "").lower()

        if parts and parts[0] >= 26:
            return 25

        major = parts[0] if len(parts) > 0 else 1
        minor = parts[1] if len(parts) > 1 else 21
        patch = parts[2] if len(parts) > 2 else 0

        if major == 1:
            if minor <= 16:
                return 8
            if minor <= 19:
                return 17
            if minor == 20 and patch <= 4:
                return 17
            # NeoForge y Forge en 1.20.5+ / 1.21+ usan Java 21 (y 25 en ramas 26+)
            if minor == 20 and ("neoforge" in eng or "forge" in eng):
                return 21
            return 21

        return 25

    @staticmethod
    def _find_java_exe(base_dir: Path) -> Path | None:
        if not base_dir.exists():
            return None
        direct = base_dir / "bin" / "java.exe"
        if direct.exists():
            return direct
        for candidate in base_dir.rglob("java.exe"):
            if candidate.parent.name.lower() == "bin":
                return candidate
        return None

    @staticmethod
    def _read_java_major_from_exe(java_exe: Path) -> int | None:
        try:
            proc = subprocess.run(
                [str(java_exe), "-version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            output = f"{proc.stdout}\n{proc.stderr}"
            # Ej: version "25.0.1" o version "1.8.0_402"
            m = re.search(r'version\s+"(\d+)(?:\.(\d+))?', output)
            if not m:
                return None
            first = int(m.group(1))
            second = int(m.group(2)) if m.group(2) else 0
            return second if first == 1 else first
        except Exception:
            return None

    def _download_zip(self, url: str, dest: Path, timeout: int = 180):
        dest.parent.mkdir(parents=True, exist_ok=True)
        headers = {"User-Agent": USER_AGENT}
        if requests is not None:
            with requests.get(url, headers=headers, stream=True, timeout=timeout, allow_redirects=True) as resp:
                resp.raise_for_status()
                with open(dest, "wb") as out:
                    shutil.copyfileobj(resp.raw, out)
            return

        req = urllib.request.Request(url, headers=headers)
        try:
            ctx = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp, open(dest, "wb") as out:
                shutil.copyfileobj(resp, out)
        except Exception:
            unverified = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=timeout, context=unverified) as resp, open(dest, "wb") as out:
                shutil.copyfileobj(resp, out)

    def ensure_java_major(self, java_major: int) -> str:
        target_dir = self.java_dir / f"java-{java_major}"
        existing = self._find_java_exe(target_dir)
        if existing:
            detected_major = self._read_java_major_from_exe(existing)
            if detected_major == java_major:
                return str(existing)

        target_dir.mkdir(parents=True, exist_ok=True)
        zip_path = target_dir / f"temurin-jre-{java_major}.zip"
        url = ADOPTIUM_JRE_API.format(major=java_major)

        self.log(f"[JAVA] Descargando e instalando Java {java_major} (Temurin JRE x64)...")
        self._download_zip(url, zip_path, timeout=240)

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(target_dir)
        zip_path.unlink(missing_ok=True)

        installed = self._find_java_exe(target_dir)
        if not installed:
            raise RuntimeError(f"No se encontró bin/java.exe tras instalar Java {java_major}.")

        self.log(f"[JAVA LISTO] Java {java_major} instalado en: {installed}")
        return str(installed)

    def get_java_for_minecraft(self, version: str, engine: str = "") -> str:
        major = self.required_java_major(version, engine=engine)
        return self.ensure_java_major(major)


def get_java_for_minecraft(
    version: str,
    engine: str = "",
    log_callback: Callable[[str], None] = print,
) -> str:
    """Punto de entrada estándar para KiraNet."""
    return JavaManager(log_callback=log_callback).get_java_for_minecraft(version, engine=engine)


def ensure_java_for_version(
    version_or_major: str | int,
    log_callback: Callable[[str], None] = print,
    engine: str = "",
) -> str:
    mgr = JavaManager(log_callback=log_callback)
    if isinstance(version_or_major, int):
        return mgr.ensure_java_major(version_or_major)
    return mgr.get_java_for_minecraft(str(version_or_major), engine=engine)