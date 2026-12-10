"""grid_router.py in.kicad_pcb out.kicad_pcb [--skip NET,..] [--only NET,..] [--grid 0.25] [--bcost 3] [--via-cost 12] [--width MM]
A small, deterministic 2-layer router that draws short, deliberate 0/45/90-degree traces. KiCad's Python + numpy + PIL.

Run it on a board whose zones are FILLED (refill.py first) and that has no tracks for the nets it routes.
  * every net except the skipped ones (default skip: GND) is routed as a tree: the tree starts from the net's own
    zone fill (a power plane) if it has one, else from one pad; then, nearest pad first, each unconnected pad is
    joined to the tree by an A* search on a grid (8 directions, turns cost extra, sharp 135-degree turns are
    forbidden, B.Cu costs --bcost x F.Cu, a via costs --via-cost cells), so traces run straight and turn on purpose
  * obstacles: keep-out rule areas (board and footprint), every other net's pads, tracks, vias and NON-GND zone fills, grown by the net's clearance + half its
    track width (square kernel: slightly conservative); GND pours are free space (they re-fill around tracks); the
    board outline (and any cut-outs) shrunk by the copper-to-edge clearance + half width; NPTH holes
  * widths, clearances and via sizes come from each net's net class (.kicad_pro next to the board)
  * nets are routed in priority order: short gate-drive / power branches first, then the rest by length
Prints each net's routed length and any connection it could not make. Refill afterwards, then DRC.
"""
import sys, math, heapq, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
A = sys.argv[1:]
src, dst = A[0], A[1]


def opt(name, default):
    return A[A.index(name) + 1] if name in A else default


SKIP = set(opt('--skip', 'GND').split(','))
ONLY = set(filter(None, opt('--only', '').split(',')))
G = float(opt('--grid', 0.25))
BCOST = float(opt('--bcost', 3))
VIACOST = float(opt('--via-cost', 12))
WOVR = float(opt('--width', 0))                 # override track width (mm) for this run, e.g. a 2nd pass for a stubborn pad
EDGE = 0.5
TURN = [0.0, 0.35, 1.5, 60.0, 60.0]           # cost by direction change in 45-degree steps (0, 45, 90, 135, 180)
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]

b = pcbnew.LoadBoard(src)
ds = b.GetDesignSettings()
outl = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(outl)
bb = outl.BBox()
X0, Y0 = TM(bb.GetX()) - 1, TM(bb.GetY()) - 1
W, H = int((TM(bb.GetWidth()) + 2) / G) + 1, int((TM(bb.GetHeight()) + 2) / G) + 1
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)


def px(v):  # VECTOR2I -> pixel coords (float)
    return ((TM(v.x) - X0) / G, (TM(v.y) - Y0) / G)


def to_mm(ix, iy):
    return X0 + ix * G, Y0 + iy * G


def draw_poly(img, ps, val):
    d = ImageDraw.Draw(img)
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        d.polygon([px(o.CPoint(j)) for j in range(o.PointCount())], fill=val)
        for h in range(ps.HoleCount(i)):
            hh = ps.Hole(i, h)
            d.polygon([px(hh.CPoint(j)) for j in range(hh.PointCount())], fill=0)


# ---- label images: which net's copper sits on each cell (-1 = no-net copper / hole)
lab = {L: Image.new('I', (W, H), 0) for L in LAYERS}
gnd_codes = {b.FindNet(n).GetNetCode() for n in SKIP if b.FindNet(n)}
for z in b.Zones():                                    # fixed fills first (holes of fills clear back to 0)
    if z.GetIsRuleArea() or z.GetNetCode() in gnd_codes:
        continue
    for L in LAYERS:
        if z.IsOnLayer(L):
            draw_poly(lab[L], z.GetFilledPolysList(L), z.GetNetCode())
