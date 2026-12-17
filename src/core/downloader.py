"""yt-dlp wrapper: runs yt-dlp as a hidden subprocess and parses machine-readable progress.

Running yt-dlp as a separate process (instead of importing it) means it can be updated
at any time (pip / yt-dlp -U) without rebuilding the .exe.
"""
from __future__ import annotations

import itertools
import queue
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from src.core.cleaner import CleanError, clean_metadata
from src.core.presets import PRESETS, preset_args
from src.core.tools import Engine, find_ffmpeg, kill_tree, popen_hidden

TAG_PROG = "[YFT-PROG]"
TAG_TITLE = "[YFT-TITLE]"
TAG_FILE = "[YFT-FILE]"
TAG_PP = "[YFT-PP]"

OUTPUT_TEMPLATE = "%(title).150B [%(id)s].%(ext)s"

PP_LABELS = {
    "Merger": "Menggabungkan video + audio…",
    "FFmpegMerger": "Menggabungkan video + audio…",
    "ExtractAudio": "Mengonversi audio…",
    "FFmpegExtractAudio": "Mengonversi audio…",
    "VideoConvertor": "Mengonversi video…",
    "VideoRemuxer": "Remux video…",
    "FixupM3u8": "Memperbaiki container…",
    "MoveFiles": "Memindahkan file…",
}

_ids = itertools.count(1)


def _num(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class DownloadJob:
    url: str
    preset_key: str
    output_dir: str
    video_res: str = "auto"
    audio_format: str = "mp3"
    audio_quality: str = "0"
    auto_clean: bool = False
    allow_playlist: bool = False
    cookies_browser: str = "none"
    id: int = field(default_factory=lambda: next(_ids))
    title: str = ""
    files: list[str] = field(default_factory=list)
    status: str = "queued"  # queued | running | done | error | cancelled
    error: str = ""
    _proc: object = field(default=None, repr=False)
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)

    def cancel(self) -> None:
        self._cancel.set()
        if self._proc is not None:
            kill_tree(self._proc)

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()


def build_command(engine: Engine, job: DownloadJob, ffmpeg: str | None) -> list[str]:
    cmd = list(engine.command) + preset_args(
        job.preset_key,
        video_res=job.video_res,
        audio_format=job.audio_format,
        audio_quality=job.audio_quality,
    )
    cmd += [
        "--newline", "--progress", "--no-simulate", "--color", "never",
        "-P", job.output_dir,
        "-o", OUTPUT_TEMPLATE,
        "-O", f"before_dl:{TAG_TITLE}%(title)s",
        "-O", f"after_move:{TAG_FILE}%(filepath)s",
        "--progress-template",
        f"download:{TAG_PROG}%(progress.downloaded_bytes)s|%(progress.total_bytes)s|"
        f"%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s|%(info.vcodec)s",
        "--progress-template",
        f"postprocess:{TAG_PP}%(progress.postprocessor)s|%(progress.status)s",
    ]
    if not job.allow_playlist:
        cmd.append("--no-playlist")
    if ffmpeg:
        cmd += ["--ffmpeg-location", ffmpeg]
    if job.cookies_browser and job.cookies_browser != "none":
        cmd += ["--cookies-from-browser", job.cookies_browser]
    cmd += ["--", job.url]
    return cmd


Event = dict
Listener = Callable[[DownloadJob, Event], None]


