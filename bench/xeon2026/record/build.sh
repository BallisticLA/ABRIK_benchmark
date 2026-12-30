#!/bin/bash
set -euo pipefail
cd ~/campaign
for phase in inputs mkl compiler sourcecheck; do
    while ! test -s "record/logs/$phase.exit"; do
        tmux has-session -t "=$phase" || { echo "No session or exit file for $phase"; exit 2; }
        sleep 10
    done
    test "$(cat "record/logs/$phase.exit")" = 0
done
source record/scripts/environment.sh
export GIT_TERMINAL_PROMPT=0
test "$RANDLAPACK_GIT_COMMIT" = b6be9f949eec3a97c8976f704a04980fd88aa3a7
test "$(git -C "$repo" rev-parse HEAD)" = 0f15c18851e9e0142316352216b459beb864ee22
test "$(git -C "$rl/RandBLAS" rev-parse HEAD)" = c8882c51c6c11e3e2c0c82a311d1de6cc08cb195
for src in "$repo" "$rl" "$rl/RandBLAS"; do test -z "$(git -C "$src" status --porcelain -uno)"; done
test "$(g++ -dumpfullversion)" = 13.4.0
test "$(cmake --version | head -1)" = 'cmake version 3.31.8'
{
  date -u
  hostname
  uname -a
  cat /etc/os-release
  for t in gcc g++ gfortran python3 cmake git; do command -v "$t"; "$t" --version; done
  g++ -v
  cat "$MKLROOT/include/mkl_version.h"
  numactl --show
  numactl --hardware
  numactl --interleave=all numactl --show
  printenv | grep -E '^(OMP_|MKL|PATH=|LD_LIBRARY_PATH=|LIBRARY_PATH=|RANDLAPACK_GIT_COMMIT=|CMAKE_(INCLUDE|LIBRARY)_PATH=|CC=|CXX=|FC=)' | sort
} > "$rec/setup/versions.txt" 2>&1
dpkg-query -W > "$rec/setup/packages.txt"
bash "$rec/setup/probe.sh" >"$rec/setup/hardware-probe.txt"
tail -11 "$rec/setup/hardware-probe.txt"
g++ -O3 -fopenmp "$rec/scripts/affinity.cc" -Wl,--no-as-needed -lmkl_intel_ilp64 -lmkl_gnu_thread -lmkl_core -lm -ldl -lpthread -o "$camp/affinity"
numactl --interleave=all "$camp/affinity" | tee "$rec/setup/affinity.txt"
cd "$rl"
date -u
bash install.sh --project-dir="$project" --blas=mkl --no-gpu --no-extras -j 8 </dev/null
cp "$project/install.log" "$rec/setup/"
cd "$repo"
python3 -B bench/matvecs.py build "$rl" "$bin"
test -z "$(git -C "$rl" status --porcelain -uno)"
(cd "$rl"; sha256sum -c "$rec/setup/randlapack.sha256")
(cd "$repo"; sha256sum -c "$rec/setup/benchmark.sha256")
ABRIK_SPEED_BIN="$bin/ABRIK_speed_counted" python3 -B bench/test_matvecs.py -v 2>&1 | tee "$rec/setup/test-matvecs.txt"
python3 -B bench/test_paper.py -v 2>&1 | tee "$rec/setup/test-paper.txt"
python3 -B bench/table3.py plan | tee "$rec/setup/plan.txt"
mkdir -p "$rec/setup/build"
cp "$bin/CMakeCache.txt" "$rec/setup/build/"
cp "$project/build/conftest/output.txt" "$rec/setup/build/conftest.txt"
for target in ABRIK_speed_comparisons ABRIK_adaptive_hard ABRIK_accuracy_analysis; do
    d="$bin/CMakeFiles/$target.dir"
    cp "$d/flags.make" "$rec/setup/build/$target.flags.make"
    cp "$d/link.txt" "$rec/setup/build/$target.link.txt"
    grep -q -- '-O3' "$d/flags.make"
    grep -q -- '-fopenmp' "$d/flags.make"
    grep -q -- "$project/install/RandLAPACK-install" "$d/flags.make"
done
(
    cd "$bin"
    for exe in ABRIK_speed_counted ABRIK_adaptive_hard ABRIK_accuracy_analysis; do
        sha256sum "$exe"
        ldd "./$exe" > "$rec/setup/build/$exe.ldd"
        if grep -Eq 'not found|libopenblas|libmkl_sequential' "$rec/setup/build/$exe.ldd"; then exit 1; fi
        grep -q 'libmkl_core' "$rec/setup/build/$exe.ldd"
        grep -q 'libmkl_gnu_thread' "$rec/setup/build/$exe.ldd"
    done
) | tee "$rec/setup/binaries.sha256"
for src in "$project/lib/"*; do
    if test -d "$src/.git"; then echo "$(basename "$src") $(git -C "$src" rev-parse HEAD)"; fi
done | tee "$rec/setup/build/dependency-commits.txt"
(
    cd "$project/install/RandLAPACK-install"
    find include -type f -print0 | sort -z | xargs -0 sha256sum
) > "$rec/setup/build/installed-headers.sha256"
while read -r h file; do
    if test -f "$rl/$file"; then
        cmp "$rl/$file" "$project/install/RandLAPACK-install/include/$file"
        echo "$h  $file"
    fi
done < <(sed 's@  include/@  @' "$rec/setup/build/installed-headers.sha256") > "$rec/setup/build/matching-headers.sha256"
grep 'rl_abrik.hh' "$rec/setup/build/matching-headers.sha256"
date -u