for f in b.GetFootprints():
    for p in f.Pads():
        code = p.GetNetCode() if p.GetNetCode() > 0 else -1
        for L in LAYERS:
            if p.IsOnLayer(L) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, L, 0, MM(0.01), pcbnew.ERROR_OUTSIDE)
                draw_poly(lab[L], sp, code)
                if p.GetDrillSize().x:                 # the hole itself (no-net hole clearance)
                    r = TM(p.GetDrillSize().x) / 2 / G; cx, cy = px(p.GetPosition())
                    if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                        ImageDraw.Draw(lab[L]).ellipse([cx - r, cy - r, cx + r, cy + r], fill=-1)
for t in b.GetTracks():
    for L in LAYERS:
        if t.IsOnLayer(L):
            sp = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(sp, L, 0, MM(0.01), pcbnew.ERROR_OUTSIDE)
            draw_poly(lab[L], sp, t.GetNetCode())
rule_areas = [z for z in b.Zones() if z.GetIsRuleArea()] + [z for f in b.GetFootprints() for z in f.Zones() if z.GetIsRuleArea()]
for z in rule_areas:                                   # keep-outs (board-level and inside footprints, e.g. under L1)
    if z.GetDoNotAllowTracks() or z.GetDoNotAllowVias():
        for L in LAYERS:
            if z.IsOnLayer(L):
                draw_poly(lab[L], z.Outline(), -1)
lab = {L: np.array(lab[L], dtype=np.int32) for L in LAYERS}

# ---- board area
area = Image.new('L', (W, H), 0); draw_poly(area, outl, 255)
area = np.array(area) > 0


def grow(mask, mm):
    k = 2 * max(1, math.ceil(mm / G)) + 1
    return np.array(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(k))) > 0


def shrink(mask, mm):
    k = 2 * max(1, math.ceil(mm / G)) + 1
    return np.array(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(k))) > 0


# ---- nets, classes, pads
def nclass(name):
    try:
        return ds.m_NetSettings.GetEffectiveNetClass(name)
    except Exception:
        return ds.m_NetSettings.GetDefaultNetclass()


pads_by_net = {}
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetCode() > 0:
            pads_by_net.setdefault(p.GetNetname(), []).append((f.GetReference(), p))
nets = []
for name, pads in pads_by_net.items():
    if name in SKIP or name.startswith('unconnected') or (ONLY and name not in ONLY):
        continue
    if len(pads) < 2 and not any(z.GetNetname() == name for z in b.Zones()):
        continue
    nets.append(name)
PRIO = ['/HB_VB', 'Net-(U1-HO)', 'Net-(U1-LO)', 'Net-(Q1-Pad1)', 'Net-(Q2-Pad1)', 'Net-(C9-Pad2)', 'Net-(C10-Pad1)',
        '/HB_VS', '24Vbus', '+24V', '/PRI_RET', 'Net-(Q3-Pad1)', 'U4 IN-', 'Carrier Frequency', '+15V']


def span(name):
    ps = [p.GetPosition() for _, p in pads_by_net[name]]
    return max(TM(a.x) for a in ps) - min(TM(a.x) for a in ps) + max(TM(a.y) for a in ps) - min(TM(a.y) for a in ps)


nets.sort(key=lambda n: (PRIO.index(n) if n in PRIO else len(PRIO), span(n)))
CLRMAX = max(TM(nclass(n).GetClearance()) for n in pads_by_net)   # clearance applies as the larger of two classes


def pad_mask(p, L):
    img = Image.new('L', (W, H), 0)
    sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, L, 0, MM(0.01), pcbnew.ERROR_INSIDE)
    draw_poly(img, sp, 255)
    m = np.array(img) > 0
    if not m.any():
        x, y = px(p.GetPosition()); m[int(round(y)), int(round(x))] = True
    return m


def seg_mask(pts, width_mm):
    img = Image.new('L', (W, H), 0); d = ImageDraw.Draw(img)
    wpx = max(1, int(round(width_mm / G)))
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        d.line([(x1, y1), (x2, y2)], fill=255, width=wpx)
    for x, y in pts:
        r = width_mm / 2 / G; d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.array(img) > 0


