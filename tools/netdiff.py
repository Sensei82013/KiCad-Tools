"""netdiff.py old.net new.net -- per-pin net changes and footprint changes between two kicadsexpr netlists."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, find, get, unq


def load(p):
    r = parse(open(p, encoding='utf-8').read())
    pins, fps, members = {}, {}, {}
    for c in find(get(r, 'components'), 'comp'):
        fp = get(c, 'footprint')
        fps[unq(get(c, 'ref')[1])] = unq(fp[1]) if fp else ''
    for n in find(get(r, 'nets'), 'net'):
        name = unq(get(n, 'name')[1])
        for nd in find(n, 'node'):
            k = (unq(get(nd, 'ref')[1]), unq(get(nd, 'pin')[1]))
            pins[k] = name
            members.setdefault(name, set()).add(k)
    return pins, fps, members


a, fa, ma = load(sys.argv[1]); b, fb, mb = load(sys.argv[2])
for k in sorted(set(a) | set(b)):
    if a.get(k) != b.get(k):
        print('PIN', k, a.get(k), '->', b.get(k))
for r in sorted(set(fa) | set(fb)):
    if fa.get(r) != fb.get(r):
        print('FP ', r, fa.get(r), '->', fb.get(r))
if len(sys.argv) > 3:
    for n in sys.argv[3:]:
        print('NET', n, sorted(mb.get(n, [])))
