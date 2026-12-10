"""plot.py geo.json out.png x0 y0 x1 y1 pxPerMM [extra.json]"""
import json, sys
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1]))
x0, y0, x1, y1, s = map(float, sys.argv[3:8])
extra = json.load(open(sys.argv[8])) if len(sys.argv) > 8 else None
W, H = int((x1 - x0) * s), int((y1 - y0) * s)
im = Image.new("RGB", (W, H), (12, 12, 12))
dr = ImageDraw.Draw(im, "RGBA")
T = lambda p: ((p[0] - x0) * s, (p[1] - y0) * s)
SPI = {"SCLK": (0, 255, 0), "MOSI": (255, 255, 0), "MISO": (255, 0, 255), "RD_RESET": (0, 255, 255)}
def netcol(n, base):
    if n in SPI: return SPI[n]
    if n.startswith("BSS_"): return (255, 140, 0)
    return base
for ln, col in (("F", (40, 60, 120, 90)), ("B", (120, 40, 40, 90))):
    for o in D["fills"].get(ln, []):
        if len(o) > 2: dr.polygon([T(p) for p in o], fill=col)
for k in D["keepouts"]:
    c = (255, 160, 0, 255) if k["layer"] == "B" else (0, 200, 255, 255)
    for o in k["poly"]:
        dr.line([T(p) for p in o] + [T(o[0])], fill=c, width=1)
for c in D["crtyd"]:
    for o in c["poly"]:
        if len(o) > 1: dr.line([T(p) for p in o] + [T(o[0])], fill=(110, 110, 110, 255) if c["side"] == "B" else (60, 60, 200, 255), width=1)
for t in D["tracks"]:
    if t["layer"] == "F":
        dr.line([T(t["a"]), T(t["b"])], fill=(80, 120, 255, 200), width=max(1, int(t["w"] * s)))
for t in D["tracks"]:
    if t["layer"] == "B":
        dr.line([T(t["a"]), T(t["b"])], fill=netcol(t["net"], (230, 70, 70)) + (230,), width=max(1, int(t["w"] * s)))
for p in D["pads"]:
    base = (230, 90, 90) if p["layer"] == "B" else (90, 130, 255)
    col = netcol(p["net"], base)
    for o in p["poly"]:
        if len(o) > 2: dr.polygon([T(q) for q in o], fill=col + (255,))
for v in D["vias"]:
    cx, cy = T((v["x"], v["y"])); r = v["d"] / 2 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=netcol(v["net"], (200, 200, 200)) + (255,))
if extra:
    for t in extra.get("tracks", []):
        dr.line([T(t["a"]), T(t["b"])], fill=(255, 255, 255, 255), width=max(1, int(t["w"] * s)))
im.save(sys.argv[2]); print(W, H)
