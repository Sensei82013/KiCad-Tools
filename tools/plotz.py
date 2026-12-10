"""plotz.py geo.json out.png x0 y0 x1 y1 s  -- B.Cu detail with 1 mm grid, F.Cu tracks/vias faint"""
import json, sys
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1]))
x0, y0, x1, y1, s = map(float, sys.argv[3:8])
extra = json.load(open(sys.argv[8])) if len(sys.argv) > 8 else {}
W, H = int((x1 - x0) * s), int((y1 - y0) * s)
im = Image.new("RGB", (W, H), (10, 10, 10)); dr = ImageDraw.Draw(im, "RGBA")
T = lambda p: ((p[0] - x0) * s, (p[1] - y0) * s)
for gx in range(int(x0), int(x1) + 1):
    dr.line([T((gx, y0)), T((gx, y1))], fill=(45, 45, 45) if gx % 5 else (90, 90, 90))
for gy in range(int(y0), int(y1) + 1):
    dr.line([T((x0, gy)), T((x1, gy))], fill=(45, 45, 45) if gy % 5 else (90, 90, 90))
SPI = {"SCLK": (0, 255, 0), "MOSI": (255, 255, 0), "MISO": (255, 0, 255), "RD_RESET": (0, 255, 255)}
def col(n, base):
    if n in SPI: return SPI[n]
    if n.startswith("BSS_"): return (255, 140, 0)
    if n == "GND": return (150, 150, 150)
    if n == "+3V3": return (255, 90, 90)
    return base
for k in D["keepouts"]:
    c = (255, 160, 0, 255) if k["layer"] == "B" else (0, 200, 255, 255)
    for o in k["poly"]: dr.line([T(p) for p in o] + [T(o[0])], fill=c, width=2)
for t in D["tracks"]:
    if t["layer"] == "F": dr.line([T(t["a"]), T(t["b"])], fill=(60, 90, 255, 150), width=max(1, int(t["w"] * s)))
for c in D["crtyd"]:
    if c["side"] == "B":
        for o in c["poly"]:
            if len(o) > 1: dr.line([T(p) for p in o] + [T(o[0])], fill=(110, 110, 110, 255), width=1)
for t in D["tracks"]:
    if t["layer"] == "B": dr.line([T(t["a"]), T(t["b"])], fill=col(t["net"], (200, 60, 60)) + (220,), width=max(1, int(t["w"] * s)))
for p in D["pads"]:
    if p["layer"] != "B": continue
    for o in p["poly"]:
        if len(o) > 2: dr.polygon([T(q) for q in o], fill=col(p["net"], (190, 70, 70)) + (255,))
for v in D["vias"]:
    cx, cy = T((v["x"], v["y"])); r = v["d"] / 2 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col(v["net"], (220, 220, 220)) + (255,), outline=(255, 255, 255))
for t in extra.get("tracks", []):
    c = col(t["net"], (255, 255, 255)) if "net" in t else (255, 255, 255)
    dr.line([T(t["a"]), T(t["b"])], fill=c + (255,), width=max(1, int(t["w"] * s)))
for v in extra.get("vias", []):
    cx, cy = T((v["x"], v["y"])); r = v["d"] / 2 * s
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255), outline=(0, 0, 0))
im.save(sys.argv[2]); print(W, H)
