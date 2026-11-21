import ctypes
import os
import sys
from pathlib import Path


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
        # Usar pythonw.exe si está disponible para evitar que se abra una ventana de consola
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
    from ui.app_window import GameServerApp

    app = GameServerApp()
    app.mainloop()