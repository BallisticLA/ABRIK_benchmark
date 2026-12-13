# ABRIK experiments for the paper

Max, could you rerun the adaptive experiment on the machine you used for the speed comparisons and track down the November accuracy files?
I checked the July and August CSVs against the current draft. We already have the data for Figures 4–8 and Table 2, as well as the comparison on `CurlCurl_2` in §4.2.

## Rerun Table 3

- [ ] Run the four cases on an exclusive node with two Xeon Gold 6430s, using the same GCC 13.4 and oneMKL 2025.3 setup as in Table 1.
  Give one process all 64 physical cores across both sockets. The script sets the OpenMP and MKL thread counts and runs each case under `numactl --interleave=all`.

Use the [build below](#build-the-benchmarks) or an equivalent build at `b6be9f94`.
From the root of this repository, set `rl` to the RandLAPACK checkout, `bin` to the directory containing the executables and `data` to the directory containing [CurlCurl_3.mtx](https://sparse.tamu.edu/MM/Bodendiek/CurlCurl_3.tar.gz).
The scripts use Python 3.8 or later and the standard library. You can inspect the arguments with `python3 bench/table3.py plan`.

```bash
out="results/$(date -u +%Y%m%d-%H%M%S)-xeon"
python3 bench/table3.py run "$rl" "$bin/ABRIK_adaptive_hard" "$data/CurlCurl_3.mtx" "$out"
```

The question is whether checking more often saves enough Krylov iterations to offset the cost of the extra checks.
At both tolerances (1e-5 and 1e-10) we use the same five sketches with growth factors 2 and 1.25.
The driver checks the first ten triplets. With four columns per block and an initial budget of 16 iterations, the default would be 32 triplets.

- [ ] Compare `$out/summary.txt` with the [Spark results](results/20261212-spark/). Each percentage compares the two times for one seed. The savings at the tighter tolerance were only about 3% on the Spark. I'm particularly curious whether we save any time there on the Xeon.
- [ ] Replace the Spark rows in Table 3 with the Xeon rows in `$out/table3.tex`. Update the machine description in §3.2 and the discussion in §4.3, including the iteration and matvec counts if the stopping points change. Use only the `sweep` rows of the two August 3 adaptive files for the fixed-budget comparison.

## Recover Figures 1–2

- [ ] Look for the November 10 runs on the Xeon Gold 6348 node and the MATLAB code you used to make the figures. The three CSVs should have 16 columns ending in `rq_diff`, `sval_rq` and `rq_gap`. The October files predate the Rayleigh-quotient calculation.
- [ ] Copy the files for Matrix 1, Matrix 6 and densified CurlCurl_0 into `results/paper-accuracy/` as `mat1.csv`, `mat6.csv` and `curlcurl0.csv`, respectively. Record the original filenames. Run `python3 bench/check_accuracy.py results/paper-accuracy`, then `run_all` in MATLAB. Check the dense factor-of-ten comparison in §2.3, triplet 120 in Figure 2 and the maximum `rq_gap` over all 3,840 rows against the bound of 2.4e−15 in Appendix B.2.

If any CSVs are gone, run the corresponding commands below with the original inputs. These commands assume the filenames in the October headers. Use a fresh output directory and keep the new run dates and machine details with the data.

```bash
export RANDLAPACK_GIT_COMMIT="$(git -C "$rl" rev-parse HEAD)"
acc="results/$(date -u +%Y%m%d-%H%M%S)-accuracy"
mkdir "$acc"
"$bin/ABRIK_accuracy_analysis" double "$acc" "$data/ABRIK_test_mat1.bin" 10000 10000 16 32 5
"$bin/ABRIK_accuracy_analysis" double "$acc" "$data/ABRIK_test_mat6.bin" 10000 10000 16 32 5
"$bin/ABRIK_accuracy_analysis" double "$acc" "$data/ABRIK_test_cc0_dense.bin" 11083 11083 16 32 5
```

## Archive the measurements

- [ ] Commit the four Xeon CSVs, logs, manifest, summary and table rows together on this branch. Add the build command, compiler flags and library versions. Check the logs, manifest and CSV headers for private paths before publishing. You can reproduce the table with `python3 bench/table3.py summarize "$out"`.
- [ ] Include the accuracy files and any changes needed to reproduce the November plots. If you still have the original input hashes, dense generation scripts and seeds, CurlCurl_0 conversion command, Figure 3 PDF export or July and August job scripts, please include those too.
- [ ] Once the numbers agree with the paper, tag the archive and cite that revision in §3.2.

## Build the benchmarks

The [November benchmark](https://github.com/BallisticLA/RandLAPACK/tree/b6be9f949eec3a97c8976f704a04980fd88aa3a7/benchmark) uses the installed RandLAPACK headers.
Use a fresh installation so the executable and checkout agree. Load GCC, oneMKL and CMake 3.24 or newer before running the [installer](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/docs/INSTALL_SCRIPT.md).

```bash
rl="$PWD/../RandLAPACK-abrik-paper"
project="$PWD/../RandNLA-abrik-paper"
git clone https://github.com/BallisticLA/RandLAPACK.git "$rl"
git -C "$rl" switch --detach b6be9f949eec3a97c8976f704a04980fd88aa3a7
git -C "$rl" submodule update --init RandBLAS
(cd "$rl" && bash install.sh --project-dir="$project" --blas=mkl --no-gpu --no-extras -j 8)
bin="$project/build/benchmark-build"
```
