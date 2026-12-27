#!/usr/bin/env python3
"""Fusion180 management GUI.

Thin wrapper over the existing Fusion180 scripts. All logic stays in
launch-fusion.sh / update.sh / diagnose.sh; this window only calls them
and reads the same config files the launcher reads:

  ~/.config/fusion180/repo_dir    Fusion180 repository location
  ~/.config/fusion180/proton      pinned GE-Proton name (optional)
  ~/.config/fusion180/proton_dir  GE-Proton install dir (optional)

"""

import configparser
import os
import queue
import re
import subprocess
import threading
import tkinter as tk
import tkinter.filedialog
import tkinter.messagebox
from pathlib import Path
from tkinter import ttk

HOME = Path.home()
CONF_DIR = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "fusion180"
PREFIX = HOME / ".fusion180"

# --- adjustable constants -------------------------------------------------
THEME = "clam"            # ttk theme: clam / alt / default / classic
WINDOW_WIDTH = 560
WINDOW_MAX_HEIGHT = 760
CARD_PADX = 8
CARD_PADY = (10, 0)
INNER_PADX = 12
LOG_HEIGHT = 7            # log lines visible
DANGER_FG = "#c0392b"     # Terminate button text color


def _rgb(text):
    parts = [int(p) for p in text.split(",")[:3]]
    if len(parts) != 3:
        raise ValueError(text)
    return "#{:02x}{:02x}{:02x}".format(*parts)


