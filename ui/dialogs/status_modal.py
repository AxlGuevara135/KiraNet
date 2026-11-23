import customtkinter as ctk
from ui.theme import NV_STYLE


class KiraNetAlertModal(ctk.CTkToplevel):
    """Ventana emergente con la estética oscura de KiraNet."""

    def __init__(
        self,
        master,
        title: str,
        header_text: str,
        message: str,
        accent_color: str = "#76B900",
        badge_text: str = "⚡ KIRANET STATUS",
    ):
        super().__init__(master)
        self.title(title)
        self.geometry("490x255")
        self.resizable(False, False)
        self.configure(fg_color=NV_STYLE["bg_surface"])

        self.transient(master)
        self.grab_set()
        self._center_over_master(master, 490, 255)

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=22, pady=(16, 4))

        ctk.CTkLabel(
            top_bar,
            text=badge_text,
            font=("Segoe UI", 11, "bold"),
            text_color=accent_color,
        ).pack(side="left")

        ctk.CTkLabel(
            self,
            text=header_text,
            font=("Segoe UI", 19, "bold"),
            text_color=NV_STYLE["text_primary"],
            anchor="w",
        ).pack(fill="x", padx=22, pady=(2, 8))

        card = ctk.CTkFrame(
            self,
            fg_color="#171717",
            corner_radius=NV_STYLE["radius_control"],
            border_width=1,
            border_color=NV_STYLE["border_subtle"],
        )
        card.pack(fill="both", expand=True, padx=22, pady=(0, 14))

        ctk.CTkLabel(
            card,
            text=message,
            font=("Segoe UI", 12),
            text_color=NV_STYLE["text_secondary"],
            justify="left",
            wraplength=415,
            anchor="nw",
        ).pack(fill="both", expand=True, padx=14, pady=12)

        ctk.CTkButton(
            self,
            text="ACEPTAR",
            width=125,
            height=34,
            corner_radius=NV_STYLE["radius_control"],
            fg_color=accent_color,
            hover_color="#3B7A20" if accent_color == "#76B900" else NV_STYLE["bg_control_hover"],
            text_color="#FFFFFF",
            font=("Segoe UI", 12, "bold"),
            command=self.destroy,
        ).pack(pady=(0, 16))

    def _center_over_master(self, master, w: int, h: int):
        self.update_idletasks()
        try:
            x = max(0, master.winfo_rootx() + (master.winfo_width() - w) // 2)
            y = max(0, master.winfo_rooty() + (master.winfo_height() - h) // 2)
        except Exception:
            x, y = 200, 150
        self.geometry(f"{w}x{h}+{x}+{y}")