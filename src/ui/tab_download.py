"""Download tab: paste links, choose preset, watch the queue."""
from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from src.core.downloader import DownloadJob
from src.core.presets import (AUDIO_FORMATS, AUDIO_QUALITIES, LOSSLESS_AUDIO,
                              PRESETS, VIDEO_RESOLUTIONS)
from src.ui.common import (ACCENT, ACCENT_HOVER, CARD, ERR, MUTED, OK, WARN,
                           human_eta, human_size, open_folder)


def _key_for(mapping: dict[str, str], value: str) -> str:
    return next((k for k, v in mapping.items() if v == value), next(iter(mapping)))


def _short(text: str, limit: int = 72) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class JobRow(ctk.CTkFrame):
    def __init__(self, master, job: DownloadJob, on_remove) -> None:
        super().__init__(master, fg_color=CARD, corner_radius=10)
        self.job = job
        self._on_remove = on_remove
        self.grid_columnconfigure(0, weight=1)

        self.title = ctk.CTkLabel(self, text=_short(job.url), anchor="w",
                                  font=ctk.CTkFont(size=13, weight="bold"))
        self.title.grid(row=0, column=0, sticky="ew", padx=(12, 6), pady=(8, 0))

        self.btn = ctk.CTkButton(self, text="Batal", width=72, height=26,
                                 fg_color="transparent", border_width=1,
                                 text_color=("gray20", "gray85"), command=self._on_button)
        self.btn.grid(row=0, column=1, rowspan=2, padx=(4, 12), pady=(8, 0))

        self.bar = ctk.CTkProgressBar(self, height=8, progress_color=ACCENT)
        self.bar.set(0)
        self.bar.grid(row=1, column=0, sticky="ew", padx=12, pady=(6, 0))

        preset = PRESETS[job.preset_key]
        if preset.is_audio:
            extra = job.audio_format.upper() if job.audio_format in LOSSLESS_AUDIO else f"{job.audio_format.upper()} ({job.audio_quality})"
        else:
            extra = "Auto" if job.video_res == "auto" else f"≤{job.video_res}p"
        self.status = ctk.CTkLabel(self, text=f"Menunggu antrean • {preset.label} [{extra}]", anchor="w",
                                   text_color=MUTED, font=ctk.CTkFont(size=12))
        self.status.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(2, 8))
        self._indeterminate = False

    # ------------------------------------------------------------------ events
    def handle(self, ev: dict) -> None:
        kind = ev["type"]
        if kind == "title":
            self.title.configure(text=_short(ev["text"]))
        elif kind == "status":
            self._set_indeterminate(True)
            self.status.configure(text=ev["text"], text_color=MUTED)
        elif kind == "progress":
            frac = ev.get("fraction")
            if frac is None:
                self._set_indeterminate(True)
            else:
                self._set_indeterminate(False)
                self.bar.set(max(0.0, min(1.0, frac)))
            parts = []
            if ev.get("stream"):
                parts.append(ev["stream"])
            if frac is not None:
                parts.append(f"{frac * 100:.1f}%")
            parts.append(f"{human_size(ev.get('downloaded'))} / {human_size(ev.get('total'))}")
            if ev.get("speed"):
                parts.append(f"{human_size(ev['speed'])}/s")
            parts.append(f"ETA {human_eta(ev.get('eta'))}")
            self.status.configure(text="  •  ".join(parts), text_color=MUTED)
        elif kind == "done":
            self._set_indeterminate(False)
            self.bar.set(1)
            self.bar.configure(progress_color=OK)
            files = self.job.files
            name = files[0].replace("\\", "/").rsplit("/", 1)[-1] if files else ""
            extra = f" — {len(files)} file" if len(files) > 1 else (f" — {name}" if name else "")
            self.status.configure(text=_short(ev["text"] + extra, 110), text_color=OK)
            self.btn.configure(text="Buka")
        elif kind == "error":
            self._finish_bad(ev["text"], ERR)
        elif kind == "cancelled":
            self._finish_bad("Dibatalkan", WARN)

    def _finish_bad(self, text: str, color) -> None:
        self._set_indeterminate(False)
        self.bar.set(0)
        self.status.configure(text=_short(text, 130), text_color=color)
        self.btn.configure(text="Hapus")

    def _set_indeterminate(self, on: bool) -> None:
        if on == self._indeterminate:
            return
        self._indeterminate = on
        if on:
            self.bar.configure(mode="indeterminate")
            self.bar.start()
        else:
            self.bar.stop()
            self.bar.configure(mode="determinate")

    def _on_button(self) -> None:
        status = self.job.status
        if status in ("queued", "running"):
            self.btn.configure(state="disabled", text="…")
            self.job.cancel()
        elif status == "done":
            if self.job.files:
                open_folder(self.job.files[-1], select_file=True)
            else:
                open_folder(self.job.output_dir)
        else:
            self._on_remove(self)


