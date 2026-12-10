"""astar_route.py jobs.json -- small 2-layer grid router for a few nets (KiCad's Python).

Written for the link lines (J3 -> U6 -> R6..R10) on the tiles that can't take a copy of
A1-D4's hand routing. Everything comes from the JSON job file:

  board, out          input / output .kicad_pcb (refill zones afterwards in a new process)
  grid                grid step in mm (0.1)
  width, clr, margin  track width, clearance to other nets, extra safety added to every clearance
  via_d, via_drill    via size
  via_cost, turn45, turn90   costs in mm of track
  edge                [x0, y0, x1, y1] board outline as a rectangle (0.5 mm copper-to-edge)
  corridor            {"B": [[x0,y0,x1,y1], ...], "F": [...]}  where track centres may go
  noB, noF            rectangles closed to that layer (tracks and vias)
  keepout_layers      layers whose coil keep-out octagons are hard walls (slots are ignored)
  octagon_walls       {"F": "B"}: use another layer's octagons as a layer's walls
  moves               [{"ref", "x", "y", "rot"}] footprints to move first
  extra               [{"net", "layer", "pts": [[x,y],...]}] fixed tracks to add first
  jobs                [{"net", "from": ["J3.2" | "net"], "to": [...]}] in routing order;
                      "net" means any copper of that net already on the board
                      Optional per job (2026-11-28, LED routing): "width" (track width), "via_cost",
                      "layer_cost" {"B": 3.0} (step cost factor per layer), "walls" [[x0,y0,x1,y1], ...]
                      (closed to tracks and vias for this job only, e.g. the coil slot lines for a
                      5 V net), "max_expand", "window" [x0,y0,x1,y1] (route inside it only: faster)

Each job is routed with A* on (layer, x, y, direction): 8 directions, 45 deg turns cheap,
90 deg dear, sharper turns not allowed, vias where the via raster allows. The route is
added to the board before the next job, so later nets keep clear of it.
"""
import heapq, json, math, os, sys
import pcbnew
from PIL import Image, ImageChops, ImageDraw

J = json.load(open(sys.argv[1]))
MM, TM = pcbnew.FromMM, pcbnew.ToMM
G = J.get("grid", 0.1)
W = J.get("width", 0.2)
CLR = J.get("clr", 0.2)
MARGIN = J.get("margin", 0.03)
VD, VDR = J.get("via_d", 0.6), J.get("via_drill", 0.3)
VIA_COST, T45, T90 = J.get("via_cost", 3.0), J.get("turn45", 0.3), J.get("turn90", 1.5)
LAYERS = {"B": pcbnew.B_Cu, "F": pcbnew.F_Cu}
LN = ["B", "F"]

B = pcbnew.LoadBoard(J["board"])

for m in J.get("moves", []):
    f = B.FindFootprintByReference(m["ref"])
    f.SetPosition(pcbnew.VECTOR2I(MM(m["x"]), MM(m["y"])))
    if "rot" in m:
        f.SetOrientationDegrees(m["rot"])
    print("moved", m["ref"], [(p.GetNumber(), p.GetNetname(), round(TM(p.GetPosition().x), 2), round(TM(p.GetPosition().y), 2)) for p in f.Pads()])


def add_track(net, layer, a, b, w=None):
    t = pcbnew.PCB_TRACK(B)
    t.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    t.SetWidth(MM(w or W)); t.SetLayer(LAYERS[layer]); t.SetNet(B.FindNet(net)); B.Add(t)


def add_via(net, x, y):
    v = pcbnew.PCB_VIA(B)
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(VDR)); v.SetWidth(pcbnew.F_Cu, MM(VD))
    v.SetNet(B.FindNet(net)); B.Add(v)


for e in J.get("extra", []):
    for a, b in zip(e["pts"], e["pts"][1:]):
        add_track(e["net"], e["layer"], a, b, e.get("width"))
for v in J.get("extra_vias", []):
    add_via(v["net"], v["x"], v["y"])

# ---- grid window: bounding box of the corridors
rects = [r for L in LN for r in J["corridor"].get(L, [])]
GX0 = min(r[0] for r in rects) - 1.0; GY0 = min(r[1] for r in rects) - 1.0
GX1 = max(r[2] for r in rects) + 1.0; GY1 = max(r[3] for r in rects) + 1.0
NX, NY = int((GX1 - GX0) / G) + 1, int((GY1 - GY0) / G) + 1


