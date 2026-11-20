import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
import requests


class JavaRuntimeManager:
    """Gestiona la detección y descarga automática (portable) de Java según la versión de Minecraft."""

    ADOPTIUM_API = "https://api.adoptium.net/v3/binary/latest/{major}/ga/windows/x64/jre/hotspot/normal/eclipse"
    RUNTIME_ROOT = Path(__file__).resolve().parent.parent / "runtime"

    @staticmethod
    def get_required_java_major(mc_version: str) -> int:
        """Determina la versión mayor de Java requerida según la versión de Minecraft."""
        parts = [int(x) for x in re.findall(r"\d+", mc_version)]
        if len(parts) < 2:
            return 21

        minor = parts[1]
        patch = parts[2] if len(parts) > 2 else 0

        if minor >= 21 or (minor == 20 and patch >= 5):
            return 21
        if minor >= 17:
            return 17
        return 8

    @staticmethod
    def _get_java_major_from_exe(java_exe: Path) -> int | None:
        """Ejecuta 'java -version' para verificar exactamente qué versión mayor es un binario."""
        try:
            res = subprocess.run(
                [str(java_exe), "-version"],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            output = res.stderr + res.stdout
            match = re.search(r'version\s+"(\d+)(?:\.(\d+))?', output)
            if match:
                first = int(match.group(1))
                second = int(match.group(2) or 0)
                return second if first == 1 else first
        except Exception:
            return None
        return None

    @classmethod
    def find_existing_java(cls, required_major: int) -> Path | None:
        """Busca un java.exe compatible primero en runtime/ local y luego en el sistema."""
        candidates: list[Path] = []

        # 1. Carpeta portable de KiraNet (runtime/java-21, runtime/java-17, runtime/java-8)
        local_dir = cls.RUNTIME_ROOT / f"java-{required_major}"
        if local_dir.exists():
            candidates.extend(local_dir.rglob("bin/java.exe"))

        # 2. Java en el PATH del sistema
        in_path = shutil.which("java")
        if in_path:
            candidates.append(Path(in_path))

        # 3. Instalaciones estándar de Windows
        search_roots = [
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Java",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Eclipse Adoptium",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Microsoft",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "BellSoft",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Zulu",
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Java",
        ]
        for root in search_roots:
            if root.exists():
                candidates.extend(root.rglob("bin/java.exe"))

        seen = set()
        for exe in candidates:
            resolved = exe.resolve()
            if resolved in seen or not resolved.exists():
                continue
            seen.add(resolved)

            if cls._get_java_major_from_exe(resolved) == required_major:
                return resolved

        return None

    @classmethod
    def ensure_java_for_minecraft(cls, mc_version: str, log_callback=None) -> str:
        """Garantiza que exista el Java correcto para mc_version y devuelve su ruta entre comillas."""
        def log(msg: str):
            if log_callback:
                log_callback(msg)

        required_major = cls.get_required_java_major(mc_version)
        log(f"[JAVA] Minecraft {mc_version} requiere Java {required_major}. Verificando instalación...")

        existing = cls.find_existing_java(required_major)
        if existing:
            log(f"[JAVA] Java {required_major} detectado en: {existing}")
            return f'"{existing}"'

        # Descarga automática desde Eclipse Adoptium si no se encontró
        cls.RUNTIME_ROOT.mkdir(parents=True, exist_ok=True)
        target_dir = cls.RUNTIME_ROOT / f"java-{required_major}"
        zip_path = cls.RUNTIME_ROOT / f"temurin-jre-{required_major}.zip"
        url = cls.ADOPTIUM_API.format(major=required_major)

        log(f"[JAVA] No se encontró Java {required_major}. Descargando automáticamente desde Eclipse Adoptium...")
        with requests.get(url, stream=True, timeout=60, allow_redirects=True) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            downloaded = 0
            last_pct = -1

            with open(zip_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int((downloaded / total) * 100)
                        if pct // 20 > last_pct // 20:
                            last_pct = pct
                            log(f"[JAVA] Descargando Java {required_major}: {pct}%")

        log(f"[JAVA] Extrayendo Java {required_major} en {target_dir}...")
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(target_dir)

        zip_path.unlink(missing_ok=True)

        extracted_exes = list(target_dir.rglob("bin/java.exe"))
        if not extracted_exes:
            raise RuntimeError(f"No se encontró bin/java.exe tras extraer Java {required_major}.")

        java_exe = extracted_exes[0].resolve()
        log(f"[JAVA] Java {required_major} listo para usar en: {java_exe}")
        return f'"{java_exe}"'