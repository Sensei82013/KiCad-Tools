"""pdf_vector_png.py in.pdf page(1-based) out.png [scale] [x0 y0 x1 y1 crop in pt]
Poor man's PDF rasteriser for datasheet drawings when no poppler/mupdf is installed: draws the page's
vector paths (lines, curves as polylines, rectangles; strokes and fills as outlines) and its text with
pypdf + PIL. Good enough to read PCB-layout figures and dimensions. Images are skipped.
"""
import sys
from pypdf import PdfReader
from pypdf.generic import ContentStream
from PIL import Image, ImageDraw, ImageFont

pdf, pno, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
S = float(sys.argv[4]) if len(sys.argv) > 4 else 4
page = PdfReader(pdf).pages[pno - 1]
W, H = float(page.mediabox.width), float(page.mediabox.height)
crop = [float(v) for v in sys.argv[5:9]] if len(sys.argv) > 8 else [0, 0, W, H]
img = Image.new('RGB', (int((crop[2] - crop[0]) * S), int((crop[3] - crop[1]) * S)), 'white')
dr = ImageDraw.Draw(img)


def mul(a, b):
    return [a[0]*b[0]+a[1]*b[2], a[0]*b[1]+a[1]*b[3], a[2]*b[0]+a[3]*b[2], a[2]*b[1]+a[3]*b[3],
            a[4]*b[0]+a[5]*b[2]+b[4], a[4]*b[1]+a[5]*b[3]+b[5]]


def px(m, x, y):
    X = m[0]*x + m[2]*y + m[4]; Y = m[1]*x + m[3]*y + m[5]
    return ((X - crop[0]) * S, (crop[3] - Y) * S)


cs = ContentStream(page.get_contents(), page.pdf)
ctm = [1, 0, 0, 1, 0, 0]; stack = []; paths = []; cur = []; pt = (0, 0)
for ops, op in cs.operations:
    op = op.decode() if isinstance(op, bytes) else op
    v = [float(o) for o in ops if isinstance(o, (int, float)) or hasattr(o, 'as_numeric')] if op in ('cm', 'm', 'l', 'c', 'v', 'y', 're') else []
    if op == 'q': stack.append(ctm[:])
    elif op == 'Q': ctm = stack.pop() if stack else ctm
    elif op == 'cm': ctm = mul(v, ctm)
    elif op == 'm':
        if len(cur) > 1: paths.append(cur)
        cur = [px(ctm, v[0], v[1])]; pt = (v[0], v[1])
    elif op == 'l': cur.append(px(ctm, v[0], v[1])); pt = (v[0], v[1])
    elif op in ('c', 'v', 'y'):
        x3, y3 = v[-2], v[-1]
        if op == 'c': p1, p2 = (v[0], v[1]), (v[2], v[3])
        elif op == 'v': p1, p2 = pt, (v[0], v[1])
        else: p1, p2 = (v[0], v[1]), (x3, y3)
        for i in range(1, 9):
            t = i / 8; a = (1-t)**3; b = 3*t*(1-t)**2; c = 3*t*t*(1-t); d = t**3
            cur.append(px(ctm, a*pt[0]+b*p1[0]+c*p2[0]+d*x3, a*pt[1]+b*p1[1]+c*p2[1]+d*y3))
        pt = (x3, y3)
    elif op == 're':
        x, y, w, h = v
        if len(cur) > 1: paths.append(cur)
        paths.append([px(ctm, x, y), px(ctm, x+w, y), px(ctm, x+w, y+h), px(ctm, x, y+h), px(ctm, x, y)]); cur = []
    elif op == 'h':
        if cur: cur.append(cur[0])
    elif op in ('S', 's', 'f', 'F', 'f*', 'B', 'B*', 'b', 'b*', 'n'):
        if len(cur) > 1: paths.append(cur)
        cur = []
        if op != 'n':
            for p in paths:
                dr.line(p, fill='black', width=1)
        paths = []

try:
    font = ImageFont.truetype('arial.ttf', int(2.2 * S))
except Exception:
    font = ImageFont.load_default()


def vis(text, cm, tm, fd, fs):
    if not text.strip():
        return
    m = mul(tm, cm)
    x, y = px([1, 0, 0, 1, 0, 0], m[4], m[5])
    dr.text((x, y - fs * S * abs(m[3]) / max(abs(tm[3]), 1e-6) * 0.0 - 2.2 * S), text, fill='blue', font=font)


page.extract_text(visitor_text=vis)
img.save(out)
print(out, img.size, 'page pt', W, H)
