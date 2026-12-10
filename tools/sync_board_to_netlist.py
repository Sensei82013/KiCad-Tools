"""sync_board_to_netlist.py in.kicad_pcb netlist.net out.kicad_pcb project_dir
A scripted "Update PCB from Schematic" for a board copy (KiCad's Python, one process). Export the
netlist first: kicad-cli sch export netlist --format kicadsexpr -o netlist.net root.kicad_sch
  - every pad net set from the netlist (new nets are created)
  - footprints whose netlist footprint differs from the board's are swapped for the library one
    (same ref/value/position/rotation/side/link path/extra fields); old ones removed at the end
  - footprints in the netlist but missing on the board are added, linked to their symbol, and parked
    in free space inside the outline (edit the start point / step in the placer below)
Libraries: KiCad's stock footprints, plus the project's own fp-lib-table (${KIPRJMOD} = project_dir).
Then refill zones in a new process and run DRC with --schematic-parity (expect 0).
Env SYNC_IGNORE_ZONES=1: do not treat zone bounding boxes as occupied when parking (boards full of pours).
First used on Musical Flyback RevB, 2026-12-01 (0201 -> 0603 swaps, TP1-TP18 added).
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
from sexp import parse, find, get, unq

pcb_in, net_in, pcb_out, proj_dir = sys.argv[1:5]
MM, TM = pcbnew.FromMM, pcbnew.ToMM
STOCK = r'C:\Program Files\KiCad\9.0\share\kicad\footprints'
LOCAL = {}
_t = os.path.join(proj_dir, 'fp-lib-table')
if os.path.exists(_t):
    for nm, uri in re.findall(r'\(name "([^"]+)"\)\(type "KiCad"\)\(uri "([^"]+)"\)', open(_t, encoding='utf-8').read()):
        LOCAL[nm] = uri.replace('${KIPRJMOD}', proj_dir)

nl = parse(open(net_in, encoding='utf-8').read())
comps = {}
for c in find(get(nl, 'components'), 'comp'):
    ref = unq(get(c, 'ref')[1])
    fp = get(c, 'footprint')
    sp = get(c, 'sheetpath')
    ts = [x for x in c if isinstance(x, list) and x[0] == 'tstamps']
    comps[ref] = dict(fp=unq(fp[1]) if fp else '', value=unq(get(c, 'value')[1]),
                      path=unq(get(sp, 'tstamps')[1]) + unq(ts[0][1]))
padnet = {}
for n in find(get(nl, 'nets'), 'net'):
    name = unq(get(n, 'name')[1])
    for nd in find(n, 'node'):
        padnet[(unq(get(nd, 'ref')[1]), unq(get(nd, 'pin')[1]))] = name

b = pcbnew.LoadBoard(pcb_in)


def net(name):
    if not name:
        return None
    ni = b.FindNet(name)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, name); b.Add(ni)
    return ni


def load_fp(fpid):
    lib, name = fpid.split(':', 1)
    d = LOCAL.get(lib) or os.path.join(STOCK, lib + '.pretty')
    f = pcbnew.FootprintLoad(d, name)
    assert f is not None, fpid
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    return f


def set_nets(f):
    ref = f.GetReference()
    for p in f.Pads():
        k = (ref, p.GetNumber())
        if not p.GetNumber():
            continue
        n = padnet.get(k)
        if n is None:
            # no-connect pins are absent from the netlist's nets only if unconnected entirely
            p.SetNetCode(0)
        else:
            p.SetNet(net(n))


# preload every library footprint we need before touching the board
onboard = {f.GetReference(): f for f in b.GetFootprints()}
swaps, adds = [], []
for ref, c in comps.items():
    if ref.startswith('#'):
        continue
    if ref not in onboard:
        adds.append((ref, load_fp(c['fp'])))
    else:
        f = onboard[ref]
        cur = f'{f.GetFPID().GetLibNickname()}:{f.GetFPID().GetLibItemName()}'
        if cur != c['fp'] and c['fp'].split(':')[1] != str(f.GetFPID().GetLibItemName()):
            swaps.append((ref, f, load_fp(c['fp'])))
print('swap', len(swaps), [r for r, _, _ in swaps])
print('add', len(adds), [r for r, _ in adds])

# nets on all existing footprints
for f in b.GetFootprints():
    if f.GetReference() in comps:
        set_nets(f)

old = []
for ref, f, nf in swaps:
    nf.SetReference(ref); nf.SetValue(f.GetValue())
    b.Add(nf)
    if f.IsFlipped():
        nf.SetLayerAndFlip(pcbnew.B_Cu)
    nf.SetPosition(f.GetPosition()); nf.SetOrientation(f.GetOrientation())
    nf.SetPath(f.GetPath())
    # carry the BOM / position-file / DNP flags over, or parity reports "attributes don't match symbol"
    nf.SetExcludedFromBOM(f.IsExcludedFromBOM()); nf.SetExcludedFromPosFiles(f.IsExcludedFromPosFiles())
    nf.SetDNP(f.IsDNP())
    for fld in f.GetFields():
        nm = fld.GetName()
        if nm in ('Reference', 'Value', 'Footprint'):
            continue
        if not nf.HasField(nm):
            nf.SetField(nm, fld.GetText())
    set_nets(nf)
    old.append(f)

# free-space placer for the added footprints: inside the outline, clear of every footprint
bb = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = TM(bb.GetX()) + 4, TM(bb.GetY()) + 4, TM(bb.GetRight()) - 4, TM(bb.GetBottom()) - 4
boxes = []
for f in b.GetFootprints():
    r = f.GetBoundingBox(False)
    boxes.append((TM(r.GetX()) - 1, TM(r.GetY()) - 1, TM(r.GetRight()) + 1, TM(r.GetBottom()) + 1))
for z in ([] if os.environ.get('SYNC_IGNORE_ZONES') else b.Zones()):
    r = z.GetBoundingBox()
    boxes.append((TM(r.GetX()) - 1, TM(r.GetY()) - 1, TM(r.GetRight()) + 1, TM(r.GetBottom()) + 1))


def free(x0, y0, x1, y1):
    return all(x1 < a or x0 > c or y1 < bb_ or y0 > d for a, bb_, c, d in boxes)


START_X, START_Y = X0, Y0      # parking search starts at the outline's top-left corner
for ref, nf in sorted(adds, key=lambda a: (re.sub(r'\d', '', a[0]), int(re.sub(r'\D', '', a[0]) or 0))):
    c = comps[ref]
    nf.SetReference(ref); nf.SetValue(c['value'])
    b.Add(nf)
    # each footprint's own extent around its origin (bbox of the unplaced library footprint)
    r = nf.GetBoundingBox(False)
    ox0, oy0 = TM(r.GetX() - nf.GetPosition().x), TM(r.GetY() - nf.GetPosition().y)
    w, h = TM(r.GetWidth()), TM(r.GetHeight())
    spot = None
    y = START_Y
    while y + h < Y1 and spot is None:
        x = START_X
        while x + w < X1:
            if free(x, y, x + w, y + h):
                spot = (x - ox0, y - oy0); boxes.append((x - .5, y - .5, x + w + .5, y + h + .5)); break
            x += 0.5
        y += 0.5
    assert spot, f'no free space for {ref}'
    x, y = spot
    nf.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    nf.SetPath(pcbnew.KIID_PATH(c['path']))
    set_nets(nf)
    print('placed', ref, x, y, [p.GetNetname() for p in nf.Pads()])

for f in old:
    b.Remove(f)
b.Save(pcb_out)
print('saved', pcb_out)
