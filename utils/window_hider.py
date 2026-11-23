"""Oculta las ventanas propias que abren algunos servidores dedicados en Windows."""

import ctypes
import os
import subprocess
import threading
import time
from ctypes import wintypes

_TH32CS_SNAPPROCESS = 0x00000002
_SW_HIDE = 0


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


def _process_tree_pids(root_pid: int) -> set[int]:
    """Devuelve el PID raíz y todos sus procesos descendientes."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == wintypes.HANDLE(-1).value:
        return {root_pid}

    children: dict[int, list[int]] = {}
    entry = _PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
    try:
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            children.setdefault(entry.th32ParentProcessID, []).append(entry.th32ProcessID)
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)

    pids = {root_pid}
    pending = [root_pid]
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in pids:
                pids.add(child)
                pending.append(child)
    return pids


def _hide_windows_of(pids: set[int]):
    user32 = ctypes.windll.user32
    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _lparam):
        owner = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value in pids and user32.IsWindowVisible(hwnd):
            user32.ShowWindow(hwnd, _SW_HIDE)
        return True

    user32.EnumWindows(enum_proc_type(callback), 0)


def hide_process_windows(proc: subprocess.Popen) -> None:
    """Mientras el proceso viva, oculta cualquier ventana visible de su árbol de procesos."""
    if os.name != "nt":
        return

    def worker():
        started = time.monotonic()
        while proc.poll() is None:
            try:
                _hide_windows_of(_process_tree_pids(proc.pid))
            except Exception:
                return
            # Revisa seguido al arrancar (cuando aparece la ventana) y luego más espaciado.
            time.sleep(0.4 if time.monotonic() - started < 120 else 2.0)

    threading.Thread(target=worker, daemon=True).start()
