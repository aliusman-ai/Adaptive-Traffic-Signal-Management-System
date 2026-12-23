"""Deterministic presentation of MIPS records. All times here are replay seconds."""
from dataclasses import dataclass
from traffic_engine.inputs import ROADS
from traffic_engine.rounds import Batch, Phase, Round

CLEARANCE = 0.8
ARRIVAL_TIME = 3.0
STOP = -122
SPACING = 44
DESTINATION = {"North": "South", "South": "North", "West": "East", "East": "West"}


@dataclass(frozen=True)
class Scene:
    kind: str
    cycle: Round
    phase: Phase | None
    duration: float
    offsets: dict[str, int]   # Stable car identities across scene boundaries

    @property
    def queues(self):
        if self.kind == "green":
            return self.phase.before
        if self.kind == "clear":
            return self.phase.after
        if self.kind == "arrivals" and self.cycle.phases:
            return self.cycle.phases[-1].after
        return self.cycle.final if self.kind == "done" else self.cycle.initial

    @property
    def active(self):
        return self.phase.selected if self.kind == "green" else None


def timeline(batch: Batch):
    scenes = []
    offsets = dict.fromkeys(ROADS, 0)
    for cycle in batch.cycles:
        for phase in cycle.phases:
            scenes.append(Scene("green", cycle, phase, phase.green_seconds, offsets.copy()))
            offsets[phase.selected] += phase.served
            scenes.append(Scene("clear", cycle, phase, CLEARANCE, offsets.copy()))
        scenes.append(Scene("arrivals", cycle, None, ARRIVAL_TIME, offsets.copy()))
    scenes.append(Scene("done", batch.cycles[-1], None, 0, offsets))
    return scenes


def target(scenes, index, unit, direction):
    """Skip visual clearances. Empty rounds remain reachable via their arrival event."""
    here = scenes[index]
    for i in range(index+direction, len(scenes) if direction > 0 else -1, direction):
        candidate = scenes[i]
        if unit == "cycle":
            if candidate.cycle.number == here.cycle.number + direction:
                return next(j for j, s in enumerate(scenes) if s.cycle is candidate.cycle)
        elif candidate.kind == "green" and candidate.phase is not here.phase:
            return i
    return None


def travel(phase, elapsed, extent):
    """One eased launch per served sprite. The last car exits before all-red."""
    journey = min(6.0, phase.green_seconds * .5)
    interval = (phase.green_seconds - journey) / max(1, phase.served - 1)
    distances = []
    for i in range(phase.served):
        progress = min(1, max(0, (elapsed - i*interval) / journey))
        # Quadratic acceleration into a constant cruise speed, joined at 25%.
        fraction = (2*progress**2 if progress < .25 else progress-.125) / .875
        distances.append((extent + 26 - STOP)*fraction)
    return distances


def positions(road, count, extent, scene=None, elapsed=0):
    """Yield (identity, lane center, longitudinal position, ambulance) in local coordinates.

    Two parallel inbound lanes. A following vehicle fills exactly the space
    vacated by its predecessor. The offscreen tail is never materialized.
    """
    offset = scene.offsets[road] if scene else 0
    distances = travel(scene.phase, elapsed, extent) if scene and scene.active == road else []
    n = count.vehicles
    shift = 0
    if scene and scene.kind == "arrivals":
        n = scene.cycle.final[road].vehicles
        p = min(1, elapsed / (scene.duration * .78))
        shift = (extent + 24 + STOP) * (1 - p)**2
    limit = 2 * (int((extent + STOP + 24) / SPACING) + 1)
    # Retain lane parity when an odd number of cars has departed.
    gaps = [0, 0]
    for i in range(min(n, limit + len(distances))):
        lane = (offset + i) % 2
        distance = distances[i] if i < len(distances) else 0
        y = STOP - gaps[lane] + distance
        gaps[lane] += max(0, SPACING - distance)
        if i >= count.vehicles:
            y -= shift
        if abs(y) <= extent+20:
            emergency = count.emergency
            if scene and scene.kind == "arrivals" and (not count.vehicles or shift == 0):
                emergency = scene.cycle.final[road].emergency
            yield offset+i, -51 + lane*32, y, bool(i == 0 and emergency)
