"""power_planes_round.py in.kicad_pcb user_revb_original.kicad_pcb out.kicad_pcb -- Musical Flyback "RevB Round":
power planes (copper zones) before any signal routing. KiCad's Python, one process, adds zones only.

  B.Cu  solid GND plane over the whole board (the return plane; only the rim cuts clip it)
  F.Cu  - the user's own buck-converter zones from the original RevB (+24V input, GND, +15V output, switch
          node), moved with the buck block (same DX/DY as place_round.py), same priorities
        - +24V: buck input -> up the north-west (inside the crescent) -> C1E+ / C1 / Q3 source, then over
          the top of Q3 and down to C3E+ / C3 (the drain tab sits between Q3's source and C3E)
        - 24Vbus: out of Q3's drain tab downwards, east under C3E, south-east to C9 / C25 / Q1 drain
        - /HB_VS (bridge switch node): a C around J1.A2: Q1 source + R5, J1.A1, Q2 drain + R6 + TP6
        - /PRI_RET: J1.A2 -> east -> C24.1 (C24 at the east edge; tower layout 2026-12-03)
        - +24V also feeds J6.1 (bottom-side DC jack, tower layout) through a 45 deg stub
        - GND everywhere else (priority 0)
Power zones connect pads solidly (no thermal spokes); GND pours use thermals. Coordinates are relative to
the board centre (150, 100) in mm.
"""
import sys, pcbnew

MM = pcbnew.FromMM
CX, CY, R = 150.0, 100.0, 60.0
src, revb, dst = sys.argv[1], sys.argv[2], sys.argv[3]
b = pcbnew.LoadBoard(src)
DX, DY = (CX - R + 1.6) - 30.4, CY - 47.98            # buck block move, as in place_round.py
CLEAR, MINW = 0.5, 0.25
CHAMFER = 1.5            # mm, 45 deg corner chamfer on power planes (user's buck zones too)


def zone(net, layer, pts, prio, solid=True, name=''):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer); z.SetNet(b.FindNet(net))
    z.SetLocalClearance(MM(CLEAR)); z.SetMinThickness(MM(MINW))
    z.SetThermalReliefGap(MM(0.5)); z.SetThermalReliefSpokeWidth(MM(0.5))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(prio); z.SetZoneName(name or net)
    if net != 'GND':                                   # 45 deg chamfers on every power plane corner
        z.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.SMOOTHING_CHAMFER); z.SetCornerRadius(MM(CHAMFER))
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(MM(CX + x), MM(CY + y))
    b.Add(z)
    return z


# ---- 0. TP3 (24Vbus) inside the 24Vbus plane: its ring spot needed a trace across the HB_VS plane, which
#         split that plane in two
tp3 = b.FindFootprintByReference('TP3')
tp3.SetOrientationDegrees(0); tp3.SetPosition(pcbnew.VECTOR2I(MM(CX + 33.8), MM(CY - 16.6)))   # tower layout: clear of Q1 and C9

def merged_zone(net, pieces, kind, prio=10):
    """One zone from overlapping convex pieces (a single complex outline that crosses itself won't fill)."""
    merged = pcbnew.SHAPE_POLY_SET()
    for pts in pieces:
        piece = pcbnew.SHAPE_POLY_SET(); piece.NewOutline()
        for x, y in pts:
            piece.Append(MM(CX + x), MM(CY + y))
        merged.BooleanAdd(piece)
    merged.Simplify()
    assert merged.OutlineCount() == 1, (net, merged.OutlineCount())
    ol = merged.Outline(0)
    return zone(net, pcbnew.F_Cu, [(pcbnew.ToMM(ol.CPoint(j).x) - CX, pcbnew.ToMM(ol.CPoint(j).y) - CY)
                                   for j in range(ol.PointCount())], prio, name=f'{net} {kind}')


