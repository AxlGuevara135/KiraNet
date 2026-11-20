import subprocess
from abc import ABC, abstractmethod
from pathlib import Path

class BaseGameServer(ABC):
    def __init__(self, server_dir: str):
        self.server_dir = Path(server_dir)
        self.server_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def get_available_versions(self) -> list[str]:
        pass

    @abstractmethod
    def download_server(self, version: str) -> Path:
        pass

    @abstractmethod
    def apply_config(self, config: dict) -> None:
        pass

    @abstractmethod
    def start_server(self) -> subprocess.Popen:
        """Inicia el servidor configurado y retorna el proceso activo."""
        pass