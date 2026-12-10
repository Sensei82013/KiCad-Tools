"""plottracks.py board.kicad_pcb out.png [scale px/mm] -- PNG of the board's tracks and vias (no fills):
F.Cu red, B.Cu blue, width to scale, pads grey, outline black. Quick visual check of autorouter output.
KiCad's Python (needs pcbnew) + PIL."""
import sys, pcbnew
from PIL import Image, ImageDraw
T = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); out = sys.argv[2]; S = float(sys.argv[3]) if len(sys.argv) > 3 else 8
bb = b.GetBoardEdgesBoundingBox()
X0, Y0 = T(bb.GetX()) - 2, T(bb.GetY()) - 2
W, H = int((T(bb.GetWidth()) + 4) * S), int((T(bb.GetHeight()) + 4) * S)
im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
P = lambda v: ((T(v.x) - X0) * S, (T(v.y) - Y0) * S)
for f in b.GetFootprints():
    for p in f.Pads():
        sp = pcbnew.SHAPE_POLY_SET()
        p.TransformShapeToPolygon(sp, pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
        for i in range(sp.OutlineCount()):
            o = sp.Outline(i)
            d.polygon([P(o.CPoint(j)) for j in range(o.PointCount())], fill=(170, 170, 170))
    r = f.GetPosition()
    d.text(P(r), f.GetReference(), fill=(0, 120, 0))
for layer, col in ((pcbnew.B_Cu, (40, 80, 230)), (pcbnew.F_Cu, (220, 40, 40))):
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == layer:
            d.line([P(t.GetStart()), P(t.GetEnd())], fill=col, width=max(1, int(T(t.GetWidth()) * S)))
for t in b.GetTracks():
    if t.GetClass() == 'PCB_VIA':
        x, y = P(t.GetPosition()); r = T(t.GetWidth(pcbnew.F_Cu)) * S / 2
        d.ellipse([x - r, y - r, x + r, y + r], fill=(0, 0, 0))
for g in b.GetDrawings():
    if g.GetLayer() == pcbnew.Edge_Cuts:
        d.line([P(g.GetStart()), P(g.GetEnd())], fill=(0, 0, 0), width=2)
im.save(out); print('saved', out, W, H)
