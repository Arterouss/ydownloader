"""Strip metadata (CapCut label etc.) without re-encoding.

Equivalent to:  ffmpeg -i "IN.mp4" -map_metadata -1 -c copy "OUT.mp4"
"""
from __future__ import annotations

import os
from pathlib import Path

from src.core.tools import find_ffmpeg, run_hidden


class CleanError(Exception):
    pass


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    i = 2
    while True:
        cand = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not cand.exists():
            return cand
        i += 1


def clean_metadata(src: str | os.PathLike, overwrite: bool = False, suffix: str = "_clean",
                   output_dir: str | os.PathLike | None = None,
                   ffmpeg: str | None = None) -> Path:
    """Remove all global/stream metadata. Returns path of the cleaned file."""
    src = Path(src)
    if not src.is_file():
        raise CleanError(f"File tidak ditemukan: {src}")
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        raise CleanError("ffmpeg tidak ditemukan. Taruh ffmpeg.exe di folder bin/ atau PATH.")

    if overwrite:
        target = src.with_name(f"{src.stem}.yfttmp{src.suffix}")
    elif output_dir and str(output_dir).strip():
        out_dir = Path(str(output_dir).strip())
        out_dir.mkdir(parents=True, exist_ok=True)
        target = unique_path(out_dir / f"{src.stem}{suffix or '_clean'}{src.suffix}")
    else:
        target = unique_path(src.with_name(f"{src.stem}{suffix or '_clean'}{src.suffix}"))

    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-i", str(src), "-map_metadata", "-1", "-c", "copy", str(target)]
    res = run_hidden(cmd, timeout=None)
    if res.returncode != 0 or not target.exists():
        if target.exists():
            target.unlink(missing_ok=True)
        raw = (res.stderr or res.stdout or "").strip()
        if target.parent.is_dir() and any(k in raw for k in ("No such file or directory", "Permission denied", "Access is denied")):
            raise CleanError(
                f"Folder diblokir Windows Security (Controlled Folder Access) / tanpa izin tulis: {target.parent}. "
                "Pilih folder lain (mis. Downloads) di 'Simpan hasil ke'."
            )
        msg = raw.splitlines()
        raise CleanError(msg[-1] if msg else f"ffmpeg gagal (kode {res.returncode})")

    if overwrite:
        os.replace(target, src)
        return src
    return target