def px(x, y):
    return ((x - GX0) / G, (y - GY0) / G)


def cell_xy(i, j):
    return (round(GX0 + i * G, 4), round(GY0 + j * G, 4))


def in_window(bb):
    return not (bb[2] < GX0 or bb[0] > GX1 or bb[3] < GY0 or bb[1] > GY1)


def octagons(layer):
    out = []
    for z in B.Zones():
        if not z.GetIsRuleArea() or not z.IsOnLayer(LAYERS[layer]):
            continue
        o = z.Outline().Outline(0)
        pts = [(TM(o.CPoint(k).x), TM(o.CPoint(k).y)) for k in range(o.PointCount())]
        xs = [p[0] for p in pts]
        # drop the slot's far end (the slot runs to the tile edge); the rest is the octagon
        far = min(xs) if abs(min(xs) - 19.5) < 1.0 else (max(xs) if abs(max(xs) - 244.5) < 1.0 else None)
        ys = [p[1] for p in pts]
        if far is None:
            far_y = min(ys) if abs(min(ys) - 19.5) < 1.0 else (max(ys) if abs(max(ys) - 244.5) < 1.0 else None)
            pts = [p for p in pts if far_y is None or abs(p[1] - far_y) > 0.01]
        else:
            pts = [p for p in pts if abs(p[0] - far) > 0.01]
        out.append(hull(pts))
    return out


def hull(pts):
    pts = sorted(set(pts))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


# walls per layer: that layer's own keep-out octagons, or another layer's ({"F": "B"} uses the tighter
# B.Cu octagon as the F.Cu wall, letting F.Cu tracks into the band between the two keep-outs)
_src = J.get("octagon_walls", {})
OCT = {L: (octagons(_src.get(L, L)) if L in J.get("keepout_layers", ["B", "F"]) else []) for L in LN}


def pad_poly(p, layer, inflate):
    sp = pcbnew.SHAPE_POLY_SET()
    p.TransformShapeToPolygon(sp, LAYERS[layer], MM(inflate), MM(0.005), pcbnew.ERROR_OUTSIDE)
    res = []
    for k in range(sp.OutlineCount()):
        o = sp.Outline(k)
        res.append([(TM(o.CPoint(m).x), TM(o.CPoint(m).y)) for m in range(o.PointCount())])
    return res


def draw_poly(d, pts):
    if len(pts) >= 3:
        d.polygon([px(*q) for q in pts], fill=1)


def draw_seg(d, a, b, r):
    pa, pb = px(*a), px(*b)
    d.line([pa, pb], fill=1, width=max(1, int(round(2 * r / G))))
    for q in (pa, pb):
        d.ellipse([q[0] - r / G, q[1] - r / G, q[0] + r / G, q[1] + r / G], fill=1)


def draw_circle(d, c, r):
    q = px(*c)
    d.ellipse([q[0] - r / G, q[1] - r / G, q[0] + r / G, q[1] + r / G], fill=1)


def rect_mask(rs):
    im = Image.new("1", (NX, NY), 0); d = ImageDraw.Draw(im)
    for r in rs:
        a, b = px(r[0], r[1]), px(r[2], r[3])
        d.rectangle([a[0], a[1], b[0], b[1]], fill=1)
    return im


