"""cutouts_round.py in.kicad_pcb out.kicad_pcb [--dry] -- Musical Flyback "RevB Round": crescent slots + rim notches.

Style from a reference board the user showed (2026-12-01): rectangular notches in the rim and through-slots in
unused FR4, balanced against ground plane. Layout rules used here:
  - The four functional sectors (W buck, N modulator, E half-bridge, S audio) and the whole interior stay solid:
    they carry the ground returns (bulk caps -> bridge, buck -> everything) and the routing corridors.
  - The unused FR4 is on the four diagonals, where the mounting holes are. Each diagonal gets a concentric
    crescent slot inward of its hole, the same span on all four (the largest that clears every part), and two
    rectangular rim notches flanking the crescent's ends (outer corners filleted, user 2026-12-01): hole + crescent + notches read as one bracket motif.
  - Test points are re-ringed on a 6 deg grid (r 55.8, else 51.5 / 47.5 / 43.5 at the same angle), each at the
    free slot nearest in angle to the part it probes, never on a cut, and only where a straight radial lane inward (to r 38) crosses no cut.
  - Every cut keeps >= CLR mm from courtyards and pads; DRC checks copper-to-edge.
The outline (one arc joined to J2's lines) is rebuilt with the notches in it.
"""
import sys, math, pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
CX, CY, R = 150.0, 100.0, 60.0
SLOT_W = 4.0
NOTCH_W, NOTCH_D = 6.0, 3.5
FILLET = 1.0            # radius on the notches' outer (rim) corners; inner corners stay sharp
CLR = 1.2
DIAG = (45.0, 135.0, 225.0, 315.0)
src, dst = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
b = pcbnew.LoadBoard(src)
F = {f.GetReference(): f for f in b.GetFootprints()}


def P(x, y): return pcbnew.VECTOR2I(MM(x), MM(y))
def pol(r, deg): a = math.radians(deg); return CX + r * math.cos(a), CY - r * math.sin(a)
def angof(x, y): return math.degrees(math.atan2(-(y - CY), x - CX)) % 360
def adiff(a, b_): return abs((a - b_ + 180) % 360 - 180)


