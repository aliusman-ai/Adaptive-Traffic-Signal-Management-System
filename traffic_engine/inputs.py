"""Step 7 file format. All sequences follow ROADS order."""
from dataclasses import dataclass
from pathlib import Path

ROADS = ("North", "South", "East", "West")


@dataclass(frozen=True)
class Road:
    vehicles: int
    waiting: int
    emergency: int


@dataclass(frozen=True)
class Arrivals:
    # Counts include any emergency vehicles. Flags indicate presence.
    counts: tuple[int, ...]
    flags: tuple[int, ...]


def check(name: str, value: int, maximum: int) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer from 0 to {maximum}")


@dataclass(frozen=True)
class Scenario:
    initial: tuple[Road, ...]
    cycles: tuple[Arrivals, ...]

    def to_text(self) -> str:
        if len(self.initial) != 4 or not 1 <= len(self.cycles) <= 5:
            raise ValueError("Expected four roads and 1–5 cycles")
        lines = []
        for name, road in zip(ROADS, self.initial):
            check(f"{name} vehicles", road.vehicles, 10000)
            check(f"{name} waiting", road.waiting, 100000)
            check(f"{name} emergency", road.emergency, int(road.vehicles > 0))
            lines.append(f"{road.vehicles} {road.waiting} {road.emergency}")
        lines.append(str(len(self.cycles)))
        for number, cycle in enumerate(self.cycles, 1):
            if len(cycle.counts) != 4 or len(cycle.flags) != 4:
                raise ValueError(f"Cycle {number} needs four counts and four flags")
            for name, count, flag in zip(ROADS, cycle.counts, cycle.flags):
                check(f"Cycle {number} {name} arrivals", count, 200)
                check(f"Cycle {number} {name} emergency", flag, int(count > 0))
            lines.extend([" ".join(map(str, cycle.counts)), " ".join(map(str, cycle.flags)), ""])
        return "\n".join(lines)

    def write(self, path: Path) -> None:
        path.write_bytes(self.to_text().encode("ascii"))

    @classmethod
    def read(cls, path: Path) -> "Scenario":
        tokens = path.read_text(encoding="ascii").split()
        if len(tokens) < 13 or not all(token.isdecimal() for token in tokens):
            raise ValueError("Expected unsigned integers in Step 7 input")
        data = tuple(map(int, tokens))
        if len(data) != 13 + 8 * data[12]:
            raise ValueError("Cycle count does not match arrival rows")
        initial = tuple(Road(*data[i:i+3]) for i in range(0, 12, 3))
        cycles = tuple(Arrivals(data[i:i+4], data[i+4:i+8]) for i in range(13, len(data), 8))
        scenario = cls(initial, cycles)
        scenario.to_text()  # Apply the same validation as structured input.
        return scenario
