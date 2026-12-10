"""hole_gaps.py board.kicad_pcb [REF ...] [--within 1.2]   (KiCad python)
Edge-to-edge gap from every track and via to each mounting-hole pad (round pads: radius = pad size / 2).
Default refs: every footprint from the MountingHole library. Prints items closer than --within mm, nearest first,
so "keep traces off the mounting holes" can be checked and the offenders named."""
import sys, math, pcbnew
args = sys.argv[2:]; within = 1.2
if '--within' in args:
    i = args.index('--within'); within = float(args[i + 1]); del args[i:i + 2]
b = pcbnew.LoadBoard(sys.argv[1]); T = lambda v: v / 1e6
refs = args or [f.GetReference() for f in b.GetFootprints() if str(f.GetFPID().GetLibNickname()) == 'MountingHole']
def dseg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(ax + t * dx - px, ay + t * dy - py)
for r in refs:
    f = b.FindFootprintByReference(r)
    pd = max(f.Pads(), key=lambda p: p.GetSize().x)
    hx, hy, R = T(pd.GetPosition().x), T(pd.GetPosition().y), T(pd.GetSize().x) / 2
    rows = []
    for t in b.GetTracks():
        if t.GetNetCode() == pd.GetNetCode() and pd.GetNetCode() > 0: continue      # same net: no clearance needed
        if t.GetClass() == 'PCB_VIA':
            q = t.GetPosition(); d = math.hypot(T(q.x) - hx, T(q.y) - hy) - R - T(t.GetWidth(pcbnew.F_Cu)) / 2
            desc = 'via (%.3f, %.3f)' % (T(q.x), T(q.y))
        else:
            a, c = t.GetStart(), t.GetEnd()
            d = dseg(hx, hy, T(a.x), T(a.y), T(c.x), T(c.y)) - R - T(t.GetWidth()) / 2
            desc = '%s (%.3f, %.3f)-(%.3f, %.3f)' % (t.GetLayerName(), T(a.x), T(a.y), T(c.x), T(c.y))
        if d < within: rows.append((d, t.GetNetname(), desc))
    print('%s at (%.3f, %.3f) pad dia %.2f net %s: %d items within %.2f mm' % (r, hx, hy, 2 * R, pd.GetNetname() or '-', len(rows), within))
    for d, n, desc in sorted(rows): print('   gap %.3f  %-40s %s' % (d, n[-40:], desc))
