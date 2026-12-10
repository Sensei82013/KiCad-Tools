"""models_round.py in.kicad_pcb out.kicad_pcb  -- attach 3D models to every Musical Flyback RevB Round part.
Vendor STEPs (SnapEDA/UL) are Y-up with a centred origin, like their footprints: rotate X by -90 in KiCad
(KiCad turns the opposite way to the right-hand rule), then Z by 180 where pin 1 came out at the wrong end.
Stock models with a pin-1 origin (TO-247, DIP-8) get an offset to the centred vendor footprint origin
(KiCad's model offset Y points up, so offset y = -pad1_y). STEPs live in ${KIPRJMOD}/Components/<dir>/."""
import sys, pcbnew
V3 = pcbnew.VECTOR3D
K = '${KICAD9_3DMODEL_DIR}/'
P = '${KIPRJMOD}/Components/'
# ref prefix or ref -> (file, offset, rotation)
YUP = (-90, 0, 0)
MODELS = {
    'Q1': (K + 'Package_TO_SOT_THT.3dshapes/TO-247-3_Vertical.step', (-5.45, 0.25, 0), (0, 0, 0)),
    'Q2': (K + 'Package_TO_SOT_THT.3dshapes/TO-247-3_Vertical.step', (-5.45, 0.25, 0), (0, 0, 0)),
    'U1': (K + 'Package_DIP.3dshapes/DIP-8_W7.62mm.step', (-3.81, 3.81, 0), (0, 0, 0)),
    'U3': (P + 'LM393P/LM393P.step', (0, 0, 0), YUP),
    'U4': (P + 'TL072CP/TL072CP.step', (0, 0, 0), YUP),
    'U5': (P + 'SG3525ANG (1)/SG3525ANG.step', (0, 0, 0), YUP),
    'Q3': (P + 'IRF9540NSTRLPBF/IRF9540NSTRLPBF.step', (0, 0, 0), YUP),
    'TP': (P + 'RCWCTE (3)/RCWCTE.step', (0, 0, 0), YUP),
}
import os
if os.environ.get('ROT'):   # experiments: ROT="U3:-90,0,180;Q3:..."
    for item in os.environ['ROT'].split(';'):
        r, v = item.split(':'); f, o, _ = MODELS[r]; MODELS[r] = (f, o, tuple(float(x) for x in v.split(',')))
b = pcbnew.LoadBoard(sys.argv[1])
for f in b.GetFootprints():
    ref = f.GetReference()
    key = ref if ref in MODELS else ('TP' if ref.startswith('TP') else None)
    if key is None:
        continue
    fn, off, rot = MODELS[key]
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = fn
    m.m_Offset = V3(*off); m.m_Rotation = V3(*rot); m.m_Scale = V3(1, 1, 1)
    f.Models().clear(); f.Models().push_back(m)
    print(ref, fn)
b.Save(sys.argv[2])
