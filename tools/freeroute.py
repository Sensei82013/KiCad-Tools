"""freeroute.py -- autoroute a board copy with Freerouting (KiCad's Python for the export/import steps).

    python freeroute.py export in.kicad_pcb out.dsn
    (java -Djava.awt.headless=true -jar freerouting-2.5.0.jar --gui.enabled=false -de out.dsn -do out.ses -mp 40)
    python freeroute.py import in.kicad_pcb in.ses out.kicad_pcb

Net classes (width/clearance) come from the board's .kicad_pro, so keep the board next to its project
file (same base name) when exporting. Run each step in its own process (KiCad's Python is unusable
after ImportSpecctraSES). Freerouting 2.5.0 + a portable Java live in
Projects/Chess/Chess Board/tools/vendor/ (freerouting-2.5.0.jar, jdk-25.0.5+8-jre/bin/java.exe).
"""
import sys, pcbnew

cmd = sys.argv[1]
b = pcbnew.LoadBoard(sys.argv[2])
if cmd == 'export':
    print('DSN export:', pcbnew.ExportSpecctraDSN(b, sys.argv[3]))
elif cmd == 'import':
    print('SES import:', pcbnew.ImportSpecctraSES(b, sys.argv[3]))
    pcbnew.SaveBoard(sys.argv[4], b)
    print('saved', sys.argv[4])
