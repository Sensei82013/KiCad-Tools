"""place_revb.py in.kicad_pcb out.kicad_pcb -- placement for Musical Flyback RevB (KiCad's Python, one process).

Keeps the user's buck section and power stage (Q1, Q2, J1, U1, C1/C3 Electrolytic1) where they are and
places everything else around them in functional groups. J2 goes on the right board edge and the
Edge.Cuts rectangle is replaced by segments that join J2's own edge-notch lines. Test points and a few
bypass caps are placed by a free-space search next to an anchor pad.
"""
import sys, math, pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
F = {f.GetReference(): f for f in b.GetFootprints()}
EDGE = (30.4, 30.2, 270.6, 164.6)


def put(ref, x, y, rot=0):
    f = F[ref]
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))


FIXED = ['J6', 'U2', 'L1', 'D2', 'C2', 'C5', 'C13', 'C12', 'R4', 'R7', 'C11',      # buck (user)
         'Q1', 'Q2', 'J1', 'U1', 'C1Electrolytic1', 'C3Electrolytic1']             # power stage (user)

PLACE = {
    # --- half-bridge support (around U1 / Q1 / Q2)
    'D1': (95.0, 57.85, 180), 'C4': (84.0, 64.0, 90), 'R1': (84.0, 68.6, 90), 'C6': (97.8, 64.3, 90),
    'R2': (101.0, 53.6, 0), 'R3': (101.0, 67.0, 90),
    'R5': (98.5, 48.5, 0), 'C9': (101.0, 45.0, 180),
    'R6': (97.5, 71.0, 0), 'C10': (126.5, 74.6, 0),
    'C25': (114.0, 52.2, 0),
    'C24': (142.0, 72.0, 90),
    # --- modulator (Q3 + TL072)
    'Q3': (140.0, 37.2, 180), 'U4': (176.0, 40.0, 180), 'R18': (178.5, 48.5, 180),
    'C16': (168.5, 44.0, 90), 'R12': (184.0, 38.0, 90), 'R13': (186.5, 38.0, 90), 'R10': (189.0, 38.0, 90),
    'C1': (152.0, 33.0, 0), 'C3': (100.0, 35.0, 0),
    # --- SG3525 control
    'U5': (120.0, 112.0, 0),
    'R15': (111.0, 108.2, 0), 'C14': (111.0, 113.3, 0), 'R16': (111.0, 115.8, 0), 'R14': (111.0, 118.4, 0),
    'C12Electrolytic1': (110.0, 124.0, 0), 'VR3': (106.0, 131.0, 0),
    'C17': (129.0, 103.1, 0), 'C18': (129.0, 105.7, 0), 'R19': (129.0, 108.3, 0), 'C19': (129.0, 110.9, 0),
    'R20': (129.0, 115.8, 0), 'R17': (129.0, 118.4, 0),
    # --- audio input, envelope, comparator
    'VR2': (245.0, 76.0, 0), 'R8': (249.0, 68.0, 0), 'C21Electrolytic1': (252.5, 60.0, 0),
    'D3': (225.0, 84.0, 0), 'C23Electrolytic1': (219.0, 90.0, 0), 'R9': (214.0, 86.0, 90), 'R11': (211.5, 86.0, 90),
    'U3': (205.0, 76.0, 0), 'VR1': (205.0, 96.0, 0),
    'J3': (213.5, 68.0, 0), 'J4': (217.5, 68.0, 0), 'J5': (221.5, 68.0, 0),
    # --- mounting holes in the corners
    'H1': (35.5, 35.3, 0), 'H2': (265.5, 35.3, 0), 'H3': (35.5, 159.5, 0), 'H4': (265.5, 159.5, 0),
}
for r, (x, y, a) in PLACE.items():
    put(r, x, y, a)

