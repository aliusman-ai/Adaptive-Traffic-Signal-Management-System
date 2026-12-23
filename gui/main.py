"""Launch with py -3.13 -m gui.main from the project directory."""
import argparse
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox, ttk

from traffic_engine import mars, rounds
from traffic_engine.inputs import ROADS
from .dashboard import Dashboard
from .intersection import Intersection
from .setup_dialog import BLANK, Setup
from .theme import BG, PANEL, INK, MUTED, MINT, button, center, configure, label, logo


class App:
    """Original Step 7 dashboard, also available with --legacy."""
    engine = mars

    def __init__(self, root):
        self.root = root
        configure(root)
        root.title("Adaptive Traffic Signal Management System")
        center(root, min(1200, root.winfo_screenwidth()-48), min(790, root.winfo_screenheight()-110))
        root.minsize(1000, 560)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = self.poll_id = None
        self.scenario = BLANK
        self.result = None
        self.index = 0
        self.dialog = None
        self.report_window = None
        self.build()
        self.render()
        root.update_idletasks()
        self.edit()

    def build(self):
        root = self.root
        header = tk.Frame(root, bg=BG, padx=20, pady=13)
        header.pack(fill="x")
        logo(header).pack(side="left")
        label(header, "Adaptive Traffic Signal Management System", 21, bold=True).pack(side="left", padx=13)
        self.status = label(header, "", 14, MINT, True)
        self.status.pack(side="right")
        label(header, "MIPS32   /   MARS 4.5     •     ", 13, MUTED).pack(side="right")
        controls = tk.Frame(root, bg=BG, padx=18, pady=14)
        controls.pack(side="bottom", fill="x")
        self.buttons = {}
        for name, action, side in (
            ("Run Simulation", self.run, "left"), ("Restart", lambda: self.seek(0), "left"),
            ("Edit Input", self.edit, "left"), ("View Report", self.report, "left"),
            ("Next Cycle", lambda: self.seek(self.index+1), "right"),
            ("Previous Cycle", lambda: self.seek(self.index-1), "right"),
        ):
            b = button(controls, name, action, primary=name == "Next Cycle")
            b.pack(side=side, padx=4)
            self.buttons[name] = b

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=20)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, minsize=394)
        self.map = Intersection(body)
        self.map.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.dashboard = Dashboard(body)
        self.dashboard.grid(row=0, column=1, sticky="nsew")

    def edit(self):
        if not self.dialog and not self.future:
            self.dialog = Setup(self.root, self.scenario, self.accept, self.cancel)

    def cancel(self):
        self.dialog.destroy()
        self.dialog = None

    def accept(self, scenario):
        self.cancel()
        self.scenario = scenario
        self.run()

    def run(self):
        if self.future:
            return
        if self.report_window is not None and self.report_window.winfo_exists():
            self.report_window.destroy()
            self.report_window = None
        self.index = 0
        self.result = None
        self.future = self.executor.submit(self.engine.run, self.scenario)
        self.render()
        self.poll_id = self.root.after(50, self.poll)

    def poll(self):
        # Only the Tk thread touches widgets, including failures and shutdown.
        if not self.future.done():
            self.poll_id = self.root.after(50, self.poll)
            return
        future, self.future, self.poll_id = self.future, None, None
        try:
            self.result = future.result()
        except Exception as exc:
            self.render()
            self.status.config(text="Run failed")
            messagebox.showerror("Simulation failed", str(exc)[:900], parent=self.root)
            return
        self.loaded()

    def loaded(self):
        self.seek(1)

    def seek(self, index):
        if self.result and 0 <= index <= len(self.result.simulation.cycles):
            self.index = index
            self.render()

    def render(self):
        busy = self.future is not None
        total = len(self.scenario.cycles)
        sim = self.result.simulation if self.result else None
        cycle = sim.cycles[self.index-1] if self.index else None
        arrivals = self.scenario.cycles[self.index-1] if cycle else None
        initial = sim.initial if sim else dict(zip(ROADS, self.scenario.initial))
        queues = cycle.queues if cycle else initial
        final = sim.summary if self.index == total else None
        self.map.show(queues, cycle.selected if cycle else None)
        self.dashboard.show(queues, total, cycle, arrivals, final, busy)
        self.status.config(text="Running batch…" if busy else "Batch complete" if sim else "Ready")
        enabled = {"Previous Cycle": self.index > 0, "Next Cycle": sim and self.index < total,
                   "View Report": sim, "Restart": self.index > 0}
        for name, b in self.buttons.items():
            b.config(state="normal" if not busy and enabled.get(name, True) else "disabled")

    def report(self):
        if not self.result:
            return
        if self.report_window and self.report_window.winfo_exists():
            self.report_window.lift()
            return
        window = self.report_window = tk.Toplevel(self.root, bg=BG)
        window.title("Simulation Report — MARS 4.5")
        window.transient(self.root)
        center(window, min(980, self.root.winfo_screenwidth()-60), min(660, self.root.winfo_screenheight()-120))
        bar = tk.Frame(window, bg=BG, padx=15, pady=12)
        bar.pack(fill="x")
        label(bar, "Simulation report", 20, bold=True).pack(side="left")
        button(bar, "Close", window.destroy).pack(side="right")
        scrollbar = ttk.Scrollbar(window)
        scrollbar.pack(side="right", fill="y")
        text = tk.Text(window, wrap="word", font=("Consolas", -14), padx=16, pady=14,
                       bg=PANEL, fg=INK, bd=0, highlightthickness=0, yscrollcommand=scrollbar.set)
        text.pack(fill="both", expand=True)
        scrollbar.config(command=text.yview)
        text.insert("1.0", self.result.report)
        text.configure(state="disabled")
        window.bind("<Escape>", lambda _: window.destroy())

    def close(self):
        if self.poll_id:
            self.root.after_cancel(self.poll_id)
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


class RoundApp(App):
    """The form, worker, error dialog and report viewer work for both engines."""
    engine = rounds

    def build(self):
        from .simulator import Simulator
        self.player = Simulator(self.root, self.edit, self.run, self.report)
        self.status = self.player.status

    def render(self):
        self.player.reset(dict(zip(ROADS, self.scenario.initial)), self.future is not None)

    def loaded(self):
        self.player.load(self.result)

    def edit(self):
        self.player.pause()
        super().edit()

    def close(self):
        self.player.pause()
        super().close()


def main():
    parser = argparse.ArgumentParser(description="Adaptive traffic signal simulator")
    parser.add_argument("--legacy", action="store_true", help="Open the original Step 7 dashboard")
    args = parser.parse_args()
    root = tk.Tk()
    (App if args.legacy else RoundApp)(root)
    root.mainloop()


if __name__ == "__main__":
    main()
