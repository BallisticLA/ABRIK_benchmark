#!/bin/bash
set -euo pipefail
cd ~/campaign
date -u
export LC_ALL=C
for src in ABRIK_benchmark RandLAPACK-abrik-paper RandLAPACK-abrik-paper/RandBLAS; do
    echo "$src"
    git -C "$src" rev-parse HEAD
    git -C "$src" status --porcelain -uno
    git -C "$src" rev-parse 'HEAD^{tree}'
done | tee record/setup/commits.txt
(cd ABRIK_benchmark; sha256sum bench/*.{py,patch} TODO-Max.md) >record/setup/benchmark.sha256
(cd RandLAPACK-abrik-paper; sha256sum benchmark/bench_ABRIK/*.cc benchmark/CMakeLists.txt install.sh installers/install.sh) >record/setup/randlapack.sha256
(cd ABRIK_benchmark; python3 -B bench/table3.py plan; python3 -B bench/test_paper.py -v; python3 -B bench/table3.py summarize results/20261212-spark)
cd sources
awk '$1=="URL" {url=$2} $1=="URL_HASH" && url!="" {sub("SHA256=","",$2); print $2,url;url=""}' ../RandLAPACK-abrik-paper/benchmark/CMakeLists.txt >../record/setup/benchmark-deps.txt
while read -r hash url; do
   name=$(basename "$url")
   curl -fsSL --retry 2 -o "$name" "$url"
   echo "$hash  $name" | sha256sum -c -
done < ../record/setup/benchmark-deps.txt
date -u