# ---- 1. the user's buck zones, moved with the block (F.Cu only; B.Cu gets the full plane below)
ub = pcbnew.LoadBoard(revb)
for uz in ub.Zones():
    if uz.GetIsRuleArea() or not uz.IsOnLayer(pcbnew.F_Cu):
        continue
    z = pcbnew.ZONE(b)
    z.SetLayer(pcbnew.F_Cu); z.SetNet(b.FindNet(uz.GetNetname()))
    for setter, getter in (('SetLocalClearance', 'GetLocalClearance'), ('SetMinThickness', 'GetMinThickness'),
                           ('SetThermalReliefGap', 'GetThermalReliefGap'),
                           ('SetThermalReliefSpokeWidth', 'GetThermalReliefSpokeWidth'),
                           ('SetPadConnection', 'GetPadConnection')):
        getattr(z, setter)(getattr(uz, getter)())
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(uz.GetAssignedPriority() + 20)            # above every new zone
    if uz.GetNetname() != 'GND':
        z.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.SMOOTHING_CHAMFER); z.SetCornerRadius(MM(CHAMFER))
    z.SetZoneName(f'buck {uz.GetNetname()} (user)')
    src_o = uz.Outline(); o = z.Outline()
    for i in range(src_o.OutlineCount()):
        ol = src_o.Outline(i); o.NewOutline()
        for j in range(ol.PointCount()):
            p = ol.CPoint(j); o.Append(p.x + MM(DX), p.y + MM(DY), o.OutlineCount() - 1)
    b.Add(z)
    print('buck zone', uz.GetNetname(), 'prio', uz.GetAssignedPriority() + 20)

# ---- 2. F.Cu power planes (priority 10: above the GND pour, below the user's buck zones)
F = pcbnew.F_Cu
# +24V is built from simple overlapping pieces (one self-intersecting outline fails to fill)
PLUS24 = [
    [(-50.5, -6.0), (-41.2, -6.0), (-41.2, -0.6), (-50.5, -0.6)],          # buck input, overlaps the user's zone
    [(-48.0, -18.0), (-41.2, -18.0), (-41.2, -4.2), (-48.0, -4.2)],        # up the west side of U2
    [(-52.8, -14.0), (-44.4, -14.0), (-21.4, -37.0), (-29.8, -37.0)],      # NW diagonal at exactly 45 deg (5.9 mm wide)
    [(-23.0, -41.0), (-4.6, -41.0), (-4.6, -34.0), (-23.0, -34.0)],        # C1E+ / C1 / Q3 source
    [(-12.0, -50.0), (-9.2, -50.0), (-9.2, -40.0), (-12.0, -40.0)],        # up past Q3's gate pad
    [(-12.0, -50.0), (13.8, -50.0), (13.8, -47.2), (-12.0, -47.2)],        # over the top of Q3
    [(9.4, -55.0), (13.8, -55.0), (13.8, -47.0), (9.4, -47.0)],            # TP17
    [(9.2, -50.0), (13.8, -50.0), (13.8, -35.4), (9.2, -35.4)],            # down between Q3's tab and C3E
    [(9.2, -39.8), (20.6, -39.8), (20.6, -36.2), (9.2, -36.2)],            # C3E+ / C3
    # tower layout: J6 (bottom-side DC jack) pin 1 at (-34, -17.3): a 45 deg stub, 5 mm wide, into the NW diagonal
    [(-31.17, -18.01), (-34.71, -14.47), (-41.77, -21.53), (-38.23, -25.07)],
]
merged_zone('+24V', PLUS24, 'plane')
BUS = [                                                # 24Vbus, kept >= 4 mm inside the NE crescent
    [(0.0, -45.4), (7.7, -45.4), (7.7, -28.6), (0.0, -28.6)],          # down out of Q3's drain tab
    [(0.0, -33.2), (25.5, -33.2), (25.5, -28.6), (0.0, -28.6)],        # east under C3E
    [(21.0, -33.2), (27.0, -33.2), (40.2, -20.0), (34.2, -20.0)],      # diagonal at exactly 45 deg (4.2 mm wide)
    [(27.6, -21.0), (36.0, -21.0), (36.0, -13.0), (27.6, -13.0)],      # C9 / TP3
    [(35.0, -19.0), (45.0, -19.0), (45.0, -14.6), (35.0, -14.6)],        # to Q1 (tower layout: Q1 at y -12.2)
    [(41.4, -15.0), (45.0, -15.0), (45.0, -11.6), (41.4, -11.6)],        # Q1 drain / C25 (clear of Q1's gate)
]
merged_zone('24Vbus', BUS, 'plane')
# tower layout (2026-12-03): J1 is the pluggable header at (34, 0), A1 = HB_VS at x 30.19, A2 = PRI_RET at 37.81;
# C24 stands at the east edge (PRI_RET pin north at y -7.5, GND pin south at y +7.5).
# HB_VS is a C around A2: west column through A1, bars north / south, up to Q1.S + R5, down to Q2.D + R6 + TP6.
HBVS = [
    [(46.9, -21.0), (51.0, -21.0), (51.0, -5.8), (46.9, -5.8)],          # Q1 source, R5
    [(28.6, -9.3), (51.0, -9.3), (51.0, -5.8), (28.6, -5.8)],            # north bar
    [(28.6, -9.3), (32.0, -9.3), (32.0, 9.3), (28.6, 9.3)],              # west column through J1.A1
    [(28.6, 5.8), (45.4, 5.8), (45.4, 9.3), (28.6, 9.3)],                # south bar
    [(41.6, 5.8), (45.4, 5.8), (45.4, 17.0), (41.6, 17.0)],              # Q2 drain
    [(41.6, 14.5), (54.2, 14.5), (54.2, 21.0), (41.6, 21.0)],            # R6, TP6 (north of Q2's GND source pin)
]
merged_zone('/HB_VS', HBVS, 'plane')
merged_zone('/PRI_RET', [[(35.5, -3.0), (55.5, -3.0), (55.5, 3.0), (35.5, 3.0)],      # J1.A2 east ...
                         [(51.6, -9.5), (55.5, -9.5), (55.5, 3.0), (51.6, 3.0)]],     # ... up to C24.1
            'plane')

