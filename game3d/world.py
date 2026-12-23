"""Panda scene graph, retained vehicle meshes and perspective cameras."""
from math import cos, radians, sin

from panda3d.core import Point3

from .city import City, HEADINGS
from .mesh import Mesh, rgb
from .models import PAINT, vehicle

MODES = ("Intersection", "Chase", "Free")


class World:
    def __init__(self, base, shadows=True):
        self.base = base
        base.disableMouse()
        base.camLens.setNearFar(.22, 245)
        self.city = City(base, shadows)
        self.models = [vehicle(c, suv=i%3 == 2) for i,c in enumerate(PAINT)]
        self.ambulance = vehicle("ffffff", rescue=True)
        self.nodes = {}
        self.beacons = {}
        self.mode = 0
        self.drag = None
        self.azimuth, self.elevation, self.radius = 38, 42, 49
        self.last_scene = None
        self.last_mode = None
        self.focus = None
        base.accept("mouse1", self.begin_drag)
        base.accept("mouse1-up", self.end_drag)
        base.accept("wheel_up", self.zoom, [.9])
        base.accept("wheel_down", self.zoom, [1.1])

    def begin_drag(self):
        mouse = self.base.mouseWatcherNode
        if self.mode == 2 and mouse.hasMouse() and mouse.getMouseY() > -.7:
            self.drag = tuple(mouse.getMouse())

    def end_drag(self):
        self.drag = None

    def zoom(self, factor):
        if self.mode == 2:
            self.radius = max(23,min(64,self.radius*factor))

    def change_camera(self):
        self.mode = (self.mode+1)%len(MODES)
        self.end_drag()

    def insert(self, car):
        key = car.road, car.serial
        palette = (list(HEADINGS).index(car.road)*3 + car.serial*5 + car.serial//4) % len(PAINT)
        parent = self.city.arms[car.road].attachNewNode(f"{car.road}-{car.serial}")
        (self.ambulance if car.ambulance else self.models[palette]).instanceTo(parent)
        if car.ambulance:
            lamps = []
            for x in (-.42,.42):
                beacon = Mesh("beacon")
                beacon.box(x,.57,2.53,.67,.32,.23,"ffffff",.045)
                node = beacon.node()
                node.reparentTo(parent)
                node.setLightOff(2)
                node.setShaderOff(2)
                lamps.append(node)
            self.beacons[key] = lamps
        self.nodes[key] = parent
        return parent

    def draw(self, replay, dt=0):
        scene = replay.scene
        self.city.select(scene.active)
        visible = set()
        for car in replay.cars():
            key = car.road, car.serial
            visible.add(key)
            node = self.nodes.get(key) or self.insert(car)
            node.setPos(car.x, car.y, .035)
            if car.ambulance:
                flash = int(replay.now*5)%2
                for j,lamp in enumerate(self.beacons[key]):
                    lit = ("ff172a","228aff")[j]
                    dark = ("812739","234781")[j]
                    lamp.setColor(*rgb(lit if car.flashing and flash == j else dark))
        for key in self.nodes.keys()-visible:
            self.nodes.pop(key).removeNode()
            self.beacons.pop(key,None)
        self.camera(replay, dt)

    def camera(self, replay, dt):
        scene = replay.scene
        camera = self.base.camera
        changed = self.last_mode != self.mode or self.last_scene is not scene
        self.last_scene, self.last_mode = scene, self.mode
        if self.mode == 2:
            mouse = self.base.mouseWatcherNode
            if self.drag and mouse.hasMouse():
                x,y = mouse.getMouse()
                self.azimuth += (self.drag[0]-x)*110
                self.elevation = max(16,min(73,self.elevation+(self.drag[1]-y)*75))
                self.drag = x,y
            angle, pitch = radians(self.azimuth), radians(self.elevation)
            r = self.radius*cos(pitch)
            eye = Point3(r*sin(angle),-r*cos(angle),self.radius*sin(pitch))
            aim = Point3(0,0,0)
        elif self.mode == 1 and scene.phase:
            road = scene.phase.selected
            # Follow the lead departure until it clears, then ease back to the
            # next crossing. Use a camera offset to avoid overhead signal heads.
            ys = [t.progress(replay.now) for t in replay.moving()
                  if t.road == road and t.cycle == scene.cycle.number]
            goal = max((y for y in ys if y < 25), default=min(25,min(ys,default=-14)))
            if changed or self.focus is None or dt == 0:
                self.focus = goal
            elif replay.playing:
                step = dt*replay.speed
                self.focus += max(-8*step,(goal-self.focus)*min(1,step*4))
            mat = self.city.arms[road].getMat(self.city.root)
            eye = mat.xformPoint(Point3(1.48,self.focus-11,5.65))
            aim = mat.xformPoint(Point3(3.42,self.focus+8,.25))
        else:
            eye, aim = Point3(7,-38,28), Point3(0,0,0)
        camera.setPos(eye)
        camera.lookAt(aim)
        if changed or self.mode == 2:
            self.base.camLens.setFov(74 if self.mode == 1 else 71)
            self.city.clear_sightline(eye)
