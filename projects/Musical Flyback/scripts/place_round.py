"""place_round.py in.kicad_pcb out.kicad_pcb -- Musical Flyback "RevB Round": circular board, placement only.

Geometry: circle of radius R about (CX, CY). Sectors (screen view, north = up):
  west   buck converter: the user's original buck block (J6, U2, L1, D2, C2, C5, C11-C13, R4, R7) moved
         rigidly, barrel jack J6 mouth on the edge
  north  modulator: Q3 on the vertical axis, C1E/C3E bulk caps mirrored either side (+ pins inward),
         R18 gate stopper and U4 (TL072) + bias network below Q3
  east   half-bridge: Q1 / Q2 mirrored about the horizontal axis, J1 on the axis at the edge, C24 DC-block
         film cap on the axis between U1 (IR2104) and J1, snubbers mirrored outside the FETs
  centre SG3525 (U5) with timing parts on its left, bypass/output parts on its right
  south  audio jack J2 on the bottom edge (outline arc joins its notch lines), the three trimmers
         VR1 / VR2 / VR3 in one row above it, envelope detector, LM393 (U3) and its headers J3-J5
  rings  mounting holes at 45/135/225/315 deg; test points on a ring near the edge, each at the free
         angle closest to the part it probes, long side tangential
Rotations put each part's pins toward the parts they connect to (see comments).
"""
import sys, math, pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
CX, CY, R = 150.0, 100.0, 60.0
b = pcbnew.LoadBoard(sys.argv[1])
F = {f.GetReference(): f for f in b.GetFootprints()}


def put(ref, x, y, rot=0.0):
    f = F[ref]
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(CX + x), MM(CY + y)))


# ---- west: the user's buck block, moved rigidly (J6 centre was (36.30, 47.98) on the old board)
BUCK = ['J6', 'U2', 'L1', 'D2', 'C2', 'C5', 'C13', 'C12', 'R4', 'R7', 'C11']
DX, DY = (CX - R + 1.6) - 30.4, CY - 47.98            # old board edge x = 30.4 -> circle edge (+ jack inset)
for r in BUCK:
    p = F[r].GetPosition()
    F[r].SetPosition(pcbnew.VECTOR2I(p.x + MM(DX), p.y + MM(DY)))

