"""Tk playback controller. One cancellable clock drives motion, labels and events."""
import time
import tkinter as tk
from tkinter import ttk

from traffic_engine.inputs import ROADS
from .animated_map import AnimatedMap
from .playback import DESTINATION, target, timeline
from .theme import BG, EDGE, FIELD, INK, MINT, MUTED, PANEL, RED, button, font, label, logo


class Simulator:
    def __init__(self, root, edit, run, report):
        self.root, self.run = root, run
        self.timer = None
        self.running = False
        self.speed = 1.0
        self.batch = None
        self.scenes = []
        self.index = 0
        self.elapsed = 0
        self.buttons = {}
        head = tk.Frame(root, bg=BG, padx=15, pady=8)
        head.pack(fill="x")
        logo(head).pack(side="left")
        label(head, "Adaptive Traffic", 21, bold=True).pack(side="left", padx=(12, 16))
        label(head, "MIPS32   /   MARS 4.5", 13, MUTED, True).pack(side="left")
        self.status = label(head, "", 14, MINT, True)
        self.status.pack(side="left", padx=18)
        for name, command in [("View Report", report), ("Edit Input", edit)]:
            self.buttons[name] = button(head, name, command)
            self.buttons[name].pack(side="right", padx=4)

        controls = tk.Frame(root, bg=BG, padx=12, pady=10)
        controls.pack(side="bottom", fill="x")
        self.nav = {}
        actions = [("Start", self.start), ("Pause", self.toggle), ("Restart", self.restart)]
        for unit in ("Phase", "Cycle"):
            for direction, prefix in ((-1, "Previous"), (1, "Next")):
                key = f"{prefix} {unit}"
                self.nav[key] = (unit.lower(), direction)
                actions.append((key, lambda k=key: self.navigate(k)))
        for name, command in actions:
            b = button(controls, name, command, primary=name == "Pause")
            b.configure(padx=10)
            if name == "Pause":
                b.configure(width=7)
            b.pack(side="left", padx=3)
            self.buttons[name] = b
        self.rate = ttk.Combobox(controls, values=("0.5x", "1x", "2x", "4x"), width=5,
                                 font=font(14), state="readonly")
        self.rate.current(1)
        self.rate.pack(side="right", padx=4)
        self.rate.bind("<<ComboboxSelected>>", self.change_speed)
        label(controls, "Speed", 13, MUTED).pack(side="right", padx=5)

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=15)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, minsize=322)
        self.map = AnimatedMap(body)
        self.map.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.info = Inspector(body)
        self.info.grid(row=0, column=1, sticky="nsew")

    @property
    def current(self):
        return self.scenes[self.index] if self.scenes else None

    def reset(self, initial, busy):
        self.stop_clock()
        self.initial = initial
        self.batch, self.scenes = None, []
        self.index, self.elapsed = 0, 0
        self.busy = busy
        self.refresh()

    def load(self, batch):
        self.batch = batch
        self.scenes = timeline(batch)
        self.busy = False
        self.restart()

    def start(self):
        if not self.batch:
            self.run()
        elif self.current.kind == "done":
            self.restart()
        else:
            self.play()

    def stop_clock(self):
        self.running = False
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def pause(self):
        if self.running:
            self.stop_clock()
            self.refresh()

    def toggle(self):
        if self.running:
            self.pause()
        else:
            self.play()

    def play(self):
        if self.current and self.current.kind != "done" and not self.running:
            self.running = True
            self.last = time.perf_counter()
            self.refresh()
            self.timer = self.root.after(16, self.tick)

    def tick(self):
        self.timer = None
        now = time.perf_counter()
        delta = (now - self.last) * self.speed
        self.last = now
        self.elapsed += delta
        if self.elapsed >= self.current.duration:
            # Render the endpoint even on a slow machine. Never skip an all-red scene.
            self.elapsed = self.current.duration
            self.paint()
            self.index += 1
            self.elapsed = 0
            if self.current.kind == "done":
                self.running = False
            self.refresh()
        else:
            self.paint()
        if self.running:
            self.timer = self.root.after(16, self.tick)

    def change_speed(self, event=None):
        self.speed = float(self.rate.get()[:-1])
        self.paint()

    def restart(self):
        self.seek(0, True)

    def navigate(self, key):
        destination = target(self.scenes, self.index, *self.nav[key])
        if destination is not None:
            self.seek(destination, self.running)

    def seek(self, index, play=False):
        self.stop_clock()
        self.index, self.elapsed = index, 0
        if play and self.current.kind != "done":
            self.play()
        else:
            self.refresh()

    def refresh(self):
        done = self.current and self.current.kind == "done"
        status = ("Computing in MARS…" if self.busy else "Ready" if not self.batch else
                  "Complete" if done else "Playing" if self.running else "Paused")
        self.status.config(text=status)
        self.buttons["Pause"].config(text="Pause" if self.running or done or not self.batch else "Resume")
        enabled = {"View Report": self.batch, "Pause": self.batch and not done,
                   "Restart": self.batch, "Start": not self.running}
        for name, args in self.nav.items():
            enabled[name] = self.batch and target(self.scenes, self.index, *args) is not None
        for name, b in self.buttons.items():
            b.configure(state="normal" if not self.busy and enabled.get(name, True) else "disabled")
        self.info.describe(self.batch, self.scenes, self.index)
        self.paint()

    def paint(self):
        self.map.present(self.initial, self.current, self.elapsed)
        self.info.update_frame(self.current, self.map.displayed, self.map.crossed,
                               self.elapsed, self.speed)


