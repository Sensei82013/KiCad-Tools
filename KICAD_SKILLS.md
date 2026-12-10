# KiCad skills (shared by every project under Projects/)

How agents drive KiCad 9 on this machine, and what has been learned the hard
way, in any project. Start at `README.md` in this folder. Project-specific
KiCad notes are in `projects/<Project Name>/NOTES.md`; shared scripts in `tools/`.

**Keep it current:** when you learn a general KiCad quirk in any project, add it
here in the same turn, so every project's agents get it.

---

## 1. Where things are

| What | Path |
|---|---|
| KiCad's Python (has `pcbnew`) | `C:\Program Files\KiCad\9.0\bin\python.exe` |
| Command-line tool | `C:\Program Files\KiCad\9.0\bin\kicad-cli.exe` |
| Stock symbols / footprints | `C:\Program Files\KiCad\9.0\share\kicad\symbols\`, `...\footprints\*.pretty\` |
| Older install (ignore unless a project needs it) | `C:\Program Files\KiCad\7.0\` |
| Footprint/symbol zip dump | `Projects/footprints.zip` |

- System `python` (3.12, numpy, PIL, matplotlib; no shapely) has **no
  `pcbnew`**. Use KiCad's Python for anything that imports it; plain Python for
  geometry, plotting, JSON and `.kicad_sch` text work.
- **No KiCad GUI automation.** Boards are edited by scripts and checked with
  `kicad-cli`; the user does GUI work (Update PCB from Schematic, gerber export).
- Git Bash quirk: `$TEMP` is a Windows path (`C:\Users\...`). Convert it before
  building paths in bash: `S="$(cygpath -u "$TEMP")/..."`, or unquoted
  backslashes vanish and files land somewhere unexpected.
- No PDF/SVG rasteriser is installed; the Read tool opens PNGs. Datasheets:
  `pdftotext -layout in.pdf out.txt` (Git Bash); pin tables survive, figures don't.

## 2. Ground rules (every project)

- **Boards the user has edited in KiCad are theirs.** Scripts only add or change
  specific items, on a copy:
  1. copy the real file to the scratchpad (or a `_staging/` folder), work there;
  2. verify (refill, DRC, parity, ERC, renders);
  3. check KiCad is closed (`~<name>.kicad_pcb.lck` / `.kicad_sch.lck` absent)
     and the real file's timestamp hasn't changed since you copied it;
  4. back up as `<name>.before-<what>-<YYYYMMDD-HHMMSS>.kicad_pcb` (or `.kicad_sch`);
  5. copy the result over the real file and re-run the checks on it.
  A **stale `.lck`** (KiCad crashed or the folder was copied) also exists; if its
  date is old and KiCad isn't running, ask the user before ignoring it.
- **Library tables pointing at Downloads rot.** Vendor libraries added to the
  *global* tables from `C:/Users/.../Downloads/...` vanish when Downloads is
  cleaned, giving dozens of `lib_footprint_issues`, `footprint_link_issues` and
  `lib_symbol_issues`. Fix: copy the vendor parts into the project and add a
  **project** `fp-lib-table` / `sym-lib-table` with the same nicknames and
  `${KIPRJMOD}/...` URIs; project entries win over global ones. Never edit the
  user's global tables.
- Footprints are embedded in the `.kicad_pcb`, so missing libraries don't break
  fabrication output, only checks and "Update from library".
- Git Bash rewrites arguments that start with `/` into Windows paths (`/HB_VB` →
  `C:/Program Files/Git/HB_VB`). Prefix with `MSYS_NO_PATHCONV=1` when passing
  KiCad net names.
- KiCad Python run with output piped to `grep` can look hung (buffered): use
  `python -u` and redirect to a file, with `timeout`.
- **Copying a project elsewhere breaks relative library paths.** If the project
  has its own `fp-lib-table`/`sym-lib-table` with `${KIPRJMOD}` entries, copy
  those too, or DRC/ERC on the copy shows many false `lib_footprint_issues` /
  `footprint_link_issues` / `lib_symbol_issues`. Compare like with like.
- Ask before downloading datasheets/STEP files; agents never order parts.
- Never leave board and schematic disagreeing: the user's next "Update PCB from
  Schematic" would revert the board. Check `--schematic-parity`.
- After every board change: refill zones, DRC, render top and bottom, look at
  the PNGs.

## 3. Checking and rendering

```powershell
$cli = "C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
& $cli pcb drc --schematic-parity --severity-all --format json -o drc.json board.kicad_pcb
& $cli sch erc --severity-all --format json -o erc.json root.kicad_sch
& $cli sch export netlist --format kicadsexpr -o out.net root.kicad_sch
& $cli sch export pdf -o schematic.pdf root.kicad_sch
& $cli pcb render --side top    -w 1600 -h 1600 -o top.png    board.kicad_pcb | Select-Object -Last 1
& $cli pcb render --side bottom -w 1600 -h 1600 -o bottom.png board.kicad_pcb | Select-Object -Last 1
& $cli sym export svg -o outdir -s SYMBOLNAME lib.kicad_sym     # proves a symbol parses
```

- **Refill zones before DRC.** DRC reads the saved fill; stale fills give false
  clearance errors and hide new islands. Refill in its own process:
  `pcbnew.ZONE_FILLER(b).Fill(b.Zones())` on a freshly loaded board, then save.
- **Judge a change by a diff against a refilled baseline**, not raw counts: list
  only new violations and the per-net change in unconnected items.
- DRC JSON: `violations[].type/severity/items[].description`,
  `unconnected_items[]` (one entry per missing link between islands; pairings can
  change without anything breaking, so count per net), `schematic_parity[]`.
  ERC JSON: `sheets[].violations[]`. KiCad 9's unconnected pairs are sometimes
  paired oddly: trust the count.
- `pcb render` prints ~150 progress lines: pipe to `Select-Object -Last 1`. The
  bottom render is mirrored. A leading `-` in `--rotate` is read as an option
  (write `305`, not `-55`). A good iso view: `--perspective --rotate "310,0,335" --zoom 0.85
  --quality high`. Renders resolve `${KIPRJMOD}` from the board's own folder: render a scratch
  copy next to a copy of the project's model folder, or 3D models go missing.
- "duplicate image handler" lines from KiCad's Python are noise; `grep -v` them.
- Stock footprint courtyards are bigger than the body.

## 4. pcbnew recipes (KiCad 9 API)

Units are nanometres: `pcbnew.FromMM`, `pcbnew.ToMM`. Y points down.

Bottom-side parts: set position / orientation as seen from the top, `b.Add(f)`, THEN `f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)`.
Flipping a footprint that is not on a board yet crashes KiCad's python (exit 139, no message).

Board colours (solder mask / silkscreen, used by renders): `BOARD_STACKUP` is not wrapped in KiCad 9's python (`GetStackupDescriptor()`
returns a bare SwigPyObject). Write a `(stackup ...)` block (layers F.SilkS .. B.SilkS with `(color "Blue")` etc., `copper_finish`,
`dielectric_constraints`) right after `	(setup
` in the saved file; later LoadBoard / SaveBoard keep it. Example: end of
`projects/Voltage DAQ/scripts/vdaq_board.py`. The fab colour is still chosen on the JLCPCB order form. A left-right flip leaves a part rotated
90 / 270 deg with its pads where they were.

```python
import pcbnew
b = pcbnew.LoadBoard(path)                 # or pcbnew.BOARD()
MM = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
net = b.FindNet("GND")                     # None if missing
t = pcbnew.PCB_TRACK(b); t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2))
t.SetWidth(MM(0.25)); t.SetLayer(pcbnew.B_Cu); t.SetNet(net); b.Add(t)
v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(x, y))
v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(0.3))
try:    v.SetWidth(pcbnew.F_Cu, MM(0.6))   # KiCad 9: per-layer padstack
except TypeError: v.SetWidth(MM(0.6))
v.SetNet(net); b.Add(v)
fp = b.FindFootprintByReference("U4")
for p in fp.Pads(): print(p.GetNumber(), p.GetNetname(), p.GetPosition())
b.Save(out_path)
```

- Design settings: `ds = b.GetDesignSettings()`; `ds.m_MinClearance`,
  `ds.m_TrackMinWidth`, `ds.m_CopperEdgeClearance`; net classes via
  `ds.m_NetSettings`.
- Footprint from a library: `pcbnew.FootprintLoad(pretty_dir, name)`, then
  `SetFPID(LIB_ID(lib, name))`. Load library footprints **before** removing
  anything from the board in that process. Load afresh for every instance:
  copies of one loaded footprint share UUIDs.
- Bottom side: `b.Add(fp)` **first**, then `fp.SetLayerAndFlip(pcbnew.B_Cu)`,
  then position/orientation, then pad nets. Flipping a footprint not on a board
  crashes Python with no traceback (exit -1073741819). A script that prints
  nothing and exits has crashed: run it directly and print the exit code.
- Copy a footprint between boards: `f2 = pcbnew.FOOTPRINT(f_src)`,
  `target.Add(f2)`, set position, re-assign every pad's net.
- **One process per destructive pass.** After `b.Remove(...)` (footprints,
  zones, tracks) KiCad's Python gives broken SWIG proxies
  (`'SwigPyObject' object has no attribute ...`) for the rest of the process.
  Collect everything to remove in one pass, remove at the end, save, and start a
  new process for the next pass. Same after `ImportSpecctraSES`, and after
  `footprint.Remove(graphic)` (dropping a silk ring): even `fp.Reference()` and
  `shape.GetCenter()` come back bare. `FindFootprintByReference` can return a bare
  proxy too: take `ALL = list(b.GetFootprints())` first and look refs up in it.
- **Zones crash easily.** `zone.SetOutline(new)` + save segfaults (exit 139), so
  does removing a zone and saving after adding others. Build the shape in a
  separate `SHAPE_POLY_SET`, then copy points into the zone's own outline
  (`o = z.Outline(); o.RemoveAllContours(); o.NewOutline(); o.Append(x, y)`).
  Reshape zones instead of deleting them.
- Fill data: `z.GetFilledPolysList(layer)` → `OutlineCount()`, `Outline(i)`,
  `HoleCount(i)`; `SHAPE_POLY_SET.Contains(pt)` respects holes. A pad joined by
  thermal spokes does **not** have its centre inside the fill: test points on the
  pad outline grown ~0.05 mm (`p.TransformShapeToPolygon(sp, layer, grow, maxErr, pcbnew.ERROR_OUTSIDE)`).
- **A via under a pad takes the pad's net** after save/load. Keep free vias off
  pads.
- Page size and stackup aren't in the API: edit the saved text, then reload and
  re-save through KiCad.
- Linked footprints (from "Update PCB from Schematic") have a non-empty
  `fp.GetPath().AsString()`. "Update PCB from Schematic" throws away unlinked
  script-placed footprints.
- **Footprint paths must name symbol UUIDs that exist.** If a scripted schematic was
  regenerated with new symbol UUIDs, `kicad-cli` parity can still say 0 (it falls back
  to references), but the GUI's Update PCB from Schematic adds a **second copy** of
  each such part, parked off the board, and unlinks the routed one. After any schematic
  regeneration, check every footprint path against the schematic and fix `fp.SetPath()`
  on the board.
- SWIG: compare items by `m_Uuid.AsString()`, not `is`.
- **`GetStart()`, `GetEnd()`, `GetPosition()` hand back the item's own point, not a
  copy.** `s, e = t.GetStart(), t.GetEnd(); t.SetEnd(q)` changes `e` too, so a second
  track built "from s to the old e" ends at `q` and silently bridges the gap (found
  splitting a track round a bead, 2026-12-05). Copy first: `pcbnew.VECTOR2I(p.x, p.y)`.
- **`pcbnew.PCB_TRACK(t)` / `PCB_VIA(v)` copies keep the source's UUID.** Anything keyed
  by `m_Uuid` (union-find over connectivity) then merges the two. Build new items with
  `PCB_TRACK(b)` / `PCB_VIA(b)` and set layer, width, drill and net by hand.
- Rotating a footprint doesn't move its own zones' bounding boxes: use its pads,
  not a footprint zone, to find which way a part faces.

## 5. Schematics from scripts

No Python API: a `.kicad_sch` is S-expression text.

- Edit with a parser that respects bracket nesting, never a line-based cut.
- Labels instead of wires: a label exactly on each pin end, `(x + pin_x, y - pin_y)`
  at rotation 0 (library Y up, sheet Y down). Global labels for shared nets,
  local labels inside a sheet (net name `/Sheet/NET`).
- Unused pins get `(no_connect ...)`; KiCad names that net
  `unconnected-(REF-PINNAME-PadN)` (no pin name if it is empty, `~` or just the
  number: `unconnected-(L1-Pad2)`). Board pads must use the same name.
- Every symbol used must be in the sheet's `(lib_symbols ...)` as
  `Library:Symbol`; one that `extends` another must be flattened.
- Supply nets with no power-output pin need `power:PWR_FLAG`, or ERC reports
  `power_pin_not_driven`.
- Deterministic `uuid.uuid5` and the 2.54 mm grid. Count brackets in
  hand-written label blocks.
- **Editing a user's schematic by script** (Musical Flyback, 2026-12-01): make
  surgical text edits (remove a wire block found by its end points, insert labels
  and short stub wires before `(sheet_instances`), never re-serialise the whole
  file. Rewire with **local labels** on pin ends (a stub wire + label keeps the
  text readable) rather than moving wires. Prove it: export the netlist before
  and after and diff per pin (`tools/netdiff.py`); only the intended pins may
  change.
- **Anything touching a pin's end point connects to it**: a power symbol (GND)
  dropped on a pin end silently ties that pin to the rail, with no wire drawn.
  When a pin is on an unexpected net, check other symbols' pin ends at the same
  point (`tools/schmap.py` lists every pin end), not just wires.
- A wire end landing on the middle of another wire also connects (T-joint).
- Pin numbers must match footprint pad names exactly (`1/2/3` vs `S/T/R`); a
  mismatch gives parity `net_conflict` "No pad found for pin". Fix the symbol's
  pin numbers (embedded copy in the sheet's `lib_symbols`, the instance's
  `(pin "...")` entries, and the library file) or the footprint, matching by
  pad position against the vendor drawing.
- Power symbol rails fed only by a connector or a regulator with passive pins need
  a `PWR_FLAG`; a reference output typed `power_in` in a vendor symbol (e.g.
  SG3525 VREF) should be retyped `power_out` in both the sheet and the library.

## 6. Routing by script (lessons)

- There is **no command-line autorouter**. Options: (a) the grid A* router
  `tools/astar_route.py` (KiCad's Python, job-file driven, 2 layers, 45° moves,
  vias; its docstring lists every job key; some keys such as `octagon_walls` are
  from Chess and can be left out); (b) Freerouting via
  `pcbnew.ExportSpecctraDSN(b, dsn)` → Freerouting → `pcbnew.ImportSpecctraSES(b, ses)`.
  Freerouting 2.5.0 + portable Java 25 are installed under
  `Chess/Chess Board/tools/vendor/` (see `projects/Chess/NOTES.md`, `route_nfc_test.py`).
  Save after SES import and continue in a new process.
- **Freerouting recipe that worked first time** (Musical Flyback, 2026-12-01: 131
  connections, 27 s, then DRC 0 errors):
  1. put widths/clearances in **net classes** in the `.kicad_pro`
     (`net_settings.classes` + `netclass_patterns`); the DSN export carries them, so
     power nets come out wide without post-processing;
  2. `tools/freeroute.py export board.kicad_pcb board.dsn` (board next to its `.kicad_pro`);
  3. `java -Djava.awt.headless=true -jar freerouting-2.5.0.jar --gui.enabled=false -de board.dsn -do board.ses -mp 40`
     (run in the background; Java and the jar are in `Chess/Chess Board/tools/vendor/`);
  4. `tools/freeroute.py import board.kicad_pcb board.ses routed.kicad_pcb` (new process);
  5. pours **after** routing (`tools/gnd_pours.py`), refill, DRC. Let the router route GND
     as traces too (guarantees connectivity); the pours then add the plane.
  Freerouting's own "N violations" count used its spacing model; KiCad's DRC found none.
- **HOUSE RULE (user, 2026-12-01; changed from 2 mm to 1 mm on 2026-12-03): every copper plane /
  zone (power and GND pours alike) stays ≥ 1 mm from every board edge, internal slots, notches and
  cut-outs included.** Enforce it with a custom DRC rule in the project's `<project>.kicad_dru`
  (next to the `.kicad_pro`; create it if missing):

  ```
  (version 1)
  (rule "Planes 1 mm from every board edge"
  	(condition "A.Type == 'Zone'")
  	(constraint edge_clearance (min 1mm)))
  ```

  Boards made under the old 2 mm rule (Musical Flyback, Chess) keep 2 mm until someone changes
  their `.kicad_dru`. KiCad's zone filler honours it, including `pcbnew.ZONE_FILLER` from Python
  (verified: pour fills end at exactly the rule distance from the rim), and DRC checks it. Tracks and pads keep the
  normal board copper-to-edge clearance. **Route planes so they stay whole with the rule
  applied**: keep a plane ≥ ~4 mm from slots so it doesn't pinch to a thin neck or split.
  After every refill, count fill pieces per power zone (`z.GetFilledPolysList(layer).OutlineCount()`
  must be 1) and look at a fill plot.
- **Plane corners: 90° vs 45°.** For power planes at kHz–low-MHz switching (edges of tens of
  ns), a 90° corner in copper does nothing electrically: the "right-angle reflection"
  effect only matters at multi-GHz edge rates, and modern etching has no acid-trap problem
  with 90°. What matters is width (current density), short loops, no narrow necks, no
  **acute** (< 90°) notches, and keeping planes away from edges and slots. 45° chamfers are a
  tidy look, not a performance need. KiCad can chamfer or fillet a zone's corners for
  you (`zone.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.SMOOTHING_CHAMFER)`,
  `SetCornerRadius(...)`).
- **High-current pads on a plane: solid, not thermal.** A thermal-relief pad hangs on four
  spokes (~0.5 mm each). Set the bridge FET source, bulk-cap GND pins, DC-block cap and
  supply-jack GND to `ZONE_CONNECTION_FULL`. Leave thermals on small parts (easier soldering).
- A narrow strip of pour between a plane and the board edge can become a GND island holding only
  an SMD pad (a test point): the stitching grid skips narrow strips, so add vias there by hand.
- **Power planes first, then signals** (Musical Flyback round board, 2026-12-01, worked first time once
  the traps below were known):
  1. draw F.Cu zones per high-current net (priority above the GND pour; solid pad connection),
     B.Cu solid GND, F.Cu GND pour at priority 0 (`tools/gnd_pours.py` or the project script);
  2. refill, then `tools/stitch_vias.py` (GND vias on a grid where both layers are GND), refill;
  3. export DSN, `tools/dsn_only_nets.py` to keep only the power nets, Freerouting, import, refill;
  4. signals later the same way with the remaining nets.
  KiCad's DSN export **includes filled zones as `(plane ...)`**, so Freerouting connects to planes and
  keeps other nets clear of them.
  Traps: a zone outline that **crosses itself** doesn't fill (build complex shapes from overlapping
  rectangles merged with `SHAPE_POLY_SET.BooleanAdd` + `Simplify`, assert one outline); **overlapping
  zones of the same net and priority** are a DRC error (`zones_intersect`) and don't join, so merge
  them into one zone; zones that only **touch** don't connect, so overlap them; an SMD GND pad
  surrounded by a power plane needs its own short track + via; a trace from the autorouter **across**
  a plane splits the plane (check zones for islands: DRC lists "Zone X ↔ Zone X" unconnected). Move
  the pad into the plane or route it round instead.
- **Preferred router: `tools/grid_router.py` (2026-12-02), not Freerouting, for small 2-layer boards.**
  Freerouting completes everything but its tracks wander (loops round parts, 30–40 % longer nets,
  lots of B.Cu), and its optimizer did nothing on our boards. The grid router is a per-connection A*
  on a 0.25 mm grid with 8 directions, turn penalties (45° cheap, 90° dearer, 135° forbidden), B.Cu
  cost ×3 and a via cost. Each net grows a tree from its plane (or one pad) to every pad, nearest
  pad first. The result is short, straight 0/45/90° traces that read as deliberate, routed in
  ~35 s for ~40 nets. How to use it:
  - Order: planes first (refilled), then route every non-GND net, then refill, `stitch_vias.py`,
    `gnd_island_fix.py` twice, DRC. See `projects/Musical Flyback/scripts/route_round_pipeline.sh`.
  - Lessons built into it: use the LARGEST class clearance for all obstacles, plus a grid margin
    (each class only knowing its own clearance gave via-to-track errors); snap a path that ends on
    a pad to the pad centre, and one that ends on a track onto that track (grid cells sit up to half
    a cell outside real copper, so ends were left unconnected); only accept plane cells ≥ 2 cells
    inside the fill as goals; treat footprint keep-out rule areas (e.g. under an inductor) as walls.
  - A pad it can't reach at the class width: rerun `--only NET --width 0.5` (it continues from the
    net's existing tracks). Via cost 12 cells was the sweet spot here: 40 cut vias from 31 to 13 but
    added 260 mm of track and failed a net.
  - `gnd_island_fix.py` now checks the pad-to-via track path too: a straight GND stub once crossed
    another net's trace.
- **45° aesthetic on planes:** draw plane diagonals as exact 45° bands (lines x ± y = const) and set
  `zone.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.SMOOTHING_CHAMFER)` + `SetCornerRadius(1.5 mm)`
  on every power zone.
- **Signal pass after the planes (Freerouting) — what actually works** (Musical Flyback round
  board, 2026-12-01):
  - **Freerouting does NOT treat another net's plane as an obstacle**: it ran signals straight
    through the +24V / 24Vbus / switch-node planes and split them. Turn every power plane into a
    keep-out in the DSN (`tools/dsn_prepare.py --plane-keepout NETS`), drop the GND pour planes
    (`--drop-planes GND`), and add keep-outs over internal cut-outs (done by the same tool).
  - Hidden nets' pads only get the default clearance in the router, not their class's: raise
    every clearance to the largest class value (`--min-clearance 0.3`).
  - Make B.Cu expensive with a rules file (`-dr out.rules`, written by `dsn_prepare.py`, B.Cu
    cost 4×): signals stayed 80 % on F.Cu and the bottom GND plane stayed one piece.
  - **Even with pins hidden, Freerouting "completes" nets whose existing vias/tracks look
    unconnected** once their planes are gone: it added 177 GND tracks joining the stitching vias.
    And `ImportSpecctraSES` rebuilds all routing, so earlier tracks can come back re-split.
    Fix: `tools/ses_cleanup.py before.pcb imported.pcb out.pcb ROUTED_NETS` copies only the
    routed nets' tracks/vias onto the untouched pre-pass board. Don't try to match by geometry.
  - Then refill and run `tools/gnd_island_fix.py` (twice): vias for F.Cu GND pieces with no
    via, track + via for stranded SMD GND pads (it looks past the thermal gap, skips pads that
    already have a track, and treats pads in pieces too small for a via as stranded),
    `--solid REF.PAD` for starved thermals.
  - Clean-up of `via_dangling` / `track_dangling`: remove only the listed via and the < 0.3 mm stub
    that ends exactly on it, then re-check. A broader "remove tracks touching the dangling point"
    pass also caught real tracks (it matched on track bodies) and broke a connection. Always
    re-check unconnected after every deletion, and keep a copy to revert to.
- **Removing internal cut-outs from a board:** delete their Edge.Cuts shapes by geometry (e.g.
  crescent arcs by radius and centre), refill, run `stitch_vias.py` again for the freed area, then
  `gnd_island_fix.py` and DRC.
- `starved_thermal` on a GND pad that a pour reaches with too few spokes: set that pad's
  zone connection to solid (`pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)`).
- A footprint with its own Edge.Cuts lines (KiCad's `Jack_3.5mm_CUI_SJ1-3523N_Horizontal`
  has the board-edge notch) gives `invalid_outline` until it sits on the board edge and the
  board outline meets its lines exactly: replace the outline rectangle by segments that end
  at the footprint's open line ends (`projects/Musical Flyback/scripts/place_revb.py`).
- **Round boards** (Musical Flyback, 2026-12-01): place in polar terms (centre, radius,
  angle) from a script; containment = every courtyard corner within R − margin. A full
  `gr_circle` can't be combined with a footprint's own Edge.Cuts lines (an edge jack): put
  the footprint so its two open line ends lie on the circle (chord: offset =
  √(R² − half-width²) − line y), then draw **one arc** from one end round to the other
  (`PCB_SHAPE` `SHAPE_T_ARC`, `SetArcGeometry(start, mid, end)`). Test points on a ring:
  check spacing by angle, not by axis-aligned bounding boxes, which grow ~40 % at 45°.
- **Board cut-outs (slots, notches) by script:** build an obstacle `SHAPE_POLY_SET` from
  every courtyard + pad (`TransformShapeToPolygon`), `Inflate` it by the clearance, and test
  sample points of each candidate cut with `Contains`. **Footprints without a courtyard**
  (some vendor footprints) must fall back to `GetBoundingBox(False, False)`, or parts get
  placed on top of them and DRC (`courtyards_overlap`) won't notice. Internal slots are closed
  Edge.Cuts shapes (two concentric arcs + two semicircular caps for a crescent); rim notches
  are spliced into the outline (arc to wall, wall, bottom, wall, arc). Plot the free-space
  map first (green/red PNG) to see where cuts can go; put cuts where FR4 does nothing and keep
  ground-return and routing corridors solid. When placing parts one after another by search,
  add each placed courtyard to the obstacle set, or two of them can land on the same spot.
- **Copying a project to a new folder:** keep the same base name. Schematic symbol
  instances are stored under `(instances (project "<name>" ...))`, so a renamed project shows
  `R?`-style references until the sheet is edited. Rewrite `${KIPRJMOD}` library paths
  in the copied `fp-lib-table`/`sym-lib-table`, and check global-table entries that also
  use `${KIPRJMOD}` (they break in the new folder: add them to the project table).
- **Mounting holes house style** (user, 2026-12-01): plated M4 with a copper ring, like the
  Thermocouple Logger (`MountingHole:MountingHole_4.3mm_M4_DIN965_Pad`, 4.3 drill / 7.5 pad)
  or the Chess tiles (own-library M4, 4.5 drill / 9 pad), not bare M3 NPTH holes.
- Swapping a footprint can break parity on attributes: KiCad's stock mounting-hole
  footprints are "exclude from BOM" while a `Mechanical:MountingHole` symbol may be
  `in_bom yes` → parity "'Exclude from bill of materials' settings differ". Match the flag
  (`fp.SetExcludedFromBOM(...)`); `tools/sync_board_to_netlist.py` now copies BOM/pos/DNP flags.
- `pcbnew.LoadBoard` returns `None` for a file not ending in `.kicad_pcb` (e.g. `x.kicad_pcb.tmp`).
- **Ground first.** Plan pours and their connectivity before signal routing;
  any gap under (2 × zone clearance + min thickness) doesn't fill, so a route
  can strand a pad on a pour island. After every routing step, refill and check
  the unconnected count dropped by exactly the links added.
- Fix islands in this order: stitching vias where an island overlaps the main
  fill on the other layer; short GND traces; widen a neck.
- A long trace across a pour on the only ground layer cuts it in two: keep long
  runs on one layer so the other stays a connected plane.
- Router targets on exact-clearance pads: end one free grid cell early and snap
  onto the pad centreline; 0.02–0.06 mm margin keeps DRC clean.
- Job order matters; try several orders.
- A via within (via radius + zone clearance) of a pad's thermal spoke removes
  that spoke (`starved_thermal`).
- NPTH holes and slots count as board edge for `copper_edge_clearance` and silk
  checks.
- Workflow that works: plan routes as data (JSON) in plain Python → apply to a
  board copy with KiCad's Python → refill in a new process → DRC diff vs
  baseline → plot/render → iterate → back up and swap in.
- **HOUSE STYLE: neat routing (user, Chess LED routing, 2026-12-01/02; applies to every
  project).** The user judges routing by how it looks, not only by DRC:
  - group lines that travel together into **parallel bundles at one pitch**, closer together
    rather than spread out; give each run an explicit **lane** (a fixed offset from an outline)
    and keep it;
  - corners are **45°**, and runs **follow the shape next to them** (an octagon's sides, a
    board edge) at a constant distance;
  - **few vias**; to cross a busy street: one via at each end, the long run on the other layer,
    short stubs into the pads;
  - **the same layout repeated everywhere a part repeats**: take the room the user left in
    the ones they routed by hand and copy it to every instance (template stubs per corner,
    one standard part position), and use a niche variant only where copper forces it;
  - no U-turns, hooks or wandering autorouter paths: rebuild those by hand. If the only route
    is a long detour, ask the user rather than apply it.
- **A plane-layer signal run can fence a pocket.** A trace on the ground layer that runs round a
  group of parts (a C-shape) cuts the pour inside it off; a decoupling cap there loses its ground
  with no DRC error except one unconnected item. Give such a cap its own short GND trace and a
  via into the other layer's pour (parallel to its supply trace looks tidy), or put the long run
  on the other layer.
- **Ground connectivity by script** (KiCad 9): `CONNECTIVITY_DATA.GetConnectedItems` won't take
  Python lists. Build clusters yourself: nodes = GND pads, tracks, vias and every fill polygon
  (`zone.GetFilledPolysList(layer)`, one `SHAPE_POLY_SET` per outline with its holes); edges =
  `GetConnectedTracks(item)` / `GetConnectedPads(item)` plus item-touches-fill via
  `fill.Collide(item.GetEffectiveShape(layer), 1000)`; union-find; "main" = the cluster holding
  a known GND pad. To find a stitching spot inside two overlapping fills: shrink both with
  `poly.Inflate(-MM(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01))`, scan the bbox
  overlap at 0.2 mm with `poly.Contains(VECTOR2I)`. **One via per cut-off cluster** joins it as
  a tree edge, so it adds no loop. Chess's `tools/led_route/gconn.py` and `autostitch.py` do this.
- **Router pad terminals end at the pad's position.** For L-shaped or offset pads (an
  SK6812SIDE-A) the drawn stub from that point can cross neighbouring pads: short circuits that
  the router never saw. Draw the stubs yourself (fixed `extra` tracks + vias) and give the
  router `pt:` terminals at the stub ends.
- **Edit boards as plain data.** Read every track and via once into Python lists (coordinates,
  width, layer, net, the SWIG object), mark them keep / modify / delete, add new ones, then apply
  everything in one pass and save. Iterating SWIG collections after `Remove()` breaks, and
  matching endpoints with a 0.02 mm tolerance avoids float misses
  (`Chess Board/tools/led_route/edit.py`).
  Deleting items mid-script: `b.Remove(via)` before later `FindFootprintByReference` / pad lookups
  in the same run gave corrupted SWIG objects (TDAQ B1). Collect the items and `b.Delete(item)` them
  as the last step before `Save`.
- **Escaping a crowded QFP edge: vias under the body.** On an LQFP-48 whose pins are walled in by
  decoupling caps and a crystal, run the pin's stub inward to a via under the package (keep via
  centres inside the pad ring with via-to-pad clearance), then leave on B.Cu. Under-body vias are
  tented by default and solder-safe under a non-exposed-pad package.
- **Nested 45° bundles keep their pitch only if the chamfers grow.** For a bundle of pitch p turning
  a corner, line k needs a chamfer that grows with k; c_k = c0 + 0.293·k (mm) worked for p = 0.5 mm.
  Two parallel 45° runs whose offsets differ by Δ along an axis are only Δ/√2 apart, so check
  diagonal gaps as Δ/√2.
- **Spacing numbers for 0.25/0.2 rules with 0.7/0.3 vias:** via centre to 0.25 track centre ≥ 0.675
  (0.75 to a 0.4 track), via to via ≥ 0.9, track to track ≥ 0.45.
- **Greedy A\* one net at a time boxes the others in.** The first route took the straight lane and
  the next two had no way out. For a small group that must arrive together (an SWD/UART header),
  hand-route them as one nested bundle instead. (`astar_route.py` job files need a `corridor` key.)
- **Line order decides the direction of a via staircase.** Where a group of lines arriving from one side drops
  onto a set of perpendicular lanes on the other layer, each line ends on its own lane, so the via row slopes
  one way only: lines from the west whose top->bottom order matches the lanes' left->right order give a "\"
  row, and lines from the east give a "/". The direction can't be picked freely (TDAQ B1 ADC bus). Explain
  this to the user rather than trying to force it.
- **Match a header's pin order to the bundle, then turn the header.** Along a connector row the signal order is
  fixed (FTSH SWD: 4 SWDIO, 6 SWCLK, 12 NRST, 14 TX, with RX next to TX in the other row). Choose the bundle's
  inside-to-outside order to equal it, and rotate the part (180 deg in TDAQ B1) so the lanes reach the row's vias
  in sequence with no crossings. If the order has to change on the way, hop the lines over on the other layer at
  one spot (F.Cu jogs 1 mm apart, lanes 0.7 apart so every lane clears every via).
- **Silkscreen refdes by script** (TDAQ `scripts/revb_silk.py`): set every visible ref to the
  board's minimum text height (0.8 mm here, below that DRC `text_height`), then for each part
  (fewest free spots first) try spots round its courtyard (above, below, left, right; 0° and 90°;
  gaps 0.15-2.2 mm), rejecting any that hit a pad, via, hole, footprint silk, free text, another
  courtyard (relaxed on the second pass) or come within 0.5 mm of the board outline. 107 refs, 0
  silk warnings. Test-point labels: the TP silk ring is 1.4 mm, so put the label 1.35 mm from the
  pad centre, and hide the TP refdes.
- **Bus lines + tap vias for many identical chips (VDAQ round 12).** When N copies of a chip share a bus, put the bus on
  the other layer as straight lines, one per net, beside the chips' pad column; give every pin a short stub on its own
  pad row to a via on its line. Each chip then uses the same small template (map it through the channel frame, read the
  pad positions from the board), the lines never cross, and per-chip nets (chip selects) share a line position as
  separate segments. Draw each line from its first to its last via (collect the vias per (line, net) while placing taps),
  never as a fixed-length run. Pitch for 0.6/0.3 vias and 0.2 lines: **0.6 mm** = exactly the 0.2 mm rule from a via to the
  neighbouring line (0.65 beside a 0.3 power line). Where two stubs must cross the lines further out, one more via hop at
  the junction is cheaper than any detour.
- **Pin assignment follows the bundles.** With two groups of chips on opposite sides of the MCU, give each its own SPI
  (and SYNC) so each bundle leaves the MCU on its own side; then pick the pins in the order the bundle needs (outer pin =
  outer track). Swap pins rather than cross tracks (and note the firmware consequences).
- **Parallel 45° jogs leaving a 0.5 mm-pitch pin row:** jogs that start at the same x are only 0.5/√2 = 0.35 apart. Start
  each one 0.2 mm further along than its neighbour (or end up at ≥ 0.65 pitch): the diagonals' x−y constants must differ
  by ≥ 0.57 for 0.2/0.2 rules.
- **"Unconnected Zone — Zone" with both items at the same point** is an island of that zone that touches some pads (so
  island removal keeps it) but not the rest of the net; the position is just the zone's first outline corner. Find it by
  listing the fill outlines (`z.GetFilledPolysList(layer).Outline(i)`) and testing which pads / vias / track ends each one
  contains (`Outline(i).PointInside(pos)`). A pocket walled in by stubs plus a board edge (notch) needs a via; check that
  the other layer's zone OUTLINE (not just its fill) reaches the via (`z.Outline().Contains(...)`).
- **One spoke short (`starved_thermal`) where a track has to pass a pour pad:** `pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)`
  in the routing script, if the pad is not hand-soldered.
- **Many nets from one MCU to one header without crossings (VDAQ round 13).** List the destinations west to east, then
  pick each net's via inside / beside the MCU so the lanes leave in that same order; turn them off the lanes as nested
  Ls (the lane that goes furthest turns first, 0.6 mm apart, same 45° chamfer: the diagonals' x+y constants then differ by
  ≥ dx + dy). A net whose pad is on the far side of the others goes *round the outside*: furthest lane, down past the
  header, and back under everything below it. Under an SMD header the bottom layer is free for this. On a 1.27 mm
  two-row header (pads 2.8 long, rows 4.06 apart) the 1.265 mm between the rows takes one 0.2 track on the mid line
  (0.53 clear each side): that is a top-layer way past a pad of another net, e.g. a reset line to a cap on the far side.
- **A new track beside a big pad can cut a pour off.** The pour needs track-to-pad gap ≥ 2 × clearance + min width
  (0.3 + 0.25 + 0.3 = 0.85 here). Check every new run past a crystal / connector pad, or DRC reports "unconnected Zone —
  Zone" at the zone's first corner (see above).
- **Length-matching a pair by script:** measure both nets (`sum(t.GetLength())` over PCB_TRACE_T), then replace the
  shorter net's longest straight segment with a serpentine of n bumps whose amplitude is solved from the difference: a
  bump with 45° chamfers c going out a, up h, back, adds `2a + 4c(√2 − 2)` (c 0.3: 2a − 0.70). Start every bump with an
  explicit point on the line (otherwise the gap between bumps becomes a slanted segment and the match is off), and avoid
  duplicate points (0-length segment = `track_dangling`). Print both lengths after drawing.
- **Pour edge near an HV slit tip: a cove, not a slant or a fillet.** To keep creepage round the end of an isolation slit,
  cut the pour with a concave arc centred on the slit's end centre; its radius is the least that holds creepage (geodesic
  surface-distance field from the HV copper, see VDAQ NOTES round 13) and clearance. It keeps the pour as close as the
  rule allows all the way round, so it both looks rounder and gives more pour than a 45° slant.
- **Reusing a logo from another board:** logos are usually board-only footprints (attr board_only, silk polygons). Copy
  the footprint body out of the source .kicad_pcb as text (sexp parse, drop its `at` / `uuid`, add version / generator) into
  the project's .pretty, then load / place / `Flip` it like any footprint: flipping puts it on B.SilkS mirrored, so it reads
  from the back. Back-side text: `SetMirrored(True)`; with left justification the text runs toward −x from the anchor
  (the reading-left edge is at +x on the board). Check copied connector footprints for back-silk markers in the way.
- **Zones copied from another board through a sheared transform** (per-column offsets) come out ragged. Redraw them in
  the new board's own frame with 45° corners rather than patching the copy.

### Removing items, then editing (2026-12-05)

- In KiCad 9's Python, removing a footprint after track removals in the same process can fail; and after
  removals the rest of a script can hit "'SwigPyObject' object has no attribute ..." errors. Do footprint
  removals in their own process, save, then do the rest in a new one. Generators that strip and redraw
  (e.g. a silk redraw) should save right after the strip; a traceback after that save is harmless, but check
  the saved result (count the drawings against the backup).
- When copying routing between boards that differ, look for copies that landed on another net's identical
  geometry (same layer, same ends): DRC reports them as shorts at the same point.

## 7. Library parts, 3D models and datasheets

- Keep a project library (e.g. `<Project>.pretty`, `<Project>.kicad_sym`,
  `<Project>.3dshapes`) and a separate vendor drop/inbox folder that KiCad never
  points at. Copy stock footprints in keeping their file names.
- Symbols: tab-indented S-expression, header `(version 20241209)`; insert a new
  `(symbol "NAME" …)` before the file's final `)`, then prove it parses with
  `kicad-cli sym export svg`. Pin types that parse: `input`, `output`,
  `tri_state`, `passive`, `power_in`, `power_out`, `unspecified`.
- Ultra Librarian / SnapEDA / Mouser "how-to-import" zips: choose KiCad v6+; they
  hold a `.kicad_sym`, a `.pretty` and a STEP. UL writes `/` as `&slash;` in
  some names, which KiCad rejects: remove it. Rewrite vendor library names and
  `${..._3DMODEL_DIR}` paths to the project library.
- KiCad's 3D model rotation turns the opposite way to the right-hand rule.
- Vias are tented (covered by mask) by default.
- **Stock symbols that `extends` another** (e.g. `TMP117xxDRV` extends `TMP102xxDRL`,
  `STM32G431CBTx` extends `STM32G431C_6-8-B_Tx`) can't be copied alone into a project library:
  flatten them (copy the parent's body, rename its `PARENT_0_1`/`PARENT_1_1` sub-symbols, override
  properties). `projects/Thermocouple_Logger/scripts/make_revb_lib.py` does this with `tools/sexp.py`
  and adds an `LCSC` field; prove it with `kicad-cli sym export svg`, and compare symbol pin numbers
  with the footprint's pads via `pcbnew.FootprintLoad` (a stock `extends` child inherits the parent's
  **pins**, so check them against the part's datasheet: the TMP117 happened to match, the
  footprint's exposed pad 7 has no symbol pin).
- Datasheet pin tables via `pdftotext -layout` come out scrambled (columns interleave); read the
  package *figure* text (pin number next to name) instead, and the table only for roles.
- Footprint name trap: KiCad names are imperial + metric. `R_0201_0603Metric` is
  imperial **0201**, not 0603; imperial 0603 is `R_0603_1608Metric`.
- st.com and some vendor sites hang on scripted downloads: use curl with a
  desktop browser user agent, `--http1.1 --compressed` and Accept headers. Ask
  the user before downloading.
- **Making every footprint show in 3D.** Audit first: list each footprint's model path and
  whether it resolves (`${KICAD9_3DMODEL_DIR}` = `C:\Program Files\KiCad\9.0\share\kicad\3dmodels`,
  `${KIPRJMOD}` = board folder). Typical misses: boards carried from KiCad 6 still point at
  `${KICAD6_3DMODEL_DIR}/….wrl` (unset in 9: swap to `${KICAD9_3DMODEL_DIR}` and `.step`);
  absolute paths into other projects (copy the STEP into the project, use `${KIPRJMOD}`); stock
  footprints whose model KiCad 9 doesn't ship (`TQFP-32_5x5mm_P0.5mm`: use
  `LQFP-32_5x5mm_P0.5mm.step` with z scale 0.8). Set models in pcbnew with a new `FP_3DMODEL`
  (`m_Filename`, `m_Scale`/`m_Rotation`/`m_Offset` as `VECTOR3D`), `f.Models().clear()`, `push_back`.
  Mounting holes, pad test points and logos normally have no model.
  **SnapEDA / Ultra Librarian STEPs are often Y-up with the origin at the body centre** (measure with
  FreeCAD: `s=Part.Shape(); s.read(p); s.BoundBox` → height on Y, pin rows along Z). Their IPC-named
  footprints (`DIP794W45P254L959H508Q8`, `DPAK254P1524X483-4_3N`) are centred too: use offset 0 and
  rotation **X = −90** in KiCad. Stock KiCad models put the origin on pin 1, so on a centred vendor
  footprint give an offset of (pad1_x, −pad1_y) (KiCad's model offset Y points up). A copied
  project (e.g. a round variant) needs its own copy of the vendor STEPs: `${KIPRJMOD}` follows the
  board file. Check pin 1 / tab side on a `kicad-cli pcb render` top view and an iso view.
  Script: `projects/Musical Flyback/scripts/models_round.py`.
- **Before downloading a part model, search the user's disk** (`find ~/Desktop ~/Downloads -iname
  '*.st*p'`) and **old assembly STEPs** (`grep -o "PRODUCT('[^']*'" X.step | sort -u`): an old
  KiCad export of the board holds every model it had. FreeCAD 0.21 is installed
  (`C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe script.py`): `Import.open(step)` gives one
  `App::Part` per instance with its `Part::Feature` solids in board coordinates (X = KiCad x,
  Y = −KiCad y, Z with board top at the thickness). Copy the solids, translate by
  (−fp_x, +fp_y, −thickness) to get the footprint frame, `Part.Compound(solids).exportStep()`.
  Headless FreeCAD loses colours (`FreeCADGui.setupWithoutGUI()` gives no ViewObjects); add
  them by appending `COLOUR_RGB → FILL_AREA_STYLE_COLOUR → FILL_AREA_STYLE →
  SURFACE_STYLE_FILL_AREA → SURFACE_SIDE_STYLE → SURFACE_STYLE_USAGE(.BOTH.) →
  PRESENTATION_STYLE_ASSIGNMENT → STYLED_ITEM(solid)` per `MANIFOLD_SOLID_BREP` plus one
  `MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION(...,context)` before `ENDSEC;`
  (KiCad shows them). Generic tool: `tools/step_color.py in.step out.step R,G,B ...` (one colour per
  solid in file order).
- **No STEP to be had? Build a simple one from the datasheet drawing.** Same Sky (ex-CUI) CAD
  downloads sit behind a "CAD Model Terms" form: accepting terms needs the user's OK, so either ask
  them to download it or model the part. `projects/Musical Flyback/scripts/tower_models.py`
  (FreeCADCmd) draws body box + bore + pins/legs in the footprint frame (origin = jack axis), then
  `step_color.py` colours it. Say in the BOM/log that it is a simplified model.
- **EasyEDA/LCSC STEP for any LCSC part:** `https://easyeda.com/api/products/<LCSC>/components?version=6.4.19.5`
  → JSON with the footprint (pads in 10 mil units) and a 3D model uuid; the STEP is at
  `https://modules.easyeda.com/qAxj6KHrDKw4blvCG8QJPs7Y/<uuid>`. Its origin is the footprint
  centre, Z-up, so it usually needs only a small offset (check in a render).
