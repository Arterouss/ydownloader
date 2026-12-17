"""YFT Downloader — entry point."""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

# Allow `python src/main.py` as well as `python -m src.main` and the frozen .exe
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> None:
    if os.name == "nt":
        try:  # own taskbar icon/group instead of python.exe
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YFT.Downloader")
        except Exception:
            pass
    from src.ui.app_window import App

    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
