"""List GND copper islands (fill outlines) that hold GND pads/vias, and which ones are not linked to the biggest group."""
import pcbnew, sys
B = pcbnew.LoadBoard(sys.argv[1])
TM = pcbnew.ToMM
gnd = B.FindNet("GND").GetNetCode()
islands = []      # (layer, polyset outline idx)
for z in B.Zones():
    if z.GetIsRuleArea() or z.GetNetCode() != gnd: continue
    for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(lay): continue
        fp = z.GetFilledPolysList(lay)
        for i in range(fp.OutlineCount()):
            single = pcbnew.SHAPE_POLY_SET()
            single.AddOutline(fp.Outline(i))
            for h in range(fp.HoleCount(i)):
                single.AddHole(fp.Hole(i, h))
            islands.append((lay, single, i))
# items: GND vias (both layers), GND pads (their layers), GND tracks
parent = list(range(len(islands)))
names = {}
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b): parent[find(a)] = find(b)
def hits(pt, lay):
    return [k for k, (l, ps, i) in enumerate(islands) if l == lay and ps.Contains(pt)]
for t in B.GetTracks():
    if t.GetNetCode() != gnd: continue
    if t.GetClass() == "PCB_VIA":
        h = hits(t.GetPosition(), pcbnew.F_Cu) + hits(t.GetPosition(), pcbnew.B_Cu)
        for a in h[1:]: union(h[0], a)
    else:
        h = hits(t.GetStart(), t.GetLayer()) + hits(t.GetEnd(), t.GetLayer())
        for a in h[1:]: union(h[0], a)
for fpr in B.GetFootprints():
    for p in fpr.Pads():
        if p.GetNetCode() != gnd: continue
        h = []
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not p.IsOnLayer(lay): continue
            sp = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(sp, lay, pcbnew.FromMM(0.05), pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE)
            o = sp.Outline(0)
            for j in range(o.PointCount()):
                h += hits(o.CPoint(j), lay)
            h = list(dict.fromkeys(h))
        names.setdefault(tuple(sorted(set(find(a) for a in h))) if h else None, []).append(f"{fpr.GetReference()}.{p.GetNumber()}")
        for a in h[1:]: union(h[0], a)
groups = {}
for k in range(len(islands)):
    groups.setdefault(find(k), []).append(k)
big = max(groups.values(), key=lambda g: sum(islands[k][1].Area() for k in g))
for g in groups.values():
    if g is big: continue
    area = sum(islands[k][1].Area() for k in g) / 1e12
    bb = islands[g[0]][1].BBox()
    members = [k for k in g]
    pads = [n for key, lst in names.items() if key and any(find(x) == find(g[0]) for x in key) for n in lst]
    print("detached group: islands", len(g), "pads", pads[:8], "area mm2 %.1f" % area, "layer", B.GetLayerName(islands[g[0]][0]),
          "bbox", round(TM(bb.GetX()),1), round(TM(bb.GetY()),1), round(TM(bb.GetRight()),1), round(TM(bb.GetBottom()),1))
print("groups", len(groups)); print("pads touching no fill:", names.get(None, [])[:40])