new_tracks, new_vias, report = [], [], []
t0 = time.time()
for name in nets:
    net = b.FindNet(name); code = net.GetNetCode(); nc = nclass(name)
    w = WOVR or TM(nc.GetTrackWidth()); clr = CLRMAX + G * 0.4; vd, vdr = TM(nc.GetViaDiameter()), TM(nc.GetViaDrill())
    free, viafree = {}, {}
    for L in LAYERS:
        other = (lab[L] != 0) & (lab[L] != code)
        own = lab[L] == code
        free[L] = (~grow(other, clr + w / 2) | own) & shrink(area, EDGE + w / 2)
        viafree[L] = ~grow(other, clr + vd / 2) & shrink(area, EDGE + vd / 2)
    via_ok = viafree[pcbnew.F_Cu] & viafree[pcbnew.B_Cu]
    pads = [(r, p) for r, p in pads_by_net[name]]
    tree = {L: lab[L] == code for L in LAYERS}          # own copper already there (planes, earlier tracks)
    pm = {(r, p.GetNumber(), L): pad_mask(p, L) for r, p in pads for L in LAYERS if p.IsOnLayer(L)}

    def connected(r, p):
        return any((pm[(r, p.GetNumber(), L)] & tree_c[L]).any() for L in LAYERS if (r, p.GetNumber(), L) in pm)

    has_zone = any(z.GetNetCode() == code and not z.GetIsRuleArea() for z in b.Zones())
    tree_c = {L: np.zeros((H, W), bool) for L in LAYERS}
    zone_in = {L: np.zeros((H, W), bool) for L in LAYERS}       # plane cells at least 2 cells inside the fill
    own_segs = {L: [] for L in LAYERS}                            # own tracks (mm) for snapping ends
    if has_zone:
        for z in b.Zones():
            if z.GetNetCode() == code:
                for L in LAYERS:
                    if z.IsOnLayer(L):
                        img = Image.new('L', (W, H), 0); draw_poly(img, z.GetFilledPolysList(L), 255)
                        zm = np.array(img) > 0; tree_c[L] |= zm; zone_in[L] |= shrink(zm, 2 * G)
    own_tracks = [t for t in b.GetTracks() if t.GetNetCode() == code]   # a rerun starts from the net's existing tracks
    for t in own_tracks:
        for L in LAYERS:
            if t.IsOnLayer(L):
                img = Image.new('L', (W, H), 0)
                sp = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(sp, L, 0, MM(0.01), pcbnew.ERROR_INSIDE)
                draw_poly(img, sp, 255); tree_c[L] |= np.array(img) > 0
                if t.GetClass() == 'PCB_TRACK':
                    own_segs[L].append((TM(t.GetStart().x), TM(t.GetStart().y), TM(t.GetEnd().x), TM(t.GetEnd().y)))
    if has_zone or own_tracks:
        pass
    else:
        cx = sum(TM(p.GetPosition().x) for _, p in pads) / len(pads); cy = sum(TM(p.GetPosition().y) for _, p in pads) / len(pads)
        r0, p0 = min(pads, key=lambda rp: math.hypot(TM(rp[1].GetPosition().x) - cx, TM(rp[1].GetPosition().y) - cy))
        for L in LAYERS:
            if (r0, p0.GetNumber(), L) in pm: tree_c[L] |= pm[(r0, p0.GetNumber(), L)]
    track_c = {L: np.zeros((H, W), bool) for L in LAYERS}
    for L in LAYERS:
        for x1, y1, x2, y2 in own_segs[L]:
            track_c[L] |= seg_mask([((x1 - X0) / G, (y1 - Y0) / G), ((x2 - X0) / G, (y2 - Y0) / G)], 0.1)
    total = 0.0
    while True:
        todo = [(r, p) for r, p in pads if not connected(r, p)]
        if not todo: break
        ty, tx = np.nonzero(tree_c[pcbnew.F_Cu] | tree_c[pcbnew.B_Cu])

        def nearest(x, y):
            i = int(np.argmin((tx - x) ** 2 + (ty - y) ** 2)); return int(tx[i]), int(ty[i])

        def octile(x, y, a, c):
            return max(abs(x - a), abs(y - c)) + 0.414 * min(abs(x - a), abs(y - c))

        def zone_fill_only(L, x, y):                      # a plane cell that is not deep inside the fill
            return not zone_in[L][y, x] and not any(pm[k][y, x] for k in pm if k[2] == L) and not track_c[L][y, x]

        r, p = min(todo, key=lambda rp: octile(*px(rp[1].GetPosition()), *nearest(*px(rp[1].GetPosition()))))
        sx, sy = (int(round(v)) for v in px(p.GetPosition()))
        gx, gy = nearest(sx, sy)                          # aim at the closest point of the tree

        def hdist(x, y):
            return octile(x, y, gx, gy)

        samp = [(gx, gy)]
        start_layers = [L for L in LAYERS if p.IsOnLayer(L)]
        # A* over (layer index, x, y, dir)
        lx0, ly0 = max(0, min(sx, gx) - 80), max(0, min(sy, gy) - 80)
        lx1, ly1 = min(W - 1, max(sx, gx) + 80), min(H - 1, max(sy, gy) + 80)
        openq, g, parent = [], {}, {}
        for li, L in enumerate(LAYERS):
            if L in start_layers:
                s = (li, sx, sy, 8); g[s] = 0.0; heapq.heappush(openq, (hdist(sx, sy), 0.0, s))
        goal = None; pmask_own = {L: pm[(r, p.GetNumber(), L)] for L in LAYERS if (r, p.GetNumber(), L) in pm}
        n = 0
        while openq:
            f_, gc, s = heapq.heappop(openq)
            if gc > g.get(s, 1e18): continue
            li, x, y, d = s; L = LAYERS[li]
            if tree_c[L][y, x] and (zone_in[L][y, x] or not (tree_c[L][y, x] and zone_fill_only(L, x, y))):
                goal = s; break
            n += 1
            if n > 400000: break
            for nd, (dx, dy) in enumerate(DIRS):
                nx, ny = x + dx, y + dy
                if not (lx0 <= nx <= lx1 and ly0 <= ny <= ly1): continue
                if not free[L][ny, nx]:
                    continue
                if dx and dy and not (free[L][y, nx] or free[L][ny, x]):
                    continue
                step = (1.414 if dx and dy else 1.0) * (BCOST if li else 1.0)
                tc = 0.0 if d == 8 else TURN[min((nd - d) % 8, (d - nd) % 8)]
                ns = (li, nx, ny, nd); ng = gc + step + tc
                if ng < g.get(ns, 1e18):
                    g[ns] = ng; parent[ns] = s; heapq.heappush(openq, (ng + hdist(nx, ny), ng, ns))
            if via_ok[y, x]:
                ns = (1 - li, x, y, 8); ng = gc + VIACOST
                if free[LAYERS[1 - li]][y, x] and ng < g.get(ns, 1e18):
                    g[ns] = ng; parent[ns] = s; heapq.heappush(openq, (ng + hdist(x, y), ng, ns))
        if goal is None:
            report.append(f'  FAILED {name}: {r}.{p.GetNumber()}')
            for L in LAYERS:                              # don't try this pad again
                if (r, p.GetNumber(), L) in pm: tree_c[L] |= pm[(r, p.GetNumber(), L)]
            continue
        goal_pad = None                                   # did the path end on a pad? then finish at its centre
        for (gr, gp) in pads:
            key = (gr, gp.GetNumber(), LAYERS[goal[0]])
            if key in pm and pm[key][goal[2], goal[1]]:
                goal_pad = gp; break
        path = []; s = goal
        while s in parent: path.append(s); s = parent[s]
        path.append(s); path.reverse()
        # split into layer runs, simplify collinear points, emit tracks + vias
        runs, cur = [], [path[0]]
        for s in path[1:]:
            if s[0] != cur[-1][0]:
                runs.append(cur); new_vias.append((s[1], s[2], code, vd, vdr)); cur = [s]
            else:
                cur.append(s)
        runs.append(cur)
        for k, run in enumerate(runs):
            L = LAYERS[run[0][0]]
            pts = [(run[0][1], run[0][2])]
            for s0, s1 in zip(run, run[1:]):
                if len(pts) >= 2:
                    (ax, ay), (bx_, by_) = pts[-2], pts[-1]
                    if (bx_ - ax, by_ - ay) != (0, 0) and (s1[1] - bx_) * (by_ - ay) == (s1[2] - by_) * (bx_ - ax) \
                            and (s1[1] - bx_) * (bx_ - ax) >= 0 and (s1[2] - by_) * (by_ - ay) >= 0:
                        pts[-1] = (s1[1], s1[2]); continue
                pts.append((s1[1], s1[2]))
            mmpts = [to_mm(x, y) for x, y in pts]
            if k == 0:                                    # start exactly on the pad centre
                mmpts[0] = (TM(p.GetPosition().x), TM(p.GetPosition().y))
            if k == len(runs) - 1 and goal_pad is not None:   # and finish exactly on the pad it reached
                mmpts.append((TM(goal_pad.GetPosition().x), TM(goal_pad.GetPosition().y)))
            elif k == len(runs) - 1 and not zone_in[L][goal[2], goal[1]] and own_segs[L]:
                ex, ey = mmpts[-1]; best = None                # finish exactly on the own track it reached
                for x1, y1, x2, y2 in own_segs[L]:
                    dx_, dy_ = x2 - x1, y2 - y1; l2 = dx_ * dx_ + dy_ * dy_
                    tt = 0 if l2 == 0 else max(0, min(1, ((ex - x1) * dx_ + (ey - y1) * dy_) / l2))
                    q = (x1 + tt * dx_, y1 + tt * dy_); dd = math.hypot(q[0] - ex, q[1] - ey)
                    if best is None or dd < best[0]: best = (dd, q)
                if best and 0 < best[0] < 1.0: mmpts.append(best[1])
            for (x1, y1), (x2, y2) in zip(mmpts, mmpts[1:]):
                if (x1, y1) != (x2, y2):
                    new_tracks.append((x1, y1, x2, y2, L, code, w)); total += math.hypot(x2 - x1, y2 - y1)
                    own_segs[L].append((x1, y1, x2, y2))
                    track_c[L] |= seg_mask([((x1 - X0) / G, (y1 - Y0) / G), ((x2 - X0) / G, (y2 - Y0) / G)], 0.1)
            m = seg_mask(pts, w)
            lab[L][m & (lab[L] == 0)] = code; tree_c[L] |= m
        for (vx, vy, vc, vdd, _) in new_vias[-(len(runs) - 1):] if len(runs) > 1 else []:
            for L in LAYERS:
                m = seg_mask([(vx, vy)], vdd); lab[L][m & (lab[L] == 0)] = code; tree_c[L] |= m
        for L in LAYERS:
            if L in pmask_own: tree_c[L] |= pmask_own[L]
    report.append(f'{name:28s} {total:6.1f} mm')

for x1, y1, x2, y2, L, code, w in new_tracks:
    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    t.SetWidth(MM(w)); t.SetLayer(L); t.SetNetCode(code); b.Add(t)
for vx, vy, code, vd, vdr in new_vias:
    x, y = to_mm(vx, vy)
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(vdr)); v.SetWidth(pcbnew.F_Cu, MM(vd)); v.SetNetCode(code)
    b.Add(v)
b.Save(dst)
print('\n'.join(report))
print(f'{len(new_tracks)} segments, {len(new_vias)} vias, {time.time() - t0:.0f} s')
