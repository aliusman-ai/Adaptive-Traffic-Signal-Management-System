"""Retain the road surface and move individual Canvas groups on each frame."""
from dataclasses import replace

from .intersection import ARMS, CARS, Intersection
from .playback import STOP, positions, travel
from .theme import INK, MINT, RED, font


class AnimatedMap(Intersection):
    def __init__(self, parent):
        super().__init__(parent)
        self.scene = None
        self.elapsed = 0
        self.sprites = {}
        self.group = None
        self.badges = {}
        self.badge_state = {}
        self.displayed = {}
        self.crossed = 0

    def present(self, initial, scene, elapsed):
        changed = scene is not self.scene or (scene is None and self.queues != initial)
        self.scene, self.elapsed = scene, elapsed
        self.queues = scene.queues if scene else initial
        self.selected = scene.active if scene else None
        if changed or not self.badges:
            self.draw()
        else:
            self.frame()

    def draw(self):
        self.sprites.clear()
        self.badges.clear()
        self.badge_state.clear()
        if not self.queues or min(self.winfo_width(), self.winfo_height()) < 50:
            self.displayed = self.queues
            return
        # Reuse the Phase 2 road markings and landscape, with live overlays.
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        self.cx, self.cy = w/2, h/2
        self.scale_factor = s = min(w/615, h/460)
        for radius, color in ((96, "#203f40"), (87, "#51616b"), (73, "#819099"), (70, "#293544")):
            self.create_rectangle(0, h/2-radius*s, w, h/2+radius*s, fill=color, outline="")
            self.create_rectangle(w/2-radius*s, 0, w/2+radius*s, h, fill=color, outline="")
        for i, name in enumerate(ARMS):
            self.quadrant = i
            self.park(self.extent(i+1), self.extent(i))
            self.road(self.extent(i), name == self.selected)
        for i, name in enumerate(ARMS):
            self.quadrant = i
            self.signal(name)
            self.make_badge(name)
        self.frame()

    def extent(self, arm):
        return (self.cx if arm % 2 else self.cy) / self.scale_factor

    def make_badge(self, name):
        s = self.scale_factor
        x, y = self.point(166, 46-self.extent(self.quadrant))
        # Keep labels upright even when the road is rotated.
        if self.quadrant % 2:
            x, y = self.point(135, 82-self.extent(self.quadrant))
        color = MINT if name == self.selected else INK
        self.create_rectangle(x-70*s, y-29*s, x+70*s, y+29*s, fill="#0b1a26",
                              outline=MINT if name == self.selected else "#416166", width=2)
        self.create_text(x-57*s, y-8*s, anchor="w", text=name, fill=color, font=font(int(15*s), True))
        total = self.create_text(x+57*s, y-8*s, anchor="e", fill=INK, font=font(int(17*s), True))
        note = self.create_text(x, y+13*s, font=font(max(10, int(12*s)), True))
        # A loading bar at the inbound edge remains visible even when the
        # physical tail of the queue (and the new cars) is beyond the canvas.
        pulse = self.create_line(0, 0, 0, 0, width=5*s, fill=MINT, state="hidden")
        self.badges[name] = total, note, pulse

    def rect(self, x, y, X, Y, color):
        self.create_rectangle(*self.point(x, y), *self.point(X, Y), fill=color,
                              outline="", tags=(self.group,) if self.group else ())

    def frame(self):
        visible = {}
        self.displayed = self.queues.copy()
        self.crossed = 0
        scene = self.scene
        for i, name in enumerate(ARMS):
            self.quadrant = i
            extent = self.extent(i)
            queue = self.queues[name]
            for serial, x, y, ambulance in positions(name, queue, extent, scene, self.elapsed):
                tag = f"car-{name}-{serial}-{int(ambulance)}"
                point = self.point(x, y)
                if tag in self.sprites:
                    old_x, old_y = self.sprites[tag]
                    if (old_x, old_y) != point:
                        self.move(tag, point[0]-old_x, point[1]-old_y)
                else:
                    self.group = tag
                    self.car(x, y, CARS[(i*2+serial) % len(CARS)], ambulance)
                    self.group = None
                visible[tag] = point
            if name == self.selected:
                # Count individual front bumpers crossing the stop bar, including cars
                # already offscreen. MIPS owns both endpoints and the number of trips.
                self.crossed = sum(d >= -99-STOP-16 for d in travel(scene.phase, self.elapsed, extent))
                self.displayed[name] = replace(queue, vehicles=queue.vehicles-self.crossed,
                                               emergency=0 if self.crossed else queue.emergency)
            arriving = scene and scene.kind == "arrivals"
            if arriving and self.elapsed >= scene.duration*.78:
                self.displayed[name] = scene.cycle.final[name]
            data = self.displayed[name]
            total, note, pulse = self.badges[name]
            if arriving:
                n = scene.cycle.final[name].vehicles - queue.vehicles
                message = f"+{n} arriving" if self.elapsed < scene.duration*.78 else f"+{n} arrivals"
                if scene.cycle.final[name].emergency:
                    message = f"+{n}  •  EMERGENCY"
                color = RED if scene.cycle.final[name].emergency else MINT
                if n:
                    progress = min(1, self.elapsed / (scene.duration*.78))
                    self.coords(pulse, *self.point(-65, -extent+4),
                                *self.point(-65+60*progress, -extent+4))
                    self.itemconfigure(pulse, fill=color, state="normal")
            elif data.emergency:
                message, color = "EMERGENCY", RED
            elif scene and scene.phase and scene.kind == "green" and scene.phase.classes[name] == 2:
                message, color = "120 s PROTECTION", "#ffce73"
            else:
                message, color = (f"{data.waiting} s wait", "#b4c9da")
            state = (data.vehicles, message, color)
            if self.badge_state.get(name) != state:
                self.itemconfigure(total, text=data.vehicles)
                self.itemconfigure(note, text=message, fill=color)
                self.badge_state[name] = state
        for tag in self.sprites.keys() - visible.keys():
            self.delete(tag)
        self.sprites = visible
