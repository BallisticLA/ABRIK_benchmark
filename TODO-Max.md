# ABRIK experiments for the paper

## Max’s TODO — repeat the complete December 28–29 campaign on ISAAC

Max, please rerun **every stage** of the [December Xeon campaign](results/20261228-xeon/) on ISAAC, including the last jobs that finished December 30 UTC. Use the [25-row job table](results/20261228-xeon/derived/jobs.csv) as your checklist and the [per-job logs](results/20261228-xeon/logs/) for exact commands. The earlier plan below is historical. In particular, run accuracy from scratch and put **all** outputs in a fresh `results/YYYYMMDD-isaac/` tree, including speed and accuracy. Preserve the December archive.

### Before timing anything

- [ ] Match the [machine and build record](results/20261228-xeon/MACHINE.md) where possible, including source revisions, GCC 13.4, oneMKL 2025.3 ILP64 with GNU threading, compiler flags and product counting. For ISAAC use the [updated speed patch](bench/actual_matvecs.patch) via `python3 bench/matvecs.py build "$rl" "$bin"`. It uses Householder QR (`HQRQ`) for both RSVD orthogonalizations, replacing the [December patch](bench/xeon2026/record/actual_matvecs.patch) that left Cholesky QR in place. Start with the [build commands below](#build-the-benchmarks). Record every difference.
- [ ] **Make sure RandBLAS actually uses MKL sparse BLAS. Stop if either check below fails.** The [December installer log](results/20261228-xeon/setup/install.log) reported `Checking for MKL sparse BLAS ... FALSE` despite MKL linkage. Flag this backend change when comparing results.
  1. Load oneMKL before a clean build. Check that `$MKLROOT/include/mkl_spblas.h` is readable, BLAS++ exports `BLAS_HAVE_MKL` and `RandBLAS_USE_MKL_SPARSE=ON` in the RandBLAS configuration. Save the [detection](https://github.com/BallisticLA/RandBLAS/blob/c8882c51c6c11e3e2c0c82a311d1de6cc08cb195/CMake/MKL_sparse.cmake) log showing `Checking for MKL sparse BLAS ... TRUE` and the header path. Verify that the installed `RandBLAS/config.h` used by the benchmark defines `RandBLAS_HAS_MKL`. If detection fails, check which BLAS++ package CMake found and its exported definitions, correct the package or header search paths and rebuild from clean caches. Save any necessary patch.
  2. Run a short untimed sparse CurlCurl case with the production binary. Save a debugger backtrace or call trace showing a RandBLAS multiply reaching an MKL sparse multiply routine. Dense MKL linkage alone cannot establish this. Remove tracing for all measurements.
- [ ] Verify the [original inputs](results/20261228-xeon/README.md#inputs-and-reproduction) with `python3 -B bench/xeon2026/check_inputs.py "$data"` and compare SHA-256 digests. Reuse the exact dense draws.
- [ ] Reserve an exclusive dual-socket node with headroom above the observed 300.28 GiB peak. Run one job at a time, preferably on the same node. Match the [thread environment](bench/xeon2026/record/environment.sh), 64 physical cores spread 32 per socket and NUMA interleaving. Verify actual placement inside the Slurm step.

### Verify all five clustered seeds before launching the campaign

- [ ] On the allocated node, run just the full-width RSVD checkpoint on `ABRIK_test_wishart_10k.bin` for **seeds 0, 1, 2, 3 and 4**. Use the production build settings and thread placement, nominal budget 20,000, requested rank 10,000 and block size 32. The [December diagnostic](bench/xeon2026/record/rsvd-diagnostic.cc) accepts the input path, output CSV and seed list. For a separate ISAAC copy, switch both `orth_rf` and `orth_qb` to `HQRQ<double>`, remove the two Cholesky flag fields and record the leading-ten residual as in the speed benchmark. Leave the archived diagnostic unchanged.
- [ ] **Launch the full campaign only after all five calls pass.** For each seed verify status 0, returned rank 10,000, 40,000 measured products, all three output arrays and a finite leading-ten residual. Inspect residuals against the [December successes](results/20261228-xeon/CLUSTERED.md) (about 1.7e−14). Save the source, build command, logs and per-seed CSV separately. If any check fails, stop and report the seed and diagnostics. Repeat the checkpoint in the timed grid.

### Run and reconcile the full grid

Adapt the [recorded scripts](bench/xeon2026/record/) for ISAAC paths, Slurm and fresh phase markers. Preserve seeds, sketches, tolerances, budgets, repeats and measured product counts. Compare coverage against the [run index](results/20261228-xeon/README.md) and [grids](results/20261228-xeon/GRIDS.md).

- [ ] Table 3 adaptive runs and both independent CurlCurl_3 fixed-budget sweeps (1e−5 and 1e−10).
- [ ] Accuracy on Matrices 1 and 6 and dense CurlCurl_0. Export all four spectra, including the clustered matrix.
- [ ] Counted speed on Matrices 1 and 6, CurlCurl_2, CurlCurl_4 and the clustered matrix. Keep all 1,593 scheduled rows, including failures. Keep the [December Cholesky replay](results/20261228-xeon/CLUSTERED.md) separate from the HQRQ measurements and retain the [dense timing diagnostic](results/20261228-xeon/review/dense-timing/) as a separate check.
- [ ] All 54 December breakdown configurations, including the four longer CurlCurl_3 jobs in `recovered/`. Match the six sparse and nine dense repetitions per configuration.

### Return a reproducible ISAAC archive

- [ ] Match the December [setup](results/20261228-xeon/setup/) and [checks](results/20261228-xeon/checks/) for each node. Capture CPU, caches, SMT, NUMA, DIMM layout and speed, bandwidth trials, frequency policy, OS, kernel, memory settings, loaded modules and tool versions. Save build commands, caches, logs, tests, revisions, diffs and hashes of inputs, sources, installed headers, binaries and loaded libraries. Note anything ISAAC prevents you from measuring.
- [ ] Save Slurm scripts, job IDs, allocation, limits and accounting. For each stage keep the manifest, exact command, relevant environment, UTC boundaries, exit status, stdout, stderr and GNU time -v report. Reproduce every job-table column. Sample worker affinity, page placement, library mappings, CPU use, throttling, swaps and OOM counters during the run.
- [ ] Preserve raw files, failed attempts and retries separately. Publish a run index, machine record, job table, derived CSVs, numerical report, provenance map and SHA-256 inventory alongside the logs. Keep large binaries outside Git and redact credentials. Adapt the [verifier](bench/xeon2026/verify.py) to ISAAC paths and observations, retaining grid and integrity checks. Report actual failures even if they differ from December. Commit the archive and validation output and send Riley the revision.

---

## Earlier plan (superseded)

Max, could you rerun the speed comparisons and the adaptive experiment on the dual Xeon Gold 6430 node, and track down the November accuracy files?
The July and August measurements give us times and residuals, but we need new runs to plot accuracy against the number of matrix-vector products.

## Before submitting jobs on ISAAC

- [ ] From the repository root, set `data` to the directory containing the original inputs. Please save the three dense binaries below outside scratch and share a copy with Riley, even if you finish all the runs on ISAAC. The generators draw random orthogonal factors, and Matrix 6 also has a random spectrum. Keep the binaries out of Git and commit their checksums so we can verify the copies.

```bash
mkdir -p results
(cd "$data" && sha256sum ABRIK_test_mat1.bin ABRIK_test_mat6.bin ABRIK_test_wishart_10k.bin) > results/dense-inputs.sha256
```

- [ ] Put `CurlCurl_2.mtx` and `CurlCurl_4.mtx` in `$data`. Use the [build below](#build-the-benchmarks) with GCC 13.4 and oneMKL 2025.3. The build sets `rl` and `bin`.
- [ ] Allow extra Slurm wall time for setup, residual checks and variation between runs. The July and August CSVs give the following approximate totals for all five repetitions, counting only the last cumulative ABRIK time for each run and block size.

| Speed comparison | Timed work |
| --- | ---: |
| Matrix 1 | 11 min |
| Matrix 6 | 20 min |
| CurlCurl_2 | 1 h 03 min |
| CurlCurl_4 | 3 h 37 min |
| Clustered spectrum | 6 h 24 min |

## Measure the work in Figures 4–6

- [ ] Give one process all 64 physical cores on an exclusive node. Both runners set the thread counts and use `numactl --interleave=all`. The speed comparisons use five runs, ten requested triplets, Householder QR and block sizes 4, 8, 16 and 32. Include CurlCurl_2 for §4.2.
- [ ] Keep the hardware and memory measurements with each job. Both runners save `lscpu` and `numactl --show` in their manifests. Also capture `numactl --hardware` on the compute node and, if available, the DIMM sizes, channel placement and configured speed. Record peak resident memory for each case by running one matrix per job and prefixing the Python run command with `/usr/bin/time -v`. Save stderr in the job log. Slurm's `MaxRSS` for the compute step is another option.

```bash
python3 bench/matvecs.py build "$rl" "$bin"
ABRIK_SPEED_BIN="$bin/ABRIK_speed_counted" python3 -B bench/test_matvecs.py
speed=results/paper-speed
python3 bench/matvecs.py run "$bin/ABRIK_speed_counted" "$data" "$speed" mat1 mat6 curlcurl2 curlcurl4
```

The build applies [this patch](bench/actual_matvecs.patch) to the speed benchmark at `b6be9f94`, builds a separate executable and reverses the patch. Use a clean checkout and finish the build before starting Table 3.
You can give the runner one matrix per job. Each case needs a fresh output directory under `$speed`.

- [ ] Rerun the clustered example for Table 2 with `ABRIK_test_wishart_10k.bin` in `$data`. This job goes to a nominal budget of 20,000. The four above go to 4,096.

```bash
python3 bench/matvecs.py run "$bin/ABRIK_speed_counted" "$data" "$speed" clustered
```

- [ ] In MATLAB, run `addpath('bench'), test_speed_plot` to check both axis conventions, then `run_all` once all four comparisons are in place. For a single CSV you can also use Python with Matplotlib 3.6 or later.

```bash
mkdir -p figures
python3 bench/matvecs.py plot "$speed"/mat1/*_ABRIK_speed_comparisons.csv figures/mat1.png
```

- [ ] Copy the measured plots from `figures/` to the paper's `figures/figs_new/` under the names used by `ex_article.tex`. Check the upper axes in the rebuilt PDF to make sure the July plots have been replaced. CurlCurl_2 supplies the comparison in §4.2 and the clustered run supplies Table 2.

| Figure | MATLAB export | Filename in the paper |
| --- | --- | --- |
| 4 | `perf_Measured_mat1.png` | `perf_Mat_1__10k_dense_.png` |
| 5 | `perf_Measured_mat6.png` | `perf_Mat_6__10k_dense_.png` |
| 6 | `perf_Measured_curlcurl4.png` | `perf_CurlCurl_2_4M.png` |

In a file marked `solver-v1`, `total_matvecs` is the nominal budget and `actual_matvecs` counts products through the formation of both sets of singular vectors. We exclude residual evaluations.
ABRIK includes the initial sketch product once per run at each block size. Spectra counts two products per Gram application and one per recovered vector. RSVD counts the columns it actually processes in every pass.
Earlier files with an `actual_matvecs` column omit some of this work.

- [ ] Check the first point where each method attains a median residual below 1e-10 over all ten triplets (`k_res`). Inspect any early stops or failures. The upper plots take the median residual separately for each measured count at a checkpoint. The lower plots use the median residual and minimum time at each nominal budget. As in July, the Spectra timer ends before vector recovery.
- [ ] Update the abstract, §§3–5, Figures 4–6 and Table 2 from the same runs. The November version of BK differs from July's. Keep each count with its own residual and time. Figures 7–8 can keep the July runtime breakdowns with their nominal budgets.

## Rerun Table 3

- [ ] Use the same node and thread settings as above. Put [CurlCurl_3.mtx](https://sparse.tamu.edu/MM/Bodendiek/CurlCurl_3.tar.gz) in `$data`. You can inspect the arguments with `python3 bench/table3.py plan`.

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

- [ ] Commit the raw speed and adaptive CSVs, logs, manifests, summary and table rows on this branch. Keep the original July and August files. Add the build command, compiler flags and library versions. Check the logs, manifest and CSV headers for private paths before publishing. You can reproduce the table with `python3 bench/table3.py summarize "$out"`.
- [ ] Include the accuracy files and any changes needed to reproduce the November plots. If you still have earlier input hashes, dense generation scripts and seeds, CurlCurl_0 conversion command, Figure 3 PDF export or July and August job scripts, please include those too.
- [ ] Once the numbers agree with the paper, tag the archive and cite that revision in §3.2.

## Build the benchmarks

The [November benchmark](https://github.com/BallisticLA/RandLAPACK/tree/b6be9f949eec3a97c8976f704a04980fd88aa3a7/benchmark) uses the installed RandLAPACK headers.
Use Python 3.8 or later and a fresh installation so the executable and checkout agree. Load GCC, oneMKL and CMake 3.24 or newer before running the [installer](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/docs/INSTALL_SCRIPT.md).

```bash
rl="$PWD/../RandLAPACK-abrik-paper"
project="$PWD/../RandNLA-abrik-paper"
git clone https://github.com/BallisticLA/RandLAPACK.git "$rl"
git -C "$rl" switch --detach b6be9f949eec3a97c8976f704a04980fd88aa3a7
git -C "$rl" submodule update --init RandBLAS
(cd "$rl" && bash install.sh --project-dir="$project" --blas=mkl --no-gpu --no-extras -j 8)
bin="$project/build/benchmark-build"
```
