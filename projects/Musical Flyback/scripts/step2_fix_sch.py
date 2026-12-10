"""step2_fix_sch.py in.kicad_sch out.kicad_sch -- Musical Flyback RevB, step 2 (user decisions 2026-12-01).
Reference only: it matches the sheet as it was after step 1; don't rerun on a later sheet.

Issue 2 (option A): swap U3 section-1 inputs. Envelope (global label "U5 IN+") moves to pin 2 (IN-),
         the VR1 threshold (TP12 node) goes to pin 3 (IN+) through local label THRESH.
Issue 3: series DC-blocking film cap C24 in the primary return: J1.A2 -> PRI_RET -> C24 -> GND.
Issue 5: bulk caps C1Electrolytic1 / C3Electrolytic1 moved from 24Vbus (after Q3) to +24V (before Q3);
         new C25 100n on 24Vbus as the half-bridge's local HF decoupling.
"""
import re, sys, uuid

src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding='utf-8').read()
NS = uuid.UUID('6d7c1f00-0000-4000-8000-00000000f1b2')
U = lambda s: str(uuid.uuid5(NS, s))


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


def top_blocks(text, kind):
    for m in re.finditer(r'^\t\(' + kind + r'\b', text, re.M):
        yield block_at(text, m.start() + 1)


def remove_block(text, s, e):
    return text[:text.rfind('\n', 0, s)] + text[e:]