def run_job(engine: Engine, job: DownloadJob, emit: Listener) -> None:
    """Blocking: run one download job, reporting events through `emit`."""
    ffmpeg = find_ffmpeg()
    Path(job.output_dir).mkdir(parents=True, exist_ok=True)
    cmd = build_command(engine, job, ffmpeg)
    job.status = "running"
    emit(job, {"type": "cmd", "text": "$ " + subprocess.list2cmdline(cmd)})
    emit(job, {"type": "status", "text": "Mengambil info video…"})

    errors: list[str] = []
    tail: list[str] = []
    try:
        proc = popen_hidden(cmd, cwd=job.output_dir)
    except OSError as exc:
        job.status, job.error = "error", f"Gagal menjalankan yt-dlp: {exc}"
        emit(job, {"type": "error", "text": job.error})
        return
    job._proc = proc
    if job.cancelled:
        kill_tree(proc)

    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.rstrip("\r\n")
        if not line:
            continue
        if line.startswith(TAG_PROG):
            parts = line[len(TAG_PROG):].split("|")
            parts += ["NA"] * (6 - len(parts))
            done, total, est, speed, eta, vcodec = parts[:6]
            total_v = _num(total) or _num(est)
            done_v = _num(done)
            emit(job, {
                "type": "progress",
                "fraction": (done_v / total_v) if (done_v is not None and total_v) else None,
                "downloaded": done_v,
                "total": total_v,
                "speed": _num(speed),
                "eta": _num(eta),
                "stream": "Audio" if vcodec == "none" else ("Video" if vcodec not in ("NA", "") else ""),
            })
        elif line.startswith(TAG_TITLE):
            job.title = line[len(TAG_TITLE):].strip()
            emit(job, {"type": "title", "text": job.title})
        elif line.startswith(TAG_FILE):
            path = line[len(TAG_FILE):].strip()
            if path and path not in job.files:
                job.files.append(path)
            emit(job, {"type": "file", "text": path})
        elif line.startswith(TAG_PP):
            name, _, status = line[len(TAG_PP):].partition("|")
            if status.strip() == "started":
                emit(job, {"type": "status", "text": PP_LABELS.get(name.strip(), f"Memproses ({name.strip()})…")})
        else:
            tail.append(line)
            del tail[:-30]
            if line.startswith("ERROR:"):
                errors.append(line[6:].strip())
            emit(job, {"type": "log", "text": line})

    proc.wait()
    job._proc = None

    if job.cancelled:
        job.status = "cancelled"
        emit(job, {"type": "cancelled", "text": "Dibatalkan"})
        return

    if proc.returncode != 0 and not job.files:
        job.status = "error"
        job.error = errors[-1] if errors else (tail[-1] if tail else f"yt-dlp keluar dengan kode {proc.returncode}")
        emit(job, {"type": "error", "text": job.error})
        return

    if job.auto_clean and not PRESETS[job.preset_key].is_audio:
        for path in job.files:
            emit(job, {"type": "status", "text": "Menghapus metadata…"})
            try:
                clean_metadata(path, overwrite=True, ffmpeg=ffmpeg)
            except CleanError as exc:
                emit(job, {"type": "log", "text": f"Gagal hapus metadata: {exc}"})

    job.status = "done"
    note = f" ({len(errors)} item gagal)" if errors else ""
    emit(job, {"type": "done", "text": f"Selesai{note}"})


class DownloadQueue:
    """Sequential background worker for download jobs."""

    def __init__(self, engine_provider: Callable[[], Engine | None], emit: Listener) -> None:
        self._engine_provider = engine_provider
        self._emit = emit
        self._queue: queue.Queue[DownloadJob] = queue.Queue()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="yft-downloader")
        self._thread.start()

    def add(self, job: DownloadJob) -> None:
        self._queue.put(job)

    def _loop(self) -> None:
        while True:
            job = self._queue.get()
            try:
                if job.cancelled:
                    job.status = "cancelled"
                    self._emit(job, {"type": "cancelled", "text": "Dibatalkan"})
                    continue
                engine = self._engine_provider()
                if engine is None:
                    job.status = "error"
                    job.error = "yt-dlp tidak ditemukan. Install: py -m pip install yt-dlp, atau taruh yt-dlp.exe di folder bin/."
                    self._emit(job, {"type": "error", "text": job.error})
                    continue
                run_job(engine, job, self._emit)
            except Exception as exc:  # never let the worker die
                job.status = "error"
                job.error = f"Error tak terduga: {exc}"
                self._emit(job, {"type": "error", "text": job.error})
            finally:
                self._queue.task_done()
