"""schmap.py sheet.kicad_sch [REF ...] -- pin end positions of symbols, plus wires/labels near them."""
import sys, math
sys.path.insert(0, __import__('os').path.dirname(__file__))
from sexp import parse, find, get, prop, unq

root = parse(open(sys.argv[1], encoding='utf-8').read())
libs = {unq(s[1]): s for s in find(get(root, 'lib_symbols'), 'symbol')}


def lib_pins(ls):
    pins = []
    def walk(n):
        for c in n:
            if isinstance(c, list):
                if c and c[0] == 'pin':
                    at = get(c, 'at'); num = get(c, 'number'); nm = get(c, 'name')
                    pins.append((unq(num[1]), unq(nm[1]), float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0, float(get(c, 'length')[1])))
                else:
                    walk(c)
    walk(ls)
    return pins


def pin_ends(sym):
    at = get(sym, 'at'); x, y, r = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0
    mir = get(sym, 'mirror')
    ls = libs[unq(get(sym, 'lib_id')[1])]
    out = []
    for num, nm, px, py, pr, ln in lib_pins(ls):
        py = -py                                  # library Y up -> sheet Y down
        if mir and mir[1] == 'x': py = -py
        if mir and mir[1] == 'y': px = -px
        a = math.radians(-r)                      # sheet rotation is CCW visually; Y down
        rx = px * math.cos(a) - py * math.sin(a); ry = px * math.sin(a) + py * math.cos(a)
        out.append((num, nm, round(x + rx, 3), round(y + ry, 3)))
    return out


syms = find(root, 'symbol')
wires = [[(float(p[1]), float(p[2])) for p in find(get(w, 'pts'), 'xy')] for w in find(root, 'wire')]
labels = [(l[0], unq(l[1]), float(get(l, 'at')[1]), float(get(l, 'at')[2])) for l in root if isinstance(l, list) and l and l[0] in ('label', 'global_label', 'hierarchical_label')]
want = set(sys.argv[2:])
for s in syms:
    ref = unq(prop(s, 'Reference')[2])
    if want and ref not in want: continue
    at = get(s, 'at')
    print(ref, unq(get(s, 'lib_id')[1]), 'at', at[1:], 'mirror', get(s, 'mirror'), 'fp', unq(prop(s, 'Footprint')[2]) if prop(s, 'Footprint') else None, 'val', unq(prop(s, 'Value')[2]))
    for num, nm, x, y in pin_ends(s):
        ws = [w for w in wires if any(abs(px - x) < .01 and abs(py - y) < .01 for px, py in w)]
        ls = [l for l in labels if abs(l[2] - x) < .01 and abs(l[3] - y) < .01]
        print('   pin', num, nm, (x, y), 'wires', ws, 'labels', ls)
