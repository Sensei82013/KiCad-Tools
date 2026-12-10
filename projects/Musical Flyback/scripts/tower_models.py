"""tower_models.py out_dir -- FreeCADCmd: simplified STEP models of the Musical Flyback tower connectors, drawn
from the Same Sky datasheets (the vendor CAD needs a terms click-through). Footprint frame: origin = jack axis,
X = KiCad x, Y = -KiCad y, Z up from the board's top surface (KiCad flips them for B.Cu). Solid order:
body, metal parts (for step_color.py)."""
import sys, os, Part, FreeCAD as App
V = App.Vector
out = sys.argv[-1]


def box(x0, x1, y0, y1, z0, z1):           # KiCad x/y ranges (y down), z up
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, -y1, z0))


def cyl(r, z0, z1, x=0, y=0):
    return Part.makeCylinder(r, z1 - z0, V(x, -y, z0))


def save(name, body, metal):
    Part.makeCompound([body] + metal).exportStep(os.path.join(out, name))
    print('wrote', name, body.BoundBox)


# PJ-044AH: 9.0 x 11.0 body, 14.2 tall, opening dia 6.5 with a 2.0 centre pin; axis 1.0 mm off the body centre
# towards pin 1; slotted pins 1 (0,-2.7) 3.5 wide, 2 (0,3.5) 3.0 wide, 3 (3.5,2.5) 2.5 wide, 3.0 long
b = box(-4.5, 4.5, -4.5, 6.5, 0, 14.2).cut(cyl(3.25, 4.5, 14.3))
pin = cyl(1.0, 4.5, 13.2)
legs = [box(-1.5, 1.5, -2.85, -2.55, -3.0, 0.5), box(-1.25, 1.25, 3.35, 3.65, -3.0, 0.5),
        box(2.5, 4.5, 2.35, 2.65, -3.0, 0.5)]
save('PJ-044AH.step', b, [pin.fuse(legs[0])] + legs[1:])

# SJ3-35053A: 10.6 x 9.0 body (axis 5.0 from the right side), 13.0 tall, M8 bushing 4.5 tall, 3.6 bore;
# pins 1 sleeve (0.6,3.5) along x, 2 tip (-4.3,0) and 3 ring (3.8,0) along y, 0.3 thick, 3.0 long
b = box(-5.6, 5.0, -4.5, 4.5, 0, 13.0).fuse(cyl(4.0, 13.0, 17.5)).cut(cyl(1.8, 2.0, 17.6))
legs = [box(-0.4, 1.6, 3.35, 3.65, -3.0, 0.5), box(-4.45, -4.15, -1.0, 1.0, -3.0, 0.5),
        box(3.65, 3.95, -1.0, 1.0, -3.0, 0.5)]
nut = cyl(5.5, 14.5, 16.5).cut(cyl(4.0, 14.4, 16.6))         # panel nut, shown at a 1.5 mm panel
save('SJ3-35053A.step', b, legs + [nut])
