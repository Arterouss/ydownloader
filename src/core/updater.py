"""Update yt-dlp in place (pip for the Python engine, -U for the standalone binary)."""
from __future__ import annotations

import subprocess

from src.core.tools import Engine, engine_version, run_hidden


def update_engine(engine: Engine) -> tuple[bool, str, str]:
    """Returns (success, new_version, log_tail)."""
    before = engine_version(engine)
    try:
        res = run_hidden(engine.update_command(), timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, before, str(exc)
    after = engine_version(engine)
    lines = [ln for ln in (res.stdout + "\n" + res.stderr).splitlines()
             if ln.strip() and "[notice]" not in ln]
    tail = "\n".join(lines[-6:])
    if res.returncode != 0:
        return False, after, tail
    if after != before:
        return True, after, f"Diperbarui {before} → {after}"
    return True, after, f"Sudah versi terbaru ({after})"
