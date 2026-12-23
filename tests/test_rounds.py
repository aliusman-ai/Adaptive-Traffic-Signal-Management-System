"""Real MARS regression tests for the new engine, independent of Step 7 tests."""
import unittest
from unittest.mock import patch

from traffic_engine import rounds
from traffic_engine.inputs import ROADS, Arrivals, Road, Scenario
from gui.playback import positions, timeline

EMPTY = Road(0, 0, 0)
QUIET = Arrivals((0,)*4, (0,)*4)
EXAMPLE = Scenario.read(rounds.ROOT / "traffic.txt")


class RoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = rounds.run(EXAMPLE)

    def test_five_rounds_with_delayed_arrivals(self):
        batch = self.batch
        self.assertEqual([len(c.phases) for c in batch.cycles], [4]*5)
        first, second = batch.cycles[:2]
        self.assertEqual([(p.selected, p.green_seconds, p.served) for p in first.phases],
                         [("South", 22, 11), ("West", 14, 7), ("East", 34, 17), ("North", 27, 13)])
        self.assertEqual([p.classes[p.selected] for p in first.phases], [3, 2, 1, 1])
        self.assertEqual(first.phases[1].scores, dict(zip(ROADS, (76, 26, 100, 30))))
        self.assertEqual(first.phases[3].before["North"].waiting, 110)
        self.assertEqual(first.phases[-1].after["South"], Road(13, 75, 0))
        self.assertEqual(first.final["South"], Road(14, 75, 1))
        self.assertEqual(first.totals, rounds.Totals(97, 48, 7, 1))
        self.assertEqual(second.phases[0].selected, "South")
        self.assertEqual(second.phases[0].classes["South"], 3)
        self.assertEqual(batch.totals, rounds.Totals(336, 142, 35, 1))
        self.assertEqual([r.vehicles for r in batch.final.values()], [1, 0, 5, 2])
        for c in batch.cycles:
            self.assertEqual({p.selected for p in c.phases}, set(ROADS))

    def test_one_round_equal_scores_and_stable_tie_break(self):
        cycle = rounds.run(Scenario((Road(10, 0, 0),)*4, (QUIET,))).cycles[0]
        self.assertEqual(tuple(p.selected for p in cycle.phases), ROADS)
        self.assertEqual(cycle.phases[0].scores, dict.fromkeys(ROADS, 20))
        self.assertEqual(cycle.phases[-1].classes, dict(zip(ROADS, (0, 0, 0, 1))))
        self.assertEqual(cycle.final["North"].waiting, 45)

    def test_new_protection_mid_round_and_multiple_emergencies(self):
        initial = (Road(50, 0, 0), Road(2, 0, 1), Road(1, 110, 0), Road(3, 0, 1))
        phases = rounds.run(Scenario(initial, (QUIET,))).cycles[0].phases
        self.assertEqual([p.selected for p in phases], ["West", "South", "East", "North"])
        self.assertEqual(phases[0].classes["East"], 1)
        self.assertEqual(phases[1].classes["East"], 2)
        self.assertEqual(phases[2].before["East"].waiting, 132)
        self.assertIn("protection", phases[2].reason)

    def test_no_service_then_partial_round(self):
        new = Arrivals((8, 0, 0, 1), (0, 0, 0, 1))
        batch = rounds.run(Scenario((EMPTY,)*4, (new, QUIET)))
        a, b = batch.cycles
        self.assertFalse(a.phases)
        self.assertEqual(a.totals, rounds.Totals(0, 0, 9, 1))
        self.assertEqual([p.selected for p in b.phases], ["West", "North"])
        self.assertEqual(b.phases[0].before, a.final)
        self.assertEqual(b.phases[0].served, 1)
        scene = timeline(batch)[0]
        self.assertEqual(scene.kind, "arrivals")
        self.assertFalse(list(positions("West", EMPTY, 400, scene, 0)))
        car, = positions("West", EMPTY, 400, scene, 1.1)
        self.assertTrue(car[-1])
        self.assertLess(car[2], -122)

    def test_maximum_report(self):
        scenario = Scenario((Road(10000, 100000, 1),)*4, (Arrivals((200,)*4, (1,)*4),)*5)
        batch = rounds.run(scenario)
        self.assertEqual(batch.totals, rounds.Totals(800, 400, 4000, 20))
        self.assertEqual([r.vehicles for r in batch.final.values()], [10900]*4)
        self.assertLess(len(batch.report), 32768)
        self.assertEqual(rounds.parse(batch.report), batch)

    def test_invalid_report_and_missing_engine(self):
        for text in (self.batch.report[:-60], self.batch.report.replace("PHASE 2 West", "PHASE 2 South"),
                     self.batch.report.replace("Served: 142", "Served: 141")):
            with self.assertRaises(ValueError):
                rounds.parse(text)
        with patch.object(rounds, "JAR", rounds.ROOT / "missing-mars-test.jar"):
            with self.assertRaises(FileNotFoundError):
                rounds.run(EXAMPLE)

    def test_every_departure_spacing_and_conflicts(self):
        # Sample the entire run, including early and late departures, at 20 Hz.
        scenes = timeline(self.batch)
        crossings = 0
        for k, scene in enumerate(scenes):
            if not scene.active:
                continue
            self.assertEqual(scenes[k+1].kind, "clear")
            self.assertIsNone(scenes[k+1].active)
            name = scene.active
            passed = set()
            stationary = {r: list(positions(r, q, 340, scene, 0))
                          for r, q in scene.queues.items() if r != name}
            extent = 230 if name in ("North", "South") else 400
            for frame in range(scene.duration*20 + 1):
                t = frame/20
                cars = list(positions(name, scene.queues[name], extent, scene, t))
                for serial, x, y, _ in cars:
                    self.assertIn(x, (-51, -19))
                    if y > extent-25:
                        passed.add(serial)
                for lane in (-51, -19):
                    coords = [y for _, x, y, _ in cars if x == lane]
                    self.assertTrue(all(a-b >= 40 for a, b in zip(coords, coords[1:])))
                for r, parked in stationary.items():
                    self.assertEqual(list(positions(r, scene.queues[r], 340, scene, t)), parked)
            self.assertEqual(len(passed), scene.phase.served)
            clear = scenes[k+1]
            self.assertEqual(cars, list(positions(name, clear.queues[name], extent, clear, 0)))
            crossings += len(passed)
        self.assertEqual(crossings, self.batch.totals.served)
