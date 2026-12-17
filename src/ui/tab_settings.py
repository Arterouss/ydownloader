"""Settings tab: engine selection, yt-dlp update, ffmpeg status, cookies, appearance."""
from __future__ import annotations

import threading

import customtkinter as ctk

from src.config import APP_NAME, APP_VERSION, CONFIG_FILE, config_dir
from src.core.tools import bin_dir, engine_version, ffmpeg_version, find_engine, find_ffmpeg
from src.core.updater import update_engine
from src.ui.common import ACCENT, ACCENT_HOVER, CARD, ERR, MUTED, OK, WARN, open_folder

ENGINES = {
    "Otomatis": "auto",
    "Python (py -m yt_dlp)": "python",
    "bin\\yt-dlp.exe (portable)": "binary",
    "yt-dlp di PATH": "path",
}
BROWSERS = {"Tidak pakai": "none", "Firefox": "firefox", "Chrome": "chrome", "Edge": "edge",
            "Brave": "brave", "Opera": "opera"}
APPEARANCE = {"Gelap": "dark", "Terang": "light", "Ikuti Windows": "system"}


def _key_for(mapping: dict, value: str) -> str:
    return next((k for k, v in mapping.items() if v == value), next(iter(mapping)))


class SettingsTab(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        cfg = app.config_store
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text="Pengaturan", anchor="w", font=ctk.CTkFont(size=22, weight="bold")).grid(
            row=0, column=0, sticky="ew", pady=(0, 10))

        # ------------------------------------------------------------- yt-dlp
        card = self._card(1, "Mesin Download (yt-dlp)")
        ctk.CTkLabel(card, text="Sumber yt-dlp").grid(row=1, column=0, sticky="w", padx=12, pady=4)
        self.engine_var = ctk.StringVar(value=_key_for(ENGINES, cfg.get("engine")))
        ctk.CTkOptionMenu(card, values=list(ENGINES), variable=self.engine_var, width=230,
                          fg_color=ACCENT, button_color=ACCENT_HOVER,
                          command=self._engine_changed).grid(row=1, column=1, sticky="w", pady=4)
        self.engine_label = ctk.CTkLabel(card, text="Mendeteksi…", text_color=MUTED, anchor="w", justify="left")
        self.engine_label.grid(row=2, column=0, columnspan=3, sticky="ew", padx=12, pady=(2, 4))
        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=3, column=0, columnspan=3, sticky="w", padx=12, pady=(4, 12))
        self.update_btn = ctk.CTkButton(btns, text="Cek & Update yt-dlp", fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                        command=self.update_ytdlp)
        self.update_btn.grid(row=0, column=0)
        self.update_label = ctk.CTkLabel(btns, text="Update kalau download YouTube/TikTok tiba-tiba error.",
                                         text_color=MUTED, justify="left")
        self.update_label.grid(row=0, column=1, padx=12)

        # ------------------------------------------------------------- ffmpeg
        card = self._card(2, "ffmpeg (gabung video/audio, MP3, hapus metadata)")
        self.ffmpeg_label = ctk.CTkLabel(card, text="Mendeteksi…", text_color=MUTED, anchor="w")
        self.ffmpeg_label.grid(row=1, column=0, columnspan=3, sticky="ew", padx=12, pady=(2, 4))
        ctk.CTkButton(card, text="Buka folder bin", width=130, fg_color="transparent", border_width=1,
                      text_color=("gray20", "gray85"), command=lambda: open_folder(bin_dir())).grid(
            row=2, column=0, sticky="w", padx=12, pady=(4, 12))

        # ------------------------------------------------------------ cookies
        card = self._card(3, "Cookies Browser (video private / age-restricted / butuh login)")
        ctk.CTkLabel(card, text="Ambil cookies dari").grid(row=1, column=0, sticky="w", padx=12, pady=(4, 2))
        self.cookies_var = ctk.StringVar(value=_key_for(BROWSERS, cfg.get("cookies_browser")))
        ctk.CTkOptionMenu(card, values=list(BROWSERS), variable=self.cookies_var, width=160,
                          fg_color=ACCENT, button_color=ACCENT_HOVER,
                          command=lambda v: cfg.set("cookies_browser", BROWSERS[v])).grid(
            row=1, column=1, sticky="w", pady=(4, 2))
        ctk.CTkLabel(card, text="Tip: Firefox paling stabil. Chrome/Edge perlu ditutup dulu saat download.",
                     text_color=MUTED).grid(row=2, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 12))

        # --------------------------------------------------------- appearance
        card = self._card(4, "Tampilan")
        self.appearance_var = ctk.StringVar(value=_key_for(APPEARANCE, cfg.get("appearance")))
        ctk.CTkSegmentedButton(card, values=list(APPEARANCE), variable=self.appearance_var,
                               selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
                               command=self._appearance_changed).grid(row=1, column=0, sticky="w", padx=12, pady=(4, 12))

        # -------------------------------------------------------------- about
        card = self._card(5, "Tentang")
        ctk.CTkLabel(card, text=f"{APP_NAME} v{APP_VERSION}  •  Config: {CONFIG_FILE}", text_color=MUTED,
                     anchor="w").grid(row=1, column=0, sticky="w", padx=12, pady=(2, 4))
        ctk.CTkButton(card, text="Buka folder config", width=140, fg_color="transparent", border_width=1,
                      text_color=("gray20", "gray85"), command=lambda: open_folder(config_dir())).grid(
            row=2, column=0, sticky="w", padx=12, pady=(4, 12))

        self.refresh_status()

    def _card(self, row: int, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=10)
        card.grid(row=row, column=0, sticky="ew", pady=6)
        card.grid_columnconfigure(2, weight=1)
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(weight="bold"), anchor="w").grid(
            row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(10, 2))
        return card

    # ------------------------------------------------------------------ logic
    def _engine_changed(self, label: str) -> None:
        self.app.config_store.set("engine", ENGINES[label])
        self.app.reset_engine()
        self.refresh_status()

    def _appearance_changed(self, label: str) -> None:
        mode = APPEARANCE[label]
        self.app.config_store.set("appearance", mode)
        ctk.set_appearance_mode(mode)

    def refresh_status(self) -> None:
        self.engine_label.configure(text="Mendeteksi…", text_color=MUTED)
        self.ffmpeg_label.configure(text="Mendeteksi…", text_color=MUTED)

        def worker():
            engine = self.app.get_engine()
            if engine:
                ver = engine_version(engine)
                text, color = f"✓ Dipakai: {engine.label}   •   versi {ver}", OK
            else:
                text = "✕ yt-dlp tidak ditemukan. Jalankan: py -m pip install yt-dlp  atau taruh yt-dlp.exe di folder bin."
                color = ERR
            self.app.call_soon(self.engine_label.configure, text=text, text_color=color)
            ff = find_ffmpeg()
            if ff:
                ftext, fcolor = f"✓ {ff}   •   versi {ffmpeg_version(ff)}", OK
            else:
                ftext, fcolor = "✕ ffmpeg tidak ditemukan. Taruh ffmpeg.exe (+ ffprobe.exe) di folder bin.", ERR
            self.app.call_soon(self.ffmpeg_label.configure, text=ftext, text_color=fcolor)

        threading.Thread(target=worker, daemon=True).start()

    def update_ytdlp(self) -> None:
        engine = self.app.get_engine()
        if engine is None:
            self.update_label.configure(text="yt-dlp tidak ditemukan.", text_color=ERR)
            return
        if self.app.downloads_active():
            self.update_label.configure(text="Tunggu download selesai dulu sebelum update.", text_color=WARN)
            return
        self.update_btn.configure(state="disabled", text="Mengupdate…")
        self.update_label.configure(text="Sedang memeriksa versi terbaru…", text_color=MUTED)

        def worker():
            ok, _ver, msg = update_engine(engine)
            self.app.call_soon(self._update_done, ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _update_done(self, ok: bool, msg: str) -> None:
        self.update_btn.configure(state="normal", text="Cek & Update yt-dlp")
        self.update_label.configure(text=msg or ("Berhasil" if ok else "Gagal"), text_color=OK if ok else ERR)
        self.app.log(f"[update] {msg}")
        self.refresh_status()
