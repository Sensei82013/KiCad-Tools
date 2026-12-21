# KiCad knowledge base (all projects)

This folder holds **all** KiCad know-how for every project under `Projects/`
(Chess, Musical Flyback, and any future board). Every agent working on KiCad
files anywhere under `Projects/` reads this first and writes what it learns back
here, so a lesson learnt on one project is available to all the others.

```
Projects/KiCad/
├── README.md                 ← this file: rules, project index, new-project steps
├── KICAD_SKILLS.md           ← the general reference (every project)
├── INSTALL.md                ← moving this knowledge base to another computer (zip it with ../.claude/skills/kicad/)
├── tools/                    ← shared scripts (table in KICAD_SKILLS.md §8)
└── projects/
    ├── Chess/NOTES.md
    ├── Musical Flyback/NOTES.md
    ├── Voltage DAQ/NOTES.md      ← kept on the original machine only (see .gitignore)
    └── <Project Name>/NOTES.md   ← one folder per project, named exactly like its Projects/ folder
```

| File | What it holds |
|---|---|
| `KICAD_SKILLS.md` | **The general reference.** Install paths, rules for editing the user's boards, checking/rendering, pcbnew recipes and crash traps, schematics as text, scripted routing, library parts, JLCPCB fabrication, the shared tools |
| `projects/<Project Name>/NOTES.md` | KiCad notes for one project: where its boards and libraries are, its own rules, its tools, lessons that only apply there, a dated log of KiCad work. The folder may also hold that project's KiCad-only scripts, job files or reference images |
| `tools/` | Shared scripts usable on any board |
| `INSTALL.md` | How to set this up on another computer, what's machine-specific, the user preferences kept in memory |

## Project index

Keep this table current (add a row when a project is set up).

| Project folder (`Projects/…`) | Notes | Boards |
|---|---|---|
| `Chess/` | [projects/Chess/NOTES.md](projects/Chess/NOTES.md) | 4 chessboard tiles, link post, NFC 2×2 test board, piece boards |
| `Musical Flyback/` | [projects/Musical Flyback/NOTES.md](projects/Musical Flyback/NOTES.md) | Plasma-arc flyback driver, RevA / RevB |
| `Thermocouple_Logger/` | `projects/Thermocouple_Logger/NOTES.md` (original machine only, not published here) | 16-ch thermocouple DAQ (TDAQ), Rev A3 (reference) and Rev B1 (ADS131M08 redesign: routed, DRC/ERC clean, 3D models, pre-order) |
| `Voltage DAQ/` | `projects/Voltage DAQ/NOTES.md` (original machine only, not published here) | 8-channel isolated 0-600 V DAQ (AMC131M03 per channel), Rev A1: placement, USB/LDO/MCU block routed like TDAQ B1 |

## What this repo is missing (checked 2026-12-21)

This repo is a snapshot of the knowledge base as it was on **2026-12-09**.
Agents kept writing to the original machine's copy after that, so the items
below exist there and not here yet. They were found in the Claude Code session
logs; nothing below has been recreated in this repo. To bring them in, copy the
files from the original machine and commit them.

| Date | What changed on the original machine | Where |
|---|---|---|
| 2026-12-13 | New shared tool `label_place.py` (tidies silkscreen references: one size, upright, each moved clear of pads, holes, other labels and the edge), with a row in the §8 table | `tools/`, `KICAD_SKILLS.md` §8 |
| 2026-12-13 | New shared tool `refs_from_netlist.py` (restores footprint references from the schematic by link path after a bad save duplicated them) | `tools/` |
| 2026-12-13 | Lesson: `power_planes_round.py`'s random segfault (exit 139) was an unused `GetBoardEdgesBoundingBox()` call | `KICAD_SKILLS.md` |
| 2026-12-13 | Musical Flyback clean-up: remaining through-hole diodes and resistors to SMD, placement and label tidy (`scripts/cleanup_place.py`, `smd_ics_board.py`, `smd_ics_sch.py` and others) | `projects/Musical Flyback/` |
| 2026-12-15 | §9 lesson block "A through-hole-shell connector for JLC to place" (from the Chess J2 USB-C swap): `attr smd` with plated shell slots, slot and ring sizes, mapping JLC's merged pad names in `jlc_footprints.json` for `jlc_fit.py`, reading datasheets in the browser when scripted downloads get a bot page, re-laying neighbours after a footprint swap, and the `PCB_FIELD` id gotcha | `KICAD_SKILLS.md` §9 |
| 2026-12-15 | Section "J2 USB-C is the Hroparts TYPE-C-31-M-12 again" | `projects/Chess/NOTES.md` |
| 2026-12-19 | Lesson: bulk-delete with `b.Delete(track)`, not `b.Remove(track)`; net names starting with `/` need `MSYS_NO_PATHCONV=1` in Git Bash or `--only /NET` matches nothing | `KICAD_SKILLS.md` |
| 2026-12-03 to 2026-12-19 | Musical Flyback entries after step 12 (this copy stops at 2026-12-03), ending with C24 beside J1 with Q1/Q2 parallel (`scripts/c24_parallel_fets.py`) and the outline grown to Ø95 mm (`scripts/grow_outline.py`); scripts seen in the logs include `fab_round.py`, `jlc_parts_round.py`, `power_planes_compact.py`, `route_compact_pipeline.sh`, `protect_sch.py`, `modfix_labels.py`, `c24_tilt_fets.py` | `projects/Musical Flyback/NOTES.md`, `projects/Musical Flyback/scripts/` |
| around 2026-12-19 | `plan_plot.py` seen in use from `tools/` | `tools/` |

