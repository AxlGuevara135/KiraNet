import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable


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
        """Envía un comando directamente al stdin del proceso del servidor."""
        if not self.is_running or not self.process:
            self.on_log("[AVISO] No hay ningún servidor activo para recibir comandos.")
            return
        if not self.process.stdin and self._command_sender:
            self._send_via_sender(command.strip())
            return
        if not self.process.stdin:
            self.on_log(
                "[AVISO] Este servidor no admite comandos desde la consola de KiraNet "
                f"({self.active_info.get('game', 'juego')})."
            )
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
        prefix = "servermsg" if game == "Project Zomboid" else "say"
        self.send_command(f"{prefix} {msg}")

    def grant_admin(self, player_name: str):
        player = player_name.strip()
        if not player:
            return
        game = self.active_info.get("game", "")
        if game == "Project Zomboid":
            self.send_command(f'setaccesslevel "{player}" admin')
        else:
            self.send_command(f"op {player}")

    def stop(self):
        """Intenta apagado limpio con 'stop' y fuerza el cierre del árbol de procesos si sigue vivo."""
        if not self.is_running or not self.process:
            return

        self.on_log("\n[SISTEMA] Deteniendo servidor...")
        try:
            if self.process.stdin:
                self.process.stdin.write("stop\n")
                self.process.stdin.flush()
        except Exception:
            pass

        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(self.process.pid)],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    def _parse_player_events(self, line: str):
        join_mc = re.search(r":\s+([A-Za-z0-9_]{3,16})\s+joined the game", line)
        left_mc = re.search(r":\s+([A-Za-z0-9_]{3,16})\s+left the game", line)
        join_pz = re.search(r"User\s+([^\s]+)\s+connected", line, re.IGNORECASE)
        left_pz = re.search(r"Disconnected player\s+([^\s]+)", line, re.IGNORECASE)

        changed = False
        if join_mc:
            self.connected_players.add(join_mc.group(1))
            changed = True
        elif left_mc:
            self.connected_players.discard(left_mc.group(1))
            changed = True
        elif join_pz:
            self.connected_players.add(join_pz.group(1))
            changed = True
        elif left_pz:
            self.connected_players.discard(left_pz.group(1))
            changed = True

        if changed:
            self._notify_players()

    def _notify_players(self):
        if self.on_players_change:
            self.on_players_change(sorted(self.connected_players))