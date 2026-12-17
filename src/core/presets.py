"""Download presets — 1:1 mapping of the original CLI commands + resolution & audio options."""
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
        label="Audio Saja (MP3 / FLAC / WAV / M4A)",
        description="Ambil suara saja, konversi ke format & kualitas pilihan",
        args=[],
        is_audio=True,
    ),
}

DEFAULT_PRESET = "video_max"

VIDEO_RESOLUTIONS: dict[str, str] = {
    "Auto (Maksimal)": "auto",
    "Maks 2160p (4K)": "2160",
    "Maks 1440p (2K)": "1440",
    "Maks 1080p (FHD)": "1080",
    "Maks 720p (HD)": "720",
    "Maks 480p": "480",
    "Maks 360p": "360",
}

AUDIO_FORMATS: dict[str, str] = {
    "MP3 (Universal)": "mp3",
    "FLAC (Lossless)": "flac",
    "WAV (Uncompressed)": "wav",
    "M4A / AAC (Ringan)": "m4a",
    "OPUS (Asli YouTube)": "opus",
}

AUDIO_QUALITIES: dict[str, str] = {
    "Terbaik (V0 / ~320k)": "0",
    "320 kbps": "320K",
    "192 kbps": "192K",
    "128 kbps": "128K",
}

LOSSLESS_AUDIO = {"flac", "wav", "alac"}


def preset_args(preset_key: str, video_res: str = "auto",
                audio_format: str = "mp3", audio_quality: str = "0") -> list[str]:
    preset = PRESETS[preset_key]
    if preset.is_audio:
        fmt = audio_format if audio_format in AUDIO_FORMATS.values() else "mp3"
        args = ["-x", "--audio-format", fmt]
        if fmt not in LOSSLESS_AUDIO:
            qual = audio_quality if audio_quality in AUDIO_QUALITIES.values() else "0"
            args += ["--audio-quality", qual]
        return args

    args = list(preset.args)
    if video_res and video_res != "auto" and video_res.isdigit():
        args += ["-S", f"res:{video_res}"]
    return args
