"""A single modal wizard. Keep raw edits across pages until validation."""
import tkinter as tk
from tkinter import ttk

from traffic_engine.inputs import ROADS, Arrivals, Road, Scenario
from traffic_engine.mars import ROOT
from .theme import BG, PANEL, FIELD, EDGE, INK, MUTED, MINT, RED, button, center, font, label, logo

QUIET = Arrivals((0,) * 4, (0,) * 4)
BLANK = Scenario((Road(0, 0, 0),) * 4, (QUIET,))


def number(text, name):
    value = text.strip()
    if not value.isascii() or not value.isdecimal() or len(value) > 12:
        raise ValueError(f"{name} must be a nonnegative whole number.")
    return int(value)


class Setup(tk.Toplevel):
    def __init__(self, parent, scenario, submit, cancel):
        super().__init__(parent, bg=BG)
        self.title("Traffic Simulation Setup")
        self.resizable(False, False)
        self.transient(parent)
        self.submit = submit
        self.protocol("WM_DELETE_WINDOW", cancel)
        self.bind("<Escape>", lambda _: cancel())
        self.bind("<Return>", self.on_return)
        center(self, 600, 550)

        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=28, pady=(23, 16))
        logo(head).pack(side="left", padx=(0, 14))
        self.heading = label(head, "", 23, bold=True)
        self.heading.pack(side="left")
        self.step = label(head, "", 13, MINT, True)
        self.step.pack(side="right")
        self.hint = label(self, "", 14, MUTED, anchor="w", justify="left")
        self.hint.pack(fill="x", padx=28, pady=(0, 17))
        self.table = tk.Frame(self, bg=PANEL, padx=12, pady=9, highlightbackground=EDGE,
                              highlightthickness=1)
        self.table.pack(fill="x", padx=28)
        self.options = tk.Frame(self, bg=BG)
        self.options.pack(fill="x", padx=28, pady=(14, 0))
        self.error = label(self, "", 14, RED, anchor="w", wraplength=540, justify="left")
        self.error.pack(fill="x", padx=28, pady=7)

        actions = tk.Frame(self, bg=PANEL, padx=26, pady=15)
        actions.pack(side="bottom", fill="x")
        self.left = button(actions, "Load Example", self.load_example)
        self.left.pack(side="left")
        self.forward = button(actions, "Next  →", self.advance, primary=True)
        self.forward.pack(side="right")
        button(actions, "Cancel", cancel, quiet=True).pack(side="right", padx=10)
        self.load(scenario)
        self.grab_set()

    def on_return(self, event):
        if isinstance(event.widget, tk.Entry):
            self.advance()

    def load_example(self):
        try:
            self.load(Scenario.read(ROOT / "traffic.txt"))
            self.hint.config(text="Example loaded from traffic.txt, including all arrival rows.")
        except (ValueError, OSError) as exc:
            self.error.config(text=str(exc))

    def load(self, scenario):
        self.count = tk.StringVar(self, str(len(scenario.cycles)))
        self.counts = [[tk.StringVar(self, r.vehicles) for r in scenario.initial]]
        self.flags = [[tk.IntVar(self, r.emergency) for r in scenario.initial]]
        self.waits = [tk.StringVar(self, r.waiting) for r in scenario.initial]
        for cycle in scenario.cycles + (QUIET,) * (5 - len(scenario.cycles)):
            self.counts.append([tk.StringVar(self, n) for n in cycle.counts])
            self.flags.append([tk.IntVar(self, n) for n in cycle.flags])
        self.show(0)

    def show(self, page):
        self.page = page
        self.error.config(text="")
        for container in (self.table, self.options):
            for child in container.winfo_children():
                child.destroy()
        self.heading.config(text="Cycle arrivals" if page else "Traffic Simulation Setup")
        self.step.config(text=f"CYCLE  {page} / {self.count.get()}" if page else "INITIAL STATE")
        self.hint.config(text=("Include emergency vehicles in the total. Each road accepts 0–200 arrivals."
                               if page else "Set the starting queue and waiting time for each approach."))
        self.left.config(text="←  Back" if page else "Load Example",
                         command=(lambda: self.show(page-1)) if page else self.load_example)
        self.forward.config(text="Start Simulation" if page == int(self.count.get()) else "Next  →")
        headers = ["Road", "New vehicles" if page else "Vehicles", "Emergency"]
        if not page:
            headers.insert(2, "Wait (sec)")
        for col in range(4):
            self.table.columnconfigure(col, weight=int(col < len(headers)))
        for col, text in enumerate(headers):
            label(self.table, text, 13, MUTED, True).grid(row=0, column=col, pady=(3, 8),
                                                         sticky="w" if col == 0 else "", padx=10)
        for i, name in enumerate(ROADS):
            row = i + 1
            label(self.table, name, 15, bold=True).grid(row=row, column=0, padx=10, sticky="w")
            values = [self.counts[page][i]]
            if not page:
                values.append(self.waits[i])
            for col, var in enumerate(values, 1):
                entry = tk.Entry(self.table, textvariable=var, bg=FIELD, fg=INK, bd=0,
                                 insertbackground=MINT, highlightbackground=EDGE,
                                 highlightcolor=MINT, highlightthickness=1,
                                 font=font(16), width=9, justify="center")
                entry.grid(row=row, column=col, sticky="ew", padx=8, pady=6, ipady=5)
                entry.bind("<FocusIn>", lambda e: e.widget.select_range(0, "end"))
                if i == 0 and col == 1:
                    entry.focus_set()
            flag = self.flags[page][i]
            box = tk.Checkbutton(self.table, variable=flag, indicatoron=False, width=8, bd=0,
                                 font=font(14, True), bg=FIELD, selectcolor="#542938",
                                 activebackground=EDGE, activeforeground=INK, cursor="hand2",
                                 relief="flat", offrelief="flat", overrelief="flat", pady=5)
            def refresh(b=box, v=flag):
                b.config(text="✓  Yes" if v.get() else "□  No", fg=RED if v.get() else MUTED)
            box.config(command=refresh)
            refresh()
            box.grid(row=row, column=len(headers)-1)
        if page:
            label(self.options, "New requests take effect from the next cycle.", 14, MUTED).pack(side="left")
        else:
            label(self.options, "Simulation cycles", 14, bold=True).pack(side="left")
            ttk.Combobox(self.options, values=(1, 2, 3, 4, 5), textvariable=self.count,
                         state="readonly", width=4, font=font(14)).pack(side="left", padx=12)
            label(self.options, "1–5 cycles", 13, MUTED).pack(side="left")

    def scenario(self):
        # Validate the pages visited so far through the same Step 7 serializer as MARS.
        rows = []
        for page in range(self.page + 1):
            counts = tuple(number(v.get(), f"{name} vehicles")
                           for v, name in zip(self.counts[page], ROADS))
            flags = tuple(v.get() for v in self.flags[page])
            for name, count, flag in zip(ROADS, counts, flags):
                if flag and not count:
                    raise ValueError(f"{name} needs at least one vehicle for an emergency request.")
            rows.append(Arrivals(counts, flags))
        initial = tuple(Road(n, number(wait.get(), f"{name} waiting time"), flag)
                        for name, n, wait, flag in zip(ROADS, rows[0].counts, self.waits, rows[0].flags))
        scenario = Scenario(initial, tuple(rows[1:]) or (QUIET,))
        scenario.to_text()
        return scenario

    def advance(self):
        try:
            scenario = self.scenario()
        except ValueError as exc:
            self.error.config(text=str(exc))
            return
        if self.page < int(self.count.get()):
            self.show(self.page + 1)
        else:
            self.submit(scenario)
