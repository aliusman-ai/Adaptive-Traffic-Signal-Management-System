import unittest
from subprocess import TimeoutExpired
from unittest.mock import patch

from traffic_engine.inputs import Arrivals, Road, Scenario
from traffic_engine.mars import REFERENCE_REPORT, ROOT, run
from traffic_engine.parser import Summary, parse_console, verify_report

EXAMPLE = ROOT / "traffic.txt"
EMPTY = (Road(0, 0, 0),) * 4
ZERO = (0, 0, 0, 0)
QUIET = Arrivals(ZERO, ZERO)


class InputTests(unittest.TestCase):
    def test_bounds(self):
        scenario = Scenario((Road(10000, 100000, 1),) * 4,
                            (Arrivals((200,) * 4, (1,) * 4),))
        self.assertEqual(scenario.to_text().splitlines(),
                         ["10000 100000 1"] * 4 + ["1", "200 200 200 200", "1 1 1 1"])

    def test_invalid_inputs(self):
        for road in (Road(0, 0, 1), Road(10001, 0, 0), Road(1, -1, 0),
                     Road(1, 100001, 0), Road(1, 0, 2), Road(1.5, 0, 0)):
            with self.subTest(road=road), self.assertRaises(ValueError):
                Scenario((road,) * 4, (QUIET,)).to_text()
        for cycles in ((), (QUIET,) * 6, (Arrivals((201,) * 4, ZERO),),
                       (Arrivals(ZERO, (1,) * 4),), (Arrivals(ZERO, (0,)),)):
            with self.subTest(cycles=cycles), self.assertRaises(ValueError):
                Scenario(EMPTY, cycles).to_text()

    def test_timeout(self):
        with patch("traffic_engine.mars.subprocess.run", side_effect=TimeoutExpired("java", 1)):
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                run(Scenario(EMPTY, (QUIET,)))


class MarsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = run(Scenario.read(EXAMPLE))

    def test_original_files(self):
        self.assertEqual(self.example.scenario.to_text().split(),
                         EXAMPLE.read_text().split())
        self.assertEqual(self.example.report, REFERENCE_REPORT.read_text())

    def test_cycles(self):
        cycles = self.example.simulation.cycles
        self.assertEqual([(c.selected, c.green_seconds, c.served, c.arrivals,
                           c.remaining_before_arrivals) for c in cycles], [
            ("South", 22, 11, 7, 13), ("South", 17, 8, 6, 6),
            ("West", 14, 7, 10, 2), ("East", 38, 19, 5, 38), ("North", 32, 16, 7, 28)])
        self.assertEqual([tuple(c.scores.values()) for c in cycles], [
            (74, 55, 98, 28), (80, 28, 108, 30), (81, 18, 113, 34),
            (93, 19, 121, 8), (101, 27, 76, 13)])
        self.assertEqual(cycles[0].queues["South"], Road(14, 0, 1))
        self.assertEqual(cycles[0].queues["West"], Road(8, 147, 0))
        self.assertEqual(cycles[1].queues["South"], Road(9, 0, 0))

    def test_summary(self):
        self.assertEqual(self.example.simulation.summary, Summary(5, 61, 35, 1, 123, {
            "North": Road(29, 0, 0), "South": Road(11, 84, 0),
            "East": Road(42, 32, 0), "West": Road(7, 70, 0)}))

    def test_empty_then_emergency(self):
        arrivals = Arrivals((10, 0, 1, 0), (0, 0, 1, 0))
        first, second = run(Scenario(EMPTY, (arrivals, QUIET))).simulation.cycles
        self.assertEqual((first.selected, first.green_seconds, first.served), (None, 0, 0))
        self.assertEqual(first.emergency_arrivals["East"], 1)
        self.assertEqual(second.selected, "East")
        self.assertEqual(second.reason, "Emergency vehicle priority")

    def test_truncated_console(self):
        with self.assertRaises(ValueError):
            parse_console(self.example.console.split("FINAL SUMMARY")[0])

    def test_mismatched_report(self):
        with self.assertRaises(ValueError):
            verify_report(self.example.simulation, self.example.report.replace("Green: 22", "Green: 23"))
