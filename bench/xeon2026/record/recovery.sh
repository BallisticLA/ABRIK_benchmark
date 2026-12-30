#!/bin/bash
# One serial addition to the existing queue. It never overwrites an earlier attempt.
set -euo pipefail
umask 077
cd "$HOME/campaign"
test "$(hostname)" = xeon-node
test ! -e record/logs/recovery.exit
test ! -e record/logs/recovery.log
test ! -e record/results/recovered
exec > record/logs/recovery.log 2>&1
trap 'rc=$?; printf "%s\n" "$rc" > record/logs/recovery.exit' EXIT
echo "Waiting for the two fixed-budget sweeps before four additional configurations. $(date -u +%FT%TZ)"
while ! test -s record/logs/continuation.exit; do
    tmux has-session -t '=continuation' || { test -s record/logs/continuation.exit || exit 3; }
    sleep 15
done
test "$(cat record/logs/continuation.exit)" = 0
grep -Fq 'Finished extension. Failed stages: []' record/logs/continuation.log
if pgrep -x 'ABRIK_.*|export_spectrum|rsvd-diagnostic' >/dev/null; then echo "Benchmark still active"; exit 2; fi
source record/scripts/environment.sh
echo "Recovery preflight $(date -u +%FT%TZ)"
test "$RANDLAPACK_GIT_COMMIT" = b6be9f949eec3a97c8976f704a04980fd88aa3a7
test "$(git -C "$repo" rev-parse HEAD)" = 0f15c18851e9e0142316352216b459beb864ee22
test "$(g++ -dumpfullversion)" = 13.4.0
numactl --interleave=all "$camp/affinity" > "$rec/setup/recovery-affinity.txt"
grep 'Distinct physical cores: 64, per socket: 32, 32' "$rec/setup/recovery-affinity.txt"
files=()
for h in 122516 122646 130114 133638 145313 175646; do
    files+=("results/20260730_${h}_ABRIK_runtime_breakdown.csv")
done
git -C "$repo" archive --format=tar.gz --prefix=ABRIK_benchmark/ HEAD "${files[@]}" \
    > "$rec/sources/july-breakdowns-0f15c18.tar.gz"
python3 -B -u "$rec/scripts/recovery.py"
