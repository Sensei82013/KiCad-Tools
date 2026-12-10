# KiCad notes: Chess board project

Chess-specific KiCad knowledge: folders, project rules, lessons from the tiles
and every Chess KiCad tool. Moved here from `Chess/KICAD_SKILLS.md` on
2026-12-01 so all KiCad knowledge sits in one place (`Projects/KiCad/`).
**General lessons belong in `../../KICAD_SKILLS.md`**, not here; many of the
general ones below were first learnt on Chess and are also written up there.
Read `Chess/AGENTS.md` for what the boards are meant to be.

All paths below are relative to `Chess/Chess Board/` unless they start with `Chess/`.
Generic copies of the debug tools and the A* router are in `Projects/KiCad/tools/`;
the Chess pipelines keep using their own copies under `Chess Board/tools/`.

---

## 1. Where things are

| What | Path |
|---|---|
| KiCad's Python (has `pcbnew`) | `C:\Program Files\KiCad\9.0\bin\python.exe` |
| Command-line tool | `C:\Program Files\KiCad\9.0\bin\kicad-cli.exe` |
| Stock symbols / footprints | `C:\Program Files\KiCad\9.0\share\kicad\symbols\`, `...\footprints\*.pretty\` |
| Project library (the only one KiCad uses) | `PCBs/lib/` (`ChessBoard.pretty`, `ChessBoard.kicad_sym`, `ChessBoard.3dshapes`) |
| Vendor drop folder (never point KiCad at it) | `PCBs/lib/inbox/` |
| Folder map for scripts | `tools/paths.py` (every script takes its folders from here) |
| Boards | `PCBs/product/Tile <name>/`, `PCBs/product/Link Post/`, `PCBs/test boards/...`, `PCBs/concepts/...` |
| Staging copies | `PCBs/product/_staging/Tile <name>/` |

- System `python` (3.12, with numpy, PIL, matplotlib; no shapely) has **no
  `pcbnew`**. Use KiCad's Python for anything that imports it; plain Python for
  geometry, plotting and `.kicad_sch` text work.
- There is no KiCad GUI automation. Boards are produced/edited by scripts and
  checked with `kicad-cli`; the user does the GUI work.
- A project must sit two folders below `PCBs/` (`product/<x>`, `test boards/<x>`,
  `concepts/<x>`) so `${KIPRJMOD}/../../lib` reaches the library. Piece boards are
  one level deeper (`paths.lib_rel()` works it out). A copy placed deeper (e.g.
  `_staging/Tile X/`) can't find the library: its ERC/DRC then shows hundreds of
  `lib_footprint_issues` / `footprint_link_issues` / `lib_symbol_issues`
  warnings that are not real. Compare like with like.

**From the old Chess skill (`Chess/.claude/skills/kicad/SKILL.md`, now a pointer):**

- Reuse `tools/kicad_common.py` helpers instead of rewriting them: `Art(board, dx, dy)`
  (`.line`, `.rect`, `.fill`, `.text_poly`: text as filled polygons, so no font is needed
  to view or fabricate), `sub` / `inter` / `union` (polygon booleans on `SHAPE_POLY_SET`),
  `outline`, `circle`, `guide_text`, `save(board, path, paper)`, `write_project(root, proj_dir, name)`.
- Importing `make_boards.py` runs it (no `main` guard): copy what you need instead.
- Library parts go in `PCBs/lib/` (`ChessBoard.pretty`, `ChessBoard.kicad_sym`,
  `ChessBoard.3dshapes`), never in `PCBs/lib/inbox/`; `tools/make_pieces.py` merges inbox
  vendor parts and upgrades them to KiCad 9. Datasheets in `Chess Board/datasheets/`.
- QFN flipped to the bottom: the datasheet's bottom pin row ends up facing north at 0°.

## 2. Rules of this project

- **Generated, not hand-drawn, until the user takes over.** Change the generator,
  rerun it through its `run_*.ps1` wrapper (it sets `FONTCONFIG_FILE` so Roboto
  Mono is found; without it text silently falls back to a serif font).
- **Once the user edits a board or sheet in KiCad it is theirs.** No script may
  regenerate it. Scripts then only *add* or *swap* specific items, on a copy:
  1. copy the real file to scratch or `_staging/`, work there;
  2. verify (refill, DRC, parity, ERC, renders);
  3. check KiCad is closed (`~<name>.kicad_pcb.lck` absent) and the real file's
     timestamp hasn't changed since you copied it;
  4. back up as `<name>.before-<what>-<YYYYMMDD-HHMMSS>.kicad_pcb/.kicad_sch`;
  5. copy the result over the real file, re-run the checks on the real file.
- **The A1-D4 root sheet is the user's** (rearranged, with their notes): never
  rewrite it with `make_tile_sch.py`; use `tools/sync_root_sheet.py` (labels at
  pins, Footprint/Value/LCSC fields, missing parts, explicit `--text` swaps).
- Ask before downloading datasheets/STEP files; agents never order parts.
- Verify after every board change: refill, DRC (+ `--schematic-parity`), ERC,
  render top and bottom, look at the PNGs.

## 3. Checking and rendering

```powershell
$cli = "C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
& $cli pcb drc --schematic-parity --severity-all --format json -o drc.json board.kicad_pcb
& $cli sch erc --severity-all --format json -o erc.json root.kicad_sch
& $cli sch export pdf -o schematic.pdf root.kicad_sch
& $cli pcb render --side top    -w 1600 -h 1600 -o top.png    board.kicad_pcb | Select-Object -Last 1
& $cli pcb render --side bottom -w 1600 -h 1600 -o bottom.png board.kicad_pcb | Select-Object -Last 1
& $cli sch export netlist --format kicadsexpr -o out.net root.kicad_sch
& $cli sym export svg -o outdir -s SYMBOLNAME lib.kicad_sym     # proves a symbol parses
```

- **Refill zones before DRC.** DRC reads the saved fill; stale fills give false
  clearance errors (and hide new islands). Refill in its own process:
  `pcbnew.ZONE_FILLER(b).Fill(b.Zones())` on a freshly loaded board, then save
  (`tools/spi_route/refill.py`).
- **Judge a change by a diff against a refilled baseline**, not by raw counts:
  `tools/kicad_debug/drcdiff.py base.json new.json [types,to,hide]` lists only
  new violations and the per-net change in unconnected items. The tiles carry
  ~130 old violations (silk, starved thermals, dangling user stubs) that aren't
  yours.
- JSON: `violations[].type`, `unconnected_items[]` (pairs of items still to be
  joined: one entry per missing link between islands, so pairings can change
  without anything new being broken; count per net and compare),
  `schematic_parity[]`. ERC: `sheets[].violations[]`.
- `pcb render` prints ~150 progress lines: pipe to `Select-Object -Last 1`. The
  bottom render is mirrored. A leading `-` in `--rotate` is read as an option:
  write `305`, not `-55`.
- No PDF/SVG rasteriser is installed; the Read tool opens PNGs. For a precise
  look at copper, dump the board and plot it yourself (section 8).
- `pdftotext -layout in.pdf out.txt` (Git Bash) reads datasheets; pin tables
  survive, figures don't. st.com needs a desktop browser user agent with curl.

## 4. pcbnew recipes (KiCad 9 API)

Units are nanometres: `MM = pcbnew.FromMM`, `pcbnew.ToMM`. Y points down.

```python
import pcbnew
b = pcbnew.LoadBoard(path)                 # or pcbnew.BOARD() for a new one
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
net = b.FindNet("GND")                     # None if missing
t = pcbnew.PCB_TRACK(b); t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2))
t.SetWidth(pcbnew.FromMM(0.15)); t.SetLayer(pcbnew.B_Cu); t.SetNet(net); b.Add(t)
v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(x, y))
v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(pcbnew.FromMM(0.3))
v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6))   # KiCad 9: per-layer padstack (older: SetWidth(w))
v.SetNet(net); b.Add(v)
fp = b.FindFootprintByReference("U4")
for p in fp.Pads(): p.SetNet(b.FindNet(...))    # change a pad's net (pin swaps)
b.Save(out_path)
```

- Footprint from a library: `pcbnew.FootprintLoad(pretty_dir, name)`, then
  `SetFPID(LIB_ID("ChessBoard", name))`. Load library footprints **before**
  removing anything from the board in that process.
- Bottom side: `b.Add(fp)` **first**, then `fp.SetLayerAndFlip(pcbnew.B_Cu)`,
  then position/orientation, then pad nets. Flipping a footprint not on a board
  crashes Python with no traceback (exit -1073741819). A script that prints
  nothing and exits has crashed: run it directly and print `$LASTEXITCODE`.
- Copy a footprint between boards with side, pads, text and model:
  `f2 = pcbnew.FOOTPRINT(f_src); target.Add(f2)`, then set position and re-assign
  every pad's net on the target board.
- **One process per destructive pass.** After removing footprints KiCad's Python
  becomes unreliable for the rest of the process (`update_tiles_link.py` runs
  `strip` and `add` as separate processes). After `b.Remove(zone)`,
  `b.GetTracks()` can fail; after `ImportSpecctraSES`, save and continue in a new
  process.
- **Zones crash easily.** `zone.SetOutline(new)` + save segfaults (exit 139), so
  does removing a zone and saving after adding others. Build the shape in a
  separate `SHAPE_POLY_SET`, then copy points into the zone's own outline
  (`o = z.Outline(); o.RemoveAllContours(); o.NewOutline(); o.Append(x, y)`).
  Reshape zones instead of deleting them (`tools/nfc_keepouts.py`).
- Fill data: `z.GetFilledPolysList(layer)` → `OutlineCount()`, `Outline(i)`,
  `HoleCount(i)`, `Hole(i, h)`; `SHAPE_POLY_SET.Contains(pt)` respects holes.
  A pad joined by thermal spokes does **not** have its centre inside the fill:
  test points on the pad's outline grown by ~0.05 mm
  (`p.TransformShapeToPolygon(sp, layer, grow, maxErr, pcbnew.ERROR_OUTSIDE)`).
- Pad geometry: `p.GetPosition()`, `p.GetSize(layer)`, `p.IsOnLayer(layer)`,
  `p.TransformShapeToPolygon(...)`. Courtyards: `fp.GetCourtyard(pcbnew.B_CrtYd)`.
- Linked footprints (from "Update PCB from Schematic") have a non-empty
  `fp.GetPath().AsString()`; generators must refuse to overwrite them. Link from
  a script with deterministic UUIDs (`tile_netlist.symbol_uuid`, `inst_path`).
- **Page size and stackup** aren't in the API: `kicad_common.save()` edits the
  saved text, then reloads and re-saves through KiCad.
- "duplicate image handler" lines are noise; `grep -v` them.
- Default rules here: netclass track 0.2, clearance 0.2, via 0.6/0.3; board
  minimum track 0 (0.15 mm bus tracks pass); copper to edge 0.5; hole to hole
  0.25. GND pours: zone clearance **0.5**, min thickness 0.25, thermal gap and
  spoke 0.5.

## 5. Schematics from scripts

No Python API: a `.kicad_sch` is S-expression text. Working examples:
`tools/make_nfc_sch.py` (fed by `nfc_netlist.py`), `tools/make_tile_sch.py`
(fed by `tile_netlist.py`), and `tools/sync_root_sheet.py` for sheets the user
has edited.

- One netlist module feeds both board and schematic, so references and nets
  match and "Update PCB from Schematic" links instead of duplicating.
- No wires: a label exactly on each pin end, `(x + pin_x, y - pin_y)` at
  rotation 0 (library Y up, sheet Y down). Global labels for shared nets, local
  labels inside a sheet (KiCad names them `/Sheet/NET`). No-connect pins get
  `(no_connect ...)`; KiCad names that net `unconnected-(U101-TAD2-Pad12)`.
- Every symbol used must sit in the sheet's `(lib_symbols ...)` as
  `Library:Symbol`; a symbol that `extends` another must be flattened (one
  harmless `lib_symbol_mismatch` warning). `sync_root_sheet.py` adds missing ones.
- Supply nets with no power output need `power:PWR_FLAG`.
- Deterministic `uuid.uuid5` everywhere; positions on the 2.54 mm grid.
- **Pin swaps / net changes on the user's sheet:** change the netlist module
  (e.g. `DEC_REMAP` in `tile_netlist.py`), run `sync_root_sheet.py in out tile`
  into staging, diff (should touch only those labels), then set the same pad
  nets on the board copy and check parity = 0. Never leave board and sheet
  disagreeing: the user's next "Update PCB from Schematic" would revert the board.
- "Update PCB from Schematic" throws away unlinked script-placed footprints.

## 6. Ground pours, keep-outs and the coils (lessons)

- The coil keep-outs are **rule areas that block pour only** (tracks and vias are
  allowed): an octagon per coil (B.Cu 3 mm, F.Cu 6 mm outside the coil copper)
  plus a 1 mm slot running west from each row of coils to the tile's west edge.
  The slots stop any pour ring round a coil. The user asks that nothing enter
  the octagons; DRC won't flag it, so check it yourself
  (`tools/spi_route/checks.py`: octagons by apothem, slots by row).
- Because of the slots each tile's pour is a **comb**: rows ("teeth") joined
  only along the tile's east edge ("spine"). Anything that runs the full height
  of a tooth on both layers, or fills the spine on both layers, cuts ground off.
  Keep the long bus runs on one layer (here F.Cu) so the other (B.Cu) stays one
  connected plane; leave B.Cu gaps at the ends of B stubs and by the board edge
  (vias ≥ ~0.75 mm in from the edge clearance).
- Two B.Cu groups leaving a part on both sides and converging below it close a
  pocket under the part: anything in it (C11's ground pad, the user's future
  traces) is trapped. Send one side through vias instead.
- A via within ~0.8 mm (0.3 radius + 0.5 zone clearance) of a pad's thermal
  spoke path removes that spoke: vias under ICs cause `starved_thermal`, and a
  pad boxed by stubs and vias becomes a dead island (R15's ground pad, fixed by
  re-angling the stub).
- **A long B.Cu run across a tooth cuts it off** (A1-D4, 2026-11-28: the user's +3V3 run at
  y 125.6 plus the east-end lanes left the a3–d3 reader strip as several ground islands). Fix in
  this order: (1) stitching vias where an island's fill overlaps the main fill on the other layer
  (≥ 0.45 mm inside both fills, ≥ 1 mm from other holes, outside courtyards and rule areas);
  (2) short GND traces with `astar_route.py`, slot rows closed with `noB`/`noF` so no GND crosses
  a slot; the router only targets copper items, so give it `pt:` targets sampled inside the main
  fill; (3) a 1–2 mm stub where two fill pieces nearly touch. Routing another net afterwards can
  split the pour again (a +3V3 trace did): re-check islands after every routing step.
- **Power along a band cuts it too** (2026-11-28): a +5V trace running along a tooth splits it lengthwise; both halves must still reach the spine. Enter the tooth from the spine end, or hug the board edge; never leave a pocket (J3's ground pads!) on the side that loses the spine. A J3 sitting in the tooth's spine passage (A5-D8's SE corner) leaves no room: there the tooth was joined at its far end instead (documented in AGENTS.md as ring-free only while the corner stays closed).
- KiCad 9 Python: after `b.Remove(item)`, iterating `b.GetTracks()` again in the same process gives broken proxies (`'SwigPyObject' object has no attribute ...`): collect everything to remove in one pass, remove at the end, save, and rerun in a new process if more passes are needed.
- **Copying one loaded footprint repeats its UUIDs** (2026-11-28): `pcbnew.FOOTPRINT(lib_fp)` copies keep the
  library object's UUIDs, so 60 copies share one; DRC then names every copy after one of them. Load the
  footprint afresh (`pcbnew.FootprintLoad`) for every instance.
- **A via under a pad takes the pad's net** after save/load (free-via net update): a GND stitching via under a
  new LED pad became that LED's net. Move vias out from under new pads before placing.
- **NPTH slots count as board edge** in DRC: copper needs the 0.5 mm edge clearance (`copper_edge_clearance`),
  and board silk over them reports `silk_edge_clearance` / `silk_over_copper` (cut the silk back).
- `make_boards.py` `--silk-strip`/`--silk-add` take `TILE_ONLY=<tile>` and `TILE_BOARD=<copy.kicad_pcb>` to redraw
  a copy's front silk and back tile ID instead of the real tile; pass 2 also rewrites the overview board.
- **Adding a part to the tiles' root sheets (2026-12-05):** use `sync_root_sheet.py --add-at REF=x,y` (and `--note`) on
  all four, not `make_tile_sch.py --root-only`: regenerating a root sheet drops the LEDs sheet block that
  `led_route/led_sch_board.py` added (parity jumped to ~135 on the three generated tiles). Board side: load the
  footprint fresh per part, `SetPath(T.fp_path(tile, None, ref))`, copy L1's sheetname/sheetfile, pads on
  `T.nc_net(...)` nets for no-connect pins, refill in its own process. Example: `L2`-`L5` magnet targets.
- **Swapping a part for another footprint on the user's tiles (2026-12-06, L1-L5 to the FXL0420).** Don't patch the board footprint in place (SetFPID + model path): DRC's `lib_footprint_mismatch` (a warning in these projects) compares it with the library. Replace it with a fresh `FootprintLoad` copy instead: `tools/swap_mag_targets.py` records place, side, angle, symbol path, sheet name/file, field placement (position, layer, size, mirror, justify) and pad nets to JSON and removes the parts (`strip`), then adds the new ones in a second process (`add`; removing footprints breaks KiCad's Python for the rest of a process), then refill in a third. Fields and notes on the root sheets: `sync_root_sheet.py --text "old=>new"` after changing `tile_netlist`. Check with a before/after compare of the parts (only fpid, value, LCSC, model and description should differ) and DRC/parity/ERC counts against a baseline on the same staged copy.
- **JLC order files (2026-12-06, `fab_tiles.py`).** CPL from the footprint origin (x, -y) and `GetOrientationDegrees()` matches `kicad-cli pcb export pos` exactly (checked on 735 bottom parts), **but neither is what JLC wants**: JLC's placement preview had the ICs 90/180 degrees off, the side LEDs turned and 0.57 mm off, and every bottom part at 45 degrees (LED caps) across its pads. JLC places its own (EasyEDA) footprint per LCSC number and reads a bottom angle counter-clockwise from below, so the CPL is now `R = (180 - theta + alpha) mod 360` at JLC's footprint origin, alpha and origin per LCSC number in `tools/jlc_rotations.json` (from `KiCad/tools/jlc_fit.py fit` on JLC's pads in `tools/jlc_footprints.json`); fitted on 14 parts read off the preview with no other constant. alpha is per part, not per package (SOT-23-6: C6650 180, C7519 270). `fab_tiles.py` runs `jlc_fit.py check` on every CPL (all four tiles: 0 misplaced, worst 0.29 mm, which is JLC's pads differing slightly from ours). Missing JLC footprints: C883487 (the 270 nH, JLC has none: entered as a plain 0603) and six passives the rate limit stopped (C12530, C15195, C25905, C25105, C25741, C25101: copied from the same-size ones fetched). U10 (ESP32, Standard-PCBA-only at JLC) is now hand-soldered like J2 and left out of the BOM/CPL. To test the CPL against the Gerbers, parse the bottom-paste Gerber's D03 flashes and check every CPL part has one nearby (big parts like SOT-223 or a 13 mm speaker have their nearest pad 3-7 mm out). To spot footprints whose origin isn't the body centre, use the Fab-layer outline, not `GetBoundingBox()`: the ESP32's antenna keep-out drawing makes it look 7 mm off. Leave hand-fitted parts (here J2, excluded from the position files) out of the BOM too, so JLC's BOM and CPL agree. **LCSC numbers (2026-12-06):** the reader cell was copied from the 2x2 test board, whose parts were matched by hand on JLC's site, so 21-22 lines per tile had no number; they're now in `tools/jlc_parts.json` (looked up with `KiCad/tools/jlc_search.js`), and `fab_tiles.py` refuses to finish with a blank line. The hand matches of the test board's order aren't recorded anywhere, so the table's 270 nH, 2.2 ohm and RF caps may differ from what's on the test board.
- **Back tile ID in the border (2026-12-05):** `tile_id_pieces` places five pieces along each tile's two outer
  edges (rank side in the label row, `ID_ROW` 9.5 mm; file side `ID_ROW_V` 17.5 mm in, user's ask; bottom tracks under silk are fine, pads are not); the strip pass removes every board-level B.Silkscreen drawing whose centre is outside the playing area
  (plus the old street ID), so never hand-draw back silk in the border of a tile: `-SilkOnly` would delete it.
  Free gaps were found by scanning the row (band ±1.75 mm, 0.6 mm clear of bottom pads, courtyards, vias).
  To move a piece, measure its clearance to bottom pads/courtyards/vias/B tracks at several depths on all four
  tiles first (the +5V runs at 14-16 mm on the east-edge tiles decide it), try it with `TILE_ONLY` +
  `TILE_BOARD` on copies, then `-SilkOnly`.
- Coils on F.Cu (2026-11-28): `tools/coils_to_top.py` moves the spiral up, the bridge down and
  puts a via in the outer lead; F.Cu traces must now keep out of the coils (they used to cross on
  the other layer).
- Find islands with `tools/kicad_debug/gndislands.py` and look at
  `plotfill.py` (each fill polygon a different colour). DRC's unconnected list
  is the final word.

## 7. Routing by script (the A1-D4 SPI bus, `tools/spi_route/`)

The bus was routed by a purpose-built generator rather than an autorouter, to get
neat bundles. What it taught:

- **Topology first.** Map the "rooms" the copper can reach: here every reader's
  room is closed by slot lines (north/south) and reader cells (east/west), so a
  bus must cross slots between coils (at right angles, midway) and can only run
  along the street between octagon flats (B 14 mm, F 8 mm wide).
- **A bus passing a pin row can't tap several pins on one layer** (lines would
  have to swap order). Put the trunk on one layer and drop one via per pin
  (5 per ST25R100). Splitting a multi-line bundle in two on one layer is also
  impossible: use vias, ideally on lanes you need anyway (B1/C1's lanes).
- **Pitch with 0.15 mm tracks:** 0.35 where lines just pass (dense), 0.65 where a
  0.6 mm via sits on a line (via to neighbour line needs ≥ 0.575 centre
  distance), lanes to a via row 0.65 apart.
- **Bundles = a centreline + offsets** (`geom.offset_path`, miter joins keep
  perpendicular spacing through 45° turns; offset sign = right of travel in
  screen coords). Pitch changes use `geom.fan`, which staggers 45° jogs: lines
  moving east are scheduled east-first, west-movers west-first, then each start
  is pushed until every pair keeps ≥ 0.35 mm (parallel diagonals at horizontal
  pitch h are only h/√2 apart).
- **Use free pin swaps.** The 74HC154's outputs are interchangeable, so they were
  reassigned (`DEC_REMAP`) to leave U4 in bundle order: ~15 vias saved.
- **B.Cu can pass under F.Cu freely;** use it to reorder (route a line further
  on B before its via) instead of adding hops.
- Workflow: generate `route_all.json` (plain Python) → `apply_route.py` adds
  tracks/vias and pad-net changes to a board copy (KiCad Python) → `refill.py` in
  a new process → DRC diff vs baseline → plot (`plotnew.py`) → iterate.
- Measured clearances to check before applying: track/track centre 0.35,
  via/track 0.575, via/via 0.8, pad tip to via centre ≥ 0.5, copper to keep-out
  edge ≥ ~0.08.

### LED data chain on A1-D4 (2026-12-02, `tools/led_route/`)

59 of the 63 SK6812SIDE-A data links routed to match the user's hand-routed ones
(details and what's left in AGENTS.md → *LEDs*). What it taught:

- **Standardise first, then route.** Measure the room the user left between LED and coil on
  their routed corners, put every LED and cap at that one standard position per corner, and
  build each link from fixed **port templates** (`ledtpl.py`): which way DOUT leaves / DIN
  enters per corner, the in-front lane (u = 21.69 mm from the coil centre, 1 mm clear of the
  slit copper), a via just in front of a pad, a "rev" run back along the lane. The router
  (`led_route.py`, astar_route plus a parallel-segment fix) only fills the gap between two port
  ends (`mkjobs.py` writes the stubs as `extra` and the job with `pt:` terminals).
- **LED lanes and the ground comb.** A row of LEDs on B, with lanes along the square sides,
  cuts the band's B pour tooth lengthwise. Rules that kept the comb whole: never cut a band's
  neck to the east spine or the spine itself (LD47 under the d1 taps hops to F;
  LD28/LD16 run their band-2 stretch on F); after each batch refill and run `gconn.py`;
  rejoin every cut-off piece with one stitch via inside its band (`autostitch.py`, 14 on A1-D4);
  a pocket fenced by a lane can strand a decoupling cap (C9): give it its own trace + via.
- **Where the router says NO ROUTE with a tiny expansion count** (< ~1000 nodes), the start
  is walled in. On A1-D4, b3 SE and b2 NE sit in pockets closed on both layers by U4's
  fan-out; no chain order reaches them without moving bus copper. The b/c street south of the
  centre can't be crossed: F holds the bus bundle (x 138.5–149) and B two +3V3 runs.
- `chainof.py board` prints the chain as the board's nets have it (DIN/DOUT pad nets), with
  routed/unrouted marks: use it, not `tile_netlist.led_chain`, which may differ from the tile.

### LED power on A1-D4, easy part (2026-12-02, `tools/led_route/pw*.py`)

- **Do the local links first, by plain geometry** (`pw1.py`): a straight VDD→cap track per
  LED where it clears every other net (`GetEffectiveShape(layer).Collide(shape, clr)`), and per
  GND pad off the main ground the shortest tie: a track into a main fill piece on its own layer
  (fill shrunk by half the track width + margin) or a via whose other side lands in a main piece
  (shrunk by via radius + margin), ≤ 3 mm, so it stays inside its band (ring-free).
- **Connectivity doesn't see pad→track→pad as "connected pads"**: `GetConnectedPads(pad)`
  missed the cap at the far end of a fresh track, so a second run duplicated all 63 links.
  Skip by comparing endpoints with the existing tracks (fixed in `pw1.py`); `dedupe.py` removes
  exact duplicates (same net, layer, width, endpoints). It also found 18 doubled RFI1 stubs from
  the 2026-11-21 via-move copy.
- **Router jobs for a power net on the comb:** give every job the slot lines as walls
  (`[20, y-0.4, 241, y+0.4]` for y = coil centres) so it can never cross one; check with
  `slotx.py` afterwards. Small windows per junction (±13 × ±11 mm) keep the runs local.
- **+5V runs cut ground just like the LED data lanes**: refill, `gconn.py`, `autostitch.py`.
  A run down the east edge cut the spine and left the d3 reader's ground with no overlap to
  stitch: keep power off the spine (`rm5.py` removes new +5V in a box against a reference board).
- Feeds into a band with no +5V of its own (bands 2–4 on A1-D4) are not "easy": they need a
  bead or a run that never crosses a slot line, which means a plan per band, not a router pass.

### LED +5V in the user's pattern (2026-12-03, `tools/led_route/pw3.py`)

- **Spot the user's edits first:** `bdiff.py old new` lists every track/via/footprint/zone that differs
  between the board you applied and the one they saved. Then copy their moves, not your own plan.
- **The F corridor between two coil rows is a ground passage.** The upper coil's two leads come down on F
  in a "V" whose tip sits at the coil's x, about 1 mm above the row line; the band's F ground passes under
  that tip. An F track through the middle of the corridor closes it (on A1-D4 it cut U2's whole band-1
  west off the board). Hops go along the corridor bottom (the user's y 124.1 / 173.4), forced with noF
  rects over the upper part of each corridor. In band 1 the corridor bottoms hold reader parts on F, so
  those groups were fed down the streets instead.
- **Street runs that cross a slot line** (the user's x 146.12, 46.6, 90.5) are one straight segment
  beside the data lane: a bead can go in later. Each one can also shut a band's ground in, together with
  the junction's horizontal links: a feed up the b/c street plus the user's x 90.5 left the a2 and b2
  readers with no way to the main ground. Check `gconn.py` after every feed, not at the end.
- **Never in the east spine:** a vertical between two east-edge LEDs cut the whole south half off.
- **Keep the +5V a tree** (one feed per island): `loops.py board +5V` reports any closed loop and the
  coils it encloses.
- **autostitch seeds "main" at U2.** If the cut isolates U2's own corner, everything else looks off-main
  and the stitcher can't help: look at the cluster sizes before trusting its summary.
- **Router fix:** a terminal list with several `netbox:` entries used to keep only the last box (each
  box filtered everything collected so far); `astar_route.py` now takes their union.

### Checking a hand-routed tile (2026-12-04)

- DRC's GND "unconnected" items under-tell the damage: one item per cut-off *cluster*, and a cluster can be a whole reader area. Run `led_route/gconn.py` on a refilled copy; anything but `LED ...` lines is a reader cut off.
- To find *what* cut it, undo the user's changes one group at a time on a copy: `bdiff.py old new` → `bdiff.json`, then `led_route/revert.py in out bdiff.json NET...` (env `BOX=x0,y0,x1,y1` limits it to an area; set `MSYS_NO_PATHCONV=1` in Git Bash or `/LEDs/...` gets mangled), refill, `gconn.py`. On A1-D4 single nets changed nothing; the +5V by area did.
- **F corridor-bottom +5V runs are not always safe.** In a band where the F pour is the only link past a coil's lead V (because B is fenced by the reader row and its +3V3 row), a run along y = coil row + 27.45 closes it. Check each one with gconn; a hop of the run down to ~1 mm from the next octagon (y row + 28.4) may reopen the strip (untested).
- **A corridor run under a +3V3 F join goes below it, not beside it.** On A1-D4 the d-file band-3 +5V at y 172.45 sat 0.8 mm under the user's +3V3 F at y 173.25 and together they walled the corridor (c2 reader lost ground); moved to y 174.6 with 45° ends it left the strip open. Moving it *onto* y 173.4 shorts the +3V3.
- **Neck math for a run past a coil's lead V.** The tiles' GND pours keep 0.5 mm from other copper and need 0.25 mm minimum width. Under b3's V the only F path is the strip between the /B3/AGD via (115.24, 121.15) and LINK_MISO (y 123.2): ~0.68 mm of pour. A run through it must leave ≥ 0.25 mm: 0.15 mm at y 122.83 (0.22 mm off the LINK lane) works, 0.3 mm doesn't. Put the B→F hop via *west* of the neck (a via in the neck plugs it).
- When testing "is this run the cause?" with `rmx.py`, remove its vias too (it only removes tracks with both ends in the box): a leftover via in a neck looks like a second cause.
- **Nothing on B along the east edge between bands**: the B spine is the only place bands meet (F there carries the bus).
- A stray slit pad with no reference (a footprint the user split off) is parity's only complaint; fold it back into its square's `SL<n>` (`q = pcbnew.PAD(p); sl.Add(q); q.SetPosition(...); q.SetOrientationDegrees(...); q.SetNetCode(0)`, then remove the stray footprint).
- The router can't rejoin a cut-off pour by itself: it routes track to track, so a GND job from a pad to a point in the main pour goes the whole way (83 mm). Fix the cut instead.

### Ferrite beads at the LED +5V slot crossings (2026-12-05, `tools/led_route/fb_*.py`)

- Find the crossings with `slotx.py board +5V` (only those west of every coil need a bead; the east-edge ones enclose none). Each became one 0603 bead (`ChessBoard:L_0603_1608Metric`, Murata BLM18KG601SN1D) on B, **centred on the slot line at the run's x**, pads along the run (±0.7875 mm), the crossing track split onto the pads. No new routing except where the crossing was on F (FB6): a via 2 mm each side of the bead and 0.5 mm stubs.
- `fb_place.py` → `fb_nets.py` (own process: orients pad 1 toward J3.5 and puts each fed run on `5V_FB<n>`, by connectivity islands) → `spi_route/refill.py` → `fb_sch.py` on the tile folder (relabels the LED/cap 5 V global labels by their deterministic UUIDs, adds the bead symbols with PWR_FLAGs, relabels U7/C12 on the root). Then DRC with parity, ERC, `gconn.py`, `loops.py` on every 5 V net, `slotx.py` on all of them, `p5pic.py` (knows the bead nets).
- Check a bead's courtyard against big neighbours: FB3 hit the speaker LS1's (0.16 mm, bodies ~1 mm apart). Fixed by putting both a-file west runs at x 46.8 and both data lanes (LD60, LD58) at x 47.6, so the two beads sit alike; a 0603's pads (±0.475 mm across the run) need the next lane's edge ≥ 0.2 mm away.
- Beads chain: on A1-D4 band 3's east LEDs sit behind four (FB3 → FB5 → FB7 → FB8). With ~0.15 Ω each and the 0.25 A LED budget that's ~0.15 V at worst.
- `tile_netlist`'s `LED_BEADS`/`LED_5V` (the 2026-11-28 plan, FB1-FB6) are stale like `LED_WALK`: the tile and its schematics are the truth now. Don't run `make_led_sch.py` on A1-D4.

### Adding slits next to existing copper (2026-12-05)

- A slit is a PTH oval with a 0.25 mm copper ring on both layers, so it dents both pours (0.5 mm clearance, 0.25 mm minimum width): a pour strip beside a dash needs >= 1.25 mm from the slit copper to the next copper, or it vanishes. Check every added dash with `led_route/gconn.py` after a refill, not only DRC: DRC passes while a reader's ground goes floating.
- d1's inner E side on A1-D4: the strip between the B keep-out and the +3V3 vertical (x 238.3) was band 3's only ground neck to the spine. Fixed by sliding the vertical to x 239.3 and extending both 45° diagonals along their own lines (y = x - 54, y = -x + 444): end points move, no new segments. Look for that first when a straight run with 45° ends is in the way.
- A dash that sits on a run (overlap or < 0.2 mm) needs the run re-laid; with F full of bus and the east spine closed on B, that's the user's call (d1 outer NE/SE, b3 SE, d3 NE).
- `place_slits.py`'s label test is a bounding box: it drops the inner NW 4th dash although it clears the glyph by 0.4-0.6 mm. The tile now carries them, so the tile is the truth; don't rerun `place_slits.py` on A1-D4.
- Scratch tools from this pass (scratchpad, not kept): `full.py` (pattern vs board, why each dash is missing), `add.py` (add dashes to SL<n>, snap a near one onto the pattern).

### The last corner slits (2026-12-05: b3 SE, d3 NE, d1 SE, d1 NE)

- **Check a hand-placed LED and its slits in the LED's (u, v) frame** (`ledgeo.frame(ref)`: u out along the diagonal, v across, +v = pad 1). The user's d3 NE looked fine in KiCad but was 0.46 mm behind / 0.25 mm sideways, the dashes 0.6 mm along the rim off the pattern, and both dashes sat on two F bus lanes (a short DRC reports, plus mask bridges). Compare against `sl/full.json` (pattern) and the standard LED spot, not by eye.
- **LED pad 1 and pad 4 have L-feet** reaching v ±2.3 mm at the back: a via or track passing behind the LED must clear the foot, not the pad's rectangle. That's what failed first at b3 SE (the 5V via).
- **Moving a bundle off a rim:** shift every lane by the same amount perpendicular to the rim, then re-join each lane's 45° end to its own vertical at that vertical's x (moving only the diagonal left 1 µm MISO/MOSI clearance errors where the ends no longer met square). Move the tap vias with the lanes and check the neighbouring parts' courtyards (R8/U5, C842/D802 at d3 NE).
- **Pushing an LED out** (d1 NE, 0.4 mm) frees room in front of the slits for lanes: +3V3 and LD48 run as lanes at 21.82 / 22.23 mm from the coil centre, between the slit copper (21.5) and the pads.
- **Script pattern that worked** (scratch `lib5.py`): snapshot every track first, mark removals in a list, add new copper, then remove the marked tracks, then footprints, then save, all in that order (see KICAD_SKILLS.md on `Remove()`). Match endpoints with a 2 µm tolerance: the board rounds to 4 decimals, hand-typed values to 3.

### Copying A1-D4's LEDs to the other tiles (2026-12-05)

- **Transforms:** E1-H4 = (x − 24, y); E5-H8 = (264 − x, 264 − y); A5-D8 = (288 − x, 264 − y). On the turned
  tiles a corner digit k becomes (k + 1) % 4 + 1 (NW↔SE, NE↔SW); `SL<n>` needs its square index mapped too.
  Each tile has its own J3 corner, so the LED-less corner moves: drop that LED/cap and add the image of A1-D4's
  d4 NE where it lands on a real corner (E1-H4 h4 NE, A5-D8 a5 SW), then renumber the chain nets after it.
- **Removing footprints in the same process as track edits fails** (`b.Remove(fp)` after track removals):
  remove footprints in a process of their own first (`edg1.py`), edit tracks in the next.
- **New footprints from a neighbour:** `g = src.Duplicate(); b.Add(g)` (fresh UUIDs), then `SetReference`,
  `SetPosition`, `SetPath(KIID_PATH(T.fp_path(tile, "LEDs", ref)))` and every pad's net.
- **`sync_from_a1.py` can put a net on a copy that touches the target's own copper:** on E1-H4 the band-0 GND
  ties came over twice, once as GND and once as +5V (they touched E1-H4's +5V run at y 26.6). Look for items
  of one net sitting exactly on another's geometry and delete them.
- **The target tile's own copper is in the way**, not just A1-D4's: E1-H4's J3→U2 +5V ran along the north strip
  where A1-D4's band-0 LEDs go, its U3 strap was overwritten by the sync, and its +3V3 from U2 ran through
  h2 NE's LED. Check DRC shorts first; they point straight at these.
- **Keep the B north strip wide:** a 0.6 mm run along the board edge leaves a 0.7 mm sliver of pour; that sliver
  was the only B path from J3's ground to the spine. Run it on the other side of the LED lanes instead.
- **A 180° image moves east-edge runs onto the west edge:** on A1-D4 a +5V run down the east strip (x 239.35)
  crosses a slot line east of every coil and needs no bead; on E5-H8 / A5-D8 the same run lands at x 24.65 / 48.65,
  west of the whole row, and does need one. Check slot crossings on each tile with its own slot rows
  (y 45/95/145/195 south, 69/119/169/219 north) and its own east limit, not A1-D4's (`slotx.py` has A1-D4's
  rows built in; the scratch `slotx4.py board tile` took the tile).
- **Staging with 3D models:** a scratch `stage/product/Tile <name>/` plus a junction `stage/lib` → `PCBs/lib`
  (`New-Item -ItemType Junction`) makes `${KIPRJMOD}/../../lib` resolve, so renders show the parts and DRC
  finds the footprint library.
- **Schematics for copied tiles come from the board:** `tools/led_route/led_sch_board.py board tile tiledir`
  writes `leds.kicad_sch` (LEDs in chain order, caps, beads with PWR_FLAGs, every label = the pad's net) and the
  root block. The non-master root sheets are still generated: `make_tile_sch.py --root-only --tiles-dir <staging>`
  (the staging folder needs a `Tile A1-D4` folder too, or it stops at the first tile). Check ERC and
  `--schematic-parity` in staging with the candidate board copied in as `Tile <name>.kicad_pcb`.
- **The last LED's unused DOUT net is named after its ref** (`unconnected-(D1603-DOUT-Pad3)`): a copied one keeps
  A1-D4's name and shows up as a parity `net_conflict`.
- `run_make_boards.ps1 -SilkOnly` prints a traceback after each strip process (KiCad's Python breaks after
  removals); the strip was saved before it. Compare F.Silkscreen drawing counts with the `before-octsilk` backup
  to be sure nothing doubled.
- `p5pic.py board out.png <tile>` draws any tile's LED 5 V map now (coil centres from `tile_netlist`).

## 8. Tool inventory

`KP` = KiCad's Python, `Py` = system Python, `PS` = PowerShell wrapper.

### Board, footprint and library generators

| File | Run with | What it does |
|---|---|---|
| `tools/kicad_common.py` | KP | Shared helpers: `Art` (lines, rects, text as polygons), polygon booleans, `outline`, `circle`, `save()` (page size/stackup via text), `write_project()` |
| `tools/paths.py` | any | Folder map (PCBs/product, staging, lib, CAD...), `tile_dir()`, `lib_rel()` |
| `tools/make_boards.py` + `run_make_boards.ps1` | KP / PS | Tile art (silkscreen, outlines, holes) for the 4 tiles + overview. `-Force` to overwrite; never on user-edited tiles |
| `tools/make_reader_tiles.py` + `run_make_reader_tiles.ps1` | KP / PS | First placement of the 64 readers on the tiles from A2 of the test board. Can't be rerun now |
| `tools/update_tiles_link.py` | KP | Option B root circuit: `strip` then `add` (separate processes), positions in `MASTER` |
| `tools/add_link_parts.py` | Py | Writes the link/root-part footprints and symbols into the library |
| `tools/apply_tiles_staging.ps1` | PS | Swaps staged tile boards and root sheets in after a backup; refuses if KiCad is open or a tile was saved after staging (`-IgnoreOpen`) |
| `tools/spi_route/sync_from_a1.py` | KP | Makes a tile's copper match A1-D4's inside the squares and S/N border (shift / 180° transforms, nets renamed per square), leaving +5V, LINK_* and the J3 corners alone; `--dry` to preview |
| `tools/spi_route/u3_lanes.py in out` | KP | (2026-12-01) A1-D4's U3 move: turns U3 −90°, places C10/R5, lays the U3→U4 decoder bundle as B stubs + staggered vias + five straight F lanes (0.36 mm pitch) down the b/c street to y 103. One-off; the ends were routed with `astar_route.py` at margin 0.005 from staggered lane bottoms |
| `tools/spi_route/dangle_box.py in out x0 y0 x1 y1 NETS` | KP | Removes tracks/vias of the given nets that dangle inside a box, repeatedly (a via counts as connected when a track reaches its pad, not only its centre). Used after `sync_from_a1.py` to strip copper for parts a tile doesn't have (the LED gate) |
| `tools/spi_route/u3_straps_turned.py in out E5-H8\|A5-D8` | KP | U3's address-strap copper on the turned tiles (addresses 7 and 6) plus links the 2026-12-01 sync dropped there. **`sync_from_a1.py` overwrites the strap pins with A1-D4's all-GND copper: redo the straps after every sync** |
| `tools/place_leds.py` | KP | Places a tile's LEDs (SK6812SIDE-A), their 100 nF caps, the light-slot pairs and the LED gate parts on a board copy, from `tile_netlist.led_chain`/`led_parts` and `tools/led_layout.json` (per-corner nudges, gate spots); finds each part's orientation by measuring its pads after the flip |
| `tools/make_led_sch.py` | Py | Writes a tile's `leds.kicad_sch` (labels at every pin, linked UUIDs, the ferrite beads and a PWR_FLAG on each bead-fed 5 V net) and adds its sheet block to the root if missing |
| `tools/place_slits.py board tile [--skip f] [--report f] [--dry]` | KP | The LED light slits (0.5 mm plated, dashed, along both octagon rims; geometry in `tile_netlist` `SLIT_*`): one board-only footprint `SL<n>` per square, unnumbered PTH oval pads, mask opening = hole. Leaves out dashes at the label, at the LED-less board-centre corner, and wherever they'd touch other copper or a courtyard (LEDs excepted); prints what it left out. Execs `make_boards.py`'s preamble for the art helpers (rename nothing it defines: its `TILE` is 224) |
| `tools/led_prep.py in out tile` | KP | Readies placed LEDs for routing: pad nets from `led_parts` (chain order, per-band 5 V), the LED "cell" (a via in front of DIN, VDD and DOUT, bottom stubs, the 100 nF moved onto the VDD line) tried in ~35 shifted variants against all copper and courtyards, the beads from `led_layout.json` "beads". Prints the LEDs it couldn't fit (left to the router) |
| `tools/led_jobs.py tile in out jobs.json` | Py | Router job file for the LEDs (A1-D4 so far): 5 V spine trunk, band feeds, row chains (0.5 mm, slot lines as walls), band-0 drops, data links (0.2 mm), the gate's nets. Run with `spi_route/astar_route.py` |
| `tools/make_led_model.py` | FreeCAD | Builds `SK6812SIDE-A.step` with colours written into the STEP |
| `tools/make_speaker_model.py` | FreeCAD | Builds `KLJ-01304T-08R07W.step` (the speaker) from the datasheet drawing |
| `tools/step_colours.py` | FreeCAD | `export_coloured(parts, out)`: exports solids and writes a colour on each (styled items), shared by the model builders |
| `tools/coils_to_top.py` | KP | Moves a tile's 16 reader coils from B.Cu to F.Cu (bridge to B.Cu, via in the outer lead) after checking no other net's F.Cu copper is near; `--check` dry run |
| `tools/copy_tile_square_edit.py` | KP | Repeats a hand edit on one square across all 64 (north tiles turned 180°) |
| `tools/make_link_post.py` + `run_make_link_post.ps1` | KP / PS | Link post PCB from the tiles' pad positions, autorouted |
| `tools/make_nfc_test.py` + `run_make_nfc_test.ps1` | KP / PS | NFC 2×2 test board (coils, readers) from `nfc_geom.py`/`nfc_netlist.py` |
| `tools/place_nfc_test.py`, `relayout_reader.py`, `copy_reader_layout.py`, `copy_reader_routing.py`, `tighten_reader.py`, `vrd_to_3v3.py` | KP | Test board placement/routing copies and one-off edits |
| `tools/nfc_keepouts.py`, `nfc_top_keepouts.py` | KP | Coil keep-out octagons and slots (B.Cu and the F.Cu A/B test) |
| `tools/route_nfc_test.py` + `run_route_nfc_test.ps1` | KP / PS | Freerouting autoroute of a copy (`-Rebase`, `-Apply`); Freerouting 2.5.0 + Java in `tools/vendor/` |
| `tools/fab_nfc_test.py` | KP | JLCPCB Gerbers, drill, BOM, bottom CPL from a refilled copy |
| `tools/fab_tiles.py [tile ...]` | KP | JLCPCB order files for the tiles: `Tile <name>/fab/` Gerber zip (G85 slots, PTH/NPTH apart) + `BOM-CPL/` (BOM, CPL, README with order settings and where the LCSC numbers came from); exits with an error if a BOM line has no LCSC number |
| `tools/jlc_rotations.json`, `tools/jlc_footprints.json` | data | JLC CPL angle offset and origin per LCSC number (`KiCad/tools/jlc_fit.py fit` output), and JLC's own pad centres they come from (`jlc_search.js` `eefp` on easyeda.com). A new part needs both, or `fab_tiles.py` stops |
| `tools/jlc_parts.json` + `jlc_parts.py` | Py/KP | LCSC numbers for value + footprint pairs that carry no `LCSC` field (the reader cell, root passives, ST25R100, crystal, LDO); `fab_tiles.py` and `fab_nfc_test.py` fill blanks from it. Add a line when a new pair turns up blank |
| `tools/make_pieces.py` + `run_make_pieces.ps1` | KP / PS | Imports inbox STEP/footprints/symbols into `PCBs/lib/` and builds one round piece board per part (`pieces.json` model offsets) |

### Netlists and schematics

| File | Run with | What it does |
|---|---|---|
| `tools/nfc_netlist.py` | Py | Test board circuit: single source of parts/values/nets |
| `tools/tile_netlist.py` | Py | Tile circuits: squares, `root_parts()` (option B), `DEC_REMAP`, deterministic UUIDs |
| `tools/kicad_symlib.py` | Py | Reads symbols and pin positions from `.kicad_sym` |
| `tools/make_nfc_sch.py` | Py | Test board schematic |
| `tools/make_tile_sch.py` + `run_make_tile_sch.ps1` | Py / PS | Tile schematics (`--root-only`, `--tiles-dir`); skips the user's A1-D4 root sheet |
| `tools/sync_root_sheet.py` | Py | Updates a user-edited root sheet in place (labels, fields, missing parts and symbols, `--text`, `--note`) |

### SPI bus router (`tools/spi_route/`, used on A1-D4 on 2026-11-22)

| File | What it does |
|---|---|
| `geom.py` | Tracks/vias lists, `poly`, `via`, `offset_path` (miter bundles), `fan` (staggered pitch changes), segment distances, `dump` (writes `route_all.json` with `PADNETS`) |
| `vtrunk.py` | `run(order, stations)`: vertical multi-line runs whose positions change between stations |
| `readers.py` | Escape template from an ST25R100's SPI pins to five lanes at 0.65 pitch (all 16 cells are identical) |
| `ab.py` | a/b trunk and the reader tap helpers (`tap`, `x_at_y`, `cut_at_y`) |
| `layout.py` | Bottom junction under the b/c trunk: B1 taps, T-split of the shared lines, hops, west/east runs |
| `east.py` | c/d branch, south-border run under the c/d hole, east-edge run with the D taps |
| `u5.py` | D4 room and the U5 hookup round the user's routing |
| `r2.py` | U3/U4 room, B3/B4 taps, U4 fan-out, `REMAP` |
| `build_all.py` | Builds everything → `route_all.json` (kept for reference) |
| `checks.py` | Coil octagon/slot check of new copper |
| `apply_route.py` | KP: adds `route_all.json` (tracks, vias, pad nets) to a board copy |
| `refill.py` | KP: refills all zones (own process) |
| `copy_route.py src tgt tile out` | KP: copies A1-D4's bus (and the U5 group's internal tracks) to another tile with that tile's transform, moves the U5 group (and on turned tiles the U3/U4 group) to match, renames chip-select nets, sets U4's pads from `DEC_REMAP`, and checks every copied endpoint lands on a pad of its own net |

Rerunning the router on the real A1-D4 would duplicate the bus: it is for
reference. The other tiles got the bus by `copy_route.py`.

**Tile symmetries (useful for any copy between tiles):** with KiCad
coordinates on each tile's own page, E1-H4 = A1-D4 shifted (−24, 0); E5-H8 =
A1-D4 turned 180° about (132, 132), i.e. (x, y) → (264 − x, 264 − y); A5-D8 =
E1-H4 turned 180°, i.e. A1-D4 (x, y) → (288 − x, 264 − y). Coils, reader cells
(north tiles' cells are turned 180°), holes, borders and the U3/U4 junction all
map; the coil slots always point west (so on turned tiles they point the other
way relative to the copy, which only changes where slots get crossed); J3 sits at
each tile's inner corner in the same orientation, so never rotate J3 (the link
post is built from its pads). Squares map file a→e/h/d, b→f/g/c, c→g/f/b,
d→h/e/a and ranks 1–4 → same / 8–5 / 8–5 for E1-H4 / E5-H8 / A5-D8.
Because J3 never turns, **J3's pad nets do not map between tiles**: anything wired
to J3 (the link lines) has to be routed per tile, not copied.

### Small grid router (`tools/spi_route/astar_route.py`, link lines 2026-11-22)

| Tool | What it does |
|---|---|
| `astar_route.py jobs.json` | KP: 2-layer A* router for a few nets on a 0.05/0.1 mm grid (8 directions, 45° turns cheap, vias where the via raster allows). Everything is in the job file: corridors per layer, `noB`/`noF` boxes, `octagon_walls` (`{"F": "B"}` lets F.Cu use the band between the two coil keep-outs), `moves`, fixed `extra` tracks / `extra_vias`, and `jobs` with terminals `REF.PAD`, `net` (any copper of the net, minus the job's own start pads), `netbox:x0,y0,x1,y1`, `pt:x,y,L`. Each route is added before the next job. Per job (2026-11-28): `width`, `via_cost`, `layer_cost` (`{"B": 3}` makes the bottom 3x dearer, so routes stay on top and the ground plane isn't cut), `walls` (rects closed for that job only: the slot lines for a 5 V net), `max_expand`. A whole-tile window at 0.1 mm takes ~15 s per job |
| `link_pieces.py A1-D4.pcb tile out.json [cut]` | KP: the user's link-line fan-in into R6–R10 on A1-D4 (below y = cut), moved to another tile with the bus transform, as router extras |
| `corner_e1.py out.json` | E1-H4's hand-laid J3/U6 corner (U6 turned 180°, D2 under J3.5, F.Cu jumpers, five lanes) as router extras |
| `trim_dangling.py in out NETS [REF:x,y] [drop:NET:box]` | KP: removes short (< 2 mm) stubs that lead nowhere, explicit drops, moves reference texts. **One pass per run** (after `B.Remove()` KiCad's Python can't list tracks again): rerun until it removes 0 |

Lessons from it:

- **Ground first.** A route through J3's inter-row region or round U6 can strand
  J3.3/J3.4/L1.1 or U6.2 on a pour island (the GND pour has 0.5 mm clearance and
  0.25 mm minimum width, so any gap under ~1.25 mm doesn't fill). Check the
  unconnected count after refill: it must drop by exactly the links added. Fix
  as the user did on A1-D4: short GND tracks to stitching vias, placed as extras
  *before* routing.
- **Exact-clearance targets.** The user's pieces sit 0.4 mm apart (0.2 mm
  clearance exactly), so their cells look blocked on the raster. The router
  ends a route one *free* cell early (grid ≤ 0.05 mm) and on net copper snaps
  the end exactly onto the centreline; a margin of 0.02–0.06 mm keeps DRC clean.
- **Order matters**; random job orders run in parallel (a small driver over
  the job file) find a working one in minutes for a corner.
- SWIG: compare items by `m_Uuid.AsString()`, not `is` (proxies differ). KiCad
  9's unconnected-item descriptions in the DRC JSON are often paired wrongly:
  trust the count, not the pairs.

### LED routing and ground tools (`tools/led_route/`, 2026-12-02)

Copied from the session's scratch folder; paths inside some scripts still point at it, so
pass file paths as arguments.

| File | Run with | What it does |
|---|---|---|
| `led_dump.py board out.json` | KP | Tracks, vias, pads (polygons) and GND fills to JSON for the renderers |
| `lz.py dump.json out.png x0 y0 x1 y1 scale` | Py | Zoomed render with a 1 mm grid; `LZL=B`/`F`/`BF` picks layers; LED pads coloured by net, GND tracks green, pad labels at scale ≥ 30 |
| `gconn.py board [out.json]` | KP | GND clusters of a filled board (union-find over pads, tracks, vias, fill pieces); prints every cluster off the main ground, marks LED-only ones |
| `autostitch.py in out [min_area] [cc.json]` | KP | One GND via per cut-off cluster where its fill overlaps another cluster's fill on the other layer (main first), ≥ 0.6 mm from pads, ≥ 0.9 mm from vias; `cc.json` for `ccrender.py` |
| `ccrender.py cc.json dump.json out.png x0 y0 x1 y1 scale [B\|F\|BF]` | Py | Fill pieces coloured by cluster (main green), LED tracks yellow, new vias circled |
| `led_sch_board.py board tile tiledir [--at x,y] [--force]` | Py | Writes the tile's `leds.kicad_sch` from the board (chain walked from LED_DIN, LEDs/caps in rows of 8, beads with PWR_FLAGs) and adds its block to the root sheet; for tiles whose LEDs don't match `tile_netlist.led_chain` (2026-12-05) |
| `incl.py cc.json dump.json x0 y0 x1 y1` | Py | Which cluster each GND via / track end in a box sits in |
| `edit.py` | KP (import) | `Ed(board)`: plain-data editing (`delete_net`, `path`, `via`, `move_via`, `del_via`, track `mod`, `apply`) |
| `ledgeo.py`, `ledtpl.py` | Py | LED frame (u/v per corner) and the port templates |
| `mkjobs.py dump.json in out jobs.json [nets]` | Py | Stubs + router jobs per LED link (table `LINKS`: source/dest LED and port kind) |
| `led_route.py jobs.json` | KP | The grid router used for the LED links |
| `chainof.py board` | KP | The chain order from the board's pad nets, routed or not |
| `pw1.py in out` | KP | LED VDD→cap tracks, and a short track or via tying every off-main GND pad to the main pour (board must carry fresh fills) |
| `pw2.py board out jobs.json` | KP | +5V router jobs per junction (across the street, top↔bottom, feeds inside one band), slot lines as walls; run with `led_route.py` / astar_route |
| `rm5.py ref in out x0 y0 x1 y1` | KP | Delete +5V tracks/vias not in `ref` inside a box, plus +5V stubs < 0.06 mm |
| `dedupe.py in out` | KP | Remove exact duplicate tracks and vias |
| `slotx.py board [nets]` | KP | Tracks of the nets that cross a slot line west of x 241, and the +5V islands by LED |
| `p5pic.py board out.png` | KP | LED +5V status picture: fed / unfed LEDs, numbered islands, slot lines, ferrite beads (the `5V_FB<n>` nets count as fed through their bead) |
| `fb_place.py in out` | KP | Ferrite beads at A1-D4's LED +5V slot crossings: one 0603 on B centred on each slot line, crossing track split onto its pads (crossing list is A1-D4's) |
| `fb_nets.py in out` | KP | Orients each FB (pad 1 toward J3.5) and puts what it feeds on `5V_FB<n>` |
| `pairfeed.py in out tile` → `pairnets.py in out tile` | KP | E5-H8 / A5-D8 only: feed the west-edge LED pair (FB9 on the bare 5V_FB8 crossing at y 119, a 0.4 mm B run down x 24.9 (+24 on A5-D8) with FB10 at y 169, D904's DIN via behind its pad); asserts every touched item first; the second step (own process) names 5V_FB9 / 5V_FB10 by connectivity. Then refill, `led_sch_board.py --force` (2026-12-05) |
| `fb_sch.py board tiledir` | KP | The bead nets onto `leds.kicad_sch` (labels by UUID, FB symbols, PWR_FLAGs, note) and the gate's U7/C12 labels on the root sheet |
| `pw3.py board out jobs.json` | KP | +5V feed jobs in the user's pattern: corridor-bottom F hops (noF over each corridor's upper part), street runs that cross one slot line (a gap in the slot walls), band 4 along the rank-1 bottoms |
| `loops.py board [net]` | KP | Closed loops in a net's copper and the coil centres each one encloses |
| `bdiff.py old new` | KP | Tracks/vias added and removed, footprints moved, zones changed between two boards (writes `bdiff.json`) |

### Inspection and debugging (`tools/kicad_debug/`)

| File | Run with | What it does |
|---|---|---|
| `inspect.py board` | KP | Pads of the SPI nets, zones with their keep-out flags, rules, root part positions |
| `dump.py board out.json` | KP | Pads (polygons), tracks, vias, keep-outs, courtyards and fills to JSON |
| `plot.py`, `plotz.py`, `plotp.py` | Py | PNG of a region from the dump (`plotz` adds a 1 mm grid, `plotp` pad numbers) |
| `plotnew.py base.json route.json out.png x0 y0 x1 y1 scale` | Py | Existing copper dim, new route bright (F cyan, B orange) |
| `plotfill.py dump.json out.png x0 y0 x1 y1 scale F\|B` | Py | Each fill polygon in its own colour: islands at a glance |
| `gndislands.py board` | KP | GND fill islands not joined to the main ground, and pads touching no fill |
| `drc.sh board out.json` | bash | DRC to JSON, prints the counts |
| `drcdiff.py base.json new.json [types]` | Py | New violations and per-net unconnected changes against a baseline |

## Firmware depends on the schematics

- `Chess Board/firmware/chessboard/tools/gen_tile_map.py` exports each tile's
  netlist (from a temporary copy; nothing under `PCBs/` is written) and generates
  the firmware's table of expander addresses, decoder outputs and LED chain order.
  Rerun it after any of those change (e.g. a re-planned LED chain on A1-D4, or
  LEDs placed on the other tiles; LED refs must stay `D<n><kk>`).

