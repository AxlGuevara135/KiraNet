from tkinter import messagebox
import customtkinter as ctk
from PIL import Image, ImageEnhance

from core.server_runner import ServerRunner
from core.server_store import ServerStore
from ui.dialogs.join_dialog import JoinFriendDialog
from ui.dialogs.status_modal import KiraNetAlertModal
from ui.panels.active_panel import ActiveServerPanel
from ui.panels.config_panel import ConfigPanel
from ui.panels.console_widget import ConsolePanel
from ui.theme import GAME_BACKGROUNDS, NV_STYLE
from ui.views.installed_servers_view import InstalledServersView
from ui.views.server_config_view import ServerConfigView
from ui.views.welcome_view import WelcomeView

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class GameServerApp(ctk.CTk):
    """Ventana principal fija en 1600x900 y centrada en pantalla."""

    WINDOW_WIDTH = 1600
    WINDOW_HEIGHT = 900

    def __init__(self):
        super().__init__()
        self.title("KiraNet - Crea, Configura y Juega")
        self._center_window(self.WINDOW_WIDTH, self.WINDOW_HEIGHT)
        self.resizable(False, False)

        self.store = ServerStore()
        self._bg_cache: dict[str, ctk.CTkImage] = {}

        self.main_container = ctk.CTkFrame(self, fg_color=NV_STYLE["bg_root"], corner_radius=0)
        self.main_container.pack(fill="both", expand=True)

        # Vista de Bienvenida
        self.welcome_view = WelcomeView(
            self.main_container,
            on_start_manager=self._show_manager,
            on_open_join=self._open_join_dialog,
            on_open_installed=self._show_installed_servers,
        )

        # Vista del Gestor (Fondo dinámico + Panel Izquierdo + Consola Derecha)
        self.manager_view = ctk.CTkFrame(
            self.main_container, fg_color=NV_STYLE["bg_root"], corner_radius=0
        )

        self.bg_label = ctk.CTkLabel(self.manager_view, text="")
        self.bg_label.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        self.manager_view.grid_columnconfigure(0, weight=1, minsize=590)
        self.manager_view.grid_columnconfigure(1, weight=2)
        self.manager_view.grid_rowconfigure(0, weight=1)

        self.console_panel = ConsolePanel(
            self.manager_view,
            on_stop_clicked=self._stop_server,
        )
        self.console_panel.grid(row=0, column=1, padx=(10, 20), pady=20, sticky="nsew")

        self.runner = ServerRunner(
            on_log=self.console_panel.log,
            on_players_change=self._on_players_updated,
            on_stopped=self._on_server_stopped,
            on_progress=self.console_panel.set_progress,
        )

        self.config_panel = ConfigPanel(
            self.manager_view,
            store=self.store,
            on_back_welcome=self._show_welcome,
            on_log=self.console_panel.log,
            on_theme_changed=self._on_game_theme_changed,
            on_launch_requested=self._launch_server,
            on_progress=self.console_panel.set_progress,
            on_open_advanced_config=self._show_creation_advanced_config,
        )
        self.config_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

        # Vista de Servidores Instalados
        self.installed_view = InstalledServersView(
            self.main_container,
            store=self.store,
            on_back_welcome=self._show_welcome,
            on_log=self.console_panel.log,
            on_launch_server=self._launch_installed_server,
            on_configure_server=self._show_server_config,
        )

        # Vista de Configuración Avanzada (Servidores Instalados y Creación)
        self.server_config_view = ServerConfigView(
            self.main_container,
            store=self.store,
            on_back_installed=self._show_installed_servers,
            on_log=self.console_panel.log,
            on_launch_server=self._launch_installed_server,
            on_back_manager=self._return_from_creation_config,
        )

        self.active_panel: ActiveServerPanel | None = None

        self.console_panel.log(
            "KiraNet listo. Crea un servidor nuevo o selecciona uno existente arriba para iniciarlo."
        )
        self._show_welcome()

    def _center_window(self, width: int, height: int):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        pos_x = max(0, (screen_w - width) // 2)
        pos_y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

    # ---------------- FONDO DINÁMICO POR JUEGO ----------------

    def _get_dimmed_bg(self, game_name: str) -> ctk.CTkImage | None:
        if game_name in self._bg_cache:
            return self._bg_cache[game_name]

        bg_path = GAME_BACKGROUNDS.get(game_name)
        if not bg_path or not bg_path.exists():
            return None

        try:
            with Image.open(bg_path) as img:
                rgb = img.convert("RGB").resize(
                    (self.WINDOW_WIDTH, self.WINDOW_HEIGHT), Image.Resampling.BILINEAR
                )
                darkened = ImageEnhance.Brightness(rgb).enhance(0.38)
                ctk_img = ctk.CTkImage(
                    light_image=darkened,
                    dark_image=darkened,
                    size=(self.WINDOW_WIDTH, self.WINDOW_HEIGHT),
                )
                self._bg_cache[game_name] = ctk_img
                return ctk_img
        except Exception:
            return None

    def _on_game_theme_changed(self, game_name: str, border_hex: str):
        self.console_panel.set_border_color(border_hex)
        bg_img = self._get_dimmed_bg(game_name)
        if bg_img:
            self.bg_label.configure(image=bg_img, text="")

    # ---------------- NAVEGACIÓN ----------------

    def _hide_all_views(self):
        self.welcome_view.pack_forget()
        self.manager_view.pack_forget()
        self.installed_view.pack_forget()
        self.server_config_view.pack_forget()

    def _show_welcome(self):
        self._hide_all_views()
        self.welcome_view.pack(fill="both", expand=True)
        self.welcome_view.play_intro_animation()

    def _show_manager(self):
        self._hide_all_views()
        self.config_panel.refresh_saved_servers()
        self.manager_view.pack(fill="both", expand=True)

    def _show_installed_servers(self):
        self._hide_all_views()
        self.installed_view.refresh_servers()
        self.installed_view.pack(fill="both", expand=True)

    def _show_server_config(self, server_info: dict):
        self._hide_all_views()
        self.server_config_view.load_server(server_info, mode="installed")
        self.server_config_view.pack(fill="both", expand=True)

    def _show_creation_advanced_config(self, draft_info: dict):
        self._hide_all_views()
        self.server_config_view.load_server(draft_info, mode="creation")
        self.server_config_view.pack(fill="both", expand=True)

    def _return_from_creation_config(self, saved_values: dict | None):
        if saved_values is not None and hasattr(self.config_panel, "apply_advanced_overrides"):
            self.config_panel.apply_advanced_overrides(saved_values)
        self._show_manager()

    def _open_join_dialog(self):
        JoinFriendDialog(self)

    # ---------------- CICLO DE VIDA DEL SERVIDOR ----------------

    def _launch_installed_server(
        self,
        server,
        game_name: str,
        server_name: str,
        port: int,
        server_ip: str,
        invite_code: str,
    ):
        self._show_manager()
        self._launch_server(server, game_name, server_name, port, server_ip, invite_code)

    def _launch_server(
        self,
        server,
        game_name: str,
        server_name: str,
        port: int,
        server_ip: str,
        invite_code: str,
    ):
        try:
            self.runner.start(server, game_name, server_name, port, server_ip)
        except Exception as e:
            self.console_panel.set_progress(0.0, "Error al iniciar el servidor.")
            self.console_panel.log(f"[ERROR] No se pudo iniciar el servidor: {e}")
            messagebox.showerror("Error al iniciar", str(e))
            return

        self.console_panel.set_running_state(True)

        if self.active_panel is None:
            self.active_panel = ActiveServerPanel(
                self.manager_view,
                on_send_command=self.runner.send_command,
                on_send_chat=self.runner.send_chat,
                on_grant_admin=self.runner.grant_admin,
                on_open_folder=self.config_panel.open_target_folder,
                on_stop_server=self._stop_server,
            )

        self.active_panel.configure_session(
            game_name=game_name,
            server_name=server_name,
            port=port,
            server_ip=server_ip,
            invite_code=invite_code,
        )

        self.config_panel.grid_forget()
        self.active_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

    def _stop_server(self):
        self.runner.stop()

    def _on_players_updated(self, players: list[str]):
        if self.active_panel is not None:
            self.after(0, lambda: self.active_panel.update_players(players))

    def _on_server_stopped(self, server_name: str, exit_code: int, reason: str = ""):
        def restore_ui():
            self.console_panel.set_running_state(False)
            if self.active_panel is not None:
                self.active_panel.grid_forget()
            self.config_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

            detail = reason or f"El servidor finalizó con código {exit_code}."
            KiraNetAlertModal(
                self,
                title="Servidor Detenido",
                header_text=f"{server_name} detenido",
                message=f"Motivo: {detail}\nCódigo de salida: {exit_code}",
                accent_color="#EF4444",
                badge_text="⏹ KIRANET SERVER STOP",
            )

        self.after(0, restore_ui)