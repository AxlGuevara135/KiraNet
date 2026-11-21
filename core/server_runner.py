import re
import subprocess
import threading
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

        threading.Thread(
            target=self._stream_logs,
            args=(server_name,),
            daemon=True,
        ).start()

    def _stream_logs(self, server_name: str):
        proc = self.process
        if not proc or not proc.stdout:
            return

        try:
            for line in proc.stdout:
                clean = line.rstrip()
                if clean:
                    self.on_log(clean)
                    self._parse_player_events(clean)
        finally:
            code = proc.wait()
            self.connected_players.clear()
            self._notify_players()
            self.on_log(f"\n[DETENIDO] El servidor ({server_name}) finalizó (código {code}).")
            if self.on_stopped:
                self.on_stopped(server_name, code)

    def send_command(self, command: str):
        """Envía un comando directamente al stdin del proceso del servidor."""
        if not self.is_running or not self.process or not self.process.stdin:
            self.on_log("[AVISO] No hay ningún servidor activo para recibir comandos.")
            return
        try:
            self.process.stdin.write(command.strip() + "\n")
            self.process.stdin.flush()
            self.on_log(f"> [COMANDO ENVIADO]: {command.strip()}")
        except Exception as e:
            self.on_log(f"[ERROR] No se pudo enviar el comando: {e}")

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