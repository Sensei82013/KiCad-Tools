"""plotfill.py geo.json out.png x0 y0 x1 y1 s layer -- fill islands in distinct colours + tracks"""
import json, sys, random
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1]))
x0, y0, x1, y1, s = map(float, sys.argv[3:8]); lay = sys.argv[8]
W, H = int((x1 - x0) * s), int((y1 - y0) * s)
im = Image.new("RGB", (W, H), (0, 0, 0)); dr = ImageDraw.Draw(im, "RGBA")
T = lambda p: ((p[0] - x0) * s, (p[1] - y0) * s)
random.seed(3)
for o in D["fills"].get(lay, []):
    if len(o) > 2:
        c = tuple(random.randint(60, 255) for _ in range(3))
        dr.polygon([T(p) for p in o], fill=c + (140,))
for t in D["tracks"]:
    if t["layer"] == lay:
        dr.line([T(t["a"]), T(t["b"])], fill=(255, 255, 255, 255), width=max(1, int(t["w"] * s)))
for p in D["pads"]:
    if p["layer"] == lay:
        for o in p["poly"]:
            if len(o) > 2: dr.polygon([T(q) for q in o], fill=(255, 0, 0, 255) if p["net"] == "GND" else (200, 200, 200, 255))
for v in D["vias"]:
    cx, cy = T((v["x"], v["y"])); r = v["d"] / 2 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 0, 0) if v["net"] == "GND" else (255, 255, 0))
im.save(sys.argv[2]); print(W, H, len(D["fills"].get(lay, [])))