class Inspector(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL, padx=14, pady=11, highlightbackground=EDGE, highlightthickness=1)
        self.step = label(self, "", 14, MUTED, True)
        self.step.pack(anchor="w")
        self.heading = label(self, "", 23, MINT, True)
        self.heading.pack(anchor="w", pady=(4, 1))
        self.reason = label(self, "", 14)
        self.reason.pack(anchor="w")
        stats = tk.Frame(self, bg=PANEL)
        stats.pack(fill="x", pady=(9, 4))
        self.values = []
        for i, name in enumerate(("Green", "Served", "Playback left")):
            stats.columnconfigure(i, weight=1, uniform="stats")
            value = label(stats, "—", 18, bold=True)
            value.grid(row=0, column=i)
            self.values.append(value)
            label(stats, name, 12, MUTED).grid(row=1, column=i)
        self.track = tk.Canvas(self, bg=EDGE, width=1, height=4, highlightthickness=0)
        self.track.pack(fill="x", pady=(4, 9))
        self.bar = self.track.create_rectangle(0, 0, 0, 4, fill=MINT, outline="")
        table = tk.Frame(self, bg=PANEL)
        table.pack(fill="x")
        self.cells = {}
        self.last_rows = {}
        for i, name in enumerate(("Road", "Queue", "Wait", "Score")):
            table.columnconfigure(i, weight=1)
            label(table, name, 13, MUTED, True).grid(row=0, column=i, sticky="w" if not i else "e")
        for row, name in enumerate(ROADS, 1):
            self.cells[name] = []
            for i in range(4):
                cell = label(table, "", 14, bold=i == 0)
                cell.grid(row=row, column=i, sticky="w" if not i else "e", pady=2)
                self.cells[name].append(cell)
        self.notice = label(self, "", 13, MUTED, justify="left")
        self.notice.pack(anchor="w", pady=(6, 7))
        tk.Frame(self, bg=EDGE, height=1).pack(fill="x")
        label(self, "Event history", 14, bold=True).pack(anchor="w", pady=(7, 3))
        self.history = tk.Listbox(self, bg=PANEL, fg=MUTED, selectbackground=FIELD, selectforeground=MINT,
                                  font=font(13), bd=0, highlightthickness=0, activestyle="none",
                                  width=1, height=2, exportselection=False)
        self.history.pack(fill="both", expand=True)

    def describe(self, batch, scenes, index):
        self.history.delete(0, "end")
        self.notice.config(fg=MUTED, text="!  Emergency     •     120+  Protected\nScores and waits at phase start")
        if not batch:
            self.step.config(text="Initial queues")
            self.heading.config(text="All signals red")
            self.reason.config(text="Waiting for a MARS batch")
            return
        scene = scenes[index]
        c, p = scene.cycle, scene.phase
        phase = f"Phase {p.number} / {len(c.phases)}" if p else "Round complete"
        if scene.active:
            phase += "    GREEN"
        self.step.config(text=f"Cycle {c.number} / {len(batch.cycles)}     •     {phase}")
        if scene.active:
            self.heading.config(text=f"{p.selected} → {DESTINATION[p.selected]}", fg=MINT)
            self.reason.config(text=p.reason)
        elif scene.kind == "clear":
            self.heading.config(text="All red", fg=RED)
            self.reason.config(text=f"{p.selected} cleared   •   {p.served} vehicles served")
        elif scene.kind == "arrivals":
            self.heading.config(text="Processing arrivals", fg=INK)
            self.reason.config(text=f"Arrivals: {c.totals.arrivals}   •   New emergencies: {c.totals.emergency_requests}")
            self.notice.config(text=f"Cycle {c.number} totals   •   {c.totals.served} served\nNew requests apply next cycle")
        else:
            self.heading.config(text="Simulation complete", fg=MINT)
            self.reason.config(text=f"Arrivals: {batch.totals.arrivals}   •   New emergencies: {batch.totals.emergency_requests}")
            self.notice.config(text="Final queues   •   All signals red\nView Report for the MIPS records")
        for past in scenes[:index+1]:
            number, record = past.cycle.number, past.phase
            if past.active:
                event = f"{number}.{record.number}    {past.active} green   •   {record.green_seconds} s"
            elif past.kind == "arrivals":
                event = f"C{number}    +{past.cycle.totals.arrivals} arrivals   •   {past.cycle.totals.served} served"
            elif past.kind == "done":
                event = f"Total    {batch.totals.served} served in {batch.totals.green_seconds} s green"
            else:
                event = f"{number}.{record.number}    {record.selected} cleared   •   {record.served} served"
            self.history.insert("end", event)
        self.history.see("end")
        self.history.itemconfig("end", fg=MINT)
        self.finished = batch.totals

    def update_frame(self, scene, queues, crossed, elapsed, speed):
        phase = scene.phase if scene else None
        readings = ["—"] * 3
        if scene:
            totals = phase or (self.finished if scene.kind == "done" else scene.cycle.totals)
            readings[0] = f"{totals.green_seconds} s"
            readings[1] = f"{crossed} / {phase.served}" if scene.active else totals.served
            readings[2] = f"{max(0, scene.duration-elapsed)/speed:.1f} s"
        for cell, value in zip(self.values, readings):
            cell.config(text=value)
        progress = elapsed/scene.duration if scene and scene.duration else int(bool(scene))
        self.track.coords(self.bar, 0, 0, self.track.winfo_width()*progress, 4)
        for name, road in queues.items():
            active = scene and scene.active == name
            protected = phase and scene.active and phase.classes[name] == 2
            suffix = "  !" if road.emergency else "  120+" if protected else ""
            values = (name+suffix, road.vehicles, f"{road.waiting} s", phase.scores[name] if phase else "—")
            if self.last_rows.get(name) == (values, active):
                continue
            self.last_rows[name] = (values, active)
            for i, (cell, value) in enumerate(zip(self.cells[name], values)):
                color = MINT if active else INK
                if i == 0 and suffix:
                    color = RED if road.emergency else "#ffce73"
                cell.config(text=value, fg=color)
