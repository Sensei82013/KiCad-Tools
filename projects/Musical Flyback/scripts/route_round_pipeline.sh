# pipeline.sh: rebuild planes, route every non-GND net, stitch GND, check (round board, scratch copy)
S="$1"; SOL="$2"; M="$(cygpath -m "$S")"; KP="/c/Program Files/KiCad/9.0/bin/python.exe"; TT='C:/Users/15129/Desktop/Projects/KiCad/tools'; K="/c/Program Files/KiCad/9.0/bin/kicad-cli.exe"
P="C:/Users/15129/Desktop/Projects/KiCad/projects/Musical Flyback/scripts"
RB="$(cygpath -m "/c/Users/15129/Desktop/Projects/Musical Flyback/Musical Flyback/Musical Flyback RevB/Musical Flyback RevB.before-step1-20261201-070131.kicad_pcb")"
B="$M/Musical Flyback RevB.kicad_pcb"; cd "$S"
cp orig.kicad_pcb "Musical Flyback RevB.kicad_pcb"; python $TT/strip_copper.py "Musical Flyback RevB.kicad_pcb" --keep-outline >/dev/null
"$KP" -u "$P/power_planes_round.py" "$B" "$RB" "$B" 2>&1 | grep -E "Error|assert|Trace"
"$KP" $TT/refill.py "$B" >/dev/null 2>&1
"$KP" -u $TT/grid_router.py "$B" "$B" --via-cost ${VC:-12} > router.log 2>&1; grep -v "image handler\|leak" router.log | grep -E "FAILED|segments"
for n in $(grep FAILED router.log | sed 's/  FAILED \(.*\): .*/\1/' | sort -u); do
  "$KP" -u $TT/grid_router.py "$B" "$B" --only "$n" --width 0.5 2>&1 | grep -E "FAILED|$n "; done
"$KP" $TT/refill.py "$B" >/dev/null 2>&1
"$KP" -u $TT/stitch_vias.py "$B" "$B" GND 7 2>&1 | grep stitching
"$KP" $TT/refill.py "$B" >/dev/null 2>&1
"$KP" -u $TT/gnd_island_fix.py "$B" "$B" GND ${SOL:+--solid $SOL} 2>&1 | grep -E "^vias"
"$KP" $TT/refill.py "$B" >/dev/null 2>&1
"$KP" -u $TT/gnd_island_fix.py "$B" "$B" GND 2>&1 | grep -E "^vias"
"$KP" $TT/refill.py "$B" >/dev/null 2>&1
"$K" pcb drc --schematic-parity --severity-all --format json -o drc.json "Musical Flyback RevB.kicad_pcb" | grep Found
python -c "
import json,collections
d=json.load(open('drc.json')); print(collections.Counter((v['severity'],v['type']) for v in d['violations']))
for v in d['violations']:
  if v['severity']=='error' or 'dangling' in v['type']: print(' ',v['type'],'|',v['description'][:60],'|',[(i['description'][:42],round(i['pos']['x']-150,1),round(i['pos']['y']-100,1)) for i in v['items']])
for u in d['unconnected_items']: print(' UNC',[(i['description'][:45],round(i['pos']['x']-150,1),round(i['pos']['y']-100,1)) for i in u['items']])"
