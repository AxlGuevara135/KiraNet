from tkinter import messagebox
from typing import Callable
import customtkinter as ctk

from ui.theme import GAME_THEMES, QUICK_ACTIONS


class ActiveServerPanel(ctk.CTkFrame):
    """Panel izquierdo de control en vivo mientras el servidor está ejecutándose."""

    def __init__(
        self,
        master,
        on_send_command: Callable[[str], None],
        on_send_chat: Callable[[str], None],
        on_grant_admin: Callable[[str], None],
        on_open_folder: Callable[[], None],
        on_stop_server: Callable[[], None],
        **kwargs,
    ):
        super().__init__(master, corner_radius=12, fg_color="#2B2B2B", **kwargs)
        self.on_send_command = on_send_command
        self.on_send_chat = on_send_chat
        self.on_grant_admin = on_grant_admin
        self.on_open_folder = on_open_folder
        self.on_stop_server = on_stop_server

        self._invite_code: str = ""
        self._display_addr: str = ""

        # Tarjeta de estado superior
        self.status_card = ctk.CTkFrame(
            self,
            fg_color="#142218",
            corner_radius=12,
            border_width=1,
            border_color="#22543D",
        )
        self.status_card.pack(fill="x", padx=20, pady=(16, 12))

        top_row = ctk.CTkFrame(self.status_card, fg_color="transparent")
        top_row.pack(fill="x", padx=16, pady=(12, 4))

        ctk.CTkLabel(
            top_row,
            text="● SERVIDOR EN LÍNEA",
            font=("Segoe UI", 12, "bold"),
            text_color="#4ADE80",
        ).pack(side="left")

        self.game_badge = ctk.CTkLabel(
            top_row,
            text="Minecraft (PaperMC)",
            font=("Segoe UI", 12, "bold"),
            text_color="#94A3B8",
        )
        self.game_badge.pack(side="right")

        self.srv_title = ctk.CTkLabel(
            self.status_card,
            text="Servidor KiraNet",
            font=("Segoe UI", 21, "bold"),
            text_color="#F8FAFC",
            anchor="w",
        )
        self.srv_title.pack(fill="x", padx=16, pady=(0, 4))

        self.conn_lbl = ctk.CTkLabel(
            self.status_card,
            text="IP Servidor: 0.0.0.0:25565",
            font=("Consolas", 13),
            text_color="#CBD5E1",
            anchor="w",
        )
        self.conn_lbl.pack(fill="x", padx=16, pady=(0, 8))

        self.copy_invite_btn = ctk.CTkButton(
            self.status_card,
            text="📋 Copiar Invitación / IP para Amigos",
            height=34,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 13, "bold"),
            command=self._copy_invite,
        )
        self.copy_invite_btn.pack(fill="x", padx=16, pady=(0, 12))

        # Jugadores Conectados
        players_card = ctk.CTkFrame(
            self,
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
            command=lambda: self.on_send_command("list"),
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
        self.update_players([])

        # Acciones Rápidas de Administrador
        admin_card = ctk.CTkFrame(
            self,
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
            command=self._handle_grant_admin,
        )
        self.grant_op_btn.pack(side="left")

        # Chat Global y Consola de Comandos
        cmd_card = ctk.CTkFrame(
            self,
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
        self.chat_entry.bind("<Return>", lambda _e: self._handle_send_chat())

        ctk.CTkButton(
            chat_row,
            text="Chat",
            width=85,
            height=34,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 13, "bold"),
            command=self._handle_send_chat,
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
        self.cmd_entry.bind("<Return>", lambda _e: self._handle_send_raw_cmd())

        ctk.CTkButton(
            raw_cmd_row,
            text="Ejecutar",
            width=85,
            height=34,
            fg_color="#334155",
            hover_color="#475569",
            font=("Segoe UI", 13, "bold"),
            command=self._handle_send_raw_cmd,
        ).pack(side="left")

        # Botones inferiores
        ctk.CTkButton(
            self,
            text="Abrir Carpeta del Servidor",
            height=36,
            fg_color="#2B2D42",
            hover_color="#3A3D5B",
            text_color="#FFFFFF",
            command=self.on_open_folder,
        ).pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkButton(
            self,
            text="⏹ Apagar Servidor y Volver a Configuración",
            height=44,
            corner_radius=10,
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
            command=self.on_stop_server,
        ).pack(fill="x", padx=20, pady=(0, 16))

    def configure_session(
        self,
        game_name: str,
        server_name: str,
        port: int,
        server_ip: str,
        invite_code: str = "",
    ):
        theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        self.status_card.configure(fg_color=theme["card_tint"], border_color=theme["border"])
        self.game_badge.configure(text=game_name, text_color=theme["accent"])
        self.srv_title.configure(text=server_name)

        self._display_addr = f"{server_ip}:{port}"
        self._invite_code = invite_code
        self.conn_lbl.configure(text=f"IP Servidor: {self._display_addr}")
        self.grant_op_btn.configure(fg_color=theme["primary"], hover_color=theme["hover"])

        for w in self.quick_actions_frame.winfo_children():
            w.destroy()

        actions = QUICK_ACTIONS.get(game_name, QUICK_ACTIONS["Valheim"])
        for idx, (btn_text, cmd_str) in enumerate(actions):
            r, c = divmod(idx, 2)
            ctk.CTkButton(
                self.quick_actions_frame,
                text=btn_text,
                height=34,
                fg_color=theme["primary"],
                hover_color=theme["hover"],
                font=("Segoe UI", 12, "bold"),
                command=lambda cmd=cmd_str: self.on_send_command(cmd),
            ).grid(row=r, column=c, padx=4, pady=4, sticky="ew")

        self.update_players([])

    def update_players(self, players: list[str]):
        count = len(players)
        self.players_count_lbl.configure(text=f"Jugadores Conectados ({count})")
        self.players_list_box.configure(state="normal")
        self.players_list_box.delete("1.0", "end")
        if count == 0:
            self.players_list_box.insert("1.0", "Ningún jugador conectado aún...")
        else:
            for p in players:
                self.players_list_box.insert("end", f"  ●  {p}\n")
        self.players_list_box.configure(state="disabled")

    def _copy_invite(self):
        if self._invite_code:
            self.clipboard_clear()
            self.clipboard_append(self._invite_code)
            messagebox.showinfo(
                "Código de Invitación Copiado",
                f"Se copió el código KIRANET-ZT-... al portapapeles.\n\n"
                f"IP directa del servidor: {self._display_addr}\n"
                "Envía el código a tus amigos para que lo peguen en KiraNet → Unirse a Servidor.",
            )
            return

        self.clipboard_clear()
        self.clipboard_append(self._display_addr)
        messagebox.showinfo("Dirección Copiada", f"Se copió {self._display_addr} al portapapeles.")

    def _handle_grant_admin(self):
        player = self.op_player_entry.get().strip()
        if player:
            self.on_grant_admin(player)
            self.op_player_entry.delete(0, "end")

    def _handle_send_chat(self):
        msg = self.chat_entry.get().strip()
        if msg:
            self.on_send_chat(msg)
            self.chat_entry.delete(0, "end")

    def _handle_send_raw_cmd(self):
        cmd = self.cmd_entry.get().strip()
        if cmd:
            self.on_send_command(cmd)
            self.cmd_entry.delete(0, "end")