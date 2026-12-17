"""Load/save user settings (config.json in %APPDATA%\\YFT Downloader)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "YFT Downloader"
APP_VERSION = "1.0.0"


def app_dir() -> Path:
    """Folder where the app lives (next to the .exe when frozen, project root otherwise)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Path to bundled read-only resources (PyInstaller _MEIPASS aware)."""
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    return base / relative


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


CONFIG_FILE = config_dir() / "config.json"


def _default_output_dir() -> str:
    downloads = Path.home() / "Downloads" / APP_NAME
    return str(downloads)


DEFAULTS: dict = {
    "output_dir": _default_output_dir(),
    "preset": "video_max",
    "video_res": "auto",
    "audio_format": "mp3",
    "audio_quality": "0",
    "auto_clean": False,
    "allow_playlist": False,
    "cleaner_overwrite": False,
    "cleaner_suffix": "_clean",
    "cleaner_output_dir": "",
    "engine": "auto",          # auto | python | binary | path
    "cookies_browser": "none",  # none | chrome | edge | firefox | brave | opera
    "appearance": "dark",
}


class Config:
    def __init__(self) -> None:
        self.data: dict = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
                stored = json.load(fh)
            if isinstance(stored, dict):
                self.data.update({k: v for k, v in stored.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self) -> None:
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def get(self, key: str):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        self.data[key] = value
        self.save()