- **Reading a datasheet drawing without poppler/mupdf:** `tools/pdf_vector_png.py in.pdf page out.png
  [scale] [x0,y0,x1,y1]` draws a vector PDF page's paths and text with pypdf + PIL. Opening a PDF URL
  in the browser pane triggers a download dialog the user sees: download with curl instead (ask first).
- **Through-hole part on the bottom side** (jack plugged from below): place it, then
  `f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)`; the footprint and model mirror in y,
  so pad y offsets change sign. Check it in `kicad-cli pcb render --side bottom`.
- **Footprint swaps keep the old value/fields** (`sync_board_to_netlist.py` and the GUI both): set
  Value and the MPN/LCSC fields on the board from the schematic afterwards, or parity reports them.
- **Scaling a logo footprint (graphic polygons):** for each `PCB_SHAPE` poly, walk
  `ps.Outline(i)` and `ps.Hole(i, h)` and `ch.SetPoint(k, VECTOR2I(...))` about the footprint
  position (edits in place through SWIG); scale `SetWidth` too. Afterwards
  `footprint.GetBoundingBox()` is **stale (cached)**: take the bbox from the shapes' own
  `GetBoundingBox()` before moving the logo to an anchor. Example: `projects/Thermocouple_Logger/scripts/revb_logo.py`.
