#!/bin/bash
# drc.sh board.kicad_pcb out.json
"/c/Program Files/KiCad/9.0/bin/kicad-cli.exe" pcb drc --severity-all --format json -o "$2" "$1" 2>&1 | grep -E "Found|violations|unconnected" 
