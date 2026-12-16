"""Native-only credential entry. Browser controls can request this dialog, not its value."""

import ctypes
import json
import os
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from app import __version__
from app.desktop.storage import atomic_write, read_json


def hide_owned_console():
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetConsoleWindow.restype = ctypes.c_void_p
        processes = (ctypes.c_uint32 * 2)()
        # Never hide a PowerShell/cmd window owned by the operator.
        if kernel.GetConsoleProcessList(processes, 2) == 1:
            window = kernel.GetConsoleWindow()
            if window:
                user = ctypes.WinDLL("user32")
                user.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
                user.ShowWindow(window, 0)


def startup_error():
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "AppMonitor AI", "Startup failed. Check the user-data logs/desktop.log file.", parent=root
    )
    root.destroy()


def credential_dialog(root, runtime):
    if getattr(root, "credential_window", None) and root.credential_window.winfo_exists():
        root.credential_window.lift()
        return
    dialog = tk.Toplevel(root)
    root.credential_window = dialog
    dialog.title("AppMonitor AI — secure Gemini configuration")
    dialog.transient(root)
    dialog.resizable(False, False)
    frame = ttk.Frame(dialog, padding=20)
    frame.grid()
    ttk.Label(frame, text="The key stays in this native process, never in the browser.").grid(
        row=0, column=0, columnspan=2, sticky="w"
    )
    ttk.Label(frame, text="Gemini API key (leave blank to keep the saved key)").grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(14, 4)
    )
    key_entry = ttk.Entry(frame, show="•", width=55)
    key_entry.grid(row=2, column=0, columnspan=2, sticky="ew")
    ttk.Label(frame, text="Model").grid(row=3, column=0, sticky="w", pady=(12, 4))
    model_entry = ttk.Entry(frame, width=55)
    model_entry.insert(0, runtime.app.state.investigations.config.model)
    model_entry.grid(row=4, column=0, columnspan=2, sticky="ew")
    notice = ttk.Label(frame, text="Windows encrypts the key for this signed-in user.")
    notice.grid(row=5, column=0, columnspan=2, sticky="w", pady=12)

    def save(clear=False):
        try:
            model = model_entry.get().strip()
            if not model or len(model) > 120:
                raise ValueError("Invalid model")
            if clear or key_entry.get().strip():
                runtime.vault.save("" if clear else key_entry.get())
            values = read_json(runtime.paths.root / "settings.json")
            # Never write credential-like unknown fields back into ordinary settings.
            from app.agents.config import AgentConfig

            allowed = set(AgentConfig.model_fields) - {"api_key", "configuration_error"}
            values = {k: v for k, v in values.items() if k in allowed}
            values["model"] = model
            atomic_write(runtime.paths.root / "settings.json", json.dumps(values).encode("utf-8"))
            applied = runtime.apply_credentials()
            notice.configure(
                text=(
                    "Saved and applied. A real investigation is needed to verify access."
                    if applied
                    else "Saved. Restart AppMonitor after active investigations or audits finish."
                )
            )
        except Exception:
            # Never display the exception: an SDK/OS error may include private data.
            notice.configure(text="Could not save/apply configuration. Check the model and retry.")
        finally:
            key_entry.delete(0, tk.END)

    ttk.Button(frame, text="Save", command=save).grid(row=6, column=0, sticky="w")
    ttk.Button(frame, text="Remove saved key", command=lambda: save(True)).grid(
        row=6, column=1, sticky="e"
    )
    key_entry.focus_set()


def run_window(runtime):
    hide_owned_console()
    root = tk.Tk()
    root.title(f"AppMonitor AI v{__version__}")
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=22)
    frame.grid()
    ttk.Label(frame, text="AppMonitor AI", font=("Segoe UI", 18, "bold")).grid(sticky="w")
    status = ttk.Label(frame, text=f"Running locally at {runtime.origin}")
    status.grid(sticky="w", pady=(8, 16))
    ttk.Button(
        frame, text="Open dashboard", command=lambda: webbrowser.open(runtime.browser_url)
    ).grid(sticky="ew", pady=4)
    ttk.Button(
        frame, text="Configure Gemini securely", command=lambda: credential_dialog(root, runtime)
    ).grid(sticky="ew", pady=4)
    ttk.Label(frame, text="Closing the browser does not stop recording.").grid(sticky="w", pady=10)
    ttk.Button(frame, text="Exit AppMonitor", command=runtime.stop_requested.set).grid(sticky="ew")
    root.protocol("WM_DELETE_WINDOW", runtime.stop_requested.set)

    def poll():
        if runtime.stop_requested.is_set():
            runtime.stop()
            status.configure(text="Finishing background work and closing safely…")
            if not runtime.thread.is_alive():
                root.destroy()
                return
        elif runtime.configure_requested.is_set():
            runtime.configure_requested.clear()
            credential_dialog(root, runtime)
        root.after(200, poll)

    root.after(200, poll)
    root.mainloop()
