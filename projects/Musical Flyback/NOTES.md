# KiCad notes: Musical Flyback project

KiCad facts for `Projects/Musical Flyback/`. What the circuit is meant to do, the
known design issues and the work log are in `Musical Flyback/AGENTS.md`;
general KiCad know-how in `../../KICAD_SKILLS.md`.

## Where things are

| What | Path (under `Musical Flyback/`) |
|---|---|
| Current board | `Musical Flyback/Musical Flyback RevB/Musical Flyback RevB.kicad_pcb` / `.kicad_sch` / `.kicad_pro` (KiCad 9 files, one sheet; `untitled.kicad_sch` is an empty "Stereo B" placeholder) |
| Project libraries | `Musical Flyback RevB/fp-lib-table`, `sym-lib-table` (added 2026-12-01) → vendor parts in `Musical Flyback RevB/Components/` |
| Other vendor parts | `ECAD folders/` (IRFP260N, LM311, terminal blocks, 54-00174, TC33X) |
| Older revisions | `Musical Flyback/Musical Flyback RevA/` (stale `.lck` files from 2025), `Musical Flyback/Musical Flyback.kicad_pcb` |
| KiCad's own backups | `Musical Flyback RevB-backups/` (zips) |
| Script backups | `Musical Flyback RevB.before-<what>-<YYYYMMDD-HHMMSS>.*` next to the real files |
| Scripts for this project | `scripts/` in this folder (`step1_fix_sch.py`: the 2026-12-01 schematic fixes, for reference; don't rerun on the current sheet) |

## Project rules

- The board and schematic are the user's (drawn in KiCad on Windows). Scripts edit
  copies and swap in after a backup (`KICAD_SKILLS.md` §2).
- Fab: JLCPCB, 2 layers, as much SMD pre-assembly as possible; the user exports
  Gerbers, drill, CPL and BOM.
- Board rules in the file: default netclass 0.2 mm track/clearance, via 0.6/0.3,
  copper-to-edge 0.5. The buck section's zones use 0.5 mm clearance, 0.25 min width.
- Global library tables point vendor libs at `C:/Users/15129/Downloads/...`, which
  mostly no longer exist; the project tables override them with `${KIPRJMOD}/Components`
  copies. Add new vendor parts there too.

## Lessons

- J2 (CUI SJ1-3523N): vendor symbol pins 1/2/3 = Sleeve/Tip/Ring (matched by pad
  position to KiCad's stock `Jack_3.5mm_CUI_SJ1-3523N_Horizontal`, pads S/T/R). The
  symbol now uses S/T/R. The stock footprint carries **Edge.Cuts lines** for the
  board-edge notch: the outline stays `invalid_outline` until J2 sits on the board edge.
- A GND power symbol was sitting on J2's tip pin end (no wire), grounding the audio
  input; found only by listing pin ends at the same point.
- Layout state (2026-12-01): only the buck section (x 30–80 mm) is placed and
  partly routed; everything else is parked (U5, VR2, VR3 hang over the right edge →
  the 9 `copper_edge_clearance` errors). Board outline is a 240.2 × 134.4 mm rectangle.

## Log

- 2026-12-01: baseline DRC/ERC on a copy (DRC 81 violations incl. 38 errors, 107
  unconnected, 21 parity; ERC 5 errors).
- 2026-12-01, step 1 (user approved): schematic fixes (bootstrap, J2 pins + tip
  short + C21 in series, 0201→0603, C9/C10→1206, PWR_FLAGs, VREF power_out, stray
  bus entry), board synced (`tools/sync_board_to_netlist.py`), parked parts spread,
  TP1–TP18 added, project lib tables. Result on the real files: **ERC 0 errors
  (4 warnings), parity 0, DRC 11 errors** (9 edge clearance from parked parts, 2
  outline from J2), 127 unconnected (nothing routed yet). Backups
  `*.before-step1-20261201-070131.*` (sheet, board, and the two vendor symbol files
  SJ1-3523N / SG3525ANG in `Components/`).
- 2026-12-01, step 2: comparator inputs swapped, C24 DC-block film cap, bulk caps to
  +24V, C25 on 24Vbus (`scripts/step2_fix_sch.py`), board synced with
  `tools/sync_board_to_netlist.py` then `tools/spread_parked.py` (the sync script's
  parking box is 6 × 3 mm, too small for a P15 film cap: always re-park big parts).
  Real files: ERC 0 errors, parity 0, DRC 10 placement errors, 130 unconnected.
  Backups `*.before-step2-20261201-071407.*`. Moving a cap's connection can drag a
  test point along (TP3 sat on the moved wire): check TPs in the net diff.
- 2026-12-01, step 3: R16 27k → 10k; net classes added to the `.kicad_pro`; placement by
  `scripts/place_revb.py` (user's buck + power stage kept); J2 on the right edge with the
  outline rebuilt around its notch; Freerouting; GND pours both layers (`tools/gnd_pours.py`);
  U2.5 / U5.12 solid zone connection. Real files: **DRC 0 errors, 0 unconnected, parity 0,
  ERC 0 errors**, 53 silk warnings. Backups `*.before-route-20261201-072306.*` (pcb, sch, pro).
  Plots next to the board: `Musical Flyback RevB-top.png`, `-tracks.png`.
- 2026-12-01, step 4: round copy in `Musical Flyback RevB Round/` (same base name
  `Musical Flyback RevB.*`, lib tables → `../Musical Flyback RevB/Components`, PJ_102A added
  because the global table resolves it via `${KIPRJMOD}`). Stripped with
  `tools/strip_copper.py`, placed with `scripts/place_round.py` (Ø120 mm, sectors, rings).
  Placement only: DRC 0 errors, 151 unconnected, parity 0.
- 2026-12-01, step 5: crescent slots + rim notches on the round copy (`scripts/cutouts_round.py`,
  run on `place_round.py`'s output). J1's footprint has **no courtyard**: obstacle maps must fall
  back to its bounding box (a test point first landed on J1 and DRC didn't flag it).
- 2026-12-01, step 6: power planes + GND on the round copy (`scripts/power_planes_round.py`,
  `tools/stitch_vias.py`, power-only Freerouting via `tools/dsn_only_nets.py`). All power/GND nets
  connected, DRC 0 errors. Power class width 1.0 mm now (planes carry the current). Backups
  `*.before-power-20261201-171813.*` in the round folder.
- 2026-12-01, step 7: 2 mm plane-to-edge rule (`Musical Flyback RevB Round/Musical Flyback RevB.kicad_dru`);
  +24V diagonal and 24Vbus rerouted >= 4 mm inside the crescents (each power zone fills as 1 piece);
  GND vias added in the strip east of the HB_VS plane (TP4); Q2.3, bulk-cap GND pins, C24.2, J6.2
  solid to the planes. Backup `*.before-edge2mm-20261201-181358.kicad_pcb`. The rectangular RevB
  does not have the rule yet.
- 2026-12-01, step 8: signals routed on the round copy (Default 0.25 mm, Drive 0.6 mm for gate/snubber/Q3-gate
  nets; Freerouting with `tools/dsn_prepare.py`, `tools/ses_cleanup.py`, `tools/gnd_island_fix.py`).
  Backup `*.before-signals-20261201-224652.*`. TP8 stub on HO ~25-30 mm (move TP8 next to R2 to fix).
- 2026-12-02, step 9: the four crescent slots removed (16 Edge.Cuts arcs), pours refilled, 13 stitching
  vias added. DRC 0 errors, 0 unconnected, parity 0. Backup `*.before-noslots-20261202-212153.kicad_pcb`.
  Don't rerun `scripts/cutouts_round.py` on this board (it would redraw the crescents).
- 2026-12-02, step 10: planes redrawn with exact 45 deg diagonals + 1.5 mm chamfers; every non-GND net re-routed
  with `tools/grid_router.py` (replaces the Freerouting result). Pipeline: `scripts/route_round_pipeline.sh
  <scratch dir> C15.2` (run on a scratch copy holding orig.kicad_pcb). DRC 0 errors, 0 unconnected, parity 0.
  Backup `*.before-45deg-20261202-222226.kicad_pcb`.
- 2026-12-02, step 11: 3D models on every part, `scripts/models_round.py in out` (vendor STEPs copied into the
  round project's `Components/`; SnapEDA STEPs need rotation X -90; stock TO-247 / DIP-8 need pin-1 offsets on the
  centred vendor footprints). DRC 0 / 0 / parity 0. Backup `*.before-3d-20261202-232847.kicad_pcb`.
- 2026-12-03, step 12: "tower" connectors. J6 barrel jack → Same Sky PJ-044AH vertical, on B.Cu (plugs from
  below); J2 audio → Same Sky SJ3-35053A vertical panel jack, on B.Cu; J1 transformer → Kefa KF2EDGV-7.62-2P
  vertical pluggable header on top (plug KF2EDGK-7.62-2P). Own footprints `Components/TowerConnectors.pretty`
  (`scripts/tower_footprints.py`), simplified STEPs (`scripts/tower_models.py` + `tools/step_color.py`; KF2EDGV from
  EasyEDA), placement `scripts/tower_place.py in out` (also closes J2's old rim notch with an arc), then
  `route_round_pipeline.sh`. power_planes_round.py re-shaped for J1/J6's new spots. DRC 0 / 0 / parity 0.
  Backups `*.before-tower-20261203-071922.*`.
