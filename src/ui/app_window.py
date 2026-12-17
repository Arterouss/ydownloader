"""Main window: sidebar navigation + pages, thread-safe UI dispatch, toasts, log."""
from __future__ import annotations

import ctypes
import os
import queue
import threading
import time
from ctypes import wintypes
from tkinter import messagebox

import customtkinter as ctk

from src.config import APP_NAME, APP_VERSION, Config, resource_path
from src.core.downloader import DownloadQueue
from src.core.tools import Engine, find_engine
from src.ui.common import ACCENT, ACCENT_HOVER, MUTED, OK, SIDEBAR
from src.ui.tab_cleaner import CleanerTab
from src.ui.tab_download import DownloadTab
from src.ui.tab_settings import SettingsTab

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    class _Base(ctk.CTk, TkinterDnD.DnDWrapper):
        pass
except Exception:  # pragma: no cover - drag & drop is optional
    TkinterDnD = None
    DND_FILES = None
    _Base = ctk.CTk


class App(_Base):
    def __init__(self) -> None:
        self.config_store = Config()
        ctk.set_appearance_mode(self.config_store.get("appearance") or "dark")
        ctk.set_default_color_theme("blue")
        super().__init__()

        self.dnd_enabled = False
        if TkinterDnD is not None:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
                self.dnd_enabled = True
            except Exception:
                self.dnd_enabled = False

        self.title(f"{APP_NAME}")
        self._init_w, self._init_h = self._fit_size(960, 680)
        self.geometry(f"{self._init_w}x{self._init_h}")
        self.minsize(820, 580)
        self._set_icon()

        self._ui_queue: queue.Queue = queue.Queue()
        self._engine: Engine | None = None
        self._engine_lock = threading.Lock()
        self._toast_after = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=24, pady=(20, 6))
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.downloads = DownloadQueue(self.get_engine, self._on_job_event)

        self.pages: dict[str, ctk.CTkFrame] = {
            "download": DownloadTab(self.content, self),
            "cleaner": CleanerTab(self.content, self),
            "settings": SettingsTab(self.content, self),
            "log": self._build_log_page(),
        }
        self.toast_label = ctk.CTkLabel(self, text="", anchor="w", text_color=MUTED)
        self.toast_label.grid(row=1, column=1, sticky="ew", padx=26, pady=(0, 8))

        self.show("download")
        self._center_window()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(50, self._drain_ui_queue)

    # ----------------------------------------------------------------- layout
    @staticmethod
    def _work_area() -> tuple[int, int, int, int]:
        if os.name == "nt":
            try:
                rect = wintypes.RECT()
                if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0):
                    return rect.left, rect.top, rect.right, rect.bottom
            except Exception:
                pass
        return 0, 0, 0, 0

    def _fit_size(self, target_w: int, target_h: int) -> tuple[int, int]:
        left, top, right, bottom = self._work_area()
        if right > left and bottom > top:
            scale = self._get_window_scaling() or 1.0
            max_w = int((right - left - 48) / scale)
            max_h = int((bottom - top - 72) / scale)
            return min(target_w, max(640, max_w)), min(target_h, max(480, max_h))
        return target_w, target_h

    def _center_window(self) -> None:
        self.update_idletasks()
        left, top, right, bottom = self._work_area()
        if right > left and bottom > top:
            wa_w, wa_h = right - left, bottom - top
            outer_w = outer_h = 0
            try:
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id()) or self.winfo_id()
                r = wintypes.RECT()
                if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r)):
                    outer_w, outer_h = r.right - r.left, r.bottom - r.top
            except Exception:
                pass
            if outer_w <= 0 or outer_h <= 0:
                scale = self._get_window_scaling() or 1.0
                outer_w = round(self._init_w * scale) + 16
                outer_h = round(self._init_h * scale) + 48
            x = left + max(0, (wa_w - outer_w) // 2)
            y = top + max(0, (wa_h - outer_h) // 2)
        else:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            x = max(0, (sw - self.winfo_width()) // 2)
            y = max(0, (sh - self.winfo_height()) // 2)
        self.geometry(f"{self._init_w}x{self._init_h}+{x}+{y}")
    def _set_icon(self) -> None:
        ico = resource_path("assets/icon.ico")
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
                # CTk resets the icon shortly after start; set again
                self.after(250, lambda: self.iconbitmap(str(ico)))
            except Exception:
                pass

    def _build_sidebar(self) -> None:
        bar = ctk.CTkFrame(self, width=210, corner_radius=0, fg_color=SIDEBAR)
        bar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        bar.grid_propagate(False)
        bar.grid_columnconfigure(0, weight=1)
        bar.grid_rowconfigure(6, weight=1)

        logo = None
        png = resource_path("assets/icon.png")
        if png.exists():
            try:
                from PIL import Image
                logo = ctk.CTkImage(Image.open(png), size=(40, 40))
            except Exception:
                logo = None
        ctk.CTkLabel(bar, text="  YFT\n  Downloader", image=logo, compound="left", justify="left",
                     font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", padx=16, pady=(22, 26))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        items = [("download", "⬇   Download"), ("cleaner", "✦   Anti-Label CapCut"),
                 ("settings", "⚙   Pengaturan"), ("log", "☰   Log")]
        for i, (key, text) in enumerate(items, start=1):
            btn = ctk.CTkButton(bar, text=text, anchor="w", height=40, corner_radius=8,
                                fg_color="transparent", text_color=("gray15", "gray90"),
                                hover_color=("gray78", "gray25"), font=ctk.CTkFont(size=14),
                                command=lambda k=key: self.show(k))
            btn.grid(row=i, column=0, sticky="ew", padx=12, pady=3)
            self.nav_buttons[key] = btn

        ctk.CTkLabel(bar, text=f"v{APP_VERSION}", text_color=MUTED).grid(row=7, column=0, pady=12)

    def _build_log_page(self) -> ctk.CTkFrame:
        page = ctk.CTkFrame(self.content, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(page, text="Log", anchor="w", font=ctk.CTkFont(size=22, weight="bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 10))
        ctk.CTkButton(page, text="Bersihkan log", width=110, fg_color="transparent", border_width=1,
                      text_color=("gray20", "gray85"),
                      command=lambda: self._clear_log()).grid(row=0, column=1, sticky="e")
        self.log_box = ctk.CTkTextbox(page, font=ctk.CTkFont(family="Consolas", size=12), wrap="word")
        self.log_box.grid(row=1, column=0, columnspan=2, sticky="nsew")
        self.log_box.configure(state="disabled")
        return page

    def show(self, key: str) -> None:
        for name, page in self.pages.items():
            if name == key:
                page.grid(row=0, column=0, sticky="nsew")
            else:
                page.grid_forget()
        for name, btn in self.nav_buttons.items():
            active = name == key
            btn.configure(fg_color=ACCENT if active else "transparent",
                          hover_color=ACCENT_HOVER if active else ("gray78", "gray25"),
                          text_color=("white", "white") if active else ("gray15", "gray90"))

    # ------------------------------------------------------------ thread-safe
    def call_soon(self, fn, *args, **kwargs) -> None:
        """Schedule fn on the Tk main thread (safe from worker threads)."""
        self._ui_queue.put((fn, args, kwargs))

    def _drain_ui_queue(self) -> None:
        deadline = time.perf_counter() + 0.03
        try:
            while time.perf_counter() < deadline:
                fn, args, kwargs = self._ui_queue.get_nowait()
                try:
                    fn(*args, **kwargs)
                except Exception as exc:  # keep the UI alive
                    self.log(f"[ui] {exc}")
        except queue.Empty:
            pass
        self.after(50, self._drain_ui_queue)

    def _on_job_event(self, job, ev) -> None:
        self.call_soon(self.pages["download"].on_job_event, job, ev)

    # ---------------------------------------------------------------- engine
    def get_engine(self) -> Engine | None:
        with self._engine_lock:
            if self._engine is None:
                self._engine = find_engine(self.config_store.get("engine"))
            return self._engine

    def reset_engine(self) -> None:
        with self._engine_lock:
            self._engine = None

    def downloads_active(self) -> bool:
        return self.pages["download"].has_active()

    # -------------------------------------------------------- drag and drop
    def register_drop(self, widget, callback) -> None:
        if not self.dnd_enabled:
            return

        def on_drop(event):
            try:
                paths = list(self.tk.splitlist(event.data))
            except Exception:
                paths = [event.data]
            callback(paths)
            return event.action

        def register(w):
            try:
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", on_drop)
            except Exception:
                pass
            for child in w.winfo_children():
                register(child)

        register(widget)

    # ----------------------------------------------------------- feedback
    def toast(self, text: str, color=OK) -> None:
        self.toast_label.configure(text=f"●  {text}", text_color=color)
        if self._toast_after:
            self.after_cancel(self._toast_after)
        self._toast_after = self.after(5000, lambda: self.toast_label.configure(text=""))

    def log(self, text: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{stamp}] {text}\n")
        # keep the log bounded
        lines = int(self.log_box.index("end-1c").split(".")[0])
        if lines > 3000:
            self.log_box.delete("1.0", f"{lines - 3000}.0")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    # ------------------------------------------------------------- closing
    def _on_close(self) -> None:
        if self.downloads_active():
            if not messagebox.askyesno(APP_NAME, "Masih ada download berjalan. Batalkan dan keluar?"):
                return
            self.pages["download"].cancel_all()
        self.destroy()
