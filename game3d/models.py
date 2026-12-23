"""Original car, rescue van and signal meshes. Local forward is +Y."""
from .mesh import Mesh

PAINT = ("e95b42", "2e9dd9", "ffbd39", "f3f1dd", "7664c9", "28b398", "235283", "df456c")
DARK = "172535"
GLASS = "29465d"


def vehicle(color, rescue=False, suv=False):
    m = Mesh("ambulance" if rescue else "car")
    if rescue:
        color = "f6f5ec"
    # Undercarriage, bumpers, belt line and chamfered hood.
    m.box(0, 0, .33, 1.82, 4.15, .25, DARK, .18)
    m.loft([m.ring(0, 0, z, w, d, .18) for z,w,d in
            ((.38,1.92,4.32), (.77,1.96,4.38), (.99,1.87,4.08))], color)
    roof = 1.67 if suv else 1.48
    if rescue:
        m.box(0, -.63, 1.39, 1.96, 3.0, 1.86, color, .08)
        m.box(0, -.63, 1.03, 1.985, 3.03, .2, "ee4339")
        m.box(0, 1.11, 1.38, 1.8, .96, .86, GLASS, .08)
        m.box(0, 1.1, 1.85, 1.87, 1.07, .12, color)
        for x in (-.99, .99, 0):
            y = -.63 if x else -2.16
            m.box(x,y,1.68,.03 if x else .62,.62 if x else .03,.2,"e73637")
            m.box(x,y,1.68,.035 if x else .2,.2 if x else .035,.62,"e73637")
        m.box(0,-.6,2.34,1,.3,.04,"ed3333")
        m.box(0,-.6,2.34,.3,1,.04,"ed3333")
        m.box(0,.57,2.38,1.54,.34,.1,DARK)
    else:
        back = -.3 if suv else -.19
        m.loft([m.ring(0,-.16,.98,1.84,3.26,.12),
                m.ring(0,back,roof,1.59,2.42 if suv else 1.95,.12)], GLASS)
        m.box(0,back,roof+.026,1.62,2.46 if suv else 1.98,.08,color,.15)
        for side in (-1,1):
            m.box(side*.86,-.24,(roof+1)/2,.15,.12,roof-.98,DARK)
            m.box(side*1.01,.73,1.07,.21,.17,.115,color)
            m.box(side*.57,-2.115,.84,.49,.16,.15,"ff443e")
            if suv:
                m.box(side*.62,back,roof+.11,.07,2,.08,DARK)
    for side in (-1,1):
        m.box(side*.61,2.13,.78,.48,.135,.18,"fff5c1")
        m.box(side*.61,-2.16,.68,.46,.105,.15,"fa313b")
        for y in (-1.36,1.36):
            m.cylinder(side*.9,y,.366,.367,.27,"18212c","x",12)
            m.cylinder(side*1.04,y,.366,.225,.021,"b9c7d0","x",10)
            m.cylinder(side*1.056,y,.366,.12,.02,"536576","x",8)
    m.box(0,2.18,.58,.83,.055,.23,DARK)
    m.box(0,-2.2,.6,.44,.035,.145,"fff7cd")
    return m.node()


def signal(arm):
    m = Mesh("signal mast")
    m.cylinder(8.1,-10.8,2.96,.11,5.92,"374759")
    m.box(8.1,-10.8,.45,.52,.52,.85,"586779")
    m.box(5.85,-10.8,5.78,4.7,.16,.17,"364457")
    m.box(3.62,-10.8,4.94,.84,.44,2.03,"ffc13b",.08)
    m.box(3.62,-10.99,4.94,.77,.16,1.96,"182634")
    m.node().reparentTo(arm)
    bulbs = []
    for z in (5.56,4.94,4.32):
        light = Mesh("lamp")
        light.cylinder(3.62,-10.8,z,.243,.71,"ffffff","y",14)
        bulb = light.node()
        bulb.reparentTo(arm)
        bulb.setLightOff(2)
        bulb.setShaderOff(2)
        bulbs.append(bulb)
    return bulbs
