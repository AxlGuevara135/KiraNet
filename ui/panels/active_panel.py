from tkinter import messagebox
from typing import Callable
import customtkinter as ctk

from core.game_console import list_players_command
from ui.theme import GAME_COMMANDS, GAME_THEMES, NV_STYLE


class ActiveServerPanel(ctk.CTkScrollableFrame):
    """Panel izquierdo de control en vivo con explorador completo de comandos y sugerencias."""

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
        super().__init__(
            master,
            corner_radius=NV_STYLE["radius_card"],
            fg_color=NV_STYLE["bg_surface"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            **kwargs,
        )
        self.on_send_command = on_send_command
        self.on_send_chat = on_send_chat
        self.on_grant_admin = on_grant_admin
        self.on_open_folder = on_open_folder
        self.on_stop_server = on_stop_server

        self._invite_code: str = ""
        self._display_addr: str = ""
        self._current_game: str = "Minecraft (PaperMC)"
        self._theme: dict = GAME_THEMES["Minecraft (PaperMC)"]
        self._catalog_lookup: dict[str, tuple[str, str, list[str]]] = {}

        # ---------------- TARJETA DE ESTADO SUPERIOR ----------------
        self.status_card = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.status_card.pack(fill="x", padx=18, pady=(14, 10))

        top_row = ctk.CTkFrame(self.status_card, fg_color="transparent")
        top_row.pack(fill="x", padx=14, pady=(10, 2))

        ctk.CTkLabel(
            top_row,
            text="● SERVIDOR EN LÍNEA",
            font=("Segoe UI", 11, "bold"),
            text_color="#76B900",
        ).pack(side="left")

        self.game_badge = ctk.CTkLabel(
            top_row,
            text="Minecraft (PaperMC)",
            font=("Segoe UI", 11, "bold"),
            text_color=NV_STYLE["text_secondary"],
        )
        self.game_badge.pack(side="right")

        self.srv_title = ctk.CTkLabel(
            self.status_card,
            text="Servidor KiraNet",
            font=("Segoe UI", 20, "bold"),
            text_color=NV_STYLE["text_primary"],
            anchor="w",
        )
        self.srv_title.pack(fill="x", padx=14, pady=(0, 2))

        self.conn_lbl = ctk.CTkLabel(
            self.status_card,
            text="IP Servidor: 0.0.0.0:25565",
            font=("Consolas", 12),
            text_color="#CCCCCC",
            anchor="w",
        )
        self.conn_lbl.pack(fill="x", padx=14, pady=(0, 8))

        self.copy_invite_btn = ctk.CTkButton(
            self.status_card,
            text="📋 Copiar Invitación / IP para Amigos",
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            font=("Segoe UI", 12, "bold"),
            command=self._copy_invite,
        )
        self.copy_invite_btn.pack(fill="x", padx=14, pady=(0, 12))

        # ---------------- JUGADORES CONECTADOS ----------------
        players_card = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        players_card.pack(fill="x", padx=18, pady=(0, 10))

        p_header = ctk.CTkFrame(players_card, fg_color="transparent")
        p_header.pack(fill="x", padx=14, pady=(8, 4))

        self.players_count_lbl = ctk.CTkLabel(
            p_header,
            text="👥 JUGADORES CONECTADOS (0)",
            font=("Segoe UI", 11, "bold"),
            text_color="#76B900",
        )
        self.players_count_lbl.pack(side="left")

        ctk.CTkButton(
            p_header,
            text="↻ Actualizar",
            width=90,
            height=24,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            font=("Segoe UI", 11),
            command=self._refresh_players,
        ).pack(side="right")

        self.players_list_box = ctk.CTkTextbox(
            players_card,
            height=60,
            font=("Segoe UI", 12),
            fg_color="#121212",
            text_color="#E2E8F0",
            corner_radius=NV_STYLE["radius_control"],
        )
        self.players_list_box.pack(fill="x", padx=14, pady=(0, 8))
        self.update_players([])

        op_row = ctk.CTkFrame(players_card, fg_color="transparent")
        op_row.pack(fill="x", padx=14, pady=(0, 10))

        self.op_player_entry = ctk.CTkEntry(
            op_row,
            placeholder_text="Jugador para dar Admin (OP)...",
            height=30,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.op_player_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.grant_op_btn = ctk.CTkButton(
            op_row,
            text="👑 Dar Admin",
            width=95,
            height=30,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C9A2A",
            font=("Segoe UI", 12, "bold"),
            command=self._handle_grant_admin,
        )
        self.grant_op_btn.pack(side="left")

        # ---------------- CHAT GLOBAL ----------------
        chat_card = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        chat_card.pack(fill="x", padx=18, pady=(0, 10))

        self.chat_title_lbl = ctk.CTkLabel(
            chat_card,
            text="💬 CHAT GLOBAL DEL SERVIDOR",
            font=("Segoe UI", 11, "bold"),
            text_color="#76B900",
        )
        self.chat_title_lbl.pack(anchor="w", padx=14, pady=(8, 4))

        chat_row = ctk.CTkFrame(chat_card, fg_color="transparent")
        chat_row.pack(fill="x", padx=14, pady=(0, 10))

        self.chat_entry = ctk.CTkEntry(
            chat_row,
            placeholder_text="Enviar anuncio o mensaje al chat del juego...",
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
        )
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.chat_entry.bind("<Return>", lambda _e: self._handle_send_chat())

        ctk.CTkButton(
            chat_row,
            text="Enviar",
            width=85,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            font=("Segoe UI", 12, "bold"),
            command=self._handle_send_chat,
        ).pack(side="left")

        # ---------------- EXPLORADOR COMPLETO DE COMANDOS Y SUGERENCIAS ----------------
        cmd_card = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        cmd_card.pack(fill="x", padx=18, pady=(0, 10))

        cmd_header = ctk.CTkFrame(cmd_card, fg_color="transparent")
        cmd_header.pack(fill="x", padx=14, pady=(8, 4))

        self.cmd_sec_lbl = ctk.CTkLabel(
            cmd_header,
            text="📋 COMANDOS Y SUGERENCIAS",
            font=("Segoe UI", 11, "bold"),
            text_color="#76B900",
        )
        self.cmd_sec_lbl.pack(side="left")

        self.cmd_count_lbl = ctk.CTkLabel(
            cmd_header,
            text="0 comandos",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        )
        self.cmd_count_lbl.pack(side="right")

        # 1. Chips de comandos más usados
        ctk.CTkLabel(
            cmd_card,
            text="Más usados (clic para cargar opciones):",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        ).pack(anchor="w", padx=14, pady=(0, 4))

        self.frequent_frame = ctk.CTkFrame(cmd_card, fg_color="transparent")
        self.frequent_frame.pack(fill="x", padx=14, pady=(0, 8))
        self.frequent_frame.grid_columnconfigure((0, 1, 2), weight=1)

        # 2. Selector de TODOS los comandos del juego
        ctk.CTkLabel(
            cmd_card,
            text="Catálogo completo de comandos del juego:",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        ).pack(anchor="w", padx=14, pady=(0, 4))

        self.all_cmds_menu = ctk.CTkOptionMenu(
            cmd_card,
            values=["Selecciona un comando..."],
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            button_color="#333333",
            button_hover_color="#444444",
            font=("Consolas", 12),
            command=self._on_catalog_command_selected,
        )
        self.all_cmds_menu.pack(fill="x", padx=14, pady=(0, 8))

        # 3. Barra de comando con detección de sugerencias en vivo
        raw_cmd_row = ctk.CTkFrame(cmd_card, fg_color="transparent")
        raw_cmd_row.pack(fill="x", padx=14, pady=(0, 6))

        self.cmd_entry = ctk.CTkEntry(
            raw_cmd_row,
            placeholder_text="Escribe un comando (ej. time set) para ver opciones...",
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            font=("Consolas", 12),
        )
        self.cmd_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.cmd_entry.bind("<Return>", lambda _e: self._handle_send_raw_cmd())
        self.cmd_entry.bind("<KeyRelease>", lambda _e: self._update_suggestions_for_input())

        self.exec_cmd_btn = ctk.CTkButton(
            raw_cmd_row,
            text="Ejecutar",
            width=85,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C9A2A",
            font=("Segoe UI", 12, "bold"),
            command=self._handle_send_raw_cmd,
        )
        self.exec_cmd_btn.pack(side="left")

        # 4. Panel dinámico de sugerencias / argumentos (ej. day, night, noon, midnight...)
        self.sug_hint_lbl = ctk.CTkLabel(
            cmd_card,
            text="Sugerencias de argumentos:",
            font=("Segoe UI", 11, "bold"),
            text_color="#CCCCCC",
        )
        self.sug_hint_lbl.pack(anchor="w", padx=14, pady=(2, 4))

        self.suggestions_frame = ctk.CTkFrame(
            cmd_card,
            fg_color="#121212",
            corner_radius=NV_STYLE["radius_control"],
            border_width=1,
            border_color="#2A2A2A",
        )
        self.suggestions_frame.pack(fill="x", padx=14, pady=(0, 12))
        self.suggestions_frame.grid_columnconfigure((0, 1), weight=1)

        # ---------------- BOTONES INFERIORES ----------------
        ctk.CTkButton(
            self,
            text="📁 Abrir Carpeta del Servidor",
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            command=self.on_open_folder,
        ).pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkButton(
            self,
            text="⏹ APAGAR SERVIDOR Y VOLVER",
            height=42,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
            command=self.on_stop_server,
        ).pack(fill="x", padx=18, pady=(0, 14))

    # ---------------- CONFIGURACIÓN DE SESIÓN ----------------

    def configure_session(
        self,
        game_name: str,
        server_name: str,
        port: int,
        server_ip: str,
        invite_code: str = "",
    ):
        self._current_game = game_name
        self._theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        accent, primary, hover, border = (
            self._theme["accent"],
            self._theme["primary"],
            self._theme["hover"],
            self._theme["border"],
        )

        self.status_card.configure(border_color=border)
        self.game_badge.configure(text=game_name, text_color=accent)
        self.srv_title.configure(text=server_name)

        self.players_count_lbl.configure(text_color=accent)
        self.chat_title_lbl.configure(text_color=accent)
        self.cmd_sec_lbl.configure(text_color=accent)

        self.grant_op_btn.configure(fg_color=primary, hover_color=hover)
        self.exec_cmd_btn.configure(fg_color=primary, hover_color=hover)

        self._display_addr = f"{server_ip}:{port}"
        self._invite_code = invite_code
        self.conn_lbl.configure(text=f"IP Servidor: {self._display_addr}")

        self._populate_command_catalog()
        self.update_players([])

    # ---------------- CATÁLOGO Y SUGERENCIAS DE COMANDOS ----------------

    def _get_commands_for_game(self) -> list[tuple]:
        direct = GAME_COMMANDS.get(self._current_game)
        if direct:
            return list(direct)

        if self._current_game.startswith("Minecraft"):
            for fallback_key in (
                "Minecraft (PaperMC)",
                "Minecraft Java",
                "Minecraft",
            ):
                fallback = GAME_COMMANDS.get(fallback_key)
                if fallback:
                    return list(fallback)

        return []

    def _populate_command_catalog(self):
        commands = self._get_commands_for_game()
        self.cmd_count_lbl.configure(text=f"{len(commands)} comandos disponibles")

        for w in self.frequent_frame.winfo_children():
            w.destroy()

        frequent = [c for c in commands if c[3]]
        for idx, (cmd_base, _desc, args, _freq) in enumerate(frequent):
            r, c = divmod(idx, 3)
            label = f"{cmd_base} ▾" if args else cmd_base
            ctk.CTkButton(
                self.frequent_frame,
                text=label,
                height=28,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                hover_color=self._theme["primary"],
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
                font=("Consolas", 11, "bold"),
                command=lambda b=cmd_base, a=args: self._select_command_base(b, a),
            ).grid(row=r, column=c, padx=3, pady=3, sticky="ew")

        self._catalog_lookup = {}
        menu_items: list[str] = []
        for cmd_base, desc, args, _freq in commands:
            display = f"{cmd_base}  —  {desc}"
            menu_items.append(display)
            self._catalog_lookup[display] = (cmd_base, desc, args)

        if menu_items:
            self.all_cmds_menu.configure(values=menu_items)
            self.all_cmds_menu.set(menu_items[0])
            first_base, _desc, first_args = self._catalog_lookup[menu_items[0]]
            self._render_argument_suggestions(first_base, first_args)
        else:
            self.all_cmds_menu.configure(values=["Selecciona un comando..."])
            self.all_cmds_menu.set("Selecciona un comando...")
            self._render_empty_suggestion()

    def _on_catalog_command_selected(self, selected_display: str):
        item = self._catalog_lookup.get(selected_display)
        if not item:
            return
        cmd_base, _desc, args = item
        self._select_command_base(cmd_base, args)

    def _select_command_base(self, cmd_base: str, args: list[str]):
        self.cmd_entry.delete(0, "end")
        suffix = " " if args else ""
        self.cmd_entry.insert(0, cmd_base + suffix)
        self.cmd_entry.focus_set()
        self._render_argument_suggestions(cmd_base, args)

    def _update_suggestions_for_input(self):
        typed = self.cmd_entry.get().strip().lower()
        commands = self._get_commands_for_game()

        if not typed:
            if commands:
                self._render_argument_suggestions(commands[0][0], commands[0][2])
            return

        exact_match = None
        partial_matches = []
        for cmd_base, desc, args, _freq in commands:
            base_low = cmd_base.lower()
            if typed == base_low or typed.startswith(base_low + " "):
                exact_match = (cmd_base, desc, args)
                break
            if base_low.startswith(typed) or typed in base_low or typed in desc.lower():
                partial_matches.append((cmd_base, desc, args))

        if exact_match:
            cmd_base, _desc, args = exact_match
            rest = typed[len(cmd_base):].strip()
            filtered_args = [a for a in args if a.lower().startswith(rest)] if rest else args
            self._render_argument_suggestions(cmd_base, filtered_args or args)
        elif partial_matches:
            self._render_command_matches(partial_matches)
        else:
            self._render_empty_suggestion()

    def _render_argument_suggestions(self, cmd_base: str, args: list[str]):
        for w in self.suggestions_frame.winfo_children():
            w.destroy()

        if not args:
            self.sug_hint_lbl.configure(text=f"Comando directo: '{cmd_base}' (sin parámetros extra)")
            ctk.CTkButton(
                self.suggestions_frame,
                text=f"▶ Ejecutar '{cmd_base}' ahora",
                height=30,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=self._theme["primary"],
                hover_color=self._theme["hover"],
                font=("Consolas", 12, "bold"),
                command=lambda c=cmd_base: self._execute_suggested(c),
            ).grid(row=0, column=0, columnspan=2, padx=8, pady=8, sticky="ew")
            return

        self.sug_hint_lbl.configure(text=f"Opciones sugeridas para '{cmd_base}':")
        for idx, arg in enumerate(args):
            r, c = divmod(idx, 2)
            full_cmd = f"{cmd_base} {arg}".strip()
            has_placeholder = "<" in arg
            ctk.CTkButton(
                self.suggestions_frame,
                text=f"{'✎' if has_placeholder else '▶'} {full_cmd}",
                height=28,
                anchor="w",
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                hover_color=self._theme["primary"],
                font=("Consolas", 11),
                command=lambda fc=full_cmd, ph=has_placeholder: self._apply_or_run_suggestion(fc, ph),
            ).grid(row=r, column=c, padx=6, pady=4, sticky="ew")

    def _render_command_matches(self, matches: list[tuple[str, str, list[str]]]):
        for w in self.suggestions_frame.winfo_children():
            w.destroy()

        self.sug_hint_lbl.configure(text="Comandos coincidentes:")
        for idx, (cmd_base, desc, args) in enumerate(matches[:6]):
            r, c = divmod(idx, 2)
            ctk.CTkButton(
                self.suggestions_frame,
                text=f"{cmd_base} ({desc[:18]}...)" if len(desc) > 18 else f"{cmd_base} ({desc})",
                height=28,
                anchor="w",
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                hover_color=self._theme["primary"],
                font=("Consolas", 11),
                command=lambda b=cmd_base, a=args: self._select_command_base(b, a),
            ).grid(row=r, column=c, padx=6, pady=4, sticky="ew")

    def _render_empty_suggestion(self):
        for w in self.suggestions_frame.winfo_children():
            w.destroy()
        self.sug_hint_lbl.configure(text="Comando personalizado:")
        ctk.CTkLabel(
            self.suggestions_frame,
            text="Presiona Enter o 'Ejecutar' para enviarlo a la consola.",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        ).grid(row=0, column=0, columnspan=2, padx=8, pady=8, sticky="w")

    def _apply_or_run_suggestion(self, full_cmd: str, has_placeholder: bool):
        if has_placeholder:
            self.cmd_entry.delete(0, "end")
            self.cmd_entry.insert(0, full_cmd)
            self.cmd_entry.focus_set()
            start = full_cmd.find("<")
            end = full_cmd.find(">", start)
            if start != -1 and end != -1:
                self.cmd_entry.select_range(start, end + 1)
                self.cmd_entry.icursor(end + 1)
        else:
            self._execute_suggested(full_cmd)

    def _execute_suggested(self, command: str):
        self.cmd_entry.delete(0, "end")
        self.cmd_entry.insert(0, command)
        self.on_send_command(command)

    # ---------------- ACCIONES DEL PANEL ----------------

    def _refresh_players(self):
        cmd = list_players_command(self._current_game)
        if cmd:
            self.on_send_command(cmd)
        else:
            self.on_send_command("list")

    def update_players(self, players: list[str]):
        count = len(players)
        self.players_count_lbl.configure(text=f"JUGADORES CONECTADOS ({count})")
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