E = 1.5        # east group shift
PLACE = {
    # ---- east: half-bridge. FET pins G-D-S run left to right, so both gates face U1
    'U1': (15 + E, 0, 0),                     # outputs (pins 5-8) face the FETs, inputs face U5
    'Q1': (42 + E, -11, 0), 'Q2': (42 + E, 11, 0),
    'J1': (49 + E, 0, -90),                   # wire entry outward
    'C24': (40 + E, 0, 180),                  # pin 1 (PRI_RET) at J1.A2, pin 2 (GND) toward U1
    'R2': (30 + E, -11, 180), 'R3': (30 + E, 11, 0),   # HO -> Q1 gate, LO -> Q2 gate
    'C6': (21.5 + E, -1.3, 270),              # VB (pin 8) above, VS (pin 6) below
    'D1': (21 + E, -8, 180),                  # K at VB, A over U1 pin 1 (+15 V)
    'C4': (8.5 + E, -3.3, 90), 'R1': (8.5 + E, 2.0, 90),
    'R5': (22.5 + E, -19, 0), 'C9': (27 + E, -15.5, 180),     # Q1 snubber, D-S
    'R6': (47.9 + E, 19, 180), 'C10': (27 + E, 15.5, 0),      # Q2 snubber, mirror image
    'C25': (42 + E, -15.9, 0),                # 24Vbus pad right above Q1 drain
    # ---- north: modulator
    'Q3': (0, -42, 0),                        # S/G on the left, drain tab (24Vbus) on the right
    'C1Electrolytic1': (-18.5, -38, 180), 'C3Electrolytic1': (18.5, -38, 0),   # + pins face Q3
    'C1': (-10.5, -37, 90), 'C3': (10.5, -37, 90),
    'R18': (12.7, -31, 180),                  # pin 1 at U4 out, pin 2 toward Q3 gate
    'U4': (14, -23, 0), 'C16': (20.5, -27, 90),
    'R12': (6, -25.2, 90), 'R13': (6, -21.7, 90), 'R10': (6, -18.2, 90),
    # ---- centre: SG3525
    'U5': (-1.5, 0, 0),
    'R15': (-9.3, -3.81, 0), 'C14': (-9.3, 1.27, 0), 'R16': (-9.3, 3.81, 0), 'R14': (-9.3, 6.35, 0),
    'C12Electrolytic1': (-9.0, 14.0, 0),
    'C17': (5.8, -8.89, 0), 'C18': (5.8, -6.35, 0), 'R19': (5.8, -3.81, 0), 'C19': (5.8, -1.27, 0),
    'R20': (5.8, 3.81, 0), 'R17': (5.8, 6.35, 0),
    # ---- south: audio and gate
    'VR1': (-17.5, 38, 0), 'VR2': (2.5, 38, 0), 'VR3': (22.5, 38, 0),      # one row of trimmers
    'R8': (7.5, 44, 90), 'C21Electrolytic1': (11.5, 45, 90),
    'D3': (-14, 30, 0),                       # K (envelope) left, A at the volume wiper
    'C23Electrolytic1': (-17, 24, 0), 'R9': (-12, 25.5, 90), 'R11': (-9.5, 25.5, 90),
    'U3': (-27, 23.5, 180),                   # inputs (pins 2, 3) face the envelope / threshold
    'J3': (-41, 12, 0), 'J4': (-45, 12, 0), 'J5': (-49, 12, 0),   # under the barrel jack, clear of the SW crescent
    'C7': (-24.5, 30.5, 0),                   # U3 +15 V bypass, inside the SW crescent
}
for r, (x, y, a) in PLACE.items():
    put(r, x, y, a)
H = R - 6.0
for i, ang in enumerate((135, 45, 225, 315)):                       # H1 NW, H2 NE, H3 SW, H4 SE
    a = math.radians(ang)
    put(f'H{i + 1}', H * math.cos(a), -H * math.sin(a), 0)

# ---- J2 on the bottom edge: its edge-line ends must sit on the circle
j2 = F['J2']
j2.SetOrientationDegrees(0)
j2.SetPosition(pcbnew.VECTOR2I(MM(CX), MM(CY)))
segs = [g for g in j2.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
cnt = {}
for g in segs:
    for p in (g.GetStart(), g.GetEnd()):
        k = (p.x, p.y); cnt[k] = cnt.get(k, 0) + 1
ends = [k for k, n in cnt.items() if n == 1]
hx = max(abs(TM(x) - CX) for x, _ in ends); ly = TM(ends[0][1]) - CY
oy = math.sqrt(R * R - hx * hx) - ly
put('J2', 0, oy, 0)
ends = sorted([(TM(x), TM(y)) for (x, y) in ((k[0], k[1] + MM(oy)) for k in ends)])
print('J2 edge ends', ends)


# ---- helpers: courtyards, free check
def crt(f):
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    r = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False, False)
    return TM(r.GetX()), TM(r.GetY()), TM(r.GetRight()), TM(r.GetBottom())


def inside(bx, margin=0.6):
    return all(math.hypot(x - CX, y - CY) <= R - margin for x in (bx[0], bx[2]) for y in (bx[1], bx[3]))


AUTO = {'C8': 'VR1.3', 'C15': 'VR3.3'}
RING = {'TP1': 'R20.1', 'TP2': 'C1.1', 'TP3': 'C25.1', 'TP4': 'C10.2', 'TP5': 'C6.1', 'TP6': 'R6.1',
        'TP7': 'R3.1', 'TP8': 'R2.2', 'TP9': 'R4.1', 'TP10': 'C4.1', 'TP11': 'R8.2', 'TP12': 'VR1.2',
        'TP13': 'D3.2', 'TP14': 'R9.2', 'TP15': 'U4.6', 'TP16': 'R17.2', 'TP17': 'R12.1', 'TP18': 'R18.2'}
