"""Shared UI helpers: colors, fonts, formatting, opening folders."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ACCENT = ("#E0245E", "#FF3B6B")
ACCENT_HOVER = ("#B81D4C", "#E0245E")
OK = ("#1E9E5A", "#3DDC84")
WARN = ("#C77700", "#FFB020")
ERR = ("#C62828", "#FF5C5C")
MUTED = ("#6B6B76", "#9A9AA8")
CARD = ("#F2F2F5", "#24242B")
SIDEBAR = ("#E6E6EC", "#18181D")


def human_size(num: float | None) -> str:
    if num is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if abs(num) < 1024:
            return f"{num:.1f} {unit}" if unit != "B" else f"{num:.0f} B"
        num /= 1024
    return f"{num:.1f} TB"


def human_eta(sec: float | None) -> str:
    if sec is None:
        return "--:--"
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def open_folder(path: str | os.PathLike, select_file: bool = False) -> None:
    path = Path(path)
    try:
        if select_file and path.is_file():
            subprocess.Popen(["explorer", "/select,", str(path)])
        else:
            folder = path if path.is_dir() else path.parent
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(str(folder))  # type: ignore[attr-defined]
    except OSError:
        pass
