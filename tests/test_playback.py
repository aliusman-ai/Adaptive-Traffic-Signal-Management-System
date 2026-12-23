"""Operate the real Tk controls and observe Canvas movement, without screen automation."""
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from gui.main import RoundApp
from gui.theme import MINT
from traffic_engine.inputs import ROADS


class PlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.app = RoundApp(cls.root)
        cls.addClassCleanup(cls.app.close)
        cls.player = cls.app.player
        with patch("gui.main.messagebox.showerror") as error:
            cls.app.dialog.load_example()
            for _ in range(6):
                cls.app.dialog.forward.invoke()
            deadline = time.monotonic()+35
            while cls.app.future and time.monotonic() < deadline:
                cls.root.update()
                time.sleep(.01)
            cls.player.pause()
            error.assert_not_called()
        if not cls.player.batch:
            raise AssertionError("No MARS playback available")

    def setUp(self):
        self.p = self.player
        self.p.seek(0)

    def wait(self, ms):
        done = tk.BooleanVar(self.root)
        self.root.after(ms, done.set, True)
        self.root.wait_variable(done)

    def test_directions_and_all_red(self):
        canvas = self.p.map
        for k, (name, direction) in enumerate([("South", (0, -1)), ("West", (1, 0)),
                                               ("East", (-1, 0)), ("North", (0, 1))]):
            self.p.seek(2*k)
            self.assertEqual(canvas.selected, name)
            tag = next(t for t in canvas.sprites if t.startswith(f"car-{name}-0-"))
            points = []
            for t in (0, 1.7, 3.5, 5.5):
                self.p.elapsed = t
                self.p.paint()
                x1, y1, x2, y2 = canvas.bbox(tag)
                points.append(((x1+x2)/2, (y1+y2)/2))
            dx, dy = direction
            progress = [(x-canvas.cx)*dx + (y-canvas.cy)*dy for x, y in points]
            self.assertLess(progress[0], 0)
            self.assertGreater(progress[-1], 0)
            self.assertTrue(all(a < b for a, b in zip(progress, progress[1:])))
            self.p.seek(2*k+1)
            for road in ROADS:
                lamps = canvas.find_withtag("signal-"+road)
                self.assertNotEqual(canvas.itemcget(lamps[-1], "fill"), MINT)

    def test_clock_pause_speed_and_navigation(self):
        p = self.p
        p.buttons["Start"].invoke()
        self.wait(160)
        p.buttons["Pause"].invoke()
        self.assertFalse(p.running)
        frozen = p.elapsed, p.map.sprites.copy(), p.info.values[2]["text"]
        self.assertGreater(p.elapsed, 0)
        self.wait(100)
        self.assertEqual(frozen, (p.elapsed, p.map.sprites, p.info.values[2]["text"]))
        for speed in ("0.5x", "1x", "2x", "4x"):
            p.rate.set(speed)
            p.change_speed()
            self.assertEqual(p.info.values[0]["text"], "22 s")
            self.assertEqual(p.info.values[2]["text"], f"{(22-p.elapsed)/p.speed:.1f} s")
        p.buttons["Pause"].invoke()
        self.wait(100)
        self.assertGreater(p.elapsed, frozen[0])
        old = p.timer
        p.buttons["Next Phase"].invoke()
        self.assertEqual(p.current.active, "West")
        self.assertNotIn(old, self.root.tk.call("after", "info"))
        p.pause()
        p.buttons["Previous Phase"].invoke()
        self.assertEqual(p.current.active, "South")
        p.buttons["Next Cycle"].invoke()
        self.assertEqual(p.current.cycle.number, 2)
        self.assertFalse(p.running)
        p.buttons["Previous Cycle"].invoke()
        self.assertEqual(p.index, 0)
        p.buttons["Restart"].invoke()
        self.assertTrue(p.running)
        p.pause()
        self.assertIsNone(p.timer)

    def test_arrivals_and_completion(self):
        p = self.p
        p.seek(8)
        self.assertEqual(p.current.kind, "arrivals")
        self.assertEqual(p.map.displayed["South"].vehicles, 13)
        p.elapsed = 2.9
        p.paint()
        self.assertEqual(p.map.displayed["South"].vehicles, 14)
        self.assertTrue(p.map.displayed["South"].emergency)
        p.seek(len(p.scenes)-2)
        p.elapsed = p.current.duration-.01
        p.play()
        self.wait(150)
        self.assertEqual(p.current.kind, "done")
        self.assertEqual(p.map.displayed, p.batch.final)
        self.assertFalse(p.running)
        self.assertIsNone(p.timer)