def obstacles(skip_tp, skip_holes=False):
    o = pcbnew.SHAPE_POLY_SET()
    for f in b.GetFootprints():
        if skip_tp and f.GetReference().startswith('TP'):
            continue
        if skip_holes and f.GetReference() in HOLES:
            continue
        c = f.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            o.Append(c)
        else:                                       # no courtyard (e.g. J1): use the body's bounding box
            r = f.GetBoundingBox(False, False)
            o.NewOutline(); k = o.OutlineCount() - 1
            for x, y in ((r.GetX(), r.GetY()), (r.GetRight(), r.GetY()), (r.GetRight(), r.GetBottom()), (r.GetX(), r.GetBottom())):
                o.Append(x, y, k)
        for p in f.Pads():
            sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, pcbnew.F_Cu, 0, MM(0.01), pcbnew.ERROR_OUTSIDE); o.Append(sp)
    o.Simplify(); o.Inflate(MM(CLR), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
    return o


HOLES = ('H1', 'H2', 'H3', 'H4')               # H1 NW, H2 NE, H3 SW, H4 SE
HOLE_R = 54.0
obst = obstacles(skip_tp=True, skip_holes=True)  # crescents are sized first, the holes then follow them
blocked = lambda x, y: obst.Contains(P(x, y))


def arc_free(rs, a0, a1):
    n = max(3, int(abs(a1 - a0) / 0.5))
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        for k in range(5):
            if blocked(*pol(rs - SLOT_W / 2 + SLOT_W * k / 4, a)): return False
    return True


# ---- crescents: mirror-symmetric about both board axes. NE and SW span (d - LO, d + HI), NW and SE the
# mirror (d - HI, d + LO), so each leans the same way relative to the nearest horizontal axis. Pick the radius
# and (LO, HI) with the longest crescent that clears every part on all four diagonals.
def spans(lo, hi):
    return [(45 - lo, 45 + hi), (135 - hi, 135 + lo), (225 - lo, 225 + hi), (315 - hi, 315 + lo)]


best = None
for rs in [r_ for r_ in (44.0 + 0.5 * i for i in range(8)) if r_ + SLOT_W / 2 + 1.2 + 4.3 <= HOLE_R]:
    for lo in range(4, 31):
        for hi in range(4, 31):
            if best and lo + hi <= best[1] + best[2]:
                continue
            if all(arc_free(rs, a0 - 1.5, a1 + 1.5) for a0, a1 in spans(lo, hi)):
                best = (rs, lo, hi)
SLOT_R, LO, HI = best
HALF = (LO + HI) / 2
crescents = spans(LO, HI)
print(f'crescents: r {SLOT_R}, NE span -{LO}/+{HI} deg ({math.radians(LO + HI) * SLOT_R:.1f} mm long)')

# ---- centre each mounting hole on its crescent (user, 2026-12-01: "center the holes with the cut up slits")
for ref, d in zip(HOLES, (135.0, 45.0, 225.0, 315.0)):
    a0, a1 = [c for c in crescents if c[0] < d < c[1]][0]
    F[ref].SetPosition(P(*pol(HOLE_R, (a0 + a1) / 2)))
    hb = pcbnew.SHAPE_POLY_SET(F[ref].GetCourtyard(pcbnew.F_CrtYd))
    hb.Inflate(MM(CLR), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
    clash = [o.GetReference() for o in b.GetFootprints() if o.GetReference() != ref and not o.GetReference().startswith('TP')
             and any(hb.Contains(p.GetPosition()) for p in o.Pads())]
    assert not clash, (ref, clash)
    print(f'{ref} centred at {((a0 + a1) / 2) % 360:.1f} deg')
obst = obstacles(skip_tp=True)

# ---- notches: flank each crescent's ends on the rim (or as close as is free)
half_w = math.degrees(math.asin(NOTCH_W / 2 / R))


def notch_free(deg):
    u = (math.cos(math.radians(deg)), -math.sin(math.radians(deg))); t = (-u[1], u[0])
    for k in range(9):
        for dd in (R - NOTCH_D - 0.3, R - NOTCH_D / 2, R - 0.4):
            s = -NOTCH_W / 2 + NOTCH_W * k / 8
            if blocked(CX + dd * u[0] + s * t[0], CY + dd * u[1] + s * t[1]): return False
    return True


def a0_in(c, d): return c[0] < d < c[1]


notches = []
for d in DIAG:
    a0, a1 = [c for c in crescents if a0_in(c, d)][0]
    for extra in [i * 0.5 for i in range(0, 30)]:         # same offset both sides: symmetric about the hole
        pair = (a0 - 6 - extra, a1 + 6 + extra)
        if all(notch_free(a % 360) for a in pair):
            notches.extend(a % 360 for a in pair); break
    else:
        print('no notch pair near', d)
notches.sort()
print('notches:', [round(n, 1) for n in notches])

# ---- cut regions as a polygon set (for the test point checks)
cuts = pcbnew.SHAPE_POLY_SET()
for a0, a1 in crescents:
    cuts.NewOutline(); idx = cuts.OutlineCount() - 1
    n = 40
    for i in range(n + 1): cuts.Append(*map(int, P(*pol(SLOT_R + SLOT_W / 2, a0 + (a1 - a0) * i / n))), idx)
    for i in range(n + 1): cuts.Append(*map(int, P(*pol(SLOT_R - SLOT_W / 2, a1 - (a1 - a0) * i / n))), idx)
for a in notches:
    u = (math.cos(math.radians(a)), -math.sin(math.radians(a))); t = (-u[1], u[0])
    cuts.NewOutline(); idx = cuts.OutlineCount() - 1
    for dd, s in ((R - NOTCH_D, -NOTCH_W / 2), (R + 1, -NOTCH_W / 2), (R + 1, NOTCH_W / 2), (R - NOTCH_D, NOTCH_W / 2)):
        v = P(CX + dd * u[0] + s * t[0], CY + dd * u[1] + s * t[1]); cuts.Append(v.x, v.y, idx)
cuts_big = pcbnew.SHAPE_POLY_SET(cuts); cuts_big.Inflate(MM(1.0), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))


def lane_free(x, y):
    a = angof(x, y); r0 = math.hypot(x - CX, y - CY)
    return not any(cuts_big.Contains(P(*pol(r, a))) for r in [38 + (r0 - 38) * i / 30 for i in range(31)])


# ---- re-ring the test points
RING = {'TP1': 'R20.1', 'TP2': 'C1.1', 'TP3': 'C25.1', 'TP4': 'C10.2', 'TP5': 'C6.1', 'TP6': 'R6.1',
        'TP7': 'R3.1', 'TP8': 'R2.2', 'TP9': 'R4.1', 'TP10': 'C4.1', 'TP11': 'R8.2', 'TP12': 'VR1.2',
        'TP13': 'D3.2', 'TP14': 'R9.2', 'TP15': 'U4.6', 'TP16': 'R17.2', 'TP17': 'R12.1', 'TP18': 'R18.2'}
STEP = 6.0
MAX_DRIFT = 20.0        # ring slot must be within this many degrees of the net, else place by the part
others = obstacles(skip_tp=True)
used = []


def pad_xy(spec):
    r, n = spec.split('.')
    p = [p for p in F[r].Pads() if p.GetNumber() == n][0].GetPosition()
    return TM(p.x), TM(p.y)


def tp_ok(f, rr, ang):
    if not all(abs(rr - r2) > 3 or adiff(ang, a2) > STEP - 0.01 for r2, a2 in used): return False
    sp = pcbnew.SHAPE_POLY_SET(); f.GetCourtyard(pcbnew.F_CrtYd)
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    for i in range(c.OutlineCount()):
        o = c.Outline(i)
        for j in range(o.PointCount()):
            x, y = TM(o.CPoint(j).x), TM(o.CPoint(j).y)
            if math.hypot(x - CX, y - CY) > R - 0.8 or others.Contains(o.CPoint(j)) or cuts_big.Contains(o.CPoint(j)):
                return False
    x, y = TM(f.GetPosition().x), TM(f.GetPosition().y)
    return not others.Contains(f.GetPosition()) and (math.hypot(x - CX, y - CY) < 44 or lane_free(x, y))


for ref in sorted(RING, key=lambda r: int(r[2:])):
    ax, ay = pad_xy(RING[ref]); want = angof(ax, ay)
    base = round(want / STEP) * STEP
    f = F[ref]; done = False
    # nearest angle first, trying the outer ring then the inner rings at each angle
    for d in range(0, int(180 / STEP) + 1):
        for s in ((1, -1) if d else (1,)):
            ang = base + s * d * STEP
            for rr in (R - 4.2, R - 8.5, R - 12.5, R - 16.5):
                f.SetOrientationDegrees((ang - 90) % 180)
                f.SetPosition(P(*pol(rr, ang)))
                if tp_ok(f, rr, ang):
                    used.append((rr, ang % 360)); done = True; break
            if done: break
        if done: break
    if done and adiff(ang, want) > MAX_DRIFT:            # too far round the ring: put it next to its part
        used.pop(); done = False
        for rad in [i * 0.5 for i in range(3, 50)]:
            n = max(8, int(rad * 6))
            for k in range(n):
                a = 2 * math.pi * k / n
                for rot in (0, 90):
                    f.SetOrientationDegrees(rot)
                    f.SetPosition(P(ax + rad * math.cos(a), ay + rad * math.sin(a)))
                    x, y = ax + rad * math.cos(a), ay + rad * math.sin(a)
                    if tp_ok(f, math.hypot(x - CX, y - CY), angof(x, y)):
                        used.append((math.hypot(x - CX, y - CY), angof(x, y))); done = True; break
                if done: break
            if done: break
        print(f'{ref} {RING[ref]:7s} want {want:6.1f} -> next to its part')
    else:
        print(f'{ref} {RING[ref]:7s} want {want:6.1f} got {ang % 360:6.1f} r {rr}')
    assert done, ref
    placed = pcbnew.SHAPE_POLY_SET(f.GetCourtyard(pcbnew.F_CrtYd))     # later test points keep clear of it
    placed.Inflate(MM(0.4), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
    others.Append(placed)
if dry:
    sys.exit()


def add_arc(p0, pm, p1):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.05))
    s.SetArcGeometry(P(*p0), P(*pm), P(*p1)); b.Add(s)


