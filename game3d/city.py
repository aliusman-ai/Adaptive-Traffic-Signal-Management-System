"""A four-way junction in metres. Each arm has its own local +Y direction of travel."""
from random import Random

from panda3d.core import AmbientLight, AntialiasAttrib, DirectionalLight, Fog

from .mesh import Mesh, rgb
from .models import signal

HEADINGS = {"South": 0, "West": -90, "North": 180, "East": 90}
SKY = "a1dcf5"
WHITE = "fff8df"


def roads(m):
    m.box(0,-83.8,-.2,15.2,152.4,.4,"454e5c")
    for x in (-.16,.16):
        m.box(x,-85,.014,.125,148,.022,"ffc14c")
    for sign in (-1,1):
        m.box(sign*7.29,-85,.014,.14,148,.022,WHITE)
        for j in range(24):
            m.box(sign*3.65,-13.4-j*6,.016,.145,3,.025,"f4f1dc")
    for j in range(15):
        m.box(j-7,-9.1,.02,.55,2.1,.03,WHITE)
    m.box(3.78,-11,.018,6.96,.4,.03,WHITE)
    for x in (-5.45,-1.82,1.82,5.45):
        s = 1 if x > 0 else -1
        m.box(x,-17,.026,.21,2.4,.023,"e2e7dc")
        m.face("e2e7dc", (x-.69*s,-17+.8*s,.04),(x+.69*s,-17+.8*s,.04),(x,-17+2*s,.04))


def tree(m,x,y,rng):
    height = rng.uniform(2.9,4.5)
    m.cylinder(x,y,1.35,.185,2.6,"825640",sides=7)
    hue = rng.choice(("368861","45a569","70ac55","378469"))
    m.cylinder(x,y,height-.25,1.2,2.05,hue,sides=7,top=1.59)
    m.cylinder(x,y,height+1,1.59,.67,"7db955",sides=7,top=.78)
    m.cylinder(x+.92,y+.3,height-.26,.95,1.44,"59a350",sides=6,top=.68)


def street(m, rng):
    m.box(83.8,-83.8,-.23,152.4,152.4,.71,"86b16a")
    for k in range(2):
        for j in range(48):
            a, b = 9.93, -(9.1+3*j)
            x,y = (a,b) if not k else (-b,-a)
            m.box(x,y,.065,4.64 if not k else 2.95,2.95 if not k else 4.64,.29,"c9c8bc")
        for j in range(8):
            x, y = (9.25,-17-j*15) if not k else (17+j*15,-9.25)
            m.cylinder(x,y,3.24,.078,6.28,"415369",sides=8)
            m.box(x-1.28*(1-k),y+k*1.28,6.39,2.75 if not k else .13,
                  .13 if not k else 2.75,.14,"455061")
            m.box(x-2.42*(1-k),y+k*2.42,6.33,1 if not k else .43,
                  .43 if not k else 1,.17,"fff3d3")
            tree(m,11 if not k else x+5,y-5 if not k else -11,rng)
    m.box(7.69,-83.8,.16,.19,152.4,.35,"e3ded2")
    m.box(83.8,-7.69,.16,152.4,.19,.35,"e3ded2")
    m.box(12.7,-12.7,.47,3,3,.64,"b6a697",.23)
    m.box(12.7,-12.7,.84,2.85,2.85,.28,"589753",.21)
    tree(m,12.7,-12.7,rng)
    for j in range(4):
        m.box(15+j*.95,-11,.55,.18,.18,.87,"364657")
        m.box(15+j*.95,-11,.87,.195,.195,.09,"ffcb61")


def building(m, x, y, w, d, floors, rng):
    h = 4+floors*3.05
    facade = rng.choice(("e69268","f1cf93","f6e7d3","80bfc3","829db7","cc8062","f5d5af"))
    trim = rng.choice(("fbf1db","e9e6d4","fff9e9"))
    glass = rng.choice(("33536d","416783","345972","38647c"))
    accent = rng.choice(("e45736","147f85","e9a82c","334563"))
    m.box(x,y,h/2,w,d,h,facade,.32)
    m.box(x,y,h+.16,w+.48,d+.48,.34,trim)
    m.box(x,y,h+.36,w-.56,d-.56,.09,"83909d")
    m.box(x+1,y,h+1,3.1,3.5,1.4,"cdcfc8")
    m.box(x+1,y,h+1.78,3.4,3.7,.19,trim)
    for axis in (0,1):
        width = w if axis else d
        def front(u,z,length,height,depth,color):
            if axis:
                m.box(x+u,y+d/2,z,length,depth,height,color)
            else:
                m.box(x-w/2,y+u,z,depth,length,height,color)
        front(0,1.76,width-.8,3.11,.11,glass)
        front(0,3.55,width+.1,.31,.72,trim)
        n = int(width/3.1)
        for i in range(n):
            offset = width*((i+.5)/n-.5)
            front(offset,1.69,.21,3.4,.22,trim)
            front(offset,3.19,width/n-.025,.4,1.42,accent if i%2 or floors>5 else trim)
        for j in range(floors):
            z = 5.35+3.05*j
            if floors>5:
                front(0,z,width-.55,2.4,.1,glass)
                front(0,z-1.28,width-.23,.16,.23,trim)
            for i in range(n):
                offset = width*((i+.5)/n-.5)
                if floors>5:
                    front(offset,z,.16,2.4,.21,trim)
                else:
                    front(offset,z,1.84,1.95,.11,glass)
                    front(offset,z-.98,2.15,.16,.35,trim)
                    front(offset,z+.34,1.84,.12,.19,"93b7c6")