- **Swapping a footprint for another library footprint by script** (e.g. SMD test pad -> THT probe pad):
  `new = pcbnew.FootprintLoad(r'...\footprints\TestPoint.pretty', name)`, `new.SetFPID(pcbnew.LIB_ID(lib, name))`,
  copy `SetReference`, `SetValue`, `SetPath(old.GetPath())`, `SetSheetname`, `SetSheetfile`, `SetAttributes`, set the
  pads' nets and position, `b.Add(new)`, delete the old one; change the schematic symbol's `Footprint` property to the
  same `lib:name` so parity stays 0. Stock THT test pads have a courtyard of r 1.5 (D2.0 pad): rows closer than 3 mm
  need the courtyard cut (edit the `F.CrtYd` circle's end point) or they fail courtyards_overlap.
- **Grounding a mounting hole** needs the schematic too: `Mechanical:MountingHole` has no pin, so a netted pad breaks
  parity. Swap the lib_id to `Mechanical:MountingHole_Pad` (copy its lib symbol in, rename it `Mechanical:...`), add
  `(pin "1" (uuid ...))` to the instance and wire the pin to a GND power symbol. Its pin is at lib (0, −2.54) pointing
  up; at rotation 270 the pin end lands 2.54 mm left of the symbol origin, at 90 to the right.

- **3D models without a vendor file:** `tools/step_boxes.py` writes an envelope of coloured boxes as STEP (reads in KiCad's renderer and
  in `kicad-cli pcb export step`). Give the boxes in footprint coordinates (y down); the tool flips y, so the footprint's `(model ...)` needs
  no offset or rotation. Say in the footprint comment that it is an envelope, not the part. Models that live with the project go under
  `${KIPRJMOD}/...`: copying a footprint from another project does not copy its model file (VDAQ's USB-B showed no body until the STEP
  was copied into its own `ECad Models/`). Check every model loads with `kicad-cli pcb export step` and a `--rotate "'-45,0,30'"` render
  (the argument needs the inner quotes: a leading minus is otherwise read as an option).

## 8. Shared tools (`tools/`)

`KP` = run with KiCad's Python, `Py` = system Python (PIL).

| Tool | Run | What it does |
|---|---|---|
| `drc.sh board out.json` | bash | DRC to JSON, prints the counts |
| `drcdiff.py base.json new.json [types,to,hide]` | Py | New violations and per-net unconnected changes vs a baseline |
| `refill.py in out` | KP | Refills all zones (run in its own process) |
| `dump.py board out.json` | KP | Pads (polygons), tracks, vias, keep-outs, courtyards, fills to JSON (mm) |
| `plot.py`, `plotz.py`, `plotp.py` | Py | PNG of a region from the dump (`plotz` adds a 1 mm grid, `plotp` pad numbers) |
| `plotnew.py base.json route.json out.png x0 y0 x1 y1 scale` | Py | Existing copper dim, new route bright |
| `plotfill.py dump.json out.png x0 y0 x1 y1 scale F\|B` | Py | Each fill polygon its own colour: islands at a glance |
| `gndislands.py board` | KP | GND fill islands not joined to the main ground |
| `astar_route.py jobs.json` | KP | 2-layer grid A* router for a few nets (see docstring) |
| `step_boxes.py` (import) | any | `write_step(path, name, [(x0,y0,z0,x1,y1,z1,(r,g,b)), ...])`: STEP (AP214) model of coloured boxes in footprint coordinates (y down; flipped for KiCad), for parts with no vendor model (enclosure envelope) |
| `trim_dangling.py in out NETS` | KP | Removes short stubs that lead nowhere (one pass per run) |
| `sexp.py` | Py | Tiny S-expression parser (`parse`, `find`, `get`, `prop`, `unq`) for `.kicad_sch` / `.net` text |
| `schmap.py sheet.kicad_sch [REF ...]` | Py | Each symbol's pin end points (rotation/mirror applied) with the wires and labels touching them: find where to cut a wire or drop a label |
| `netdiff.py old.net new.net [NET ...]` | Py | Per-pin net changes and footprint changes between two exported netlists: proves a schematic edit did exactly what was meant |
| `sync_board_to_netlist.py in.pcb net out.pcb project_dir` | KP | Scripted "Update PCB from Schematic" on a copy: pad nets, footprint swaps keeping place/link, missing footprints added linked and parked |
| `spread_parked.py in out REF,...` | KP | Re-parks unplaced footprints in free space so courtyards don't overlap |
| `stitch_vias.py in out [NET] [pitch] [via] [drill]` | KP | Stitching vias on a staggered grid wherever NET fills both layers, clear of courtyards and other copper (refill first) |
| `grid_router.py in out [--only N,..] [--skip GND] [--width MM] [--via-cost 12] [--bcost 3]` | KP | **Preferred router**: shortest-path 0/45/90° A* on a grid, planes and keep-outs as walls, widths from net classes; prints each net's length and any failed pad |
| `dsn_prepare.py board in.dsn out.dsn --route N,.. --plane-keepout N,.. --drop-planes GND` | KP | Staged-routing DSN: power planes → keep-outs, GND pours dropped, cut-out keep-outs, clearance floor, writes a `.rules` file making B.Cu costly |
| `ses_cleanup.py before after out ROUTED_NETS` | KP | After importing a staged pass: copy only the routed nets' tracks/vias onto the untouched pre-pass board |
| `gnd_island_fix.py in out [NET] [--solid R.P,..] [--via R.P,..]` | KP | After routing: vias for orphan top-layer pour pieces and stranded SMD pads; solid connections for starved thermals |
| `dsn_only_nets.py in.dsn out.dsn NET,NET` | Py | Keeps only the listed nets routable in a Specctra DSN (staged routing: power first, then signals) |
| `strip_copper.py board [--keep-outline]` | Py | Removes every track, via and zone (and the board-level outline) by text: rip-up for a re-placement copy |
| `freeroute.py export\|import ...` | KP | Specctra DSN export / SES import around Freerouting (see §6 for the java command) |
| `gnd_pours.py in out [NET] [inset]` | KP | Adds a whole-board pour of NET on both layers at priority 0, bumping existing zones up by one so user zones keep winning |
| `plottracks.py board out.png [px/mm]` | KP | PNG of tracks/vias/pads without fills (F red, B blue): the quick way to judge autorouter output, since 3D renders hide copper under the pours |
| `plotregion.py board out.png x0 y0 x1 y1 [px/mm]` | KP | One region, no fills, **net names written on the segments**, pads, vias, silk text boxes, 1 mm grid; also `out.png.json` with the raw items. Use before hand-routing a change and to check it after. (2026-12-06: draws every segment that crosses the window; it used to drop long ones whose ends were both outside.) |
| `check_fp_links.py board root.sch [sub.sch ...]` | KP | Every footprint's schematic path must name an existing symbol UUID (parity misses this; the GUI update then duplicates parts). Unlinked board-only items (logos) are listed too |
| `step_color.py in.step out.step R,G,B ...` | Py | Colours a STEP's solids (file order) so KiCad renders them |
| `pdf_vector_png.py in.pdf page out.png [scale] [crop]` | Py | Rasterises a vector PDF page (datasheet drawings) with pypdf + PIL |
| `hole_gaps.py board [REF ...] [--within mm]` | KP | Edge gap from every track/via to each mounting-hole pad (default: all `MountingHole` footprints), nearest first |
| `jlc_search.js` | browser | Paste into `javascript_tool` on jlcpcb.com: `jq(keyword, n)` searches JLC's parts (Basic first, stock, price), `jrun([...])` runs many in the background (filling BOM lines with LCSC numbers, §9). On easyeda.com: `eefp([...])` fetches JLC's own footprints for the CPL |
| `jlc_fit.py fit\|check board jlc_footprints.json out.json\|cpl.csv [--parts table.json]` | KP | JLC CPL angles and origins: `fit` fits JLC's footprint to ours per LCSC number (α, origin); `check` places JLC's footprints the way JLC reads a CPL and flags parts whose pads miss ours (§9) |

Read a tool's header before using it (some colour maps still name Chess nets;
harmless). Improve tools here, not in a project copy, and note changes in this
table.

