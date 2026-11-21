import os
import socket
import threading
import webbrowser
from tkinter import filedialog, messagebox
from typing import Callable
import customtkinter as ctk
from PIL import Image

from core.server_store import ServerStore
from games.minecraft_paper import MinecraftPaperServer
from games.steam_server import SteamGameServer
from ui.theme import DEFAULT_PORTS, GAME_ICONS, GAME_THEMES, NV_STYLE
from utils.zerotier_manager import ZeroTierManager


class ConfigPanel(ctk.CTkScrollableFrame):
    """Panel de configuración con diseño limpio tipo NVIDIA Broadcast."""

    def __init__(
        self,
        master,
        store: ServerStore,
        on_back_welcome: Callable[[], None],
        on_log: Callable[[str], None],
        on_theme_changed: Callable[[str, str], None],
        on_launch_requested: Callable[[object, str, str, int, str, str], None],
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

        self.saved_servers_map: dict[str, dict] = {}
        self._custom_dir_selected = False
        self._current_theme_game = ""
        self.current_zt_ip = ""
        self.current_invite_code = ""

        self._build_ui()
        self._on_game_change("Minecraft (PaperMC)")
        self.refresh_saved_servers()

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
            text="DEDICATED SERVER STUDIO",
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
            text="Despliegue automático de servidores y red P2P sin abrir puertos",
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
            text="SERVIDORES GUARDADOS",
            font=("Segoe UI", 12, "bold"),
            text_color="#76B900",
        )
        self.sec_saved_lbl.pack(anchor="w", padx=20, pady=(0, 6))

        saved_row = ctk.CTkFrame(self, fg_color="transparent")
        saved_row.pack(fill="x", padx=20, pady=(0, 4))

        self.saved_servers_menu = ctk.CTkOptionMenu(
            saved_row,
            values=["Sin servidores guardados aún"],
            width=355,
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

        self._add_divider()

        # ---------------- SECCIÓN: PERFIL DE JUEGO Y PARÁMETROS ----------------
        self.sec_game_lbl = ctk.CTkLabel(
            self,
            text="PERFIL DEL SERVIDOR",
            font=("Segoe UI", 12, "bold"),
            text_color="#76B900",
        )
        self.sec_game_lbl.pack(anchor="w", padx=20, pady=(0, 6))

        self.game_menu = ctk.CTkOptionMenu(
            self,
            values=["Minecraft (PaperMC)", "Project Zomboid", "Valheim"],
            width=500,
            height=40,
            corner_radius=NV_STYLE["radius_control"],
            font=("Segoe UI", 14, "bold"),
            dropdown_font=("Segoe UI", 13),
            command=self._on_game_change,
        )
        self.game_menu.pack(padx=20, pady=(0, 12), anchor="w")

        # Carpeta
        ctk.CTkLabel(
            self,
            text="Directorio de instalación",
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
            text="Examinar",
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
            text="Versión / Rama",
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
            text="Nombre visible del servidor",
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

        # RAM Slider estilo NVIDIA
        ram_header = ctk.CTkFrame(self, fg_color="transparent")
        ram_header.pack(fill="x", padx=20)
        ctk.CTkLabel(
            ram_header,
            text="Asignación de Memoria RAM",
            font=("Segoe UI", 13, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(side="left")
        self.ram_value_lbl = ctk.CTkLabel(
            ram_header,
            text="4 GB",
            font=("Consolas", 13, "bold"),
            text_color="#76B900",
        )
        self.ram_value_lbl.pack(side="right", padx=(0, 20))

        self.ram_slider = ctk.CTkSlider(
            self,
            from_=2,
            to=16,
            number_of_steps=14,
            width=500,
            height=16,
            command=self._update_ram_label,
        )
        self.ram_slider.set(4)
        self.ram_slider.pack(padx=20, pady=(6, 4), anchor="w")
        self._disable_slider_scroll(self.ram_slider)

        self._add_divider()

        # ---------------- SECCIÓN: RED P2P Y ZEROTIER ----------------
        self.net_title_lbl = ctk.CTkLabel(
            self,
            text="RED P2P Y CONEXIÓN (ZEROTIER ONE)",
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

        ctk.CTkLabel(
            self.net_frame,
            text="IP del servidor (automática con ZeroTier)",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(10, 2))

        self.ip_entry = ctk.CTkEntry(
            self.net_frame,
            width=215,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.ip_entry.insert(0, "0.0.0.0")
        self.ip_entry.grid(row=1, column=0, sticky="w", padx=(14, 5), pady=(0, 8))

        ctk.CTkButton(
            self.net_frame,
            text="IP Local",
            width=95,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            command=self._detect_local_ip,
        ).grid(row=1, column=1, sticky="w", padx=5, pady=(0, 8))

        ctk.CTkLabel(
            self.net_frame,
            text="Puerto",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).grid(row=0, column=2, sticky="w", padx=8, pady=(10, 2))
        self.port_entry = ctk.CTkEntry(
            self.net_frame,
            width=110,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.port_entry.insert(0, "25565")
        self.port_entry.grid(row=1, column=2, sticky="w", padx=8, pady=(0, 8))

        ctk.CTkLabel(
            self.net_frame,
            text="Máx. Jugadores",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).grid(row=2, column=0, sticky="w", padx=14)
        self.players_entry = ctk.CTkEntry(
            self.net_frame,
            width=100,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.players_entry.insert(0, "10")
        self.players_entry.grid(row=3, column=0, sticky="w", padx=14, pady=(2, 8))

        zt_header = ctk.CTkFrame(self.net_frame, fg_color="transparent")
        zt_header.grid(row=4, column=0, columnspan=3, sticky="ew", padx=14, pady=(4, 4))

        ctk.CTkLabel(
            zt_header,
            text="Red Virtual P2P",
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            zt_header,
            text="Crear Red Gratis en ZeroTier ↗",
            width=205,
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

        self.zt_net_entry = ctk.CTkEntry(
            self.net_frame,
            width=215,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            placeholder_text="Network ID (16 caracteres)",
        )
        self.zt_net_entry.grid(row=5, column=0, sticky="w", padx=(14, 5), pady=(2, 6))

        self.zt_token_entry = ctk.CTkEntry(
            self.net_frame,
            width=235,
            height=32,
            show="*",
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            placeholder_text="API Token (Opcional)",
        )
        self.zt_token_entry.grid(row=5, column=1, columnspan=2, sticky="w", padx=5, pady=(2, 6))

        self.connect_zt_btn = ctk.CTkButton(
            self.net_frame,
            text="Conectar ZeroTier y Asignar IP Virtual",
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color="#4A4A4A",
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 12, "bold"),
            command=self._connect_zerotier_host,
        )
        self.connect_zt_btn.grid(row=6, column=0, columnspan=3, sticky="ew", padx=14, pady=(2, 12))

        self._add_divider()

        # ---------------- SECCIÓN: REGLAS DEL JUEGO ----------------
        self.sec_rules_lbl = ctk.CTkLabel(
            self,
            text="REGLAS Y MODO DE JUEGO",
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
            text="Dificultad",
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
            text="Modo de juego",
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
            text="Verificar cuentas oficiales (online-mode)",
            font=("Segoe UI", 13),
            text_color=NV_STYLE["text_primary"],
        )
        self.online_switch.select()

        self.steam_pass_label = ctk.CTkLabel(
            self.dynamic_frame,
            text="Contraseña del servidor / Admin (mín. 5 caracteres)",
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
        self.create_btn = ctk.CTkButton(
            self,
            text="DESCARGAR, CONFIGURAR Y EJECUTAR",
            height=44,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C9A2A",
            hover_color="#3B7A20",
            text_color="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
            command=self._start_creation,
        )
        self.create_btn.pack(padx=20, pady=(4, 8), fill="x")

        ctk.CTkButton(
            self,
            text="Abrir Carpeta del Servidor",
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
                self.on_log(f"[ERROR ZEROTIER] {e}")
                self.after(0, lambda: messagebox.showerror("Error ZeroTier", str(e)))
            finally:
                self.after(
                    0,
                    lambda: self.connect_zt_btn.configure(
                        state="normal",
                        text="Conectar ZeroTier y Asignar IP Virtual",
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
        new_path = self.store.build_default_path(self.game_menu.get(), self.motd_entry.get())
        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, new_path)

    def refresh_saved_servers(self):
        self.saved_servers_map = self.store.list_saved_servers()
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

        self.on_log(
            f"\n[BIBLIOTECA] Servidor seleccionado: {info['name']} ({info['game']}) -> {info['path']}"
        )

    def _start_selected_saved_server(self):
        info = self.saved_servers_map.get(self.saved_servers_menu.get())
        if not info:
            return

        game_name = info["game"]
        target_dir = info["path"]
        server = (
            MinecraftPaperServer(server_dir=target_dir, log_callback=self.on_log)
            if game_name == "Minecraft (PaperMC)"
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

        # Encabezados de sección en mayúsculas (estilo NVIDIA Broadcast)
        self.hero_badge_lbl.configure(text_color=accent)
        self.sec_saved_lbl.configure(text_color=accent)
        self.sec_game_lbl.configure(text_color=accent)
        self.net_title_lbl.configure(text_color=accent)
        self.sec_rules_lbl.configure(text_color=accent)
        self.ram_value_lbl.configure(text_color=accent)

        # Botones principales y selectores con estilo plano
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

    def _update_ram_label(self, value):
        self.ram_value_lbl.configure(text=f"{int(value)} GB")

    def _on_game_change(self, selected_game: str):
        self._custom_dir_selected = False
        self._apply_game_theme(selected_game)
        self._update_game_icon(selected_game)
        self._sync_server_folder_path()

        for widget in self.dynamic_frame.winfo_children():
            widget.grid_forget()
            widget.pack_forget()

        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, DEFAULT_PORTS.get(selected_game, "25565"))

        if selected_game == "Minecraft (PaperMC)":
            self.mc_diff_label.grid(row=0, column=0, padx=14, pady=(10, 2), sticky="w")
            self.diff_menu.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="w")
            self.mc_mode_label.grid(row=0, column=1, padx=14, pady=(10, 2), sticky="w")
            self.mode_menu.grid(row=1, column=1, padx=14, pady=(0, 10), sticky="w")
            self.online_switch.grid(row=2, column=0, columnspan=2, padx=14, pady=(4, 12), sticky="w")
        else:
            self.steam_pass_label.pack(anchor="w", padx=14, pady=(10, 4))
            self.steam_pass_entry.pack(anchor="w", padx=14, pady=(0, 12))

        self._load_versions_async(selected_game)

    def _load_versions_async(self, selected_game: str):
        self.version_menu.configure(values=["Cargando..."])
        self.version_menu.set("Cargando...")

        def task():
            try:
                versions = (
                    MinecraftPaperServer("test_servers").get_available_versions()
                    if selected_game == "Minecraft (PaperMC)"
                    else SteamGameServer("test_servers", selected_game).get_available_versions()
                )
                self.after(0, lambda: self.version_menu.configure(values=versions))
                self.after(0, lambda: self.version_menu.set(versions[0]))
            except Exception as e:
                self.on_log(f"[ERROR] No se pudieron cargar versiones: {e}")

        threading.Thread(target=task, daemon=True).start()

    # ---------------- CREACIÓN Y DESPLIEGUE ----------------

    def _start_creation(self):
        selected_game = self.game_menu.get()
        target_dir = self.dir_entry.get()
        selected_version = self.version_menu.get()
        server_name = self.motd_entry.get().strip() or "Servidor KiraNet"
        net_id = self.zt_net_entry.get().strip()
        api_token = self.zt_token_entry.get().strip()

        self.create_btn.configure(state="disabled", text="DESCARGANDO Y CONFIGURANDO...")
        self.on_log("\n" + "=" * 60)
        self.on_log(f"Iniciando creación de servidor: {selected_game} -> {target_dir}")

        def worker():
            try:
                if net_id and not self.current_zt_ip:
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
                config = {
                    "version": selected_version,
                    "motd": server_name,
                    "ram_gb": int(self.ram_slider.get()),
                    "server_ip": server_ip_val,
                    "port": port,
                    "max_players": int(self.players_entry.get() or 10),
                    "difficulty": self.diff_menu.get(),
                    "gamemode": self.mode_menu.get(),
                    "online_mode": bool(self.online_switch.get()),
                    "password": self.steam_pass_entry.get(),
                }

                if selected_game == "Minecraft (PaperMC)":
                    server = MinecraftPaperServer(server_dir=target_dir, log_callback=self.on_log)
                    self.on_log("Descargando archivo server.jar desde PaperMC...")
                    server.download_server(selected_version)
                    server.apply_config(config)
                    self.on_log("Archivos eula.txt, server.properties y start.bat creados.")
                else:
                    server = SteamGameServer(
                        server_dir=target_dir, game_name=selected_game, log_callback=self.on_log
                    )
                    server.download_server(selected_version)
                    server.apply_config(config)

                self.store.save_metadata(
                    target_dir,
                    {
                        "game": selected_game,
                        "name": server_name,
                        "version": selected_version,
                        "port": port,
                        "ram_gb": config["ram_gb"],
                    },
                )
                self.after(0, self.refresh_saved_servers)
                self.after(
                    0,
                    lambda: self.create_btn.configure(
                        state="normal", text="DESCARGAR, CONFIGURAR Y EJECUTAR"
                    ),
                )

                self.on_log("\n[ÉXITO] ¡Servidor instalado y configurado! Ejecutando ahora...")
                self.after(
                    0,
                    lambda: self.on_launch_requested(
                        server,
                        selected_game,
                        server_name,
                        port,
                        server_ip_val,
                        self.current_invite_code,
                    ),
                )
            except Exception as e:
                self.on_log(f"\n[ERROR CRÍTICO] {e}")
                self.after(
                    0,
                    lambda: self.create_btn.configure(
                        state="normal", text="DESCARGAR, CONFIGURAR Y EJECUTAR"
                    ),
                )
                self.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=worker, daemon=True).start()