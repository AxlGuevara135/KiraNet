import customtkinter as ctk


class UIAnimator:
    """Motor de animaciones suaves: deslizamiento desde la derecha y fade-in escalonado."""

    @staticmethod
    def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))

    @staticmethod
    def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
        return "#{:02x}{:02x}{:02x}".format(
            max(0, min(255, int(rgb[0]))),
            max(0, min(255, int(rgb[1]))),
            max(0, min(255, int(rgb[2]))),
        )

    @staticmethod
    def _parse_pad(pad_val) -> tuple[int, int]:
        """Normaliza padx de Tkinter (puede ser int o tupla (izq, der))."""
        if isinstance(pad_val, tuple):
            return int(pad_val[0]), int(pad_val[1])
        val = int(pad_val or 0)
        return val, val

    @classmethod
    def slide_from_right(
        cls,
        widget,
        offset_px: int = 55,
        steps: int = 16,
        delay_ms: int = 14,
        initial_delay: int = 0,
    ):
        """Desliza un widget desde la derecha hacia su posición real usando padx."""
        manager = widget.winfo_manager()
        if manager not in ("pack", "grid"):
            return

        info = widget.pack_info() if manager == "pack" else widget.grid_info()
        orig_left, orig_right = cls._parse_pad(info.get("padx", 0))

        start_left = orig_left + offset_px
        start_right = max(0, orig_right - offset_px)

        if manager == "pack":
            widget.pack_configure(padx=(start_left, start_right))
        else:
            widget.grid_configure(padx=(start_left, start_right))

        def step(current_step: int):
            if not widget.winfo_exists():
                return
            t = current_step / steps
            ease = 1 - pow(1 - t, 3)

            cur_left = int(start_left + (orig_left - start_left) * ease)
            cur_right = int(start_right + (orig_right - start_right) * ease)

            if manager == "pack":
                widget.pack_configure(padx=(cur_left, cur_right))
            else:
                widget.grid_configure(padx=(cur_left, cur_right))

            if current_step < steps:
                widget.after(delay_ms, lambda: step(current_step + 1))

        widget.after(initial_delay, lambda: step(1))

    @classmethod
    def fade_in_text(
        cls,
        widget,
        start_hex: str,
        end_hex: str,
        steps: int = 16,
        delay_ms: int = 14,
        initial_delay: int = 0,
    ):
        r1, g1, b1 = cls._hex_to_rgb(start_hex)
        r2, g2, b2 = cls._hex_to_rgb(end_hex)
        widget.configure(text_color=start_hex)

        def step(current_step: int):
            if not widget.winfo_exists():
                return
            t = current_step / steps
            ease = 1 - pow(1 - t, 3)
            color_now = cls._rgb_to_hex(
                (r1 + (r2 - r1) * ease, g1 + (g2 - g1) * ease, b1 + (b2 - b1) * ease)
            )
            widget.configure(text_color=color_now)
            if current_step < steps:
                widget.after(delay_ms, lambda: step(current_step + 1))

        widget.after(initial_delay, lambda: step(1))

    @classmethod
    def fade_in_widget(
        cls,
        widget,
        bg_hex: str,
        target_fg: str,
        target_text: str | None = None,
        steps: int = 16,
        delay_ms: int = 14,
        initial_delay: int = 0,
    ):
        r1, g1, b1 = cls._hex_to_rgb(bg_hex)
        r2, g2, b2 = cls._hex_to_rgb(target_fg)

        if target_text:
            tr1, tg1, tb1 = r1, g1, b1
            tr2, tg2, tb2 = cls._hex_to_rgb(target_text)
            widget.configure(fg_color=bg_hex, text_color=bg_hex)
        else:
            widget.configure(fg_color=bg_hex)

        def step(current_step: int):
            if not widget.winfo_exists():
                return
            t = current_step / steps
            ease = 1 - pow(1 - t, 3)

            fg_now = cls._rgb_to_hex(
                (r1 + (r2 - r1) * ease, g1 + (g2 - g1) * ease, b1 + (b2 - b1) * ease)
            )
            if target_text:
                txt_now = cls._rgb_to_hex(
                    (
                        tr1 + (tr2 - tr1) * ease,
                        tg1 + (tg2 - tg1) * ease,
                        tb1 + (tb2 - tb1) * ease,
                    )
                )
                widget.configure(fg_color=fg_now, text_color=txt_now)
            else:
                widget.configure(fg_color=fg_now)

            if current_step < steps:
                widget.after(delay_ms, lambda: step(current_step + 1))

        widget.after(initial_delay, lambda: step(1))

    @staticmethod
    def slide_in_card(
        card,
        target_relx: float = 0.5,
        offset_relx: float = 0.04,
        steps: int = 20,
        delay_ms: int = 14,
    ):
        """Desliza la tarjeta de bienvenida desde la derecha hacia el centro."""
        start_relx = target_relx + offset_relx

        def step(current_step: int):
            if not card.winfo_exists():
                return
            t = current_step / steps
            ease = 1 - pow(1 - t, 3)
            current_relx = start_relx + (target_relx - start_relx) * ease
            card.place_configure(relx=current_relx)

            if current_step < steps:
                card.after(delay_ms, lambda: step(current_step + 1))

        step(1)

    @classmethod
    def reveal_container(
        cls, root_widget, bg_hex: str = "#242424", stagger_ms: int = 20, slide_px: int = 45
    ):
        """Anima en cascada todos los widgets internos deslizándolos desde la derecha."""
        items = []

        def collect(widget, current_bg: str):
            for child in widget.winfo_children():
                if not child.winfo_ismapped():
                    continue

                if isinstance(child, ctk.CTkFrame):
                    fg = child.cget("fg_color")
                    if isinstance(fg, str) and fg.startswith("#"):
                        items.append(("frame", child, current_bg, fg))
                        collect(child, fg)
                    else:
                        items.append(("slide_only", child))
                        collect(child, current_bg)

                elif isinstance(child, ctk.CTkLabel):
                    txt = child.cget("text_color")
                    if isinstance(txt, str) and txt.startswith("#"):
                        items.append(("text", child, current_bg, txt))
                    else:
                        items.append(("slide_only", child))

                elif isinstance(child, ctk.CTkButton):
                    fg = child.cget("fg_color")
                    txt = child.cget("text_color")
                    if isinstance(fg, str) and fg.startswith("#"):
                        t_color = txt if (isinstance(txt, str) and txt.startswith("#")) else "#FFFFFF"
                        items.append(("button", child, current_bg, fg, t_color))
                    else:
                        items.append(("slide_only", child))

                elif isinstance(
                    child,
                    (ctk.CTkEntry, ctk.CTkOptionMenu, ctk.CTkTextbox, ctk.CTkSlider, ctk.CTkSwitch),
                ):
                    fg = child.cget("fg_color")
                    txt = child.cget("text_color") if hasattr(child, "cget") else None
                    if isinstance(fg, str) and fg.startswith("#"):
                        t_color = txt if (isinstance(txt, str) and txt.startswith("#")) else "#DCE4EE"
                        items.append(("button", child, current_bg, fg, t_color))
                    else:
                        items.append(("slide_only", child))

        collect(root_widget, bg_hex)

        for idx, item in enumerate(items):
            delay = idx * stagger_ms
            kind = item[0]
            w = item[1]

            cls.slide_from_right(
                w, offset_px=slide_px, steps=16, delay_ms=14, initial_delay=delay
            )

            if kind == "frame":
                _, _, bg, fg = item
                cls.fade_in_widget(w, bg, fg, steps=14, delay_ms=14, initial_delay=delay)
            elif kind == "text":
                _, _, bg, txt = item
                cls.fade_in_text(w, bg, txt, steps=14, delay_ms=14, initial_delay=delay)
            elif kind == "button":
                _, _, bg, fg, txt = item
                cls.fade_in_widget(w, bg, fg, txt, steps=14, delay_ms=14, initial_delay=delay)