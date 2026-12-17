"""Anti-label CapCut tab: strip metadata from many videos at once (ffmpeg -map_metadata -1 -c copy)."""
from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from src.config import APP_NAME
from src.core.cleaner import CleanError, clean_metadata
from src.core.tools import find_ffmpeg
from src.ui.common import ACCENT, ACCENT_HOVER, CARD, ERR, MUTED, OK, WARN, human_size, open_folder

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".m4a", ".mp3", ".aac"}


class FileRow(ctk.CTkFrame):
    def __init__(self, master, path: Path, on_remove) -> None:
        super().__init__(master, fg_color=CARD, corner_radius=8)
        self.path = path
        self.result: Path | None = None
        self.state = "pending"
        self.grid_columnconfigure(0, weight=1)
        try:
            size = human_size(path.stat().st_size)
        except OSError:
            size = "?"
        ctk.CTkLabel(self, text=path.name, anchor="w", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="ew", padx=10, pady=(6, 0))
        self.status = ctk.CTkLabel(self, text=f"{size}  •  {path.parent}", anchor="w", justify="left",
                                   wraplength=650, text_color=MUTED, font=ctk.CTkFont(size=11))
        self.status.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 6))
        self.btn = ctk.CTkButton(self, text="✕", width=30, height=26, fg_color="transparent",
                                 text_color=("gray20", "gray85"), hover_color=("gray80", "gray30"),
                                 command=lambda: on_remove(self))
        self.btn.grid(row=0, column=1, rowspan=2, padx=8)

    def set_status(self, state: str, text: str) -> None:
        self.state = state
        color = {"ok": OK, "error": ERR, "working": WARN}.get(state, MUTED)
        self.status.configure(text=text, text_color=color)
        if state == "ok" and self.result:
            self.btn.configure(text="Buka", width=60, command=lambda: open_folder(self.result, select_file=True))