def pts(b): return [(float(a), float(c)) for a, c in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', b)]
def same(p, q): return abs(p[0] - q[0]) < 0.005 and abs(p[1] - q[1]) < 0.005


def cut_wire(a, b):
    global t
    for s, e in list(top_blocks(t, 'wire')):
        p = pts(t[s:e])
        if len(p) == 2 and ((same(p[0], a) and same(p[1], b)) or (same(p[0], b) and same(p[1], a))):
            t = remove_block(t, s, e); return
    raise SystemExit(f'wire {a}-{b} not found')


def find_block(kind, must):
    for s, e in top_blocks(t, kind):
        if all(m in t[s:e] for m in must):
            return s, e
    raise KeyError(must)


def shift_block(b, dx, dy):
    return re.sub(r'\(at ([-\d.]+) ([-\d.]+)', lambda m: f'(at {round(float(m.group(1)) + dx, 2)} {round(float(m.group(2)) + dy, 2)}', b)


def label(name, x, y, ang):
    j = 'left' if ang in (0, 90) else 'right'
    return f'''	(label "{name}"
		(at {x} {y} {ang})
		(effects
			(font
				(size 1.27 1.27)
			)
			(justify {j} bottom)
		)
		(uuid "{U('label' + name + str(x) + str(y))}")
	)
'''


def wire(x1, y1, x2, y2):
    return f'''	(wire
		(pts
			(xy {x1} {y1}) (xy {x2} {y2})
		)
		(stroke
			(width 0)
			(type default)
		)
		(uuid "{U('wire' + str((x1, y1, x2, y2)))}")
	)
'''


new = ''

# ---- Issue 2: swap comparator inputs
cut_wire((228.6, 198.12), (238.76, 198.12))
s, e = find_block('global_label', ['"U5 IN+"', '(at 238.76 195.58 180)'])
t = t[:s] + t[s:e].replace('(at 238.76 195.58 180)', '(at 238.76 198.12 180)', 1) + t[e:]
new += label('THRESH', 228.6, 198.12, 270)                            # VR1 wiper / TP12 node
new += wire(238.76, 195.58, 238.76, 191.77) + label('THRESH', 238.76, 191.77, 90)   # U3 pin 3

# ---- Issue 3: J1.A2 -> PRI_RET -> C24 -> GND; reuse J1's GND symbol #PWR012 under C24
cut_wire((102.87, 154.94), (102.87, 156.21))
new += label('PRI_RET', 102.87, 154.94, 270)
s, e = find_block('symbol', ['(property "Reference" "#PWR012"'])
gnd_tpl = t[s:e]
t = t[:s] + shift_block(gnd_tpl, 45.72 - 102.87, 224.79 - 156.21) + t[e:]

# ---- Issue 5: bulk caps to +24V; free the 24Vbus label for C25
cut_wire((44.45, 59.69), (40.64, 59.69))
s, e = find_block('global_label', ['"24Vbus"', '(at 44.45 59.69 0)'])
lbl = t[s:e]
t = remove_block(t, s, e)
s, e = find_block('symbol', ['(lib_id "power:+24V")'])
p24 = t[s:e]
x0, y0 = map(float, re.search(r'\(at ([-\d.]+) ([-\d.]+)', p24).groups())
nums = [int(n) for n in re.findall(r'"#PWR0*(\d+)"', t)]
n1 = max(nums) + 1
p24n = shift_block(p24, 40.64 - x0, 59.69 - y0)
p24n = re.sub(r'#PWR\d+', f'#PWR0{n1}', p24n)
p24n = re.sub(r'\(uuid "[^"]+"\)', lambda m, c=[0]: (c.__setitem__(0, c[0] + 1) or f'(uuid "{U("p24" + str(c[0]))}")'), p24n)
new += '\t' + p24n.strip() + '\n'

# 24Vbus global label on C25 pin 1
lbl2 = re.sub(r'\(at 44.45 59.69 0\)', '(at 60.96 217.17 90)', lbl, count=1)
lbl2 = re.sub(r'\(uuid "[^"]+"\)', f'(uuid "{U("lbl24vbus")}")', lbl2, count=1)
lbl2 = lbl2.replace('(justify left)', '(justify left)')
new += '\t' + lbl2.strip() + '\n'
# GND symbol under C25
n2 = n1 + 1
g2 = shift_block(gnd_tpl, 60.96 - 102.87, 224.79 - 156.21)
g2 = re.sub(r'#PWR\d+', f'#PWR0{n2}', g2)
g2 = re.sub(r'\(uuid "[^"]+"\)', lambda m, c=[0]: (c.__setitem__(0, c[0] + 1) or f'(uuid "{U("g2" + str(c[0]))}")'), g2)
new += '\t' + g2.strip() + '\n'

# ---- new capacitors from C9's block (Device:C, rotation 0, pin 1 on top)
s, e = find_block('symbol', ['(property "Reference" "C9"'])
c9 = t[s:e]
cx, cy = map(float, re.search(r'\(at ([-\d.]+) ([-\d.]+)', c9).groups())


def new_cap(ref, x, y, value, fp, lcsc, desc):
    b = shift_block(c9, x - cx, y - cy)
    b = b.replace('"C9"', f'"{ref}"')
    b = re.sub(r'\(property "Value" "[^"]*"', f'(property "Value" "{value}"', b, count=1)
    b = re.sub(r'\(property "Footprint" "[^"]*"', f'(property "Footprint" "{fp}"', b, count=1)
    b = re.sub(r'\(uuid "[^"]+"\)', lambda m, c=[0]: (c.__setitem__(0, c[0] + 1) or f'(uuid "{U(ref + str(c[0]))}")'), b)
    # LCSC + description fields, hidden, inserted after Footprint property
    i = b.index('(property "Datasheet"')
    extra = f'''(property "LCSC" "{lcsc}"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Notes" "{desc}"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		'''
    b = b[:i] + extra + b[i:]
    return '\t' + b.strip() + '\n'


new += new_cap('C24', 45.72, 220.98, '2.2u 250V film', 'Capacitor_THT:C_Rect_L18.0mm_W11.0mm_P15.00mm_FKS3_FKP3', 'C401210',
               'Primary DC block, series with J1 return. Faratronic C222E225J60C000 metallized polyester P15. Check ripple current/heating at real primary current')
new += label('PRI_RET', 45.72, 217.17, 90)
new += new_cap('C25', 60.96, 220.98, '100n 50V', 'Capacitor_SMD:C_0603_1608Metric_Pad1.08x0.95mm_HandSolder', 'C14663',
               'Half-bridge local HF decoupling on 24Vbus; keep small (audio bandwidth), place at Q1 drain / Q2 source')

# TP3 probed the bulk-cap node (now +24V); keep it on 24Vbus: move it next to C25's 24Vbus label
s, e = find_block('symbol', ['(property "Reference" "TP3"'])
t = t[:s] + shift_block(t[s:e], 55.88 - 36.83, 222.25 - 64.77) + t[e:]
new += wire(55.88, 217.17, 60.96, 217.17)

i = t.index('\n\t(sheet_instances')
t = t[:i + 1] + new + t[i + 1:]
open(dst, 'w', encoding='utf-8', newline='\n').write(t)
print('written', dst, '#PWR new', n1, n2)
