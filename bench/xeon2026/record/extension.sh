#!/bin/bash
# Same exclusive machine. This session waits without compiling or running any job in parallel.
set -euo pipefail
umask 077
cd "$HOME/campaign"
test "$(hostname)" = xeon-node
test ! -e record/logs/extension.exit
echo "Waiting for the original nine jobs at $(date -u +%FT%TZ)"
while ! test -s record/logs/measure.exit; do
    tmux has-session -t '=measure' || { test -s record/logs/measure.exit || exit 3; }
    sleep 10
done
test "$(cat record/logs/measure.exit)" = 0
grep -Fq 'Finished campaign. Failed stages: []' record/logs/measure.log
if pgrep -x 'ABRIK_.*' >/dev/null; then echo "Benchmark still active" >&2; exit 2; fi
source record/scripts/environment.sh
echo "Extension preflight at $(date -u +%FT%TZ)"
test "$RANDLAPACK_GIT_COMMIT" = b6be9f949eec3a97c8976f704a04980fd88aa3a7
test "$(git -C "$repo" rev-parse HEAD)" = 0f15c18851e9e0142316352216b459beb864ee22
test "$(g++ -dumpfullversion)" = 13.4.0
sha256sum -c "$rec/setup/libraries.sha256"
bld="$rec/setup/build"
cp "$bin/CMakeFiles/ABRIK_runtime_breakdown.dir/flags.make" "$bld/ABRIK_runtime_breakdown.flags.make"
cp "$bin/CMakeFiles/ABRIK_runtime_breakdown.dir/link.txt" "$bld/ABRIK_runtime_breakdown.link.txt"
grep -q 'RandLAPACK-install' "$bld/ABRIK_runtime_breakdown.flags.make"
numactl --interleave=all "$camp/affinity" > "$rec/setup/additional-affinity.txt"
grep 'Distinct physical cores: 64, per socket: 32, 32' "$rec/setup/additional-affinity.txt"
(
    set -x
    "$CXX" -O3 -DNDEBUG -std=gnu++20 -fopenmp -DMKL_ILP64 -I"$MKLROOT/include" \
        "$rec/scripts/spectrum.cc" -Wl,--no-as-needed -lmkl_gf_ilp64 -lmkl_gnu_thread -lmkl_core \
        -lm -lpthread -ldl -o "$bin/export_spectrum"
    numactl --interleave=all "$bin/export_spectrum" --test
) > "$bld/spectrum-build.txt" 2>&1
cat "$bld/spectrum-build.txt"
(
    cd "$bin"
    sha256sum ABRIK_runtime_breakdown export_spectrum > "$rec/setup/additional-binaries.sha256"
    for exe in ABRIK_runtime_breakdown export_spectrum; do
        ldd "./$exe" > "$bld/$exe.ldd"
        for lib in libmkl_gf_ilp64 libmkl_gnu_thread libmkl_core libgomp; do
            grep -q "$lib" "$bld/$exe.ldd"
        done
        if grep -q 'not found' "$bld/$exe.ldd"; then exit 1; fi
    done
)
exec python3 -B -u "$rec/scripts/extension.py" "$@"
