"""plotnew.py geo_base.json route.json out.png x0 y0 x1 y1 s -- existing copper dim, new bus bright (F cyan, B orange)"""
import json, sys
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1])); Rt = json.load(open(sys.argv[2]))
x0, y0, x1, y1, s = map(float, sys.argv[4:9])
W, H = int((x1 - x0) * s), int((y1 - y0) * s)
im = Image.new("RGB", (W, H), (14, 14, 18)); dr = ImageDraw.Draw(im, "RGBA")
T = lambda p: ((p[0] - x0) * s, (p[1] - y0) * s)
for k in D["keepouts"]:
    c = (120, 80, 0, 255) if k["layer"] == "B" else (0, 90, 120, 255)
    for o in k["poly"]: dr.line([T(p) for p in o] + [T(o[0])], fill=c, width=1)
for t in D["tracks"]:
    dr.line([T(t["a"]), T(t["b"])], fill=(70, 70, 80, 255), width=max(1, int(t["w"] * s)))
for p in D["pads"]:
    for o in p["poly"]:
        if len(o) > 2: dr.polygon([T(q) for q in o], fill=(90, 90, 100, 255))
for v in D["vias"]:
    cx, cy = T((v["x"], v["y"])); r = v["d"] / 2 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(90, 90, 100))
for n, lay, a, b, c, d, w in Rt["tracks"]:
    if lay == "B": dr.line([T((a, b)), T((c, d))], fill=(255, 150, 40, 255), width=max(1, int(w * s)))
for n, lay, a, b, c, d, w in Rt["tracks"]:
    if lay == "F": dr.line([T((a, b)), T((c, d))], fill=(60, 220, 255, 255), width=max(1, int(w * s)))
for n, x, y in Rt["vias"]:
    cx, cy = T((x, y)); r = 0.3 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255), outline=(0, 0, 0))
im.save(sys.argv[3]); print(W, H)