def add_seg(p0, p1):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.05))
    s.SetStart(P(*p0)); s.SetEnd(P(*p1)); b.Add(s)


# ---- crescent slots: outer arc, round cap, inner arc, round cap
ro, ri, rc = SLOT_R + SLOT_W / 2, SLOT_R - SLOT_W / 2, SLOT_W / 2
for a0, a1 in crescents:
    add_arc(pol(ro, a0), pol(ro, (a0 + a1) / 2), pol(ro, a1))
    add_arc(pol(ri, a1), pol(ri, (a0 + a1) / 2), pol(ri, a0))
    for a, sgn in ((a1, 1), (a0, -1)):
        cx_, cy_ = pol(SLOT_R, a)
        tip = (cx_ + rc * math.cos(math.radians(a + sgn * 90)), cy_ - rc * math.sin(math.radians(a + sgn * 90)))
        if sgn > 0: add_arc(pol(ro, a), tip, pol(ri, a))
        else: add_arc(pol(ri, a), tip, pol(ro, a))

# ---- outline rebuilt CCW from J2's right end round to its left end, with the notches
segs = [g for f in b.GetFootprints() for g in f.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
cnt = {}
for g in segs:
    for p in (g.GetStart(), g.GetEnd()):
        k = (p.x, p.y); cnt[k] = cnt.get(k, 0) + 1
ends = sorted([(TM(x), TM(y)) for (x, y), n in cnt.items() if n == 1])
a_start = angof(*ends[1]); a_stop = angof(*ends[0]) + 360          # right end (~276) -> left end (~264 + 360)
old = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_ARC
       and abs(TM(d.GetRadius()) - R) < 0.01]
