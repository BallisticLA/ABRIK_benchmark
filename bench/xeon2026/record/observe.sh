#!/bin/bash
# Short, read-only snapshot. This does not launch a second benchmark.
set -eu
cd "$HOME/campaign"
date -u
echo "Last stages"
grep -E '(Starting |Completed |FAILED |Finished campaign)' record/logs/measure.log | tail -5 || true
for p in $(pgrep -u "$(id -u)" -f "^$HOME/campaign/RandNLA-abrik-paper/build/benchmark-build/ABRIK_" || :); do
    ps -p "$p" -o pid,etime,time,pcpu,rss,nlwp,comm
    echo "Worker CPU sets"
    python3 - "$p" <<'PY'
import sys
from pathlib import Path
tasks = Path('/proc',sys.argv[1],'task')
places=[]
gone=0
for status in tasks.glob('*/status'):
    try:
        for line in status.read_text().splitlines():
            if line.startswith('Cpus_allowed_list:'):
                places.append(line.split()[1])
    except (FileNotFoundError,ProcessLookupError):
        gone+=1
print(' '.join(sorted(places,key=lambda s:int(s.split(',')[0].split('-')[0]))))
print('Read',len(places),'distinct sets',len(set(places)),'threads exited while reading',gone)
PY
    echo "Memory policies and resident pages on each socket"
    awk '{policy[$2]++; for(i=3;i<=NF;i++){split($i,z,"="); if(z[1]=="N0") {n0+=z[2]} else if(z[1]=="N1") {n1+=z[2]}}} END{for (k in policy) print k, policy[k]; print "nodes", n0,n1}' /proc/"$p"/numa_maps
    echo "Loaded numerical libraries"
    awk '/lib(mkl|gomp|iomp|lapackpp|blaspp)/ {print $NF}' /proc/"$p"/maps | sort -u
done
free -h
