"""trim_dangling.py in.kicad_pcb out.kicad_pcb NET[,NET...] [REF:x,y ...] [drop:NET:x0,y0,x1,y1 ...] -- remove short stubs (< 2 mm) that lead
nowhere on the given nets (one pass per run: rerun until it removes nothing), and optionally move footprint reference texts. KiCad's Python.

A track end counts as connected if it touches another track's end or body, a via, or a pad of the same
net. Used after astar_route.py, which can leave copied stubs unused when it joins a net elsewhere.
"""
import sys
import pcbnew

B = pcbnew.LoadBoard(sys.argv[1])
NETS = set(sys.argv[3].split(","))
MM, TM = pcbnew.FromMM, pcbnew.ToMM


def connected(pt, t):
    n, L, me = t.GetNetname(), t.GetLayer(), t.m_Uuid.AsString()
    for o in B.GetTracks():
        if o.GetNetname() != n or o.m_Uuid.AsString() == me:      # SWIG proxies: compare ids, not `is`
            continue
        if o.GetClass() == "PCB_VIA":
            if (o.GetPosition() - pt).EuclideanNorm() <= o.GetWidth(pcbnew.F_Cu) // 2:
                return True
        elif o.GetLayer() == L and o.HitTest(pt, 0):
            return True
    for p in PADS.get(n, []):
        if p.IsOnLayer(L):
            sp = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(sp, L, 0, MM(0.005), pcbnew.ERROR_INSIDE)
            if sp.Contains(pt):
                return True
    return False


PADS = {}
for f in B.GetFootprints():
    for p in f.Pads():
        PADS.setdefault(p.GetNetname(), []).append(p)

# move reference texts first: after B.Remove() KiCad's Python loses footprint proxies
drops = []
for arg in sys.argv[4:]:
    if arg.startswith("drop:"):
        _, n, box = arg.split(":")
        drops.append((n, [float(v) for v in box.split(",")]))
        continue
    ref, xy = arg.split(":")
    x, y = [float(v) for v in xy.split(",")]
    B.FindFootprintByReference(ref).Reference().SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
# one removal pass per process (after B.Remove() KiCad's Python can no longer list tracks);
# run again until it reports 0
dead = []
for t in B.GetTracks():
    if t.GetClass() != "PCB_TRACK":
        continue
    n = t.GetNetname()
    hit = any(n == dn and all(x0 <= TM(q.x) <= x1 and y0 <= TM(q.y) <= y1 for q in (t.GetStart(), t.GetEnd()))
              for dn, (x0, y0, x1, y1) in drops)
    if hit or (n in NETS and TM(t.GetLength()) < 2.0 and not (connected(t.GetStart(), t) and connected(t.GetEnd(), t))):
        dead.append(t)
for t in dead:
    print("  remove", t.GetNetname(), "F" if t.GetLayer() == pcbnew.F_Cu else "B",
          [round(TM(v), 3) for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)])
    B.Remove(t)
removed = len(dead)
B.Save(sys.argv[2])
print("removed", removed, "dangling track pieces")
