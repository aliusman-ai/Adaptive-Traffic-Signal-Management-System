"""Tk integration tests. Run on a desktop with Python 3.13 and MARS."""
import time
import tkinter as tk
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from gui.main import App
from gui.theme import MINT
from traffic_engine import mars
from traffic_engine.inputs import ROADS, Scenario


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = App(self.root)
        self.addCleanup(self.app.close)
        self.root.update()
        self.setup = self.app.dialog
        self.errors = self.enterContext(patch("gui.main.messagebox.showerror"))

    def finish(self):
        deadline = time.monotonic() + 35
        while self.app.future:
            self.assertLess(time.monotonic(), deadline, "GUI never returned from MARS")
            self.root.update()
            time.sleep(0.01)
        self.root.update()

    def check_enabled(self, name, enabled):
        self.assertEqual(self.app.buttons[name]["state"], "normal" if enabled else "disabled")

    def test_startup_and_cancel(self):
        self.assertEqual(self.setup.title(), "Traffic Simulation Setup")
        self.assertTrue(self.setup.winfo_viewable())
        self.assertEqual(self.root.grab_current(), self.setup)
        self.assertEqual(len(self.setup.counts[0]), 4)
        self.assertEqual(self.setup.count.get(), "1")
        self.app.cancel()
        self.check_enabled("Next Cycle", False)
        self.check_enabled("View Report", False)
        self.check_enabled("Edit Input", True)
        self.assertIsNone(self.app.map.selected)

    def test_initial_form_and_emergency_checkbox(self):
        d = self.setup
        for invalid in ("", "5.5", "-1", "10001"):
            d.counts[0][0].set(invalid)
            d.forward.invoke()
            self.assertEqual(d.page, 0)
            self.assertTrue(d.error["text"])
        d.counts[0][0].set("0")
        d.waits[0].set("100001")
        d.advance()
        self.assertIn("100000", d.error["text"])
        d.waits[0].set("120")
        box = d.table.grid_slaves(row=1, column=3)[0]
        box.invoke()
        self.assertEqual(d.flags[0][0].get(), 1)
        d.advance()
        self.assertIn("North", d.error["text"])
        d.counts[0][0].set("1")
        d.advance()
        self.assertEqual(d.page, 1)
        self.assertEqual(d.scenario().initial[0].emergency, 1)

    def test_arrival_validation_and_back(self):
        d = self.setup
        d.count.set("2")
        d.advance()
        d.flags[1][2].set(1)
        d.advance()
        self.assertIn("East", d.error["text"])
        d.counts[1][2].set("201")
        d.advance()
        self.assertIn("200", d.error["text"])
        d.counts[1][2].set("1")
        d.advance()
        self.assertEqual(d.forward["text"], "Start Simulation")
        d.left.invoke()
        self.assertEqual(d.page, 1)
        self.assertEqual(d.scenario().cycles[0].counts[2], 1)
        self.assertEqual(d.scenario().cycles[0].flags[2], 1)

    def test_example_replay_and_report(self):
        d = self.setup
        d.left.invoke()
        self.assertEqual(d.count.get(), "5")
        for _ in range(6):
            d.forward.invoke()
        self.finish()
        self.errors.assert_not_called()
        a = self.app
        self.assertEqual(a.scenario, Scenario.read(mars.ROOT / "traffic.txt"))
        self.assertEqual(a.index, 1)
        self.assertEqual(a.dashboard.selection["text"], "South")
        self.assertEqual(a.dashboard.reason["text"], "Emergency vehicle priority")
        for cycle in a.result.simulation.cycles:
            self.assertEqual(a.index, cycle.number)
            self.assertEqual(a.map.selected, cycle.selected)
            self.assertEqual(a.map.queues, cycle.queues)
            self.assertEqual(a.dashboard.reason["text"], cycle.reason)
            self.assertEqual([str(x["text"]) for x in a.dashboard.stats],
                             [f"{cycle.green_seconds} s", str(cycle.served), str(cycle.arrivals)])
            for i, road in enumerate(ROADS):
                lamps = a.map.find_withtag("signal-" + road)
                self.assertEqual(a.map.itemcget(lamps[-1], "fill") == MINT, road == cycle.selected)
                values = [str(x["text"]) for x in a.dashboard.rows[road]]
                queue = cycle.queues[road]
                self.assertEqual(values[1:], [str(queue.vehicles), f"{queue.waiting} s",
                                              str(cycle.scores[road]),
                                              f"+{a.scenario.cycles[a.index-1].counts[i]}"])
            a.buttons["Next Cycle"].invoke()
        self.check_enabled("Next Cycle", False)
        self.assertIn("61 served", a.dashboard.footer["text"])
        a.buttons["View Report"].invoke()
        report = next(w for w in a.report_window.winfo_children() if isinstance(w, tk.Text))
        self.assertEqual(report.get("1.0", "end-1c"), a.result.report)
        a.report_window.destroy()
        a.buttons["Previous Cycle"].invoke()
        self.assertEqual(a.index, 4)
        a.buttons["Restart"].invoke()
        self.assertEqual(a.index, 0)
        self.assertEqual(a.map.queues, a.result.simulation.initial)
        self.assertIsNone(a.map.selected)
        self.check_enabled("Previous Cycle", False)
        a.buttons["Next Cycle"].invoke()
        self.assertEqual(a.index, 1)
        a.buttons["Edit Input"].invoke()
        self.assertEqual(a.dialog.counts[0][0].get(), "35")
        a.dialog.counts[0][0].set("55")
        a.cancel()
        self.assertEqual(a.scenario.initial[0].vehicles, 35)

    def test_empty_road_then_new_emergency(self):
        d = self.setup
        d.count.set("2")
        d.advance()
        d.counts[1][0].set("15")
        d.counts[1][2].set("1")
        d.flags[1][2].set(1)
        d.advance()
        d.advance()
        self.finish()
        self.errors.assert_not_called()
        self.assertIsNone(self.app.map.selected)
        self.assertIn("East", self.app.dashboard.requests["text"])
        self.assertEqual(self.app.map.queues["East"].vehicles, 1)
        self.app.buttons["Next Cycle"].invoke()
        self.assertEqual(self.app.map.selected, "East")
        self.assertEqual(self.app.dashboard.reason["text"], "Emergency vehicle priority")

    def check_failure(self, expected):
        self.app.cancel()
        self.app.buttons["Run Simulation"].invoke()
        self.finish()
        self.errors.assert_called_once()
        self.assertIn(expected, self.errors.call_args.args[1])
        self.assertIsNone(self.app.result)
        self.check_enabled("Run Simulation", True)
        self.check_enabled("View Report", False)
        self.check_enabled("Next Cycle", False)

    def test_missing_mars(self):
        with patch.object(mars, "JAR", Path("nonexistent-test-mars.jar")):
            self.check_failure("Missing MARS")

    def test_missing_java(self):
        with patch("traffic_engine.mars.subprocess.run", side_effect=FileNotFoundError):
            self.check_failure("Java executable not found")

    def test_responsive_during_batch(self):
        release = Event()

        def blocked(scenario):
            release.wait(3)
            raise RuntimeError("test failure")

        with patch.object(mars, "run", side_effect=blocked):
            self.app.cancel()
            self.app.run()
            try:
                self.root.update()
                self.check_enabled("Run Simulation", False)
                self.check_enabled("Edit Input", False)
                self.assertFalse(self.app.future.done())
            finally:
                release.set()
            self.finish()
            self.check_enabled("Edit Input", True)