def rasters(net, width=None, walls=()):
    """blocked-for-track per layer and blocked-for-via, for routing `net`"""
    hw = (width or W) / 2
    tr = {L: Image.new("1", (NX, NY), 0) for L in LN}
    vi = Image.new("1", (NX, NY), 0)
    td = {L: ImageDraw.Draw(tr[L]) for L in LN}
    vd = ImageDraw.Draw(vi)
    rt, rv = CLR + hw + MARGIN, CLR + VD / 2 + MARGIN
    for f in B.GetFootprints():
        bb = f.GetBoundingBox(False, False)
        if not in_window((TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom()))):
            continue
        for p in f.Pads():
            for L in LN:
                if not p.IsOnLayer(LAYERS[L]):
                    continue
                if p.GetNetname() != net or not net:
                    for poly in pad_poly(p, L, rt): draw_poly(td[L], poly)
                    for poly in pad_poly(p, L, rv): draw_poly(vd, poly)
                else:
                    for poly in pad_poly(p, L, VD / 2 + 0.05): draw_poly(vd, poly)   # no via in pad
    for t in B.GetTracks():
        n = t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            c = (TM(t.GetPosition().x), TM(t.GetPosition().y))
            if not in_window((c[0] - 1, c[1] - 1, c[0] + 1, c[1] + 1)):
                continue
            r = TM(t.GetWidth(pcbnew.F_Cu)) / 2
            if n != net:
                for L in LN: draw_circle(td[L], c, r + rt)
                draw_circle(vd, c, r + rv)
            else:
                draw_circle(vd, c, r + VD / 2 + 0.05)
        else:
            a = (TM(t.GetStart().x), TM(t.GetStart().y)); b = (TM(t.GetEnd().x), TM(t.GetEnd().y))
            if not in_window((min(a[0], b[0]) - 1, min(a[1], b[1]) - 1, max(a[0], b[0]) + 1, max(a[1], b[1]) + 1)):
                continue
            if n == net:
                continue
            L = "F" if t.GetLayer() == pcbnew.F_Cu else ("B" if t.GetLayer() == pcbnew.B_Cu else None)
            if L is None:
                continue
            r = TM(t.GetWidth()) / 2
            draw_seg(td[L], a, b, r + rt)
            draw_seg(vd, a, b, r + rv)
    # octagons: walls for their layer; a via touches both layers
    for L in LN:
        for o in OCT[L]:
            draw_poly(td[L], o)
            for a, b in zip(o, o[1:] + o[:1]):
                draw_seg(td[L], a, b, hw + MARGIN)
            draw_poly(vd, o)
            for a, b in zip(o, o[1:] + o[:1]):
                draw_seg(vd, a, b, VD / 2 + MARGIN)
    # board edge, corridors and closed rectangles
    ex0, ey0, ex1, ey1 = J["edge"]
    ones = Image.new("1", (NX, NY), 1)
    for L in LN:
        allowed = Image.new("1", (NX, NY), 0); d = ImageDraw.Draw(allowed)
        for r in J["corridor"].get(L, []):
            a, b = px(r[0], r[1]), px(r[2], r[3]); d.rectangle([a[0], a[1], b[0], b[1]], fill=1)
        for r in J.get("no" + L, []):
            a, b = px(r[0], r[1]), px(r[2], r[3]); d.rectangle([a[0], a[1], b[0], b[1]], fill=0)
        inside = rect_mask([[ex0 + 0.5 + hw + MARGIN, ey0 + 0.5 + hw + MARGIN, ex1 - 0.5 - hw - MARGIN, ey1 - 0.5 - hw - MARGIN]])
        allowed = ImageChops.logical_and(allowed, inside)
        tr[L] = ImageChops.logical_or(tr[L], ImageChops.logical_xor(allowed, ones))
        if walls:
            tr[L] = ImageChops.logical_or(tr[L], rect_mask(walls))
    insv = rect_mask([[ex0 + 0.5 + VD / 2 + MARGIN, ey0 + 0.5 + VD / 2 + MARGIN, ex1 - 0.5 - VD / 2 - MARGIN, ey1 - 0.5 - VD / 2 - MARGIN]])
    vi = ImageChops.logical_or(vi, ImageChops.logical_xor(insv, ones))
    vi = ImageChops.logical_or(vi, ImageChops.logical_or(tr["B"], tr["F"]))
    return ({L: bytes(tr[L].tobytes("raw", "1")) for L in LN}, tr, vi)


def terminals(spec, net, skip=()):
    """cells (layer, i, j) of a terminal list, and pad centres to start/end the track at;
    `skip` lists pads ("REF.NUM") left out of a "net" terminal (the job's own start pads)"""
    cells, centres = set(), {}
    for s in spec:
        box = None
        if s.startswith("netbox:"):
            box = [float(v) for v in s[7:].split(",")]
            s = "net"
        if s.startswith("pt:"):
            x, y, L = s[3:].split(",")
            i, j = [int(round(v)) for v in px(float(x), float(y))]
            cells.add((L, i, j)); centres[(L, i, j)] = (float(x), float(y))
            continue
        if s == "net":
            for f in B.GetFootprints():
                for p in f.Pads():
                    if p.GetNetname() == net and f"{f.GetReference()}.{p.GetNumber()}" not in skip:
                        cells |= pad_cells(p, centres)
            for t in B.GetTracks():
                if t.GetNetname() != net:
                    continue
                if t.GetClass() == "PCB_VIA":
                    c = (TM(t.GetPosition().x), TM(t.GetPosition().y))
                    i, j = [int(round(v)) for v in px(*c)]
                    for L in LN:
                        cells.add((L, i, j)); centres.setdefault((L, i, j), c)
                else:
                    L = "F" if t.GetLayer() == pcbnew.F_Cu else "B"
                    a = (TM(t.GetStart().x), TM(t.GetStart().y)); b = (TM(t.GetEnd().x), TM(t.GetEnd().y))
                    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (G / 2)))
                    for k in range(n + 1):
                        q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                        c = (L, int(round(px(*q)[0])), int(round(px(*q)[1])))
                        cells.add(c); centres.setdefault(c, (round(q[0], 4), round(q[1], 4)))   # end exactly on the copper
        else:
            ref, num = s.split(".")
            p = next(p for p in B.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)
            cells |= pad_cells(p, centres)
        if box:
            cells = {c for c in cells if box[0] <= GX0 + c[1] * G <= box[2] and box[1] <= GY0 + c[2] * G <= box[3]}
    return {c for c in cells if 0 <= c[1] < NX and 0 <= c[2] < NY}, centres


