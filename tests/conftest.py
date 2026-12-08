import tkinter as tk
import pytest


@pytest.fixture(scope="session")
def tk_root():
    """Gemeinsame Tk-Root-Instanz für alle UI-Tests (verhindert Tcl/Tk Re-Init-Fehler)."""
    root = tk.Tk()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except Exception:
        pass
