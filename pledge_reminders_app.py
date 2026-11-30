"""Windows desktop front end for pledge reminder generation."""

import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable, Protocol, cast

from tkinterdnd2 import COPY, DND_FILES, REFUSE_DROP, TkinterDnD

from generate_pledge_reminders import generate_batch, load_rows, find_asset


BG = "#F4F6FA"
WHITE = "#FFFFFF"
INK = "#17233B"
MUTED = "#607089"
LINE = "#DDE3EC"
BLUE = "#2459D3"
PALE_BLUE = "#EEF4FF"


class DropTarget(Protocol):
    """Methods tkinterdnd2 adds to every Tkinter widget at import time."""

    def drop_target_register(self, *dndtypes: str) -> None: ...

    def dnd_bind(self, sequence: str, callback: Callable[..., object]) -> object: ...


class ReminderApp:
    def __init__(self, root: TkinterDnD.Tk):
        self.root = root
        root.title("Pledge Reminders")
        root.geometry("900x760")
        root.minsize(720, 600)
        root.configure(bg=BG)

        self.csv_var = tk.StringVar()
        self.save_var = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.file_var = tk.StringVar(value="No CSV selected")
        self.details_var = tk.StringVar(value="Choose a donor CSV to check its records and signature images.")
        self.status_var = tk.StringVar(value="Ready to begin")
        self.last_output: Path | None = None
        self.refresh_job: str | None = None

        canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar = tk.Scrollbar(root, orient="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=scrollbar.set)
        outer = tk.Frame(canvas, bg=BG, padx=36, pady=30)
        canvas_window = canvas.create_window((0, 0), window=outer, anchor="nw")
        outer.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(canvas_window, width=event.width))
        canvas.bind_all("<MouseWheel>", lambda event: canvas.yview_scroll(-int(event.delta / 120), "units"))
        outer.columnconfigure(0, weight=1)

        tk.Label(outer, text="PLEDGE OPERATIONS", bg=BG, fg=BLUE,
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(outer, text="Create pledge reminders", bg=BG, fg=INK,
                 font=("Segoe UI", 23, "bold")).grid(row=1, column=0, sticky="w", pady=(5, 3))
        tk.Label(outer, text="Select a donor file, choose where to save, then generate your PDFs.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 11)).grid(row=2, column=0, sticky="w", pady=(0, 22))

        upload = self.card(outer, 3)
        self.section_heading(upload, "01", "Donor file", "CSV file with the donor records to process")
        self.drop_zone = tk.Frame(upload, bg=PALE_BLUE, highlightbackground="#A9BDEB",
                                  highlightthickness=1, cursor="hand2")
        self.drop_zone.pack(fill="x", padx=22, pady=(3, 14), ipady=13)
        drop_title = tk.Label(self.drop_zone, text="Drop your donor CSV here", bg=PALE_BLUE,
                              fg=INK, font=("Segoe UI", 13, "bold"), cursor="hand2")
        drop_title.pack(pady=(3, 3))
        drop_hint = tk.Label(self.drop_zone, text="or click to browse your computer", bg=PALE_BLUE,
                             fg=BLUE, font=("Segoe UI", 10, "underline"), cursor="hand2")
        drop_hint.pack()
        for widget in (self.drop_zone, drop_title, drop_hint):
            widget.bind("<Button-1>", lambda _event: self.choose_csv())
            drop_target = cast(DropTarget, widget)
            drop_target.drop_target_register(DND_FILES)
            drop_target.dnd_bind("<<Drop>>", self.on_drop)
            drop_target.dnd_bind("<<DropEnter>>", self.drag_enter)
            drop_target.dnd_bind("<<DropLeave>>", self.drag_leave)

        file_row = tk.Frame(upload, bg=WHITE)
        file_row.pack(fill="x", padx=22, pady=(0, 20))
        tk.Label(file_row, text="SELECTED FILE", bg=WHITE, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(file_row, textvariable=self.file_var, bg=WHITE, fg=INK,
                 font=("Segoe UI", 10), anchor="w", justify="left",
                 wraplength=740).pack(fill="x", pady=(4, 0))

        output = self.card(outer, 4)
        self.section_heading(output, "02", "Save location", "A new dated folder will be created here for each batch")
        path_row = tk.Frame(output, bg=WHITE)
        path_row.pack(fill="x", padx=22, pady=(0, 20))
        path_row.columnconfigure(0, weight=1)
        tk.Entry(path_row, textvariable=self.save_var, bg="#FAFBFD", fg=INK,
                 relief="flat", highlightthickness=1, highlightbackground=LINE,
                 highlightcolor=BLUE, font=("Segoe UI", 10)).grid(row=0, column=0, sticky="ew", ipady=9)
        self.button(path_row, "Browse folders", self.choose_destination).grid(
            row=0, column=1, padx=(10, 0), sticky="e")

        summary = self.card(outer, 5)
        self.section_heading(summary, "03", "File check", "The PDF template is included with the app")
        tk.Label(summary, textvariable=self.details_var, bg=WHITE, fg=MUTED,
                 justify="left", anchor="w", wraplength=740,
                 font=("Segoe UI", 10)).pack(fill="x", padx=22, pady=(0, 19))

        actions = tk.Frame(outer, bg=BG)
        actions.grid(row=6, column=0, sticky="ew", pady=(18, 0))
        self.generate_button = self.button(actions, "Generate reminders", self.start_generation, primary=True)
        self.generate_button.pack(side="left")
        self.open_button = self.button(actions, "Open results folder", self.open_output)
        self.open_button.pack(side="left", padx=(10, 0))
        self.open_button.config(state="disabled")

        footer = tk.Frame(outer, bg=BG)
        footer.grid(row=7, column=0, sticky="ew", pady=(22, 0))
        tk.Label(footer, textvariable=self.status_var, bg=BG, fg=MUTED,
                 font=("Segoe UI", 10), anchor="w", wraplength=580).pack(side="left")
        tk.Label(footer, text="Created by Diego G", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="right")

        self.csv_var.trace_add("write", self.schedule_refresh)

    def card(self, parent: tk.Widget, row: int) -> tk.Frame:
        card = tk.Frame(parent, bg=WHITE, highlightbackground=LINE, highlightthickness=1)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 12))
        return card

    def section_heading(self, parent: tk.Widget, number: str, title: str, subtitle: str):
        row = tk.Frame(parent, bg=WHITE)
        row.pack(fill="x", padx=22, pady=(17, 15))
        tk.Label(row, text=number, bg=PALE_BLUE, fg=BLUE,
                 font=("Segoe UI", 10, "bold"), padx=10, pady=7).pack(side="left", padx=(0, 12))
        text = tk.Frame(row, bg=WHITE)
        text.pack(side="left")
        tk.Label(text, text=title, bg=WHITE, fg=INK,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(text, text=subtitle, bg=WHITE, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 0))

    def button(self, parent: tk.Widget, label: str, command, primary: bool = False) -> tk.Button:
        return tk.Button(parent, text=label, command=command, relief="flat", cursor="hand2",
                         bg=BLUE if primary else WHITE, fg=WHITE if primary else BLUE,
                         activebackground="#1946AD" if primary else PALE_BLUE,
                         activeforeground=WHITE if primary else BLUE,
                         highlightthickness=1, highlightbackground=BLUE if primary else LINE,
                         font=("Segoe UI", 10, "bold"), padx=17, pady=9)

    def choose_csv(self):
        selected = filedialog.askopenfilename(title="Choose donor CSV", filetypes=[("CSV files", "*.csv")])
        if selected:
            self.csv_var.set(selected)

    def on_drop(self, event):
        self.set_drop_highlight(False)
        paths = self.root.tk.splitlist(event.data)
        if len(paths) != 1 or Path(paths[0]).suffix.lower() != ".csv" or not Path(paths[0]).is_file():
            messagebox.showerror("Choose a CSV", "Drop one existing .csv file here.")
            return REFUSE_DROP
        self.csv_var.set(paths[0])
        return COPY

    def drag_enter(self, _event):
        self.set_drop_highlight(True)
        return COPY

    def drag_leave(self, _event):
        self.set_drop_highlight(False)

    def set_drop_highlight(self, highlighted: bool):
        self.drop_zone.config(highlightbackground=BLUE if highlighted else "#A9BDEB")

    def choose_destination(self):
        selected = filedialog.askdirectory(title="Choose where to save reminder folders")
        if selected:
            self.save_var.set(selected)

    def schedule_refresh(self, *_):
        if self.refresh_job:
            self.root.after_cancel(self.refresh_job)
        self.refresh_job = self.root.after(200, self.refresh_assets)

    def refresh_assets(self):
        self.refresh_job = None
        raw = self.csv_var.get().strip().strip('"')
        if not raw:
            self.file_var.set("No CSV selected")
            self.details_var.set("Choose a donor CSV to check its records and signature images.")
            return
        csv_path = Path(raw)
        self.file_var.set(str(csv_path))
        if not csv_path.is_file():
            self.details_var.set("CSV file not found. Choose another file.")
            return
        try:
            rows = load_rows(csv_path)
            names = sorted({row.get("Signatory_Signature_Image", "").strip() for row in rows})
            missing = []
            found = []
            for name in names:
                if not name:
                    missing.append("blank signature filename")
                    continue
                try:
                    find_asset(name, csv_path)
                    found.append(name)
                except FileNotFoundError:
                    missing.append(name)
            donor_count = f"{len(rows)} donor{'s' if len(rows) != 1 else ''} found."
            if missing:
                self.details_var.set(donor_count + " Missing signature image: " + ", ".join(missing)
                                     + ". Place it beside the CSV or in the app's docs folder.")
            elif found:
                self.details_var.set(donor_count + " Signature image ready: " + ", ".join(found))
            else:
                self.details_var.set(donor_count + " No signature images listed in the CSV.")
        except Exception as exc:
            self.details_var.set(f"Cannot read donor CSV: {exc}")

    def start_generation(self):
        csv_path = Path(self.csv_var.get().strip().strip('"'))
        destination = Path(self.save_var.get().strip().strip('"'))
        if not csv_path.is_file() or csv_path.suffix.lower() != ".csv":
            messagebox.showerror("Missing CSV", "Choose an existing donor CSV file.")
            return
        if not destination.is_dir():
            messagebox.showerror("Missing save folder", "Choose an existing folder for the results.")
            return
        self.status_var.set("Generating reminders…")
        self.generate_button.config(state="disabled")
        self.root.config(cursor="watch")
        threading.Thread(target=self.generate, args=(csv_path, destination), daemon=True).start()

    def generate(self, csv_path: Path, destination: Path):
        try:
            output = generate_batch(csv_path, destination)
        except Exception as exc:
            self.root.after(0, self.finish_error, str(exc))
        else:
            self.root.after(0, self.finish_success, output)

    def finish_error(self, detail: str):
        self.root.config(cursor="")
        self.generate_button.config(state="normal")
        self.status_var.set("Generation failed. Review the error and try again.")
        messagebox.showerror("Pledge reminders", detail)

    def finish_success(self, output: Path):
        self.root.config(cursor="")
        self.generate_button.config(state="normal")
        self.last_output = output
        self.open_button.config(state="normal")
        self.status_var.set(f"Complete. Reminders saved to {output}")
        messagebox.showinfo("Pledge reminders", f"Reminders created in:\n{output}")

    def open_output(self):
        if self.last_output:
            os.startfile(self.last_output)


def launch_app():
    window = TkinterDnD.Tk()
    ReminderApp(window)
    window.mainloop()


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--smoke-test":
        generate_batch(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        launch_app()
