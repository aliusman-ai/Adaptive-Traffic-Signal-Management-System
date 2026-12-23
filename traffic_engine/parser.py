"""Read MARS console records and check the fields shared with its report."""
import re
from collections import deque
from dataclasses import dataclass

from .inputs import ROADS, Road

REASONS = {
    "Emergency vehicle priority": "emergency priority",
    "Waiting-time protection (120+ seconds)": "120+ sec waiting protection",
    "Highest normal priority score": "normal priority",
}


@dataclass
class Cycle:
    number: int
    scores: dict[str, int]
    selected: str | None
    reason: str | None
    green_seconds: int
    served: int
    remaining_before_arrivals: int | None
    arrivals: int
    emergency_arrivals: dict[str, int]
    queues: dict[str, Road]


@dataclass
class Summary:
    cycles: int
    served: int
    arrivals: int
    emergency_requests: int
    green_seconds: int
    queues: dict[str, Road]


@dataclass
class Simulation:
    initial: dict[str, Road]
    cycles: list[Cycle]
    summary: Summary


class Lines:
    def __init__(self, text: str):
        self.lines = deque(line.strip() for line in text.splitlines() if line.strip())

    def match(self, pattern: str) -> tuple[str, ...]:
        line = self.lines.popleft() if self.lines else "<end of output>"
        found = re.fullmatch(pattern, line)
        if not found:
            raise ValueError(f"Expected {pattern!r}, got {line!r}")
        return found.groups()

    def number(self, label: str, suffix: str = "") -> int:
        return int(self.match(re.escape(label) + r": (\d+)" + suffix)[0])

    def roads(self, prefix: str) -> dict[str, Road]:
        result = {}
        for name in ROADS:
            fields = self.match(prefix + name + r" \| Vehicles: (\d+) \| Waiting: (\d+) sec \| Emergency: ([01])")
            result[name] = Road(*map(int, fields))
        return result

    def summary(self, report: bool = False) -> Summary:
        self.match("FINAL SUMMARY" if report else "=+ FINAL SUMMARY =+")
        totals = [self.number(label) for label in (
            "Cycles simulated", "Total vehicles served", "Total new arrivals",
            "New emergency requests during cycles", "Total green time (sec)",
        )]
        self.match("Final road queues and waiting counters:" if report else "Final road queues:")
        return Summary(*totals, self.roads("" if report else "Road: "))


def parse_console(text: str) -> Simulation:
    reader = Lines(text)
    reader.match("=== ADAPTIVE TRAFFIC SIGNAL SYSTEM ===")
    reader.match("Traffic data loaded from traffic.txt")
    initial = reader.roads("Road: ")
    cycles = []
    while reader.lines and "CYCLE " in reader.lines[0]:
        number = len(cycles) + 1
        reader.match(f"=+ CYCLE {number} =+")
        reader.match("--- PRIORITY SCORES ---")
        scores = {name: reader.number(name) for name in ROADS}
        if reader.lines and reader.lines[0].startswith("No roads"):
            reader.match(r"No roads have waiting vehicles\.")
            reader.match(r"No road has vehicles at the start of this cycle\.")
            selected = reason = remaining = None
            green = served = 0
        else:
            selected, = reader.match("Selected Road: (" + "|".join(ROADS) + ")")
            reason, = reader.match("Selection Reason: (.+)")
            if reason not in REASONS:
                raise ValueError(f"Unknown MARS reason {reason!r}")
            reader.match("--- ADAPTIVE GREEN-LIGHT PLAN ---")
            green = reader.number("Green signal duration", " sec")
            served = reader.number("Estimated vehicles served")
            remaining = reader.number("Estimated vehicles remaining")
        arrivals = reader.number("Vehicles newly arrived")
        flags = reader.match("Emergency requests newly arrived: " +
                             r"\s+".join(name + "=([01])" for name in ROADS))
        reader.match("Updated road queues after cycle:")
        cycles.append(Cycle(number, scores, selected, reason, green, served, remaining,
                            arrivals, dict(zip(ROADS, map(int, flags))), reader.roads("Road: ")))
    summary = reader.summary()
    reader.match(r"Report saved: .*report\.txt")
    if reader.lines or not 1 <= len(cycles) <= 5 or summary.cycles != len(cycles):
        raise ValueError("Unexpected cycle count or trailing MARS output")
    if summary.queues != cycles[-1].queues:
        raise ValueError("Final queues differ from the last cycle")
    return Simulation(initial, cycles, summary)


def verify_report(simulation: Simulation, text: str) -> None:
    reader = Lines(text)
    reader.match("ADAPTIVE TRAFFIC SIGNAL MANAGEMENT SYSTEM")
    reader.match("SIMULATION REPORT")
    for cycle in simulation.cycles:
        selection = f"{cycle.selected} ({REASONS[cycle.reason]})" if cycle.reason else "None"
        reader.match(re.escape(
            f"Cycle {cycle.number} | Selected: {selection} | Green: {cycle.green_seconds} sec"
            f" | Served: {cycle.served} | Arrivals: {cycle.arrivals}"
        ))
        reader.match("Queues: " + r"\s+".join(f"{r}={cycle.queues[r].vehicles}" for r in ROADS))
        reader.match("Emergency arrivals: " + r"\s+".join(
            f"{r}={cycle.emergency_arrivals[r]}" for r in ROADS))
    if reader.summary(report=True) != simulation.summary or reader.lines:
        raise ValueError("Report summary differs from MARS console")
