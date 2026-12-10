"""JLCPCB placement (CPL) rotations and origins from JLC's own footprints. KiCad's Python.

JLC places each part with *its* footprint (the EasyEDA one behind the LCSC number), not ours. Its zero
orientation and origin often differ from KiCad's, and on the bottom side JLC reads the angle differently.
Worked out on the Chess tiles (2026-12-06) and checked against JLC's placement preview, part by part:

  top side:     R = (theta + alpha) mod 360
  bottom side:  R = (180 - theta + alpha) mod 360    (JLC: counter-clockwise as seen from below)
  position:     JLC's footprint origin, which can sit off ours (here the side-LED: 0.56 mm)

theta is KiCad's footprint orientation (GetOrientationDegrees), alpha the rotation that turns JLC's
footprint into ours (both seen from the top, counter-clockwise), and the position is in the Gerber frame
(x, -y), as in the CPL.

  fit    board.kicad_pcb jlc_footprints.json out.json [--parts jlc_parts.json]
         For every placed footprint with an LCSC number, fit JLC's footprint to ours: alpha from the
         pads matched by number, the origin from the centres of the two pad patterns. Writes
         {LCSC: {footprint, alpha, origin [x, y] mm in the library footprint's own frame (y down), ...}}.
  check  board.kicad_pcb jlc_footprints.json cpl.csv [--parts jlc_parts.json]
         Places JLC's footprints the way JLC reads the CPL and flags every part whose pads land more
         than 0.4 mm from ours. Right parts show 0.0-0.3 mm (JLC's pads differ a little from KiCad's);
         a wrong angle shows as 0.6 mm (a swapped 0402) up to several mm. Use it on every CPL you hand over.

jlc_footprints.json holds JLC's pad centres per LCSC number: {"C1525": {"package": "C0402", "pads":
[["1", x, y], ...]}} in mm from JLC's origin, y down. Fetch them with tools/jlc_search.js (`eefp`), on
https://easyeda.com in the browser (scripted requests to easyeda.com are refused).
--parts: a value+footprint -> LCSC table for footprints with no LCSC field (Chess: tools/jlc_parts.json).
"""
import csv, json, math, os, sys
import pcbnew

T = pcbnew.ToMM


