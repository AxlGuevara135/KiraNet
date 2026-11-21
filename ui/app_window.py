import json
import os
import queue
import re
import socket
import subprocess
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk

from games.minecraft_paper import MinecraftPaperServer
from games.steam_server import SteamGameServer
from utils.animations import UIAnimator
from utils.zerotier_manager import ZeroTierManager

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BASE_DIR = Path(__file__).resolve().parent.parent
SERVERS_ROOT = Path("test_servers")

GAME_SLUGS = {
    "Minecraft (PaperMC)": "minecraft",
    "Project Zomboid": "project_zomboid",
    "Valheim": "valheim",
}

GAME_THEMES = {
    "Minecraft (PaperMC)": {
        "primary": "#2E7D32",
        "hover": "#1B5E20",
        "accent": "#4ADE80",
        "card_tint": "#142218",
        "border": "#22543D",
    },
    "Project Zomboid": {
        "primary": "#475569",
        "hover": "#334155",
        "accent": "#CBD5E1",
        "card_tint": "#1B1F26",
        "border": "#475569",
    },
    "Valheim": {
        "primary": "#C2410C",
        "hover": "#9A3412",
        "accent": "#FB923C",
        "card_tint": "#241714",
        "border": "#7C2D12",
    },
}


class GameServerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("KiraNet - Crea, Configura y Juega")
        self.geometry("1600x900")
        self.minsize(1280, 800)
        self.active_process = None
        self.active_server_info: dict = {}
        self.connected_players: set[str] = set()
        self.saved_servers_map: dict[str, dict] = {}
        self._custom_dir_selected = False
        self.current_invite_code: str = ""
        self.current_zt_ip: str = ""
        self._current_theme_game: str = ""

        # Cola de logs para inserción por lotes (evita lag en la UI con salidas masivas)
        self._log_queue: queue.Queue[str] = queue.Queue()
        self._max_console_lines = 1500

        self.main_container = ctk.CTkFrame(self, fg_color="#161920")
        self.main_container.pack(fill="both", expand=True)

        self.welcome_view = ctk.CTkFrame(self.main_container, fg_color="#161920")
        self.manager_view = ctk.CTkFrame(self.main_container, fg_color="#242424")
        self.active_panel = None

        self._build_welcome_view()
        self._build_manager_view()

        self.after(100, self._flush_console_queue)
        self._show_welcome()

    # =========================================================================
    # VISTA 1: PANTALLA DE INICIO
    # =========================================================================
    def _build_welcome_view(self):
        self.center_card = ctk.CTkFrame(
            self.welcome_view, corner_radius=0, fg_color="#161920"
        )
        self.center_card.place(
            relx=0.525, rely=0.5, anchor="center", relwidth=1.0, relheight=1.0
        )

        self.badge = ctk.CTkLabel(
            self.center_card,
            text="  GAME SERVER DEPLOYER & P2P NETWORK MANAGER  ",
            font=("Segoe UI", 12, "bold"),
            fg_color="#161920",
            text_color="#161920",
            corner_radius=8,
            height=28,
        )
        self.badge.pack(pady=(75, 18))

        self.welcome_title = ctk.CTkLabel(
            self.center_card,
            text="Bienvenido a KiraNet",
            font=("Segoe UI", 52, "bold"),
            text_color="#161920",
        )
        self.welcome_title.pack(pady=(0, 10))

        self.welcome_slogan = ctk.CTkLabel(
            self.center_card,
            text="Crea, configura y juega con tus amigos en minutos.",
            font=("Segoe UI", 24, "bold"),
            text_color="#161920",
        )
        self.welcome_slogan.pack(pady=(0, 16))

        self.welcome_desc = ctk.CTkLabel(
            self.center_card,
            text="Olvídate de buscar instaladores, aceptar EULAs o editar archivos técnicos a mano.\n"
                 "KiraNet automatiza la descarga, parámetros de red y scripts de arranque de tus servidores favoritos.",
            font=("Segoe UI", 16),
            text_color="#161920",
            justify="center",
        )
        self.welcome_desc.pack(pady=(0, 40))

        cards_frame = ctk.CTkFrame(self.center_card, fg_color="transparent")
        cards_frame.pack(padx=140, pady=(0, 42), fill="x")
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        features = [
            (
                "1. Despliegue Multi-Juego",
                "Descarga automáticamente servidores dedicados de Minecraft (PaperMC), Project Zomboid y Valheim desde sus fuentes oficiales.",
            ),
            (
                "2. Configuración Visual",
                "Ajusta memoria RAM, dificultad, contraseñas y límite de jugadores desde una interfaz clara sin tocar código.",
            ),
            (
                "3. Red P2P Directa (ZeroTier)",
                "Conecta a tus amigos directo a tu PC con un solo clic mediante ZeroTier One sin abrir puertos ni depender de servidores externos.",
            ),
        ]

        self.feature_cards = []
        for idx, (f_title, f_desc) in enumerate(features):
            card = ctk.CTkFrame(cards_frame, corner_radius=14, fg_color="#161920")
            card.grid(row=0, column=idx, padx=14, sticky="nsew")

            t_lbl = ctk.CTkLabel(
                card,
                text=f_title,
                font=("Segoe UI", 17, "bold"),
                text_color="#161920",
                anchor="w",
            )
            t_lbl.pack(padx=24, pady=(24, 10), fill="x")

            d_lbl = ctk.CTkLabel(
                card,
                text=f_desc,
                font=("Segoe UI", 14),
                text_color="#161920",
                wraplength=310,
                justify="left",
                anchor="w",
            )
            d_lbl.pack(padx=24, pady=(0, 26), fill="x")
            self.feature_cards.append((card, t_lbl, d_lbl))

        self.start_btn = ctk.CTkButton(
            self.center_card,
            text="Comenzar a Crear Servidor  →",
            width=370,
            height=56,
            corner_radius=12,
            fg_color="#161920",
            text_color="#161920",
            font=("Segoe UI", 18, "bold"),
            command=self._show_manager,
        )
        self.start_btn.pack(pady=(5, 12))

        self.join_friend_btn = ctk.CTkButton(
            self.center_card,
            text="Unirse a Servidor de un Amigo (Código KiraNet)",
            width=370,
            height=44,
            corner_radius=12,
            fg_color="#161920",
            hover_color="#334155",
            text_color="#161920",
            font=("Segoe UI", 14, "bold"),
            command=self._open_join_dialog,
        )
        self.join_friend_btn.pack(pady=(0, 12))

        self.footer_lbl = ctk.CTkLabel(
            self.center_card,
            text="KiraNet v1.0 • Compatible con Windows",
            font=("Segoe UI", 12),
            text_color="#161920",
        )
        self.footer_lbl.pack(side="bottom", pady=24)

    # =========================================================================
    # VISTA 2: GESTOR DE SERVIDORES
    # =========================================================================
    def _build_manager_view(self):
        self.manager_view.grid_columnconfigure(0, weight=1, minsize=580)
        self.manager_view.grid_columnconfigure(1, weight=2)
        self.manager_view.grid_rowconfigure(0, weight=1)

        # ================= PANEL IZQUIERDO A: CONFIGURACIÓN =================
        self.left_panel = ctk.CTkScrollableFrame(
            self.manager_view, corner_radius=12, fg_color="#2B2B2B"
        )
        self.left_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

        nav_bar = ctk.CTkFrame(self.left_panel, fg_color="transparent")
        nav_bar.pack(fill="x", padx=20, pady=(12, 0))

        self.back_btn = ctk.CTkButton(
            nav_bar,
            text="← Inicio",
            width=85,
            height=28,
            fg_color="#2B2D42",
            hover_color="#3A3D5B",
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=self._show_welcome,
        )
        self.back_btn.pack(side="left")

        header_frame = ctk.CTkFrame(self.left_panel, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(10, 12))

        title_col = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_col.pack(side="left", fill="both", expand=True)

        self.mgr_title = ctk.CTkLabel(
            title_col,
            text="KiraNet",
            font=("Segoe UI", 28, "bold"),
            text_color="#F8FAFC",
        )
        self.mgr_title.pack(anchor="w")

        self.mgr_subtitle = ctk.CTkLabel(
            title_col,
            text="Crea, configura y juega sin tocar archivos técnicos",
            text_color="#94A3B8",
            font=("Segoe UI", 13),
            justify="left",
        )
        self.mgr_subtitle.pack(pady=(2, 0), anchor="w")

        self.icon_box = ctk.CTkFrame(
            header_frame,
            width=88,
            height=88,
            corner_radius=14,
            fg_color="#1A1D24",
            border_width=2,
            border_color="#2E7D32",
        )
        self.icon_box.pack(side="right", padx=(10, 0))
        self.icon_box.pack_propagate(False)

        self.game_icon_label = ctk.CTkLabel(self.icon_box, text="", text_color="#4ADE80")
        self.game_icon_label.place(relx=0.5, rely=0.5, anchor="center")

        # BIBLIOTECA DE SERVIDORES EXISTENTES
        self.saved_frame = ctk.CTkFrame(
            self.left_panel,
            fg_color="#181B22",
            corner_radius=10,
            border_width=1,
            border_color="#334155",
        )
        self.saved_frame.pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkLabel(
            self.saved_frame,
            text="Mis Servidores Guardados (Inicia o cambia de servidor)",
            font=("Segoe UI", 13, "bold"),
            text_color="#38BDF8",
        ).pack(anchor="w", padx=14, pady=(10, 6))

        saved_row = ctk.CTkFrame(self.saved_frame, fg_color="transparent")
        saved_row.pack(fill="x", padx=14, pady=(0, 12))

        self.saved_servers_menu = ctk.CTkOptionMenu(
            saved_row,
            values=["Sin servidores guardados aún"],
            width=325,
            height=34,
            fg_color="#262B36",
            button_color="#334155",
            command=self._on_saved_server_select,
        )
        self.saved_servers_menu.pack(side="left", padx=(0, 6))

        self.launch_saved_btn = ctk.CTkButton(
            saved_row,
            text="▶ Iniciar",
            width=95,
            height=34,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 13, "bold"),
            state="disabled",
            command=self._start_selected_saved_server,
        )
        self.launch_saved_btn.pack(side="left", padx=(0, 6))

        self.refresh_saved_btn = ctk.CTkButton(
            saved_row,
            text="↻",
            width=36,
            height=34,
            fg_color="#2B2D42",
            hover_color="#3A3D5B",
            font=("Segoe UI", 15, "bold"),
            command=self._refresh_saved_servers,
        )
        self.refresh_saved_btn.pack(side="left")

        # 1. Selector de Juego
        ctk.CTkLabel(
            self.left_panel,
            text="1. Selecciona el Juego:",
            font=("Segoe UI", 15, "bold"),
            text_color="#DCE4EE",
        ).pack(anchor="w", padx=20)
        self.game_menu = ctk.CTkOptionMenu(
            self.left_panel,
            values=["Minecraft (PaperMC)", "Project Zomboid", "Valheim"],
            width=500,
            height=48,
            corner_radius=10,
            font=("Segoe UI", 16, "bold"),
            dropdown_font=("Segoe UI", 15),
            command=self._on_game_change,
        )
        self.game_menu.pack(padx=20, pady=(6, 14), anchor="w")

        # 2. Carpeta de destino
        ctk.CTkLabel(
            self.left_panel,
            text="2. Carpeta de instalación:",
            font=("Segoe UI", 14, "bold"),
            text_color="#DCE4EE",
        ).pack(anchor="w", padx=20)
        dir_frame = ctk.CTkFrame(self.left_panel, fg_color="transparent")
        dir_frame.pack(fill="x", padx=20, pady=(4, 12))

        self.dir_entry = ctk.CTkEntry(dir_frame, width=395, height=34)
        self.dir_entry.insert(0, "test_servers/minecraft/Servidor_KiraNet")
        self.dir_entry.pack(side="left", padx=(0, 8))

        self.browse_btn = ctk.CTkButton(
            dir_frame, text="Explorar", width=95, height=34, command=self._browse_folder
        )
        self.browse_btn.pack(side="left")

        # 3. Versión y Nombre
        meta_frame = ctk.CTkFrame(self.left_panel, fg_color="transparent")
        meta_frame.pack(fill="x", padx=20, pady=(0, 12))

        v_col = ctk.CTkFrame(meta_frame, fg_color="transparent")
        v_col.pack(side="left", padx=(0, 15))
        ctk.CTkLabel(
            v_col,
            text="3. Versión / Rama:",
            font=("Segoe UI", 14, "bold"),
            text_color="#DCE4EE",
        ).pack(anchor="w")
        self.version_menu = ctk.CTkOptionMenu(
            v_col, values=["Cargando..."], width=170, height=34
        )
        self.version_menu.pack(pady=(4, 0))

        n_col = ctk.CTkFrame(meta_frame, fg_color="transparent")
        n_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            n_col,
            text="4. Nombre visible del servidor:",
            font=("Segoe UI", 14, "bold"),
            text_color="#DCE4EE",
        ).pack(anchor="w")
        self.motd_entry = ctk.CTkEntry(n_col, width=310, height=34)
        self.motd_entry.insert(0, "Servidor KiraNet")
        self.motd_entry.pack(pady=(4, 0), anchor="w")
        self.motd_entry.bind("<KeyRelease>", lambda _e: self._sync_server_folder_path())

        # 5. RAM asignada
        self.ram_label = ctk.CTkLabel(
            self.left_panel,
            text="5. Memoria RAM asignada: 4 GB",
            font=("Segoe UI", 14, "bold"),
            text_color="#DCE4EE",
        )
        self.ram_label.pack(anchor="w", padx=20)
        self.ram_slider = ctk.CTkSlider(
            self.left_panel,
            from_=2,
            to=16,
            number_of_steps=14,
            width=500,
            command=self._update_ram_label,
        )
        self.ram_slider.set(4)
        self.ram_slider.pack(padx=20, pady=(6, 14), anchor="w")
        self._disable_slider_scroll(self.ram_slider)

        # 6. SECCIÓN DE RED Y CONECTIVIDAD (ZEROTIER ONE)
        self.net_frame = ctk.CTkFrame(
            self.left_panel,
            fg_color="#142218",
            corner_radius=10,
            border_width=1,
            border_color="#22543D",
        )
        self.net_frame.pack(fill="x", padx=20, pady=(0, 14))

        self.net_title_lbl = ctk.CTkLabel(
            self.net_frame,
            text="6. Configuración de Red y Conexión",
            font=("Segoe UI", 14, "bold"),
            text_color="#4ADE80",
        )
        self.net_title_lbl.grid(
            row=0, column=0, columnspan=3, sticky="w", padx=15, pady=(10, 6)
        )

        ctk.CTkLabel(
            self.net_frame,
            text="IP del servidor (se rellena sola al conectar ZeroTier):",
            font=("Segoe UI", 12, "bold"),
            text_color="#DCE4EE",
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=15)
        self.ip_entry = ctk.CTkEntry(self.net_frame, width=220, height=32)
        self.ip_entry.insert(0, "0.0.0.0")
        self.ip_entry.grid(row=2, column=0, sticky="w", padx=(15, 5), pady=(2, 8))

        self.detect_ip_btn = ctk.CTkButton(
            self.net_frame,
            text="Detectar IP Local",
            width=120,
            height=32,
            fg_color="#2B2D42",
            text_color="#FFFFFF",
            command=self._detect_local_ip,
        )
        self.detect_ip_btn.grid(row=2, column=1, sticky="w", padx=5, pady=(2, 8))

        ctk.CTkLabel(
            self.net_frame,
            text="Puerto:",
            font=("Segoe UI", 12, "bold"),
            text_color="#DCE4EE",
        ).grid(row=1, column=2, sticky="w", padx=10)
        self.port_entry = ctk.CTkEntry(self.net_frame, width=100, height=32)
        self.port_entry.insert(0, "25565")
        self.port_entry.grid(row=2, column=2, sticky="w", padx=10, pady=(2, 8))

        ctk.CTkLabel(
            self.net_frame,
            text="Máx. Jugadores:",
            font=("Segoe UI", 12, "bold"),
            text_color="#DCE4EE",
        ).grid(row=3, column=0, sticky="w", padx=15)
        self.players_entry = ctk.CTkEntry(self.net_frame, width=100, height=32)
        self.players_entry.insert(0, "10")
        self.players_entry.grid(row=4, column=0, sticky="w", padx=15, pady=(2, 8))

        # Bloque ZeroTier One P2P
        zt_header = ctk.CTkFrame(self.net_frame, fg_color="transparent")
        zt_header.grid(row=5, column=0, columnspan=3, sticky="ew", padx=15, pady=(6, 4))

        ctk.CTkLabel(
            zt_header,
            text="Red Virtual P2P (ZeroTier One):",
            font=("Segoe UI", 12, "bold"),
            text_color="#38BDF8",
        ).pack(side="left")

        ctk.CTkButton(
            zt_header,
            text="🌐 Crear Cuenta / Red en ZeroTier",
            width=215,
            height=26,
            fg_color="#1E293B",
            hover_color="#334155",
            text_color="#38BDF8",
            font=("Segoe UI", 11, "bold"),
            command=self._open_zerotier_portal,
        ).pack(side="right")

        self.zt_net_entry = ctk.CTkEntry(
            self.net_frame,
            width=220,
            height=32,
            placeholder_text="Network ID (16 caracteres)",
        )
        self.zt_net_entry.grid(row=6, column=0, sticky="w", padx=(15, 5), pady=(2, 6))

        self.zt_token_entry = ctk.CTkEntry(
            self.net_frame,
            width=230,
            height=32,
            show="*",
            placeholder_text="API Token (Opcional: auto-acepta amigos)",
        )
        self.zt_token_entry.grid(
            row=6, column=1, columnspan=2, sticky="w", padx=5, pady=(2, 6)
        )

        self.connect_zt_btn = ctk.CTkButton(
            self.net_frame,
            text="⚡ Instalar / Conectar ZeroTier y Asignar IP al Servidor",
            height=34,
            fg_color="#0284C7",
            hover_color="#0369A1",
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=self._connect_zerotier_host,
        )
        self.connect_zt_btn.grid(
            row=7, column=0, columnspan=3, sticky="ew", padx=15, pady=(2, 12)
        )

        # 7. Contenedor dinámico según el juego elegido
        self.dynamic_frame = ctk.CTkFrame(
            self.left_panel,
            fg_color="#1E1E24",
            corner_radius=10,
            border_width=1,
            border_color="#22543D",
        )
        self.dynamic_frame.pack(fill="x", padx=20, pady=(0, 16))

        self.mc_diff_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="Dificultad:",
            font=("Segoe UI", 13, "bold"),
            text_color="#DCE4EE",
        )
        self.diff_menu = ctk.CTkOptionMenu(
            self.dynamic_frame, values=["peaceful", "easy", "normal", "hard"], width=180
        )
        self.diff_menu.set("normal")

        self.mc_mode_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="Modo de juego:",
            font=("Segoe UI", 13, "bold"),
            text_color="#DCE4EE",
        )
        self.mode_menu = ctk.CTkOptionMenu(
            self.dynamic_frame, values=["survival", "creative", "adventure"], width=180
        )
        self.mode_menu.set("survival")

        self.online_switch = ctk.CTkSwitch(
            self.dynamic_frame,
            text="Solo cuentas Premium (online-mode)",
            text_color="#DCE4EE",
        )
        self.online_switch.select()

        self.steam_pass_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="Contraseña del servidor / Admin (mín. 5 caracteres):",
            font=("Segoe UI", 13, "bold"),
            text_color="#DCE4EE",
        )
        self.steam_pass_entry = ctk.CTkEntry(
            self.dynamic_frame, width=320, placeholder_text="Ej. clave123"
        )

        # Botones de acción inferiores
        self.create_btn = ctk.CTkButton(
            self.left_panel,
            text="Descargar, Configurar y Ejecutar",
            height=48,
            corner_radius=10,
            fg_color="#2E7D32",
            hover_color="#1B5E20",
            text_color="#FFFFFF",
            font=("Segoe UI", 15, "bold"),
            command=self._start_creation,
        )
        self.create_btn.pack(padx=20, pady=(5, 10), fill="x")

        self.open_folder_btn = ctk.CTkButton(
            self.left_panel,
            text="Abrir Carpeta del Servidor",
            height=36,
            fg_color="#2B2D42",
            hover_color="#3A3D5B",
            text_color="#FFFFFF",
            command=self._open_target_folder,
        )
        self.open_folder_btn.pack(padx=20, pady=(0, 15), fill="x")

        # ================= PANEL DERECHO: TERMINAL EN VIVO =================
        self.right_panel = ctk.CTkFrame(
            self.manager_view,
            corner_radius=12,
            fg_color="#2B2B2B",
            border_width=1,
            border_color="#22543D",
        )
        self.right_panel.grid(row=0, column=1, padx=(10, 20), pady=20, sticky="nsew")
        self.right_panel.grid_rowconfigure(1, weight=1)
        self.right_panel.grid_columnconfigure(0, weight=1)

        term_header = ctk.CTkFrame(self.right_panel, fg_color="transparent")
        term_header.grid(row=0, column=0, padx=20, pady=(18, 8), sticky="ew")

        self.term_title = ctk.CTkLabel(
            term_header,
            text="Terminal de Salida y Logs en Vivo",
            font=("Segoe UI", 18, "bold"),
            text_color="#F8FAFC",
        )
        self.term_title.pack(side="left")

        ctk.CTkButton(
            term_header,
            text="Limpiar Consola",
            width=120,
            height=30,
            fg_color="#333533",
            text_color="#FFFFFF",
            command=self._clear_console,
        ).pack(side="right")

        self.stop_btn = ctk.CTkButton(
            term_header,
            text="Detener Servidor",
            width=135,
            height=30,
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            state="disabled",
            command=self._stop_active_server,
        )
        self.stop_btn.pack(side="right", padx=(0, 8))

        self.console_box = ctk.CTkTextbox(
            self.right_panel,
            font=("Consolas", 13),
            fg_color="#0D0F14",
            text_color="#D8DEE9",
            corner_radius=8,
            wrap="word",
        )
        self.console_box.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="nsew")
        self.log_to_console(
            "KiraNet listo. Crea un servidor nuevo o selecciona uno existente arriba para iniciarlo."
        )

        self._on_game_change("Minecraft (PaperMC)")
        self._refresh_saved_servers()

    def _build_active_server_panel(self):
        """Construye bajo demanda el panel de control en vivo (CTkFrame normal, sin ScrollableFrame lento)."""
        if self.active_panel is not None:
            return

        self.active_panel = ctk.CTkFrame(
            self.manager_view, corner_radius=12, fg_color="#2B2B2B"
        )

        status_card = ctk.CTkFrame(
            self.active_panel,
            fg_color="#142218",
            corner_radius=12,
            border_width=1,
            border_color="#22543D",
        )
        status_card.pack(fill="x", padx=20, pady=(16, 12))
        self.active_status_card = status_card

        top_row = ctk.CTkFrame(status_card, fg_color="transparent")
        top_row.pack(fill="x", padx=16, pady=(12, 4))

        ctk.CTkLabel(
            top_row,
            text="● SERVIDOR EN LÍNEA",
            font=("Segoe UI", 12, "bold"),
            text_color="#4ADE80",
        ).pack(side="left")

        self.active_game_badge = ctk.CTkLabel(
            top_row,
            text="Minecraft (PaperMC)",
            font=("Segoe UI", 12, "bold"),
            text_color="#94A3B8",
        )
        self.active_game_badge.pack(side="right")

        self.active_srv_title = ctk.CTkLabel(
            status_card,
            text="Servidor KiraNet",
            font=("Segoe UI", 21, "bold"),
            text_color="#F8FAFC",
            anchor="w",
        )
        self.active_srv_title.pack(fill="x", padx=16, pady=(0, 4))

        self.active_conn_lbl = ctk.CTkLabel(
            status_card,
            text="Conexión: Puerto 25565 (0.0.0.0)",
            font=("Consolas", 13),
            text_color="#CBD5E1",
            anchor="w",
        )
        self.active_conn_lbl.pack(fill="x", padx=16, pady=(0, 8))

        self.copy_invite_live_btn = ctk.CTkButton(
            status_card,
            text="📋 Copiar Invitación / IP para Amigos",
            height=34,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 13, "bold"),
            command=self._copy_live_invite,
        )
        self.copy_invite_live_btn.pack(fill="x", padx=16, pady=(0, 12))

        # Jugadores Conectados
        players_card = ctk.CTkFrame(
            self.active_panel,
            fg_color="#1A1D24",
            corner_radius=10,
            border_width=1,
            border_color="#334155",
        )
        players_card.pack(fill="x", padx=20, pady=(0, 12))

        p_header = ctk.CTkFrame(players_card, fg_color="transparent")
        p_header.pack(fill="x", padx=15, pady=(10, 6))

        self.players_count_lbl = ctk.CTkLabel(
            p_header,
            text="Jugadores Conectados (0)",
            font=("Segoe UI", 14, "bold"),
            text_color="#38BDF8",
        )
        self.players_count_lbl.pack(side="left")

        ctk.CTkButton(
            p_header,
            text="Actualizar lista",
            width=110,
            height=26,
            fg_color="#2B2D42",
            font=("Segoe UI", 11, "bold"),
            command=lambda: self._send_server_command("list"),
        ).pack(side="right")

        self.players_list_box = ctk.CTkTextbox(
            players_card,
            height=75,
            font=("Segoe UI", 13),
            fg_color="#111318",
            text_color="#E2E8F0",
            corner_radius=8,
        )
        self.players_list_box.pack(fill="x", padx=15, pady=(0, 10))
        self.players_list_box.insert("1.0", "Ningún jugador conectado aún...")
        self.players_list_box.configure(state="disabled")

        # Acciones Rápidas de Administrador
        admin_card = ctk.CTkFrame(
            self.active_panel,
            fg_color="#1A1D24",
            corner_radius=10,
            border_width=1,
            border_color="#334155",
        )
        admin_card.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            admin_card,
            text="Acciones Rápidas de Administrador",
            font=("Segoe UI", 14, "bold"),
            text_color="#F8FAFC",
        ).pack(anchor="w", padx=15, pady=(10, 6))

        self.quick_actions_frame = ctk.CTkFrame(admin_card, fg_color="transparent")
        self.quick_actions_frame.pack(fill="x", padx=15, pady=(0, 8))
        self.quick_actions_frame.grid_columnconfigure((0, 1), weight=1)

        op_row = ctk.CTkFrame(admin_card, fg_color="transparent")
        op_row.pack(fill="x", padx=15, pady=(4, 12))

        self.op_player_entry = ctk.CTkEntry(
            op_row,
            placeholder_text="Nombre del jugador para dar Admin (OP)...",
            height=34,
        )
        self.op_player_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.grant_op_btn = ctk.CTkButton(
            op_row,
            text="Dar Admin",
            width=105,
            height=34,
            fg_color="#2E7D32",
            font=("Segoe UI", 13, "bold"),
            command=self._grant_player_admin,
        )
        self.grant_op_btn.pack(side="left")

        # Chat Global y Consola de Comandos
        cmd_card = ctk.CTkFrame(
            self.active_panel,
            fg_color="#1A1D24",
            corner_radius=10,
            border_width=1,
            border_color="#334155",
        )
        cmd_card.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            cmd_card,
            text="Chat Global y Consola de Comandos",
            font=("Segoe UI", 14, "bold"),
            text_color="#F8FAFC",
        ).pack(anchor="w", padx=15, pady=(10, 6))

        chat_row = ctk.CTkFrame(cmd_card, fg_color="transparent")
        chat_row.pack(fill="x", padx=15, pady=(0, 8))

        self.chat_entry = ctk.CTkEntry(
            chat_row,
            placeholder_text="Enviar mensaje al chat del juego (say)...",
            height=34,
        )
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.chat_entry.bind("<Return>", lambda _e: self._send_chat_message())

        ctk.CTkButton(
            chat_row,
            text="Chat",
            width=85,
            height=34,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 13, "bold"),
            command=self._send_chat_message,
        ).pack(side="left")

        raw_cmd_row = ctk.CTkFrame(cmd_card, fg_color="transparent")
        raw_cmd_row.pack(fill="x", padx=15, pady=(0, 12))

        self.cmd_entry = ctk.CTkEntry(
            raw_cmd_row,
            placeholder_text="Ejecutar comando (ej. time set day, save-all, kick...)...",
            height=34,
            font=("Consolas", 12),
        )
        self.cmd_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.cmd_entry.bind("<Return>", lambda _e: self._send_raw_command_from_entry())

        ctk.CTkButton(
            raw_cmd_row,
            text="Ejecutar",
            width=85,
            height=34,
            fg_color="#334155",
            hover_color="#475569",
            font=("Segoe UI", 13, "bold"),
            command=self._send_raw_command_from_entry,
        ).pack(side="left")

        ctk.CTkButton(
            self.active_panel,
            text="Abrir Carpeta del Servidor",
            height=36,
            fg_color="#2B2D42",
            hover_color="#3A3D5B",
            text_color="#FFFFFF",
            command=self._open_target_folder,
        ).pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkButton(
            self.active_panel,
            text="⏹ Apagar Servidor y Volver a Configuración",
            height=44,
            corner_radius=10,
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
            command=self._stop_active_server,
        ).pack(fill="x", padx=20, pady=(0, 16))

    # ---------------- COLA DE LOGS POR LOTES (SIN LAG DE UI) ----------------

    def log_to_console(self, message: str):
        self._log_queue.put(message)

    def _flush_console_queue(self):
        if not self._log_queue.empty():
            batch: list[str] = []
            while not self._log_queue.empty():
                try:
                    batch.append(self._log_queue.get_nowait())
                except queue.Empty:
                    break

            if batch and self.console_box.winfo_exists():
                self.console_box.insert("end", "\n".join(batch) + "\n")

                total_lines = int(self.console_box.index("end-1c").split(".")[0])
                if total_lines > self._max_console_lines:
                    excess = total_lines - self._max_console_lines
                    self.console_box.delete("1.0", f"{excess + 1}.0")

                self.console_box.see("end")

        if self.winfo_exists():
            self.after(100, self._flush_console_queue)

    def _clear_console(self):
        while not self._log_queue.empty():
            try:
                self._log_queue.get_nowait()
            except queue.Empty:
                break
        self.console_box.delete("1.0", "end")

    # ---------------- ZEROTIER ONE (HOST Y AMIGOS) ----------------

    def _open_zerotier_portal(self):
        webbrowser.open("https://my.zerotier.com")
        messagebox.showinfo(
            "Crear Red Virtual en ZeroTier (Gratis)",
            "Se abrió ZeroTier Central en tu navegador:\n\n"
            "1. Inicia sesión (puedes usar tu cuenta de Google en un clic).\n"
            "2. Presiona el botón azul 'Create A Network'.\n"
            "3. Entra a la red creada y copia el 'Network ID' (16 caracteres).\n"
            "4. (Opcional) En 'Account → API Access Tokens' crea un token para que KiraNet acepte a tus amigos automáticamente.\n\n"
            "Pega esos datos en KiraNet y presiona 'Instalar / Conectar ZeroTier'.",
        )

    def _connect_zerotier_host(self):
        net_id = self.zt_net_entry.get().strip()
        api_token = self.zt_token_entry.get().strip()
        if not net_id:
            messagebox.showwarning(
                "Falta Network ID",
                "Pega el Network ID de 16 caracteres de ZeroTier (o presiona 'Crear Cuenta / Red' arriba).",
            )
            return

        self.connect_zt_btn.configure(state="disabled", text="Conectando ZeroTier...")

        def worker():
            try:
                zt_ip = ZeroTierManager.join_and_get_ip(
                    network_id=net_id,
                    api_token=api_token,
                    member_name="KiraNet-Host",
                    log_callback=self.log_to_console,
                )
                self.after(0, lambda: self._on_zerotier_ready(zt_ip, net_id, api_token))
            except Exception as e:
                self.log_to_console(f"[ERROR ZEROTIER] {e}")
                self.after(0, lambda: messagebox.showerror("Error ZeroTier", str(e)))
            finally:
                self.after(
                    0,
                    lambda: self.connect_zt_btn.configure(
                        state="normal",
                        text="⚡ Instalar / Conectar ZeroTier y Asignar IP al Servidor",
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_zerotier_ready(self, zt_ip: str, net_id: str, api_token: str):
        port = int(self.port_entry.get() or 25565)
        game = self.game_menu.get()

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
        self.log_to_console(
            f"\n[ZEROTIER LISTO] Servidor configurado con IP virtual: {zt_ip}:{port}\n"
            f"Código de invitación copiado al portapapeles:\n{invite}\n"
        )
        messagebox.showinfo(
            "ZeroTier Conectado",
            f"Tu IP virtual es: {zt_ip}:{port}\n"
            "Ya se asignó automáticamente al servidor.\n\n"
            "El Código de Invitación (KIRANET-ZT-...) ya se copió a tu portapapeles. Envíalo a tus amigos.",
        )

    def _copy_live_invite(self):
        port = self.active_server_info.get("port", 25565)
        if self.current_invite_code:
            self.clipboard_clear()
            self.clipboard_append(self.current_invite_code)
            messagebox.showinfo(
                "Código de Invitación Copiado",
                f"Se copió el código KIRANET-ZT-... al portapapeles.\n\n"
                f"IP directa del servidor: {self.current_zt_ip}:{port}\n"
                "Envía el código a tus amigos para que lo peguen en KiraNet → Unirse a Servidor.",
            )
            return

        ip = self.active_server_info.get("ip", "127.0.0.1")
        addr = f"{ip}:{port}"
        self.clipboard_clear()
        self.clipboard_append(addr)
        messagebox.showinfo("Dirección Copiada", f"Se copió {addr} al portapapeles.")

    def _open_join_dialog(self):
        """Ventana emergente de un clic para que los amigos se unan a la red ZeroTier."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Unirse a Partida - KiraNet")
        dialog.geometry("530x255")
        dialog.resizable(False, False)
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text="Pega el Código de Invitación de tu amigo:",
            font=("Segoe UI", 16, "bold"),
        ).pack(pady=(22, 8), padx=24, anchor="w")

        code_entry = ctk.CTkEntry(
            dialog,
            width=480,
            height=38,
            placeholder_text="KIRANET-ZT-eyJpcCI6...",
        )
        code_entry.pack(padx=24, pady=(0, 12))

        status_lbl = ctk.CTkLabel(
            dialog,
            text="KiraNet instalará ZeroTier si falta, conectará tu PC y copiará la IP del servidor.",
            font=("Segoe UI", 12),
            text_color="#94A3B8",
        )
        status_lbl.pack(padx=24, pady=(0, 14), anchor="w")

        def join_action():
            raw_code = code_entry.get().strip()
            try:
                data = ZeroTierManager.parse_invite_code(raw_code)
            except Exception as e:
                messagebox.showerror("Código inválido", str(e), parent=dialog)
                return

            join_btn.configure(state="disabled", text="Conectando a ZeroTier...")

            def update_status(msg: str):
                clean = re.sub(r"^\[ZEROTIER[^\]]*\]\s*", "", msg)
                self.after(0, lambda: status_lbl.configure(text=clean, text_color="#38BDF8"))

            def worker():
                try:
                    ZeroTierManager.join_and_get_ip(
                        network_id=data["net"],
                        api_token=data.get("tok", ""),
                        member_name="KiraNet-Friend",
                        log_callback=update_status,
                    )
                    server_addr = f"{data['ip']}:{data['port']}"
                    self.after(0, lambda: self.clipboard_clear())
                    self.after(0, lambda: self.clipboard_append(server_addr))
                    self.after(
                        0,
                        lambda: messagebox.showinfo(
                            "¡Conectado!",
                            f"Ya estás conectado a la red virtual ZeroTier.\n\n"
                            f"Dirección del servidor ({data.get('game', '')}):\n{server_addr}\n\n"
                            "La dirección ya se copió a tu portapapeles. Pégala en el juego y entra.",
                            parent=dialog,
                        ),
                    )
                    self.after(0, dialog.destroy)
                except Exception as e:
                    self.after(
                        0,
                        lambda: messagebox.showerror("Error al conectar", str(e), parent=dialog),
                    )
                    self.after(
                        0,
                        lambda: join_btn.configure(state="normal", text="Unirse y Copiar IP"),
                    )

            threading.Thread(target=worker, daemon=True).start()

        join_btn = ctk.CTkButton(
            dialog,
            text="Unirse y Copiar IP",
            width=480,
            height=42,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 14, "bold"),
            command=join_action,
        )
        join_btn.pack(padx=24)

    # ---------------- CAMBIO ENTRE PANEL DE CONFIGURACIÓN Y PANEL EN VIVO ----------------

    def _switch_to_active_panel(self, game_name: str, server_name: str, port: int, server_ip: str):
        self._build_active_server_panel()

        theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        self.active_status_card.configure(fg_color=theme["card_tint"], border_color=theme["border"])
        self.active_game_badge.configure(text=game_name, text_color=theme["accent"])
        self.active_srv_title.configure(text=server_name)

        display_ip = self.current_zt_ip or server_ip
        self.active_conn_lbl.configure(text=f"IP Servidor: {display_ip}:{port}")
        self.grant_op_btn.configure(fg_color=theme["primary"], hover_color=theme["hover"])

        for w in self.quick_actions_frame.winfo_children():
            w.destroy()

        if game_name == "Minecraft (PaperMC)":
            actions = [
                ("💾 Guardar Mundo", "save-all"),
                ("☀️ Hacer de Día", "time set day"),
                ("🌤️ Despejar Clima", "weather clear"),
                ("📋 Listar Jugadores", "list"),
            ]
        elif game_name == "Project Zomboid":
            actions = [
                ("💾 Guardar Partida", "save"),
                ("👥 Ver Jugadores", "players"),
                ("🌦️ Detener Lluvia", "stoprain"),
                ("📢 Anuncio Global", "servermsg Bienvenidos al servidor KiraNet"),
            ]
        else:
            actions = [
                ("💾 Guardar Mundo", "save"),
                ("ℹ️ Info del Servidor", "info"),
            ]

        for idx, (btn_text, cmd_str) in enumerate(actions):
            r, c = divmod(idx, 2)
            ctk.CTkButton(
                self.quick_actions_frame,
                text=btn_text,
                height=34,
                fg_color=theme["primary"],
                hover_color=theme["hover"],
                font=("Segoe UI", 12, "bold"),
                command=lambda cmd=cmd_str: self._send_server_command(cmd),
            ).grid(row=r, column=c, padx=4, pady=4, sticky="ew")

        self.connected_players.clear()
        self._update_players_ui()

        self.left_panel.grid_forget()
        self.active_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

    def _switch_to_config_panel(self):
        if self.active_panel is not None:
            self.active_panel.grid_forget()
        self.left_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

    # ---------------- COMANDOS Y DETECCIÓN DE JUGADORES EN VIVO ----------------

    def _send_server_command(self, command: str):
        if not self.active_process or self.active_process.poll() is not None:
            self.log_to_console("[AVISO] No hay ningún servidor activo para recibir comandos.")
            return
        try:
            if self.active_process.stdin:
                self.active_process.stdin.write(command.strip() + "\n")
                self.active_process.stdin.flush()
                self.log_to_console(f"> [COMANDO ENVIADO]: {command.strip()}")
        except Exception as e:
            self.log_to_console(f"[ERROR] No se pudo enviar el comando: {e}")

    def _send_chat_message(self):
        msg = self.chat_entry.get().strip()
        if not msg:
            return
        game = self.active_server_info.get("game", "")
        prefix = "servermsg" if game == "Project Zomboid" else "say"
        self._send_server_command(f"{prefix} {msg}")
        self.chat_entry.delete(0, "end")

    def _send_raw_command_from_entry(self):
        cmd = self.cmd_entry.get().strip()
        if not cmd:
            return
        self._send_server_command(cmd)
        self.cmd_entry.delete(0, "end")

    def _grant_player_admin(self):
        player = self.op_player_entry.get().strip()
        if not player:
            return
        game = self.active_server_info.get("game", "")
        if game == "Project Zomboid":
            self._send_server_command(f'setaccesslevel "{player}" admin')
        else:
            self._send_server_command(f"op {player}")
        self.op_player_entry.delete(0, "end")

    def _parse_log_for_players(self, line: str):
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
            self.after(0, self._update_players_ui)

    def _update_players_ui(self):
        count = len(self.connected_players)
        self.players_count_lbl.configure(text=f"Jugadores Conectados ({count})")
        self.players_list_box.configure(state="normal")
        self.players_list_box.delete("1.0", "end")
        if count == 0:
            self.players_list_box.insert("1.0", "Ningún jugador conectado aún...")
        else:
            for p in sorted(self.connected_players):
                self.players_list_box.insert("end", f"  ●  {p}\n")
        self.players_list_box.configure(state="disabled")

    # ---------------- GESTIÓN DE CARPETAS Y SERVIDORES GUARDADOS ----------------

    @staticmethod
    def _sanitize_folder_name(name: str) -> str:
        clean = re.sub(r'[<>:"/\\|?*]', "", name).strip()
        clean = re.sub(r"\s+", "_", clean)
        return clean or "Mi_Servidor"

    def _sync_server_folder_path(self):
        if self._custom_dir_selected:
            return
        selected_game = self.game_menu.get()
        game_slug = GAME_SLUGS.get(selected_game, "otros")
        server_folder = self._sanitize_folder_name(self.motd_entry.get())
        new_path = f"{SERVERS_ROOT.as_posix()}/{game_slug}/{server_folder}"

        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, new_path)

    def _save_server_metadata(self, server_dir: str, meta: dict):
        meta_path = Path(server_dir) / "kiranet_meta.json"
        meta_path.write_text(json.dumps(meta, indent=4, ensure_ascii=False), encoding="utf-8")

    def _refresh_saved_servers(self):
        self.saved_servers_map.clear()
        if SERVERS_ROOT.exists():
            for game_dir in sorted(SERVERS_ROOT.iterdir()):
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

                    if game_name:
                        label = f"[{game_name.split()[0]}] {server_title} ({srv_dir.name})"
                        self.saved_servers_map[label] = {
                            "game": game_name,
                            "name": server_title,
                            "version": version,
                            "port": port,
                            "path": str(srv_dir.as_posix()),
                        }

        if self.saved_servers_map:
            labels = list(self.saved_servers_map.keys())
            self.saved_servers_menu.configure(values=labels)
            self.saved_servers_menu.set(labels[0])
            self.launch_saved_btn.configure(state="normal")
        else:
            self.saved_servers_menu.configure(values=["Sin servidores guardados aún"])
            self.saved_servers_menu.set("Sin servidores guardados aún")
            self.launch_saved_btn.configure(state="disabled")

    def _on_saved_server_select(self, selected_label: str):
        info = self.saved_servers_map.get(selected_label)
        if not info:
            return

        self._custom_dir_selected = True
        self.game_menu.set(info["game"])
        self._apply_game_theme(info["game"])
        self._update_game_icon(info["game"])

        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, info["path"])
        self.motd_entry.delete(0, "end")
        self.motd_entry.insert(0, info["name"])
        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, str(info.get("port", 25565)))
        self._custom_dir_selected = False

        self.log_to_console(
            f"\n[BIBLIOTECA] Servidor seleccionado: {info['name']} ({info['game']}) -> {info['path']}"
        )

    def _start_selected_saved_server(self):
        selected_label = self.saved_servers_menu.get()
        info = self.saved_servers_map.get(selected_label)
        if not info:
            return

        game_name = info["game"]
        target_dir = info["path"]

        if game_name == "Minecraft (PaperMC)":
            server = MinecraftPaperServer(
                server_dir=target_dir, log_callback=self.log_to_console
            )
        else:
            server = SteamGameServer(
                server_dir=target_dir,
                game_name=game_name,
                log_callback=self.log_to_console,
            )

        try:
            self._launch_server_process(
                server,
                game_name=game_name,
                server_name=info["name"],
                port=info.get("port", 25565),
                server_ip=self.ip_entry.get(),
            )
        except Exception as e:
            self.log_to_console(f"[ERROR] No se pudo iniciar el servidor: {e}")
            messagebox.showerror("Error al iniciar", str(e))

    # ---------------- BLOQUEO DE SCROLL ----------------

    def _disable_slider_scroll(self, slider: ctk.CTkSlider):
        def ignore_and_scroll(event):
            try:
                self.left_panel._parent_canvas.yview_scroll(
                    int(-1 * (event.delta / 120)), "units"
                )
            except Exception:
                pass
            return "break"

        slider.bind("<MouseWheel>", ignore_and_scroll)
        if hasattr(slider, "_canvas"):
            slider._canvas.bind("<MouseWheel>", ignore_and_scroll)

    # ---------------- APLICACIÓN DE TEMA POR JUEGO ----------------

    def _apply_game_theme(self, selected_game: str):
        if self._current_theme_game == selected_game:
            return
        self._current_theme_game = selected_game

        theme = GAME_THEMES.get(selected_game, GAME_THEMES["Minecraft (PaperMC)"])
        primary = theme["primary"]
        hover = theme["hover"]
        accent = theme["accent"]
        card_tint = theme["card_tint"]
        border = theme["border"]

        self.game_menu.configure(fg_color=primary, button_color=hover, button_hover_color=primary)
        self.version_menu.configure(fg_color=primary, button_color=hover, button_hover_color=primary)
        self.diff_menu.configure(fg_color=primary, button_color=hover, button_hover_color=primary)
        self.mode_menu.configure(fg_color=primary, button_color=hover, button_hover_color=primary)
        self.browse_btn.configure(fg_color=primary, hover_color=hover)
        self.create_btn.configure(fg_color=primary, hover_color=hover)

        self.ram_slider.configure(progress_color=accent, button_color=primary, button_hover_color=accent)
        self.online_switch.configure(progress_color=primary)

        self.icon_box.configure(fg_color=card_tint, border_color=border)
        self.game_icon_label.configure(text_color=accent)
        self.net_frame.configure(fg_color=card_tint, border_color=border)
        self.net_title_lbl.configure(text_color=accent)
        self.dynamic_frame.configure(border_color=border)
        self.right_panel.configure(border_color=border)

    # ---------------- ANIMACIONES Y NAVEGACIÓN ----------------

    def _animate_welcome_elements(self):
        bg = "#161920"
        UIAnimator.slide_in_card(self.center_card, target_relx=0.5, offset_relx=0.015)

        elements = [
            (self.badge, "widget", "#1E293B", "#38BDF8"),
            (self.welcome_title, "text", "#F8FAFC", None),
            (self.welcome_slogan, "text", "#4CC9F0", None),
            (self.welcome_desc, "text", "#94A3B8", None),
        ]
        for idx, (w, kind, c1, c2) in enumerate(elements):
            delay = 20 + idx * 35
            if kind == "widget":
                UIAnimator.fade_in_widget(w, bg, c1, c2, initial_delay=delay)
            else:
                UIAnimator.fade_in_text(w, bg, c1, initial_delay=delay)

        for i, (card, t_lbl, d_lbl) in enumerate(self.feature_cards):
            delay = 160 + (i * 50)
            UIAnimator.fade_in_widget(card, bg, "#1E222D", initial_delay=delay)
            UIAnimator.fade_in_text(t_lbl, bg, "#F1F5F9", initial_delay=delay + 25)
            UIAnimator.fade_in_text(d_lbl, bg, "#94A3B8", initial_delay=delay + 45)

        UIAnimator.fade_in_widget(
            self.start_btn, bg, "#1F6AA5", "#FFFFFF", initial_delay=320
        )
        UIAnimator.fade_in_widget(
            self.join_friend_btn, bg, "#1E293B", "#38BDF8", initial_delay=360
        )
        UIAnimator.fade_in_text(self.footer_lbl, bg, "#64748B", initial_delay=400)

    def _show_welcome(self):
        self.manager_view.pack_forget()
        self.welcome_view.pack(fill="both", expand=True)
        self._animate_welcome_elements()

    def _show_manager(self):
        self.welcome_view.pack_forget()
        self.manager_view.pack(fill="both", expand=True)

    # ---------------- EJECUCIÓN Y CONTROL DEL SERVIDOR ----------------

    def _launch_server_process(
        self,
        server,
        game_name: str,
        server_name: str,
        port: int,
        server_ip: str,
    ):
        if self.active_process and self.active_process.poll() is None:
            self.log_to_console("[AVISO] Ya hay un servidor en ejecución. Detén el anterior primero.")
            return

        self.active_server_info = {
            "game": game_name,
            "name": server_name,
            "port": port,
            "ip": server_ip,
        }

        self.log_to_console(f"\n[INICIANDO] Arrancando servidor ({game_name} - {server_name})...")
        self.active_process = server.start_server()

        self.after(0, lambda: self.stop_btn.configure(state="normal"))
        self.after(
            0,
            lambda: self._switch_to_active_panel(game_name, server_name, port, server_ip),
        )

        def stream_logs():
            try:
                for line in self.active_process.stdout:
                    clean = line.rstrip()
                    if clean:
                        self.log_to_console(clean)
                        self._parse_log_for_players(clean)
            finally:
                code = self.active_process.wait()
                self.log_to_console(
                    f"\n[DETENIDO] El servidor ({server_name}) finalizó (código {code})."
                )
                self.after(0, lambda: self.stop_btn.configure(state="disabled"))
                self.after(0, self._switch_to_config_panel)

        threading.Thread(target=stream_logs, daemon=True).start()

    def _stop_active_server(self):
        if self.active_process and self.active_process.poll() is None:
            self.log_to_console("\n[SISTEMA] Deteniendo servidor...")
            try:
                if self.active_process.stdin:
                    self.active_process.stdin.write("stop\n")
                    self.active_process.stdin.flush()
            except Exception:
                pass

            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self.active_process.pid)],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

    # ---------------- MÉTODOS DE APOYO ----------------

    def _update_game_icon(self, selected_game: str):
        icon_map = {
            "Minecraft (PaperMC)": BASE_DIR / "assets" / "img" / "minecraft.png",
            "Project Zomboid": BASE_DIR / "assets" / "img" / "zomboid.png",
            "Valheim": BASE_DIR / "assets" / "img" / "valheim.png",
        }
        icon_path = icon_map.get(selected_game)

        if icon_path and icon_path.exists():
            try:
                tk_img = tk.PhotoImage(file=str(icon_path))
                if tk_img.width() > 80:
                    factor = max(1, tk_img.width() // 68)
                    tk_img = tk_img.subsample(factor, factor)
                self.game_icon_label.configure(image=tk_img, text="")
                self.game_icon_label.image = tk_img
                return
            except Exception as e:
                self.log_to_console(
                    f"[AVISO] No se pudo cargar el ícono {icon_path.name}: {e}"
                )

        short_tag = selected_game.split()[0][:2].upper()
        accent = GAME_THEMES.get(selected_game, {}).get("accent", "#4CC9F0")
        self.game_icon_label.configure(
            image="",
            text=short_tag,
            font=("Segoe UI", 22, "bold"),
            text_color=accent,
        )

    def _detect_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            self.ip_entry.delete(0, "end")
            self.ip_entry.insert(0, local_ip)
            self.log_to_console(f"[RED] IP local detectada: {local_ip}.")
        except Exception as e:
            self.log_to_console(f"[RED] No se pudo detectar la IP automáticamente: {e}")

    def _browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self._custom_dir_selected = True
            self.dir_entry.delete(0, "end")
            self.dir_entry.insert(0, folder)

    def _open_target_folder(self):
        path = os.path.abspath(self.dir_entry.get())
        os.makedirs(path, exist_ok=True)
        os.startfile(path)

    def _update_ram_label(self, value):
        self.ram_label.configure(text=f"5. Memoria RAM asignada: {int(value)} GB")

    def _on_game_change(self, selected_game: str):
        self._custom_dir_selected = False
        self._apply_game_theme(selected_game)
        self._update_game_icon(selected_game)
        self._sync_server_folder_path()

        for widget in self.dynamic_frame.winfo_children():
            widget.grid_forget()
            widget.pack_forget()

        default_ports = {
            "Minecraft (PaperMC)": "25565",
            "Project Zomboid": "16261",
            "Valheim": "2456",
        }
        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, default_ports.get(selected_game, "25565"))

        if selected_game == "Minecraft (PaperMC)":
            self.mc_diff_label.grid(row=0, column=0, padx=15, pady=(12, 2), sticky="w")
            self.diff_menu.grid(row=1, column=0, padx=15, pady=(0, 12), sticky="w")

            self.mc_mode_label.grid(row=0, column=1, padx=15, pady=(12, 2), sticky="w")
            self.mode_menu.grid(row=1, column=1, padx=15, pady=(0, 12), sticky="w")

            self.online_switch.grid(
                row=2, column=0, columnspan=2, padx=15, pady=(4, 14), sticky="w"
            )
            self._load_versions_async(selected_game)
        else:
            self.steam_pass_label.pack(anchor="w", padx=15, pady=(12, 4))
            self.steam_pass_entry.pack(anchor="w", padx=15, pady=(0, 14))
            self._load_versions_async(selected_game)

    def _load_versions_async(self, selected_game: str):
        self.version_menu.configure(values=["Cargando..."])
        self.version_menu.set("Cargando...")

        def task():
            try:
                if selected_game == "Minecraft (PaperMC)":
                    versions = MinecraftPaperServer("test_servers").get_available_versions()
                else:
                    versions = SteamGameServer(
                        "test_servers", selected_game
                    ).get_available_versions()

                self.after(0, lambda: self.version_menu.configure(values=versions))
                self.after(0, lambda: self.version_menu.set(versions[0]))
            except Exception as e:
                self.log_to_console(f"[ERROR] No se pudieron cargar versiones: {e}")

        threading.Thread(target=task, daemon=True).start()

    def _start_creation(self):
        selected_game = self.game_menu.get()
        target_dir = self.dir_entry.get()
        selected_version = self.version_menu.get()
        server_name = self.motd_entry.get().strip() or "Servidor KiraNet"
        net_id = self.zt_net_entry.get().strip()
        api_token = self.zt_token_entry.get().strip()

        self.create_btn.configure(
            state="disabled", text="Descargando y configurando..."
        )
        self.log_to_console("\n" + "=" * 60)
        self.log_to_console(
            f"Iniciando creación de servidor: {selected_game} -> {target_dir}"
        )

        def worker():
            try:
                if net_id and not self.current_zt_ip:
                    zt_ip = ZeroTierManager.join_and_get_ip(
                        network_id=net_id,
                        api_token=api_token,
                        member_name="KiraNet-Host",
                        log_callback=self.log_to_console,
                    )
                    self.after(0, lambda: self._on_zerotier_ready(zt_ip, net_id, api_token))
                    server_ip_val = zt_ip
                else:
                    server_ip_val = self.ip_entry.get().strip() or "0.0.0.0"

                config = {
                    "version": selected_version,
                    "motd": server_name,
                    "ram_gb": int(self.ram_slider.get()),
                    "server_ip": server_ip_val,
                    "port": int(self.port_entry.get() or 25565),
                    "max_players": int(self.players_entry.get() or 10),
                    "difficulty": self.diff_menu.get(),
                    "gamemode": self.mode_menu.get(),
                    "online_mode": bool(self.online_switch.get()),
                    "password": self.steam_pass_entry.get(),
                }

                if selected_game == "Minecraft (PaperMC)":
                    server = MinecraftPaperServer(
                        server_dir=target_dir, log_callback=self.log_to_console
                    )
                    self.log_to_console("Descargando archivo server.jar desde PaperMC...")
                    server.download_server(selected_version)
                    server.apply_config(config)
                    self.log_to_console(
                        "Archivos eula.txt, server.properties y start.bat creados."
                    )
                else:
                    server = SteamGameServer(
                        server_dir=target_dir,
                        game_name=selected_game,
                        log_callback=self.log_to_console,
                    )
                    server.download_server(selected_version)
                    server.apply_config(config)

                self._save_server_metadata(
                    target_dir,
                    {
                        "game": selected_game,
                        "name": server_name,
                        "version": selected_version,
                        "port": config["port"],
                        "ram_gb": config["ram_gb"],
                    },
                )
                self.after(0, self._refresh_saved_servers)
                self.after(
                    0,
                    lambda: self.create_btn.configure(
                        state="normal", text="Descargar, Configurar y Ejecutar"
                    ),
                )

                self.log_to_console(
                    "\n[ÉXITO] ¡Servidor instalado y configurado! Ejecutando ahora..."
                )
                self._launch_server_process(
                    server,
                    game_name=selected_game,
                    server_name=server_name,
                    port=config["port"],
                    server_ip=config["server_ip"],
                )
            except Exception as e:
                self.log_to_console(f"\n[ERROR CRÍTICO] {e}")
                self.after(
                    0,
                    lambda: self.create_btn.configure(
                        state="normal", text="Descargar, Configurar y Ejecutar"
                    ),
                )
                self.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=worker, daemon=True).start()