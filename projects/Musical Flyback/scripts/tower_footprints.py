"""tower_footprints.py lib.pretty -- KiCad footprints for the Musical Flyback tower connectors, from the
datasheets (PJ-044AH, SJ3-3505X "Recommended PCB Layout, top view") and EasyEDA's KF2EDGVM-7.62-2P pads.
Drawn as seen from the part's own side (F.Cu); the jacks are flipped onto B.Cu on the board.
Origin = jack axis (so the 3D-printed base's holes line up with the plug openings)."""
import sys, os
lib = sys.argv[1]; os.makedirs(lib, exist_ok=True)
M3 = '${KIPRJMOD}/Components/TowerConnectors.3dshapes/'


def rect(x0, y0, x1, y1, layer, w):
    return ''.join(f'  (fp_line (start {a} {b}) (end {c} {d}) (stroke (width {w}) (type solid)) (layer "{layer}"))\n'
                   for a, b, c, d in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)))


def pad(num, x, y, sx, sy, dx, dy, shape='oval'):
    drill = f'(drill oval {dx} {dy})' if dx != dy else f'(drill {dx})'
    return (f'  (pad "{num}" thru_hole {shape} (at {x} {y}) (size {sx} {sy}) {drill} '
            f'(layers "*.Cu" "*.Mask") (remove_unused_layers no))\n')


def fp(name, descr, tags, body, crt, pads, model, off=(0, 0, 0), extra='', ref_y=None):
    x0, y0, x1, y1 = body
    c0, c1, c2, c3 = crt
    s = (f'(footprint "{name}"\n  (version 20241229) (generator "tower_footprints.py")\n  (layer "F.Cu")\n'
         f'  (descr "{descr}")\n  (tags "{tags}")\n  (attr through_hole)\n'
         f'  (property "Reference" "REF**" (at 0 {ref_y if ref_y is not None else y0 - 1.5}) (layer "F.SilkS") '
         f'(effects (font (size 1 1) (thickness 0.15))))\n'
         f'  (property "Value" "{name}" (at 0 {y1 + 1.5}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n')
    s += rect(x0, y0, x1, y1, 'F.Fab', 0.1) + rect(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12, 'F.SilkS', 0.12)
    s += rect(c0, c1, c2, c3, 'F.CrtYd', 0.05) + extra + ''.join(pads)
    s += (f'  (model "{M3}{model}"\n    (offset (xyz {off[0]} {off[1]} {off[2]}))\n    (scale (xyz 1 1 1))\n'
          f'    (rotate (xyz 0 0 0))\n  )\n)\n')
    open(os.path.join(lib, name + '.kicad_mod'), 'w', encoding='utf-8').write(s)
    print('wrote', name)


circle = lambda r, layer, w: (f'  (fp_circle (center 0 0) (end {r} 0) (stroke (width {w}) (type solid)) '
                              f'(fill no) (layer "{layer}"))\n')

# PJ-044AH, vertical 2.0 mm DC jack. Pin 1 centre pin (slot 3.5x1.0), 2 sleeve (3.0x1.0), 3 switch (2.5x1.0)
fp('Jack_DC_SameSky_PJ-044AH_Vertical', 'Same Sky PJ-044AH vertical DC power jack, 2.0 mm pin, 5 A, '
   'https://www.sameskydevices.com/product/resource/pj-044ah.pdf', 'DC power jack vertical PJ-044AH',
   (-4.5, -4.5, 4.5, 6.5), (-5.0, -5.0, 5.5, 7.0),
   [pad('1', 0, -2.7, 4.3, 1.8, 3.5, 1.0), pad('2', 0, 3.5, 3.5, 1.5, 3.0, 1.0),
    pad('3', 3.5, 2.5, 2.9, 1.5, 2.5, 1.0)],
   'PJ-044AH.step', extra=circle(3.25, 'F.Fab', 0.1))

# SJ3-35053A, vertical 3.5 mm stereo jack, M8 bushing. 1 sleeve, 2 tip, 3 ring (4, 5 not fitted on -A)
fp('Jack_3.5mm_SameSky_SJ3-35053A_Vertical', 'Same Sky SJ3-35053A vertical 3.5 mm stereo jack, M8x0.75 '
   'panel bushing, https://www.sameskydevices.com/product/resource/sj3-3505x.pdf', 'audio jack 3.5mm stereo vertical TRS',
   (-5.6, -4.5, 5.0, 4.5), (-6.1, -5.0, 5.5, 5.0),
   [pad('S', 0.6, 3.5, 3.3, 1.4, 2.5, 0.6), pad('T', -4.3, 0, 1.4, 3.3, 0.6, 2.5),
    pad('R', 3.8, 0, 1.6, 3.3, 0.8, 2.5)],
   'SJ3-35053A.step', extra=circle(1.8, 'F.Fab', 0.1))

# KF2EDGV-7.62-2P pluggable terminal header, vertical, open ends (mates the KF2EDGK-7.62-2P plug, wires enter
# from the side, screws on top). LCSC C441364 / plug C440890. Pads named A1/A2 = J1 symbol pins
fp('TerminalBlock_Kefa_KF2EDGV-7.62-2P_Vertical', 'Cixi Kefa KF2EDGV-7.62-2P pluggable terminal block header, '
   'vertical, 7.62 mm, 15 A, LCSC C441364 (plug KF2EDGK-7.62-2P, C440890)', 'terminal block pluggable header 7.62 vertical',
   (-7.62, -3.8, 7.62, 4.9), (-8.12, -4.3, 8.12, 5.4),
   [pad('A1', -3.81, 0, 2.6, 2.6, 1.8, 1.8, 'rect'), pad('A2', 3.81, 0, 2.6, 2.6, 1.8, 1.8, 'circle')],
   'KF2EDGV-7.62-2P.step', off=(0, -0.15, 0))
