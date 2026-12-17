"""Download presets — 1:1 mapping of the original CLI commands."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Preset:
    key: str
    label: str
    description: str
    args: list[str] = field(default_factory=list)
    is_audio: bool = False


PRESETS: dict[str, Preset] = {
    # py -m yt_dlp -f "bv*+ba/b" --merge-output-format mp4 "LINK"
    "video_max": Preset(
        key="video_max",
        label="Video Max (Auto MP4 — s.d. 4K)",
        description="Kualitas gambar tertinggi + audio terbaik, digabung jadi .mp4",
        args=["-f", "bv*+ba/b", "--merge-output-format", "mp4"],
    ),
    # py -m yt_dlp -f "bv*[vcodec!*=av01]+ba[ext=m4a]/bv*+ba/b" --merge-output-format mp4 "LINK"
    "video_edit": Preset(
        key="video_edit",
        label="Video Editing Safe (Non-AV1 — CapCut / AE)",
        description="Kualitas tertinggi VP9/H.264 + audio AAC, ringan untuk editing",
        args=["-f", "bv*[vcodec!*=av01]+ba[ext=m4a]/bv*+ba/b", "--merge-output-format", "mp4"],
    ),
    # py -m yt_dlp -x --audio-format mp3 --audio-quality 0 "LINK"
    "audio_mp3": Preset(
        key="audio_mp3",
        label="Audio Saja (MP3 Kualitas Tertinggi)",
        description="Ambil suara saja, konversi ke MP3 VBR kualitas terbaik (-q 0)",
        args=["-x", "--audio-format", "mp3", "--audio-quality", "0"],
        is_audio=True,
    ),
}

DEFAULT_PRESET = "video_max"