movable = set(AUTO) | set(RING)
boxes = [crt(f) for r, f in F.items() if r not in movable]
M = 0.4


def free(bx):
    return all(bx[2] + M < a or bx[0] - M > c or bx[3] + M < d or bx[1] - M > e for a, d, c, e in boxes)


def pad_xy(spec):
    r, n = spec.split('.')
    p = [p for p in F[r].Pads() if p.GetNumber() == n][0].GetPosition()
    return TM(p.x), TM(p.y)


for ref, anchor in AUTO.items():
    ax, ay = pad_xy(anchor); f = F[ref]; done = False
    for rad in [i * 0.5 for i in range(2, 60)]:
        n = max(8, int(rad * 6))
        for k in range(n):
            a = 2 * math.pi * k / n
            for rot in (0, 90):
                f.SetOrientationDegrees(rot)
                f.SetPosition(pcbnew.VECTOR2I(MM(ax + rad * math.cos(a)), MM(ay + rad * math.sin(a))))
                bx = crt(f)
                if inside(bx) and free(bx):
                    boxes.append(bx); done = True; break
            if done: break
        if done: break
    assert done, ref

# test points on a ring: closest free angle (on a 7.5 deg grid) to the anchor, long side tangential
STEP = 6.0                                     # 6 deg at r 55.8 = 5.8 mm, a 4.8 mm test point + gap
used = []                                      # (radius, angle) of placed test points


def ring_free(rr, ang):
    return all(abs(rr - r2) > 3 or abs((ang - a2 + 180) % 360 - 180) > STEP - 0.01 for r2, a2 in used)


order = sorted(RING, key=lambda r: int(r[2:]))
for ref in order:
    ax, ay = pad_xy(RING[ref]); want = math.degrees(math.atan2(-(ay - CY), ax - CX))
    f = F[ref]; done = False
    base = round(want / STEP) * STEP          # snap to a regular angular grid
    for rr in (R - 4.2, R - 8.5, R - 12.5):
        for d in range(0, int(180 / STEP) + 1):
            for s in ((1, -1) if d else (1,)):
                ang = base + s * d * STEP
                a = math.radians(ang)
                f.SetOrientationDegrees((ang - 90) % 180)
                f.SetPosition(pcbnew.VECTOR2I(MM(CX + rr * math.cos(a)), MM(CY - rr * math.sin(a))))
                bx = crt(f)
                if ring_free(rr, ang) and inside(bx, 0.8) and free(bx):
                    used.append((rr, ang)); done = True; break
            if done: break
        if done: break
    assert done, ref
    print(f'{ref} {RING[ref]:7s} want {want:6.1f} got {ang:6.1f} r {rr}')

# ---- checks
allb = {r: crt(f) for r, f in F.items()}
rs = sorted(allb); bad = []
for i, a in enumerate(rs):
    for c in rs[i + 1:]:
        A, C = allb[a], allb[c]
        if not (A[2] <= C[0] or A[0] >= C[2] or A[3] <= C[1] or A[1] >= C[3]):
            bad.append((a, c))
    if a not in ('J6', 'J2') and not inside(allb[a], 0.3):
        bad.append((a, 'EDGE'))
print('overlaps/edge:', bad)

# ---- outline: one arc from J2's right edge end, round the top, to its left edge end
(xl, yl), (xr, yr) = ends
arc = pcbnew.PCB_SHAPE(b); arc.SetShape(pcbnew.SHAPE_T_ARC); arc.SetLayer(pcbnew.Edge_Cuts)
arc.SetWidth(MM(0.05))
arc.SetArcGeometry(pcbnew.VECTOR2I(MM(xr), MM(yr)), pcbnew.VECTOR2I(MM(CX), MM(CY - R)), pcbnew.VECTOR2I(MM(xl), MM(yl)))
b.Add(arc)
b.Save(sys.argv[2])
print('saved', sys.argv[2])