## 9. JLCPCB fabrication

- JLC standard 2-layer: min track/space 0.127 mm (5 mil; 0.1 mm possible at
  extra cost), via 0.3 mm drill / 0.6 mm pad (0.2 mm drill is not standard),
  PTH ≥ 0.2 mm annular ring, copper to edge ≥ 0.3 mm (KiCad default 0.5 is
  safer), plated slots ≥ 0.5 mm wide, silk ≥ 0.15 mm line / 1 mm text height.
- Before export: refilled zones, DRC 0 errors (warnings reviewed),
  0 unconnected, parity 0, a closed `Edge.Cuts` outline (`invalid_outline` is an
  error: gaps or overlapping segments).
- Order files: Gerbers (F/B Cu, Mask, Silk, Paste, Edge.Cuts), Excellon drill
  (PTH + NPTH), BOM with an `LCSC` field per part, CPL (position file, mm). The
  CLI can do it: `kicad-cli pcb export gerbers|drill|pos`, `sch export bom`
  (Chess example: `Chess/Chess Board/tools/fab_tiles.py`), **but KiCad's
  position file is not a JLC CPL** (next point).
- **The CPL must be in JLC's terms (2026-12-06, found on the Chess tiles from
  JLC's placement preview).** JLC places *its own* footprint for each LCSC
  number (the EasyEDA one), whose zero angle and origin are often not KiCad's,
  and reads a **bottom-side** angle **counter-clockwise as seen from below**.
  So per part, with θ = KiCad's orientation and α = the angle that turns JLC's
  footprint into ours (both top view, CCW):
  - bottom: `R = (180 − θ + α) mod 360`; top: `R = (θ + α) mod 360`;
  - position: JLC's footprint origin (Gerber frame x, −y), not ours where they
    differ (the SK6812SIDE-A side LED: 0.57 mm, at its pad row).
  This fitted all 14 parts whose pin-1 dot was readable in the preview with no
  other constant. Before it, ICs sat 90° or 180° off, and every bottom part at
  45° came out across its pads, including plain 0402s, because the angle
  wasn't mirrored.
  - **α is per LCSC part, not per package:** two SOT-23-6 parts gave 180 and
    270, two SOT-23-5 parts 180 and 270. Seen here: SSOP/TSSOP/TQFN 270, SOT-223
    180, QFN-24 (ST) 0, 2016 crystal 0, 0402/0603 0.
  - **Tools:** `tools/jlc_search.js` `eefp([...])` on easyeda.com in the
    browser gets JLC's footprints (pad centres) into the project's
    `jlc_footprints.json` (scripted requests are refused; it rate-limits after
    ~20). `tools/jlc_fit.py fit board ee.json out.json` gives α and the origin
    per LCSC number. The fab script applies them and runs `jlc_fit.py check`,
    which places JLC's footprints the way JLC reads the CPL and flags any pad
    more than 0.4 mm from ours. A wrong angle shows as 0.6 mm (a swapped 0402)
    up to several mm; correct parts show 0–0.3 mm, because JLC's pads differ a
    little from KiCad's.
  - Chess: `fab_tiles.py` with `tools/jlc_rotations.json` and
    `tools/jlc_footprints.json`.
