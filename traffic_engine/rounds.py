"""Round engine: run the MIPS batch and decode its identical console and file records."""
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .inputs import Arrivals, ROADS, Road, Scenario
from .mars import JAR, ROOT
from .parser import Lines, REASONS

SOURCE = ROOT / "AdaptiveTrafficSystem_RoundBased.asm"
Queues = dict[str, Road]


@dataclass(frozen=True)
class Phase:
    number: int
    selected: str
    reason: str
    scores: dict[str, int]
    classes: dict[str, int]
    before: Queues
    green_seconds: int
    served: int
    after: Queues


@dataclass(frozen=True)
class Totals:
    green_seconds: int
    served: int
    arrivals: int
    emergency_requests: int


@dataclass(frozen=True)
class Round:
    number: int
    initial: Queues
    phases: tuple[Phase, ...]
    arrivals: Arrivals
    totals: Totals
    final: Queues


@dataclass(frozen=True)
class Batch:
    initial: Queues
    cycles: tuple[Round, ...]
    totals: Totals
    final: Queues
    report: str


class Reader(Lines):
    def vector(self, label, pattern=r"\d+"):
        values = self.match(label + ":" + f" ({pattern})" * 4)
        return tuple(map(int, values))

    def snapshot(self):
        columns = (self.vector("Queues"), self.vector("Waiting seconds"), self.vector("Pending", "[01]"))
        return dict(zip(ROADS, map(Road, *columns)))

    def totals(self):
        return Totals(self.number("Green seconds"), self.number("Served"),
                      self.number("Arrivals"), self.number("Emergency requests"))

    def phase(self, number, previous):
        name, = self.match(f"PHASE {number} (" + "|".join(ROADS) + ")")
        reason, = self.match("Reason: (.+)")
        scores = dict(zip(ROADS, self.vector("Scores")))
        classes = dict(zip(ROADS, self.vector("Classes", "[0-3]")))
        self.match("Before service")
        before = self.snapshot()
        green, served = self.number("Green seconds"), self.number("Served")
        self.match("After service")
        after = self.snapshot()
        if before != previous or reason not in REASONS or not classes[name]:
            raise ValueError(f"Invalid phase {number} selection or discontinuous queues")
        if not green or not served or before[name].vehicles - after[name].vehicles != served:
            raise ValueError(f"Inconsistent {name} service record")
        if any(after[r].vehicles != before[r].vehicles for r in ROADS if r != name):
            raise ValueError("Another queue changed during service")
        return Phase(number, name, reason, scores, classes, before, green, served, after)

    def cycle(self, number, initial):
        self.match(f"CYCLE {number}")
        phases = []
        previous = initial
        while self.lines and self.lines[0].startswith("PHASE"):
            phase = self.phase(len(phases)+1, previous)
            phases.append(phase)
            previous = phase.after
        if sorted(p.selected for p in phases) != sorted(r for r in ROADS if initial[r].vehicles):
            raise ValueError(f"Duplicate or missing phase in cycle {number}")
        self.match(f"END OF CYCLE {number}")
        arrivals = Arrivals(self.vector("New vehicles"), self.vector("New emergencies", "[01]"))
        totals = self.totals()
        final = self.snapshot()
        if any(final[r].vehicles - previous[r].vehicles != n or final[r].emergency != flag
               for r, n, flag in zip(ROADS, arrivals.counts, arrivals.flags)):
            raise ValueError(f"Arrival mismatch in cycle {number}")
        if totals != Totals(sum(p.green_seconds for p in phases), sum(p.served for p in phases),
                            sum(arrivals.counts), sum(arrivals.flags)):
            raise ValueError(f"Inconsistent cycle {number} totals")
        return Round(number, initial, tuple(phases), arrivals, totals, final)


def parse(report: str) -> Batch:
    reader = Reader(report)
    reader.match("ROUND SIGNAL REPORT")
    reader.match("Road order: North South East West")
    reader.match("Classes: 0 ineligible, 1 normal, 2 protected, 3 emergency")
    reader.match("INITIAL")
    initial = previous = reader.snapshot()
    cycles = []
    while reader.lines and reader.lines[0].startswith("CYCLE "):
        cycle = reader.cycle(len(cycles)+1, previous)
        cycles.append(cycle)
        previous = cycle.final
    reader.match("FINAL SUMMARY")
    reader.match(f"Cycles: {len(cycles)}")
    totals = reader.totals()
    final = reader.snapshot()
    if reader.lines or not 1 <= len(cycles) <= 5 or final != previous:
        raise ValueError("Invalid final summary")
    for field in Totals.__dataclass_fields__:
        if getattr(totals, field) != sum(getattr(c.totals, field) for c in cycles):
            raise ValueError(f"Invalid final total for {field}")
    return Batch(initial, tuple(cycles), totals, final, report)


def run(scenario: Scenario, timeout=30) -> Batch:
    for path in (JAR, SOURCE):
        if not path.is_file():
            raise FileNotFoundError(f"Missing MARS file: {path}")
    with TemporaryDirectory(prefix="traffic-rounds-") as directory:
        work = Path(directory)
        scenario.write(work / "traffic.txt")
        command = ["java", "-Djava.awt.headless=true", "-jar", str(JAR), "nc", "ae1", "se2", str(SOURCE)]
        try:
            result = subprocess.run(command, cwd=work, capture_output=True, text=True,
                                    errors="replace", timeout=timeout)
        except FileNotFoundError as exc:
            raise RuntimeError("Java executable not found on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"MARS timed out after {timeout} seconds") from exc
        path = work / "round_report.txt"
        if result.returncode or not path.is_file():
            raise RuntimeError(f"MARS failed ({result.returncode})\n{result.stdout}\n{result.stderr}")
        report = path.read_text(encoding="ascii")
    if report.strip() != result.stdout.strip():
        raise ValueError("The MARS console and round report differ")
    batch = parse(report)
    if (tuple(batch.initial.values()) != scenario.initial
            or tuple(c.arrivals for c in batch.cycles) != scenario.cycles):
        raise ValueError("MARS results differ from submitted inputs")
    return batch