def _shade(hex_color, factor):
    """Lighten (factor>1) or darken (factor<1) a #rrggbb color."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    if factor > 1:
        r, g, b = (min(255, int(c + (255 - c) * (factor - 1))) for c in (r, g, b))
    else:
        r, g, b = (int(c * factor) for c in (r, g, b))
    return "#{:02x}{:02x}{:02x}".format(r, g, b)


def kde_settings():
    """Read the KDE color scheme + font from kdeglobals.

    Returns (colors, font_family, font_size) or None when unavailable.
    Same source the CustomTkinter edition reads, so the window follows
    the KDE scheme (light or dark) without any extra dependency.
    """
    kdeglobals = HOME / ".config" / "kdeglobals"
    if not kdeglobals.is_file():
        return None
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(kdeglobals)

        def color(section, key):
            return _rgb(parser.get(section, key))

        colors = {
            "window_bg": color("Colors:Window", "BackgroundNormal"),
            "window_fg": color("Colors:Window", "ForegroundNormal"),
            "button_bg": color("Colors:Button", "BackgroundNormal"),
            "button_fg": color("Colors:Button", "ForegroundNormal"),
            "view_bg": color("Colors:View", "BackgroundNormal"),
            "view_fg": color("Colors:View", "ForegroundNormal"),
            "selection_bg": color("Colors:Selection", "BackgroundNormal"),
            "selection_fg": color("Colors:Selection", "ForegroundNormal"),
        }
        font = parser.get("General", "font", fallback="Noto Sans,10")
        family = font.split(",")[0].strip() or "Noto Sans"
        try:
            size = int(float(font.split(",")[1]))
        except (IndexError, ValueError):
            size = 10
        return colors, family, size
    except (configparser.Error, ValueError):
        return None


def read_text(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def repo_dir():
    repo = read_text(CONF_DIR / "repo_dir")
    return Path(repo) if repo else None


def proton_home():
    custom = read_text(CONF_DIR / "proton_dir")
    return Path(custom) if custom else PREFIX / "protons"


def installed_protons():
    home = proton_home()
    if not home.is_dir():
        return []
    return sorted(
        (p.name for p in home.iterdir() if p.is_dir() and p.name.startswith("GE-Proton")),
        key=lambda n: [int(t) if t.isdigit() else t for t in n.replace("-", " ").split()],
    )


def proton_executable():
    """Resolve the GE-Proton the launcher would use (pin, else newest)."""
    protons = installed_protons()
    if not protons:
        return None
    pin = read_text(CONF_DIR / "proton")
    chosen = pin if pin in protons else protons[-1]
    exe = proton_home() / chosen / "proton"
    return exe if exe.is_file() else None


def proton_env():
    env = dict(os.environ)
    env["STEAM_COMPAT_DATA_PATH"] = str(PREFIX)
    env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(PREFIX)
    return env


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Fusion180 Toolbox")
        height = min(WINDOW_MAX_HEIGHT, self.winfo_screenheight() - 140)
        self.geometry(f"{WINDOW_WIDTH}x{height}")
        self.minsize(480, 480)

        self.log_queue = queue.Queue()
        self.callback_queue = queue.Queue()
        self._kde_settings = None
        self._apply_theme()

        self._build_update()
        self._build_proton()
        self._build_diagnose()
        self._build_tools()
        self._build_log()

        self.after(100, self._drain_log)
        self.after(3000, self._follow_system_theme)
        self.after(300, self._check_update_async)

    # --- theme ------------------------------------------------------------

    def _apply_theme(self):
        """ttk clam theme recolored from kdeglobals (if present)."""
        style = ttk.Style(self)
        if THEME in style.theme_names():
            style.theme_use(THEME)
        settings = kde_settings()
        self._kde_settings = settings
        if settings is None:
            return
        c, family, size = settings
        font = (family, size)
        # Dark scheme? Judge by window background luminance.
        r, g, b = (int(c["window_bg"][i:i + 2], 16) for i in (1, 3, 5))
        dark = (0.299 * r + 0.587 * g + 0.114 * b) / 255 < 0.5
        hover = _shade(c["button_bg"], 1.25 if dark else 0.92)
        disabled = _shade(c["window_fg"], 0.55 if dark else 1.6)
        self.configure(background=c["window_bg"])
        style.configure(".", background=c["window_bg"],
                        foreground=c["window_fg"], font=font)
        style.configure("TButton", background=c["button_bg"],
                        foreground=c["button_fg"], padding=(8, 5))
        style.map("TButton",
                  background=[("active", hover), ("disabled", c["window_bg"])],
                  foreground=[("disabled", disabled)])
        style.configure("Danger.TButton", foreground=DANGER_FG)
        style.map("Danger.TButton", foreground=[("active", DANGER_FG),
                                                ("disabled", disabled)])
        style.configure("TLabelframe", background=c["window_bg"],
                        foreground=c["window_fg"])
        style.configure("TLabelframe.Label", background=c["window_bg"],
                        foreground=c["window_fg"], font=(family, size, "bold"))
        style.configure("Heading.TLabel", background=c["window_bg"],
                        foreground=c["window_fg"], font=(family, size, "bold"))
        style.configure("TLabel", background=c["window_bg"],
                        foreground=c["window_fg"])
        style.configure("Gray.TLabel", foreground=disabled)
        style.configure("TCombobox", fieldbackground=c["view_bg"],
                        background=c["button_bg"], foreground=c["view_fg"],
                        selectbackground=c["selection_bg"],
                        selectforeground=c["selection_fg"], padding=4)
        style.map("TCombobox",
                  fieldbackground=[("readonly", c["view_bg"])],
                  foreground=[("readonly", c["view_fg"])])
        style.configure("TScrollbar", background=c["button_bg"],
                        troughcolor=c["window_bg"])
        self._log_colors = (c["view_bg"], c["view_fg"])

    def _follow_system_theme(self):
        """Re-apply colors/font when the KDE theme changes."""
        if kde_settings() != self._kde_settings:
            self._apply_theme()
            if hasattr(self, "log_box") and hasattr(self, "_log_colors"):
                bg, fg = self._log_colors
                self.log_box.configure(background=bg, foreground=fg)
            self.log("Theme updated\n")
        self.after(3000, self._follow_system_theme)

    # --- layout -----------------------------------------------------------

    def _frame(self, title):
        ttk.Label(self, text=title, style="Heading.TLabel").pack(
            fill="x", padx=CARD_PADX, pady=(14, 2))
        frame = ttk.Frame(self)
        frame.pack(fill="x", padx=CARD_PADX)
        frame.grid_columnconfigure(0, weight=1)
        return frame

    def _build_update(self):
        frame = self._frame("Updates")
        self.update_label = ttk.Label(frame, text="Checking...")
        self.update_label.grid(row=0, column=0, padx=INNER_PADX,
                               pady=(6, 4), sticky="ew")
        self.update_button = ttk.Button(
            frame, text="Update now", state="disabled",
            command=self._run_update)
        self.update_button.grid(row=1, column=0, padx=INNER_PADX,
                                pady=(0, 10), sticky="ew")

    def _build_proton(self):
        frame = self._frame("GE-Proton")
        protons = installed_protons()
        pin = read_text(CONF_DIR / "proton")
        values = ["(newest installed)"] + list(reversed(protons))
        self.proton_var = tk.StringVar(
            value=pin if pin in protons else "(newest installed)")
        self.proton_menu = ttk.Combobox(
            frame, values=values, textvariable=self.proton_var,
            state="readonly")
        self.proton_menu.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._pin_proton(self.proton_var.get()))
        self.proton_menu.grid(row=0, column=0, padx=INNER_PADX,
                              pady=(6, 4), sticky="ew")
        note = f"{len(protons)} installed in {proton_home()}" if protons else \
            f"None found in {proton_home()} — run ./deps.sh"
        ttk.Label(frame, text=note, style="Gray.TLabel").grid(
            row=1, column=0, padx=INNER_PADX, pady=(0, 10), sticky="ew")

    def _build_diagnose(self):
        frame = self._frame("Diagnose")
        frame.grid_columnconfigure(1, weight=1)
        ttk.Button(frame, text="Run diagnose.sh",
                   command=self._run_diagnose).grid(
            row=0, column=0, padx=(INNER_PADX, 6), pady=(6, 10), sticky="ew")
        self.report_path = None
        self.report_button = ttk.Button(
            frame, text="Open report folder", state="disabled",
            command=self._open_report_folder)
        self.report_button.grid(row=0, column=1, padx=(6, INNER_PADX),
                                pady=(6, 10), sticky="ew")

    def _build_tools(self):
        frame = self._frame("Tools")
        for col in range(3):
            frame.grid_columnconfigure(col, weight=1)
        ttk.Button(frame, text="Terminate Fusion", style="Danger.TButton",
                   command=self._terminate).grid(
            row=0, column=0, padx=(INNER_PADX, 6), pady=(6, 10), sticky="ew")
        ttk.Button(frame, text="Install plugin...",
                   command=self._install_plugin).grid(
            row=0, column=1, padx=6, pady=(6, 10), sticky="ew")
        ttk.Button(frame, text="Open winecfg",
                   command=self._open_winecfg).grid(
            row=0, column=2, padx=(6, INNER_PADX), pady=(6, 10), sticky="ew")

    def _build_log(self):
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=CARD_PADX, pady=CARD_PADY)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        bg, fg = getattr(self, "_log_colors", ("white", "black"))
        self.log_box = tk.Text(frame, height=LOG_HEIGHT, wrap="word",
                               font=("monospace", 10),
                               background=bg, foreground=fg,
                               relief="flat", borderwidth=1)
        self.log_box.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical",
                               command=self.log_box.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.log_box.configure(yscrollcommand=scroll.set, state="disabled")

    # --- actions ----------------------------------------------------------

    def log(self, text):
        self.log_queue.put(text)

    def _post(self, fn):
        """Run fn on the main thread. Worker threads must use this
        instead of self.after(), which is not thread-safe in Tk."""
        self.callback_queue.put(fn)

    def _drain_log(self):
        try:
            while True:
                text = re.sub(r"\x1b\[[0-9;]*m", "", self.log_queue.get_nowait())
                self.log_box.configure(state="normal")
                self.log_box.insert("end", text)
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
        except queue.Empty:
            pass
        try:
            while True:
                self.callback_queue.get_nowait()()
        except queue.Empty:
            pass
        self.after(100, self._drain_log)

    def _run_streaming(self, argv, cwd=None, env=None, on_done=None):
        def worker():
            self.log(f"$ {' '.join(argv)}\n")
            captured = []
            try:
                proc = subprocess.Popen(
                    argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True,
                )
                for line in proc.stdout:
                    captured.append(line)
                    self.log(line)
                proc.wait()
                self.log(f"[exit {proc.returncode}]\n")
            except OSError as exc:
                self.log(f"Failed to run: {exc}\n")
            if on_done is not None:
                self._post(lambda: on_done("".join(captured)))
        threading.Thread(target=worker, daemon=True).start()

    def _check_update_async(self):
        def worker():
            repo = repo_dir()
            if repo is None or not (repo / ".git").is_dir():
                self._post(lambda: self.update_label.configure(
                    text="Repository location unknown (run ./update.sh once)"))
                return
            try:
                subprocess.run(["git", "-C", str(repo), "fetch", "--quiet", "origin"],
                               timeout=15, check=False)
                branch = subprocess.run(
                    ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "origin/HEAD"],
                    capture_output=True, text=True, timeout=10,
                ).stdout.strip() or "origin/main"
                behind = subprocess.run(
                    ["git", "-C", str(repo), "rev-list", "--count", f"HEAD..{branch}"],
                    capture_output=True, text=True, timeout=10,
                ).stdout.strip()
                behind = int(behind) if behind.isdigit() else 0
            except (OSError, subprocess.TimeoutExpired):
                self._post(lambda: self.update_label.configure(
                    text="Update check failed (offline?)"))
                return
            if behind > 0:
                self._post(lambda: (
                    self.update_label.configure(
                        text=f"Update available: {behind} new commit(s)"),
                    self.update_button.configure(state="normal"),
                ))
            else:
                self._post(lambda: self.update_label.configure(text="Up to date"))
        threading.Thread(target=worker, daemon=True).start()

    def _run_update(self):
        repo = repo_dir()
        if repo is None:
            return
        self.update_button.configure(state="disabled")
        env = dict(os.environ, FUSION180_ASSUME_YES="1")
        self._run_streaming(["./update.sh"], cwd=str(repo), env=env)

    def _pin_proton(self, choice):
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        pin_file = CONF_DIR / "proton"
        if choice == "(newest installed)":
            pin_file.unlink(missing_ok=True)
            self.log("GE-Proton pin cleared (newest installed will be used)\n")
        else:
            pin_file.write_text(choice + "\n")
            self.log(f"GE-Proton pinned to {choice}\n")

    def _run_diagnose(self):
        repo = repo_dir()
        script = (repo / "diagnose.sh") if repo else None
        if script is None or not script.is_file():
            self.log("diagnose.sh not found (repository location unknown)\n")
            return
        self.report_button.configure(state="disabled")
        self.report_path = None

        def find_report(output):
            for line in output.splitlines():
                prefix = "Doctor report written: "
                if line.startswith(prefix):
                    report = Path(line[len(prefix):].strip())
                    if report.is_file():
                        self.report_path = report
                        self.log(f"Report: {report}\n")
                        self.report_button.configure(state="normal")
                        return
            self.log("diagnose.sh finished but no report file was "
                     "reported; see the log above\n")

        self._run_streaming(["./diagnose.sh"], cwd=str(repo),
                            on_done=find_report)

    def _open_report_folder(self):
        folder = self.report_path.parent if self.report_path else HOME
        self._open_folder(folder)

    def _terminate(self):
        if not tkinter.messagebox.askyesno(
                "Terminate Fusion",
                "Force-quit Fusion and everything in its Wine prefix?\n"
                "Unsaved work will be lost."):
            return
        proton = proton_executable()
        wineserver = proton.parent / "files" / "bin" / "wineserver" if proton else None
        if wineserver and wineserver.is_file():
            env = dict(os.environ, WINEPREFIX=str(PREFIX / "pfx"))
            result = subprocess.run([str(wineserver), "-k"], env=env,
                                    capture_output=True, text=True)
            self.log(f"wineserver -k: exit {result.returncode}\n")
        else:
            self.log("wineserver not found; falling back to pkill\n")
        for pattern in ("Fusion360.exe", "AcCoreConsole.exe", "msedgewebview2.exe",
                        "fusion-window-fix.py"):
            subprocess.run(["pkill", "-f", pattern], capture_output=True)
        self.log("Fusion terminated\n")

    def _install_plugin(self):
        path = tkinter.filedialog.askopenfilename(
            title="Choose a plugin installer",
            filetypes=[("Windows installers", "*.exe *.msi"), ("All files", "*.*")],
        )
        if path:
            self._install_plugin_path(path)

    def _install_plugin_path(self, path):
        proton = proton_executable()
        if proton is None:
            self.log("GE-Proton not found; run ./deps.sh first\n")
            return
        if path.lower().endswith(".msi"):
            win_path = "Z:" + path.replace("/", "\\")
            argv = [str(proton), "run", "msiexec", "/i", win_path]
        else:
            argv = [str(proton), "run", path]
        self.log(f"Installing plugin: {path}\n")
        self._run_streaming(argv, env=proton_env())

    def _open_winecfg(self):
        proton = proton_executable()
        if proton is None:
            self.log("GE-Proton not found; run ./deps.sh first\n")
            return
        subprocess.Popen([str(proton), "run", "winecfg"], env=proton_env(),
                         start_new_session=True)
        self.log("winecfg opened\n")

    def _open_folder(self, path):
        if path is None or not Path(path).is_dir():
            self.log(f"Folder not found: {path}\n")
            return
        subprocess.Popen(["xdg-open", str(path)])


if __name__ == "__main__":
    App().mainloop()