- LCSC numbers: add a symbol field named `LCSC`; it flows to the footprint.
- **Every BOM line gets an LCSC number before the order files are handed over
  (user, 2026-12-06). Always; never leave blanks for the user to match on JLC's
  site.** How:
  1. **Field first.** A part's own `LCSC` field (symbol → footprint) wins. Parts
     copied in without one (stock passives, a cell copied from a test board) get
     their number from a **project parts table**, keyed by value + footprint
     name exactly as on the board. Chess: `tools/jlc_parts.json` read by
     `tools/jlc_parts.py` (`lookup(value, footprint)`), used by
     `fab_tiles.py`/`fab_nfc_test.py`. Copy that pattern to a new project.
  2. **The fab script fills blanks from the table and fails on any line still
     blank** (prints the value/footprint pairs, exits non-zero), so a new part
     can't slip through. It writes in the README how many lines came from the
     table and the date they were looked up.
  3. **Look parts up** with `tools/jlc_search.js` on jlcpcb.com in the browser
     (header says how; one paste defines `jq` and the background batch `jrun`).
     Confirm each pick by its C-number (`jq("C1525", 1)`) and record in the
     table: LCSC, MPN, a one-line description with the rating, Basic/Extended,
     stock and the lookup date.
  4. **Choosing:** JLC **Basic** (or Preferred) when one fits; C0G/NP0 50 V for
     RF, matching, filter and crystal-load caps; MLCC voltage rating with margin
     (25 V for a 10 µF on 5 V; 6.3 V only on 3.3 V rails, and say so in the
     description); for an IC or crystal, the exact part the design was tuned for
     (crystal load capacitance must match the load caps); stock well over two
     boards' worth of every design (JLC assembles at least 2), and flag
     anything thin. Inductors in a power or antenna path: check current and DCR.
  5. **Tell the user** which lines are Extended (loading fee each) and any
     thin stock, rating doubt, or part that differs from what an earlier build
     (e.g. a test board matched by hand) used.