def rot(p, a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def bbox_centre(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


def lcsc_of(f, parts):
    if f.HasFieldByName("LCSC") and f.GetFieldText("LCSC"):
        return f.GetFieldText("LCSC")
    return parts.get((f.GetValue(), f.GetFPID().GetUniStringLibItemName()), "")


def load_parts(argv):
    if "--parts" not in argv:
        return {}
    d = json.load(open(argv[argv.index("--parts") + 1], encoding="utf-8"))
    return {(p["value"], p["footprint"]): p["lcsc"] for p in d["parts"]}


def placed(b):
    for f in b.GetFootprints():
        if not (f.IsExcludedFromBOM() or f.IsExcludedFromPosFiles() or f.IsDNP()):
            yield f


def local_pads(f):
    """Copper pads in the library footprint's own frame (mm, y down): [(number, x, y)]."""
    out = []
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            continue
        r = p.GetFPRelativePosition()
        x, y = T(r.x), T(r.y)
        out.append((p.GetNumber(), x, -y if f.IsFlipped() else y))     # undo the flip (KiCad mirrors y)
    return out


def local_to_board(f, x, y):
    """A point in the library footprint's frame (mm, y down) -> board mm (KiCad frame)."""
    if f.IsFlipped():
        y = -y
    t = math.radians(f.GetOrientationDegrees())
    p = f.GetPosition()
    return T(p.x) + x * math.cos(t) + y * math.sin(t), T(p.y) - x * math.sin(t) + y * math.cos(t)


def fit_one(ee_pads, kc_pads):
    """alpha (deg) turning JLC's footprint into ours, JLC's origin in our frame (mm, y down), rms (mm)."""
    count = lambda L: {n: sum(1 for m, *_ in L if m == n) for n, *_ in L}
    ce, ck = count(ee_pads), count(kc_pads)
    e = {n: (x, -y) for n, x, y in ee_pads if n and ce[n] == 1}            # y up from here on
    k = {n: (x, -y) for n, x, y in kc_pads if n and ck[n] == 1}
    common = [n for n in e if n in k]
    if len(common) < 2:
        return None
    best = None
    for a in range(360):
        r = {n: rot(e[n], a) for n in common}
        dx = sum(k[n][0] - r[n][0] for n in common) / len(common)
        dy = sum(k[n][1] - r[n][1] for n in common) / len(common)
        err = sum((k[n][0] - r[n][0] - dx) ** 2 + (k[n][1] - r[n][1] - dy) ** 2 for n in common)
        if best is None or err < best[1] - 1e-9:
            best = (a, err)
    a = best[0]
    # origin: line up the centres of the two whole pad patterns (numbered or not: tabs, dummy leads)
    ec = rot(bbox_centre([(x, -y) for _, x, y in ee_pads]), a)
    kc = bbox_centre([(x, -y) for _, x, y in kc_pads])
    ox, oy = kc[0] - ec[0], kc[1] - ec[1]
    rms = math.sqrt(sum((k[n][0] - rot(e[n], a)[0] - ox) ** 2 + (k[n][1] - rot(e[n], a)[1] - oy) ** 2
                        for n in common) / len(common))
    return a, (round(ox, 4), round(-oy, 4)), round(rms, 4), len(common)


def cmd_fit(board, eefile, out, parts):
    b = pcbnew.LoadBoard(board)
    ee = json.load(open(eefile, encoding="utf-8"))
    table, missing = {}, set()
    for f in placed(b):
        c = lcsc_of(f, parts)
        fp = f.GetFPID().GetUniStringLibItemName()
        if c not in ee:
            missing.add((c, fp))
            continue
        r = fit_one([tuple(p[:3]) for p in ee[c]["pads"]], local_pads(f))
        if r is None:
            missing.add((c, fp + " (no pads to match)"))
            continue
        a, o, rms, n = r
        e = table.setdefault(c, {"footprint": fp, "jlc_package": ee[c].get("package", ""), "alpha": a,
                                 "origin": list(o), "rms": rms, "pads_matched": n})
        if e["footprint"] != fp or e["alpha"] != a or max(abs(e["origin"][i] - o[i]) for i in (0, 1)) > 0.01:
            print(f"WARNING {f.GetReference()} {c}: {fp} alpha {a} origin {o} differs from {e}")
    json.dump(dict(sorted(table.items())), open(out, "w", encoding="utf-8"), indent=1)
    for c, e in sorted(table.items()):
        print(f"{c:<11} {e['footprint']:<42} alpha {e['alpha']:>3}  origin {e['origin'][0]:+.3f},{e['origin'][1]:+.3f}"
              f"  rms {e['rms']:.3f} on {e['pads_matched']} pads  ({e['jlc_package']})")
    for c, fp in sorted(missing):
        print(f"NO JLC FOOTPRINT: {c or '(no LCSC)'} {fp}")


def cmd_check(board, eefile, cplfile, parts, skip=(), tol=0.4):
    b = pcbnew.LoadBoard(board)
    ee = json.load(open(eefile, encoding="utf-8"))
    cpl = {r["Designator"]: r for r in csv.DictReader(open(cplfile, encoding="utf-8"))}
    worst, rows = 0.0, []
    for f in placed(b):
        ref = f.GetReference()
        if ref in skip:
            continue
        c = lcsc_of(f, parts)
        if ref not in cpl:
            rows.append((ref, c, "NOT IN CPL", 0))
            continue
        if c not in ee:
            rows.append((ref, c, "no JLC footprint to check", 0))
            continue
        r = cpl[ref]
        X, Y, R = float(r["Mid X"].rstrip("m")), float(r["Mid Y"].rstrip("m")), float(r["Rotation"])
        bottom = r["Layer"].lower().startswith("b")
        ours = {}
        for p in f.Pads():
            if p.GetNumber():
                ours.setdefault(p.GetNumber(), []).append((T(p.GetPosition().x), -T(p.GetPosition().y)))
        errs = []
        for n, x, y in [tuple(p[:3]) for p in ee[c]["pads"]]:
            if n not in ours or len(ours[n]) != 1:
                continue
            if bottom:                      # JLC: counter-clockwise as seen from below
                u, v = rot((x, -y), R)
                gx, gy = X - u, Y + v
            else:
                u, v = rot((x, -y), R)
                gx, gy = X + u, Y + v
            ox, oy = ours[n][0]
            errs.append(math.hypot(gx - ox, gy - oy))
        e = max(errs) if errs else float("nan")
        worst = max(worst, e) if errs else worst
        rows.append((ref, c, "max pad error", e))
    bad = [r for r in rows if r[2] != "max pad error" or r[3] > tol]
    for r in bad:
        print(f"  {r[0]:<8} {r[1]:<11} {r[2]} {r[3]:.2f} mm" if r[2] == "max pad error" else f"  {r[0]:<8} {r[1]:<11} {r[2]}")
    n_ok = sum(1 for r in rows if r[2] == "max pad error" and r[3] <= tol)
    print(f"{os.path.basename(cplfile)}: {n_ok} parts land on their pads (each pad within {tol} mm), "
          f"{len(bad)} to look at; worst {worst:.3f} mm")
    return len(bad)


if __name__ == "__main__":
    a = sys.argv[1:]
    parts = load_parts(a)
    if a and a[0] == "fit" and len(a) >= 4:
        cmd_fit(a[1], a[2], a[3], parts)
    elif a and a[0] == "check" and len(a) >= 4:
        sys.exit(1 if cmd_check(a[1], a[2], a[3], parts) else 0)
    else:
        print(__doc__)
