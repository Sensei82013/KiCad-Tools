"""plotp.py geo.json out.png x0 y0 x1 y1 s  -- like plotz plus pad numbers for listed refs"""
import json, sys
from PIL import Image, ImageDraw, ImageFont
D = json.load(open(sys.argv[1]))
x0, y0, x1, y1, s = map(float, sys.argv[3:8])
refs = set(sys.argv[8].split(",")) if len(sys.argv) > 8 else set()
W, H = int((x1 - x0) * s), int((y1 - y0) * s)
im = Image.new("RGB", (W, H), (10, 10, 10)); dr = ImageDraw.Draw(im, "RGBA")
T = lambda p: ((p[0] - x0) * s, (p[1] - y0) * s)
for gx in range(int(x0), int(x1) + 1):
    dr.line([T((gx, y0)), T((gx, y1))], fill=(40, 40, 40) if gx % 5 else (100, 100, 100))
    if gx % 5 == 0: dr.text(T((gx + 0.1, y0 + 0.1)), str(gx), fill=(160, 160, 160))
for gy in range(int(y0), int(y1) + 1):
    dr.line([T((x0, gy)), T((x1, gy))], fill=(40, 40, 40) if gy % 5 else (100, 100, 100))
    if gy % 5 == 0: dr.text(T((x0 + 0.1, gy + 0.1)), str(gy), fill=(160, 160, 160))
for k in D["keepouts"]:
    c = (255, 160, 0, 255) if k["layer"] == "B" else (0, 200, 255, 255)
    for o in k["poly"]: dr.line([T(p) for p in o] + [T(o[0])], fill=c, width=2)
for t in D["tracks"]:
    if t["layer"] == "F": dr.line([T(t["a"]), T(t["b"])], fill=(60, 90, 255, 160), width=max(1, int(t["w"] * s)))
for c in D["crtyd"]:
    if c["side"] == "B":
        for o in c["poly"]:
            if len(o) > 1: dr.line([T(p) for p in o] + [T(o[0])], fill=(110, 110, 110, 255), width=1)
for t in D["tracks"]:
    if t["layer"] == "B": dr.line([T(t["a"]), T(t["b"])], fill=(200, 60, 60, 220), width=max(1, int(t["w"] * s)))
for p in D["pads"]:
    if p["layer"] != "B": continue
    for o in p["poly"]:
        if len(o) > 2: dr.polygon([T(q) for q in o], fill=(190, 70, 70, 255) if p["net"] not in ("GND",) else (130,130,130,255))
    if p["ref"] in refs:
        dr.text(T((p["x"] - 0.3, p["y"] - 0.25)), p["num"] + ":" + p["net"][:9], fill=(255, 255, 255))
for v in D["vias"]:
    cx, cy = T((v["x"], v["y"])); r = v["d"] / 2 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 220, 220), outline=(255, 255, 255))
im.save(sys.argv[2]); print(W, H)