- JLC assembles at least 2 boards per design; extended parts cost a loading fee
  each.
- Lead-free HASL can plug holes ≤ ~0.5 mm; ENIG can't.

## Appendix: lessons from the Thermocouple_Logger Rev B1 conversion (2026-12-02)

- **Scripted schematic edits** (`projects/Thermocouple_Logger/scripts/schgen.py`, built on `tools/sexp.py`): a wire
  that passes through a pin end or a junction mid-wire does **not** reliably connect the part beyond it; split wires
  at every tap point. Labels and power symbols exactly at pin ends connect. Local labels in the root sheet get a `/`
  prefix, use global labels for nets that cross sheets. Mirrored symbols flip text justification; a property's `at`
  angle is relative to the symbol rotation (rot-90 resistors need text angle 90 to read upright).
- **Board sync on a pour-covered board:** the free-space parker in `sync_board_to_netlist.py` treats zone bounding
  boxes as occupied; set `SYNC_IGNORE_ZONES=1` or it asserts "no free space". Placement afterwards in a second script.
- **pcbnew Python:** after any `b.Remove()` iterating `b.GetTracks()` / `b.Zones()` again in the same process gives
  broken SWIG proxies; do all queries first and remove at the very end. Setting a footprint's value is not done by
  the sync tool: set `Value` from the netlist afterwards or parity reports every changed value.
