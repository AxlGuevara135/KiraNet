import os
from tkinter import messagebox
from typing import Callable
import customtkinter as ctk

from core.mod_manager import ModManager
from core.server_store import ServerStore
from games.minecraft_server import MinecraftServerManager
from games.steam_server import SteamGameServer
from ui.dialogs.mods_dialog import ModsManagerDialog
from ui.theme import GAME_THEMES, NV_STYLE


class InstalledServersView(ctk.CTkFrame):
    """Vista dedicada que muestra la lista de servidores instalados y permite gestionarlos."""

    def __init__(
        self,
        master,
        store: ServerStore,
        on_back_welcome: Callable[[], None],
        on_log: Callable[[str], None],
        on_launch_server: Callable[[object, str, str, int, str, str], None],
        on_configure_server: Callable[[dict], None] | None = None,
        **kwargs,
    ):
        self.on_configure_server = on_configure_server

        super().__init__(
            master,
            fg_color=NV_STYLE["bg_root"],
            corner_radius=0,
            **kwargs,
        )
        self.store = store
        self.on_back_welcome = on_back_welcome
        self.on_log = on_log
        self.on_launch_server = on_launch_server

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_scroll_area()
        self.refresh_servers()

    @staticmethod
    def _can_manage_mods(game_name: str, server_path: str) -> bool:
        """Permite mods solo en motores de mods de Minecraft y demás juegos soportados (no PaperMC)."""
        if game_name == "Minecraft (PaperMC)":
            return False
        support = ModManager.get_support_info(game_name)
        return support.get("type") != "unsupported"

    def _build_header(self):
        header = ctk.CTkFrame(
            self,
            fg_color=NV_STYLE["bg_surface"],
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        header.grid(row=0, column=0, padx=28, pady=(24, 14), sticky="ew")

        top_row = ctk.CTkFrame(header, fg_color="transparent")
        top_row.pack(fill="x", padx=22, pady=(16, 12))

        ctk.CTkButton(
            top_row,
            text="← VOLVER AL INICIO",
            width=145,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=self.on_back_welcome,
        ).pack(side="left")

        ctk.CTkButton(
            top_row,
            text="↻ ACTUALIZAR LISTA",
            width=145,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=self.refresh_servers,
        ).pack(side="right")

        title_row = ctk.CTkFrame(header, fg_color="transparent")
        title_row.pack(fill="x", padx=22, pady=(0, 16))

        self.count_title_lbl = ctk.CTkLabel(
            title_row,
            text="Servidores Instalados",
            font=("Segoe UI", 26, "bold"),
            text_color=NV_STYLE["text_primary"],
        )
        self.count_title_lbl.pack(anchor="w")

        self.count_lbl = ctk.CTkLabel(
            title_row,
            text="0 servidores detectados",
            font=("Segoe UI", 12),
            text_color=NV_STYLE["text_secondary"],
        )
        self.count_lbl.pack(anchor="w", pady=(2, 0))

    def _build_scroll_area(self):
        self.scroll_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=NV_STYLE["bg_surface"],
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.scroll_frame.grid(row=1, column=0, padx=28, pady=(0, 24), sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)

    def refresh_servers(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        servers_map = self.store.list_saved_servers()
        entries = list(servers_map.values())
        self.count_lbl.configure(
            text=f"{len(entries)} {'servidor instalado' if len(entries) == 1 else 'servidores instalados'}"
        )

        if not entries:
            empty_card = ctk.CTkFrame(
                self.scroll_frame,
                fg_color="#161616",
                corner_radius=NV_STYLE["radius_control"],
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
            )
            empty_card.pack(fill="x", padx=16, pady=24)

            ctk.CTkLabel(
                empty_card,
                text="Aún no hay servidores instalados en KiraNet",
                font=("Segoe UI", 16, "bold"),
                text_color=NV_STYLE["text_primary"],
            ).pack(pady=(22, 6))

            ctk.CTkLabel(
                empty_card,
                text="Crea un servidor nuevo desde el gestor para verlo listado aquí.",
                font=("Segoe UI", 12),
                text_color=NV_STYLE["text_secondary"],
            ).pack(pady=(0, 22))
            return

        for idx, info in enumerate(entries):
            self._add_server_card(info, idx)

    def _add_server_card(self, info: dict, idx: int):
        game_name = info.get("game", "Servidor")
        server_name = info.get("name", "Servidor KiraNet")
        server_path = info.get("path", "")
        port = int(info.get("port", 25565))
        ram_gb = info.get("ram_gb")
        version = info.get("version", "")

        theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        accent = theme.get("accent", "#76B900")
        primary = theme.get("primary", "#4C9A2A")
        hover = theme.get("hover", "#3B7A20")

        card = ctk.CTkFrame(
            self.scroll_frame,
            fg_color="#161616",
            corner_radius=NV_STYLE["radius_control"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        card.pack(fill="x", padx=14, pady=(14 if idx == 0 else 6, 6))
        card.grid_columnconfigure(0, weight=1)

        info_col = ctk.CTkFrame(card, fg_color="transparent")
        info_col.grid(row=0, column=0, padx=16, pady=14, sticky="ew")

        top_line = ctk.CTkFrame(info_col, fg_color="transparent")
        top_line.pack(fill="x")

        ctk.CTkLabel(
            top_line,
            text=server_name,
            font=("Segoe UI", 17, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(side="left")

        ctk.CTkLabel(
            top_line,
            text=f"  •  {game_name}",
            font=("Segoe UI", 13, "bold"),
            text_color=accent,
        ).pack(side="left")

        meta_parts = [f"Puerto: {port}"]
        if ram_gb:
            meta_parts.append(f"RAM: {ram_gb} GB")
        if version:
            meta_parts.append(f"Versión: {version}")

        ctk.CTkLabel(
            info_col,
            text="  |  ".join(meta_parts),
            font=("Consolas", 11),
            text_color=NV_STYLE["text_secondary"],
        ).pack(anchor="w", pady=(3, 2))

        ctk.CTkLabel(
            info_col,
            text=server_path,
            font=("Consolas", 11),
            text_color="#94A3B8",
        ).pack(anchor="w")

        actions_col = ctk.CTkFrame(card, fg_color="transparent")
        actions_col.grid(row=0, column=1, padx=16, pady=14, sticky="e")

        ctk.CTkButton(
            actions_col,
            text="▶ INICIAR",
            width=105,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=primary,
            hover_color=hover,
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=lambda d=info: self._launch_item(d),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions_col,
            text="⚙ CONFIGURAR",
            width=118,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C1D95",
            hover_color="#5B21B6",
            text_color="#FFFFFF",
            font=("Segoe UI", 11, "bold"),
            command=lambda d=info: self._configure_item(d),
        ).pack(side="left", padx=(0, 8))

        mods_enabled = self._can_manage_mods(game_name, server_path)
        ctk.CTkButton(
            actions_col,
            text="🧩 MODS" if mods_enabled else "🚫 MODS",
            width=92,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#3B0764" if mods_enabled else "#222222",
            hover_color="#4C1D95" if mods_enabled else "#222222",
            border_width=1,
            border_color="#6D28D9" if mods_enabled else "#3A3A3A",
            text_color="#FFFFFF" if mods_enabled else "#7A7A7A",
            font=("Segoe UI", 11, "bold"),
            state="normal" if mods_enabled else "disabled",
            command=lambda d=info: self._open_mods_item(d),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions_col,
            text="📁 CARPETA",
            width=100,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=lambda p=server_path: self._open_folder(p),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions_col,
            text="🗑 ELIMINAR",
            width=100,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#7F1D1D",
            hover_color="#991B1B",
            text_color="#FFFFFF",
            font=("Segoe UI", 11, "bold"),
            command=lambda p=server_path: self._delete_server(p),
        ).pack(side="left")

    def _open_mods_item(self, info: dict):
        game_name = info.get("game", "Minecraft (PaperMC)")
        server_path = info.get("path", "")
        if not self._can_manage_mods(game_name, server_path):
            messagebox.showinfo(
                "Mods no disponibles",
                "Minecraft (PaperMC) no admite mods del lado del servidor (usa plugins). "
                "Usa un servidor de Minecraft (Fabric), Forge o NeoForge para gestionar mods.",
                parent=self.winfo_toplevel(),
            )
            return

        ModsManagerDialog(
            self.winfo_toplevel(),
            game_name=game_name,
            server_dir=server_path,
            on_log=self.on_log,
        )

    def _configure_item(self, info: dict):
        if self.on_configure_server:
            self.on_configure_server(info)

    def _open_folder(self, path_str: str):
        if not path_str:
            return
        abs_path = os.path.abspath(path_str)
        os.makedirs(abs_path, exist_ok=True)
        os.startfile(abs_path)

    def _delete_server(self, path_str: str):
        if not path_str:
            return

        abs_path = os.path.abspath(path_str)
        confirm = messagebox.askyesno(
            "Eliminar servidor",
            "¿Seguro que deseas eliminar este servidor y todos sus archivos en disco?\n\n"
            f"Ruta:\n{abs_path}\n\n"
            "Esta acción no se puede deshacer.",
            icon="warning",
        )
        if not confirm:
            return

        try:
            ok, detail = self.store.delete_server(abs_path)
            if ok:
                self.on_log(f"[BIBLIOTECA] Servidor eliminado: {detail}")
            else:
                self.on_log(f"[AVISO] No se eliminó el servidor: {detail}")
                messagebox.showwarning("No se pudo eliminar", detail)
        except Exception as e:
            self.on_log(f"[ERROR] No se pudo eliminar '{abs_path}': {e}")
            messagebox.showerror("Error al eliminar", str(e))

        self.refresh_servers()

    def _launch_item(self, info: dict):
        game_name = info.get("game", "Minecraft (PaperMC)")
        server_name = info.get("name", "Servidor KiraNet")
        target_dir = info.get("path", "")
        port = int(info.get("port", 25565))

        server = (
            MinecraftServerManager(server_dir=target_dir, game_name=game_name, log_callback=self.on_log)
            if MinecraftServerManager.is_minecraft_engine(game_name)
            else SteamGameServer(server_dir=target_dir, game_name=game_name, log_callback=self.on_log)
        )
        self.on_launch_server(server, game_name, server_name, port, "0.0.0.0", "")