class City:
    def __init__(self, base, shadows=True):
        self.root = base.render.attachNewNode("City")
        self.arms, self.lights, self.strips = {}, {}, {}
        self.blocks = []
        self.active = ""
        base.setBackgroundColor(*rgb(SKY))
        fog = Fog("haze")
        fog.setColor(*rgb(SKY)[:3])
        fog.setLinearRange(40, 145)
        self.root.setFog(fog)
        self.root.setAntialias(AntialiasAttrib.MAuto)
        ambient = AmbientLight("sky")
        ambient.setColor((.58,.63,.72,1))
        self.root.setLight(self.root.attachNewNode(ambient))
        sun = DirectionalLight("sun")
        sun.setColor((.61,.55,.45,1))
        sun_np = self.root.attachNewNode(sun)
        sun_np.setPos(-32,-38,72)
        sun_np.lookAt(0,0,0)
        if shadows and base.win.getGsg().getSupportsBasicShaders():
            sun.setShadowCaster(True,2048,2048)
            sun.getLens().setFilmSize(90,90)
            sun.getLens().setNearFar(1,180)
            self.root.setShaderAuto()
        self.root.setLight(sun_np)
        rng = Random(121)
        ground = Mesh("ground")
        ground.box(0,0,-.27,15.2,15.2,.54,"454e5c")
        ground.node().reparentTo(self.root)
        for i,(name,heading) in enumerate(HEADINGS.items()):
            arm = self.root.attachNewNode(name)
            arm.setH(heading)
            self.arms[name] = arm
            paving = Mesh("street")
            roads(paving)
            street(paving,rng)
            paving.node().reparentTo(arm)
            self.lights[name] = signal(arm)
            line = Mesh("active stop line")
            line.box(3.78,-11,.055,6.96,.42,.035,"41ffd2")
            line.box(7.32,-19,.055,.16,16,.035,"41ffd2")
            strip = line.node()
            strip.setLightOff(2)
            strip.setShaderOff(2)
            strip.reparentTo(arm)
            self.strips[name] = strip
            for x,y in [(22,-22)] + [(v,-22) for v in range(40,132,18)] + [(22,-v) for v in range(40,132,18)]:
                block = Mesh("building")
                floors = (2,3,4,2)[i] if x == -y else rng.randint(2,9)
                building(block,x,y,15,15,floors,rng)
                node = block.node()
                node.reparentTo(arm)
                self.blocks.append((node,arm.getMat(self.root).xformPoint((x,y,0)),4+floors*3.05))
            skyline = Mesh("skyline")
            for j in range(17):
                x,y = rng.uniform(35,115),-rng.uniform(36,110)
                h = rng.uniform(15,48)
                skyline.box(x,y,h/2,13,14,h,rng.choice(("9fb4c4","adc4ce","a4b1bc")))
                skyline.box(x,y,h+1,7,9,2,"8199ae")
            skyline.node().reparentTo(arm)
        self.select(None)

    def select(self, name):
        if self.active == name:
            return
        self.active = name
        for road, lights in self.lights.items():
            colors = ("552433","624427","2aff8e") if road == name else ("ff292d","624427","123f3a")
            for lamp, color in zip(lights,colors):
                lamp.setColor(*rgb(color))
            strip = self.strips[road]
            strip.show() if name == road else strip.hide()

    def clear_sightline(self, eye):
        # Clip the segment from the junction to the eye against each facade.
        # Hide blocks that intersect it, even when the camera is outside them.
        for node, center, height in self.blocks:
            low, high = 0., min(1.,(height+3)/eye.z)
            for offset, axis in ((center.x,eye.x),(center.y,eye.y)):
                if abs(axis)<.001:
                    high = -1
                    break
                a,b = (offset-9)/axis,(offset+9)/axis
                low,high = max(low,min(a,b)),min(high,max(a,b))
            if low <= high:
                node.hide()
            else:
                node.show()