The Musical Flyback board itself is published in its own repo
(Sensei82013/Musical-Flyback). `jlc_search.js` and `jlc_fit.py`, which the
Chess project's AGENTS.md points at, are already here.

## Rules for agents

1. **Read `KICAD_SKILLS.md` and your project's `projects/<Project Name>/NOTES.md`**
   before touching any `.kicad_*` file or running `kicad-cli` / KiCad's Python.
   The project's own `AGENTS.md` says what the design is meant to be; this folder
   says how to drive KiCad.
2. **Write lessons back here in the same turn**, never into the project folder:
   - general (would help on any board) → `KICAD_SKILLS.md`, in the right section;
   - project-only → `projects/<Project Name>/NOTES.md`.
   If a project-only lesson turns out to be general, move it up.
3. **Edit, don't append contradictions.** If something here is wrong or
   outdated, fix it in place and note it in the project's log.
4. **Tools:** reusable scripts go in `tools/` and are listed in
   `KICAD_SKILLS.md` §8. Improve them here, not in a project copy.
5. Project folders keep only **pointers** to this folder, never their own copy of
   the knowledge.

## Starting KiCad work on a new project

**Whenever KiCad work starts in a `Projects/` folder that has no
`projects/<Project Name>/` folder here yet** (for example a new
`Projects/Tesla Coil/`), the agent does all of this in the same turn, before
the KiCad work:

1. **Make the notes folder:** `Projects/KiCad/projects/<Project Name>/`, named
   exactly like the project's folder under `Projects/` (`Tesla Coil` →
   `projects/Tesla Coil/`).
2. **Write `projects/<Project Name>/NOTES.md`** from this template:

   ```markdown
   # KiCad notes: <Project Name> project

   KiCad facts for `Projects/<Project Name>/`. What the design is meant to do is in
   `<Project Name>/AGENTS.md`; general KiCad know-how in `../../KICAD_SKILLS.md`.

   ## Where things are
   | What | Path (under `<Project Name>/`) |
   |---|---|
   | Current board | ... `.kicad_pro` / `.kicad_sch` / `.kicad_pcb` (KiCad version) |
   | Libraries | project `fp-lib-table` / `sym-lib-table`, or "global only" |
   | Vendor parts | ... |

   ## Project rules
   - (who owns which files, fab house, stackup, design-rule choices)

   ## Lessons
   - (project-only KiCad lessons; general ones go in KICAD_SKILLS.md)

   ## Log
   - YYYY-MM-DD: what KiCad work was done, checks run, backups made
   ```

3. **Point the project at this folder:**
   - copy `Projects/.claude/skills/kicad/SKILL.md` to
     `Projects/<Project Name>/.claude/skills/kicad/SKILL.md` (same file, unchanged);
   - add one line to the project's `AGENTS.md` (create a minimal one if missing):
     "KiCad know-how: `Projects/KiCad/` (`README.md`, `KICAD_SKILLS.md`,
     `projects/<Project Name>/NOTES.md`). Write KiCad lessons there, not here."
4. **Add a row to the project index** above.
5. **Add the house design rules**: create `<Project Name>/<project>.kicad_dru` next to the
   `.kicad_pro` with the "planes 1 mm from every board edge" rule (text in `KICAD_SKILLS.md`,
   *Routing by script*), or merge it into an existing `.kicad_dru`.
6. Run a baseline check on a copy (DRC with `--schematic-parity`, ERC) and record
   the result in the new `NOTES.md` log.

## Better ways welcome

These notes and scripts come out of real boards, mainly Chess and Musical Flyback. If you script KiCad too and know a better way to do something here, an [issue](https://github.com/Sensei82013/KiCad-Tools/issues) is very welcome, and so is a message on [LinkedIn](https://www.linkedin.com/in/tobi-spitz-58b64a1b7/).
