from typing import Callable
import customtkinter as ctk
from PIL import Image, ImageEnhance

from ui.theme import GAME_BACKGROUNDS, GAME_ICONS, GAME_THEMES, NV_STYLE, WELCOME_BG


class WelcomeView(ctk.CTkFrame):
    """Pantalla de inicio estilo NVIDIA Broadcast con tema inicial violeta y persistencia al pasar el mouse."""

    # Paleta neutra/violeta que combina con inicio-fondo.png
    NEUTRAL_THEME = {
        "primary": "#7C3AED",
        "hover": "#6D28D9",
        "accent": "#C084FC",
        "card_tint": "#1E1926",
        "border": "#48346B",
    }

    SHOWCASE_GAMES = [
        ("Minecraft (PaperMC)", "PaperMC · Mods y Plugins"),
        ("Project Zomboid", "Supervivencia · Coop"),
        ("Valheim", "Mundo Abierto · Vikingos"),
        ("Terraria", "Aventura · Sandbox 2D"),
        ("7 Days to Die", "Hordas · Mundo Abierto"),
        ("Left 4 Dead 2", "Campaña · Versus Coop"),
        ("Don't Starve Together", "Supervivencia · Klei"),
    ]

    FEATURES = [
        ("🌐", "Sin Port-Forwarding", "Red virtual P2P ZeroTier en un clic"),
        ("🧠", "RAM Inteligente", "Detección exacta y consola en vivo"),
        ("⌨️", "Consola & Comandos", "Autocompletado por cada juego"),
        ("⚡", "Instalación Auto", "Descarga binarios y crea configs"),
        ("📚", "Biblioteca Local", "Guarda y relanza tus servidores"),
        ("🛡️", "Control Total", "Administra jugadores y permisos"),
    ]

    def __init__(
        self,
        master,
        on_start_manager: Callable[[], None],
        on_open_join: Callable[[], None],
        on_open_installed: Callable[[], None] | None = None,
        **kwargs,
    ):
        super().__init__(master, fg_color=NV_STYLE["bg_root"], corner_radius=0, **kwargs)
        self.on_start_manager = on_start_manager
        self.on_open_join = on_open_join
        self.on_open_installed = on_open_installed

        self._bg_cache: dict[str, ctk.CTkImage] = {}
        self._active_preview_game: str | None = None

        # 1. Fondo dinámico a pantalla completa (1600x900)
        self.bg_label = ctk.CTkLabel(self, text="")
        self.bg_label.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        # 2. Contenedor principal centrado con estructura limpia
        self.center_shell = ctk.CTkFrame(
            self,
            width=1120,
            height=680,
            fg_color=NV_STYLE["bg_surface"],
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=self.NEUTRAL_THEME["border"],
        )
        self.center_shell.place(relx=0.5, rely=0.5, anchor="center")
        self.center_shell.pack_propagate(False)

        # ---------------- BARRA SUPERIOR DE ESTADO ----------------
        top_bar = ctk.CTkFrame(
            self.center_shell,
            height=46,
            fg_color="#161616",
            corner_radius=0,
        )
        top_bar.pack(fill="x", padx=1, pady=(1, 0))
        top_bar.pack_propagate(False)

        self.top_brand_lbl = ctk.CTkLabel(
            top_bar,
            text="⚡  KIRANET DEDICATED SERVER STUDIO",
            font=("Segoe UI", 11, "bold"),
            text_color=self.NEUTRAL_THEME["accent"],
        )
        self.top_brand_lbl.pack(side="left", padx=22)

        self.status_pill = ctk.CTkLabel(
            top_bar,
            text="●  P2P ZEROTIER READY  ·  STEAMCMD INTEGRADO",
            font=("Consolas", 11, "bold"),
            text_color=NV_STYLE["text_secondary"],
        )
        self.status_pill.pack(side="right", padx=22)

        ctk.CTkFrame(self.center_shell, height=1, fg_color="#2C2C2C", corner_radius=0).pack(fill="x")

        # ---------------- CUERPO PRINCIPAL EN 2 COLUMNAS ----------------
        body = ctk.CTkFrame(self.center_shell, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=36, pady=24)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        # === COLUMNA IZQUIERDA: HERO, ACCIONES Y 6 FEATURE CARDS (2x3) ===
        left_col = ctk.CTkFrame(body, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 28))

        self.welcome_kicker_lbl = ctk.CTkLabel(
            left_col,
            text="BIENVENIDO A KIRANET",
            font=("Segoe UI", 12, "bold"),
            text_color=self.NEUTRAL_THEME["accent"],
        )
        self.welcome_kicker_lbl.pack(anchor="w", pady=(0, 2))

        ctk.CTkLabel(
            left_col,
            text="Crea, configura y despliega\ntu propio servidor dedicado",
            font=("Segoe UI", 32, "bold"),
            text_color=NV_STYLE["text_primary"],
            justify="left",
        ).pack(anchor="w")

        ctk.CTkLabel(
            left_col,
            text=(
                "Administra tus mundos multijugador desde un solo panel: descarga binarios\n"
                "automáticamente, ajusta la RAM de tu PC y conecta a tus amigos sin abrir puertos."
            ),
            font=("Segoe UI", 13),
            text_color=NV_STYLE["text_secondary"],
            justify="left",
        ).pack(anchor="w", pady=(8, 16))

        # Botones principales sincronizados con el tema activo
        actions_frame = ctk.CTkFrame(left_col, fg_color="transparent")
        actions_frame.pack(fill="x", pady=(0, 14))

        self.host_btn = ctk.CTkButton(
            actions_frame,
            text="🚀  CREAR O ADMINISTRAR SERVIDOR",
            height=44,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=self.NEUTRAL_THEME["primary"],
            hover_color=self.NEUTRAL_THEME["hover"],
            text_color="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
            command=self.on_start_manager,
        )
        self.host_btn.pack(fill="x", pady=(0, 8))

        secondary_row = ctk.CTkFrame(actions_frame, fg_color="transparent")
        secondary_row.pack(fill="x")
        secondary_row.grid_columnconfigure((0, 1), weight=1)

        self.installed_btn = ctk.CTkButton(
            secondary_row,
            text="📦  SERVIDORES INSTALADOS",
            height=40,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=self.NEUTRAL_THEME["card_tint"],
            hover_color=self.NEUTRAL_THEME["hover"],
            border_width=1,
            border_color=self.NEUTRAL_THEME["border"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 12, "bold"),
            command=self._handle_open_installed,
        )
        self.installed_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.join_btn = ctk.CTkButton(
            secondary_row,
            text="🔗  UNIRSE CON CÓDIGO",
            height=40,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=self.NEUTRAL_THEME["card_tint"],
            hover_color=self.NEUTRAL_THEME["hover"],
            border_width=1,
            border_color=self.NEUTRAL_THEME["border"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 12, "bold"),
            command=self.on_open_join,
        )
        self.join_btn.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        # Cuadrícula 2x3 de 6 Tarjetas de Características (Feature Cards)
        features_grid = ctk.CTkFrame(left_col, fg_color="transparent")
        features_grid.pack(fill="both", expand=True, pady=(4, 0))
        features_grid.grid_columnconfigure((0, 1, 2), weight=1)
        features_grid.grid_rowconfigure((0, 1), weight=1)

        for idx, (icon, title, desc) in enumerate(self.FEATURES):
            r, c = divmod(idx, 3)
            card = ctk.CTkFrame(
                features_grid,
                fg_color="#171717",
                corner_radius=NV_STYLE["radius_card"],
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
            )
            card.grid(
                row=r,
                column=c,
                sticky="nsew",
                padx=(0 if c == 0 else 5, 5 if c < 2 else 0),
                pady=(0 if r == 0 else 5, 5 if r == 0 else 0),
            )

            ctk.CTkLabel(
                card,
                text=f"{icon}  {title}",
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
            ).pack(anchor="w", padx=12, pady=(10, 2))

            ctk.CTkLabel(
                card,
                text=desc,
                font=("Segoe UI", 11),
                text_color=NV_STYLE["text_secondary"],
                wraplength=165,
                justify="left",
            ).pack(anchor="w", padx=12, pady=(0, 10))

        # === COLUMNA DERECHA: JUEGOS SOPORTADOS (INTERACTIVO Y PERSISTENTE) ===
        self.right_card = ctk.CTkFrame(
            body,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.right_card.grid(row=0, column=1, sticky="nsew")

        r_header = ctk.CTkFrame(self.right_card, fg_color="transparent")
        r_header.pack(fill="x", padx=18, pady=(16, 8))

        self.games_header_lbl = ctk.CTkLabel(
            r_header,
            text="🎮  JUEGOS COMPATIBLES",
            font=("Segoe UI", 12, "bold"),
            text_color=self.NEUTRAL_THEME["accent"],
        )
        self.games_header_lbl.pack(side="left")

        ctk.CTkLabel(
            r_header,
            text=f"{len(self.SHOWCASE_GAMES)} motores",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        ).pack(side="right")

        ctk.CTkFrame(self.right_card, height=1, fg_color="#262626", corner_radius=0).pack(
            fill="x", padx=18, pady=(0, 8)
        )

        self.game_rows: list[tuple[str, ctk.CTkFrame, ctk.CTkLabel]] = []
        for game_name, subtitle in self.SHOWCASE_GAMES:
            row = ctk.CTkFrame(
                self.right_card,
                height=58,
                fg_color="#1E1E1E",
                corner_radius=NV_STYLE["radius_control"],
                border_width=1,
                border_color="#2A2A2A",
            )
            row.pack(fill="x", padx=18, pady=4)
            row.pack_propagate(False)

            icon_lbl = ctk.CTkLabel(row, text="", width=36, height=36)
            icon_lbl.pack(side="left", padx=(12, 10))
            self._load_small_icon(game_name, icon_lbl)

            txt_box = ctk.CTkFrame(row, fg_color="transparent")
            txt_box.pack(side="left", fill="both", expand=True, pady=8)

            name_lbl = ctk.CTkLabel(
                txt_box,
                text=game_name,
                font=("Segoe UI", 13, "bold"),
                text_color=NV_STYLE["text_primary"],
                anchor="w",
            )
            name_lbl.pack(fill="x")

            sub_lbl = ctk.CTkLabel(
                txt_box,
                text=subtitle,
                font=("Segoe UI", 11),
                text_color=NV_STYLE["text_secondary"],
                anchor="w",
            )
            sub_lbl.pack(fill="x")

            badge_lbl = ctk.CTkLabel(
                row,
                text="LISTO",
                font=("Consolas", 10, "bold"),
                text_color=GAME_THEMES.get(game_name, {}).get("accent", "#76B900"),
            )
            badge_lbl.pack(side="right", padx=14)

            # Al pasar el mouse o hacer clic, fija ese juego hasta pasar por otro
            for widget in (row, icon_lbl, txt_box, name_lbl, sub_lbl, badge_lbl):
                widget.bind("<Enter>", lambda _e, g=game_name: self._preview_game_theme(g))
                widget.bind("<Button-1>", lambda _e, g=game_name: self._preview_game_theme(g))

            self.game_rows.append((game_name, row, badge_lbl))

        self._set_neutral_background()

    def _handle_open_installed(self):
        if self.on_open_installed:
            self.on_open_installed()

    # ---------------- FONDO E ÍCONOS ----------------

    def _load_small_icon(self, game_name: str, target_label: ctk.CTkLabel):
        icon_path = GAME_ICONS.get(game_name)
        if icon_path and icon_path.exists():
            try:
                with Image.open(icon_path) as img:
                    ctk_icon = ctk.CTkImage(
                        light_image=img.copy(), dark_image=img.copy(), size=(32, 32)
                    )
                    target_label.configure(image=ctk_icon, text="")
                    return
            except Exception:
                pass

        short_tag = game_name.split()[0][:2].upper()
        accent = GAME_THEMES.get(game_name, {}).get("accent", "#76B900")
        target_label.configure(
            image=None, text=short_tag, font=("Segoe UI", 14, "bold"), text_color=accent
        )

    def _load_cached_bg(self, cache_key: str, image_path) -> ctk.CTkImage | None:
        if cache_key in self._bg_cache:
            return self._bg_cache[cache_key]

        if not image_path or not image_path.exists():
            return None

        try:
            with Image.open(image_path) as img:
                rgb = img.convert("RGB").resize((1600, 900), Image.Resampling.BILINEAR)
                darkened = ImageEnhance.Brightness(rgb).enhance(0.38)
                ctk_img = ctk.CTkImage(
                    light_image=darkened, dark_image=darkened, size=(1600, 900)
                )
                self._bg_cache[cache_key] = ctk_img
                return ctk_img
        except Exception:
            return None

    def _apply_palette(self, theme: dict):
        self.center_shell.configure(border_color=theme["border"])
        self.top_brand_lbl.configure(text_color=theme["accent"])
        self.welcome_kicker_lbl.configure(text_color=theme["accent"])
        self.games_header_lbl.configure(text_color=theme["accent"])

        self.host_btn.configure(
            fg_color=theme["primary"],
            hover_color=theme["hover"],
        )
        self.installed_btn.configure(
            fg_color=theme["card_tint"],
            hover_color=theme["hover"],
            border_color=theme["border"],
        )
        self.join_btn.configure(
            fg_color=theme["card_tint"],
            hover_color=theme["hover"],
            border_color=theme["border"],
        )

    def _set_neutral_background(self):
        self._active_preview_game = None
        bg_img = self._load_cached_bg("__neutral__", WELCOME_BG)
        if bg_img:
            self.bg_label.configure(image=bg_img, text="")

        self._apply_palette(self.NEUTRAL_THEME)
        for _g_name, row, _badge in self.game_rows:
            row.configure(fg_color="#1E1E1E", border_color="#2A2A2A")

    def _preview_game_theme(self, game_name: str):
        if self._active_preview_game == game_name:
            return
        self._active_preview_game = game_name

        bg_img = self._load_cached_bg(game_name, GAME_BACKGROUNDS.get(game_name))
        if bg_img:
            self.bg_label.configure(image=bg_img, text="")

        theme = GAME_THEMES.get(game_name, self.NEUTRAL_THEME)
        self._apply_palette(theme)

        for g_name, row, _badge in self.game_rows:
            if g_name == game_name:
                row.configure(fg_color="#252525", border_color=theme["border"])
            else:
                row.configure(fg_color="#1E1E1E", border_color="#2A2A2A")

    # ---------------- ANIMACIÓN DE ENTRADA ----------------

    def play_intro_animation(self):
        self._set_neutral_background()