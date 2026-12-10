# Using this KiCad knowledge base on another computer

The zip `KiCad-knowledge-<date>.zip` holds:

```
KiCad/                      the knowledge base (README, KICAD_SKILLS.md, INSTALL.md, projects/, tools/)
.claude/skills/kicad/       the Claude Code skill that points agents at KiCad/
```

## Install

1. Pick the folder that will hold your KiCad projects (the "projects root"), e.g.
   `C:\Users\<you>\Desktop\Projects`. Unzip there, so you get `<root>\KiCad\` and
   `<root>\.claude\skills\kicad\SKILL.md`.
2. Open Claude Code in that root (or any folder under it). The `kicad` skill is picked up from
   `<root>\.claude\skills\`. To have it in every folder on the machine instead, also copy
   `SKILL.md` to `%USERPROFILE%\.claude\skills\kicad\SKILL.md` and edit its first paragraph to
   give the absolute path of `<root>\KiCad\`.
3. For each project folder under the root, copy `.claude\skills\kicad\SKILL.md` into
   `<Project>\.claude\skills\kicad\` too (agents started inside the project find it there), and
   add one line to the project's `AGENTS.md`: "KiCad know-how: `../KiCad/` ... write lessons there".
   `KiCad/README.md` → "Starting KiCad work on a new project" does this for you.

## Tools the guides assume

| What | Where (original machine) | Notes |
|---|---|---|
| KiCad 9 | `C:\Program Files\KiCad\9.0\` (`bin\python.exe`, `bin\kicad-cli.exe`) | Other install path or version: fix the paths in `KICAD_SKILLS.md` §1 |
| Python 3.12 + PIL, numpy | system `python` | For the plotting / text tools |
| Git Bash | | The guides' shell snippets are bash or PowerShell |
| FreeCAD 0.21 | `C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe` | Headless STEP work: pulling a part out of an assembly STEP, re-exporting it (`KICAD_SKILLS.md` §7) |
| STM32CubeIDE 1.15 + STM32CubeProgrammer | `C:\ST\` | Not KiCad, but the boards' MCUs are flashed with these (ST-Link over SWD) |
| Freerouting 2.5.0 + Java | `Projects/Chess/Chess Board/tools/vendor/` (not in the zip: ~240 MB) | Download `freerouting-2.5.0.jar` from github.com/freerouting/freerouting releases and a Java 21+ JRE (e.g. Adoptium Temurin), then update the path in `KICAD_SKILLS.md` §6 |

## What is machine-specific

- Paths that start `C:\Users\15129\...` or `Projects/Chess/...` point at the original machine.
  Search and replace them if your layout differs.
- `projects/<name>/NOTES.md` describe boards that live on the original machine. Keep them as
  worked examples, or delete the ones you don't have.
- **User preferences** that the original machine keeps in Claude's memory (copy them into your
  own `CLAUDE.md` or memory if you want the same behaviour):
  - All KiCad knowledge lives in `<root>/KiCad/`; agents read it first and write lessons back
    there, never into project folders.
  - **Part selection priority: 1. in stock with quick lead times (JLCPCB/LCSC first), 2. low
    price, 3. signal integrity.**
  - Mounting holes: plated M4 with a copper ring (see `KICAD_SKILLS.md`).
  - Every copper plane / pour ≥ 1 mm from every board edge, slots included (`.kicad_dru` rule in `KICAD_SKILLS.md`).
