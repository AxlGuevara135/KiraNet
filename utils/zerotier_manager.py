import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
import requests


class ZeroTierManager:
    """Gestiona la instalación automática, servicio, unión, lectura de IP y autorización en ZeroTier One."""

    ZEROTIER_MSI_URL = "https://download.zerotier.com/dist/ZeroTier%20One.msi"
    ZT_API_BASE = "https://api.zerotier.com/api/v1"

    @staticmethod
    def find_zerotier_cli() -> str | None:
        in_path = shutil.which("zerotier-cli")
        if in_path:
            return in_path

        candidates = [
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
            / "ZeroTier"
            / "One"
            / "zerotier-cli.bat",
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "ZeroTier"
            / "One"
            / "zerotier-cli.bat",
        ]
        for p in candidates:
            if p.exists():
                return str(p)
        return None

    @classmethod
    def _ensure_service_running(cls):
        """Asegura que el servicio de Windows ZeroTierOneService esté habilitado y en ejecución."""
        subprocess.run(
            ["sc", "config", "ZeroTierOneService", "start=", "auto"],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        res = subprocess.run(
            ["net", "start", "ZeroTierOneService"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        # Si el servicio acaba de arrancar (returncode == 0), esperar a que abra el puerto 9993
        if res.returncode == 0:
            time.sleep(2.5)

    @staticmethod
    def _get_user_auth_token() -> str | None:
        """Lee el authtoken.secret accesible para el usuario o administrador actual."""
        user_token_path = Path(os.environ.get("LOCALAPPDATA", "")) / "ZeroTier" / "One" / "authtoken.secret"
        sys_token_path = Path(os.environ.get("ProgramData", "C:/ProgramData")) / "ZeroTier" / "One" / "authtoken.secret"

        for p in (sys_token_path, user_token_path):
            if p.exists():
                try:
                    tok = p.read_text(encoding="utf-8").strip()
                    if tok:
                        return tok
                except PermissionError:
                    pass

        tray_candidates = [
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "ZeroTier" / "One" / "zerotier_desktop_ui.exe",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "ZeroTier" / "One" / "zerotier_desktop_ui.exe",
        ]
        for tray in tray_candidates:
            if tray.exists():
                subprocess.Popen([str(tray)], creationflags=subprocess.CREATE_NO_WINDOW)
                break

        for _ in range(10):
            for p in (sys_token_path, user_token_path):
                if p.exists():
                    try:
                        tok = p.read_text(encoding="utf-8").strip()
                        if tok:
                            return tok
                    except PermissionError:
                        pass
            time.sleep(0.8)

        return None

    @classmethod
    def ensure_installed(cls, log_callback=None) -> str:
        """Instala ZeroTier One automáticamente si no está presente y arranca su servicio."""
        def log(msg: str):
            if log_callback:
                log_callback(msg)

        cli = cls.find_zerotier_cli()
        if cli:
            cls._ensure_service_running()
            return cli

        log("[ZEROTIER] ZeroTier One no está instalado. Descargando instalador oficial...")
        msi_path = Path(tempfile.gettempdir()) / "ZeroTier_One.msi"

        with requests.get(cls.ZEROTIER_MSI_URL, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(msi_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)

        log("[ZEROTIER] Instalando ZeroTier One en segundo plano...")
        res = subprocess.run(
            ["msiexec", "/i", str(msi_path), "/passive", "/norestart"],
            capture_output=True,
            text=True,
            timeout=180,
        )
        msi_path.unlink(missing_ok=True)

        if res.returncode != 0:
            raise RuntimeError(f"Error al instalar ZeroTier One (código {res.returncode}).")

        for _ in range(12):
            cli = cls.find_zerotier_cli()
            if cli:
                cls._ensure_service_running()
                time.sleep(2)
                log("[ZEROTIER] ZeroTier One instalado y servicio activo.")
                return cli
            time.sleep(1.5)

        raise RuntimeError("ZeroTier One se instaló pero el servicio aún no responde. Reinicia KiraNet.")

    @classmethod
    def _run_zt(cls, args: list[str], timeout: int = 15) -> str:
        cli = cls.ensure_installed()
        cls._ensure_service_running()
        token = cls._get_user_auth_token()

        cmd = [cli]
        if token:
            cmd.append(f"-T{token}")
        cmd.extend(args)

        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        if "authtoken.secret not found" in out:
            raise RuntimeError(
                "No se pudo leer el token de ZeroTier. Ejecuta KiraNet como Administrador."
            )
        return out

    @classmethod
    def get_node_id(cls) -> str:
        """Obtiene el Node ID (10 caracteres hex) de este equipo."""
        out = cls._run_zt(["info"])
        match = re.search(r"200\s+info\s+([a-f0-9]{10})", out, re.IGNORECASE)
        if not match:
            raise RuntimeError(f"No se pudo leer el Node ID de ZeroTier: {out}")
        return match.group(1)

    @classmethod
    def authorize_member_via_api(
        cls,
        network_id: str,
        node_id: str,
        api_token: str,
        member_name: str = "KiraNet-Player",
    ):
        """Autoriza automáticamente a un jugador en la red mediante la API de ZeroTier Central."""
        if not api_token.strip():
            return
        url = f"{cls.ZT_API_BASE}/network/{network_id.strip()}/member/{node_id.strip()}"
        headers = {
            "Authorization": f"token {api_token.strip()}",
            "Content-Type": "application/json",
        }
        payload = {
            "name": member_name,
            "config": {"authorized": True},
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=10)
        resp.raise_for_status()

    @classmethod
    def join_and_get_ip(
        cls,
        network_id: str,
        api_token: str = "",
        member_name: str = "KiraNet-Node",
        log_callback=None,
    ) -> str:
        """Une este equipo a la red ZeroTier, lo autoriza si hay token y espera hasta obtener su IP virtual."""
        def log(msg: str):
            if log_callback:
                log_callback(msg)

        net_id = network_id.strip()
        if not re.fullmatch(r"[a-f0-9]{16}", net_id, re.IGNORECASE):
            raise ValueError("El Network ID de ZeroTier debe tener exactamente 16 caracteres hexadecimales.")

        cls.ensure_installed(log_callback=log_callback)
        node_id = cls.get_node_id()
        log(f"[ZEROTIER] Uniéndose a la red {net_id} (Nodo: {node_id})...")
        cls._run_zt(["join", net_id])

        if api_token.strip():
            try:
                log("[ZEROTIER] Autorizando nodo automáticamente vía API...")
                cls.authorize_member_via_api(net_id, node_id, api_token, member_name=member_name)
            except Exception as e:
                log(f"[ZEROTIER AVISO] No se pudo auto-autorizar por API ({e}). Márcalo manualmente en my.zerotier.com.")

        log("[ZEROTIER] Esperando asignación de IP virtual...")
        for attempt in range(22):
            out = cls._run_zt(["listnetworks"])
            for line in out.splitlines():
                if net_id.lower() in line.lower():
                    ip_match = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})/\d+", line)
                    if ip_match:
                        assigned_ip = ip_match.group(1)
                        log(f"[ZEROTIER LISTO] IP virtual asignada: {assigned_ip}")
                        return assigned_ip
                    if "ACCESS_DENIED" in line and attempt == 2 and not api_token.strip():
                        log("[ZEROTIER ACCIÓN REQUERIDA] Marca la casilla 'Auth' junto a tu PC en my.zerotier.com...")
            time.sleep(2)

        raise RuntimeError(
            "ZeroTier se unió a la red, pero aún no tiene IP asignada.\n"
            "Asegúrate de marcar la casilla 'Auth' en my.zerotier.com o ingresa un API Token válido."
        )

    @staticmethod
    def build_invite_code(
        host_ip: str,
        port: int,
        game: str,
        network_id: str,
        api_token: str = "",
    ) -> str:
        """Crea un código compacto KIRANET-ZT-... para que los amigos entren con un clic."""
        payload = {
            "ip": host_ip,
            "port": port,
            "game": game,
            "net": network_id.strip(),
            "tok": api_token.strip(),
        }
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        token = base64.urlsafe_b64encode(raw).decode("ascii")
        return f"KIRANET-ZT-{token}"

    @staticmethod
    def parse_invite_code(code: str) -> dict:
        clean = code.strip()
        if not clean.startswith("KIRANET-ZT-"):
            raise ValueError("El código debe comenzar con 'KIRANET-ZT-'.")
        token = clean[len("KIRANET-ZT-"):]
        raw = base64.urlsafe_b64decode(token.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        if "ip" not in data or "net" not in data:
            raise ValueError("Código de invitación inválido o incompleto.")
        return data