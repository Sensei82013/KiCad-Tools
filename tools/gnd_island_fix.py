"""gnd_island_fix.py in.kicad_pcb out.kicad_pcb [NET] [--solid REF.PAD,...] -- reconnect a top-layer pour to the
bottom plane after routing. KiCad's Python; the board must be filled (refill.py) first. Refill again afterwards.

Assumes NET (default GND) is a solid plane on B.Cu and a pour on F.Cu that the tracks have cut into pieces.
  1. every F.Cu fill piece of NET with no NET via or through-hole NET pad in it gets a via, at the first point
     (0.25 mm grid, nearest the piece's centre) that sits inside both fills with margin and clear of other copper
  2. every SMD pad of NET that touches no F.Cu fill gets a short track to a via placed next to it the same way
  3. --solid REF.PAD,...: those pads join the pours solidly (fixes starved thermals)
  --via REF.PAD,...: give these pads a track + via even if they look connected (DRC still lists them)
Pads that already have a NET track attached are skipped.
"""
import sys, math, pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
args = sys.argv[1:]
src, dst = args[0], args[1]
NET = args[2] if len(args) > 2 and not args[2].startswith('--') else 'GND'
solid = args[args.index('--solid') + 1].split(',') if '--solid' in args else []
force = set(args[args.index('--via') + 1].split(',')) if '--via' in args else set()   # REF.PAD: always via
VD, DR, CL = 0.8, 0.4, 0.3                       # via, drill, clearance to other copper
b = pcbnew.LoadBoard(src)
net = b.FindNet(NET); code = net.GetNetCode()
fill = {}
for L in (pcbnew.F_Cu, pcbnew.B_Cu):
    s = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetCode() == code and z.IsOnLayer(L):
            s.Append(z.GetFilledPolysList(L))
    fill[L] = s
inner_b = pcbnew.SHAPE_POLY_SET(fill[pcbnew.B_Cu]); inner_b.Inflate(-MM(VD / 2 + 0.15), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
other = pcbnew.SHAPE_POLY_SET()                   # other nets' copper (and holes), grown by clearance + via radius
anchors = []
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetCode() == code and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            anchors.append(p.GetPosition())
        if p.GetNetCode() != code or p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, pcbnew.F_Cu, 0, MM(0.01), pcbnew.ERROR_OUTSIDE)
            other.Append(sp)
            if p.GetDrillSize().x:
                sp2 = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp2, pcbnew.B_Cu, 0, MM(0.01), pcbnew.ERROR_OUTSIDE)
                other.Append(sp2)
for t in b.GetTracks():
    if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == code:
        anchors.append(t.GetPosition())
    sp = pcbnew.SHAPE_POLY_SET()
    lay = t.GetLayer() if t.GetClass() == 'PCB_TRACK' else pcbnew.F_Cu
    t.TransformShapeToPolygon(sp, lay, 0, MM(0.01), pcbnew.ERROR_OUTSIDE)
    if t.GetNetCode() != code or t.GetClass() == 'PCB_VIA':
        other.Append(sp)
other.Simplify()
other_t = pcbnew.SHAPE_POLY_SET(other); other_t.Inflate(MM(CL + 0.2), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
other.Inflate(MM(CL + VD / 2), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
added = []


def ok(x, y, region, frm=None):
    v = pcbnew.VECTOR2I(MM(x), MM(y))
    if not (region.Contains(v) and inner_b.Contains(v) and not other.Contains(v) and all(
            math.hypot(x - ax, y - ay) > VD + CL for ax, ay in added)):
        return False
    if frm is not None:                                  # the pad-to-via track must not cross other copper
        fx, fy, fpad = frm
        for k in range(1, 21):
            q = pcbnew.VECTOR2I(MM(fx + (x - fx) * k / 20), MM(fy + (y - fy) * k / 20))
            if other_t.Contains(q) and not fpad.HitTest(q):
                return False
    return True


def add_via(x, y):
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(DR)); v.SetWidth(pcbnew.F_Cu, MM(VD)); v.SetNet(net)
    b.Add(v); added.append((x, y))


def search(cx, cy, region, rmax=12.0, frm=None):
    for k in range(0, int(rmax / 0.25)):
        r = k * 0.25; n = max(1, int(2 * math.pi * r / 0.25))
        for i in range(n):
            a = 2 * math.pi * i / n; x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            if ok(x, y, region, frm): return x, y
    return None


# 1. unanchored F.Cu pieces
fp = fill[pcbnew.F_Cu]; n1 = 0
for i in range(fp.OutlineCount()):
    one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(fp.Outline(i))
    for h in range(fp.HoleCount(i)): one.AddHole(fp.Hole(i, h))
    if any(one.Contains(a) for a in anchors): continue
    shrunk = pcbnew.SHAPE_POLY_SET(one); shrunk.Inflate(-MM(VD / 2 + 0.15), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
    if shrunk.OutlineCount() == 0:                 # too small for a via: its SMD pads get their own via (step 2)
        grown = pcbnew.SHAPE_POLY_SET(one); grown.Inflate(MM(0.7), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
        for f in b.GetFootprints():
            for p in f.Pads():
                if p.GetNetCode() == code and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and grown.Contains(p.GetPosition()):
                    force.add(f'{f.GetReference()}.{p.GetNumber()}')
        continue
    bb = one.BBox(); c = search(TM(bb.Centre().x), TM(bb.Centre().y), shrunk, max(TM(bb.GetWidth()), TM(bb.GetHeight())))
    if c: add_via(*c); n1 += 1
    else: print('no via spot for F piece at', round(TM(bb.Centre().x), 1), round(TM(bb.Centre().y), 1))
# 2. stranded SMD pads
n2 = 0
everywhere = pcbnew.SHAPE_POLY_SET(); everywhere.NewOutline()
for x, y in ((-1e3, -1e3), (1e3, -1e3), (1e3, 1e3), (-1e3, 1e3)): everywhere.Append(MM(x), MM(y))
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetCode() != code or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD: continue
        # look past the thermal-relief gap: a thermally relieved pad sits in a gap ~0.5 mm wide
        gap = max((z.GetThermalReliefGap() for z in b.Zones() if z.GetNetCode() == code), default=MM(0.5))
        sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, pcbnew.F_Cu, gap + MM(0.15), MM(0.01), pcbnew.ERROR_OUTSIDE)
        touches = any(fill[pcbnew.F_Cu].Contains(sp.Outline(0).CPoint(j)) for j in range(sp.Outline(0).PointCount()))
        own = any(t.GetNetCode() == code and t.GetClass() == 'PCB_TRACK' and (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd()))
                  for t in b.GetTracks())
        if f'{f.GetReference()}.{p.GetNumber()}' not in force and (touches or own): continue
        px, py = TM(p.GetPosition().x), TM(p.GetPosition().y)
        c = search(px, py, everywhere, 3.0, (px, py, p))
        if not c: print('no via spot next to', f.GetReference(), p.GetNumber()); continue
        add_via(*c)
        t = pcbnew.PCB_TRACK(b); t.SetStart(p.GetPosition()); t.SetEnd(pcbnew.VECTOR2I(MM(c[0]), MM(c[1])))
        t.SetWidth(MM(0.4)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net); b.Add(t); n2 += 1
        print('via for stranded pad', f.GetReference(), p.GetNumber())
# 3. solid connections
for s in solid:
    ref, num = s.split('.')
    for p in b.FindFootprintByReference(ref).Pads():
        if p.GetNumber() == num: p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
b.Save(dst)
print(f'vias: {n1} for unanchored pieces, {n2} for stranded pads; solid pads {len(solid)}')