# --- J2 on the right edge, 64 mm down: pick the rotation whose edge lines face +x
j2 = F['J2']
best = None
for rot in (90, -90, 270):
    j2.SetOrientationDegrees(rot); j2.SetPosition(pcbnew.VECTOR2I(MM(250), MM(64)))
    segs = [g for g in j2.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
    xs = [TM(p.x) for g in segs for p in (g.GetStart(), g.GetEnd())]
    pads_x = max(TM(p.GetPosition().x) for p in j2.Pads())
    if max(xs) > pads_x:
        best = rot; break
j2.SetOrientationDegrees(best)
j2.SetPosition(pcbnew.VECTOR2I(MM(250), MM(64)))
segs = [g for g in j2.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
xmax = max(TM(p.x) for g in segs for p in (g.GetStart(), g.GetEnd()))
j2.SetPosition(pcbnew.VECTOR2I(MM(250 + EDGE[2] - xmax), MM(64)))
segs = [g for g in j2.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
pts = {}
for g in segs:
    for p in (g.GetStart(), g.GetEnd()):
        k = (round(TM(p.x), 4), round(TM(p.y), 4)); pts[k] = pts.get(k, 0) + 1
ends = sorted([k for k, n in pts.items() if n == 1], key=lambda k: k[1])
print('J2 rot', best, 'edge ends', ends)
assert len(ends) == 2 and all(abs(x - EDGE[2]) < 1e-3 for x, _ in ends), ends

# --- free-space search for test points and spare bypass caps next to an anchor pad
def crt(f):
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    r = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False, False)
    return TM(r.GetX()), TM(r.GetY()), TM(r.GetRight()), TM(r.GetBottom())


AUTO = {  # ref: anchor "REF.PAD"
    'TP1': 'R20.1', 'TP2': 'C1.1', 'TP3': 'C25.1', 'TP4': 'C10.2', 'TP5': 'C6.1', 'TP6': 'R6.1', 'TP7': 'R3.1',
    'TP8': 'R2.2', 'TP9': 'R4.1', 'TP10': 'C4.1', 'TP11': 'R8.2', 'TP12': 'VR1.2', 'TP13': 'D3.2', 'TP14': 'R9.2',
    'TP15': 'U4.6', 'TP16': 'R17.2', 'TP17': 'R12.1', 'TP18': 'R18.2',
    'C7': 'U3.8', 'C8': 'VR1.3', 'C15': 'VR3.3',
}
auto_refs = set(AUTO)
boxes = [crt(f) for r, f in F.items() if r not in auto_refs]
boxes += [(TM(z.GetBoundingBox().GetX()), TM(z.GetBoundingBox().GetY()), TM(z.GetBoundingBox().GetRight()), TM(z.GetBoundingBox().GetBottom())) for z in b.Zones()]
M = 0.3


def ok(bx):
    x0, y0, x1, y1 = bx
    if x0 < EDGE[0] + 1 or y0 < EDGE[1] + 1 or x1 > EDGE[2] - 1 or y1 > EDGE[3] - 1:
        return False
    return all(x1 + M < a or x0 - M > c or y1 + M < d or y0 - M > e for a, d, c, e in boxes)


def pad_pos(spec):
    r, n = spec.split('.')
    p = [p for p in F[r].Pads() if p.GetNumber() == n][0].GetPosition()
    return TM(p.x), TM(p.y)


for ref, anchor in AUTO.items():
    f = F[ref]
    ax, ay = pad_pos(anchor)
    done = False
    for rad in [i * 0.5 for i in range(2, 80)]:
        for k in range(max(8, int(rad * 6))):
            a = 2 * math.pi * k / max(8, int(rad * 6))
            for rot in (0, 90):
                f.SetOrientationDegrees(rot)
                f.SetPosition(pcbnew.VECTOR2I(MM(ax + rad * math.cos(a)), MM(ay + rad * math.sin(a))))
                bx = crt(f)
                if ok(bx):
                    boxes.append(bx); done = True; break
            if done: break
        if done: break
    assert done, ref
    print('auto', ref, 'near', anchor, round(TM(f.GetPosition().x), 2), round(TM(f.GetPosition().y), 2))

# --- overlap report for everything
allb = {r: crt(f) for r, f in F.items()}
bad = []
rs = sorted(allb)
for i, a in enumerate(rs):
    for c in rs[i + 1:]:
        A, C = allb[a], allb[c]
        if not (A[2] <= C[0] or A[0] >= C[2] or A[3] <= C[1] or A[1] >= C[3]):
            bad.append((a, c))
    A = allb[a]
    if a != 'J2' and a != 'J6' and (A[0] < EDGE[0] or A[1] < EDGE[1] or A[2] > EDGE[2] or A[3] > EDGE[3]):
        bad.append((a, 'EDGE'))
print('courtyard overlaps / edge:', bad)

# --- outline: rectangle -> segments meeting J2's notch lines (remove last, then save)
rect = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
assert len(rect) == 1 and rect[0].GetShapeStr() == 'Rect'
x0, y0, x1, y1 = EDGE
(ex, eya), (_, eyb) = ends
chain = [(x1, eyb), (x1, y1), (x0, y1), (x0, y0), (x1, y0), (x1, eya)]
for (ax, ay), (bx_, by) in zip(chain, chain[1:]):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(rect[0].GetWidth())
    s.SetStart(pcbnew.VECTOR2I(MM(ax), MM(ay))); s.SetEnd(pcbnew.VECTOR2I(MM(bx_), MM(by)))
    b.Add(s)
b.Remove(rect[0])
b.Save(sys.argv[2])
print('saved', sys.argv[2])
