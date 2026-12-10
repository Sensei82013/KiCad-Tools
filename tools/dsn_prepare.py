"""dsn_prepare.py board.kicad_pcb in.dsn out.dsn [options] -- get a KiCad Specctra DSN ready for a staged Freerouting
pass. KiCad's Python (reads the board for its cut-outs).

  --route NET,NET,...       only these nets keep their (pins ...) (everything else is left alone by the router)
  --plane-keepout NET,...   turn these nets' (plane ...) areas into keep-outs on that layer: Freerouting does NOT
                            treat another net's plane as an obstacle and will run tracks straight through it
  --drop-planes NET,...     delete these nets' planes (full-board GND pours: they re-fill around the tracks)
  --edge-margin MM          keep-outs on all layers over every internal cut-out (slots) grown by MM (default 0.7)
  --min-clearance MM        raise every clearance rule to at least MM (default 0.3): hidden nets' pads otherwise
                            only get the default clearance, not their own class's
Also writes out.rules next to out.dsn (use with  -dr out.rules): B.Cu traces cost --bcu-cost (default 4) x F.Cu,
so signals stay on top and the bottom ground plane stays whole.
"""
import sys, re, pcbnew

args = sys.argv[1:]
board, src, dst = args[0], args[1], args[2]


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


route = set(filter(None, opt('--route', '').split(',')))
pk = set(filter(None, opt('--plane-keepout', '').split(',')))
drop = set(filter(None, opt('--drop-planes', '').split(',')))
margin = float(opt('--edge-margin', 0.7))
minclr = float(opt('--min-clearance', 0.3))
bcost = float(opt('--bcu-cost', 4))
t = open(src, encoding='utf-8').read()


def block_end(s, i):
    d, q = 0, False
    while True:
        c = s[i]
        if q:
            if c == '"': q = False
        elif c == '"': q = True
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return i + 1
        i += 1


def net_name(blk, skip):
    rest = blk[skip:].lstrip()
    return rest[1:rest.index('"', 1)] if rest.startswith('"') else re.split(r'[\s()]', rest, 1)[0]


# ---- planes -> keep-outs / dropped
out, i, n_pk, n_drop = [], 0, 0, 0
while True:
    j = t.find('(plane ', i)
    if j < 0: out.append(t[i:]); break
    e = block_end(t, j); blk = t[j:e]; name = net_name(blk, 7)
    if name in drop:
        out.append(t[i:t.rfind(chr(10), 0, j)]); n_drop += 1
    elif name in pk:
        poly = blk[blk.index('(polygon'):blk.rindex(')')]
        out.append(t[i:j]); out.append(f'(keepout "" {poly})'); n_pk += 1
    else:
        out.append(t[i:e])
    i = e
t = ''.join(out)

# ---- hide nets not being routed
if route:
    ns = t.index('(network'); ne = block_end(t, ns); sec = t[ns:ne]
    out, i, kept = [], 0, []
    while True:
        j = sec.find('(net ', i)
        if j < 0: out.append(sec[i:]); break
        e = block_end(sec, j); blk = sec[j:e]; name = net_name(blk, 5)
        if name in route:
            kept.append(name)
        elif '(pins' in blk:
            p = blk.index('(pins'); blk = blk[:p] + blk[block_end(blk, p):]
        out.append(sec[i:j]); out.append(blk); i = e
    t = t[:ns] + ''.join(out) + t[ne:]
    missing = route - set(kept)
    if missing: print('WARNING: nets not in DSN:', sorted(missing))

# ---- clearance floor
t = re.sub(r'\(clearance (\d+(?:\.\d+)?)\)', lambda m: f'(clearance {max(float(m.group(1)), minclr * 1000):g})', t)

# ---- keep-outs over the board's internal cut-outs (DSN units: um, y flipped)
b = pcbnew.LoadBoard(board)
outl = pcbnew.SHAPE_POLY_SET()
b.GetBoardPolygonOutlines(outl)
holes = pcbnew.SHAPE_POLY_SET()
for k in range(outl.OutlineCount()):
    for h in range(outl.HoleCount(k)):
        holes.AddOutline(outl.Hole(k, h))
holes.Inflate(pcbnew.FromMM(margin), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(0.05))
ko = []
for k in range(holes.OutlineCount()):
    o = holes.Outline(k)
    pts = ' '.join(f'{pcbnew.ToMM(o.CPoint(j).x) * 1000:.0f} {-pcbnew.ToMM(o.CPoint(j).y) * 1000:.0f}' for j in range(o.PointCount()))
    ko.append(f'    (keepout "" (polygon signal 0 {pts}))')
si = t.index('(structure'); se = block_end(t, si)
t = t[:se - 1] + '\n'.join(ko) + '\n  ' + t[se - 1:]
open(dst, 'w', encoding='utf-8').write(t)

rules = dst.rsplit('.', 1)[0] + '.rules'
open(rules, 'w', encoding='utf-8').write(f'''(rules PCB board
  (snap_angle fortyfive_degree)
  (autoroute_settings
    (fanout off) (autoroute on) (postroute on) (vias on)
    (via_costs 60) (plane_via_costs 5) (start_ripup_costs 100) (start_pass_no 1)
    (layer_rule F.Cu (active on) (preferred_direction horizontal)
      (preferred_direction_trace_costs 1.0) (against_preferred_direction_trace_costs 1.3))
    (layer_rule B.Cu (active on) (preferred_direction vertical)
      (preferred_direction_trace_costs {bcost:g}) (against_preferred_direction_trace_costs {bcost * 1.3:g}))
  )
)
''')
print(f'planes -> keep-outs {n_pk}, planes dropped {n_drop}, cut-out keep-outs {len(ko)}, '
      f'routable nets {len(route) if route else "all"}; rules -> {rules}')
