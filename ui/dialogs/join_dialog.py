import re
import threading
from tkinter import messagebox
import customtkinter as ctk

from utils.zerotier_manager import ZeroTierManager


class JoinFriendDialog(ctk.CTkToplevel):
    """Ventana modal para que un amigo se una a la red ZeroTier con un código KIRANET-ZT-..."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Unirse a Partida - KiraNet")
        self.geometry("530x255")
        self.resizable(False, False)
        self.grab_set()

        ctk.CTkLabel(
            self,
            text="Pega el Código de Invitación de tu amigo:",
            font=("Segoe UI", 16, "bold"),
        ).pack(pady=(22, 8), padx=24, anchor="w")

        self.code_entry = ctk.CTkEntry(
            self,
            width=480,
            height=38,
            placeholder_text="KIRANET-ZT-eyJpcCI6...",
        )
        self.code_entry.pack(padx=24, pady=(0, 12))

        self.status_lbl = ctk.CTkLabel(
            self,
            text="KiraNet instalará ZeroTier si falta, conectará tu PC y copiará la IP del servidor.",
            font=("Segoe UI", 12),
            text_color="#94A3B8",
        )
        self.status_lbl.pack(padx=24, pady=(0, 14), anchor="w")

        self.join_btn = ctk.CTkButton(
            self,
            text="Unirse y Copiar IP",
            width=480,
            height=42,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=("Segoe UI", 14, "bold"),
            command=self._on_join_clicked,
        )
        self.join_btn.pack(padx=24)

    def _on_join_clicked(self):
        raw_code = self.code_entry.get().strip()
        try:
            data = ZeroTierManager.parse_invite_code(raw_code)
        except Exception as e:
            messagebox.showerror("Código inválido", str(e), parent=self)
            return

        self.join_btn.configure(state="disabled", text="Conectando a ZeroTier...")

        def update_status(msg: str):
            clean = re.sub(r"^\[ZEROTIER[^\]]*\]\s*", "", msg)
            if self.winfo_exists():
                self.after(0, lambda txt=clean: self.status_lbl.configure(text=txt, text_color="#38BDF8"))

        def worker():
            try:
                ZeroTierManager.join_and_get_ip(
                    network_id=data["net"],
                    api_token=data.get("tok", ""),
                    member_name="KiraNet-Friend",
                    log_callback=update_status,
                )
                server_addr = f"{data['ip']}:{data['port']}"
                self.after(0, lambda: self._on_success(server_addr, data.get("game", "")))
            except Exception as e:
                err_msg = str(e)
                if self.winfo_exists():
                    self.after(0, lambda err=err_msg: messagebox.showerror("Error al conectar", err, parent=self))
                    self.after(0, lambda: self.join_btn.configure(state="normal", text="Unirse y Copiar IP"))

        threading.Thread(target=worker, daemon=True).start()

    def _on_success(self, server_addr: str, game_name: str):
        self.clipboard_clear()
        self.clipboard_append(server_addr)
        messagebox.showinfo(
            "¡Conectado!",
            f"Ya estás conectado a la red virtual ZeroTier.\n\n"
            f"Dirección del servidor ({game_name}):\n{server_addr}\n\n"
            "La dirección ya se copió a tu portapapeles. Pégala en el juego y entra.",
            parent=self,
        )
        self.destroy()