- Rip-up by rule: keep copper only where both ends are inside a box around a circuit you want to keep, on the nets
  you know; delete the rest including vias. Drop kept vias that touch nothing, and tiny leftover pour islands.


## Appendix: generating a whole project from one spec (Voltage DAQ Rev A1, 2026-12-06)

- **One spec, two outputs.** `projects/Voltage DAQ/scripts/vdaq_spec.py` lists every part (reference, library symbol, value,
  footprint, pin to net map, schematic and board position). `vdaq_sch.py` writes a flat `.kicad_sch` (symbols plus a net label on
  every pin end, `no_connect` flags on the rest), then `kicad-cli sch export netlist`, then `vdaq_board.py` (KiCad Python) builds the
  `.kicad_pcb` **from that netlist**, so pad nets (including `unconnected-(U2-DRDY-Pad16)` names) and parity come out exactly right.
  `run_all.sh` does the whole chain plus ERC, DRC and a render.
- **Footprint path for a root-sheet part is `/<symbol uuid>`** (`pcbnew.KIID_PATH`); use the same uuid function as the schematic
  generator or parity reports mismatches.
- **Snap schematic positions to 2.54 mm**, or ERC floods with `endpoint_off_grid` (a part's pin ends then sit on the 1.27 mm grid).
- **Embedded library symbols:** use the stock symbol unless it `extends` another; for those take the already-flattened copy from an
  existing schematic's `lib_symbols`. When copying a symbol out of a schematic, its sub-symbols are named without the library prefix:
  strip the prefix before renaming, or the whole library fails to load ("Unable to load library") and so does every symbol in it.
  Bisect by exporting one symbol per temporary file with `kicad-cli sym export svg`.
- **Footprints from an existing board into a project library:** `io = pcbnew.PCB_IO_MGR.PluginFind(pcbnew.PCB_IO_MGR.KICAD_SEXP)`,
  copy with `pcbnew.FOOTPRINT(src)`, reset position, orientation, reference and `SetFPID`, then `io.FootprintSave(pretty_dir, fp)`.
- **Custom footprints can be written as text** (`.kicad_mod`, version 20241229); pads of one number may repeat (two solder pins per terminal).
- **Mounting-hole symbols:** set `in_bom no` on the symbol, or parity reports `footprint_symbol_mismatch` (the footprint is excluded from the BOM).
- EasyEDA's component API answered 403 to curl; JLCPCB's public parts search works in the built-in browser. A datasheet drawing that is
  a raster image cannot be read with `tools/pdf_vector_png.py`.
- **EasyEDA footprint without the 403:** open `https://easyeda.com/api/products/<LCSC>/components?version=6.4.19.5` in the built-in browser (user approval needed),
  read `dataStr.shape` with `javascript_tool`: `PAD~ELLIPSE~x~y~w~h~layer~net~number~holeRadius...`, units 10 mil, y down. Hole value is a radius. Cite the library licence.
- **Slots and rounded outline from Python:** Edge.Cuts `PCB_SHAPE` segments plus `SHAPE_T_ARC` with `SetArcGeometry(start, mid, end)`; a routed slot is two lines and two
  semicircles (JLCPCB minimum 1.0 mm). Fill zones in a second process (`ZONE_FILLER(b).Fill(b.Zones())`, then save) and print `GetFilledPolysList(layer).OutlineCount()` per zone.
- **Flip 0603s toward their pins:** after placing, compute pad distances to the target points for rot and rot+180 and keep the smaller sum.

- **Net names from a netlist carry the sheet prefix (`/GND`).** Local labels in a root sheet give nets `/GND`, `/+3V3`, `/USB_DM`; only
  global labels / power symbols give plain `GND`. A script that adds zones or tracks must look the net up by exactly the name the pads have
  (`b.FindNet("/GND")`, print `pad.GetNetname()` first). A zone on `GND` while the pads are on `/GND` is a different net: it fills, DRC is
  quiet, but nothing connects (VDAQ Rev A1 had this until 2026-12-06).
- **Copying a proven block (USB + LDO + MCU) from another board, rigidly rotated.** Define one function mapping a source point to the new
  board (`X = X0 + (y - yJ), Y = Y0 - (x - xJ)` is a 90 deg CCW turn about the anchor part; part angle + 90), put the parts there from the
  spec, then copy the source board's tracks, vias and zone outlines through the same function with a net map, a window per net and a drop
  list (segments by endpoints). Pins turn with the part, so the orientation of every pin row stays the same relative to its neighbours.
  Re-route by hand only where footprints differ (ferrite bead size, crystal pads). VDAQ: `projects/Voltage DAQ/scripts/vdaq_cluster.py`.
  A USB connector sits at the board edge: take the distance origin-to-edge from the source board (Edge.Cuts line x) so it overhangs the
  same way.
- **Shell pipelines: a failing step inside `cmd | grep -v ...` does not stop the script** (`set -e` only sees grep). Use `set -e -o pipefail`,
  and never `cp` an intermediate over the real file after a step that may have failed silently (VDAQ `run_all.sh` once overwrote the routed
  board with the unrouted base after a wrong tool path). Windows Python needs Windows paths (`cygpath -w`) even when `MSYS_NO_PATHCONV=1`
  is set.
- LQFP-48 pad geometry (7x7, 0.5 pitch): pad centres 4.16 mm from the chip centre, pad ends 3.9 mm; a 0603 next to the pin row needs its
  pad edge >= 0.5 mm beyond that or `solder_mask_bridge` / `shorting_items` fire.
- **Isolated ADC / digital isolator across a slit:** put the analog part on the board edge, the digital part in the middle, one long routed
  slot (Edge.Cuts stadium, 3 mm) between the two pad rows of all the isolators on that side; the chip bodies bridge it, leave 3-4 mm of board
  at both ends. Keep the AMC/isolator silkscreen body outline open where it crosses the slit (edit the library footprint, not the board: a board
  edit gives `lib_footprint_mismatch`), put GND pours only on the digital side, 1 mm from the slit edge (house rule: planes 1 mm from every edge,
  and slit edges count). Put a second drawing on the other side by turning the strip 180 deg about its own centre line.
- **Stepped (V) rows instead of rotated rows:** to follow a diagonal outline, shift each row by a constant step instead of rotating it; parts
  stay orthogonal and the slit becomes a zig-zag. Make the outline from the same step function (`edge_x`) so parts and edge cannot drift apart.
  A zig-zag slot is just the offset polygon of an axis-aligned polyline (mitred corners): draw it as closed Edge.Cuts segments. When one arm is
  the other turned 180 deg, a jog that is clear on one arm can hit parts on the other: check DRC `copper_edge_clearance` on both. One GND polygon
  with ears is better than several touching/overlapping same-priority zones (`zones_intersect`).
- **Rounded Edge.Cuts polygon:** for each vertex take the unit vectors u1, u2 to the neighbours, half angle h = angle/2, tangent length t = R / tan(h)
  (clamp to 0.49 x the shorter edge), tangent points v + u1 t and v + u2 t, centre v + bisector x R / sin(h), arc midpoint = centre - bisector x R;
  draw the arc with `PCB_SHAPE.SetArcGeometry(start, mid, end)` and straight segments between the tangent points. Same code rounds acute, obtuse and reflex
  corners. Keep pours >= 1 mm from the rounded edge (house rule) and check the corner where a pour edge runs parallel to a notch.
- **Letting a through-hole part overhang the board edge:** cut the edge to pad outer edge + 0.8 mm (copper-edge rule 0.5); the part outline/silk then
  crosses Edge.Cuts and DRC gives `silk_edge_clearance` warnings by design (WAGO 2604: FR4 only needed under the 2 x 2 pads).
- A scratch pipeline script without `set -e` hides a crashed first stage: the next stages run on the stale intermediate board and DRC shows a flood of
  shorts around copied/parametric copper. If errors appear suddenly where nothing was edited, rerun the first stage alone and read its traceback.
- **Back-side silkscreen text:** `PCB_TEXT` on `B_SilkS` with `SetMirrored(True)`; use centred justification so the mirror does not move the text, and
  check it with `kicad-cli pcb render --side bottom`.
- **HV divider strings, picking an arrangement:** brute-force every placement / orientation of the N resistors on the grid (series pads
  adjacent), take the largest voltage between neighbouring pads in each direction and turn it into a pitch with the creepage table
  (IPC-2221 B2 uncoated: <=150 V 0.6, <=300 V 1.25, <=500 V 2.5, above 0.005 mm/V). Takes a second and beats guessing; see
  `projects/Voltage DAQ/NOTES.md` round 4.
- **Routed slits and cut-outs:** check every board region between two cuts (slit jog vs a notch step, slot vs edge) for necks: a 1 mm neck
  gave no DRC error, but the pour beyond it was dropped as an island (`pieces` count / missing copper in the bottom render).
- **HV spacing check from scripts:** `pad.GetEffectiveShape(layer).Collide(other, MM(d))` is True when the copper is closer than d; a
  bisection on d gives the distance. Prefilter with inflated bounding boxes (a pair outside the box is simply further than the limit: report
  that as "nothing within", not as a huge minimum). Example: `projects/Voltage DAQ/scripts/check_hv.py`.
- **Creepage (around slots) from scripts:** KiCad's DRC has a creepage rule, but scripting it is simpler with numpy (KiCad 9's python has
  numpy; no scipy / shapely): rasterize `b.GetBoardPolygonOutlines(ps)` (outline + every Edge.Cuts cut-out as holes, even-odd scanline fill)
  at 0.1 mm, rasterize each pad / track with `TransformShapeToPolygon`, then relax a distance map from one net group's cells with 32 step
  directions (|dx|,|dy| <= 3, exact step lengths, error < 0.6 %) until it stops changing. Two traps: (1) a THT pad transformed on F.Cu AND B.Cu
  into the same SHAPE_POLY_SET gives two identical rings that cancel in an even-odd fill -- transform one layer only; (2) with in-place
  relaxation over many shifted slices, mask after every step (`np.minimum(..., out=D[t], where=board[t])`), not once per sweep, or distances
  leak straight across slots. Report raster values corrected down (centre-to-centre and metric error). Example: `projects/Voltage DAQ/scripts/check_hv.py`.
  Include the filled pours (`zone.GetFilledPolysList(layer)` is a SHAPE_POLY_SET: rasterize it and use it with Collide like a pad
  shape): a GND pour hugging an isolation slit is usually the nearest LV copper, nearer than any pad, and also sets where stitching vias go.
