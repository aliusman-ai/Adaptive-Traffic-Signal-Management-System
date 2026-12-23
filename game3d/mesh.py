"""Small procedural mesh builder. A complete vehicle or city block is one draw call."""
from functools import cache
from math import sin, cos, tau

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
                         GeomVertexWriter, NodePath, Vec3)


@cache
def rgb(color):
    return tuple(int(color[i:i+2], 16)/255 for i in (0, 2, 4)) + (1,)


class Mesh:
    def __init__(self, name):
        self.data = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        self.v, self.n, self.c = (GeomVertexWriter(self.data, key) for key in ("vertex", "normal", "color"))
        self.tris = GeomTriangles(Geom.UHStatic)
        self.tris.setIndexType(Geom.NTUint32)

    def face(self, color, *pts):
        a, b, c = map(Vec3, pts[:3])
        normal = (b-a).cross(c-a).normalized()
        start = self.v.getWriteRow()
        for p in pts:
            self.v.addData3(*p)
            self.n.addData3(normal)
            self.c.addData4(*rgb(color))
        for i in range(2, len(pts)):
            self.tris.addVertices(start, start+i-1, start+i)

    def loft(self, rings, color):
        """Join counterclockwise horizontal contours."""
        self.face(color, *reversed(rings[0]))
        for a, b in zip(rings, rings[1:]):
            for i in range(len(a)):
                self.face(color, a[i-1], a[i], b[i], b[i-1])
        self.face(color, *rings[-1])

    @staticmethod
    def ring(x, y, z, w, d, bevel=0):
        a, b = w/2, d/2
        if not bevel:
            return [(x-a,y-b,z), (x+a,y-b,z), (x+a,y+b,z), (x-a,y+b,z)]
        t = bevel
        return [(x+i, y+j, z) for i, j in (
            (-a+t,-b), (a-t,-b), (a,-b+t), (a,b-t), (a-t,b), (-a+t,b), (-a,b-t), (-a,-b+t))]

    def box(self, x, y, z, w, d, h, color, bevel=0):
        self.loft([self.ring(x, y, k, w, d, bevel) for k in (z-h/2, z+h/2)], color)

    def cylinder(self, x, y, z, r, length, color, axis="z", sides=10, top=None):
        rings = []
        for k, radius in [(-length/2, r), (length/2, r if top is None else top)]:
            ring = []
            for i in range(sides):
                a, b = radius*cos(tau*i/sides), radius*sin(tau*i/sides)
                dx, dy, dz = {"z": (a,b,k), "x": (k,a,b), "y": (b,k,a)}[axis]
                ring.append((x+dx, y+dy, z+dz))
            rings.append(ring)
        self.loft(rings, color)

    def node(self):
        geom = Geom(self.data)
        geom.addPrimitive(self.tris)
        node = GeomNode(self.data.getName())
        node.addGeom(geom)
        return NodePath(node)
