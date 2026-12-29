import logging
import os
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
from tkinter import messagebox, ttk

from core.constants import GITHUB_REPO
from core.logic import get_latest_exe_asset
from core.utils import center_window

logger = logging.getLogger("vibespool.updater")


def start_auto_update(app, latest_version):
    """Lädt das neueste Windows-Release herunter und startet das isolierte Update-Skript."""
    if not getattr(sys, "frozen", False):
        messagebox.showinfo(
            "Info",
            "Automatisches Update ist nur in der kompilierten EXE-Version von VibeSpool verfügbar.\n\n"
            "Wenn du die App aus dem Quellcode ausführst, nutze bitte 'git pull', um die neuesten Änderungen zu erhalten.",
            parent=app.root,
        )
        return

    exe_dir_detect = os.path.dirname(sys.executable)
    is_installed = (
        os.path.exists(os.path.join(exe_dir_detect, "unins000.exe"))
        or os.path.isdir(os.path.join(exe_dir_detect, "_internal"))
    )
    asset_name, asset_url = get_latest_exe_asset(GITHUB_REPO, prefer_installer=is_installed)
    if not asset_url:
        messagebox.showwarning(
            "Auto-Update",
            "Auf GitHub wurde kein vorkompiliertes EXE-Release (.exe) gefunden.\n\n"
            "Bitte lade das Update manuell herunter.",
            parent=app.root,
        )
        return

    dl_win = tk.Toplevel(app.root)
    dl_win.title("VibeSpool Auto-Updater")
    dl_win.geometry("400x150")
    dl_win.configure(bg=app.root.cget("bg"))
    dl_win.attributes("-topmost", True)
    center_window(dl_win, app.root)
    dl_win.grab_set()

    lbl_status = ttk.Label(dl_win, text="Verbinde mit GitHub...", font=("Segoe UI", 10))
    lbl_status.pack(pady=(15, 5))

    progress = ttk.Progressbar(dl_win, orient="horizontal", length=300, mode="determinate")
    progress.pack(pady=10)

    def update_progress(percent):
        progress["value"] = percent
        lbl_status.config(text=f"Lade Version {latest_version} herunter... ({percent}%)")

    def run_download():
        try:
            exe_dir = os.path.dirname(sys.executable)
            temp_exe = os.path.join(exe_dir, "VibeSpool_new.exe")

            req = urllib.request.Request(asset_url, headers={"User-Agent": "VibeSpool-App"})
            with urllib.request.urlopen(req) as response:
                total_size = int(response.info().get("Content-Length", 0))
                bytes_read = 0
                with open(temp_exe, "wb") as f:
                    while True:
                        chunk = response.read(16384)
                        if not chunk:
                            break
                        f.write(chunk)
                        bytes_read += len(chunk)
                        if total_size > 0:
                            percent = int((bytes_read / total_size) * 100)
                            app.root.after(0, lambda p=percent: update_progress(p))

            app.root.after(0, lambda: finalize_update(temp_exe))
        except Exception as e:
            logger.exception("Auto-Update Download fehlgeschlagen")
            app.root.after(0, lambda err=e: download_failed(err))

    def download_failed(err):
        dl_win.destroy()
        messagebox.showerror("Fehler", f"Fehler beim Herunterladen des Updates:\n{err}", parent=app.root)

    def finalize_update(temp_exe):
        dl_win.destroy()
        messagebox.showinfo(
            "Update bereit",
            "Das Update wurde erfolgreich heruntergeladen.\n\n"
            "VibeSpool wird nun beendet und die neue Version wird gestartet.",
            parent=app.root,
        )

        try:
            exe_dir = os.path.dirname(sys.executable)
            running_exe_name = os.path.basename(sys.executable)
            batch_path = os.path.join(exe_dir, "update.bat")

            asset_lower = (asset_name or "").lower()
            is_installer = "setup" in asset_lower or "installer" in asset_lower

            if is_installer:
                batch_content = f"""@echo off
setlocal enabledelayedexpansion
set "_MEIPASS2="
set "_MEIPASS="
set "PYI_CHILD_SUBPROCESS="
set "TCL_LIBRARY="
set "TK_LIBRARY="
set "PYTHONPATH="
set "PYTHONHOME="
cd /d "{exe_dir}"
set /a tries=0
:wait_exit
timeout /t 1 /nobreak >nul
tasklist /FI "IMAGENAME eq {running_exe_name}" 2>nul | find /I "{running_exe_name}" >nul
if not errorlevel 1 (
    set /a tries+=1
    if !tries! LSS 5 goto wait_exit
    taskkill /f /im "{running_exe_name}" >nul 2>&1
    timeout /t 1 /nobreak >nul
)
:del_loop
if exist "{running_exe_name}" (
    del "{running_exe_name}" >nul 2>&1
    if exist "{running_exe_name}" (
        timeout /t 1 /nobreak >nul
        goto del_loop
    )
)
start /wait "" /D "{exe_dir}" "VibeSpool_new.exe" /SILENT /DIR="{exe_dir}" /SP- /NOICONS
del "VibeSpool_new.exe" >nul 2>&1
explorer.exe "{exe_dir}\\{running_exe_name}"
del "%~f0"
"""
            else:
                batch_content = f"""@echo off
setlocal enabledelayedexpansion
set "_MEIPASS2="
set "_MEIPASS="
set "PYI_CHILD_SUBPROCESS="
set "TCL_LIBRARY="
set "TK_LIBRARY="
set "PYTHONPATH="
set "PYTHONHOME="
cd /d "{exe_dir}"
set /a tries=0
:wait_exit
timeout /t 1 /nobreak >nul
tasklist /FI "IMAGENAME eq {running_exe_name}" 2>nul | find /I "{running_exe_name}" >nul
if not errorlevel 1 (
    set /a tries+=1
    if !tries! LSS 5 goto wait_exit
    taskkill /f /im "{running_exe_name}" >nul 2>&1
    timeout /t 1 /nobreak >nul
)
:del_loop
if exist "{running_exe_name}" (
    del "{running_exe_name}" >nul 2>&1
    if exist "{running_exe_name}" (
        timeout /t 1 /nobreak >nul
        goto del_loop
    )
)
ren "VibeSpool_new.exe" "{running_exe_name}"
explorer.exe "{exe_dir}\\{running_exe_name}"
del "%~f0"
"""
            with open(batch_path, "w", encoding="utf-8") as bf:
                bf.write(batch_content)

            clean_env = os.environ.copy()
            mei_dir = getattr(sys, "_MEIPASS", None)
            for k in list(clean_env.keys()):
                k_upper = k.upper()
                if k_upper.startswith("_MEI") or k_upper.startswith("PYI") or k_upper in (
                    "TCL_LIBRARY",
                    "TK_LIBRARY",
                    "PYTHONPATH",
                    "PYTHONHOME",
                ):
                    clean_env.pop(k, None)
            if "PATH" in clean_env:
                path_parts = clean_env["PATH"].split(os.pathsep)
                filtered_parts = [
                    p
                    for p in path_parts
                    if "_MEI" not in p and (not mei_dir or os.path.normcase(p) != os.path.normcase(mei_dir))
                ]
                clean_env["PATH"] = os.pathsep.join(filtered_parts)

            if sys.platform == "win32":
                try:
                    import ctypes

                    ctypes.windll.kernel32.SetDllDirectoryW(None)
                except Exception:
                    pass

            subprocess.Popen(
                [batch_path],
                cwd=exe_dir,
                env=clean_env,
                shell=True,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            app.root.quit()
            sys.exit(0)
        except Exception as e:
            logger.exception("Updater-Skript konnte nicht gestartet werden")
            messagebox.showerror("Fehler", f"Konnte Updater-Skript nicht starten:\n{e}", parent=app.root)

    threading.Thread(target=run_download, daemon=True).start()
