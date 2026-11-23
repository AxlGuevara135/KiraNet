from pathlib import Path
from typing import Callable
import customtkinter as ctk

from core.game_configs import GAME_PARAM_SCHEMAS, read_game_config, write_game_config
from core.server_store import ServerStore
from games.minecraft_paper import MinecraftPaperServer
from games.steam_server import SteamGameServer
from ui.theme import GAME_THEMES, NV_STYLE


class ServerConfigView(ctk.CTkFrame):
    """Vista dedicada para editar todos los parámetros de un servidor nuevo o ya instalado."""

    def __init__(
        self,
        master,
        store: ServerStore,
        on_back_installed: Callable[[], None],
        on_log: Callable[[str], None],
        on_launch_server: Callable[[object, str, str, int, str, str], None],
        on_back_manager: Callable[[dict | None], None] | None = None,
        **kwargs,
    ):
        super().__init__(
            master,
            fg_color=NV_STYLE["bg_root"],
            corner_radius=0,
            **kwargs,
        )
        self.store = store
        self.on_back_installed = on_back_installed
        self.on_back_manager = on_back_manager
        self.on_log = on_log
        self.on_launch_server = on_launch_server

        self.server_info: dict = {}
        self.mode: str = "installed"  # "installed" | "creation"
        self.fields: dict[str, ctk.CTkBaseClass] = {}

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_body()
        self._build_footer()

    def _build_header(self):
        header = ctk.CTkFrame(
            self,
            fg_color=NV_STYLE["bg_surface"],
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        header.grid(row=0, column=0, padx=28, pady=(20, 12), sticky="ew")

        top_row = ctk.CTkFrame(header, fg_color="transparent")
        top_row.pack(fill="x", padx=22, pady=(14, 8))

        self.back_btn = ctk.CTkButton(
            top_row,
            text="← SERVIDORES INSTALADOS",
            width=195,
            height=32,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            text_color=NV_STYLE["text_primary"],
            font=("Segoe UI", 11, "bold"),
            command=self._handle_back,
        )
        self.back_btn.pack(side="left")

        self.badge_lbl = ctk.CTkLabel(
            top_row,
            text="",
            font=("Consolas", 11, "bold"),
            text_color=NV_STYLE["text_secondary"],
        )
        self.badge_lbl.pack(side="right")

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.pack(fill="x", padx=22, pady=(0, 14))

        self.title_lbl = ctk.CTkLabel(
            title_box,
            text="Configurar Servidor",
            font=("Segoe UI", 24, "bold"),
            text_color=NV_STYLE["text_primary"],
        )
        self.title_lbl.pack(anchor="w")

        self.path_lbl = ctk.CTkLabel(
            title_box,
            text="",
            font=("Consolas", 11),
            text_color=NV_STYLE["text_secondary"],
        )
        self.path_lbl.pack(anchor="w", pady=(2, 0))

    def _build_body(self):
        self.scroll_form = ctk.CTkScrollableFrame(
            self,
            fg_color=NV_STYLE["bg_surface"],
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.scroll_form.grid(row=1, column=0, padx=28, pady=(0, 12), sticky="nsew")
        self.scroll_form.grid_columnconfigure((0, 1), weight=1)

    def _build_footer(self):
        footer = ctk.CTkFrame(
            self,
            fg_color=NV_STYLE["bg_surface"],
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        footer.grid(row=2, column=0, padx=28, pady=(0, 20), sticky="ew")

        inner = ctk.CTkFrame(footer, fg_color="transparent")
        inner.pack(fill="x", padx=22, pady=12)

        self.feedback_lbl = ctk.CTkLabel(
            inner,
            text="",
            font=("Segoe UI", 12),
            text_color=NV_STYLE["text_secondary"],
        )
        self.feedback_lbl.pack(side="left")

        self.save_launch_btn = ctk.CTkButton(
            inner,
            text="▶ GUARDAR E INICIAR",
            width=175,
            height=36,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#4C9A2A",
            hover_color="#3B7A20",
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=self._save_and_launch,
        )
        self.save_launch_btn.pack(side="right")

        self.save_btn = ctk.CTkButton(
            inner,
            text="💾 GUARDAR CAMBIOS",
            width=195,
            height=36,
            corner_radius=NV_STYLE["radius_control"],
            fg_color="#7C3AED",
            hover_color="#6D28D9",
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=self._save_only,
        )
        self.save_btn.pack(side="right", padx=(0, 10))

    # ---------------- CARGA Y FORMULARIO DINÁMICO ----------------

    def load_server(self, info: dict, mode: str = "installed"):
        self.server_info = dict(info)
        self.mode = mode

        game_name = info.get("game", "Minecraft (PaperMC)")
        server_name = info.get("name", "Servidor KiraNet")
        server_path = info.get("path", "")

        theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        accent = theme.get("accent", "#C084FC")
        primary = theme.get("primary", "#7C3AED")
        hover = theme.get("hover", "#6D28D9")

        if mode == "creation":
            self.back_btn.configure(text="← VOLVER A CREACIÓN")
            self.title_lbl.configure(text=f"Configuración Avanzada · {server_name}")
            self.save_launch_btn.pack_forget()
            self.save_btn.configure(text="✔ APLICAR Y VOLVER")
        else:
            self.back_btn.configure(text="← SERVIDORES INSTALADOS")
            self.title_lbl.configure(text=f"Configurar: {server_name}")
            if not self.save_launch_btn.winfo_ismapped():
                self.save_launch_btn.pack(side="right")
            self.save_btn.configure(text="💾 GUARDAR CAMBIOS")

        self.badge_lbl.configure(text=game_name.upper(), text_color=accent)
        self.path_lbl.configure(text=server_path)
        self.feedback_lbl.configure(text="", text_color=NV_STYLE["text_secondary"])
        self.save_btn.configure(fg_color=primary, hover_color=hover)

        for widget in self.scroll_form.winfo_children():
            widget.destroy()
        self.fields.clear()

        values = read_game_config(game_name, Path(server_path), fallback=info)
        self._render_schema(game_name, values, accent)

    def _render_schema(self, game_name: str, values: dict[str, str], accent: str):
        schema = GAME_PARAM_SCHEMAS.get(game_name, [])
        row = 0
        col = 0
        last_section = None

        for section, key, label, kind, default, extra in schema:
            if section != last_section:
                if col == 1:
                    row += 1
                    col = 0
                sec_lbl = ctk.CTkLabel(
                    self.scroll_form,
                    text=section.upper(),
                    font=("Segoe UI", 13, "bold"),
                    text_color=accent,
                )
                sec_lbl.grid(
                    row=row,
                    column=0,
                    columnspan=2,
                    sticky="w",
                    padx=16,
                    pady=(14 if row > 0 else 8, 4),
                )
                row += 1
                last_section = section

            val = values.get(key, default)
            if kind == "entry":
                self._add_entry_field(key, label, val, row, col, placeholder=str(extra))
            elif kind == "combo":
                opts = extra if isinstance(extra, list) else []
                self._add_combo_field(key, label, val, opts, row, col)
            elif kind == "switch":
                self._add_switch_field(
                    key,
                    label,
                    str(val).lower() in ("true", "1", "yes"),
                    row,
                    col,
                )

            if col == 0:
                col = 1
            else:
                col = 0
                row += 1

    def _add_entry_field(
        self,
        key: str,
        label: str,
        value: str,
        row: int,
        col: int,
        placeholder: str = "",
    ):
        box = ctk.CTkFrame(
            self.scroll_form,
            fg_color="#161616",
            corner_radius=NV_STYLE["radius_control"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        box.grid(
            row=row,
            column=col,
            sticky="ew",
            padx=(16 if col == 0 else 8, 8 if col == 0 else 16),
            pady=5,
        )

        ctk.CTkLabel(
            box,
            text=label,
            font=("Segoe UI", 11, "bold"),
            text_color=NV_STYLE["text_secondary"],
        ).pack(anchor="w", padx=12, pady=(8, 2))

        entry = ctk.CTkEntry(
            box,
            height=32,
            placeholder_text=placeholder,
            fg_color="#1E1E1E",
            border_color="#333333",
            text_color=NV_STYLE["text_primary"],
            font=("Consolas", 12),
        )
        entry.insert(0, str(value))
        entry.pack(fill="x", padx=12, pady=(0, 10))
        self.fields[key] = entry

    def _add_combo_field(
        self,
        key: str,
        label: str,
        value: str,
        options: list[str],
        row: int,
        col: int,
    ):
        box = ctk.CTkFrame(
            self.scroll_form,
            fg_color="#161616",
            corner_radius=NV_STYLE["radius_control"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        box.grid(
            row=row,
            column=col,
            sticky="ew",
            padx=(16 if col == 0 else 8, 8 if col == 0 else 16),
            pady=5,
        )

        ctk.CTkLabel(
            box,
            text=label,
            font=("Segoe UI", 11, "bold"),
            text_color=NV_STYLE["text_secondary"],
        ).pack(anchor="w", padx=12, pady=(8, 2))

        combo = ctk.CTkComboBox(
            box,
            height=32,
            values=options,
            fg_color="#1E1E1E",
            border_color="#333333",
            button_color="#2A2A2A",
            button_hover_color="#3A3A3A",
            text_color=NV_STYLE["text_primary"],
            font=("Consolas", 12),
        )
        combo.set(value if value in options else (options[0] if options else value))
        combo.pack(fill="x", padx=12, pady=(0, 10))
        self.fields[key] = combo

    def _add_switch_field(
        self,
        key: str,
        label: str,
        enabled: bool,
        row: int,
        col: int,
    ):
        box = ctk.CTkFrame(
            self.scroll_form,
            fg_color="#161616",
            corner_radius=NV_STYLE["radius_control"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        box.grid(
            row=row,
            column=col,
            sticky="ew",
            padx=(16 if col == 0 else 8, 8 if col == 0 else 16),
            pady=5,
        )

        sw = ctk.CTkSwitch(
            box,
            text=label,
            font=("Segoe UI", 12, "bold"),
            text_color=NV_STYLE["text_primary"],
            progress_color="#7C3AED",
        )
        if enabled:
            sw.select()
        else:
            sw.deselect()
        sw.pack(anchor="w", padx=14, pady=14)
        self.fields[key] = sw

    def _collect_values(self) -> dict[str, str]:
        collected: dict[str, str] = {}
        for key, widget in self.fields.items():
            if isinstance(widget, ctk.CTkSwitch):
                collected[key] = "true" if widget.get() else "false"
            else:
                collected[key] = widget.get().strip()
        return collected

    # ---------------- ACCIONES ----------------

    def _handle_back(self):
        if self.mode == "creation" and self.on_back_manager is not None:
            self.on_back_manager(None)
        else:
            self.on_back_installed()

    def _persist(self) -> dict[str, str] | None:
        if not self.server_info:
            return None

        values = self._collect_values()
        try:
            port = int(values.get("port", "25565"))
            int(values.get("max_players", "10"))
        except ValueError:
            self.feedback_lbl.configure(
                text="⚠ Puerto y máximo de jugadores deben ser números enteros.",
                text_color="#F59E0B",
            )
            return None

        game_name = self.server_info.get("game", "Minecraft (PaperMC)")
        server_name = self.server_info.get("name", "Servidor KiraNet")
        server_dir = Path(self.server_info.get("path", "")).resolve()

        try:
            write_game_config(game_name, server_dir, values, log_callback=self.on_log)
            self.server_info["port"] = port
            self.feedback_lbl.configure(
                text="✔ Configuración guardada correctamente.",
                text_color="#22C55E",
            )
            self.on_log(f"[CONFIG] Configuración actualizada para '{server_name}' ({game_name}).")
            return values
        except Exception as e:
            self.feedback_lbl.configure(text=f"✖ Error al guardar: {e}", text_color="#EF4444")
            self.on_log(f"[ERROR] No se pudo guardar la configuración: {e}")
            return None

    def _save_only(self):
        saved = self._persist()
        if saved is not None and self.mode == "creation" and self.on_back_manager is not None:
            self.on_back_manager(saved)

    def _save_and_launch(self):
        saved = self._persist()
        if saved is None:
            return

        game_name = self.server_info.get("game", "Minecraft (PaperMC)")
        server_name = self.server_info.get("name", "Servidor KiraNet")
        target_dir = self.server_info.get("path", "")
        port = int(saved.get("port", 25565))

        server = (
            MinecraftPaperServer(server_dir=target_dir, log_callback=self.on_log)
            if game_name == "Minecraft (PaperMC)"
            else SteamGameServer(server_dir=target_dir, game_name=game_name, log_callback=self.on_log)
        )
        self.on_launch_server(server, game_name, server_name, port, "0.0.0.0", "")