"""check_fp_links.py board.kicad_pcb root.kicad_sch [sub.kicad_sch ...]

Checks that every footprint's schematic path names a symbol UUID that exists in the schematic
files. kicad-cli's parity check falls back to references and misses stale paths, but the GUI's
Update PCB from Schematic then adds duplicate footprints off the board. (KiCad python.)
Sub-sheet symbols are matched on the last path element only.
"""
import re, sys, pcbnew

def symbol_uuids(path):
    s = open(path, encoding='utf-8').read()
    out = set()
    for m in re.finditer(r'\n\t\(symbol\n', s):
        end = s.find('\n\t)\n', m.start())
        u = re.search(r'\n\t\t\(uuid "([0-9a-f-]+)"\)', s[m.start():end])
        if u: out.add(u.group(1))
    return out

root = symbol_uuids(sys.argv[2])
sub = set().union(*[symbol_uuids(p) for p in sys.argv[3:]]) if len(sys.argv) > 3 else set()
b = pcbnew.LoadBoard(sys.argv[1])
bad, n = [], 0
for f in b.GetFootprints():
    p = f.GetPath().AsString().strip('/').split('/')
    if p == ['']:
        bad.append((f.GetReference(), 'UNLINKED')); continue
    n += 1
    if not ((len(p) == 1 and p[0] in root) or (len(p) >= 2 and p[-1] in sub)):
        bad.append((f.GetReference(), f.GetPath().AsString()))
print(f'symbols: root {len(root)}, sub-sheets {len(sub)}; linked footprints {n}')
print('BAD:' if bad else 'all footprint links resolve', *bad, sep='\n  ' if bad else '')
