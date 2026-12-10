"""Dump copper geometry of a board to JSON (mm) for planning/plotting."""
import pcbnew, sys, json
B = pcbnew.LoadBoard(sys.argv[1])
TM = pcbnew.ToMM
def poly(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([[TM(o.CPoint(j).x), TM(o.CPoint(j).y)] for j in range(o.PointCount())])
    return out
D = {"pads": [], "tracks": [], "vias": [], "keepouts": [], "crtyd": [], "fills": {}}
for fp in B.GetFootprints():
    side = "B" if fp.IsFlipped() else "F"
    for p in fp.Pads():
        for lay, ln in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
            if not p.IsOnLayer(lay):
                continue
            sp = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(sp, lay, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
            D["pads"].append({"ref": fp.GetReference(), "num": p.GetNumber(), "net": p.GetNetname(), "layer": ln, "poly": poly(sp),
                              "x": TM(p.GetPosition().x), "y": TM(p.GetPosition().y), "th": p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH})
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
    D["crtyd"].append({"ref": fp.GetReference(), "side": side, "poly": poly(cy), "x": TM(fp.GetPosition().x), "y": TM(fp.GetPosition().y)})
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA":
        D["vias"].append({"x": TM(t.GetPosition().x), "y": TM(t.GetPosition().y), "d": TM(t.GetWidth(pcbnew.F_Cu)), "net": t.GetNetname()})
    elif t.GetClass() == "PCB_TRACK":
        D["tracks"].append({"a": [TM(t.GetStart().x), TM(t.GetStart().y)], "b": [TM(t.GetEnd().x), TM(t.GetEnd().y)], "w": TM(t.GetWidth()), "layer": "F" if t.GetLayer() == pcbnew.F_Cu else "B", "net": t.GetNetname()})
    else:
        D["tracks"].append({"arc": True, "a": [TM(t.GetStart().x), TM(t.GetStart().y)], "b": [TM(t.GetEnd().x), TM(t.GetEnd().y)], "w": TM(t.GetWidth()), "layer": "F" if t.GetLayer() == pcbnew.F_Cu else "B", "net": t.GetNetname()})
for z in B.Zones():
    if z.GetIsRuleArea():
        D["keepouts"].append({"name": z.GetZoneName(), "layer": "F" if z.IsOnLayer(pcbnew.F_Cu) else "B", "poly": poly(z.Outline())})
    else:
        for lay, ln in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
            if z.IsOnLayer(lay):
                D["fills"][ln] = poly(z.GetFilledPolysList(lay))
# drawings on Edge.Cuts / silkscreen not needed
json.dump(D, open(sys.argv[2], "w"))
print("pads", len(D["pads"]), "tracks", len(D["tracks"]), "vias", len(D["vias"]), "keepouts", len(D["keepouts"]))
