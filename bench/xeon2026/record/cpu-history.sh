#!/bin/bash
# Read only systemwide CPU and task counters overlapping the measurement window.
set -euo pipefail
test "$(hostname)" = xeon-node
export LC_ALL=C TZ=UTC
printf 'end_utc,interval_s,user_pct,nice_pct,system_pct,iowait_pct,steal_pct,idle_pct,proc_per_s,context_switches_per_s\n'
for day in 28 29 30; do
    file=/var/log/sysstat/sa$day
    if test "$day" = 30 && ! test -r "$file"; then continue; fi
    test -r "$file" || exit 2
    start=00:00:00
    if test "$day" = 28; then start=21:52:43; fi
    sadf -d -s "$start" "$file" -- -u -w | awk -F';' '
       /^#/ {next}
       NF==10 && $4==-1 {
           cpu[$3]=$2 "," $5 "," $6 "," $7 "," $8 "," $9 "," $10
       }
       NF==5 && $3 in cpu {
           print $3 "," cpu[$3] "," $4 "," $5
       }'
done
