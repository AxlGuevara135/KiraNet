from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable
import customtkinter as ctk

from core.mod_manager import ModManager
from ui.theme import GAME_THEMES, NV_STYLE


class ModsManagerDialog(ctk.CTkToplevel):
    """Ventana modal para instalar, activar/desactivar y eliminar mods o plugins por servidor."""

    def __init__(
        self,
        master,
        game_name: str,
        server_dir: str | Path,
        on_log: Callable[[str], None] | None = None,
    ):
        super().__init__(master)
        self.game_name = game_name
        self.server_dir = Path(server_dir).resolve()
        self.on_log = on_log or print

        theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        self.accent_color = theme.get("accent", "#76B900")
        self.primary_color = theme.get("primary", "#4C9A2A")
        self.hover_color = theme.get("hover", "#3B7A20")

        self.support_info = ModManager.get_support_info(game_name)

        self.title(f"Mods y Plugins — {game_name}")
        self.geometry("620x520")
        self.minsize(560, 440)
        self.configure(fg_color=NV_STYLE["bg_surface"])
        self.transient(master)
        self.grab_set()

        self._build_ui()
        self._refresh_mods_list()

    def _log(self, msg: str):
        self.on_log(f"[MODS] {msg}")

    def _build_ui(self):
        # Cabecera
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            header,
            text=f"🧩  GESTOR DE MODS — {self.game_name.upper()}",
            font=("Segoe UI", 16, "bold"),
            text_color=self.accent_color,
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text=f"Formato: {self.support_info['label']}  |  Carpeta: {self.server_dir}",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
            wraplength=570,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        # Contenedor de instalación
        install_box = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        install_box.pack(fill="x", padx=20, pady=(6, 12))

        mod_type = self.support_info["type"]

        if mod_type == "unsupported":
            ctk.CTkLabel(
                install_box,
                text="Terraria Dedicated Server oficial no admite mods en vanilla (requiere tModLoader).",
                font=("Segoe UI", 12),
                text_color="#F59E0B",
                wraplength=550,
            ).pack(padx=14, pady=14)

        elif mod_type in ("files", "zip_folder"):
            ctk.CTkLabel(
                install_box,
                text="Agregar archivo local desde tu PC",
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
            ).pack(anchor="w", padx=14, pady=(10, 6))

            row = ctk.CTkFrame(install_box, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(0, 12))

            self.file_path_entry = ctk.CTkEntry(
                row,
                height=34,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                border_color=NV_STYLE["border_subtle"],
                placeholder_text="Selecciona un archivo de mod o plugin...",
            )
            self.file_path_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

            ctk.CTkButton(
                row,
                text="📂 Buscar",
                width=90,
                height=34,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                hover_color=NV_STYLE["bg_control_hover"],
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
                command=self._pick_mod_file,
            ).pack(side="left", padx=(0, 8))

            ctk.CTkButton(
                row,
                text="+ Instalar",
                width=95,
                height=34,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=self.primary_color,
                hover_color=self.hover_color,
                font=("Segoe UI", 12, "bold"),
                command=self._install_file_mod,
            ).pack(side="left")

        elif mod_type in ("workshop_pz", "workshop_dst"):
            ctk.CTkLabel(
                install_box,
                text="Agregar mod de Steam Workshop (ID numérico o URL)",
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
            ).pack(anchor="w", padx=14, pady=(10, 6))

            row1 = ctk.CTkFrame(install_box, fg_color="transparent")
            row1.pack(fill="x", padx=14, pady=(0, 8))

            self.workshop_entry = ctk.CTkEntry(
                row1,
                height=34,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                border_color=NV_STYLE["border_subtle"],
                placeholder_text="Ej. 2694448564 o https://steamcommunity.com/sharedfiles/filedetails/?id=...",
            )
            self.workshop_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

            ctk.CTkButton(
                row1,
                text="+ Agregar",
                width=95,
                height=34,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=self.primary_color,
                hover_color=self.hover_color,
                font=("Segoe UI", 12, "bold"),
                command=self._add_workshop_mod,
            ).pack(side="left")

            if mod_type == "workshop_pz":
                self.pz_mod_id_entry = ctk.CTkEntry(
                    install_box,
                    height=32,
                    corner_radius=NV_STYLE["radius_control"],
                    fg_color=NV_STYLE["bg_control"],
                    border_color=NV_STYLE["border_subtle"],
                    placeholder_text="Mod ID interno opcional para Mods= (ej. ModManager)",
                )
                self.pz_mod_id_entry.pack(fill="x", padx=14, pady=(0, 12))
            else:
                ctk.CTkFrame(install_box, height=4, fg_color="transparent").pack()

        # Lista de mods instalados
        list_header = ctk.CTkFrame(self, fg_color="transparent")
        list_header.pack(fill="x", padx=20, pady=(0, 4))

        ctk.CTkLabel(
            list_header,
            text="MODS / PLUGINS REGISTRADOS",
            font=("Segoe UI", 12, "bold"),
            text_color=self.accent_color,
        ).pack(side="left")

        ctk.CTkButton(
            list_header,
            text="↻ Actualizar",
            width=90,
            height=26,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            font=("Segoe UI", 11),
            command=self._refresh_mods_list,
        ).pack(side="right")

        self.mods_scroll = ctk.CTkScrollableFrame(
            self,
            fg_color="#141414",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.mods_scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        # Pie
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkButton(
            footer,
            text="Cerrar",
            width=110,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            hover_color=NV_STYLE["bg_control_hover"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            command=self.destroy,
        ).pack(side="right")

    def _pick_mod_file(self):
        exts = self.support_info.get("exts", [])
        pattern = " ".join(f"*{ext}" for ext in exts) if exts else "*.*"
        filetypes = [("Archivos de mod", pattern), ("Todos los archivos", "*.*")]
        selected = filedialog.askopenfilename(parent=self, filetypes=filetypes)
        if selected:
            self.file_path_entry.delete(0, "end")
            self.file_path_entry.insert(0, selected)

    def _install_file_mod(self):
        raw_path = self.file_path_entry.get().strip()
        if not raw_path:
            messagebox.showwarning("Sin archivo", "Selecciona primero un archivo de mod o plugin.", parent=self)
            return
        try:
            msg = ModManager.install_local_file(self.game_name, self.server_dir, raw_path)
            self._log(msg)
            self.file_path_entry.delete(0, "end")
            self._refresh_mods_list()
            messagebox.showinfo("Instalado", msg, parent=self)
        except Exception as e:
            messagebox.showerror("Error al instalar", str(e), parent=self)

    def _add_workshop_mod(self):
        raw_ws = self.workshop_entry.get().strip()
        if not raw_ws:
            messagebox.showwarning("Dato faltante", "Ingresa un ID o URL de Steam Workshop.", parent=self)
            return
        pz_mid = ""
        if hasattr(self, "pz_mod_id_entry"):
            pz_mid = self.pz_mod_id_entry.get().strip()
        try:
            msg = ModManager.add_workshop_mod(
                self.game_name,
                self.server_dir,
                raw_ws,
                pz_mod_id=pz_mid,
            )
            self._log(msg)
            self.workshop_entry.delete(0, "end")
            if hasattr(self, "pz_mod_id_entry"):
                self.pz_mod_id_entry.delete(0, "end")
            self._refresh_mods_list()
            messagebox.showinfo("Mod agregado", msg, parent=self)
        except Exception as e:
            messagebox.showerror("Error al agregar mod", str(e), parent=self)

    def _toggle_mod(self, mod_id: str):
        try:
            ModManager.toggle_mod(self.game_name, self.server_dir, mod_id)
            self._log(f"Estado alternado para '{mod_id}'.")
            self._refresh_mods_list()
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _remove_mod(self, mod_id: str, mod_name: str):
        confirm = messagebox.askyesno(
            "Eliminar mod",
            f"¿Eliminar '{mod_name}' de este servidor?",
            parent=self,
        )
        if not confirm:
            return
        try:
            ModManager.remove_mod(self.game_name, self.server_dir, mod_id)
            self._log(f"Eliminado '{mod_name}'.")
            self._refresh_mods_list()
        except Exception as e:
            messagebox.showerror("Error al eliminar", str(e), parent=self)

    def _refresh_mods_list(self):
        for child in self.mods_scroll.winfo_children():
            child.destroy()

        mods = ModManager.list_mods(self.game_name, self.server_dir)
        if not mods:
            ctk.CTkLabel(
                self.mods_scroll,
                text="No hay mods o plugins instalados aún en este servidor.",
                font=("Segoe UI", 12),
                text_color=NV_STYLE["text_secondary"],
            ).pack(pady=24)
            return

        for mod in mods:
            row = ctk.CTkFrame(
                self.mods_scroll,
                fg_color=NV_STYLE["bg_control"],
                corner_radius=NV_STYLE["radius_control"],
            )
            row.pack(fill="x", padx=6, pady=4)

            status_text = "ACTIVO" if mod["enabled"] else "DESACTIVADO"
            status_color = "#22C55E" if mod["enabled"] else "#94A3B8"

            ctk.CTkLabel(
                row,
                text=f"• {mod['name']}",
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
            ).pack(side="left", padx=(10, 8), pady=8)

            ctk.CTkLabel(
                row,
                text=status_text,
                font=("Segoe UI", 10, "bold"),
                text_color=status_color,
            ).pack(side="left")

            ctk.CTkButton(
                row,
                text="🗑",
                width=32,
                height=26,
                corner_radius=NV_STYLE["radius_control"],
                fg_color="#7F1D1D",
                hover_color="#991B1B",
                command=lambda mid=mod["id"], mname=mod["name"]: self._remove_mod(mid, mname),
            ).pack(side="right", padx=(4, 8), pady=6)

            if mod.get("kind") in ("file", "folder"):
                toggle_label = "Desactivar" if mod["enabled"] else "Activar"
                ctk.CTkButton(
                    row,
                    text=toggle_label,
                    width=82,
                    height=26,
                    corner_radius=NV_STYLE["radius_control"],
                    fg_color="#2A2A2A",
                    hover_color="#3A3A3A",
                    font=("Segoe UI", 11),
                    command=lambda mid=mod["id"]: self._toggle_mod(mid),
                ).pack(side="right", padx=4, pady=6)