- **Copper distance to any point (enclosure / keep-out work):** `math.sqrt(shape.SquaredDistance(pcbnew.VECTOR2I(x, y)))` works on
  `pad.GetEffectiveShape(layer)` and `track.GetEffectiveShape()`. For pours use `zone.GetFilledPolysList(layer)`: test `.Contains(pt)`
  first, then `.SquaredDistance(pt)`. Sample along a slot edge to see where something may touch the board. Example and numbers:
  `Voltage DAQ/AGENTS.md`, "Enclosure".
- **Board frame vs `GetBoardEdgesBoundingBox()`:** the bbox includes half the Edge.Cuts line width (0.05 mm with 0.1 mm lines), so
  coordinates taken from it are 0.05 mm off a script's own frame. Use the spec's origin (the board's real corner) instead.
- **Enclosure parts that touch the board count as creepage surfaces (IEC 60664-1, PD2):** a gap under 1 mm between plastic and FR4 is
  crossed straight (only its width counts). So a flush plug in an isolation slot gives copper-to-edge + slot width + edge-to-copper, and so
  does each END of a rib through a slot (the path wraps round its end face at board level), however tall the rib is. A rib only fits where
  that sum is already >= the creepage limit; measure it along the slot as above before drawing fins.
- **Enclosure from a script, checked against the board (FreeCAD 0.21 is installed):** `kicad-cli pcb export step --subst-models
  --user-origin <board corner>` puts the board corner at the STEP origin (STEP +y = -pcb y; board body z 0..1.51, parts from z 1.59).
  In `FreeCADCmd.exe`, `Import.insert(step, doc.Name)` gives one object per part, so `part.common(solid).Volume` finds each collision by
  name; build the shells with `Part` booleans and `exportStep`. Two traps: FreeCADCmd loses `print` output when the script ends in
  `sys.exit()` (write a report file), and a script it can't parse is skipped with exit code 0 (check the log for "Exception while
  processing file"). KiCad envelope models without pins (WAGO) need a manual keep-out for the pin tails. Example:
  `Voltage DAQ/Enclosure/vdaq_enclosure.py`.
- **IC footprints across an isolation barrier:** the vendor land pattern can leave less copper gap than the package's rated clearance
  (TI DFM0020A: 7.6 mm between pad rows for an 8 mm package). Cut the pads back at the heel when the board needs the full figure.
- **Moving part of a copied, routed block:** shift by region in the source frame and apply the same shift in the inverse transform (pad
  look-ups must round-trip). Stretching a long straight run tilts it next to fine-pitch pins; split it and put the shift in a jog away
  from both ends, long enough to keep a differential pair's gap (1.65 mm over 5 mm kept 0.25 mm; over 2 mm it did not).
