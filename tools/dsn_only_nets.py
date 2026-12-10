"""dsn_only_nets.py in.dsn out.dsn NET[,NET...] [--drop-planes NET[,NET...]] -- keep only the listed nets
routable in a Specctra DSN; optionally drop the (plane ...) areas of some nets.

Every other net in the (network ...) section loses its (pins ...) list, so Freerouting leaves it alone; its pads
stay in the placement as obstacles. Use it for staged routing (power first, then signals). Plain Python.
Net names as KiCad writes them (e.g. +15V, /HB_VS, "Net-(Q1-Pad1)" without the quotes).
KiCad exports filled zones as Specctra planes, and Freerouting treats a plane as a no-go area for every
other net: a full-board GND pour blocks that whole layer. For a signal pass, drop the GND pour planes
(--drop-planes GND) and hide GND; the pours re-fill around the new tracks afterwards.
"""
import sys

src, dst, keep = sys.argv[1], sys.argv[2], set(sys.argv[3].split(','))
drop = set(sys.argv[sys.argv.index('--drop-planes') + 1].split(',')) if '--drop-planes' in sys.argv else set()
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


ns = t.index('(network')
ne = block_end(t, ns)
net_sec = t[ns:ne]
out, pos, kept, dropped = [], 0, [], 0
i = 0
while True:
    j = net_sec.find('(net ', i)
    if j < 0: break
    e = block_end(net_sec, j)
    blk = net_sec[j:e]
    rest = blk[5:].lstrip()
    name = rest[1:rest.index('"', 1)] if rest.startswith('"') else rest.split(None, 1)[0].split('(')[0]
    if name in keep:
        kept.append(name)
    else:
        p = blk.find('(pins')
        if p >= 0:
            pe = block_end(blk, p)
            blk = blk[:p] + blk[pe:]
            dropped += 1
    out.append(net_sec[pos:j]); out.append(blk); pos = e; i = e
out.append(net_sec[pos:])
t = t[:ns] + ''.join(out) + t[ne:]
n_drop = 0
for name in drop:
    for tag in (f'(plane {name} ', f'(plane "{name}" '):
        while tag in t:
            i = t.index(tag); e = block_end(t, i)
            t = t[:t.rfind(chr(10), 0, i)] + t[e:]; n_drop += 1
if drop: print('planes dropped:', n_drop)
open(dst, 'w', encoding='utf-8').write(t)
print('kept', sorted(kept), '| unrouted nets hidden:', dropped)
missing = keep - set(kept)
if missing: print('WARNING: not found in DSN:', sorted(missing))
