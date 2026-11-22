import json
import re
from pathlib import Path

SERVERS_ROOT = Path("test_servers")

GAME_SLUGS = {
    "Minecraft (PaperMC)": "minecraft",
    "Project Zomboid": "project_zomboid",
    "Valheim": "valheim",
    "Terraria": "terraria",
    "7 Days to Die": "7_days_to_die",
    "Left 4 Dead 2": "left_4_dead_2",
    "Don't Starve Together": "dont_starve_together",
}


class ServerStore:
    """Gestiona la persistencia de metadatos y el escaneo de servidores guardados en disco."""

    def __init__(self, root_dir: Path = SERVERS_ROOT):
        self.root_dir = root_dir

    @staticmethod
    def sanitize_folder_name(name: str) -> str:
        clean = re.sub(r'[<>:"/\\|?*]', "", name).strip()
        clean = re.sub(r"\s+", "_", clean)
        return clean or "Mi_Servidor"

    @staticmethod
    def _slugify_game_name(game_name: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", str(game_name).strip().lower()).strip("_")
        return slug or "servidor_juego"

    def build_default_path(self, game_name: str, server_name: str) -> str:
        game_slug = GAME_SLUGS.get(game_name) or self._slugify_game_name(game_name)
        folder = self.sanitize_folder_name(server_name)
        return f"{self.root_dir.as_posix()}/{game_slug}/{folder}"

    @staticmethod
    def save_metadata(server_dir: str | Path, meta: dict):
        meta_path = Path(server_dir) / "kiranet_meta.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps(meta, indent=4, ensure_ascii=False), encoding="utf-8")

    def list_saved_servers(self) -> dict[str, dict]:
        """Escanea la carpeta raíz y devuelve un diccionario {etiqueta_ui: info_servidor}."""
        saved_map: dict[str, dict] = {}
        if not self.root_dir.exists():
            return saved_map

        for game_dir in sorted(self.root_dir.iterdir()):
            if not game_dir.is_dir():
                continue
            for srv_dir in sorted(game_dir.iterdir()):
                if not srv_dir.is_dir():
                    continue

                meta_file = srv_dir / "kiranet_meta.json"
                game_name = None
                server_title = srv_dir.name
                version = "N/A"
                port = 25565

                if meta_file.exists():
                    try:
                        data = json.loads(meta_file.read_text(encoding="utf-8"))
                        game_name = data.get("game")
                        server_title = data.get("name", srv_dir.name)
                        version = data.get("version", "N/A")
                        port = data.get("port", 25565)
                    except Exception:
                        pass

                if not game_name:
                    if (srv_dir / "server.jar").exists():
                        game_name = "Minecraft (PaperMC)"
                    elif (srv_dir / "StartServer_Custom.bat").exists():
                        game_name = "Project Zomboid"
                    elif (srv_dir / "start_valheim_custom.bat").exists():
                        game_name = "Valheim"
                    elif (srv_dir / "TerrariaServer.exe").exists():
                        game_name = "Terraria"

                if game_name:
                    label = f"[{game_name.split()[0]}] {server_title} ({srv_dir.name})"
                    saved_map[label] = {
                        "game": game_name,
                        "name": server_title,
                        "version": version,
                        "port": port,
                        "path": str(srv_dir.as_posix()),
                    }

        return saved_map