class DownloadTab(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        cfg = app.config_store
        self.rows: dict[int, JobRow] = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)

        ctk.CTkLabel(self, text="Download Video & Audio", anchor="w",
                     font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=0, sticky="ew", pady=(0, 2))
        ctk.CTkLabel(self, text="YouTube, TikTok, Instagram, Facebook, X, dan ribuan situs lain. Satu link per baris.",
                     anchor="w", text_color=MUTED).grid(row=1, column=0, sticky="ew", pady=(0, 10))

        # ---------------------------------------------------------------- links
        link_box = ctk.CTkFrame(self, fg_color="transparent")
        link_box.grid(row=2, column=0, sticky="ew")
        link_box.grid_columnconfigure(0, weight=1)
        self.links = ctk.CTkTextbox(link_box, height=78, wrap="none", border_width=1)
        self.links.grid(row=0, column=0, rowspan=2, sticky="ew", padx=(0, 8))
        self.links.bind("<Control-Return>", lambda e: (self.start(), "break")[1])
        ctk.CTkButton(link_box, text="Paste", width=90, command=self.paste).grid(row=0, column=1, sticky="n")
        ctk.CTkButton(link_box, text="Kosongkan", width=90, fg_color="transparent", border_width=1,
                      text_color=("gray20", "gray85"),
                      command=lambda: self.links.delete("1.0", "end")).grid(row=1, column=1, sticky="s")

        # -------------------------------------------------------------- options
        opts = ctk.CTkFrame(self, fg_color=CARD, corner_radius=10)
        opts.grid(row=3, column=0, sticky="ew", pady=10)
        opts.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(opts, text="Preset", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="nw", padx=12, pady=(10, 0))
        self.preset_var = ctk.StringVar(value=cfg.get("preset") if cfg.get("preset") in PRESETS else "video_max")
        radios = ctk.CTkFrame(opts, fg_color="transparent")
        radios.grid(row=0, column=1, sticky="ew", pady=(10, 0))
        for i, preset in enumerate(PRESETS.values()):
            ctk.CTkRadioButton(radios, text=preset.label, variable=self.preset_var, value=preset.key,
                               fg_color=ACCENT, hover_color=ACCENT_HOVER,
                               command=self._preset_changed).grid(row=i, column=0, sticky="w", pady=2)
            ctk.CTkLabel(radios, text=preset.description, text_color=MUTED,
                         font=ctk.CTkFont(size=11)).grid(row=i, column=1, sticky="w", padx=(12, 0))

        qual_row = ctk.CTkFrame(opts, fg_color="transparent")
        qual_row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(8, 0))
        ctk.CTkLabel(qual_row, text="Resolusi Video", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w")
        self.res_var = ctk.StringVar(value=_key_for(VIDEO_RESOLUTIONS, cfg.get("video_res")))
        self.res_menu = ctk.CTkOptionMenu(qual_row, values=list(VIDEO_RESOLUTIONS), variable=self.res_var,
                                          width=145, fg_color=ACCENT, button_color=ACCENT_HOVER,
                                          command=lambda v: cfg.set("video_res", VIDEO_RESOLUTIONS[v]))
        self.res_menu.grid(row=0, column=1, padx=(8, 14), sticky="w")

        ctk.CTkLabel(qual_row, text="Format Audio", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=2, sticky="w")
        self.audio_fmt_var = ctk.StringVar(value=_key_for(AUDIO_FORMATS, cfg.get("audio_format")))
        self.audio_fmt_menu = ctk.CTkOptionMenu(qual_row, values=list(AUDIO_FORMATS), variable=self.audio_fmt_var,
                                                width=150, fg_color=ACCENT, button_color=ACCENT_HOVER,
                                                command=self._audio_fmt_changed)
        self.audio_fmt_menu.grid(row=0, column=3, padx=(8, 6), sticky="w")

        self.audio_qual_var = ctk.StringVar(value=_key_for(AUDIO_QUALITIES, cfg.get("audio_quality")))
        self.audio_qual_menu = ctk.CTkOptionMenu(qual_row, values=list(AUDIO_QUALITIES), variable=self.audio_qual_var,
                                                 width=140, fg_color=ACCENT, button_color=ACCENT_HOVER,
                                                 command=lambda v: cfg.set("audio_quality", AUDIO_QUALITIES[v]))
        self.audio_qual_menu.grid(row=0, column=4, sticky="w")

        switches = ctk.CTkFrame(opts, fg_color="transparent")
        switches.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(8, 0))
        self.clean_var = ctk.BooleanVar(value=bool(cfg.get("auto_clean")))
        self.clean_switch = ctk.CTkSwitch(switches, text="Otomatis hapus metadata (anti-label CapCut) setelah download",
                                          variable=self.clean_var, progress_color=ACCENT,
                                          command=lambda: cfg.set("auto_clean", self.clean_var.get()))
        self.clean_switch.grid(row=0, column=0, sticky="w")
        self.playlist_var = ctk.BooleanVar(value=bool(cfg.get("allow_playlist")))
        ctk.CTkSwitch(switches, text="Download seluruh playlist", variable=self.playlist_var,
                      progress_color=ACCENT,
                      command=lambda: cfg.set("allow_playlist", self.playlist_var.get())).grid(
            row=0, column=1, sticky="w", padx=(24, 0))

        out = ctk.CTkFrame(opts, fg_color="transparent")
        out.grid(row=3, column=0, columnspan=2, sticky="ew", padx=12, pady=10)
        out.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(out, text="Simpan ke", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, padx=(0, 10))
        self.out_var = ctk.StringVar(value=cfg.get("output_dir"))
        entry = ctk.CTkEntry(out, textvariable=self.out_var)
        entry.grid(row=0, column=1, sticky="ew")
        entry.bind("<FocusOut>", lambda e: cfg.set("output_dir", self.out_var.get().strip()))
        ctk.CTkButton(out, text="Pilih…", width=70, command=self.pick_folder).grid(row=0, column=2, padx=(8, 0))
        ctk.CTkButton(out, text="Buka", width=60, fg_color="transparent", border_width=1,
                      text_color=("gray20", "gray85"),
                      command=lambda: open_folder(self.out_var.get())).grid(row=0, column=3, padx=(8, 0))

        # ---------------------------------------------------------------- start
        self.start_btn = ctk.CTkButton(self, text="MULAI DOWNLOAD", height=42, fg_color=ACCENT,
                                       hover_color=ACCENT_HOVER, font=ctk.CTkFont(size=15, weight="bold"),
                                       command=self.start)
        self.start_btn.grid(row=4, column=0, sticky="ew")

        # ---------------------------------------------------------------- queue
        qhead = ctk.CTkFrame(self, fg_color="transparent")
        qhead.grid(row=5, column=0, sticky="nsew", pady=(12, 0))
        qhead.grid_columnconfigure(0, weight=1)
        qhead.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(qhead, text="Antrean & Progress", anchor="w",
                     font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(qhead, text="Bersihkan yang selesai", width=150, height=24, fg_color="transparent",
                      border_width=1, text_color=("gray20", "gray85"),
                      command=self.clear_finished).grid(row=0, column=1, sticky="e")
        self.queue_frame = ctk.CTkScrollableFrame(qhead, fg_color="transparent")
        self.queue_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(6, 0))
        self.queue_frame.grid_columnconfigure(0, weight=1)
        self.empty_label = ctk.CTkLabel(self.queue_frame, text="Belum ada download. Paste link lalu klik MULAI DOWNLOAD.",
                                        text_color=MUTED)
        self.empty_label.grid(row=0, column=0, pady=20)

        self._preset_changed(save=False)

    # ---------------------------------------------------------------- actions
    def _preset_changed(self, save: bool = True) -> None:
        key = self.preset_var.get()
        if save:
            self.app.config_store.set("preset", key)
        is_audio = PRESETS[key].is_audio
        fmt = AUDIO_FORMATS[self.audio_fmt_var.get()]
        self.clean_switch.configure(state="disabled" if is_audio else "normal")
        self.res_menu.configure(state="disabled" if is_audio else "normal")
        self.audio_fmt_menu.configure(state="normal" if is_audio else "disabled")
        self.audio_qual_menu.configure(state="normal" if (is_audio and fmt not in LOSSLESS_AUDIO) else "disabled")

    def _audio_fmt_changed(self, label: str) -> None:
        fmt = AUDIO_FORMATS[label]
        self.app.config_store.set("audio_format", fmt)
        self._preset_changed(save=False)

    def paste(self) -> None:
        try:
            text = self.clipboard_get().strip()
        except Exception:
            return
        if not text:
            return
        current = self.links.get("1.0", "end").strip()
        self.links.insert("end", ("\n" if current else "") + text)

    def pick_folder(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.out_var.get() or None)
        if folder:
            self.out_var.set(folder.replace("/", "\\"))
            self.app.config_store.set("output_dir", self.out_var.get())

    def start(self) -> None:
        raw = self.links.get("1.0", "end")
        urls: list[str] = []
        for token in raw.split():
            token = token.strip().strip('"').strip("'")
            if token and token not in urls:
                urls.append(token)
        if not urls:
            self.app.toast("Paste dulu link videonya.", ERR)
            return
        out_dir = self.out_var.get().strip()
        if not out_dir:
            self.app.toast("Pilih folder simpan terlebih dahulu.", ERR)
            return
        cfg = self.app.config_store
        cfg.set("output_dir", out_dir)
        preset = self.preset_var.get()
        video_res = VIDEO_RESOLUTIONS[self.res_var.get()]
        audio_fmt = AUDIO_FORMATS[self.audio_fmt_var.get()]
        audio_qual = AUDIO_QUALITIES[self.audio_qual_var.get()]
        for url in urls:
            job = DownloadJob(url=url, preset_key=preset, output_dir=out_dir,
                              video_res=video_res,
                              audio_format=audio_fmt,
                              audio_quality=audio_qual,
                              auto_clean=self.clean_var.get() and not PRESETS[preset].is_audio,
                              allow_playlist=self.playlist_var.get(),
                              cookies_browser=cfg.get("cookies_browser"))
            self._add_row(job)
            self.app.downloads.add(job)
        self.links.delete("1.0", "end")
        self.app.toast(f"{len(urls)} link masuk antrean.", OK)

    def _add_row(self, job: DownloadJob) -> None:
        self.empty_label.grid_forget()
        row = JobRow(self.queue_frame, job, on_remove=self._remove_row)
        self.rows[job.id] = row
        self._regrid()

    def _remove_row(self, row: JobRow) -> None:
        self.rows.pop(row.job.id, None)
        row.destroy()
        self._regrid()

    def _regrid(self) -> None:
        # newest on top
        for i, row in enumerate(reversed(list(self.rows.values()))):
            row.grid(row=i, column=0, sticky="ew", pady=4, padx=(0, 4))
        if not self.rows:
            self.empty_label.grid(row=0, column=0, pady=20)

    def clear_finished(self) -> None:
        for row in list(self.rows.values()):
            if row.job.status in ("done", "error", "cancelled"):
                self.rows.pop(row.job.id, None)
                row.destroy()
        self._regrid()

    def on_job_event(self, job: DownloadJob, ev: dict) -> None:
        row = self.rows.get(job.id)
        if row is not None:
            row.handle(ev)
        kind = ev["type"]
        if kind in ("log", "cmd"):
            self.app.log(ev["text"])
        elif kind == "title":
            self.app.log(f"Mulai: {ev['text']}")
        elif kind == "file":
            self.app.log(f"Tersimpan: {ev['text']}")
        elif kind == "done":
            self.app.log(f"Selesai: {job.title or job.url}")
            self.app.toast(f"Selesai: {_short(job.title or job.url, 50)}", OK)
        elif kind == "cancelled":
            self.app.log(f"Dibatalkan: {job.title or job.url}")
        elif kind == "error":
            self.app.log(f"ERROR [{job.url}]: {ev['text']}")
            self.app.toast(f"Gagal: {_short(ev['text'], 70)}", ERR)

    def has_active(self) -> bool:
        return any(r.job.status in ("queued", "running") for r in self.rows.values())

    def cancel_all(self) -> None:
        for r in self.rows.values():
            if r.job.status in ("queued", "running"):
                r.job.cancel()
