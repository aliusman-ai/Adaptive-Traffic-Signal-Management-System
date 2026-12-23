"""Replay MIPS events on two lanes per approach. Coordinates are metres and seconds."""
from dataclasses import dataclass, replace

from gui.playback import timeline, target
from traffic_engine.inputs import ROADS

STOP = -14.0
GAP = 6.2
LIMIT = 148
LANES = (1.82, 5.46)
RATES = (.5, 1, 2, 4)


def distance(age):
    """Accelerate from rest for two seconds, then cruise at 13 m/s."""
    t = max(0, age)
    return 3.25*t*t if t < 2 else 13*(t-1)


def smooth(p):
    p = max(0, min(1, p))
    return p*p*(3-2*p)


@dataclass(frozen=True)
class Car:
    road: str
    serial: int
    y: float
    ambulance: bool
    flashing: bool

    @property
    def x(self):
        return LANES[self.serial % 2]


@dataclass(frozen=True)
class Trip:
    road: str
    serial: int
    start: float
    cycle: int
    phase: int

    def progress(self, now):
        return STOP + distance(now-self.start)


class Replay:
    """Absolute timeline permits deterministic seeking, including cars leaving earlier greens."""
    def __init__(self, batch):
        self.batch = batch
        self.scenes = timeline(batch)
        self.starts = []
        self.trips = []
        self.rescue = {(r, 0) for r in ROADS if batch.initial[r].emergency}
        self.arrival_ids = {}
        elapsed = 0
        for i, scene in enumerate(self.scenes):
            self.starts.append(elapsed)
            if scene.active:
                phase = scene.phase
                # MIPS determines the count and duration. Reserve enough animation
                # time for the last vehicle's rear to clear the far stop line.
                interval = (phase.green_seconds-3.7)/max(1, phase.served-1)
                for j in range(phase.served):
                    self.trips.append(Trip(scene.active, scene.offsets[scene.active]+j,
                                           elapsed+interval*j, scene.cycle.number, phase.number))
            elif scene.kind == "arrivals":
                for road in ROADS:
                    if scene.cycle.final[road].emergency:
                        serial = scene.offsets[road]+scene.queues[road].vehicles
                        self.rescue.add((road,serial))
                        self.arrival_ids[road,scene.cycle.number] = serial
                if scene.cycle.totals.arrivals:
                    scene = replace(scene, duration=9.0)
                    self.scenes[i] = scene
            elapsed += scene.duration
        self.launch = {(t.road,t.serial):t.start for t in self.trips}
        self.speed = 1
        self.index = 0
        self.elapsed = 0
        self.playing = False

    @property
    def scene(self):
        return self.scenes[self.index]

    @property
    def now(self):
        return self.starts[self.index]+self.elapsed

    @property
    def complete(self):
        return self.scene.kind == "done"

    def seek(self, index):
        if index is not None:
            self.index, self.elapsed = index, 0
            if self.complete:
                self.playing = False

    def navigate(self, unit, direction):
        self.seek(target(self.scenes, self.index, unit, direction))

    def restart(self):
        self.seek(0)
        self.playing = True

    def toggle(self):
        if self.complete:
            self.restart()
        else:
            self.playing = not self.playing

    def advance(self, seconds):
        if not self.playing:
            return
        self.elapsed += seconds*self.speed
        while not self.complete and self.elapsed >= self.scene.duration:
            self.elapsed -= self.scene.duration
            self.index += 1
        if self.complete:
            self.elapsed = 0
            self.playing = False

    def moving(self):
        """Include departed traffic beyond the junction, in its own outbound lanes."""
        now = self.now
        for trip in self.trips:
            if trip.start <= now and trip.progress(now) < LIMIT:
                yield trip

    def crossed(self):
        scene = self.scene
        if not scene.active:
            return 0
        return sum(trip.cycle == scene.cycle.number and trip.road == scene.active
                   and trip.progress(self.now) >= -13.1 for trip in self.trips)

    def queues(self):
        scene = self.scene
        if scene.kind == "arrivals" and self.elapsed >= scene.duration*.92:
            return scene.cycle.final
        if scene.active:
            road = scene.active
            start = scene.queues[road]
            n = self.crossed()
            return {**scene.queues, road: replace(start, vehicles=start.vehicles-n,
                                                  emergency=start.emergency if not n else 0)}
        return scene.queues

    def cars(self):
        scene, now = self.scene, self.now
        moving = {}
        for trip in self.moving():
            moving[trip.road,trip.serial] = trip.progress(now)
            if trip.serial < scene.offsets[trip.road]:
                yield self.car(trip.road, trip.serial, trip.progress(now))
        for road in ROADS:
            offset = scene.offsets[road]
            n = scene.queues[road].vehicles
            incoming = scene.kind == "arrivals"
            size = scene.cycle.final[road].vehicles if incoming else n
            # Only materialize the visible queue plus this phase's departures.
            served = scene.phase.served if road == scene.active else 0
            gaps = [0., 0.]
            for i in range(min(size, 2*int(LIMIT/GAP)+served)):
                serial = offset+i
                lane = serial % 2
                if i < served:
                    # Maintain the final position for trips already beyond the fog.
                    y = moving.get((road,serial))
                    if y is None:
                        if now >= self.launch[road,serial]:
                            continue
                        y = STOP
                    advance = y-STOP
                else:
                    advance = 0
                y = STOP - gaps[lane] + advance
                # Follow the preceding car into its parking space and brake gently.
                gaps[lane] += GAP*(1-smooth(advance/(GAP*1.55)))
                if i >= n:
                    p = min(1, self.elapsed/(scene.duration*.92))
                    remaining = (1-p/.85) if p < .70 else (1-p)**2/.51
                    y -= (LIMIT+STOP)*remaining
                if -LIMIT <= y < LIMIT:
                    yield self.car(road, serial, y)

    def car(self, road, serial, y):
        rescue = (road,serial) in self.rescue
        cycle = self.scene.cycle.number
        # Step 7 has a road-level request. Keep the ambulance in its own lane,
        # but stop its beacon after the road receives service.
        arriving = self.scene.kind == "arrivals"
        requesting = (self.arrival_ids.get((road,cycle)) == serial if arriving else
                      (self.arrival_ids.get((road,cycle-1), 0 if cycle == 1 else None) == serial
                       and self.scene.queues[road].emergency))
        return Car(road,serial,y,rescue,bool(rescue and requesting))
