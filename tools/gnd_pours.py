"""gnd_pours.py in.kicad_pcb out.kicad_pcb [NET] [inset_mm] -- whole-board ground pour on both copper layers.

Adds one zone of NET per copper layer covering the board outline's bounding box (inset; the fill is
clipped by the real outline and copper-to-edge clearance). Existing zones are left untouched except
that every existing zone's priority goes up by 1 (their order is kept), so the new pours sit at
priority 0 under all user-drawn zones (e.g. a buck converter's islands). Settings (clearance, min width,
thermals) are copied from an existing zone of NET if there is one, else 0.5 / 0.25 mm.
Never removes zones (KiCad 9 crash trap). Refill afterwards in a new process (refill.py). KiCad's Python.
"""
import sys, pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
src, dst = sys.argv[1], sys.argv[2]
NET = sys.argv[3] if len(sys.argv) > 3 else 'GND'
INSET = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3
b = pcbnew.LoadBoard(src)
net = b.FindNet(NET)
bb = b.GetBoardEdgesBoundingBox()
x0, y0, x1, y1 = bb.GetX() + MM(INSET), bb.GetY() + MM(INSET), bb.GetRight() - MM(INSET), bb.GetBottom() - MM(INSET)
old = list(b.Zones())
template = next((z for z in old if not z.GetIsRuleArea() and z.GetNetname() == NET), None)
for z in old:
    z.SetAssignedPriority(z.GetAssignedPriority() + 1)
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer); z.SetNet(net)
    if template is not None:
        z.SetLocalClearance(template.GetLocalClearance())
        z.SetMinThickness(template.GetMinThickness())
        z.SetThermalReliefGap(template.GetThermalReliefGap())
        z.SetThermalReliefSpokeWidth(template.GetThermalReliefSpokeWidth())
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    else:
        z.SetLocalClearance(MM(0.5)); z.SetMinThickness(MM(0.25))
    z.SetZoneName(f'{NET} pour {b.GetLayerName(layer)}')
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(int(x), int(y))
    z.SetAssignedPriority(0)
    b.Add(z)
    print('added', z.GetZoneName())
b.Save(dst)
print('saved', dst)
