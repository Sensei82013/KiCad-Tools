"""ses_cleanup.py before.kicad_pcb after.kicad_pcb out.kicad_pcb ROUTED_NET,... -- keep only what a staged Freerouting
pass was asked to route. KiCad's Python. Refill afterwards in a new process.

Why: with a net's planes dropped or turned into keep-outs (dsn_prepare.py), Freerouting still sees that net's
existing vias and tracks (e.g. GND stitching vias) as unconnected pieces and joins them with new tracks, even
though the net's pins were hidden. And ImportSpecctraSES rebuilds ALL routing, so earlier tracks can come back
re-split or necked: matching by geometry is not safe. So this starts from `before` (the board as it was before
the pass, untouched) and copies in every track and via of the ROUTED_NET nets from `after` (the imported board).
"""
import sys, pcbnew

before, after, out, routed = sys.argv[1], sys.argv[2], sys.argv[3], set(sys.argv[4].split(','))
b = pcbnew.LoadBoard(before)
a = pcbnew.LoadBoard(after)
have = [t for t in b.GetTracks() if t.GetNetname() in routed]
assert not have, f'{len(have)} tracks of routed nets already in the base board'
n = 0
for t in a.GetTracks():
    if t.GetNetname() not in routed:
        continue
    net = b.FindNet(t.GetNetname())
    if t.GetClass() == 'PCB_VIA':
        v = pcbnew.PCB_VIA(b); v.SetViaType(t.GetViaType()); v.SetPosition(t.GetPosition())
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(t.GetDrillValue()); v.SetWidth(pcbnew.F_Cu, t.GetWidth(pcbnew.F_Cu))
        v.SetNet(net); b.Add(v)
    else:
        c = pcbnew.PCB_TRACK(b); c.SetStart(t.GetStart()); c.SetEnd(t.GetEnd()); c.SetWidth(t.GetWidth())
        c.SetLayer(t.GetLayer()); c.SetNet(net); b.Add(c)
    n += 1
b.Save(out)
print('copied', n, 'tracks/vias of', len(routed), 'routed nets onto the base board')
