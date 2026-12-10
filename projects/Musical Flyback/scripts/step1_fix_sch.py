"""fix_sch.py in.kicad_sch out.kicad_sch -- step-1 fixes on the Musical Flyback RevB schematic (text-level edits).

1. Bootstrap (Issue 1): cut D1.K-C6.2 wire; label HB_VB on D1.K and U1.VB, HB_VS on C6.2 and U1.VS.
2. Audio jack (Issue 9): J2 symbol pins 1/2/3 -> S/T/R (vendor pin 1 = sleeve, 2 = tip, 3 = ring,
   matched to KiCad's stock footprint by pad position); C21 moved from the sleeve to the tip
   (label AUDIO_TIP on C21.2 and J2 tip).
3. Footprints (Issue 7): every 0201 R/C -> 0603 (hand-solder pads); C9, C10 (10n 630V) -> 1206.
4. ERC: PWR_FLAG on +24V, GND, +15V; SG3525 pin 16 (VREF) typed power_out; stray bus entry removed.
"""
import re, sys, uuid

src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding='utf-8').read()
NS = uuid.UUID('6d7c1f00-0000-4000-8000-00000000f1b0')
U = lambda s: str(uuid.uuid5(NS, s))
ROOT = re.search(r'^\t\(uuid "([^"]+)"\)', t, re.M).group(1)
PROJ = 'Musical Flyback RevB'


def block_at(text, start):
    """Return (start, end) of the bracketed block that opens at text[start] == '('."""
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
        s, e = block_at(text, m.start() + 1)
        yield s, e


def remove_block(text, s, e):
    # remove the block plus its leading newline+tab
    ls = text.rfind('\n', 0, s)
    return text[:ls] + text[e:]


