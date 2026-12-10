"""plotregion.py board.kicad_pcb out.png x0 y0 x1 y1 [px_per_mm=40]   (KiCad python; PIL ships with it)
PNG of one board region, no fills: F.Cu tracks red, B.Cu blue, vias grey, pad bounding boxes yellow, visible
F.Silk text boxes white outlines, 1 mm grid (5 mm darker), and each net's name written on its segments.
The quick way to see what a routing change has to get round, and to check it afterwards.
Also writes out.png.json with the raw items (tracks [x0,y0,x1,y1,w,layer,net], vias [x,y,d,net],
pads [l,t,r,b,ref.num,net,attr], texts [l,t,r,b,text]) for scripted distance checks."""
import sys, json, pcbnew
from PIL import Image, ImageDraw, ImageFont
fn, out = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = map(float, sys.argv[3:7]); s = float(sys.argv[7]) if len(sys.argv) > 7 else 40.0
b = pcbnew.LoadBoard(fn); T = lambda v: v / 1e6
inb = lambda x, y: x0 - 1 <= x <= x1 + 1 and y0 - 1 <= y <= y1 + 1
D = {'t': [], 'v': [], 'p': [], 'x': []}
for t in b.GetTracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        if inb(T(p.x), T(p.y)): D['v'].append([T(p.x), T(p.y), T(t.GetWidth(pcbnew.F_Cu)), t.GetNetname()])
    else:
        a, c = t.GetStart(), t.GetEnd()
        ax, ay, cx_, cy_ = T(a.x), T(a.y), T(c.x), T(c.y)   # keep every segment whose bounding box meets the window
        if min(ax, cx_) <= x1 + 1 and max(ax, cx_) >= x0 - 1 and min(ay, cy_) <= y1 + 1 and max(ay, cy_) >= y0 - 1:
            D['t'].append([T(a.x), T(a.y), T(c.x), T(c.y), T(t.GetWidth()), t.GetLayerName()[0], t.GetNetname()])
for f in b.GetFootprints():
    for pd in f.Pads():
        p = pd.GetPosition()
        if inb(T(p.x), T(p.y)):
            bb = pd.GetBoundingBox()
            D['p'].append([T(bb.GetX()), T(bb.GetY()), T(bb.GetRight()), T(bb.GetBottom()),
                           f.GetReference() + '.' + pd.GetNumber(), pd.GetNetname(), pd.GetAttribute()])
    for tx in list(f.GraphicalItems()) + [f.Reference()]:
        if tx.GetClass() in ('PCB_TEXT', 'PCB_FIELD') and tx.IsVisible() and tx.GetLayerName() == 'F.Silkscreen':
            bb = tx.GetBoundingBox()
            if inb(T(bb.GetCenter().x), T(bb.GetCenter().y)):
                D['x'].append([T(bb.GetX()), T(bb.GetY()), T(bb.GetRight()), T(bb.GetBottom()), tx.GetText()])
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_TEXT':
        bb = d.GetBoundingBox()
        if inb(T(bb.GetCenter().x), T(bb.GetCenter().y)):
            D['x'].append([T(bb.GetX()), T(bb.GetY()), T(bb.GetRight()), T(bb.GetBottom()), d.GetText()])
json.dump(D, open(out + '.json', 'w'))

im = Image.new('RGB', (int((x1 - x0) * s), int((y1 - y0) * s)), (15, 15, 15)); dr = ImageDraw.Draw(im, 'RGBA')
P = lambda x, y: ((x - x0) * s, (y - y0) * s)
try: fnt = ImageFont.truetype('arial.ttf', max(9, int(s * 0.35)))
except Exception: fnt = None
for g in range(int(x0), int(x1) + 1): dr.line([P(g, y0), P(g, y1)], fill=(70, 70, 70) if g % 5 == 0 else (35, 35, 35))
for g in range(int(y0), int(y1) + 1): dr.line([P(x0, g), P(x1, g)], fill=(70, 70, 70) if g % 5 == 0 else (35, 35, 35))
for p in D['p']: dr.rectangle([P(p[0], p[1]), P(p[2], p[3])], fill=(200, 160, 0, 120), outline=(255, 200, 0))
for L, c in (('B', (60, 120, 255, 170)), ('F', (230, 50, 50, 170))):
    for t in D['t']:
        if t[5] == L: dr.line([P(t[0], t[1]), P(t[2], t[3])], fill=c, width=max(1, int(t[4] * s)))
for v in D['v']:
    cx, cy = P(v[0], v[1]); r = v[2] / 2 * s; dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(200, 200, 200, 200))
for x in D['x']: dr.rectangle([P(x[0], x[1]), P(x[2], x[3])], outline=(255, 255, 255, 150))
seen = set()
for t in D['t'] + [[v[0], v[1], v[0], v[1], 0, 'V', v[3]] for v in D['v']]:
    k = (t[6], round(t[0]), round(t[1]))
    if k in seen or not t[6]: continue
    seen.add(k); dr.text(P((t[0] + t[2]) / 2, (t[1] + t[3]) / 2), t[6][-12:], fill=(255, 255, 255), font=fnt)
im.save(out)
print('saved', out)
