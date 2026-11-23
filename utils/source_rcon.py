"""Cliente mínimo del protocolo RCON de Source (Left 4 Dead 2, CS, TF2, etc.)."""

import socket
import struct

_SERVERDATA_RESPONSE_VALUE = 0
_SERVERDATA_EXECCOMMAND = 2
_SERVERDATA_AUTH_RESPONSE = 2
_SERVERDATA_AUTH = 3

_AUTH_ID = 1
_CMD_ID = 2
_MARKER_ID = 3


class RconError(Exception):
    pass


class RconConnectionError(RconError):
    """No se pudo abrir la conexión TCP (el puerto está cerrado o inalcanzable)."""


def _send(sock: socket.socket, packet_id: int, packet_type: int, body: str):
    payload = struct.pack("<ii", packet_id, packet_type) + body.encode("utf-8") + b"\x00\x00"
    sock.sendall(struct.pack("<i", len(payload)) + payload)


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise RconError("El servidor cerró la conexión RCON.")
        data += chunk
    return data


def _recv(sock: socket.socket) -> tuple[int, int, str]:
    (size,) = struct.unpack("<i", _recv_exact(sock, 4))
    if size < 10 or size > 8192:
        raise RconError("Paquete RCON inválido.")
    data = _recv_exact(sock, size)
    packet_id, packet_type = struct.unpack("<ii", data[:8])
    body = data[8:-2].decode("utf-8", errors="replace")
    return packet_id, packet_type, body


def rcon_exec(host: str, port: int, password: str, command: str, timeout: float = 4.0) -> str:
    """Se conecta, se autentica, ejecuta un comando y devuelve la respuesta de texto."""
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
    except OSError as e:
        raise RconConnectionError(f"{host}:{port} ({e})") from e

    with sock:
        sock.settimeout(timeout)
        _send(sock, _AUTH_ID, _SERVERDATA_AUTH, password)
        while True:
            packet_id, packet_type, _ = _recv(sock)
            if packet_type == _SERVERDATA_AUTH_RESPONSE:
                if packet_id == -1:
                    raise RconError("Contraseña RCON rechazada por el servidor.")
                break

        _send(sock, _CMD_ID, _SERVERDATA_EXECCOMMAND, command)
        # Paquete vacío de control: cuando el servidor lo devuelve, la respuesta terminó.
        _send(sock, _MARKER_ID, _SERVERDATA_RESPONSE_VALUE, "")

        parts: list[str] = []
        try:
            while True:
                packet_id, _packet_type, body = _recv(sock)
                if packet_id == _MARKER_ID:
                    break
                if packet_id == _CMD_ID:
                    parts.append(body)
        except socket.timeout:
            pass
        return "".join(parts).strip()
