#!/bin/bash
set -euo pipefail
cd ~/campaign
while ! test -s record/logs/build.exit; do
    tmux has-session -t '=build' || { echo "Build ended without an exit status"; exit 2; }
    sleep 10
done
test "$(cat record/logs/build.exit)" = 0
source record/scripts/environment.sh
cd "$camp"
echo "Measurement gate $(date -u +%FT%TZ)"
cat "$rec/setup/build/conftest.txt"
grep -q '^OK$' "$rec/setup/build/conftest.txt"
grep -q '^OK$' "$rec/setup/test-matvecs.txt"
grep -q '^OK$' "$rec/setup/test-paper.txt"
test "$(wc -l < "$rec/setup/binaries.sha256")" = 3
test "$(grep -c '^Distinct physical cores: 64, per socket: 32, 32' "$rec/setup/affinity.txt")" = 1
# Record libraries and compiler, kernel and pre-start resources.
{
    date -u
    uptime
    free -h
    df -h .
    ps -eo pid,etimes,pcpu,rss,comm --sort=-pcpu | head -16 || true
    numactl --interleave=all numactl --show
} > "$rec/setup/pre-run.txt"
(
    for f in "$rec"/setup/build/*.ldd; do
        awk '/=> \// {print $3}' "$f"
    done | sort -u | xargs sha256sum
) > "$rec/setup/libraries.sha256"
exec python3 -u -B "$rec/scripts/campaign.py"
