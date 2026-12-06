"""Soundbank Editor - window."""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .core import Options, run

BG = "#1b1b1d"
FG = "#e8e8e8"
ACCENT = "#ff7a1a"


class App:
    def __init__(self, root):
        self.root = root
        root.title(f"Soundbank Editor {__version__}")
        root.configure(bg=BG)
        root.minsize(640, 480)
        self.q = queue.Queue()
        self.stop = threading.Event()
        self.worker = None

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG)
        style.configure("Title.TLabel", background=BG, foreground=ACCENT, font=("Segoe UI", 14, "bold"))
        style.configure("TCheckbutton", background=BG, foreground=FG)
        style.map("TCheckbutton", background=[("active", BG)])
        style.configure("TButton", padding=6)
        style.configure("Accent.TButton", background=ACCENT, foreground="#000", padding=8)
        style.configure("Horizontal.TProgressbar", background=ACCENT)

        f = ttk.Frame(root, padding=14)
        f.pack(fill="both", expand=True)
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="SOUNDBANK EDITOR  ·  ANKS Labs", style="Title.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text="Sorts and renames your loops and one-shots. Your original files are never changed.").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))

        self.in_var = tk.StringVar()
        self.out_var = tk.StringVar()
        ttk.Label(f, text="Input folder").grid(row=2, column=0, sticky="w")
        ttk.Entry(f, textvariable=self.in_var).grid(row=2, column=1, sticky="ew", padx=6)
        ttk.Button(f, text="Browse...", command=self.pick_in).grid(row=2, column=2)
        ttk.Label(f, text="Output folder").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Entry(f, textvariable=self.out_var).grid(row=3, column=1, sticky="ew", padx=6)
        ttk.Button(f, text="Browse...", command=self.pick_out).grid(row=3, column=2)

        self.ai = tk.BooleanVar(value=True)
        self.key = tk.BooleanVar(value=True)
        self.dup = tk.BooleanVar(value=True)
        opts = ttk.Frame(f)
        opts.grid(row=4, column=0, columnspan=3, sticky="w", pady=8)
        ttk.Checkbutton(opts, text="Listen to sounds (AI) when the name says nothing", variable=self.ai).pack(anchor="w")
        ttk.Checkbutton(opts, text="Add the key to melodic sounds", variable=self.key).pack(anchor="w")
        ttk.Checkbutton(opts, text="Skip exact duplicates", variable=self.dup).pack(anchor="w")

        btns = ttk.Frame(f)
        btns.grid(row=5, column=0, columnspan=3, sticky="ew")
        self.start_btn = ttk.Button(btns, text="SORT", style="Accent.TButton", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(btns, text="Stop", command=self.stop.set, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        self.open_btn = ttk.Button(btns, text="Open output folder", command=self.open_out, state="disabled")
        self.open_btn.pack(side="right")

        self.pb = ttk.Progressbar(f, mode="determinate")
        self.pb.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(10, 2))
        self.status = ttk.Label(f, text="Ready.")
        self.status.grid(row=7, column=0, columnspan=3, sticky="w")

        self.log = tk.Text(f, height=12, bg="#111113", fg=FG, insertbackground=FG, relief="flat", wrap="word")
        self.log.grid(row=8, column=0, columnspan=3, sticky="nsew", pady=(8, 0))
        f.rowconfigure(8, weight=1)
        self.root.after(100, self.poll)

    def pick_in(self):
        d = filedialog.askdirectory(title="Folder with your samples")
        if d:
            self.in_var.set(d)

    def pick_out(self):
        d = filedialog.askdirectory(title="Where to put the sorted sounds")
        if d:
            self.out_var.set(d)

    def write(self, msg):
        self.log.insert("end", msg + "\n")
        self.log.see("end")

    def start(self):
        src, dst = self.in_var.get().strip(), self.out_var.get().strip()
        if not src or not os.path.isdir(src):
            messagebox.showwarning("Soundbank Editor", "Choose an input folder.")
            return
        if not dst:
            messagebox.showwarning("Soundbank Editor", "Choose an output folder.")
            return
        if os.path.abspath(src) == os.path.abspath(dst):
            messagebox.showwarning("Soundbank Editor", "Input and output must be different folders.")
            return
        self.stop.clear()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.open_btn.config(state="disabled")
        self.log.delete("1.0", "end")
        opts = Options(use_ai=self.ai.get(), detect_key=self.key.get(), skip_duplicates=self.dup.get())
        self.worker = threading.Thread(target=self.work, args=(src, dst, opts), daemon=True)
        self.worker.start()

    def work(self, src, dst, opts):
        try:
            s = run(src, dst, opts,
                    progress=lambda i, n, m: self.q.put(("progress", i, n, m)),
                    log=lambda m: self.q.put(("log", m)),
                    stop=self.stop)
            self.q.put(("done", s))
        except Exception as e:
            self.q.put(("fail", str(e)))

    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "progress":
                    _, i, n, m = msg
                    self.pb.config(maximum=max(n, 1), value=i)
                    self.status.config(text=f"{i} / {n}   {m}")
                elif kind == "log":
                    self.write(msg[1])
                elif kind in ("done", "fail"):
                    self.start_btn.config(state="normal")
                    self.stop_btn.config(state="disabled")
                    self.open_btn.config(state="normal")
                    if kind == "fail":
                        self.status.config(text="Error.")
                        self.write("Error: " + msg[1])
                    else:
                        s = msg[1]
                        self.status.config(text="Done.")
                        self.write(f"\nDone: {s.sorted} sorted, {s.to_check} in 'To Check', "
                                   f"{s.duplicates} duplicates skipped, {s.errors} errors.")
                        for k in sorted(s.per_folder):
                            self.write(f"  {k}: {s.per_folder[k]}")
                        self.write("Full list (old name -> new name): _Soundbank_Editor_report.csv")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def open_out(self):
        d = self.out_var.get()
        if not os.path.isdir(d):
            return
        if sys.platform.startswith("win"):
            os.startfile(d)  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", d])
        else:
            subprocess.Popen(["xdg-open", d])


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()
