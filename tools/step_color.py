"""step_color.py in.step out.step R,G,B [R,G,B ...] : colour a STEP's solids in file order (one colour per
MANIFOLD_SOLID_BREP; the last colour repeats). Headless FreeCAD exports have no colours; KiCad shows these.
Recipe: KICAD_SKILLS.md section 7."""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
cols = [tuple(float(v) for v in c.split(',')) for c in sys.argv[3:]]
t = open(src).read()
m = re.search(r"#(\d+) = (?:ADVANCED_BREP_SHAPE_REPRESENTATION|SHAPE_REPRESENTATION|MANIFOLD_SURFACE_SHAPE_REPRESENTATION)\('[^']*',\(([^)]*)\),#(\d+)\);", t)
ctx = m.group(3)
sol = re.findall(r'^(#\d+) = MANIFOLD_SOLID_BREP', t, re.M)
n = max(int(x) for x in re.findall(r'^#(\d+) =', t, re.M)) + 1
out, styled = [], []
for k, s in enumerate(sol):
    r, g, b = cols[min(k, len(cols) - 1)]
    e = ["COLOUR_RGB('',%g,%g,%g)" % (r, g, b), "FILL_AREA_STYLE_COLOUR('',#%d)", "FILL_AREA_STYLE('',(#%d))",
         "SURFACE_STYLE_FILL_AREA(#%d)", "SURFACE_SIDE_STYLE('',(#%d))", "SURFACE_STYLE_USAGE(.BOTH.,#%d)",
         "PRESENTATION_STYLE_ASSIGNMENT((#%d))", "STYLED_ITEM('color',(#%d)," + s + ")"]
    for j, x in enumerate(e):
        out.append('#%d = %s;' % (n, x % (n - 1) if j else x)); n += 1
    styled.append('#%d' % (n - 1))
out.append("#%d = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(%s),#%s);" % (n, ','.join(styled), ctx))
i = t.rindex('ENDSEC;')
open(dst, 'w').write(t[:i] + '\n'.join(out) + '\n' + t[i:])
print('coloured', len(sol), 'solids')
