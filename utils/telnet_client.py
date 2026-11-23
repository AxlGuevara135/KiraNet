"""Cliente telnet mínimo para la consola remota de 7 Days to Die."""

import re
import socket
import time

from utils.source_rcon import RconConnectionError, RconError

# Secuencias de negociación telnet (IAC ...) que el servidor puede mandar.
_IAC = re.compile(rb"\xff[\xfb-\xfe].|\xff.")


def _read_until_quiet(sock: socket.socket, quiet: float, max_total: float) -> str:
    """Lee hasta que el servidor deja de enviar datos durante `quiet` segundos."""
    data = b""
    start = last = time.monotonic()
    sock.settimeout(0.2)
    while True:
        now = time.monotonic()
        if now - last > quiet or now - start > max_total:
            break
        try:
            chunk = sock.recv(4096)
        except socket.timeout:
            continue
        except OSError:
            break
        if not chunk:
            break
        data += chunk
        last = time.monotonic()
    return _IAC.sub(b"", data).decode("utf-8", errors="replace")


def telnet_exec(host: str, port: int, password: str, command: str, timeout: float = 5.0) -> str:
    """Se conecta, inicia sesión si hace falta, ejecuta un comando y devuelve su respuesta."""
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except OSError as e:
        raise RconConnectionError(f"{host}:{port} ({e})") from e

    with sock:
        greeting = _read_until_quiet(sock, quiet=0.8, max_total=timeout)
        if "password" in greeting.lower():
            sock.sendall(password.encode("utf-8") + b"\r\n")
            reply = _read_until_quiet(sock, quiet=0.8, max_total=timeout)
            lowered = reply.lower()
            if "logon successful" not in lowered:
                raise RconError("Contraseña de telnet rechazada por el servidor.")

        sock.sendall(command.encode("utf-8") + b"\r\n")
        response = _read_until_quiet(sock, quiet=1.0, max_total=timeout)
        try:
            sock.sendall(b"exit\r\n")
        except OSError:
            pass

    lines = [ln.rstrip() for ln in response.replace("\r", "").split("\n")]
    # Quita el eco del comando si el servidor lo repite.
    return "\n".join(ln for ln in lines if ln and ln.strip() != command.strip()).strip()
