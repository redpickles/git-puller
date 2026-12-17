"""Git Puller - batch `git pull` for selected project folders.

Single-file Tkinter app with no third-party dependencies.
The folder list is persisted in gitpuller_config.json next to this script.
"""

import json
import os
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

APP_VERSION = "0.1.0.6"
CONFIG_PATH = Path(__file__).resolve().parent / "gitpuller_config.json"

# Light, utility-style palette.
BG = "#f6f7f9"
PANEL = "#ffffff"
BORDER = "#d9dde3"
TEXT = "#24292f"
MUTED = "#6a737d"
ACCENT = "#1f6feb"
ACCENT_ACTIVE = "#1858c5"
GREEN = "#2e7d32"
RED = "#c62828"
LOG_BG = "#fbfbfd"

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_SMALL = ("Segoe UI", 9)
MONO = ("Consolas", 9)


def load_folders():
    """Read the persisted folder list; return [] on any problem."""
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    folders = data.get("folders") if isinstance(data, dict) else None
    if not isinstance(folders, list):
        return []
    return [str(f) for f in folders if isinstance(f, str) and f.strip()]


def save_folders(folders):
    CONFIG_PATH.write_text(
        json.dumps({"folders": folders}, indent=2) + "\n", encoding="utf-8"
    )


class GitPullerApp:
    """Main window: scrollable folder list, fixed Git Pull button, log area."""

    def __init__(self, root):
        self.root = root
        root.title(f"Git Puller {APP_VERSION}")
        root.configure(bg=BG)
        root.geometry("880x640")
        root.minsize(620, 420)

        self.folders = load_folders()
        self.rows = {}  # path -> {"var", "status", "frame"}
        self.pull_queue = queue.Queue()
        self.pulling = False

        self._build_ui()
        for path in self.folders:
            self._add_row(path)
        self._update_header_check()
        self._update_count()
        self._update_hint()
        self.root.after(50, self._drain_queue)

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        # Search row: very top, full width, with a "Search" placeholder.
        search_row = tk.Frame(self.root, bg=BG)
        search_row.pack(side="top", fill="x", padx=12, pady=(12, 6))
        self.search_var = tk.StringVar(value="Search")
        self._placeholder_active = True
        self.search_entry = tk.Entry(
            search_row, textvariable=self.search_var, bg=PANEL, fg=MUTED,
            relief="solid", bd=1, font=FONT,
        )
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.bind("<FocusIn>", self._search_focus_in)
        self.search_entry.bind("<FocusOut>", self._search_focus_out)
        self.search_entry.bind("<KeyRelease>", self._apply_filter)

        # Button row: Add on the left, Git Pull fixed at the top-right.
        top = tk.Frame(self.root, bg=BG)
        top.pack(side="top", fill="x", padx=12, pady=(0, 6))

        tk.Button(
            top, text="Add folder", command=self.add_folder,
            bg=PANEL, fg=TEXT, activebackground=BG,
            relief="flat", bd=0, highlightthickness=0,
            padx=14, pady=6, font=FONT, cursor="hand2",
        ).pack(side="left")

        self.pull_btn = tk.Button(
            top, text="Git Pull", command=self.start_pull,
            bg=ACCENT, fg="white", activebackground=ACCENT_ACTIVE,
            activeforeground="white", relief="flat", bd=0,
            highlightthickness=0, padx=22, pady=6,
            font=FONT_BOLD, cursor="hand2",
        )
        self.pull_btn.pack(side="right")

        self.count_label = tk.Label(top, text="", bg=BG, fg=MUTED, font=FONT)
        self.count_label.pack(side="right", padx=14)

        # Header row: Check All / Uncheck All toggle above the checkbox column.
        header = tk.Frame(self.root, bg=BG)
        header.pack(side="top", fill="x", padx=12, pady=(0, 4))
        self.all_var = tk.BooleanVar(value=False)
        self.all_check = tk.Checkbutton(
            header, variable=self.all_var, command=self.toggle_all,
            bg=BG, activebackground=BG, bd=0, highlightthickness=0,
            cursor="hand2",
        )
        self.all_check.pack(side="left")
        tk.Label(header, text="All", bg=BG, fg=TEXT, font=FONT).pack(side="left")

        # Scrollable folder list.
        mid = tk.Frame(
            self.root, bg=PANEL, highlightbackground=BORDER, highlightthickness=1
        )
        mid.pack(side="top", fill="both", expand=True, padx=12, pady=(0, 8))

        self.canvas = tk.Canvas(mid, bg=PANEL, highlightthickness=0, bd=0)
        vsb = tk.Scrollbar(mid, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.list_frame = tk.Frame(self.canvas, bg=PANEL)
        self._hint = tk.Label(
            self.list_frame,
            text='No folders yet - click "Add folder" to add projects.',
            bg=PANEL, fg=MUTED, font=FONT,
        )
        self._nomatch = tk.Label(
            self.list_frame,
            text="No folders match the search.",
            bg=PANEL, fg=MUTED, font=FONT,
        )
        self._list_window = self.canvas.create_window(
            (0, 0), window=self.list_frame, anchor="nw"
        )
        self.list_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self._list_window, width=e.width),
        )
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)

        # Console/log area below the list.
        self.log_frame = tk.Frame(
            self.root, bg=PANEL, highlightbackground=BORDER, highlightthickness=1
        )
        self.log_frame.pack(side="bottom", fill="x", padx=12, pady=(0, 12))
        self.log = tk.Text(
            self.log_frame, height=9, bg=LOG_BG, fg=TEXT, font=MONO,
            relief="flat", bd=0, state="disabled", wrap="word",
        )
        log_vsb = tk.Scrollbar(self.log_frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=log_vsb.set)
        log_vsb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=6)
        self.log.tag_configure("head", foreground=MUTED, font=("Consolas", 9, "bold"))
        self.log.tag_configure("ok", foreground=GREEN)
        self.log.tag_configure("err", foreground=RED)

    def _on_mousewheel(self, event):
        units = int(-event.delta / 120)
        if not units:
            return
        widget = self.log.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            if widget is self.log_frame:
                self.log.yview_scroll(units, "units")
                return
            widget = widget.master
        self.canvas.yview_scroll(units, "units")

    # ---------------------------------------------------- list management

    def _add_row(self, path):
        frame = tk.Frame(self.list_frame, bg=PANEL)
        frame.pack(fill="x", padx=8, pady=1)
        var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            frame, variable=var, command=self._on_row_toggle,
            bg=PANEL, activebackground=PANEL, bd=0, highlightthickness=0,
            cursor="hand2",
        ).pack(side="left", padx=(0, 8), pady=4)
        name = tk.Label(
            frame, text=path, bg=PANEL, fg=TEXT, font=FONT, anchor="w",
            cursor="hand2",
        )
        name.pack(side="left", fill="x", expand=True, pady=4)
        name.bind("<Button-1>", lambda e, p=path: self._toggle_row(p))
        status = tk.Label(frame, text="", bg=PANEL, fg=MUTED, font=FONT, anchor="e")
        status.pack(side="left", padx=(8, 6))
        icon_font = ("Segoe UI Emoji", 10)
        # Trash icon (rightmost) then open-folder icon to its left.
        tk.Button(
            frame, text="\U0001F5D1", command=lambda p=path: self.remove_folder(p),
            bg=PANEL, fg=MUTED, activebackground=BG, relief="flat", bd=0,
            highlightthickness=0, font=icon_font, cursor="hand2",
        ).pack(side="right", padx=(0, 6))
        tk.Button(
            frame, text="\U0001F4C2", command=lambda p=path: self.open_folder(p),
            bg=PANEL, fg=MUTED, activebackground=BG, relief="flat", bd=0,
            highlightthickness=0, font=icon_font, cursor="hand2",
        ).pack(side="right", padx=(0, 2))
        self.rows[path] = {"var": var, "status": status, "frame": frame}

    def add_folder(self):
        path = filedialog.askdirectory(title="Select project folder", parent=self.root)
        if not path:
            return
        path = str(Path(path))
        if path in self.rows:
            self._log(f"Folder already in the list: {path}", "head")
            return
        self.folders.append(path)
        save_folders(self.folders)
        self._add_row(path)
        self._update_header_check()
        self._update_count()
        self._update_hint()

    def remove_folder(self, path):
        if not messagebox.askyesno(
            "Remove folder",
            f"Remove from the list?\n\n{path}\n\n"
            "(The folder and its files are not deleted.)",
        ):
            return
        row = self.rows.pop(path, None)
        if row is None:
            return
        row["frame"].destroy()
        if path in self.folders:
            self.folders.remove(path)
        save_folders(self.folders)
        self._update_header_check()
        self._update_count()
        self._update_hint()

    def open_folder(self, path):
        try:
            os.startfile(path)
        except OSError as exc:
            self._log(f"Could not open folder: {path} ({exc})", "err")

    def toggle_all(self):
        value = self.all_var.get()
        for row in self.rows.values():
            row["var"].set(value)
        self._update_count()

    def _toggle_row(self, path):
        row = self.rows.get(path)
        if row is None:
            return
        row["var"].set(not row["var"].get())
        self._on_row_toggle()

    def _on_row_toggle(self):
        self._update_header_check()
        self._update_count()

    def _update_header_check(self):
        states = [row["var"].get() for row in self.rows.values()]
        self.all_var.set(bool(states) and all(states))

    def _update_count(self):
        total = len(self.rows)
        checked = sum(1 for row in self.rows.values() if row["var"].get())
        self.count_label.configure(text=f"{checked} of {total} selected")

    def _search_focus_in(self, event):
        if self._placeholder_active:
            self._placeholder_active = False
            self.search_var.set("")
            self.search_entry.configure(fg=TEXT)

    def _search_focus_out(self, event):
        if not self.search_var.get().strip():
            self._placeholder_active = True
            self.search_var.set("Search")
            self.search_entry.configure(fg=MUTED)
            self._apply_filter()

    def _apply_filter(self, event=None):
        """Show only rows whose path contains the search text (case-insensitive)."""
        query = "" if self._placeholder_active else self.search_var.get().strip().lower()
        visible = 0
        for path, row in self.rows.items():
            if query in path.lower():
                row["frame"].pack(fill="x", padx=8, pady=1)
                visible += 1
            else:
                row["frame"].pack_forget()
        if query and visible == 0 and self.rows:
            self._nomatch.pack(in_=self.list_frame, padx=8, pady=6)
        else:
            self._nomatch.pack_forget()

    def _update_hint(self):
        if self.rows:
            self._hint.pack_forget()
        elif not self._hint.winfo_ismapped():
            self._hint.pack(in_=self.list_frame, padx=8, pady=6)

    # ------------------------------------------------------------- log UI

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _log(self, text, tag=""):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _set_status(self, path, text, color):
        row = self.rows.get(path)
        if row is not None:
            row["status"].configure(text=text, fg=color)

    # --------------------------------------------------------- pull logic

    def start_pull(self):
        if self.pulling:
            return
        selected = [
            p for p in self.folders if p in self.rows and self.rows[p]["var"].get()
        ]
        if not selected:
            self._log("Nothing selected.", "head")
            return
        self.pulling = True
        self.pull_btn.configure(text="Pulling...", state="disabled", bg=MUTED)
        self._clear_log()
        for path in selected:
            self._set_status(path, "", MUTED)
        threading.Thread(target=self._pull_worker, args=(selected,), daemon=True).start()

    def _pull_worker(self, paths):
        """Runs in a background thread; communicates only via the queue."""
        pulled = skipped = failed = 0
        for path in paths:
            self.pull_queue.put(("log", f"=== {path} ===", "head"))
            if not (Path(path) / ".git").is_dir():
                self.pull_queue.put(("status", path, "No git detected", MUTED))
                self.pull_queue.put(("log", "No git detected - skipped.", ""))
                skipped += 1
                continue
            try:
                proc = subprocess.Popen(
                    ["git", "pull"], cwd=path,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                )
            except OSError as exc:
                self.pull_queue.put(("status", path, f"git failed to start", RED))
                self.pull_queue.put(("log", str(exc), "err"))
                failed += 1
                continue
            output = []
            for line in proc.stdout:
                self.pull_queue.put(("log", line.rstrip(), ""))
                output.append(line)
            code = proc.wait()
            if code == 0:
                if "already up to date" in "".join(output).lower():
                    self.pull_queue.put(
                        ("status", path, "\u2713 Already up to date", GREEN)
                    )
                else:
                    self.pull_queue.put(("status", path, "\u2713 Updated", GREEN))
                pulled += 1
            else:
                self.pull_queue.put(("status", path, f"\u2717 Failed (exit {code})", RED))
                failed += 1
        self.pull_queue.put(
            ("log", f"Done: {pulled} pulled, {skipped} skipped, {failed} failed.", "head")
        )
        self.pull_queue.put(("done",))

    def _drain_queue(self):
        """UI-thread pump: applies worker messages and reschedules itself."""
        try:
            while True:
                msg = self.pull_queue.get_nowait()
                if msg[0] == "log":
                    self._log(msg[1], msg[2])
                elif msg[0] == "status":
                    self._set_status(msg[1], msg[2], msg[3])
                elif msg[0] == "done":
                    self.pulling = False
                    self.pull_btn.configure(
                        text="Git Pull", state="normal", bg=ACCENT
                    )
        except queue.Empty:
            pass
        self.root.after(50, self._drain_queue)


def main():
    root = tk.Tk()
    GitPullerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()