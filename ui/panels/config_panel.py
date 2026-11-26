import ctypes
import os
import re
import socket
import threading
import webbrowser
from tkinter import filedialog, messagebox
from typing import Callable
import customtkinter as ctk
from PIL import Image

from core.game_configs import write_game_config
from core.server_store import ServerStore
from games.minecraft_server import MinecraftServerManager
from games.steam_server import SteamGameServer
from ui.dialogs.mods_dialog import ModsManagerDialog
from ui.dialogs.status_modal import KiraNetAlertModal
from ui.theme import DEFAULT_PORTS, GAME_ICONS, GAME_THEMES, NV_STYLE
from utils.zerotier_manager import ZeroTierManager


class ConfigPanel(ctk.CTkScrollableFrame):
    """Panel de configuración con diseño limpio tipo NVIDIA Broadcast e íconos por sección."""

    def __init__(
        self,
        master,
        store: ServerStore,
        on_back_welcome: Callable[[], None],
        on_log: Callable[[str], None],
        on_theme_changed: Callable[[str, str], None],
        on_launch_requested: Callable[[object, str, str, int, str, str], None],
        on_progress: Callable[[float, str], None] | None = None,
        on_open_advanced_config: Callable[[dict], None] | None = None,
        **kwargs,
    ):
        super().__init__(
            master,
            corner_radius=NV_STYLE["radius_card"],
            fg_color=NV_STYLE["bg_surface"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            **kwargs,
        )
        self.store = store
        self.on_back_welcome = on_back_welcome
        self.on_log = on_log
        self.on_theme_changed = on_theme_changed
        self.on_launch_requested = on_launch_requested
        self.on_progress = on_progress
        self.on_open_advanced_config = on_open_advanced_config

        self.saved_servers_map: dict[str, dict] = {}
        self.pending_advanced_config: dict[str, str] = {}
        self._custom_dir_selected = False
        self._current_theme_game = ""
        self.current_zt_ip = ""
        self.current_invite_code = ""

        self.system_ram_gb = self._detect_system_ram_gb()
        # Deja al menos 4 GB (o 45%) libres para Windows y el cliente del juego
        self.recommended_ram_gb = max(2, min(self.system_ram_gb - 4, int(self.system_ram_gb * 0.55)))
        self._syncing_ram = False

        self._build_ui()
        self._on_game_change("Minecraft Java")
        self.refresh_saved_servers()

    @staticmethod
    def _is_minecraft_selection(selected_game: str) -> bool:
        return selected_game == "Minecraft Java" or selected_game.startswith("Minecraft (")

    def _effective_game_name(self, selected_game: str | None = None) -> str:
        game = selected_game or self.game_menu.get()
        if game == "Minecraft Java":
            engine = self.mc_engine_menu.get() if hasattr(self, "mc_engine_menu") else "PaperMC"
            return f"Minecraft ({engine})"
        if game.startswith("Minecraft ("):
            return game
        return game

    @staticmethod
    def _supports_mods_for_game(game_name: str) -> bool:
        """Solo permite mods de Minecraft en motores con soporte de mods (no PaperMC)."""
        if game_name == "Minecraft (PaperMC)":
            return False
        return True

    def _sync_mods_button_state(self, game_name: str):
        if not hasattr(self, "mods_btn"):
            return
        if game_name == "Minecraft (PaperMC)":
            self.mods_btn.configure(
                state="disabled",
                text="🚫  MODS NO DISPONIBLES EN PAPERMC",
                fg_color="#222222",
                hover_color="#222222",
                border_color="#3A3A3A",
            )
        else:
            self.mods_btn.configure(
                state="normal",
                text="🧩  GESTIONAR MODS / PLUGINS",
                fg_color="#3B0764",
                hover_color="#4C1D95",
                border_color="#6D28D9",
            )

    def _emit_progress(self, value: float, status: str):
        if self.on_progress:
            self.on_progress(max(0.0, min(1.0, float(value))), status)

    def _add_divider(self):
        div = ctk.CTkFrame(self, height=1, fg_color="#2C2C2C", corner_radius=0)
        div.pack(fill="x", padx=20, pady=12)

    def _build_ui(self):
        # ---------------- CABECERA LIMPIA ESTILO NVIDIA ----------------
        nav_bar = ctk.CTkFrame(self, fg_color="transparent")
        nav_bar.pack(fill="x", padx=20, pady=(14, 4))

        ctk.CTkButton(
            nav_bar,
            text="← INICIO",
            width=82,
            height=26,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=self.on_back_welcome,
        ).pack(side="left")

        self.hero_badge_lbl = ctk.CTkLabel(
            nav_bar,
            text="⚡ DEDICATED SERVER STUDIO",
            font=("Segoe UI", 11, "bold"),
            text_color="#76B900",
        )
        self.hero_badge_lbl.pack(side="right")

        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(6, 10))

        title_col = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_col.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            title_col,
            text="KiraNet Control Center",
            font=("Segoe UI", 24, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Crea, configura y despliega tu propio servidor multijugador en cuestión de segundos!",
            text_color=NV_STYLE["text_secondary"],
            font=("Segoe UI", 12),
            justify="left",
        ).pack(pady=(2, 0), anchor="w")

        self.icon_box = ctk.CTkFrame(
            header_frame,
            width=68,
            height=68,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#141414",
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.icon_box.pack(side="right", padx=(10, 0))
        self.icon_box.pack_propagate(False)

        self.game_icon_label = ctk.CTkLabel(self.icon_box, text="", text_color="#76B900")
        self.game_icon_label.place(relx=0.5, rely=0.5, anchor="center")

        self._add_divider()

        # ---------------- BIBLIOTECA DE SERVIDORES GUARDADOS ----------------
        self.sec_saved_lbl = ctk.CTkLabel(
            self,
            text="📚  SERVIDORES GUARDADOS",
            font=("Segoe UI", 12, "bold"),
            text_color="#76B900",
        )
        self.sec_saved_lbl.pack(anchor="w", padx=20, pady=(0, 6))

        saved_row = ctk.CTkFrame(self, fg_color="transparent")
        saved_row.pack(fill="x", padx=20, pady=(0, 4))

        self.saved_servers_menu = ctk.CTkOptionMenu(
            saved_row,
            values=["Sin servidores guardados aún"],
            width=312,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            button_color="#333333",
            button_hover_color="#444444",
            text_color=NV_STYLE["text_primary"],
            command=self._on_saved_server_select,
        )
        self.saved_servers_menu.pack(side="left", padx=(0, 6))

        self.launch_saved_btn = ctk.CTkButton(
            saved_row,
            text="▶ INICIAR",
            width=95,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C9A2A",
            hover_color="#3B7A20",
            font=("Segoe UI", 12, "bold"),
            state="disabled",
            command=self._start_selected_saved_server,
        )
        self.launch_saved_btn.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            saved_row,
            text="↻",
            width=36,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            font=("Segoe UI", 14, "bold"),
            command=self.refresh_saved_servers,
        ).pack(side="left")

        self.delete_saved_btn = ctk.CTkButton(
            saved_row,
            text="🗑",
            width=36,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#7F1D1D",
            hover_color="#991B1B",
            text_color="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
            state="disabled",
            command=self._delete_selected_saved_server,
        )
        self.delete_saved_btn.pack(side="left", padx=(6, 0))

        self._add_divider()

        # ---------------- SECCIÓN: PERFIL DE JUEGO Y PARÁMETROS ----------------
        self.sec_game_lbl = ctk.CTkLabel(
            self,
            text="🎮  PERFIL DEL SERVIDOR",
            font=("Segoe UI", 12, "bold"),
            text_color="#76B900",
        )
        self.sec_game_lbl.pack(anchor="w", padx=20, pady=(0, 6))

        game_row = ctk.CTkFrame(self, fg_color="transparent")
        game_row.pack(fill="x", padx=20, pady=(0, 12))

        self.game_menu = ctk.CTkOptionMenu(
            game_row,
            values=[
                "Minecraft Java",
                "Project Zomboid",
                "Valheim",
                "Terraria",
                "7 Days to Die",
                "Left 4 Dead 2",
                "Don't Starve Together",
                "Squad",
                "Arma III",
                "ARK",
                "DayZ",
                "Rust",
                "Conan",
                "The Forest",
                "Sons of the Forest",
            ],
            width=290,
            height=40,
            corner_radius=NV_STYLE["radius_control"],
            font=("Segoe UI", 14, "bold"),
            dropdown_font=("Segoe UI", 13),
            command=self._on_game_change,
        )
        self.game_menu.pack(side="left")

        self.mc_engine_frame = ctk.CTkFrame(game_row, fg_color="transparent")
        ctk.CTkLabel(
            self.mc_engine_frame,
            text="Motor:",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_secondary"],
        ).pack(side="left", padx=(14, 6))

        self.mc_engine_menu = ctk.CTkOptionMenu(
            self.mc_engine_frame,
            values=["PaperMC", "Fabric", "Forge", "NeoForge"],
            width=145,
            height=40,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            button_color="#333333",
            font=("Segoe UI", 13, "bold"),
            command=self._on_mc_engine_change,
        )
        self.mc_engine_menu.set("PaperMC")
        self.mc_engine_menu.pack(side="left")

        # Carpeta
        ctk.CTkLabel(
            self,
            text="📁  Directorio de instalación",
            font=("Segoe UI", 13, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w", padx=20)
        ctk.CTkLabel(
            self,
            text="Ruta local donde se descargarán los binarios y mundos",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        ).pack(anchor="w", padx=20, pady=(0, 4))

        dir_frame = ctk.CTkFrame(self, fg_color="transparent")
        dir_frame.pack(fill="x", padx=20, pady=(0, 12))

        self.dir_entry = ctk.CTkEntry(
            dir_frame,
            width=395,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.dir_entry.insert(0, "test_servers/minecraft/Servidor_KiraNet")
        self.dir_entry.pack(side="left", padx=(0, 8))

        self.browse_btn = ctk.CTkButton(
            dir_frame,
            text="📂 Examinar",
            width=95,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            command=self._browse_folder,
        )
        self.browse_btn.pack(side="left")

        # Versión y Nombre
        meta_frame = ctk.CTkFrame(self, fg_color="transparent")
        meta_frame.pack(fill="x", padx=20, pady=(0, 12))

        v_col = ctk.CTkFrame(meta_frame, fg_color="transparent")
        v_col.pack(side="left", padx=(0, 15))
        ctk.CTkLabel(
            v_col,
            text="🏷️  Versión / Rama",
            font=("Segoe UI", 13, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w")
        self.version_menu = ctk.CTkOptionMenu(
            v_col,
            values=["Cargando..."],
            width=170,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            button_color="#333333",
        )
        self.version_menu.pack(pady=(4, 0))

        n_col = ctk.CTkFrame(meta_frame, fg_color="transparent")
        n_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            n_col,
            text="✏️  Nombre visible del servidor",
            font=("Segoe UI", 13, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w")
        self.motd_entry = ctk.CTkEntry(
            n_col,
            width=310,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.motd_entry.insert(0, "Servidor KiraNet")
        self.motd_entry.pack(pady=(4, 0), anchor="w")
        self.motd_entry.bind("<KeyRelease>", lambda _e: self._sync_server_folder_path())

        # RAM Slider + Comando en vivo sincronizado
        ram_header = ctk.CTkFrame(self, fg_color="transparent")
        ram_header.pack(fill="x", padx=20)
        ctk.CTkLabel(
            ram_header,
            text=f"🧠  Memoria RAM (PC: {self.system_ram_gb} GB | Recomendado: {self.recommended_ram_gb} GB)",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(side="left")

        self.ram_value_lbl = ctk.CTkLabel(
            ram_header,
            text=f"{self.recommended_ram_gb} GB (Recomendado)",
            font=("Consolas", 12, "bold"),
            text_color="#76B900",
        )
        self.ram_value_lbl.pack(side="right", padx=(0, 20))

        max_slider_gb = max(4, self.system_ram_gb - 2)
        self.ram_slider = ctk.CTkSlider(
            self,
            from_=2,
            to=max_slider_gb,
            number_of_steps=max(1, max_slider_gb - 2),
            width=500,
            height=16,
            command=self._on_ram_slider_change,
        )
        self.ram_slider.set(self.recommended_ram_gb)
        self.ram_slider.pack(padx=20, pady=(6, 6), anchor="w")
        self._disable_slider_scroll(self.ram_slider)

        # Campo editable de comando JVM/RAM sincronizado en tiempo real
        ram_cmd_row = ctk.CTkFrame(self, fg_color="transparent")
        ram_cmd_row.pack(fill="x", padx=20, pady=(0, 4))

        ctk.CTkLabel(
            ram_cmd_row,
            text="Argumentos RAM:",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        ).pack(side="left", padx=(0, 8))

        self.ram_args_entry = ctk.CTkEntry(
            ram_cmd_row,
            width=265,
            height=28,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            font=("Consolas", 12),
        )
        self.ram_args_entry.insert(
            0, f"-Xms{self.recommended_ram_gb}G -Xmx{self.recommended_ram_gb}G"
        )
        self.ram_args_entry.pack(side="left", padx=(0, 6))
        self.ram_args_entry.bind("<KeyRelease>", self._on_ram_args_typed)

        ctk.CTkButton(
            ram_cmd_row,
            text="Usar Recomendado",
            width=120,
            height=28,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            font=("Segoe UI", 11),
            command=self._reset_recommended_ram,
        ).pack(side="left")

        self._add_divider()

        # ---------------- SECCIÓN: RED P2P Y ZEROTIER ----------------
        self.net_title_lbl = ctk.CTkLabel(
            self,
            text="🌐  RED P2P Y CONEXIÓN (ZEROTIER ONE)",
            font=("Segoe UI", 12, "bold"),
            text_color="#76B900",
        )
        self.net_title_lbl.pack(anchor="w", padx=20, pady=(0, 6))

        self.net_frame = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.net_frame.pack(fill="x", padx=20, pady=(0, 4))

        # --- FILA SUPERIOR: IP + BOTÓN IP LOCAL | PUERTO | MÁX. JUGADORES ---
        top_net_row = ctk.CTkFrame(self.net_frame, fg_color="transparent")
        top_net_row.pack(fill="x", padx=14, pady=(12, 10))
        top_net_row.grid_columnconfigure(0, weight=3)
        top_net_row.grid_columnconfigure(1, weight=1)
        top_net_row.grid_columnconfigure(2, weight=1)

        # Columna 1: IP del servidor + botón IP Local integrados
        ip_col = ctk.CTkFrame(top_net_row, fg_color="transparent")
        ip_col.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        ctk.CTkLabel(
            ip_col,
            text="📡  IP del servidor",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w", pady=(0, 4))

        ip_input_row = ctk.CTkFrame(ip_col, fg_color="transparent")
        ip_input_row.pack(fill="x")

        self.ip_entry = ctk.CTkEntry(
            ip_input_row,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.ip_entry.insert(0, "0.0.0.0")
        self.ip_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkButton(
            ip_input_row,
            text="🔍 IP Local",
            width=86,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=self._detect_local_ip,
        ).pack(side="left")

        # Columna 2: Puerto
        port_col = ctk.CTkFrame(top_net_row, fg_color="transparent")
        port_col.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        ctk.CTkLabel(
            port_col,
            text="🔌  Puerto",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w", pady=(0, 4))

        self.port_entry = ctk.CTkEntry(
            port_col,
            width=95,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.port_entry.insert(0, "25565")
        self.port_entry.pack(fill="x")

        # Columna 3: Máx. Jugadores
        players_col = ctk.CTkFrame(top_net_row, fg_color="transparent")
        players_col.grid(row=0, column=2, sticky="ew")

        ctk.CTkLabel(
            players_col,
            text="👥  Jugadores",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(anchor="w", pady=(0, 4))

        self.players_entry = ctk.CTkEntry(
            players_col,
            width=85,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.players_entry.insert(0, "10")
        self.players_entry.pack(fill="x")

        # --- SEPARADOR INTERNO SUTIL ---
        ctk.CTkFrame(self.net_frame, height=1, fg_color="#262626", corner_radius=0).pack(
            fill="x", padx=14, pady=(2, 10)
        )

        # --- SECCIÓN INFERIOR: ZEROTIER ONE P2P ---
        zt_header = ctk.CTkFrame(self.net_frame, fg_color="transparent")
        zt_header.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkLabel(
            zt_header,
            text="🔗  Red Virtual P2P (ZeroTier)",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            zt_header,
            text="➕ Crear Red Gratis ↗",
            width=165,
            height=26,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=self._open_zerotier_portal,
        ).pack(side="right")

        zt_inputs_row = ctk.CTkFrame(self.net_frame, fg_color="transparent")
        zt_inputs_row.pack(fill="x", padx=14, pady=(0, 8))
        zt_inputs_row.grid_columnconfigure((0, 1), weight=1)

        self.zt_net_entry = ctk.CTkEntry(
            zt_inputs_row,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            placeholder_text="Network ID (16 caracteres)",
        )
        self.zt_net_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.zt_token_entry = ctk.CTkEntry(
            zt_inputs_row,
            height=34,
            show="*",
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            placeholder_text="API Token (Opcional)",
        )
        self.zt_token_entry.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.connect_zt_btn = ctk.CTkButton(
            self.net_frame,
            text="⚡  Conectar ZeroTier y Asignar IP Virtual",
            height=36,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color="#4A4A4A",
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 12, "bold"),
            command=self._connect_zerotier_host,
        )
        self.connect_zt_btn.pack(fill="x", padx=14, pady=(0, 12))

        self._add_divider()

        # ---------------- SECCIÓN: REGLAS DEL JUEGO ----------------
        self.sec_rules_lbl = ctk.CTkLabel(
            self,
            text="⚙️  REGLAS Y MODO DE JUEGO",
            font=("Segoe UI", 12, "bold"),
            text_color="#76B900",
        )
        self.sec_rules_lbl.pack(anchor="w", padx=20, pady=(0, 6))

        self.dynamic_frame = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.dynamic_frame.pack(fill="x", padx=20, pady=(0, 14))

        self.mc_diff_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="⚔️  Dificultad",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        )
        self.diff_menu = ctk.CTkOptionMenu(
            self.dynamic_frame,
            values=["peaceful", "easy", "normal", "hard"],
            width=180,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            button_color="#333333",
        )
        self.diff_menu.set("normal")

        self.mc_mode_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="🧭  Modo de juego",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        )
        self.mode_menu = ctk.CTkOptionMenu(
            self.dynamic_frame,
            values=["survival", "creative", "adventure"],
            width=180,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            button_color="#333333",
        )
        self.mode_menu.set("survival")

        self.online_switch = ctk.CTkSwitch(
            self.dynamic_frame,
            text="🛡️ Verificar cuentas oficiales (online-mode)",
            font=("Segoe UI", 13),
            text_color=NV_STYLE["text_primary"],
        )
        self.online_switch.select()

        self.steam_pass_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="🔑  Contraseña del servidor / Admin (mín. 5 caracteres)",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        )
        self.steam_pass_entry = ctk.CTkEntry(
            self.dynamic_frame,
            width=320,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            placeholder_text="Ej. clave123",
        )

        # ---------------- BOTONES DE ACCIÓN FINALES ----------------
        self.mods_btn = ctk.CTkButton(
            self,
            text="🧩  GESTIONAR MODS / PLUGINS",
            height=38,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#3B0764",
            hover_color="#4C1D95",
            border_width=1,
            border_color="#6D28D9",
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=self._open_mods_dialog,
        )
        self.mods_btn.pack(padx=20, pady=(4, 8), fill="x")

        self.advanced_cfg_btn = ctk.CTkButton(
            self,
            text="⚙️  CONFIGURACIÓN AVANZADA DEL SERVIDOR",
            height=38,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color="#4A4A4A",
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 12, "bold"),
            command=self._open_advanced_config_view,
        )
        self.advanced_cfg_btn.pack(padx=20, pady=(0, 8), fill="x")

        self.create_btn = ctk.CTkButton(
            self,
            text="🚀  DESCARGAR, CONFIGURAR Y EJECUTAR",
            height=44,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C9A2A",
            hover_color="#3B7A20",
            text_color="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
            command=self._start_creation,
        )
        self.create_btn.pack(padx=20, pady=(0, 8), fill="x")

        ctk.CTkButton(
            self,
            text="📁  Abrir Carpeta del Servidor",
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 12),
            command=self.open_target_folder,
        ).pack(padx=20, pady=(0, 16), fill="x")

    # ---------------- MODS Y CONFIGURACIÓN AVANZADA ----------------

    def _current_mc_version(self) -> str:
        raw_ver = self.version_menu.get().strip() if hasattr(self, "version_menu") else ""
        if raw_ver and raw_ver not in ("Cargando...", "N/A"):
            return raw_ver
        saved_info = self.saved_servers_map.get(self.saved_servers_menu.get()) if hasattr(self, "saved_servers_menu") else None
        if saved_info:
            saved_ver = str(saved_info.get("version") or "").strip()
            if saved_ver and saved_ver not in ("Cargando...", "N/A"):
                return saved_ver
        return ""

    def _open_mods_dialog(self):
        effective_game = self._effective_game_name()
        if not self._supports_mods_for_game(effective_game):
            messagebox.showinfo(
                "Mods no disponibles",
                "Minecraft (PaperMC) no admite mods del lado del servidor (usa plugins). "
                "Cambia el motor a Fabric, Forge o NeoForge para gestionar mods.",
                parent=self.winfo_toplevel(),
            )
            return

        server_name = self.motd_entry.get().strip() or "Servidor KiraNet"
        target_dir = self.dir_entry.get().strip() or self.store.build_default_path(effective_game, server_name)
        mc_ver = self._current_mc_version() if MinecraftServerManager.is_minecraft_engine(effective_game) else ""
        ModsManagerDialog(
            self.winfo_toplevel(),
            game_name=effective_game,
            server_dir=target_dir,
            on_log=self.on_log,
            mc_version=mc_ver,
        )

    def _build_draft_config(self) -> dict:
        effective_game = self._effective_game_name()
        server_name = self.motd_entry.get().strip() or "Servidor KiraNet"
        port_text = self.port_entry.get().strip() or DEFAULT_PORTS.get(effective_game, "25565")
        players_text = self.players_entry.get().strip() or "10"

        draft: dict[str, str] = {
            "motd": server_name,
            "port": port_text,
            "max_players": players_text,
        }
        if MinecraftServerManager.is_minecraft_engine(effective_game):
            draft["difficulty"] = self.diff_menu.get()
            draft["gamemode"] = self.mode_menu.get()
            draft["online_mode"] = "true" if self.online_switch.get() else "false"
        else:
            pwd = self.steam_pass_entry.get().strip()
            if pwd:
                draft["password"] = pwd
                draft["admin_password"] = pwd
                draft["rcon_password"] = pwd
                draft["telnet_password"] = pwd

        draft.update(self.pending_advanced_config)
        return draft

    def _open_advanced_config_view(self):
        if not self.on_open_advanced_config:
            return
        effective_game = self._effective_game_name()
        server_name = self.motd_entry.get().strip() or "Servidor KiraNet"
        target_dir = self.dir_entry.get().strip() or self.store.build_default_path(effective_game, server_name)
        port_val = int(self.port_entry.get().strip() or DEFAULT_PORTS.get(effective_game, "25565"))

        info = {
            "game": effective_game,
            "name": server_name,
            "path": target_dir,
            "port": port_val,
            **self._build_draft_config(),
        }
        self.on_open_advanced_config(info)

    def apply_advanced_overrides(self, saved_values: dict[str, str]):
        """Sincroniza los cambios realizados en la vista de configuración avanzada."""
        self.pending_advanced_config = dict(saved_values)

        if saved_values.get("motd"):
            self.motd_entry.delete(0, "end")
            self.motd_entry.insert(0, saved_values["motd"])

        if saved_values.get("port"):
            self.port_entry.delete(0, "end")
            self.port_entry.insert(0, str(saved_values["port"]))

        if saved_values.get("max_players"):
            self.players_entry.delete(0, "end")
            self.players_entry.insert(0, str(saved_values["max_players"]))

        effective_game = self._effective_game_name()
        if MinecraftServerManager.is_minecraft_engine(effective_game):
            if saved_values.get("difficulty"):
                self.diff_menu.set(saved_values["difficulty"])
            if saved_values.get("gamemode") in ("survival", "creative", "adventure"):
                self.mode_menu.set(saved_values["gamemode"])
            if "online_mode" in saved_values:
                if saved_values["online_mode"].lower() == "true":
                    self.online_switch.select()
                else:
                    self.online_switch.deselect()
        else:
            if saved_values.get("password"):
                self.steam_pass_entry.delete(0, "end")
                self.steam_pass_entry.insert(0, saved_values["password"])

    # ---------------- ZEROTIER ----------------

    def _open_zerotier_portal(self):
        webbrowser.open("https://my.zerotier.com")
        messagebox.showinfo(
            "Crear Red Virtual en ZeroTier (Gratis)",
            "Se abrió ZeroTier Central en tu navegador:\n\n"
            "1. Inicia sesión (puedes usar tu cuenta de Google en un clic).\n"
            "2. Presiona el botón azul 'Create A Network'.\n"
            "3. Entra a la red creada y copia el 'Network ID' (16 caracteres).\n"
            "4. (Opcional) En 'Account → API Access Tokens' crea un token para que KiraNet acepte a tus amigos automáticamente.\n\n"
            "Pega esos datos en KiraNet y presiona 'Conectar ZeroTier y Asignar IP Virtual'.",
        )

    def _connect_zerotier_host(self):
        net_id = self.zt_net_entry.get().strip()
        api_token = self.zt_token_entry.get().strip()
        if not net_id:
            messagebox.showwarning(
                "Falta Network ID",
                "Pega el Network ID de 16 caracteres de ZeroTier (o presiona 'Crear Red Gratis en ZeroTier').",
            )
            return

        self.connect_zt_btn.configure(state="disabled", text="Conectando ZeroTier...")

        def worker():
            try:
                zt_ip = ZeroTierManager.join_and_get_ip(
                    network_id=net_id,
                    api_token=api_token,
                    member_name="KiraNet-Host",
                    log_callback=self.on_log,
                )
                self.after(0, lambda: self._on_zerotier_ready(zt_ip, net_id, api_token))
            except Exception as e:
                err_msg = str(e)
                self.on_log(f"[ERROR ZEROTIER] {err_msg}")
                self.after(0, lambda err=err_msg: messagebox.showerror("Error ZeroTier", err))
            finally:
                self.after(
                    0,
                    lambda: self.connect_zt_btn.configure(
                        state="normal",
                        text="⚡  Conectar ZeroTier y Asignar IP Virtual",
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_zerotier_ready(self, zt_ip: str, net_id: str, api_token: str):
        port = int(self.port_entry.get() or 25565)
        game = self._effective_game_name()

        self.ip_entry.delete(0, "end")
        self.ip_entry.insert(0, zt_ip)

        invite = ZeroTierManager.build_invite_code(
            host_ip=zt_ip,
            port=port,
            game=game,
            network_id=net_id,
            api_token=api_token,
        )
        self.current_zt_ip = zt_ip
        self.current_invite_code = invite

        self.clipboard_clear()
        self.clipboard_append(invite)
        self.on_log(
            f"\n[ZEROTIER LISTO] Servidor configurado con IP virtual: {zt_ip}:{port}\n"
            f"Código de invitación copiado al portapapeles:\n{invite}\n"
        )
        messagebox.showinfo(
            "ZeroTier Conectado",
            f"Tu IP virtual es: {zt_ip}:{port}\n"
            "Ya se asignó automáticamente al servidor.\n\n"
            "El Código de Invitación (KIRANET-ZT-...) ya se copió a tu portapapeles. Envíalo a tus amigos.",
        )

    # ---------------- BIBLIOTECA Y RUTAS ----------------

    def _sync_server_folder_path(self):
        if self._custom_dir_selected:
            return
        effective_game = self._effective_game_name()
        new_path = self.store.build_default_path(effective_game, self.motd_entry.get())
        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, new_path)

    def refresh_saved_servers(self):
        self.saved_servers_map = self.store.list_saved_servers()
        if self.saved_servers_map:
            labels = list(self.saved_servers_map.keys())
            self.saved_servers_menu.configure(values=labels)
            self.saved_servers_menu.set(labels[0])
            self.launch_saved_btn.configure(state="normal")
            self.delete_saved_btn.configure(state="normal")
        else:
            self.saved_servers_menu.configure(values=["Sin servidores guardados aún"])
            self.saved_servers_menu.set("Sin servidores guardados aún")
            self.launch_saved_btn.configure(state="disabled")
            self.delete_saved_btn.configure(state="disabled")

    def _on_saved_server_select(self, selected_label: str):
        info = self.saved_servers_map.get(selected_label)
        if not info:
            return

        stored_game = info["game"]
        self.pending_advanced_config.clear()
        self._custom_dir_selected = True

        if stored_game.startswith("Minecraft (") and stored_game.endswith(")"):
            engine = stored_game.split("(", 1)[1][:-1]
            self.game_menu.set("Minecraft Java")
            if hasattr(self, "mc_engine_frame"):
                self.mc_engine_frame.pack(side="left")
            if engine in ("PaperMC", "Fabric", "Forge", "NeoForge"):
                self.mc_engine_menu.set(engine)
        else:
            self.game_menu.set(stored_game)
            if hasattr(self, "mc_engine_frame"):
                self.mc_engine_frame.pack_forget()

        self._apply_game_theme(stored_game)
        self._update_game_icon(stored_game)
        self._sync_mods_button_state(stored_game)

        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, info["path"])
        self.motd_entry.delete(0, "end")
        self.motd_entry.insert(0, info["name"])
        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, str(info.get("port", 25565)))
        self._custom_dir_selected = False

        self.on_log(
            f"\n[BIBLIOTECA] Servidor seleccionado: {info['name']} ({stored_game}) -> {info['path']}"
        )

    def _delete_selected_saved_server(self):
        info = self.saved_servers_map.get(self.saved_servers_menu.get())
        if not info:
            return

        target_path = info.get("path", "")
        server_label = info.get("name", "Servidor")
        if not target_path:
            return

        confirm = messagebox.askyesno(
            "Eliminar servidor guardado",
            f"¿Eliminar '{server_label}' y su carpeta en disco?\n\n"
            f"Ruta:\n{os.path.abspath(target_path)}\n\n"
            "Esta acción no se puede deshacer.",
            icon="warning",
        )
        if not confirm:
            return

        try:
            ok, detail = self.store.delete_server(target_path)
            if ok:
                self.on_log(f"[BIBLIOTECA] Servidor eliminado: {detail}")
                self.refresh_saved_servers()
            else:
                self.on_log(f"[AVISO] No se eliminó el servidor: {detail}")
                messagebox.showwarning("No se pudo eliminar", detail)
        except Exception as e:
            self.on_log(f"[ERROR] No se pudo eliminar '{target_path}': {e}")
            messagebox.showerror("Error al eliminar", str(e))

    def _start_selected_saved_server(self):
        info = self.saved_servers_map.get(self.saved_servers_menu.get())
        if not info:
            return

        game_name = info["game"]
        target_dir = info["path"]
        server = (
            MinecraftServerManager(server_dir=target_dir, game_name=game_name, log_callback=self.on_log)
            if MinecraftServerManager.is_minecraft_engine(game_name)
            else SteamGameServer(server_dir=target_dir, game_name=game_name, log_callback=self.on_log)
        )

        server_ip = self.current_zt_ip or self.ip_entry.get().strip() or "0.0.0.0"
        self.on_launch_requested(
            server,
            game_name,
            info["name"],
            int(info.get("port", 25565)),
            server_ip,
            self.current_invite_code,
        )

    # ---------------- TEMAS Y CONTROLES ----------------

    def _disable_slider_scroll(self, slider: ctk.CTkSlider):
        def ignore_and_scroll(event):
            try:
                self._parent_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass
            return "break"

        slider.bind("<MouseWheel>", ignore_and_scroll)
        if hasattr(slider, "_canvas"):
            slider._canvas.bind("<MouseWheel>", ignore_and_scroll)

    def _apply_game_theme(self, selected_game: str):
        if self._current_theme_game == selected_game:
            return
        self._current_theme_game = selected_game

        theme = GAME_THEMES.get(selected_game, GAME_THEMES["Minecraft (PaperMC)"])
        primary, hover, accent, border = (
            theme["primary"],
            theme["hover"],
            theme["accent"],
            theme["border"],
        )

        self.hero_badge_lbl.configure(text_color=accent)
        self.sec_saved_lbl.configure(text_color=accent)
        self.sec_game_lbl.configure(text_color=accent)
        self.net_title_lbl.configure(text_color=accent)
        self.sec_rules_lbl.configure(text_color=accent)
        self.ram_value_lbl.configure(text_color=accent)

        self.game_menu.configure(fg_color=primary, button_color=hover, button_hover_color=primary)
        self.launch_saved_btn.configure(fg_color=primary, hover_color=hover)
        self.create_btn.configure(fg_color=primary, hover_color=hover)

        self.ram_slider.configure(progress_color=accent, button_color="#F2F2F2", button_hover_color=accent)
        self.online_switch.configure(progress_color=primary)

        self.icon_box.configure(border_color=border)
        self.game_icon_label.configure(text_color=accent)
        self.on_theme_changed(selected_game, border)

    def _update_game_icon(self, selected_game: str):
        icon_path = GAME_ICONS.get(selected_game)
        if icon_path and icon_path.exists():
            try:
                with Image.open(icon_path) as img:
                    ctk_icon = ctk.CTkImage(
                        light_image=img.copy(), dark_image=img.copy(), size=(46, 46)
                    )
                    self.game_icon_label.configure(image=ctk_icon, text="")
                    return
            except Exception as e:
                self.on_log(f"[AVISO] No se pudo cargar el ícono {icon_path.name}: {e}")

        short_tag = selected_game.split()[0][:2].upper()
        accent = GAME_THEMES.get(selected_game, {}).get("accent", "#76B900")
        self.game_icon_label.configure(
            image=None, text=short_tag, font=("Segoe UI", 20, "bold"), text_color=accent
        )

    def _detect_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            self.ip_entry.delete(0, "end")
            self.ip_entry.insert(0, local_ip)
            self.on_log(f"[RED] IP local detectada: {local_ip}.")
        except Exception as e:
            self.on_log(f"[RED] No se pudo detectar la IP automáticamente: {e}")

    def _browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self._custom_dir_selected = True
            self.dir_entry.delete(0, "end")
            self.dir_entry.insert(0, folder)

    def open_target_folder(self):
        path = os.path.abspath(self.dir_entry.get())
        os.makedirs(path, exist_ok=True)
        os.startfile(path)

    def _detect_system_ram_gb(self) -> int:
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(stat)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return max(4, round(stat.ullTotalPhys / (1024 ** 3)))
        except Exception:
            pass
        return 8

    def _update_ram_status_badge(self, gb: int):
        accent = GAME_THEMES.get(self._effective_game_name(), {}).get("accent", "#76B900")
        if gb == self.recommended_ram_gb:
            self.ram_value_lbl.configure(text=f"{gb} GB (Recomendado)", text_color=accent)
        elif gb > self.system_ram_gb - 3:
            self.ram_value_lbl.configure(text=f"{gb} GB (⚠️ Alto para tu PC)", text_color="#F59E0B")
        else:
            self.ram_value_lbl.configure(text=f"{gb} GB", text_color=accent)

    def _on_ram_slider_change(self, value):
        if self._syncing_ram:
            return
        self._syncing_ram = True
        gb = int(round(value))
        self._update_ram_status_badge(gb)

        current_args = self.ram_args_entry.get().strip()
        if re.search(r"-Xmx\d+[GMgm]", current_args):
            new_args = re.sub(r"-Xms\d+[GMgm]", f"-Xms{gb}G", current_args)
            new_args = re.sub(r"-Xmx\d+[GMgm]", f"-Xmx{gb}G", new_args)
        else:
            new_args = f"-Xms{gb}G -Xmx{gb}G"

        self.ram_args_entry.delete(0, "end")
        self.ram_args_entry.insert(0, new_args)
        self._syncing_ram = False

    def _on_ram_args_typed(self, _event=None):
        if self._syncing_ram:
            return
        text = self.ram_args_entry.get()
        match = re.search(r"-Xmx(\d+)([GMgm])", text)
        if not match:
            return

        amount = int(match.group(1))
        unit = match.group(2).upper()
        gb = amount if unit == "G" else max(1, round(amount / 1024))

        self._syncing_ram = True
        clamped_gb = max(2, min(int(self.ram_slider.cget("to")), gb))
        self.ram_slider.set(clamped_gb)
        self._update_ram_status_badge(gb)
        self._syncing_ram = False

    def _reset_recommended_ram(self):
        self.ram_slider.set(self.recommended_ram_gb)
        self._on_ram_slider_change(self.recommended_ram_gb)

    def _on_mc_engine_change(self, _engine: str):
        effective_game = self._effective_game_name()
        self._sync_mods_button_state(effective_game)
        if not self._custom_dir_selected:
            self._sync_server_folder_path()
        self._load_versions_async(effective_game)

    def _on_game_change(self, selected_game: str):
        self._custom_dir_selected = False
        self.pending_advanced_config.clear()

        is_mc = self._is_minecraft_selection(selected_game)
        if hasattr(self, "mc_engine_frame"):
            if is_mc:
                self.mc_engine_frame.pack(side="left")
            else:
                self.mc_engine_frame.pack_forget()

        effective_game = self._effective_game_name(selected_game)
        self._apply_game_theme(effective_game)
        self._update_game_icon(effective_game)
        self._sync_server_folder_path()
        self._sync_mods_button_state(effective_game)

        for widget in self.dynamic_frame.winfo_children():
            widget.grid_forget()
            widget.pack_forget()

        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, DEFAULT_PORTS.get(effective_game, "25565"))

        if is_mc:
            self.mc_diff_label.grid(row=0, column=0, padx=14, pady=(10, 2), sticky="w")
            self.diff_menu.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="w")
            self.mc_mode_label.grid(row=0, column=1, padx=14, pady=(10, 2), sticky="w")
            self.mode_menu.grid(row=1, column=1, padx=14, pady=(0, 10), sticky="w")
            self.online_switch.grid(row=2, column=0, columnspan=2, padx=14, pady=(4, 12), sticky="w")
        else:
            self.steam_pass_label.pack(anchor="w", padx=14, pady=(10, 4))
            self.steam_pass_entry.pack(anchor="w", padx=14, pady=(0, 12))

        self._load_versions_async(effective_game)

    def _load_versions_async(self, selected_game: str):
        self.version_menu.configure(values=["Cargando..."])
        self.version_menu.set("Cargando...")

        def task():
            try:
                versions = (
                    MinecraftServerManager("test_servers", game_name=selected_game).get_available_versions()
                    if MinecraftServerManager.is_minecraft_engine(selected_game)
                    else SteamGameServer("test_servers", selected_game).get_available_versions()
                )
                self.after(0, lambda: self.version_menu.configure(values=versions))
                self.after(0, lambda: self.version_menu.set(versions[0]))
            except Exception as e:
                self.on_log(f"[ERROR] No se pudieron cargar versiones: {e}")

        threading.Thread(target=task, daemon=True).start()

    # ---------------- CREACIÓN Y DESPLIEGUE ----------------

    def _start_creation(self):
        effective_game = self._effective_game_name()
        target_dir = self.dir_entry.get()
        selected_version = self.version_menu.get()
        server_name = self.motd_entry.get().strip() or "Servidor KiraNet"
        net_id = self.zt_net_entry.get().strip()
        api_token = self.zt_token_entry.get().strip()
        accent = GAME_THEMES.get(effective_game, {}).get("accent", "#76B900")

        self.create_btn.configure(state="disabled", text="⏳  DESCARGANDO Y CONFIGURANDO...")
        self._emit_progress(0.10, f"Preparando instalación de {effective_game}...")
        self.on_log("\n" + "=" * 60)
        self.on_log(f"Iniciando creación de servidor: {effective_game} -> {target_dir}")

        def worker():
            try:
                if net_id and not self.current_zt_ip:
                    self._emit_progress(0.18, "Conectando red ZeroTier...")
                    zt_ip = ZeroTierManager.join_and_get_ip(
                        network_id=net_id,
                        api_token=api_token,
                        member_name="KiraNet-Host",
                        log_callback=self.on_log,
                    )
                    self.after(0, lambda: self._on_zerotier_ready(zt_ip, net_id, api_token))
                    server_ip_val = zt_ip
                else:
                    server_ip_val = self.ip_entry.get().strip() or "0.0.0.0"

                port = int(self.port_entry.get() or 25565)
                ram_gb = int(self.ram_slider.get())
                config = {
                    "version": selected_version,
                    "motd": server_name,
                    "ram_gb": ram_gb,
                    "ram_args": self.ram_args_entry.get().strip() or f"-Xms{ram_gb}G -Xmx{ram_gb}G",
                    "server_ip": server_ip_val,
                    "port": port,
                    "max_players": int(self.players_entry.get() or 10),
                    "difficulty": self.diff_menu.get(),
                    "gamemode": self.mode_menu.get(),
                    "online_mode": bool(self.online_switch.get()),
                    "password": self.steam_pass_entry.get(),
                }

                self._emit_progress(0.30, f"Descargando archivos de {effective_game}...")
                if MinecraftServerManager.is_minecraft_engine(effective_game):
                    server = MinecraftServerManager(
                        server_dir=target_dir, game_name=effective_game, log_callback=self.on_log
                    )
                    self.on_log(f"Descargando archivos de {effective_game}...")
                    server.download_server(selected_version)
                    self._emit_progress(0.55, "Aplicando configuración del servidor...")
                    server.apply_config(config)
                    self.on_log("Archivos eula.txt, server.properties y script de inicio creados.")
                else:
                    server = SteamGameServer(
                        server_dir=target_dir, game_name=effective_game, log_callback=self.on_log
                    )
                    server.download_server(selected_version)
                    self._emit_progress(0.55, "Aplicando configuración del servidor...")
                    server.apply_config(config)

                if self.pending_advanced_config:
                    from pathlib import Path
                    write_game_config(
                        effective_game,
                        Path(target_dir).resolve(),
                        self.pending_advanced_config,
                        log_callback=self.on_log,
                    )

                self.store.save_metadata(
                    target_dir,
                    {
                        "game": effective_game,
                        "name": server_name,
                        "version": selected_version,
                        "port": port,
                        "ram_gb": config["ram_gb"],
                    },
                )
                self._emit_progress(0.65, "Instalación completa. Iniciando servidor...")
                self.after(0, self.refresh_saved_servers)
                self.after(
                    0,
                    lambda: self.create_btn.configure(
                        state="normal", text="🚀  DESCARGAR, CONFIGURAR Y EJECUTAR"
                    ),
                )

                self.on_log("\n[ÉXITO] ¡Servidor instalado y configurado! Ejecutando ahora...")

                def launch_and_notify():
                    self.on_launch_requested(
                        server,
                        effective_game,
                        server_name,
                        port,
                        server_ip_val,
                        self.current_invite_code,
                    )
                    KiraNetAlertModal(
                        self.winfo_toplevel(),
                        title="Instalación Completa",
                        header_text="Servidor instalado correctamente",
                        message=(
                            f"La instalación y configuración de '{server_name}' ({effective_game}) "
                            f"se completó en:\n{target_dir}\n\n"
                            "El servidor ha comenzado a arrancar y la barra mostrará su carga."
                        ),
                        accent_color=accent,
                        badge_text="✅ KIRANET INSTALL COMPLETE",
                    )

                self.after(0, launch_and_notify)
            except Exception as e:
                err_msg = str(e)
                self._emit_progress(0.0, "Error durante la instalación.")
                self.on_log(f"\n[ERROR CRÍTICO] {err_msg}")
                self.after(
                    0,
                    lambda: self.create_btn.configure(
                        state="normal", text="🚀  DESCARGAR, CONFIGURAR Y EJECUTAR"
                    ),
                )
                self.after(0, lambda err=err_msg: messagebox.showerror("Error", err))

        threading.Thread(target=worker, daemon=True).start()