def pad_cells(p, centres):
    out = set()
    c = (TM(p.GetPosition().x), TM(p.GetPosition().y))
    for L in LN:
        if not p.IsOnLayer(LAYERS[L]):
            continue
        im = Image.new("1", (NX, NY), 0); d = ImageDraw.Draw(im)
        for poly in pad_poly(p, L, -0.12): draw_poly(d, poly)
        bb = im.getbbox()
        if not bb:
            continue
        ld = im.load()
        for j in range(bb[1], bb[3]):
            for i in range(bb[0], bb[2]):
                if ld[i, j]:
                    out.add((L, i, j)); centres[(L, i, j)] = c
    return out


DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def astar(net, src, dst, tb, vb, lc=None, via_cost=None, max_expand=None):
    SQ2 = math.sqrt(2)
    lc = lc or {}
    LCF = {L: lc.get(L, 1.0) for L in LN}
    VC = VIA_COST if via_cost is None else via_cost
    dx0 = min(c[1] for c in dst); dx1 = max(c[1] for c in dst)
    dy0 = min(c[2] for c in dst); dy1 = max(c[2] for c in dst)

    def h(i, j):
        ax = max(dx0 - i, 0, i - dx1); ay = max(dy0 - j, 0, j - dy1)
        return G * (max(ax, ay) + (SQ2 - 1) * min(ax, ay))
    tbl = {L: tb[L] for L in LN}
    vbl = vb

    RS = (NX + 7) // 8          # mode "1" rows are padded to whole bytes

    def free(L, i, j):
        if not (0 <= i < NX and 0 <= j < NY):
            return False
        return not (tbl[L][j * RS + (i >> 3)] >> (7 - (i & 7)) & 1)

    def vfree(i, j):
        return not (vbl[j * RS + (i >> 3)] >> (7 - (i & 7)) & 1)

    g = {}; par = {}; pq = []
    for (L, i, j) in src:
        s = (L, i, j, 8)
        g[s] = 0.0; par[s] = None
        heapq.heappush(pq, (h(i, j), 0.0, s))
    n = 0
    while pq:
        f, gc, s = heapq.heappop(pq)
        if gc > g.get(s, 1e18) + 1e-9:
            continue
        L, i, j, d = s
        if (L, i, j) in dst and d != 8:
            path = []
            while s is not None:
                path.append(s); s = par[s]
            return path[::-1], n
        n += 1
        if n > (max_expand or J.get("max_expand", 4000000)):
            return None, n
        for nd, (di, dj) in enumerate(DIRS):
            if d != 8:
                t = min(abs(nd - d), 8 - abs(nd - d))
                if t > 2:
                    continue
                pen = (0, T45, T90)[t]
            else:
                pen = 0
            ni, nj = i + di, j + dj
            if not free(L, ni, nj) and not ((L, ni, nj) in dst and 0 <= ni < NX and 0 <= nj < NY):
                continue                    # a target cell may sit at exact clearance to a neighbour's copper
            if di and dj and not (free(L, i + di, j) or free(L, i, j + dj)):
                continue
            ng = gc + G * (SQ2 if di and dj else 1) * LCF[L] + pen
            ns = (L, ni, nj, nd)
            if ng < g.get(ns, 1e18) - 1e-9:
                g[ns] = ng; par[ns] = s
                heapq.heappush(pq, (ng + h(ni, nj), ng, ns))
        if d != 8 and vfree(i, j):
            oL = "F" if L == "B" else "B"
            if free(oL, i, j):
                ns = (oL, i, j, 8)
                ng = gc + VC
                if ng < g.get(ns, 1e18) - 1e-9:
                    g[ns] = ng; par[ns] = s
                    heapq.heappush(pq, (ng + h(i, j), ng, ns))
    return None, n


