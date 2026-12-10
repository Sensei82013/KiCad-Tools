"""tower_place.py in.kicad_pcb out.kicad_pcb -- Musical Flyback RevB Round, tower layout (2026-12-03):
J6 (24 V DC jack) and J2 (3.5 mm jack) on the bottom side with their openings facing down, J1 (pluggable
transformer header) on top facing up, all moved in from the rim; C24 to the east edge where J1 was; Q1/Q2,
R5/R6, C25, TP3, TP4 nudged to make room. Closes the rim where J2's old notch was. Run after
sync_board_to_netlist.py (which swaps the footprints). Coordinates relative to the board centre (150, 100)."""
import sys, pcbnew
MM = pcbnew.FromMM; CX, CY = 150.0, 100.0
b = pcbnew.LoadBoard(sys.argv[1])

PLACE = {   # ref: (x, y, rotation, bottom side)
    'J1': (34.0, 0.0, 0, False),         # header: A1 (HB_VS) west at 30.19, A2 (PRI_RET) east at 37.81
    'J6': (-34.0, -20.0, 0, True),       # jack axis; under the +24V plane, between U2 and C1E
    'J2': (0.0, 46.5, 0, True),          # jack axis; under VR2 / C21E, clear of TP13
    'C24': (53.0, -7.5, -90, False),     # pin 1 (PRI_RET) at y -7.5, pin 2 (GND) at y +7.5
    'Q1': (43.5, -12.2, 0, False), 'Q2': (43.5, 12.2, 0, False),
    'R5': (24.0, -19.8, 0, False), 'R6': (49.4, 19.8, 180, False),
    'C25': (43.5, -16.6, 0, False),      # GND pad east; its via lands between the 24Vbus and HB_VS planes
    'TP4': (56.0, 12.6, 90, False),      # GND test point beside C24's GND pin
}
VALUES = {'J1': ('KF2EDGV-7.62-2P', {'MPN': 'Cixi Kefa KF2EDGV-7.62-2P', 'LCSC': 'C441364'}),
          'J2': ('SJ3-35053A', {'MPN': 'Same Sky SJ3-35053A'}),
          'J6': ('PJ-044AH', {'MPN': 'Same Sky PJ-044AH', 'LCSC': 'C22457866'})}
for ref, (val, fields) in VALUES.items():       # the footprint swap keeps the old value: match the schematic
    f = b.FindFootprintByReference(ref); f.SetValue(val)
    for k, v in fields.items():
        f.SetField(k, v)
for ref, (x, y, rot, bottom) in PLACE.items():
    f = b.FindFootprintByReference(ref)
    if bottom != f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(CX + x), MM(CY + y)))
    print(ref, x, y, rot, 'B' if f.IsFlipped() else 'F', [(p.GetNumber(), p.GetNetname(),
          round(pcbnew.ToMM(p.GetPosition().x) - CX, 2), round(pcbnew.ToMM(p.GetPosition().y) - CY, 2)) for p in f.Pads()])

# rim: J2's notch belonged to the old footprint; close the circle between the two arc ends at (+-6.5, 59.65)
a = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC); a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(MM(0.1))
a.SetArcGeometry(pcbnew.VECTOR2I(MM(CX + 6.5), MM(CY + 59.6469)), pcbnew.VECTOR2I(MM(CX), MM(CY + 60.0)),
                 pcbnew.VECTOR2I(MM(CX - 6.5), MM(CY + 59.6469)))
b.Add(a)
b.Save(sys.argv[2]); print('saved')
