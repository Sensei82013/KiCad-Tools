"""strip_copper.py board.kicad_pcb [--keep-outline] -- remove every track, arc track, via and zone (and by default
the board-level Edge.Cuts drawings) from a board file, in place, by text. For "rip up and re-place" copies.
Footprints (and any Edge.Cuts lines inside footprints) are untouched. Plain Python."""
import re, sys

p = sys.argv[1]
keep_outline = '--keep-outline' in sys.argv
t = open(p, encoding='utf-8').read()


def block_at(text, start):
    d = 0; i = start; ins = False
    while True:
        c = text[i]
        if ins:
            if c == '\\': i += 1
            elif c == '"': ins = False
        elif c == '"': ins = True
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return start, i + 1
        i += 1


out, pos, cnt = [], 0, {}
for m in re.finditer(r'^\t\((segment|via|arc|zone|gr_line|gr_arc|gr_rect|gr_circle|gr_poly)\b', t, re.M):
    s, e = block_at(t, m.start() + 1)
    if s < pos:
        continue
    k = m.group(1)
    if k.startswith('gr_') and (keep_outline or '(layer "Edge.Cuts")' not in t[s:e]):
        continue
    out.append(t[pos:t.rfind('\n', 0, s)]); pos = e; cnt[k] = cnt.get(k, 0) + 1
out.append(t[pos:])
open(p, 'w', encoding='utf-8', newline='\n').write(''.join(out))
print('removed', cnt)
