"""Locate external tools (yt-dlp, ffmpeg) and run them without a console window."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from src.config import app_dir

IS_WINDOWS = os.name == "nt"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0


def bin_dir() -> Path:
    return app_dir() / "bin"


def child_env() -> dict:
    """Environment for child processes: force UTF-8 so titles with emoji/kanji survive."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    # Make bundled bin/ visible to children (yt-dlp finds ffmpeg/deno there too).
    env["PATH"] = str(bin_dir()) + os.pathsep + env.get("PATH", "")
    return env


def run_hidden(cmd: list[str], timeout: float | None = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=child_env(),
        creationflags=NO_WINDOW,
        timeout=timeout,
    )


def popen_hidden(cmd: list[str], cwd: str | None = None) -> subprocess.Popen:
    return subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=child_env(),
        creationflags=NO_WINDOW,
    )


def kill_tree(proc: subprocess.Popen) -> None:
    """Kill a process and its children (yt-dlp spawns ffmpeg)."""
    if proc.poll() is not None:
        return
    if IS_WINDOWS:
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
            creationflags=NO_WINDOW,
        )
    else:
        proc.kill()


# --------------------------------------------------------------------------- ffmpeg

def find_ffmpeg() -> str | None:
    local = bin_dir() / ("ffmpeg.exe" if IS_WINDOWS else "ffmpeg")
    if local.exists():
        return str(local)
    return shutil.which("ffmpeg")


# --------------------------------------------------------------------------- yt-dlp

@dataclass
class Engine:
    kind: str            # python | binary | path
    command: list[str]   # prefix to run yt-dlp
    label: str

    def update_command(self) -> list[str]:
        if self.kind == "python":
            return self.command[:-2] + ["-m", "pip", "install", "-U", "--pre", "yt-dlp[default]"]
        return self.command + ["-U"]


def _python_launcher() -> list[str] | None:
    """A real Python interpreter (not our frozen .exe) that has yt_dlp installed."""
    candidates: list[list[str]] = []
    if not getattr(sys, "frozen", False):
        candidates.append([sys.executable])
    if IS_WINDOWS and shutil.which("py"):
        candidates.append(["py"])
    for name in ("python", "python3"):
        exe = shutil.which(name)
        if exe and "WindowsApps" not in exe:
            candidates.append([exe])
    for cand in candidates:
        try:
            res = run_hidden(cand + ["-c", "import yt_dlp"], timeout=30)
            if res.returncode == 0:
                return cand
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def find_engine(preference: str = "auto") -> Engine | None:
    local = bin_dir() / ("yt-dlp.exe" if IS_WINDOWS else "yt-dlp")

    def binary():
        return Engine("binary", [str(local)], f"bin\\{local.name}") if local.exists() else None

    def python():
        py = _python_launcher()
        return Engine("python", py + ["-m", "yt_dlp"], " ".join(py) + " -m yt_dlp") if py else None

    def on_path():
        exe = shutil.which("yt-dlp")
        return Engine("path", [exe], exe) if exe else None

    order = {
        "binary": [binary, python, on_path],
        "python": [python, binary, on_path],
        "path": [on_path, python, binary],
    }.get(preference, [binary, python, on_path])
    for finder in order:
        engine = finder()
        if engine:
            return engine
    return None


def engine_version(engine: Engine) -> str:
    try:
        res = run_hidden(engine.command + ["--version"], timeout=60)
        return res.stdout.strip().splitlines()[-1] if res.returncode == 0 and res.stdout.strip() else "?"
    except (OSError, subprocess.SubprocessError):
        return "?"


def ffmpeg_version(ffmpeg: str) -> str:
    try:
        res = run_hidden([ffmpeg, "-version"], timeout=30)
        first = res.stdout.splitlines()[0] if res.stdout else ""
        parts = first.split()
        return parts[2] if len(parts) > 2 else first
    except (OSError, subprocess.SubprocessError, IndexError):
        return "?"
