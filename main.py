import ctypes
import os
import sys
import traceback
from pathlib import Path
from tkinter import Tk, messagebox


def _write_crash_log(err_text: str):
    log_path = Path(__file__).resolve().parent / "boot_error.log"
    try:
        log_path.write_text(err_text, encoding="utf-8")
    except Exception:
        pass
    try:
        root = Tk()
        root.withdraw()
        messagebox.showerror("Error al iniciar KiraNet", err_text[-1200:])
        root.destroy()
    except Exception:
        pass


def ensure_admin():
    """Verifica si KiraNet corre como Administrador en Windows; si no, relanza con UAC sin consola."""
    if os.name != "nt":
        return
    try:
        is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        is_admin = False

    if not is_admin:
        exe_path = Path(sys.executable)
        if not getattr(sys, "frozen", False) and exe_path.name.lower() == "python.exe":
            pythonw = exe_path.with_name("pythonw.exe")
            if pythonw.exists():
                exe_path = pythonw

        script = os.path.abspath(sys.argv[0])
        params = " ".join(f'"{arg}"' for arg in [script, *sys.argv[1:]])
        if getattr(sys, "frozen", False):
            params = " ".join(f'"{arg}"' for arg in sys.argv[1:])

        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", str(exe_path), params, None, 1
        )
        if int(ret) > 32:
            sys.exit(0)


if __name__ == "__main__":
    ensure_admin()
    try:
        from ui.app_window import GameServerApp

        app = GameServerApp()
        app.mainloop()
    except Exception:
        _write_crash_log(traceback.format_exc())