def pts(block):
    return [(float(a), float(b)) for a, b in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', block)]


def same(p, q): return abs(p[0] - q[0]) < 0.005 and abs(p[1] - q[1]) < 0.005


# --- remove wires D1.K-C6.2 and C21.2-J2.1, and the stray bus entry
cut = [((67.31, 142.24), (68.58, 142.24)), ((207.01, 121.92), (205.74, 121.92))]
removed = 0
for want in cut:
    for s, e in list(top_blocks(t, 'wire')):
        p = pts(t[s:e])
        if len(p) == 2 and ((same(p[0], want[0]) and same(p[1], want[1])) or (same(p[0], want[1]) and same(p[1], want[0]))):
            t = remove_block(t, s, e); removed += 1; break
assert removed == 2, removed
for s, e in list(top_blocks(t, 'bus_entry')):
    if '(at 288.29 63.5)' in t[s:e]:
        t = remove_block(t, s, e); break
else:
    raise SystemExit('bus entry not found')


# --- symbol block helpers
def sym_block(ref):
    for s, e in top_blocks(t, 'symbol'):
        if f'(property "Reference" "{ref}"' in t[s:e]:
            return s, e
    raise KeyError(ref)


def set_fp(ref, fp):
    global t
    s, e = sym_block(ref)
    b = t[s:e]
    b2, n = re.subn(r'\(property "Footprint" "[^"]*"', f'(property "Footprint" "{fp}"', b, count=1)
    assert n == 1
    t = t[:s] + b2 + t[e:]


# the GND power symbol sitting on J2's tip pin (205.74, 132.08) shorted the audio input;
# the sleeve is already GND through its "-" label
s, e = sym_block('#PWR014')
assert '(at 205.74 132.08' in t[s:e] and 'power:GND' in t[s:e]
t = remove_block(t, s, e)

R0201 ='Resistor_SMD:R_0201_0603Metric_Pad0.64x0.40mm_HandSolder'
C0201 = 'Capacitor_SMD:C_0201_0603Metric_Pad0.64x0.40mm_HandSolder'
R0603 = 'Resistor_SMD:R_0603_1608Metric_Pad0.98x0.95mm_HandSolder'
C0603 = 'Capacitor_SMD:C_0603_1608Metric_Pad1.08x0.95mm_HandSolder'
C1206 = 'Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder'
set_fp('C9', C1206); set_fp('C10', C1206)
nr = t.count(f'"{R0201}"'); nc = t.count(f'"{C0201}"')
t = t.replace(f'"{R0201}"', f'"{R0603}"').replace(f'"{C0201}"', f'"{C0603}"')
print('0201 -> 0603:', nr, 'resistors,', nc, 'capacitors (+ C9, C10 -> 1206)')

# --- J2 pin numbers in the embedded library symbol and the instance
s, e = block_at(t, t.index('(symbol "SJ1-3523N:SJ1-3523N"'))
b = t[s:e]
MAP = {'1': 'S', '2': 'T', '3': 'R'}
b2 = re.sub(r'\(number "([123])"', lambda m: f'(number "{MAP[m.group(1)]}"', b)
assert b2 != b
t = t[:s] + b2 + t[e:]
s, e = sym_block('J2')
b = t[s:e]
b2 = re.sub(r'\(pin "([123])"', lambda m: f'(pin "{MAP[m.group(1)]}"', b)
assert b2.count('(pin "') == 3 and b2 != b
t = t[:s] + b2 + t[e:]

# --- SG3525 VREF (pin 16) is the 5.1 V reference output
s, e = block_at(t, t.index('(symbol "SG3525ANG:SG3525ANG"'))
b = t[s:e]
m = re.search(r'\(pin power_in (\w+)\s*\(at [^)]*\)\s*\(length [^)]*\)\s*\(name "VREF"', b)
assert m, 'VREF pin not found'
b = b[:m.start()] + b[m.start():].replace('(pin power_in', '(pin power_out', 1)
t = t[:s] + b + t[e:]

# --- PWR_FLAG library symbol
stock = open(r'C:\Program Files\KiCad\9.0\share\kicad\symbols\power.kicad_sym', encoding='utf-8').read()
ps, pe = block_at(stock, stock.index('(symbol "PWR_FLAG"'))
flag = stock[ps:pe].replace('(symbol "PWR_FLAG"', '(symbol "power:PWR_FLAG"', 1)
flag = '\n'.join('\t' + ln if i else ln for i, ln in enumerate(flag.split('\n')))
if '"power:PWR_FLAG"' not in t:
    ls = t.index('(lib_symbols') + len('(lib_symbols')
    t = t[:ls] + '\n\t\t' + flag + t[ls:]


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


def pwr_flag(n, x, y, ang):
    ref = f'#FLG0{n}'
    return f'''	(symbol
		(lib_id "power:PWR_FLAG")
		(at {x} {y} {ang})
		(unit 1)
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(dnp no)
		(uuid "{U(ref)}")
		(property "Reference" "{ref}"
			(at {x} {y - 1.905 if ang == 0 else y + 1.905} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Value" "PWR_FLAG"
			(at {x} {round(y - 3.81, 2) if ang == 0 else round(y + 3.81, 2)} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)
		(property "Footprint" ""
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Datasheet" "~"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(property "Description" "Special symbol for telling ERC where power comes from"
			(at {x} {y} 0)
			(effects
				(font
					(size 1.27 1.27)
				)
				(hide yes)
			)
		)
		(pin "1"
			(uuid "{U(ref + 'pin')}")
		)
		(instances
			(project "{PROJ}"
				(path "/{ROOT}"
					(reference "{ref}")
					(unit 1)
				)
			)
		)
	)
'''


new = ''
# Bootstrap: D1.K up to a label, C6.2 right to a label; labels at U1 VB / VS pins
new += wire(67.31, 142.24, 67.31, 138.43) + label('HB_VB', 67.31, 138.43, 90)
new += wire(68.58, 142.24, 72.39, 142.24) + label('HB_VS', 72.39, 142.24, 0)
new += label('HB_VB', 58.42, 151.13, 0) + label('HB_VS', 58.42, 163.83, 0)
# Audio: C21.2 up to a label; label on J2 tip
new += wire(207.01, 121.92, 207.01, 118.11) + label('AUDIO_TIP', 207.01, 118.11, 90)
new += label('AUDIO_TIP', 205.74, 132.08, 0)
# Power flags on wire ends next to the power symbols
new += pwr_flag(1, 29.21, 83.82, 0) + pwr_flag(2, 29.21, 92.71, 180) + pwr_flag(3, 41.91, 142.24, 0)

i = t.index('\n\t(sheet_instances')
t = t[:i + 1] + new + t[i + 1:]
open(dst, 'w', encoding='utf-8', newline='\n').write(t)
print('written', dst)
