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
    ├── Voltage DAQ/NOTES.md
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
| `Thermocouple_Logger/` | [projects/Thermocouple_Logger/NOTES.md](projects/Thermocouple_Logger/NOTES.md) | 16-ch thermocouple DAQ (TDAQ), Rev A3 (reference) and Rev B1 (ADS131M08 redesign: routed, DRC/ERC clean, 3D models, pre-order) |
| `Voltage DAQ/` | [projects/Voltage DAQ/NOTES.md](projects/Voltage DAQ/NOTES.md) | 8-channel isolated 0-600 V DAQ (AMC131M03 per channel), Rev A1: placement, USB/LDO/MCU block routed like TDAQ B1 |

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
