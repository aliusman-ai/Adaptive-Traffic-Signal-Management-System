"""Render one recorded MIPS decision and its end-of-cycle snapshot."""
import tkinter as tk
from traffic_engine.inputs import ROADS
from .theme import PANEL, EDGE, INK, MUTED, RED, MINT, label


class Dashboard(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL, padx=18, pady=12, highlightthickness=1,
                         highlightbackground=EDGE)
        self.columnconfigure(0, weight=1)
        header = tk.Frame(self, bg=PANEL)
        header.grid(row=0, sticky="ew")
        self.title = label(header, "", 15, MUTED, True)
        self.title.pack(side="left")
        self.mode = label(header, "", 12, MINT, True)
        self.mode.pack(side="right")
        self.selection = label(self, "", 25, MINT, True)
        self.selection.grid(row=1, sticky="w", pady=(4, 0))
        self.reason = label(self, "", 14)
        self.reason.grid(row=2, sticky="w")
        stats = tk.Frame(self, bg=PANEL)
        stats.grid(row=3, sticky="ew", pady=9)
        self.rowconfigure(3, weight=1)
        self.stats = []
        for i, name in enumerate(("Green time", "Served", "Arrivals")):
            stats.columnconfigure(i, weight=1, uniform="stats")
            reading = label(stats, "", 21, INK, True)
            reading.grid(row=0, column=i)
            self.stats.append(reading)
            label(stats, name, 13, MUTED).grid(row=1, column=i)
        tk.Frame(self, bg=EDGE, height=1).grid(row=4, sticky="ew")
        self.caption = label(self, "", 13, MUTED)
        self.caption.grid(row=5, sticky="w", pady=(8, 6))
        table = tk.Frame(self, bg=PANEL)
        table.grid(row=6, sticky="nsew")
        self.rowconfigure(6, weight=2)
        for i, name in enumerate(("Road", "Queue", "Wait", "Score", "In")):
            table.columnconfigure(i, weight=1)
            label(table, name, 13, MUTED, True).grid(row=0, column=i, sticky="w" if not i else "e")
        self.rows = {}
        for row, name in enumerate(ROADS, 1):
            table.rowconfigure(row, weight=1)
            self.rows[name] = []
            for col in range(5):
                cell = label(table, "", 15, bold=col == 0)
                cell.grid(row=row, column=col, sticky="w" if not col else "e", pady=2)
                self.rows[name].append(cell)
        self.requests = label(self, "", 13, MUTED)
        self.requests.grid(row=7, sticky="w", pady=(7, 9))
        tk.Frame(self, bg=EDGE, height=1).grid(row=8, sticky="ew")
        self.footer = label(self, "", 13, MUTED, justify="left")
        self.footer.grid(row=9, sticky="w", pady=(8, 0))

    def show(self, queues, total, cycle=None, arrivals=None, summary=None, busy=False):
        unit = "cycle" if total == 1 else "cycles"
        self.title.config(text=f"Cycle {cycle.number} of {total}" if cycle else f"Initial state   /   {total} {unit}")
        self.mode.config(text="COMPLETE" if summary else "MIPS REPLAY" if cycle else "SETUP")
        self.selection.config(text=(cycle.selected or "All signals red") if cycle else "Starting queues",
                              fg=MINT if cycle and cycle.selected else INK)
        self.reason.config(text=(cycle.reason or "No vehicles at the start of this cycle.") if cycle
                           else "Running the MIPS batch…" if busy else "No signal has been selected yet.")
        readings = (f"{cycle.green_seconds} s", cycle.served, cycle.arrivals) if cycle else ("—",)*3
        for stat, value in zip(self.stats, readings):
            stat.config(text=value)
        self.caption.config(text="End queues   /   Start scores   /   In = arrivals" if cycle else "Before service")
        for i, (name, row) in enumerate(self.rows.items()):
            road = queues[name]
            active = cycle and name == cycle.selected
            values = (name + ("  !" if road.emergency else ""), road.vehicles, f"{road.waiting} s",
                      cycle.scores[name] if cycle else "—", f"+{arrivals.counts[i]}" if cycle else "—")
            for col, (cell, value) in enumerate(zip(row, values)):
                color = RED if col == 0 and road.emergency else MINT if active else INK
                cell.config(text=value, fg=color)
        new = [name for name, flag in cycle.emergency_arrivals.items() if flag] if cycle else []
        self.requests.config(text="New emergencies: " + (", ".join(new) if new else "None" if cycle else "—"),
                             fg=RED if new else MUTED)
        if summary:
            self.footer.config(text=f"Final totals   ·   {summary.served} served   ·   {summary.arrivals} arrivals\n"
                               f"{summary.green_seconds} s green   ·   {summary.emergency_requests} new emergency requests",
                               fg=MINT)
        else:
            self.footer.config(text="!  Pending emergency request\nNew requests apply from the next cycle.", fg=MUTED)
