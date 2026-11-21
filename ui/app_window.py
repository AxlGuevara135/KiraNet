from tkinter import messagebox
import customtkinter as ctk

from core.server_runner import ServerRunner
from core.server_store import ServerStore
from ui.dialogs.join_dialog import JoinFriendDialog
from ui.panels.active_panel import ActiveServerPanel
from ui.panels.config_panel import ConfigPanel
from ui.panels.console_widget import ConsolePanel
from ui.views.welcome_view import WelcomeView

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class GameServerApp(ctk.CTk):
    """Ventana principal y coordinadora de vistas de KiraNet."""

    def __init__(self):
        super().__init__()
        self.title("KiraNet - Crea, Configura y Juega")
        self.geometry("1600x900")
        self.minsize(1280, 800)

        self.store = ServerStore()

        self.main_container = ctk.CTkFrame(self, fg_color="#161920")
        self.main_container.pack(fill="both", expand=True)

        # Vista de Bienvenida
        self.welcome_view = WelcomeView(
            self.main_container,
            on_start_manager=self._show_manager,
            on_open_join=self._open_join_dialog,
        )

        # Vista del Gestor (Panel Izquierdo + Consola Derecha)
        self.manager_view = ctk.CTkFrame(self.main_container, fg_color="#242424")
        self.manager_view.grid_columnconfigure(0, weight=1, minsize=580)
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
        )

        self.config_panel = ConfigPanel(
            self.manager_view,
            store=self.store,
            on_back_welcome=self._show_welcome,
            on_log=self.console_panel.log,
            on_theme_changed=self.console_panel.set_border_color,
            on_launch_requested=self._launch_server,
        )
        self.config_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

        self.active_panel: ActiveServerPanel | None = None

        self.console_panel.log(
            "KiraNet listo. Crea un servidor nuevo o selecciona uno existente arriba para iniciarlo."
        )
        self._show_welcome()

    # ---------------- NAVEGACIÓN ----------------

    def _show_welcome(self):
        self.manager_view.pack_forget()
        self.welcome_view.pack(fill="both", expand=True)
        self.welcome_view.play_intro_animation()

    def _show_manager(self):
        self.welcome_view.pack_forget()
        self.manager_view.pack(fill="both", expand=True)

    def _open_join_dialog(self):
        JoinFriendDialog(self)

    # ---------------- CICLO DE VIDA DEL SERVIDOR ----------------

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

    def _on_server_stopped(self, _server_name: str, _exit_code: int):
        def restore_ui():
            self.console_panel.set_running_state(False)
            if self.active_panel is not None:
                self.active_panel.grid_forget()
            self.config_panel.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")

        self.after(0, restore_ui)