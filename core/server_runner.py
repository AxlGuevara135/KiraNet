import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

from core.game_console import (
    admin_command,
    chat_command,
    get_console,
    list_players_command,
    stop_command,
)


class ServerRunner:
    """Controla el subproceso del servidor activo, lectura de logs, comandos y jugadores."""

    def __init__(
        self,
        on_log: Callable[[str], None],
        on_players_change: Callable[[list[str]], None] | None = None,
        on_stopped: Callable[[str, int], None] | None = None,
    ):
        self.on_log = on_log
        self.on_players_change = on_players_change
        self.on_stopped = on_stopped

        self.process: subprocess.Popen | None = None
        self._command_sender: Callable[[str], str] | None = None
        self.active_info: dict = {}
        self.connected_players: set[str] = set()

    @property
    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self, server, game_name: str, server_name: str, port: int, server_ip: str):
        """Arranca el servidor y lanza el hilo lector de salida estándar."""
        if self.is_running:
            raise RuntimeError("Ya hay un servidor en ejecución. Detén el anterior primero.")

        self.active_info = {
            "game": game_name,
            "name": server_name,
            "port": port,
            "ip": server_ip,
        }
        self.connected_players.clear()
        self._notify_players()

        self.on_log(f"\n[INICIANDO] Arrancando servidor ({game_name} - {server_name})...")
        self.process = server.start_server()

        # Si el juego no usa stdin, los comandos pueden ir por RCON u otro canal.
        get_sender = getattr(server, "get_command_sender", None)
        self._command_sender = get_sender() if callable(get_sender) else None

        # Algunos servidores (p. ej. 7 Days to Die) escriben su log en un archivo
        # y no en la salida estándar: se lee en vivo para mostrarlo en la consola.
        log_path = None
        get_log_path = getattr(server, "get_log_file_path", None)
        if callable(get_log_path):
            log_path = get_log_path()

        stop_tail = threading.Event()
        tail_thread = None
        if log_path:
            tail_thread = threading.Thread(
                target=self._tail_log_file,
                args=(self.process, Path(log_path), stop_tail),
                daemon=True,
            )
            tail_thread.start()

        threading.Thread(
            target=self._stream_logs,
            args=(server_name, stop_tail, tail_thread),
            daemon=True,
        ).start()

    def _emit_line(self, line: str):
        clean = line.rstrip()
        if clean:
            self.on_log(clean)
            self._parse_player_events(clean)

    def _tail_log_file(self, proc: subprocess.Popen, path: Path, stop: threading.Event):
        """Lee un archivo de log mientras crece, igual que 'tail -f'."""
        # Espera a que el servidor cree el archivo (hasta 90 s).
        deadline = time.monotonic() + 90.0
        while not path.exists():
            if stop.is_set() or proc.poll() is not None or time.monotonic() > deadline:
                if not path.exists():
                    return
                break
            time.sleep(0.3)

        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                while True:
                    line = f.readline()
                    if line:
                        self._emit_line(line)
                        continue
                    if stop.is_set():
                        return  # fin de archivo y el servidor ya terminó
                    time.sleep(0.2)
        except OSError as e:
            self.on_log(f"[AVISO] No se pudo leer el log del servidor ({path.name}): {e}")

    def _stream_logs(
        self,
        server_name: str,
        stop_tail: threading.Event | None = None,
        tail_thread: threading.Thread | None = None,
    ):
        proc = self.process
        if not proc or not proc.stdout:
            return

        try:
            for line in proc.stdout:
                self._emit_line(line)
        finally:
            code = proc.wait()
            if stop_tail is not None:
                stop_tail.set()
            if tail_thread is not None:
                tail_thread.join(timeout=3.0)
            self.connected_players.clear()
            self._notify_players()
            self.on_log(f"\n[DETENIDO] El servidor ({server_name}) finalizó (código {code}).")
            if self.on_stopped:
                self.on_stopped(server_name, code)

    def send_command(self, command: str):
        """Envía un comando al servidor: por stdin, RCON o telnet según el juego."""
        if not self.is_running or not self.process:
            self.on_log("[AVISO] No hay ningún servidor activo para recibir comandos.")
            return
        game = self.active_info.get("game", "juego")
        if not get_console(game).supported:
            self.on_log(
                f"[AVISO] {game} no incluye una consola de comandos en su servidor dedicado, "
                "así que no se pueden enviar comandos."
            )
            return
        if not self.process.stdin and self._command_sender:
            self._send_via_sender(command.strip())
            return
        if not self.process.stdin:
            self.on_log(f"[AVISO] No hay un canal de comandos disponible para {game}.")
            return
        try:
            self.process.stdin.write(command.strip() + "\n")
            self.process.stdin.flush()
            self.on_log(f"> [COMANDO ENVIADO]: {command.strip()}")
        except Exception as e:
            self.on_log(f"[ERROR] No se pudo enviar el comando: {e}")

    def _send_via_sender(self, command: str):
        """Envía el comando por RCON en un hilo para no congelar la interfaz."""
        sender = self._command_sender
        self.on_log(f"> [COMANDO ENVIADO]: {command}")

        def worker():
            try:
                response = sender(command)
                for line in (response or "").splitlines():
                    if line.strip():
                        self.on_log(line.rstrip())
            except Exception as e:
                self.on_log(f"[ERROR] No se pudo ejecutar el comando: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def send_chat(self, message: str):
        msg = message.strip()
        if not msg:
            return
        game = self.active_info.get("game", "")
        command = chat_command(game, msg)
        if command is None:
            self.on_log(f"[AVISO] {game} no tiene comando de chat desde la consola.")
            return
        self.send_command(command)

    def list_players(self):
        game = self.active_info.get("game", "")
        command = list_players_command(game)
        if command is None:
            self.on_log(f"[AVISO] {game} no tiene comando para listar jugadores.")
            return
        self.send_command(command)

    def grant_admin(self, player_name: str):
        player = player_name.strip()
        if not player:
            return
        game = self.active_info.get("game", "")
        command = admin_command(game, player)
        if command is None:
            self.on_log(f"[AVISO] {game} no permite dar admin desde la consola de KiraNet.")
            return
        self.send_command(command)

    def stop(self):
        """Apagado limpio con el comando propio del juego; fuerza el cierre si no responde."""
        if not self.is_running or not self.process:
            return

        self.on_log("\n[SISTEMA] Deteniendo servidor...")
        threading.Thread(target=self._stop_worker, args=(self.process,), daemon=True).start()

    def _stop_worker(self, proc: subprocess.Popen):
        game = self.active_info.get("game", "")
        stop_cmd = stop_command(game) if get_console(game).supported else None

        sent = False
        if stop_cmd and proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.write(stop_cmd + "\n")
                    proc.stdin.flush()
                    sent = True
                elif self._command_sender:
                    self._command_sender(stop_cmd)
                    sent = True
            except Exception:
                # RCON/telnet suelen cortar la conexión al apagarse: es normal.
                sent = sent or self._command_sender is not None

        if sent:
            deadline = time.monotonic() + 30.0
            while proc.poll() is None and time.monotonic() < deadline:
                time.sleep(0.5)

        if proc.poll() is None:
            if sent:
                self.on_log("[SISTEMA] El servidor no cerró a tiempo; forzando cierre...")
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

    # Patrones de entrada/salida de jugadores por juego (se prueban todos sobre cada línea).
    _JOIN_PATTERNS = [
        re.compile(r":\s+([A-Za-z0-9_]{3,16})\s+joined the game"),  # Minecraft
        re.compile(r"User\s+([^\s]+)\s+connected", re.IGNORECASE),  # Project Zomboid
        re.compile(r"^(?:\[[^\]]*\]\s*)?(.+?) has joined\.\s*$"),  # Terraria
        re.compile(r"Player '(.+?)' joined the game"),  # 7 Days to Die
        re.compile(r'Client "(.+?)" connected'),  # Source (L4D2)
    ]
    _LEFT_PATTERNS = [
        re.compile(r":\s+([A-Za-z0-9_]{3,16})\s+left the game"),
        re.compile(r"Disconnected player\s+([^\s]+)", re.IGNORECASE),
        re.compile(r"^(?:\[[^\]]*\]\s*)?(.+?) has left\.\s*$"),
        re.compile(r"Player '(.+?)' left the game"),
        re.compile(r"Dropped (.+?) from server"),
    ]

    def _parse_player_events(self, line: str):
        changed = False
        for pattern in self._JOIN_PATTERNS:
            m = pattern.search(line)
            if m:
                self.connected_players.add(m.group(1))
                changed = True
                break
        else:
            for pattern in self._LEFT_PATTERNS:
                m = pattern.search(line)
                if m:
                    self.connected_players.discard(m.group(1))
                    changed = True
                    break

        if changed:
            self._notify_players()

    def _notify_players(self):
        if self.on_players_change:
            self.on_players_change(sorted(self.connected_players))