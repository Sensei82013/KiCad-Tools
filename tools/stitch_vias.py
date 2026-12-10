"""stitch_vias.py in.kicad_pcb out.kicad_pcb [NET] [pitch_mm] [via_d] [drill] -- GND stitching vias on a grid.

KiCad's Python. The board must already be filled (run refill.py first). A via goes at a grid point only if a
disc (via radius + 0.6 mm) around it lies inside NET's fill on BOTH outer layers, and it is >= 0.5 mm clear of
every courtyard (no vias under parts) and of every pad / track / via of any net. Refill afterwards.
Defaults: NET GND, pitch 7 mm, via 0.8 / 0.4 mm.
"""
import sys, math, pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
src, dst = sys.argv[1], sys.argv[2]
NET = sys.argv[3] if len(sys.argv) > 3 else 'GND'
PITCH = float(sys.argv[4]) if len(sys.argv) > 4 else 7.0
VD = float(sys.argv[5]) if len(sys.argv) > 5 else 0.8
DR = float(sys.argv[6]) if len(sys.argv) > 6 else 0.4
b = pcbnew.LoadBoard(src)
net = b.FindNet(NET)
fill = {}
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    s = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == NET and z.IsOnLayer(layer):
            s.Append(z.GetFilledPolysList(layer))
    fill[layer] = s
keep = pcbnew.SHAPE_POLY_SET()
for f in b.GetFootprints():
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    if c.OutlineCount(): keep.Append(c)
    else:
        r = f.GetBoundingBox(False, False); keep.NewOutline(); k = keep.OutlineCount() - 1
        for x, y in ((r.GetX(), r.GetY()), (r.GetRight(), r.GetY()), (r.GetRight(), r.GetBottom()), (r.GetX(), r.GetBottom())):
            keep.Append(x, y, k)
    for p in f.Pads():
        sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, pcbnew.F_Cu, 0, MM(0.01), pcbnew.ERROR_OUTSIDE); keep.Append(sp)
for t in b.GetTracks():
    sp = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(sp, t.GetLayer() if t.GetClass() == 'PCB_TRACK' else pcbnew.F_Cu, 0, MM(0.01), pcbnew.ERROR_OUTSIDE)
    keep.Append(sp)
keep.Simplify(); keep.Inflate(MM(0.5 + VD / 2), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))
bb = b.GetBoardEdgesBoundingBox()
x0, y0, x1, y1 = TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom())
rr = VD / 2 + 0.6
n = 0
y = y0 + PITCH / 2
row = 0
while y < y1:
    x = x0 + PITCH / 2 + (PITCH / 2 if row % 2 else 0)        # staggered rows
    while x < x1:
        pts = [(x + rr * math.cos(a * math.pi / 4), y + rr * math.sin(a * math.pi / 4)) for a in range(8)] + [(x, y)]
        P = lambda q: pcbnew.VECTOR2I(MM(q[0]), MM(q[1]))
        if (all(fill[pcbnew.F_Cu].Contains(P(q)) and fill[pcbnew.B_Cu].Contains(P(q)) for q in pts)
                and not keep.Contains(P((x, y)))):
            v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P((x, y)))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(DR)); v.SetWidth(pcbnew.F_Cu, MM(VD)); v.SetNet(net)
            b.Add(v); n += 1
        x += PITCH
    y += PITCH * 0.866; row += 1
b.Save(dst)
print('stitching vias', n)