class CleanerTab(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        cfg = app.config_store
        self.rows: list[FileRow] = []
        self.busy = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(self, text="Hapus Metadata / Label CapCut", anchor="w",
                     font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=0, sticky="ew", pady=(0, 2))
        ctk.CTkLabel(self, text="Tanpa re-encode: resolusi, FPS, dan kualitas tetap 100%. Cocok sebelum upload ke TikTok.",
                     anchor="w", text_color=MUTED).grid(row=1, column=0, sticky="ew", pady=(0, 10))

        # ------------------------------------------------------------ drop zone
        self.drop = ctk.CTkFrame(self, height=110, corner_radius=12, border_width=2,
                                 border_color=("gray70", "gray35"), fg_color=CARD)
        self.drop.grid(row=2, column=0, sticky="ew")
        self.drop.grid_columnconfigure(0, weight=1)
        hint = "Drag & drop video ke sini" if app.dnd_enabled else "Pilih video yang mau dibersihkan"
        self.drop_label = ctk.CTkLabel(self.drop, text=f"⬇  {hint}", font=ctk.CTkFont(size=15, weight="bold"))
        self.drop_label.grid(row=0, column=0, pady=(22, 4))
        ctk.CTkButton(self.drop, text="Pilih File…", width=120, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      command=self.pick_files).grid(row=1, column=0, pady=(0, 20))
        if app.dnd_enabled:
            app.register_drop(self.drop, self.add_paths)
            app.register_drop(self.drop_label, self.add_paths)

        # --------------------------------------------------------------- list
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_frame.grid(row=3, column=0, sticky="nsew", pady=(10, 0))
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.empty = ctk.CTkLabel(self.list_frame, text="Belum ada file.", text_color=MUTED)
        self.empty.grid(row=0, column=0, pady=20)
        if app.dnd_enabled:
            app.register_drop(self.list_frame, self.add_paths)

        # ------------------------------------------------------------ options
        bottom = ctk.CTkFrame(self, fg_color=CARD, corner_radius=10)
        bottom.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        bottom.grid_columnconfigure(0, weight=1)

        out_row = ctk.CTkFrame(bottom, fg_color="transparent")
        out_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        out_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(out_row, text="Simpan hasil ke:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=(0, 8))
        self.out_var = ctk.StringVar(value=cfg.get("cleaner_output_dir") or "")
        self.out_entry = ctk.CTkEntry(out_row, textvariable=self.out_var,
                                      placeholder_text="Folder sama dengan file asli")
        self.out_entry.grid(row=0, column=1, sticky="ew")
        self.out_entry.bind("<FocusOut>", lambda e: self._opts_changed())
        self.pick_out_btn = ctk.CTkButton(out_row, text="Pilih…", width=68, command=self._pick_output_dir)
        self.pick_out_btn.grid(row=0, column=2, padx=(6, 0))
        self.dl_out_btn = ctk.CTkButton(out_row, text="Downloads", width=84, fg_color="transparent", border_width=1,
                                        text_color=("gray20", "gray85"), command=self._use_downloads_dir)
        self.dl_out_btn.grid(row=0, column=3, padx=(6, 0))
        self.same_out_btn = ctk.CTkButton(out_row, text="Folder Asal", width=88, fg_color="transparent", border_width=1,
                                          text_color=("gray20", "gray85"), command=self._use_same_dir)
        self.same_out_btn.grid(row=0, column=4, padx=(6, 0))
        self.open_out_btn = ctk.CTkButton(out_row, text="Buka", width=56, fg_color="transparent", border_width=1,
                                          text_color=("gray20", "gray85"), command=self._open_output_dir)
        self.open_out_btn.grid(row=0, column=5, padx=(6, 0))

        act_row = ctk.CTkFrame(bottom, fg_color="transparent")
        act_row.grid(row=1, column=0, sticky="ew", padx=12, pady=(4, 10))
        act_row.grid_columnconfigure(2, weight=1)
        self.overwrite_var = ctk.BooleanVar(value=bool(cfg.get("cleaner_overwrite")))
        ctk.CTkSwitch(act_row, text="Timpa file asli", variable=self.overwrite_var, progress_color=ACCENT,
                      command=self._opts_changed).grid(row=0, column=0, pady=2)
        ctk.CTkLabel(act_row, text="Akhiran nama file baru:").grid(row=0, column=1, padx=(16, 6))
        self.suffix_var = ctk.StringVar(value=cfg.get("cleaner_suffix") or "_clean")
        self.suffix_entry = ctk.CTkEntry(act_row, textvariable=self.suffix_var, width=100)
        self.suffix_entry.grid(row=0, column=2, sticky="w")
        self.suffix_entry.bind("<FocusOut>", lambda e: self._opts_changed())
        ctk.CTkButton(act_row, text="Kosongkan", width=90, fg_color="transparent", border_width=1,
                      text_color=("gray20", "gray85"), command=self.clear).grid(row=0, column=3, padx=6)
        self.run_btn = ctk.CTkButton(act_row, text="BERSIHKAN SEKARANG", width=180, height=36, fg_color=ACCENT,
                                     hover_color=ACCENT_HOVER, font=ctk.CTkFont(weight="bold"), command=self.run)
        self.run_btn.grid(row=0, column=4)
        self._opts_changed(save=False)

    # ----------------------------------------------------------------- files
    def pick_files(self) -> None:
        files = filedialog.askopenfilenames(
            title="Pilih video",
            filetypes=[("Video/Audio", "*.mp4 *.mov *.m4v *.mkv *.webm *.m4a *.mp3 *.aac"), ("Semua file", "*.*")])
        self.add_paths(list(files))

    def add_paths(self, paths: list[str]) -> None:
        existing = {r.path.resolve() for r in self.rows}
        added = 0
        for p in paths:
            path = Path(p)
            candidates = [c for c in path.iterdir() if c.suffix.lower() in VIDEO_EXT] if path.is_dir() else [path]
            for c in candidates:
                if not c.is_file() or c.resolve() in existing:
                    continue
                existing.add(c.resolve())
                self.rows.append(FileRow(self.list_frame, c, self._remove))
                added += 1
        self._regrid()
        if added:
            self.app.toast(f"{added} file ditambahkan.", OK)

    def _remove(self, row: FileRow) -> None:
        if self.busy:
            return
        self.rows.remove(row)
        row.destroy()
        self._regrid()

    def clear(self) -> None:
        if self.busy:
            return
        for r in self.rows:
            r.destroy()
        self.rows.clear()
        self._regrid()

    def _regrid(self) -> None:
        for i, r in enumerate(self.rows):
            r.grid(row=i, column=0, sticky="ew", pady=3, padx=(0, 4))
        if self.rows:
            self.empty.grid_forget()
        else:
            self.empty.grid(row=0, column=0, pady=20)

    def _pick_output_dir(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.out_var.get().strip() or str(Path.home() / "Downloads"))
        if folder:
            self.out_var.set(folder.replace("/", "\\"))
            self._opts_changed()

    def _use_downloads_dir(self) -> None:
        self.out_var.set(str(Path.home() / "Downloads" / APP_NAME))
        self._opts_changed()

    def _use_same_dir(self) -> None:
        self.out_var.set("")
        self._opts_changed()

    def _open_output_dir(self) -> None:
        out = self.out_var.get().strip()
        if out:
            open_folder(out)
        elif self.rows:
            open_folder(self.rows[0].path.parent)
        else:
            open_folder(Path.home() / "Downloads")

    def _opts_changed(self, save: bool = True) -> None:
        ow = self.overwrite_var.get()
        state = "disabled" if ow else "normal"
        self.suffix_entry.configure(state=state)
        self.out_entry.configure(state=state)
        self.pick_out_btn.configure(state=state)
        self.dl_out_btn.configure(state=state)
        self.same_out_btn.configure(state=state)
        if save:
            self.app.config_store.set("cleaner_overwrite", ow)
            self.app.config_store.set("cleaner_suffix", self.suffix_var.get().strip() or "_clean")
            self.app.config_store.set("cleaner_output_dir", self.out_var.get().strip())

    # ------------------------------------------------------------------- run
    def run(self) -> None:
        if self.busy:
            return
        todo = [r for r in self.rows if r.state != "ok"]
        if not todo:
            self.app.toast("Tambahkan file video terlebih dahulu.", ERR)
            return
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            self.app.toast("ffmpeg tidak ditemukan (taruh ffmpeg.exe di folder bin/).", ERR)
            return
        self._opts_changed()
        overwrite = self.overwrite_var.get()
        suffix = self.suffix_var.get().strip() or "_clean"
        output_dir = self.out_var.get().strip() or None
        self.busy = True
        self.run_btn.configure(state="disabled", text="Memproses…")

        def worker():
            ok = 0
            for row in todo:
                self.app.call_soon(row.set_status, "working", "Membersihkan…")
                try:
                    result = clean_metadata(row.path, overwrite=overwrite, suffix=suffix,
                                            output_dir=output_dir, ffmpeg=ffmpeg)
                    row.result = result
                    ok += 1
                    self.app.call_soon(row.set_status, "ok", f"Bersih ✓  →  {result.name}")
                except CleanError as exc:
                    self.app.call_soon(self.app.log, f"[cleaner] {row.path.name}: {exc}")
                    self.app.call_soon(row.set_status, "error", f"Gagal: {exc}")
                except Exception as exc:  # noqa: BLE001
                    self.app.call_soon(self.app.log, f"[cleaner] {row.path.name}: {exc}")
                    self.app.call_soon(row.set_status, "error", f"Gagal: {exc}")
            self.app.call_soon(self._done, ok, len(todo))

        threading.Thread(target=worker, daemon=True).start()

    def _done(self, ok: int, total: int) -> None:
        self.busy = False
        self.run_btn.configure(state="normal", text="BERSIHKAN SEKARANG")
        self.app.toast(f"{ok}/{total} file berhasil dibersihkan.", OK if ok == total else WARN)