# ---- bypass caps whose GND pad sits inside a power plane: short track to a GND via beyond the pad
gnd = b.FindNet('GND')
for ref in ('C25', 'C1', 'C3'):
    pads = {p.GetNumber(): p for p in b.FindFootprintByReference(ref).Pads()}
    g = [p for p in pads.values() if p.GetNetname() == 'GND'][0]
    o = [p for p in pads.values() if p.GetNetname() != 'GND'][0]
    gx, gy = pcbnew.ToMM(g.GetPosition().x), pcbnew.ToMM(g.GetPosition().y)
    ox, oy = pcbnew.ToMM(o.GetPosition().x), pcbnew.ToMM(o.GetPosition().y)
    L = ((gx - ox) ** 2 + (gy - oy) ** 2) ** 0.5
    vx, vy = gx + (gx - ox) / L * 1.6, gy + (gy - oy) / L * 1.6          # 1.6 mm beyond the GND pad
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy)))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(0.4)); v.SetWidth(pcbnew.F_Cu, MM(0.8)); v.SetNet(gnd); b.Add(v)
    t = pcbnew.PCB_TRACK(b); t.SetStart(g.GetPosition()); t.SetEnd(pcbnew.VECTOR2I(MM(vx), MM(vy)))
    t.SetWidth(MM(0.6)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd); b.Add(t)
    print('GND via for', ref, round(vx - CX, 2), round(vy - CY, 2))

# ---- small F.Cu GND areas the stitching grid misses: own vias
for vx, vy in ((55.0, -12.0), (49.5, 4.5)):   # tower layout: GND areas beside C24
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pcbnew.VECTOR2I(MM(CX + vx), MM(CY + vy)))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(0.4)); v.SetWidth(pcbnew.F_Cu, MM(0.8)); v.SetNet(gnd); b.Add(v)

# ---- high-current GND pads join the GND planes solidly, not through thermal spokes
for ref, num in (('Q2', '3'), ('C1Electrolytic1', '2'), ('C3Electrolytic1', '2'), ('C24', '2'), ('J6', '2')):
    for p in b.FindFootprintByReference(ref).Pads():
        if p.GetNumber() == num:
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

# ---- 3. GND pours, whole board, both layers, priority 0
bb = b.GetBoardEdgesBoundingBox()
pts = [(x, y) for x, y in ((-R, -R), (R, -R), (R, R), (-R, R))]
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    zone('GND', layer, pts, 0, solid=False, name=f'GND pour {b.GetLayerName(layer)}')
b.Save(dst)
print('saved', dst)
