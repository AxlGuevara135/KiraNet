from typing import Callable
import customtkinter as ctk

from utils.animations import UIAnimator


class WelcomeView(ctk.CTkFrame):
    """Vista inicial de bienvenida con acceso a creación de servidores o unión por código."""

    def __init__(
        self,
        master,
        on_start_manager: Callable[[], None],
        on_open_join: Callable[[], None],
        **kwargs,
    ):
        super().__init__(master, fg_color="#161920", **kwargs)
        self.on_start_manager = on_start_manager
        self.on_open_join = on_open_join

        self.center_card = ctk.CTkFrame(self, corner_radius=0, fg_color="#161920")
        self.center_card.place(relx=0.515, rely=0.5, anchor="center", relwidth=1.0, relheight=1.0)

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
            command=self.on_start_manager,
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
            command=self.on_open_join,
        )
        self.join_friend_btn.pack(pady=(0, 12))

        self.footer_lbl = ctk.CTkLabel(
            self.center_card,
            text="KiraNet v1.0 • Compatible con Windows",
            font=("Segoe UI", 12),
            text_color="#161920",
        )
        self.footer_lbl.pack(side="bottom", pady=24)

    def play_intro_animation(self):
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

        UIAnimator.fade_in_widget(self.start_btn, bg, "#1F6AA5", "#FFFFFF", initial_delay=320)
        UIAnimator.fade_in_widget(self.join_friend_btn, bg, "#1E293B", "#38BDF8", initial_delay=360)
        UIAnimator.fade_in_text(self.footer_lbl, bg, "#64748B", initial_delay=400)