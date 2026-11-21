import customtkinter as ctk


class UIAnimator:
    """Animaciones ligeras que no bloquean el hilo principal de Tkinter."""

    @staticmethod
    def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))

    @staticmethod
    def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
        return "#{:02x}{:02x}{:02x}".format(*rgb)

    @classmethod
    def _interpolate_color(cls, start_hex: str, end_hex: str, progress: float) -> str:
        r1, g1, b1 = cls._hex_to_rgb(start_hex)
        r2, g2, b2 = cls._hex_to_rgb(end_hex)
        r = int(r1 + (r2 - r1) * progress)
        g = int(g1 + (g2 - g1) * progress)
        b = int(b1 + (b2 - b1) * progress)
        return cls._rgb_to_hex((r, g, b))

    @classmethod
    def fade_in_text(
        cls,
        widget,
        bg_hex: str,
        target_text_hex: str,
        steps: int = 6,
        interval_ms: int = 16,
        initial_delay: int = 0,
    ):
        """Transición rápida de color de texto sin alterar geometría."""
        def step(current: int):
            if not widget.winfo_exists():
                return
            progress = current / steps
            color = cls._interpolate_color(bg_hex, target_text_hex, progress)
            widget.configure(text_color=color)
            if current < steps:
                widget.after(interval_ms, lambda: step(current + 1))

        widget.after(initial_delay, lambda: step(1))

    @classmethod
    def fade_in_widget(
        cls,
        widget,
        bg_hex: str,
        target_fg_hex: str,
        target_text_hex: str | None = None,
        steps: int = 6,
        interval_ms: int = 16,
        initial_delay: int = 0,
    ):
        """Transición rápida de color de fondo (6 pasos = ~96ms) sin recalcular layout."""
        def step(current: int):
            if not widget.winfo_exists():
                return
            progress = current / steps
            fg = cls._interpolate_color(bg_hex, target_fg_hex, progress)
            if target_text_hex:
                tc = cls._interpolate_color(bg_hex, target_text_hex, progress)
                widget.configure(fg_color=fg, text_color=tc)
            else:
                widget.configure(fg_color=fg)
            if current < steps:
                widget.after(interval_ms, lambda: step(current + 1))

        widget.after(initial_delay, lambda: step(1))

    @staticmethod
    def slide_in_card(
        widget,
        target_relx: float = 0.5,
        offset_relx: float = 0.015,
        steps: int = 6,
        interval_ms: int = 14,
    ):
        """Desliza únicamente el contenedor principal usando place (no dispara recálculos en hijos)."""
        def step(current: int):
            if not widget.winfo_exists():
                return
            progress = 1 - (1 - (current / steps)) ** 2  # ease-out cuadrático
            cur_x = target_relx + offset_relx * (1 - progress)
            widget.place_configure(relx=cur_x)
            if current < steps:
                widget.after(interval_ms, lambda: step(current + 1))

        step(1)

    @staticmethod
    def slide_from_right(widget, offset_px: int = 0, initial_delay: int = 0):
        """Mantenido por compatibilidad; evita modificar padx en bucle para no trabar el layout."""
        return

    @staticmethod
    def reveal_container(container, bg_hex: str = "#242424", stagger_ms: int = 0, slide_px: int = 0):
        """Evita animar 60+ hijos uno por uno; fuerza un único update limpio."""
        if container.winfo_exists():
            container.update_idletasks()