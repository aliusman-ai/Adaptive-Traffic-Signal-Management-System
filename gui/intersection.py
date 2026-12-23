"""Top-down junction. Car sprites are a capped preview of the displayed queues."""
import tkinter as tk
from .theme import INK, MINT, RED, font

ASPHALT = "#293544"
CURB = "#819099"
PAINT = "#b0bec9"
CARS = ("#64acf8", "#fbb957", "#e3edf6", "#b096fa", "#fa7668", "#40c2b1")
ARMS = ("North", "East", "South", "West")


class Intersection(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg="#143135", bd=0, highlightthickness=0, width=1, height=1)
        self.queues = {}
        self.selected = None
        self.bind("<Configure>", lambda _: self.draw())

    def show(self, queues, selected):
        self.queues, self.selected = queues, selected
        self.draw()

    def draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if not self.queues or min(w, h) < 50:
            return
        self.delete("all")
        self.cx, self.cy = w/2, h/2
        self.scale_factor = s = min(w/615, h/460)
        self.quadrant = 0
        # Grass, paved verges and the two asphalt strips.
        for radius, color in ((96, "#203f40"), (87, "#51616b"), (73, CURB), (70, ASPHALT)):
            self.create_rectangle(0, h/2-radius*s, w, h/2+radius*s, fill=color, outline="")
            self.create_rectangle(w/2-radius*s, 0, w/2+radius*s, h, fill=color, outline="")
        for i, name in enumerate(ARMS):
            self.quadrant = i
            length = (self.cx if i % 2 else self.cy)/s
            width = (self.cy if i % 2 else self.cx)/s
            self.park(width, length)
            self.road(length, name == self.selected)
        if self.selected:
            self.quadrant = ARMS.index(self.selected)
            self.rect(-58, -69, -12, 69, "#23504e")
            self.line(-35, -68, -35, 60, MINT, 3, arrow="last",
                      arrowshape=(12*s, 15*s, 6*s))
        for i, name in enumerate(ARMS):
            self.quadrant = i
            road = self.queues[name]
            length = (self.cx if i % 2 else self.cy)/s
            for j in range(min(road.vehicles, 2*int((length-100)/41))):
                self.car(-51 + (j % 2)*32, -122 - (j//2)*41,
                         CARS[(i*2 + j) % len(CARS)], j == 0 and road.emergency)
            self.signal(name)
            self.badge(name, road, w, h)

    def point(self, x, y):
        # Rotate local north-facing geometry clockwise, keeping labels upright.
        x, y = ((x, y), (-y, x), (-x, -y), (y, -x))[self.quadrant]
        return self.cx+x*self.scale_factor, self.cy+y*self.scale_factor

    def rect(self, x, y, X, Y, color):
        self.create_rectangle(*self.point(x, y), *self.point(X, Y), fill=color, outline="")

    def line(self, x, y, X, Y, color, thickness=1, **kwargs):
        self.create_line(*self.point(x, y), *self.point(X, Y), fill=color,
                         width=max(1, thickness*self.scale_factor), **kwargs)

    def dot(self, x, y, r, color, **kwargs):
        self.create_oval(*self.point(x-r, y-r), *self.point(x+r, y+r), fill=color, outline="", **kwargs)

    def park(self, width, length):
        for n in range(96, int(length)+20, 23):
            self.line(-86, -n, -74, -n, "#3d515c")
        for n in range(96, int(width)+20, 23):
            self.line(-n, -86, -n, -74, "#3d515c")
        for x in range(124, int(width)+30, 57):
            for y in range(133, int(length)+30, 57):
                shift = (x*3 + y*7) % 19
                if shift % 4 == 0:
                    continue
                a, b, r = -x-shift+8, -y+shift-9, 11+shift/3
                self.dot(a+4, b+6, r+2, "#0d272c")
                self.dot(a, b, r, "#1b5149")
                self.dot(a-3, b-3, r*.78, "#246455")
                self.dot(a-6, b-5, r*.45, "#30735e")

    def road(self, length, active):
        if active:
            self.rect(-66, -length, -4, -73, "#1a4847")
        for x in (-66, 66):
            self.line(x, -length, x, -72, MINT if active and x < 0 else PAINT, 1.6)
        for x in (-2, 2):
            self.line(x, -length, x, -94, "#efb456", 1.6)
        for x in (-35, 35):
            for y in range(108, int(length)+15, 29):
                self.rect(x-1, -y, x+1, -y-14, "#8292a4")
        for x in range(-63, 64, 10):
            self.rect(x, -90, x+6, -76, PAINT)
        self.rect(-66, -99, -3, -95, MINT if active else INK)
        for x in (18, 51):
            self.line(x, -129, x, -153, "#94a5b5", 2.5, arrow="last")

    def car(self, x, y, color, emergency):
        body = "#ffffff" if emergency else color
        self.rect(x-10, y-16, x+11, y+19, "#101a26")
        self.rect(x-9, y-14, x+9, y+14, body)
        self.rect(x-7, y-16, x+7, y+16, body)
        self.rect(x-7, y-10, x+7, y+10, "#14283a")
        self.rect(x-6, y-6, x+6, y+5, body)
        self.rect(x-5, y+6, x+5, y+8, "#35546a")
        for a in (-7, 4):
            self.rect(x+a, y-15, x+a+3, y-13, "#ff4d57")
            self.rect(x+a, y+13, x+a+3, y+15, "#fff9b9")
        if emergency:
            self.rect(x-9, y+3, x, y+7, "#ff354f")
            self.rect(x, y+3, x+9, y+7, "#368aff")
            self.rect(x-4, y-4, x+4, y-2, "#f02e46")
            self.rect(x-1, y-7, x+1, y+1, "#f02e46")

    def signal(self, name):
        green = name == self.selected
        x, y = self.point(-110, -114)
        s = self.scale_factor
        self.create_rectangle(x-13*s, y-34*s, x+13*s, y+34*s, fill="#08111d", outline=CURB)
        for offset, color in [(-21, "#522735" if green else "#ff5267"), (0, "#534330"),
                              (21, MINT if green else "#194039")]:
            cy = y + offset*s
            radius = (9 if color in (MINT, "#ff5267") else 7)*s
            self.create_oval(x-radius, cy-radius, x+radius, cy+radius, fill=color,
                             outline="", tags=(f"signal-{name}",))

    def badge(self, name, road, w, h):
        s = self.scale_factor
        active = self.selected == name
        x, y = {
            "North": (self.cx+163*s, 45*s), "South": (self.cx-163*s, h-45*s),
            "East": (w-78*s, self.cy+131*s), "West": (78*s, self.cy-131*s)
        }[name]
        edge = MINT if active else "#416166"
        self.create_rectangle(x-65*s, y-26*s, x+65*s, y+26*s, fill="#0c1b26", outline=edge, width=2)
        self.create_text(x-52*s, y, anchor="w", text=name, fill=MINT if active else INK,
                         font=font(max(12, int(15*s)), True))
        self.create_text(x+52*s, y, anchor="e", text=str(road.vehicles), fill=INK,
                         font=font(max(12, int(16*s)), True))
        if road.emergency:
            self.create_rectangle(x-65*s, y+12*s, x+65*s, y+31*s, fill="#562536", outline="")
            self.create_text(x, y+21*s, text="!   EMERGENCY", fill=RED,
                             font=font(max(10, int(11*s)), True))
