"""refill.py in.kicad_pcb [out.kicad_pcb] -- refill every zone and save (KiCad Python, run in its own process)."""
import pcbnew, sys
B = pcbnew.LoadBoard(sys.argv[1])
pcbnew.ZONE_FILLER(B).Fill(B.Zones())
B.Save(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])
print("refilled")
