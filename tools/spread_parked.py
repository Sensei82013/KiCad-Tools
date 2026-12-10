"""spread_parked.py in.kicad_pcb out.kicad_pcb REF,REF,... -- re-park unrouted footprints in free space (search window x0..x1, y0..y1 below) so courtyards stop overlapping; also sets TP* reference text to 1.0 mm. KiCad's Python."""
import sys, pcbnew
MM, TM = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
refs = sys.argv[3].split(',')
movers = [f for f in b.GetFootprints() if f.GetReference() in refs]
fixed = [f for f in b.GetFootprints() if f.GetReference() not in refs]


def cy(f):
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    r = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False, False)
    return TM(r.GetX()), TM(r.GetY()), TM(r.GetRight()), TM(r.GetBottom())


boxes = [cy(f) for f in fixed] + [(TM(z.GetBoundingBox().GetX()), TM(z.GetBoundingBox().GetY()), TM(z.GetBoundingBox().GetRight()), TM(z.GetBoundingBox().GetBottom())) for z in b.Zones()]
boxes = [(a - .5, c - .5, d + .5, e + .5) for a, c, d, e in boxes]
for f in movers:
    for p in f.Pads():
        assert not any(t.GetNetCode() == p.GetNetCode() and (t.HitTest(p.GetPosition())) for t in b.GetTracks()), f.GetReference()
movers.sort(key=lambda f: (f.GetReference()[0], int(''.join(ch for ch in f.GetReference()[1:] if ch.isdigit()) or 0)))
x0, y0, x1, y1 = 140.0, 104.0, 240.0, 160.0
y = y0
placed = 0
for f in movers:
    a, c, d, e = cy(f); px, py = TM(f.GetPosition().x), TM(f.GetPosition().y)
    w, h = d - a, e - c; ox, oy = px - a, py - c
    done = False
    yy = y0
    while yy + h < y1 and not done:
        xx = x0
        while xx + w < x1:
            if all(xx + w < bx0 or xx > bx1 or yy + h < by0 or yy > by1 for bx0, by0, bx1, by1 in boxes):
                f.SetPosition(pcbnew.VECTOR2I(MM(xx + ox), MM(yy + oy)))
                boxes.append((xx - .5, yy - .5, xx + w + .5, yy + h + .5)); done = True; placed += 1
                break
            xx += 0.25
        yy += 0.25
    assert done, f.GetReference()
for f in b.GetFootprints():
    if f.GetReference().startswith('TP'):
        r = f.Reference(); r.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0))); r.SetTextThickness(MM(0.15))
b.Save(sys.argv[2])
print('moved', placed)
