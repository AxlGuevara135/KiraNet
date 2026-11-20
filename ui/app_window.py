import os
import socket
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk

from games.minecraft_paper import MinecraftPaperServer
from games.steam_server import SteamGameServer
from utils.animations import UIAnimator

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BASE_DIR = Path(__file__).resolve().parent.parent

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

        self.main_container = ctk.CTkFrame(self, fg_color="#161920")
        self.main_container.pack(fill="both", expand=True)

        self.welcome_view = ctk.CTkFrame(self.main_container, fg_color="#161920")
        self.manager_view = ctk.CTkFrame(self.main_container, fg_color="#242424")

        self._build_welcome_view()
        self._build_manager_view()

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
            text="  GAME SERVER DEPLOYER & NETWORK MANAGER  ",
            font=("Segoe UI", 12, "bold"),
            fg_color="#161920",
            text_color="#161920",
            corner_radius=8,
            height=28,
        )
        self.badge.pack(pady=(85, 18))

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
        self.welcome_desc.pack(pady=(0, 45))

        cards_frame = ctk.CTkFrame(self.center_card, fg_color="transparent")
        cards_frame.pack(padx=140, pady=(0, 48), fill="x")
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
                "3. Listo para Redes Virtuales",
                "Configura puertos e IP de enlace (0.0.0.0) compatible con LAN, ZeroTier, Radmin VPN o túneles como Playit.gg.",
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
            width=340,
            height=58,
            corner_radius=12,
            fg_color="#161920",
            text_color="#161920",
            font=("Segoe UI", 18, "bold"),
            command=self._show_manager,
        )
        self.start_btn.pack(pady=(5, 15))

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

        # ================= PANEL IZQUIERDO: CONFIGURACIÓN =================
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
        header_frame.pack(fill="x", padx=20, pady=(10, 15))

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
        self.game_menu.pack(padx=20, pady=(6, 16), anchor="w")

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
        self.dir_entry.insert(0, "test_servers/servidor_minecraft")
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

        # 5. RAM asignada (Bloqueada contra la rueda del mouse)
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

        # Desactivar que la rueda del ratón cambie el valor de la RAM
        self._disable_slider_scroll(self.ram_slider)

        # 6. SECCIÓN DE RED Y CONECTIVIDAD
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
            text="IP de enlace (0.0.0.0 = Todas / ZeroTier):",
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
        self.players_entry.grid(row=4, column=0, sticky="w", padx=15, pady=(2, 10))

        tip_label = ctk.CTkLabel(
            self.net_frame,
            text="Tip: Si no tienes IP pública (CGNAT), usa ZeroTier, Radmin VPN o Playit.gg.\nDeja 0.0.0.0 para que el servidor acepte conexiones de tu red virtual.",
            font=("Segoe UI", 11),
            text_color="#A0AAB2",
            justify="left",
        )
        tip_label.grid(row=5, column=0, columnspan=3, sticky="w", padx=15, pady=(0, 12))

        # 7. Contenedor dinámico según el juego elegido
        self.dynamic_frame = ctk.CTkFrame(
            self.left_panel,
            fg_color="#1E1E24",
            corner_radius=10,
            border_width=1,
            border_color="#22543D",
        )
        self.dynamic_frame.pack(fill="x", padx=20, pady=(0, 16))

        # --- Widgets exclusivos de Minecraft ---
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

        # --- Widgets exclusivos de Steam (Zomboid / Valheim) ---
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

        # Lista agrupada de todos los controles configurables para bloquearlos en ejecución
        self.config_controls = [
            self.back_btn,
            self.game_menu,
            self.dir_entry,
            self.browse_btn,
            self.version_menu,
            self.motd_entry,
            self.ram_slider,
            self.ip_entry,
            self.detect_ip_btn,
            self.port_entry,
            self.players_entry,
            self.diff_menu,
            self.mode_menu,
            self.online_switch,
            self.steam_pass_entry,
            self.create_btn,
        ]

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
            "KiraNet listo. Selecciona un juego, ajusta la red y presiona 'Descargar, Configurar y Ejecutar'."
        )

        self._on_game_change("Minecraft (PaperMC)")

    # ---------------- BLOQUEO DE CONTROLES Y SCROLL ----------------

    def _disable_slider_scroll(self, slider: ctk.CTkSlider):
        """Evita que la rueda del mouse altere el slider y redirige el scroll al panel."""
        def ignore_and_scroll(event):
            try:
                self.left_panel._parent_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass
            return "break"

        slider.bind("<MouseWheel>", ignore_and_scroll)
        if hasattr(slider, "_canvas"):
            slider._canvas.bind("<MouseWheel>", ignore_and_scroll)

    def _set_controls_locked(self, locked: bool):
        """Bloquea o desbloquea todos los parámetros mientras el servidor corre."""
        state = "disabled" if locked else "normal"
        for widget in self.config_controls:
            try:
                widget.configure(state=state)
            except Exception:
                pass

        if locked:
            self.create_btn.configure(text="Servidor en Ejecución...")
        else:
            self.create_btn.configure(text="Descargar, Configurar y Ejecutar")

    # ---------------- APLICACIÓN DE TEMA POR JUEGO ----------------

    def _apply_game_theme(self, selected_game: str):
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
        UIAnimator.slide_in_card(self.center_card, target_relx=0.5, offset_relx=0.025)

        elements = [
            (self.badge, "widget", "#1E293B", "#38BDF8"),
            (self.welcome_title, "text", "#F8FAFC", None),
            (self.welcome_slogan, "text", "#4CC9F0", None),
            (self.welcome_desc, "text", "#94A3B8", None),
        ]
        for idx, (w, kind, c1, c2) in enumerate(elements):
            delay = 50 + idx * 70
            UIAnimator.slide_from_right(w, offset_px=50, initial_delay=delay)
            if kind == "widget":
                UIAnimator.fade_in_widget(w, bg, c1, c2, initial_delay=delay)
            else:
                UIAnimator.fade_in_text(w, bg, c1, initial_delay=delay)

        for i, (card, t_lbl, d_lbl) in enumerate(self.feature_cards):
            delay = 340 + (i * 110)
            UIAnimator.slide_from_right(card, offset_px=50, initial_delay=delay)
            UIAnimator.fade_in_widget(card, bg, "#1E222D", initial_delay=delay)
            UIAnimator.fade_in_text(t_lbl, bg, "#F1F5F9", initial_delay=delay + 60)
            UIAnimator.fade_in_text(d_lbl, bg, "#94A3B8", initial_delay=delay + 100)

        UIAnimator.slide_from_right(self.start_btn, offset_px=50, initial_delay=680)
        UIAnimator.fade_in_widget(
            self.start_btn, bg, "#1F6AA5", "#FFFFFF", initial_delay=680
        )
        UIAnimator.fade_in_text(self.footer_lbl, bg, "#64748B", initial_delay=750)

    def _animate_manager_elements(self):
        UIAnimator.reveal_container(
            self.manager_view, bg_hex="#242424", stagger_ms=16, slide_px=55
        )

    def _show_welcome(self):
        self.manager_view.pack_forget()
        self.welcome_view.pack(fill="both", expand=True)
        self._animate_welcome_elements()

    def _show_manager(self):
        self.welcome_view.pack_forget()
        self.manager_view.pack(fill="both", expand=True)
        self._animate_manager_elements()

    # ---------------- EJECUCIÓN Y CONTROL DEL SERVIDOR ----------------

    def _launch_server_process(self, server, game_name: str):
        if self.active_process and self.active_process.poll() is None:
            self.log_to_console("[AVISO] Ya hay un servidor en ejecución. Detén el anterior primero.")
            return

        self.log_to_console(f"\n[INICIANDO] Arrancando servidor de {game_name} con tu configuración...")
        self.active_process = server.start_server()
        self.after(0, lambda: self.stop_btn.configure(state="normal"))
        self.after(0, lambda: self._set_controls_locked(True))

        def stream_logs():
            try:
                for line in self.active_process.stdout:
                    clean = line.rstrip()
                    if clean:
                        self.log_to_console(clean)
            finally:
                code = self.active_process.wait()
                self.log_to_console(f"\n[DETENIDO] El servidor de {game_name} finalizó (código {code}).")
                self.after(0, lambda: self.stop_btn.configure(state="disabled"))
                self.after(0, lambda: self._set_controls_locked(False))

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
            self.log_to_console(
                f"[RED] IP local detectada: {local_ip} (Si usas ZeroTier, puedes pegar tu IP de ZeroTier aquí o usar 0.0.0.0)."
            )
        except Exception as e:
            self.log_to_console(f"[RED] No se pudo detectar la IP automáticamente: {e}")

    def log_to_console(self, message: str):
        def append():
            self.console_box.insert("end", message + "\n")
            self.console_box.see("end")

        self.after(0, append)

    def _clear_console(self):
        self.console_box.delete("1.0", "end")

    def _browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.dir_entry.delete(0, "end")
            self.dir_entry.insert(0, folder)

    def _open_target_folder(self):
        path = os.path.abspath(self.dir_entry.get())
        os.makedirs(path, exist_ok=True)
        os.startfile(path)

    def _update_ram_label(self, value):
        self.ram_label.configure(text=f"5. Memoria RAM asignada: {int(value)} GB")

    def _on_game_change(self, selected_game: str):
        self._apply_game_theme(selected_game)
        self._update_game_icon(selected_game)

        for widget in self.dynamic_frame.winfo_children():
            widget.grid_forget()
            widget.pack_forget()

        slug = selected_game.lower().split()[0]
        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, f"test_servers/servidor_{slug}")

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

        self._set_controls_locked(True)
        self.create_btn.configure(text="Procesando... Revisa la terminal")
        self.log_to_console("\n" + "=" * 60)
        self.log_to_console(
            f"Iniciando creación de servidor: {selected_game} ({selected_version})"
        )

        config = {
            "motd": self.motd_entry.get(),
            "ram_gb": int(self.ram_slider.get()),
            "server_ip": self.ip_entry.get(),
            "port": int(self.port_entry.get() or 25565),
            "max_players": int(self.players_entry.get() or 10),
            "difficulty": self.diff_menu.get(),
            "gamemode": self.mode_menu.get(),
            "online_mode": bool(self.online_switch.get()),
            "password": self.steam_pass_entry.get(),
        }

        def worker():
            try:
                if selected_game == "Minecraft (PaperMC)":
                    server = MinecraftPaperServer(server_dir=target_dir)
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

                self.log_to_console(
                    "\n[ÉXITO] ¡Servidor instalado y configurado! Ejecutando ahora..."
                )
                self._launch_server_process(server, selected_game)
            except Exception as e:
                self.log_to_console(f"\n[ERROR CRÍTICO] {e}")
                self.after(0, lambda: self._set_controls_locked(False))
                self.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=worker, daemon=True).start()