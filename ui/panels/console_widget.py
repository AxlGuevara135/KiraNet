import queue
from typing import Callable
import customtkinter as ctk


class ConsolePanel(ctk.CTkFrame):
    """Panel derecho de consola en vivo con cola por lotes, recorte de líneas y progreso."""

    def __init__(
        self,
        master,
        on_stop_clicked: Callable[[], None] | None = None,
        max_lines: int = 1500,
        **kwargs,
    ):
        super().__init__(
            master,
            corner_radius=12,
            fg_color="#2B2B2B",
            border_width=1,
            border_color="#22543D",
            **kwargs,
        )
        self.on_stop_clicked = on_stop_clicked
        self._max_lines = max_lines
        self._log_queue: queue.Queue[str] = queue.Queue()
        self._progress_queue: queue.Queue[tuple[float, str]] = queue.Queue()

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        term_header = ctk.CTkFrame(self, fg_color="transparent")
        term_header.grid(row=0, column=0, padx=20, pady=(18, 8), sticky="ew")

        self.term_title = ctk.CTkLabel(
            term_header,
            text="Terminal de Salida y Logs en Vivo",
            font=("Segoe UI", 18, "bold"),
            text_color="#F8FAFC",
        )
        self.term_title.pack(side="left")

        ctk.CTkButton(
            term_header,
            text="Limpiar Consola",
            width=120,
            height=30,
            fg_color="#333533",
            text_color="#FFFFFF",
            command=self.clear,
        ).pack(side="right")

        self.stop_btn = ctk.CTkButton(
            term_header,
            text="Detener Servidor",
            width=135,
            height=30,
            fg_color="#991B1B",
            hover_color="#7F1D1D",
            text_color="#FFFFFF",
            state="disabled",
            command=self._handle_stop,
        )
        self.stop_btn.pack(side="right", padx=(0, 8))

        self.console_box = ctk.CTkTextbox(
            self,
            font=("Consolas", 13),
            fg_color="#0D0F14",
            text_color="#D8DEE9",
            corner_radius=8,
            wrap="word",
            state="disabled",
        )
        self.console_box.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="nsew")

        # Barra de progreso inferior hasta que cargue el servidor por completo
        progress_container = ctk.CTkFrame(
            self,
            fg_color="#1A1C22",
            corner_radius=8,
            border_width=1,
            border_color="#333740",
        )
        progress_container.grid(row=2, column=0, padx=20, pady=(0, 18), sticky="ew")
        progress_container.grid_columnconfigure(0, weight=1)

        top_prog = ctk.CTkFrame(progress_container, fg_color="transparent")
        top_prog.grid(row=0, column=0, padx=12, pady=(8, 4), sticky="ew")

        self.progress_status_lbl = ctk.CTkLabel(
            top_prog,
            text="En espera de acción...",
            font=("Segoe UI", 12, "bold"),
            text_color="#E2E8F0",
        )
        self.progress_status_lbl.pack(side="left")

        self.progress_pct_lbl = ctk.CTkLabel(
            top_prog,
            text="0%",
            font=("Consolas", 12, "bold"),
            text_color="#76B900",
        )
        self.progress_pct_lbl.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(
            progress_container,
            height=10,
            corner_radius=6,
            fg_color="#0D0F14",
            progress_color="#76B900",
        )
        self.progress_bar.set(0.0)
        self.progress_bar.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="ew")

        self.after(100, self._flush_queue)

    def _handle_stop(self):
        if self.on_stop_clicked:
            self.on_stop_clicked()

    def set_running_state(self, running: bool):
        self.stop_btn.configure(state="normal" if running else "disabled")

    def set_border_color(self, border_hex: str):
        self.configure(border_color=border_hex)
        self.progress_bar.configure(progress_color=border_hex)
        self.progress_pct_lbl.configure(text_color=border_hex)

    def set_progress(self, value: float, status: str = ""):
        """Encola actualización de barra de progreso desde cualquier hilo."""
        clamped = max(0.0, min(1.0, float(value)))
        self._progress_queue.put((clamped, status))

    def log(self, message: str):
        """Encola un mensaje desde cualquier hilo de forma segura."""
        self._log_queue.put(message)

    def clear(self):
        while not self._log_queue.empty():
            try:
                self._log_queue.get_nowait()
            except queue.Empty:
                break
        if self.console_box.winfo_exists():
            self.console_box.configure(state="normal")
            self.console_box.delete("1.0", "end")
            self.console_box.configure(state="disabled")

    def _flush_queue(self):
        if not self._log_queue.empty():
            batch: list[str] = []
            while not self._log_queue.empty():
                try:
                    batch.append(self._log_queue.get_nowait())
                except queue.Empty:
                    break

            if batch and self.console_box.winfo_exists():
                self.console_box.configure(state="normal")
                self.console_box.insert("end", "\n".join(batch) + "\n")

                total_lines = int(self.console_box.index("end-1c").split(".")[0])
                if total_lines > self._max_lines:
                    excess = total_lines - self._max_lines
                    self.console_box.delete("1.0", f"{excess + 1}.0")

                self.console_box.see("end")
                self.console_box.configure(state="disabled")

        if not self._progress_queue.empty():
            latest_val, latest_status = None, None
            while not self._progress_queue.empty():
                try:
                    latest_val, latest_status = self._progress_queue.get_nowait()
                except queue.Empty:
                    break

            if latest_val is not None and self.progress_bar.winfo_exists():
                self.progress_bar.set(latest_val)
                self.progress_pct_lbl.configure(text=f"{int(round(latest_val * 100))}%")
                if latest_status:
                    self.progress_status_lbl.configure(text=latest_status)

        if self.winfo_exists():
            self.after(100, self._flush_queue)