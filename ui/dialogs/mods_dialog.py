import io
import threading
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable
import customtkinter as ctk
from PIL import Image

from core.mod_manager import ModManager
from core.mod_sources import (
    ModCatalogClient,
    ModSearchResult,
    fetch_icon_bytes,
    get_other_mod_portals,
    infer_minecraft_loader,
)
from ui.theme import GAME_THEMES, NV_STYLE


class ModsManagerDialog(ctk.CTkToplevel):
    """Ventana modal para instalar, activar/desactivar, eliminar y descargar mods o plugins."""

    def __init__(
        self,
        master,
        game_name: str,
        server_dir: str | Path,
        on_log: Callable[[str], None] | None = None,
        mc_version: str = "",
    ):
        super().__init__(master)
        self.game_name = game_name
        self.server_dir = Path(server_dir).resolve()
        self.on_log = on_log or print
        self.mc_version = mc_version.strip()

        theme = GAME_THEMES.get(game_name, GAME_THEMES["Minecraft (PaperMC)"])
        self.accent_color = theme.get("accent", "#76B900")
        self.primary_color = theme.get("primary", "#4C9A2A")
        self.hover_color = theme.get("hover", "#3B7A20")

        self.support_info = ModManager.get_support_info(game_name)
        self.catalog_client = ModCatalogClient(log_callback=self._log)
        self._is_busy = False
        self._result_icons: list[ctk.CTkImage] = []

        self.title(f"Mods y Plugins — {game_name}")
        self.geometry("680x620")
        self.minsize(580, 480)
        self.configure(fg_color=NV_STYLE["bg_surface"])
        self.transient(master)
        self.grab_set()

        self._build_ui()
        self._refresh_mods_list()

    def _log(self, msg: str):
        self.on_log(f"[MODS] {msg}")

    def _supports_modrinth_catalog(self) -> bool:
        low = self.game_name.lower()
        return "minecraft" in low and any(x in low for x in ("fabric", "forge", "neoforge"))

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(14, 6))

        ctk.CTkLabel(
            header,
            text=f"🧩  GESTOR DE MODS — {self.game_name.upper()}",
            font=("Segoe UI", 16, "bold"),
            text_color=self.accent_color,
        ).pack(anchor="w")

        ver_txt = f"  |  MC: {self.mc_version}" if self.mc_version else ""
        ctk.CTkLabel(
            header,
            text=f"Formato: {self.support_info['label']}{ver_txt}  |  Carpeta: {self.server_dir}",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
            wraplength=630,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        self.tabview = ctk.CTkTabview(
            self,
            corner_radius=NV_STYLE["radius_card"],
            fg_color="#171717",
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
            segmented_button_selected_color=self.primary_color,
            segmented_button_selected_hover_color=self.hover_color,
        )
        self.tabview.pack(fill="both", expand=True, padx=20, pady=(6, 10))

        self.tab_local = self.tabview.add("📦 Locales y Workshop")
        self._build_local_tab(self.tab_local)

        if self._supports_modrinth_catalog():
            self.tab_online = self.tabview.add("🌐 Modrinth (Directo)")
            self._build_modrinth_tab(self.tab_online)

        self.tab_portals = self.tabview.add("🔗 Otras Páginas")
        self._build_portals_tab(self.tab_portals)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(0, 14))

        self.status_lbl = ctk.CTkLabel(
            footer,
            text="",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
        )
        self.status_lbl.pack(side="left")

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

    def _build_local_tab(self, parent):
        install_box = ctk.CTkFrame(
            parent,
            fg_color="#141414",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        install_box.pack(fill="x", padx=6, pady=(6, 10))

        mod_type = self.support_info["type"]

        if mod_type == "unsupported":
            ctk.CTkLabel(
                install_box,
                text="Terraria Dedicated Server oficial no admite mods en vanilla (requiere tModLoader).",
                font=("Segoe UI", 12),
                text_color="#F59E0B",
                wraplength=580,
            ).pack(padx=14, pady=12)

        elif mod_type in ("files", "zip_folder"):
            ctk.CTkLabel(
                install_box,
                text="Agregar archivo local desde tu PC",
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
            ).pack(anchor="w", padx=12, pady=(8, 6))

            row = ctk.CTkFrame(install_box, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=(0, 10))

            self.file_path_entry = ctk.CTkEntry(
                row,
                height=32,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                border_color=NV_STYLE["border_subtle"],
                placeholder_text="Selecciona un archivo de mod o plugin...",
            )
            self.file_path_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

            ctk.CTkButton(
                row,
                text="📂 Buscar",
                width=88,
                height=32,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                hover_color=NV_STYLE["bg_control_hover"],
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
                command=self._pick_mod_file,
            ).pack(side="left", padx=(0, 6))

            ctk.CTkButton(
                row,
                text="+ Instalar",
                width=92,
                height=32,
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
            ).pack(anchor="w", padx=12, pady=(8, 6))

            row1 = ctk.CTkFrame(install_box, fg_color="transparent")
            row1.pack(fill="x", padx=12, pady=(0, 8))

            self.workshop_entry = ctk.CTkEntry(
                row1,
                height=32,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=NV_STYLE["bg_control"],
                border_color=NV_STYLE["border_subtle"],
                placeholder_text="Ej. 2694448564 o URL de Steam Workshop...",
            )
            self.workshop_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

            ctk.CTkButton(
                row1,
                text="+ Agregar",
                width=92,
                height=32,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=self.primary_color,
                hover_color=self.hover_color,
                font=("Segoe UI", 12, "bold"),
                command=self._add_workshop_mod,
            ).pack(side="left")

            if mod_type == "workshop_pz":
                self.pz_mod_id_entry = ctk.CTkEntry(
                    install_box,
                    height=30,
                    corner_radius=NV_STYLE["radius_control"],
                    fg_color=NV_STYLE["bg_control"],
                    border_color=NV_STYLE["border_subtle"],
                    placeholder_text="Mod ID interno opcional para Mods= (ej. ModManager)",
                )
                self.pz_mod_id_entry.pack(fill="x", padx=12, pady=(0, 10))

        list_header = ctk.CTkFrame(parent, fg_color="transparent")
        list_header.pack(fill="x", padx=6, pady=(0, 4))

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
            parent,
            fg_color="#141414",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.mods_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 4))

    def _build_modrinth_tab(self, parent):
        info_box = ctk.CTkFrame(
            parent,
            fg_color="#141414",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        info_box.pack(fill="x", padx=6, pady=(6, 8))

        loader_name = infer_minecraft_loader(self.game_name)
        ver_label = self.mc_version or "Todas las versiones"
        ctk.CTkLabel(
            info_box,
            text=f"Fuente: Modrinth (sin API Key)  ·  Loader: {loader_name.upper()}  ·  Versión: {ver_label}",
            font=("Segoe UI", 11, "bold"),
            text_color=self.accent_color,
        ).pack(anchor="w", padx=12, pady=8)

        search_row = ctk.CTkFrame(parent, fg_color="transparent")
        search_row.pack(fill="x", padx=6, pady=(0, 8))

        self.search_entry = ctk.CTkEntry(
            search_row,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=NV_STYLE["bg_control"],
            border_color=NV_STYLE["border_subtle"],
            placeholder_text="Buscar mods en Modrinth (ej. Lithium, Sodium, Waystones, Create)...",
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.search_entry.bind("<Return>", lambda _e: self._start_search_mods())

        self.search_btn = ctk.CTkButton(
            search_row,
            text="🔍 Buscar",
            width=105,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=self.primary_color,
            hover_color=self.hover_color,
            font=("Segoe UI", 12, "bold"),
            command=self._start_search_mods,
        )
        self.search_btn.pack(side="left")

        self.results_scroll = ctk.CTkScrollableFrame(
            parent,
            fg_color="#141414",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        self.results_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        ctk.CTkLabel(
            self.results_scroll,
            text="Escribe un nombre de mod y pulsa Buscar para instalarlo directo en mods/.",
            font=("Segoe UI", 12),
            text_color=NV_STYLE["text_secondary"],
        ).pack(pady=24)

    def _build_portals_tab(self, parent):
        ctk.CTkLabel(
            parent,
            text="Otras páginas disponibles de mods",
            font=("Segoe UI", 13, "bold"),
            text_color=self.accent_color,
        ).pack(anchor="w", padx=8, pady=(8, 2))

        ctk.CTkLabel(
            parent,
            text="Abre estos portales en tu navegador para descargar archivos manualmente y luego instálalos desde la pestaña Locales.",
            font=("Segoe UI", 11),
            text_color=NV_STYLE["text_secondary"],
            wraplength=590,
            justify="left",
        ).pack(anchor="w", padx=8, pady=(0, 10))

        scroll = ctk.CTkScrollableFrame(
            parent,
            fg_color="#141414",
            corner_radius=NV_STYLE["radius_card"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        scroll.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        for portal in get_other_mod_portals(self.game_name):
            card = ctk.CTkFrame(
                scroll,
                fg_color=NV_STYLE["bg_control"],
                corner_radius=NV_STYLE["radius_control"],
            )
            card.pack(fill="x", padx=6, pady=5)

            left = ctk.CTkFrame(card, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True, padx=10, pady=8)

            ctk.CTkLabel(
                left,
                text=portal["name"],
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
                anchor="w",
            ).pack(fill="x")

            ctk.CTkLabel(
                left,
                text=portal["note"],
                font=("Segoe UI", 11),
                text_color=NV_STYLE["text_secondary"],
                anchor="w",
            ).pack(fill="x", pady=(2, 0))

            ctk.CTkButton(
                card,
                text="Abrir ↗",
                width=85,
                height=30,
                corner_radius=NV_STYLE["radius_control"],
                fg_color="#2A2A2A",
                hover_color="#3A3A3A",
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
                font=("Segoe UI", 11, "bold"),
                command=lambda u=portal["url"]: webbrowser.open(u),
            ).pack(side="right", padx=(6, 10), pady=8)

    def _start_search_mods(self):
        if self._is_busy:
            return
        query = self.search_entry.get().strip()
        loader = infer_minecraft_loader(self.game_name)

        self._is_busy = True
        self.search_btn.configure(state="disabled", text="Buscando...")
        self.status_lbl.configure(text="Buscando en Modrinth...")

        def worker():
            try:
                items = self.catalog_client.search_modrinth(
                    query=query,
                    loader=loader,
                    mc_version=self.mc_version,
                )
                self.after(0, lambda: self._render_search_results(items))
            except Exception as err:
                self.after(0, lambda e=err: self._on_online_error(str(e)))
            finally:
                self.after(0, self._reset_search_state)

        threading.Thread(target=worker, daemon=True).start()

    def _reset_search_state(self):
        self._is_busy = False
        if hasattr(self, "search_btn"):
            self.search_btn.configure(state="normal", text="🔍 Buscar")
        self.status_lbl.configure(text="")

    def _on_online_error(self, msg: str):
        self.status_lbl.configure(text="")
        messagebox.showerror("Error en catálogo", msg, parent=self)

    def _render_search_results(self, results: list[ModSearchResult]):
        for w in self.results_scroll.winfo_children():
            w.destroy()
        self._result_icons.clear()

        if not results:
            ctk.CTkLabel(
                self.results_scroll,
                text="No se encontraron mods en Modrinth con esos filtros.",
                font=("Segoe UI", 12),
                text_color=NV_STYLE["text_secondary"],
            ).pack(pady=24)
            return

        for mod in results:
            card = ctk.CTkFrame(
                self.results_scroll,
                fg_color=NV_STYLE["bg_control"],
                corner_radius=NV_STYLE["radius_control"],
            )
            card.pack(fill="x", padx=6, pady=5)

            icon_box = ctk.CTkFrame(
                card,
                width=48,
                height=48,
                corner_radius=NV_STYLE["radius_control"],
                fg_color="#141414",
                border_width=1,
                border_color=NV_STYLE["border_subtle"],
            )
            icon_box.pack(side="left", padx=(10, 0), pady=8)
            icon_box.pack_propagate(False)

            icon_lbl = ctk.CTkLabel(
                icon_box,
                text="🧩",
                font=("Segoe UI", 18),
                text_color=self.accent_color,
            )
            icon_lbl.place(relx=0.5, rely=0.5, anchor="center")

            if mod.icon_url:
                self._load_mod_icon_async(mod.icon_url, icon_lbl)

            center = ctk.CTkFrame(card, fg_color="transparent")
            center.pack(side="left", fill="both", expand=True, padx=10, pady=8)

            dl_fmt = f"{mod.downloads:,}".replace(",", ".")
            ctk.CTkLabel(
                center,
                text=f"{mod.title}  ·  por {mod.author}  ({dl_fmt} descargas)",
                font=("Segoe UI", 12, "bold"),
                text_color=NV_STYLE["text_primary"],
                anchor="w",
            ).pack(fill="x")

            raw_desc = (mod.summary or "Sin descripción disponible.").strip()
            summary = raw_desc if len(raw_desc) <= 150 else raw_desc[:147] + "..."
            ctk.CTkLabel(
                center,
                text=summary,
                font=("Segoe UI", 11),
                text_color=NV_STYLE["text_secondary"],
                anchor="w",
                justify="left",
                wraplength=390,
            ).pack(fill="x", pady=(2, 0))

            ctk.CTkButton(
                card,
                text="⬇ Instalar",
                width=95,
                height=30,
                corner_radius=NV_STYLE["radius_control"],
                fg_color=self.primary_color,
                hover_color=self.hover_color,
                font=("Segoe UI", 11, "bold"),
                command=lambda m=mod: self._install_modrinth_mod(m),
            ).pack(side="right", padx=(6, 10), pady=8)

    def _load_mod_icon_async(self, icon_url: str, target_label: ctk.CTkLabel):
        def worker():
            raw = fetch_icon_bytes(icon_url)
            if not raw:
                return
            try:
                with Image.open(io.BytesIO(raw)) as img:
                    rgba = img.convert("RGBA")
                    ctk_img = ctk.CTkImage(light_image=rgba, dark_image=rgba, size=(42, 42))

                def apply_icon():
                    if target_label.winfo_exists():
                        self._result_icons.append(ctk_img)
                        target_label.configure(image=ctk_img, text="")

                self.after(0, apply_icon)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _install_modrinth_mod(self, mod: ModSearchResult):
        if self._is_busy:
            return
        loader = infer_minecraft_loader(self.game_name)
        mods_dir = self.server_dir / "mods"

        self._is_busy = True
        self.status_lbl.configure(text=f"Instalando {mod.title}...")

        def worker():
            try:
                installed_names = self.catalog_client.install_modrinth_mod(
                    project_id=mod.project_id,
                    loader=loader,
                    mods_dir=mods_dir,
                    mc_version=self.mc_version,
                    install_required_deps=True,
                )
                self.after(0, lambda names=installed_names: self._on_mod_installed(mod.title, names))
            except Exception as err:
                self.after(0, lambda e=err: self._on_online_error(str(e)))
            finally:
                self.after(0, lambda: setattr(self, "_is_busy", False))
                self.after(0, lambda: self.status_lbl.configure(text=""))

        threading.Thread(target=worker, daemon=True).start()

    def _on_mod_installed(self, title: str, filenames: list[str]):
        self._refresh_mods_list()
        joined = ", ".join(filenames)
        self._log(f"Instalado '{title}': {joined}")
        messagebox.showinfo(
            "Mod instalado",
            f"Se instaló '{title}' en mods/:\n{joined}",
            parent=self,
        )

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