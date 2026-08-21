import argparse
import os
import re
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk

# ---------- палитра (нативная, с голубым акцентом) ----------
BG = "#1e1e1e"
PANEL = "#2b2b2b"
PANEL_LIGHT = "#333333"
BORDER = "#3a3a3a"
TEXT_DIM = "#9a9a9a"
ACCENT = "#0f6cb6"
ACCENT_HOVER = "#2b7fc4"
GREEN = "#4caf50"
GREEN_DARK = "#357a38"
RED = "#e53935"

FORMATS = {
    "MP4": (".mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
                     "-level", "4.0", "-crf", "23", "-c:a", "aac", "-b:a", "128k",
                     "-ar", "48000", "-ac", "2", "-movflags", "+faststart"]),
    "AVI": (".avi", ["-c:v", "mpeg4", "-q:v", "4", "-c:a", "libmp3lame", "-b:a", "128k"]),
    "MOV": (".mov", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-c:a", "aac"]),
    "MKV": (".mkv", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-c:a", "aac"]),
}


def ffmpeg_path():
    d = os.path.dirname(os.path.abspath(sys.argv[0]))
    exe = os.path.join(d, "ffmpeg.exe")
    if os.path.exists(exe):
        return exe
    return "ffmpeg"


class ConverterApp(ctk.CTk):
    def __init__(self, file_path=None, to_format=None):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("Конвертер")
        self.geometry("440x560")
        self.minsize(420, 540)
        self.configure(fg_color=BG)
        self.resizable(False, False)

        self.input_path = None
        self.selected_format = "MP4"
        self.extension_buttons = {}
        self.busy = False
        self.progress_queue = queue.Queue()
        self.quick = bool(to_format)

        if self.quick and file_path and os.path.exists(file_path):
            self.input_path = file_path
            if to_format in FORMATS:
                self.selected_format = to_format
            self._start()
        else:
            self._build_home()
            if file_path and os.path.exists(file_path):
                self._set_file(file_path)

        self.after(100, self._poll_progress)

    # ---------- helpers ----------
    def _clear(self):
        for w in list(self.winfo_children()):
            w.destroy()

    # ---------- главный экран ----------
    def _build_home(self):
        self._clear()
        self.grid_columnconfigure(0, weight=1)

        # Заголовок
        ctk.CTkLabel(self, text="Конвертер", font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(24, 2))
        ctk.CTkLabel(self, text="Оригинал файла не изменяется — создаётся новый",
                     font=ctk.CTkFont(size=12), text_color=TEXT_DIM).pack(pady=(0, 16))

        # 1. Выбор файла
        file_card = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=6, border_width=1, border_color=BORDER)
        file_card.pack(fill="x", padx=28, pady=(0, 6))
        file_card.grid_columnconfigure(0, weight=1)

        self.file_name_var = tk.StringVar(value="Выберите файл")
        self.file_hint_var = tk.StringVar(value="MPG, MP4, AVI, MOV, MKV и другие")
        self.file_icon_var = tk.StringVar(value="Выберите файл")

        self.file_icon = ctk.CTkLabel(file_card, text="", width=40, height=40,
                                      corner_radius=4, fg_color=PANEL_LIGHT,
                                      font=ctk.CTkFont(size=13, weight="bold"),
                                      text_color="#c5d3f0")
        self.file_icon.grid(row=0, column=0, padx=10, pady=10, rowspan=2)
        ctk.CTkLabel(file_card, textvariable=self.file_name_var,
                     font=ctk.CTkFont(size=13, weight="bold"), anchor="w").grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=(10, 0))
        ctk.CTkLabel(file_card, textvariable=self.file_hint_var,
                     font=ctk.CTkFont(size=11), text_color=TEXT_DIM, anchor="w").grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=(0, 10))

        self.file_button = ctk.CTkButton(file_card, text="Выбрать файл", command=self._choose_file,
                                         font=ctk.CTkFont(size=12), corner_radius=4,
                                         fg_color=ACCENT, hover_color=ACCENT_HOVER, height=32, width=100)
        self.file_button.grid(row=0, column=2, rowspan=2, padx=(0, 10), pady=10)

        # 2. Формат
        ctk.CTkLabel(self, text="В какое расширение конвертировать?",
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=28, pady=(14, 8))

        ext_row = ctk.CTkFrame(self, fg_color="transparent")
        ext_row.pack(fill="x", padx=28)
        for i, fmt in enumerate(FORMATS):
            ext_row.grid_columnconfigure(i, weight=1)
            btn = ctk.CTkButton(ext_row, text=fmt, height=44, corner_radius=4,
                                font=ctk.CTkFont(size=13, weight="bold"),
                                fg_color=PANEL, hover_color=PANEL_LIGHT, border_width=1,
                                border_color=BORDER, text_color=TEXT_DIM,
                                command=lambda f=fmt: self._select_format(f))
            btn.grid(row=0, column=i, sticky="ew", padx=3)
            self.extension_buttons[fmt] = btn
        self._highlight_format()

        # 3. Старт
        self.start_button = ctk.CTkButton(self, text="Старт", height=48, corner_radius=4,
                                          font=ctk.CTkFont(size=15, weight="bold"),
                                          fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                          command=self._start)
        self.start_button.pack(fill="x", padx=28, pady=(20, 10))
        self.start_button.configure(state="disabled")

        ctk.CTkLabel(self, text="Новый файл появится рядом с оригиналом.\nГотовый файл не перезапишет старый.",
                     font=ctk.CTkFont(size=11), text_color=TEXT_DIM).pack(pady=(4, 0))

    def _highlight_format(self):
        for fmt, btn in self.extension_buttons.items():
            if fmt == self.selected_format:
                btn.configure(fg_color=ACCENT, hover_color=ACCENT_HOVER,
                              border_color=ACCENT, text_color="white")
            else:
                btn.configure(fg_color=PANEL, hover_color=PANEL_LIGHT,
                              border_color=BORDER, text_color=TEXT_DIM)

    def _select_format(self, fmt):
        self.selected_format = fmt
        self._highlight_format()

    def _set_file(self, path):
        self.input_path = path
        name = os.path.basename(path)
        ext = os.path.splitext(name)[1].lstrip(".").upper() or "FILE"
        self.file_icon_var.set("Выберите файл")
        self.file_icon.configure(text=ext[:4])
        self.file_name_var.set(name)
        folder = os.path.dirname(path)
        size = os.path.getsize(path) / (1024 * 1024)
        size_str = f"{size:.0f} МБ" if size >= 1 else f"{size * 1024:.0f} КБ"
        self.file_hint_var.set(f"{folder}\\ • {size_str}")
        self.start_button.configure(state="normal")
        input_ext = os.path.splitext(name)[1].lstrip(".")
        if input_ext and input_ext.upper() in (f[0].lstrip(".") for f in FORMATS.values()):
            match = [k for k, v in FORMATS.items() if v[0] == "." + input_ext.lower()]
            if match and match[0] != self.selected_format:
                self._select_format(match[0])

    def _choose_file(self):
        path = filedialog.askopenfilename(
            title="Выберите файл",
            filetypes=(("Видео", "*.mpg *.mpeg *.mp4 *.avi *.mov *.mkv *.wmv *.flv *.webm *.m4v"),
                       ("Все файлы", "*.*")))
        if not path:
            return
        self._set_file(path)

    # ---------- экран конвертации ----------
    def _build_progress(self, input_name, fmt_name):
        self._clear()
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text="Конвертируем…", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(24, 2))
        ctk.CTkLabel(self, text=f"{input_name} → {fmt_name}",
                     font=ctk.CTkFont(size=12), text_color=TEXT_DIM).pack(pady=(0, 16))

        card = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=4, border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=28, pady=(0, 16))

        self.progress_pct = ctk.CTkLabel(card, text="0%", font=ctk.CTkFont(size=20, weight="bold"))
        self.progress_pct.pack(pady=(14, 6))
        ctk.CTkLabel(card, text="Конвертация…", font=ctk.CTkFont(size=12), text_color=TEXT_DIM).pack(pady=(0, 8))

        self.progress_bar = ctk.CTkProgressBar(card, height=14, corner_radius=2,
                                               fg_color=PANEL_LIGHT, progress_color=ACCENT)
        self.progress_bar.pack(fill="x", padx=16)
        self.progress_bar.set(0)

        self.status_var = tk.StringVar(value="Подготовка…")
        ctk.CTkLabel(card, textvariable=self.status_var, font=ctk.CTkFont(size=11),
                     text_color=TEXT_DIM, wraplength=360).pack(fill="x", padx=16, pady=(10, 14))

        self.start_button = ctk.CTkButton(self, text="Подождите…", height=48, corner_radius=4,
                                          font=ctk.CTkFont(size=15, weight="bold"),
                                          fg_color=PANEL, hover_color=PANEL_LIGHT, state="disabled")
        self.start_button.pack(fill="x", padx=28, pady=(0, 10))
        ctk.CTkLabel(self, text="Не закрывайте окно, пока идёт конвертация",
                     font=ctk.CTkFont(size=11), text_color=TEXT_DIM).pack(pady=(4, 0))

    def _start(self):
        if self.busy or not self.input_path:
            return
        ext, codec = FORMATS[self.selected_format]

        input_path = self.input_path
        folder = os.path.dirname(input_path)
        base = os.path.splitext(os.path.basename(input_path))[0]
        out_path = os.path.join(folder, base + ext)
        n = 1
        while os.path.exists(out_path) and os.path.abspath(out_path) != os.path.abspath(input_path):
            out_path = os.path.join(folder, f"{base} ({n}){ext}")
            n += 1

        command = [ffmpeg_path(), "-hide_banner", "-y",
                   "-i", input_path, *codec, "-metadata", "title=", out_path]

        self._build_progress(os.path.basename(input_path), self.selected_format)
        self.busy = True

        def work():
            try:
                proc = subprocess.Popen(
                    command,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    universal_newlines=True,
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                total_sec = None
                for line in proc.stderr:
                    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", line)
                    if m and total_sec is None:
                        total_sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                    m = re.search(r"time=(\d+):(\d+):(\d+\.?\d*)", line)
                    if m and total_sec:
                        cur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                        pct = min(cur / total_sec, 1.0)
                        self.progress_queue.put(("progress", pct))
                    m = re.search(r"frame=\s*\d+\s+fps=\s*([\d.]+)\s.*?speed=\s*([\d.]+)x", line)
                    if m:
                        self.progress_queue.put(("status", f"fps: {m.group(1)}  •  скорость: {m.group(2)}x"))
                    m = re.search(r"size=\s*(\d+[\w.]*)", line)
                    if m and m.group(1).lower() not in ("n/a",):
                        self.progress_queue.put(("size", m.group(1)))
                proc.wait()
                ok = proc.returncode == 0
            except Exception as e:
                ok = False
                self.progress_queue.put(("error", str(e)))
            if ok:
                self.progress_queue.put(("done", out_path))
            else:
                self.progress_queue.put(("failed", None))
            self.busy = False

        threading.Thread(target=work, daemon=True).start()

    def _poll_progress(self):
        try:
            while True:
                kind, value = self.progress_queue.get_nowait()
                if kind == "progress" and hasattr(self, "progress_bar"):
                    self.progress_bar.set(value)
                    self.progress_pct.configure(text=f"{int(value * 100)}%")
                elif kind == "status":
                    self.status_var.set(f"Обработка… {value}")
                elif kind == "size":
                    self.status_var.set(f"Обработано: {value} • идёт конвертация…")
                elif kind == "error":
                    self._build_result(None, f"Ошибка: {value}")
                elif kind == "done":
                    self._build_result(value, None)
                elif kind == "failed":
                    self._build_result(None, "Во время конвертации произошла ошибка.")
        except queue.Empty:
            pass
        self.after(100, self._poll_progress)

    # ---------- экран результата ----------
    def _build_result(self, out_path, error_text=None):
        self._clear()
        self.grid_columnconfigure(0, weight=1)
        self.status_widgets = {}

        if error_text:
            ctk.CTkLabel(self, text="Не получилось", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(24, 2))
            ctk.CTkLabel(self, text=error_text, font=ctk.CTkFont(size=12), text_color=TEXT_DIM).pack(pady=(0, 16))
        else:
            ctk.CTkLabel(self, text="Готово!", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(24, 2))
            ctk.CTkLabel(self, text="Файл создан рядом с оригиналом",
                         font=ctk.CTkFont(size=12), text_color=TEXT_DIM).pack(pady=(0, 16))

            card = ctk.CTkFrame(self, fg_color="#263024", corner_radius=4, border_width=1, border_color=GREEN)
            card.pack(fill="x", padx=28, pady=(0, 16))

            try:
                size = os.path.getsize(out_path) / (1024 * 1024)
                size_text = f"{size:.0f} МБ"
            except OSError:
                size_text = ""

            main = ctk.CTkFrame(card, fg_color="transparent")
            main.pack(fill="x", pady=16, padx=8)
            ctk.CTkLabel(main, text=os.path.basename(out_path),
                         font=ctk.CTkFont(size=13, weight="bold"), anchor="center",
                         text_color="white", wraplength=340).pack(fill="x", pady=(0, 2))
            ctk.CTkLabel(main, text=size_text,
                         font=ctk.CTkFont(size=11), text_color=TEXT_DIM).pack(pady=(0, 12))
            ctk.CTkButton(main, text="Открыть", command=lambda: self._open_file(out_path),
                          font=ctk.CTkFont(size=12, weight="bold"), corner_radius=4,
                          fg_color=GREEN, hover_color=GREEN_DARK, height=32, width=120).pack()

            ctk.CTkLabel(card, text=f"Оригинал «{os.path.basename(self.input_path)}» не тронут",
                         font=ctk.CTkFont(size=11), text_color=TEXT_DIM).pack(pady=(0, 12))

        if self.quick:
            btn_text = "Закрыть" if not error_text else "Закрыть"
            ctk.CTkButton(self, text=btn_text, height=48, corner_radius=4,
                          font=ctk.CTkFont(size=15, weight="bold"),
                          fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self.destroy).pack(
                fill="x", padx=28, pady=(0, 10))
        else:
            btn_text = "Конвертировать ещё" if not error_text else "Попробовать снова"
            ctk.CTkButton(self, text=btn_text, height=48, corner_radius=4,
                          font=ctk.CTkFont(size=15, weight="bold"),
                          fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self._build_home).pack(
                fill="x", padx=28, pady=(0, 10))

    def _open_file(self, path):
        try:
            os.startfile(path)
        except Exception:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Конвертер видео")
    parser.add_argument("file", nargs="?", default=None, help="файл для конвертации")
    parser.add_argument("--to", dest="to", default=None,
                        choices=list(FORMATS.keys()) + [f.lower() for f in FORMATS],
                        metavar="FORMAT",
                        help="быстрый режим: MP4/AVI/MOV/MKV")
    args = parser.parse_args()

    to_format = args.to.upper() if args.to else None
    app = ConverterApp(file_path=args.file, to_format=to_format)
    app.mainloop()