def to_copper(net, path, cs, ce, width=None):
    """path states -> tracks per layer (collinear runs merged) + vias"""
    pts = [(s[0], cell_xy(s[1], s[2])) for s in path]
    runs, cur = [], [pts[0]]
    for q in pts[1:]:
        if q[0] != cur[-1][0]:
            runs.append(cur); cur = [q]
        else:
            cur.append(q)
    runs.append(cur)
    first, last = path[0], path[-1]
    if (first[0], first[1], first[2]) in cs:
        runs[0].insert(0, (first[0], cs[(first[0], first[1], first[2])]))
    if (last[0], last[1], last[2]) in ce:
        runs[-1].append((last[0], ce[(last[0], last[1], last[2])]))
    nt = nv = 0
    for k, r in enumerate(runs):
        L = r[0][0]
        xy = [p[1] for p in r]
        simp = [xy[0]]
        for a, b in zip(xy[1:], xy[2:] + [None]):
            if b is None:
                simp.append(a); break
            d1 = (round(a[0] - simp[-1][0], 4), round(a[1] - simp[-1][1], 4))
            d2 = (round(b[0] - a[0], 4), round(b[1] - a[1], 4))
            if abs(d1[0] * d2[1] - d1[1] * d2[0]) > 1e-6 or d1[0] * d2[0] + d1[1] * d2[1] < 0:
                simp.append(a)
        for a, b in zip(simp, simp[1:]):
            if a != b:
                add_track(net, L, a, b, width); nt += 1
        if k + 1 < len(runs):
            add_via(net, *r[-1][1]); nv += 1
    return nt, nv


report = []
_WIN0 = (GX0, GY0, GX1, GY1)
for job in J["jobs"]:
    net = job["net"]
    # optional per-job window (much faster than the whole corridor box): rasters and search inside it only
    _w = job.get("window")
    GX0, GY0, GX1, GY1 = ((_w[0] - 1.0, _w[1] - 1.0, _w[2] + 1.0, _w[3] + 1.0) if _w else _WIN0)
    NX, NY = int((GX1 - GX0) / G) + 1, int((GY1 - GY0) / G) + 1
    tbits, tims, vim = rasters(net, job.get("width"), job.get("walls", ()))
    vbits = bytes(vim.tobytes("raw", "1"))
    src, cs = terminals(job["from"], net)
    dst, ce = terminals(job["to"], net, skip=[t for t in job["from"] if "." in t and ":" not in t])
    if J.get("dilate_targets", G <= 0.05):        # a target track's end may sit at exact clearance to a
        RS_ = (NX + 7) // 8                           # neighbour: let the route stop one free cell early
        def _free(L, i, j):
            return 0 <= i < NX and 0 <= j < NY and not (tbits[L][j * RS_ + (i >> 3)] >> (7 - (i & 7)) & 1)
        dst = dst | {(L, i + a, j + b) for (L, i, j) in dst for a in (-1, 0, 1) for b in (-1, 0, 1) if _free(L, i + a, j + b)}
    if any(t.startswith("net") for t in job["to"]):
        dst = {c for c in dst if c not in src}      # "net" includes the source pad itself
    else:
        src = {c for c in src if c not in dst}      # ... or the target pad
    if not src or not dst:
        report.append(f"{net} {job['from']}->{job['to']}: NO TERMINAL ({len(src)} source cells, {len(dst)} target cells)")
        print(report[-1]); continue
    path, n = astar(net, src, dst, tbits, vbits, job.get("layer_cost"), job.get("via_cost"), job.get("max_expand"))
    if path is None:
        report.append(f"{net} {job['from']}->{job['to']}: NO ROUTE ({n} expanded)")
        print(report[-1]); continue
    nt, nv = to_copper(net, path, cs, ce, job.get("width"))
    length = sum(G * (math.sqrt(2) if a[1] != b[1] and a[2] != b[2] else 1) for a, b in zip(path, path[1:]) if a[0] == b[0])
    report.append(f"{net} {job['from']}->{job['to']}: {nt} tracks, {nv} vias, {length:.1f} mm ({n} expanded)")
    print(report[-1], flush=True)
B.Save(J["out"])
print("saved", J["out"])