assert len(old) == 1, len(old)
cur = a_start
for n in sorted(((a if a > a_start else a + 360) for a in notches)):
    u = (math.cos(math.radians(n)), -math.sin(math.radians(n))); t = (-u[1], u[0])
    h = NOTCH_W / 2; di = R - NOTCH_D
    # outer (convex) corners rim/wall get a tangent fillet of radius FILLET; inner corners stay sharp.
    # Fillet centre: FILLET from the wall (on the board side) and R - FILLET from the board centre.
    df = math.sqrt((R - FILLET) ** 2 - (h + FILLET) ** 2)
    dc = math.sqrt(R * R - h * h)
    side = {}
    for name, sg in (('in', 1), ('out', -1)):          # +t = toward decreasing angle (the arc arrives from there)
        cf = (CX + df * u[0] + sg * (h + FILLET) * t[0], CY + df * u[1] + sg * (h + FILLET) * t[1])
        pc = (CX + (cf[0] - CX) * R / (R - FILLET), CY + (cf[1] - CY) * R / (R - FILLET))    # on the rim
        w = (CX + df * u[0] + sg * h * t[0], CY + df * u[1] + sg * h * t[1])                 # on the wall
        k = (CX + dc * u[0] + sg * h * t[0], CY + dc * u[1] + sg * h * t[1])                 # old sharp corner
        L = math.dist(k, cf); m = (cf[0] + FILLET * (k[0] - cf[0]) / L, cf[1] + FILLET * (k[1] - cf[1]) / L)
        q = (CX + di * u[0] + sg * h * t[0], CY + di * u[1] + sg * h * t[1])                 # notch bottom corner
        side[name] = (pc, m, w, q)
    pc_in, m_in, w_in, q_in = side['in']; pc_out, m_out, w_out, q_out = side['out']
    a_in = angof(*pc_in); a_out = angof(*pc_out)
    while a_in < cur: a_in += 360
    while a_out < a_in: a_out += 360
    add_arc(pol(R, cur), pol(R, (cur + a_in) / 2), pol(R, a_in))
    add_arc(pc_in, m_in, w_in)
    add_seg(w_in, q_in); add_seg(q_in, q_out); add_seg(q_out, w_out)
    add_arc(w_out, m_out, pc_out)
    cur = a_out
add_arc(pol(R, cur), pol(R, (cur + a_stop) / 2), pol(R, a_stop))
b.Remove(old[0])
b.Save(dst)
print('saved', dst)
