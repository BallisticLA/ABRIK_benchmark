# ABRIK experiments for the paper

## Max’s TODO — repeat the complete December 28–29 campaign on ISAAC

Max, please rerun **every stage** of the [December Xeon campaign](results/20261228-xeon/) on ISAAC, including the last jobs that finished December 30 UTC. Use the [25-row job table](results/20261228-xeon/derived/jobs.csv) as your checklist and the [per-job logs](results/20261228-xeon/logs/) for exact commands. Run accuracy from scratch and put **all** outputs in a fresh `results/YYYYMMDD-isaac/` tree, including speed and accuracy. Preserve the December archive.

### Before timing anything

- [ ] Match the [machine and build record](results/20261228-xeon/MACHINE.md) where possible, including source revisions, GCC 13.4, oneMKL 2025.3 ILP64 with GNU threading, compiler flags and product counting. For ISAAC use the [updated speed patch](bench/actual_matvecs.patch). It uses Householder QR (`HQRQ`) for both RSVD orthogonalizations, replacing the [December patch](bench/xeon2026/record/actual_matvecs.patch) that left Cholesky QR in place. Start with the [build commands below](#build-the-benchmarks). Record every difference.
- [ ] **Make sure RandBLAS actually uses MKL sparse BLAS. Stop if either check below fails.** The [December installer log](results/20261228-xeon/setup/install.log) reported `Checking for MKL sparse BLAS ... FALSE` despite MKL linkage. Flag this backend change when comparing results.
  1. Load oneMKL before a clean build. Check that `$MKLROOT/include/mkl_spblas.h` is readable, BLAS++ exports `BLAS_HAVE_MKL` and `RandBLAS_USE_MKL_SPARSE=ON` in the RandBLAS configuration. Save the [detection](https://github.com/BallisticLA/RandBLAS/blob/c8882c51c6c11e3e2c0c82a311d1de6cc08cb195/CMake/MKL_sparse.cmake) log showing `Checking for MKL sparse BLAS ... TRUE` and the header path. Verify that the installed `RandBLAS/config.h` used by the benchmark defines `RandBLAS_HAS_MKL`. If detection fails, check which BLAS++ package CMake found and its exported definitions, correct the package or header search paths and rebuild from clean caches. Save any necessary patch.
  2. Run a short untimed sparse CurlCurl case with the production binary. Save a debugger backtrace or call trace showing a RandBLAS multiply reaching an MKL sparse multiply routine. Dense MKL linkage alone cannot establish this. Remove tracing for all measurements.
- [ ] Set `data` to the input directory. Verify the [original inputs](results/20261228-xeon/README.md#inputs-and-reproduction) with `python3 -B bench/xeon2026/check_inputs.py "$data"` and compare SHA-256 digests. Reuse the exact dense draws.
- [ ] Reserve an exclusive dual-socket node with headroom above the observed 300.28 GiB peak. Run one job at a time, preferably on the same node. Match the [thread environment](bench/xeon2026/record/environment.sh), 64 physical cores spread 32 per socket and NUMA interleaving. Verify actual placement inside the Slurm step.

### Verify all five clustered seeds before launching the campaign

- [ ] On the allocated node, run just the full-width RSVD checkpoint on `ABRIK_test_wishart_10k.bin` for **seeds 0, 1, 2, 3 and 4**. Use the production build settings and thread placement, nominal budget 20,000, requested rank 10,000 and block size 32. The [December diagnostic](bench/xeon2026/record/rsvd-diagnostic.cc) accepts the input path, output CSV and seed list. For a separate ISAAC copy, switch both `orth_rf` and `orth_qb` to `HQRQ<double>`, remove the two Cholesky flag fields and record the leading-ten residual as in the speed benchmark. Leave the archived diagnostic unchanged.
- [ ] **Launch the full campaign only after all five calls pass.** For each seed verify status 0, returned rank 10,000, 40,000 measured products, all three output arrays and a finite leading-ten residual. Inspect residuals against the [December successes](results/20261228-xeon/CLUSTERED.md) (about 1.7e−14). Save the source, build command, logs and per-seed CSV separately. If any check fails, stop and report the seed and diagnostics. Repeat the checkpoint in the timed grid.

### Run and reconcile the full grid

Adapt the [recorded scripts](bench/xeon2026/record/) for ISAAC paths, Slurm and fresh phase markers. Preserve seeds, sketches, tolerances, budgets, repeats and measured product counts. Compare coverage against the [run index](results/20261228-xeon/README.md) and [grids](results/20261228-xeon/GRIDS.md).

- [ ] Table 3 adaptive runs and both independent CurlCurl_3 fixed-budget sweeps (1e−5 and 1e−10).
- [ ] Accuracy on Matrices 1 and 6 and dense CurlCurl_0. Export all four spectra, including the clustered matrix.
- [ ] Counted speed on Matrices 1 and 6, CurlCurl_2, CurlCurl_4 and the clustered matrix. Check that the new CSV header includes singular triplet extraction in Spectra’s time. The December timer stopped before vector recovery. Both campaigns count the recovery products and exclude residual evaluation. Keep all 1,593 scheduled rows, including failures. Keep the [December Cholesky replay](results/20261228-xeon/CLUSTERED.md) separate from the HQRQ measurements and retain the [dense timing diagnostic](results/20261228-xeon/review/dense-timing/) as a separate check.
- [ ] All 54 December breakdown configurations, including the four longer CurlCurl_3 jobs in `recovered/`. Match the six sparse and nine dense repetitions per configuration.

### Return a reproducible ISAAC archive

- [ ] Match the December [setup](results/20261228-xeon/setup/) and [checks](results/20261228-xeon/checks/) for each node. Capture CPU, caches, SMT, NUMA, DIMM layout and speed, bandwidth trials, frequency policy, OS, kernel, memory settings, loaded modules and tool versions. Save build commands, caches, logs, tests, revisions, diffs and hashes of inputs, sources, installed headers, binaries and loaded libraries. Note anything ISAAC prevents you from measuring.
- [ ] Save Slurm scripts, job IDs, allocation, limits and accounting. For each stage keep the manifest, exact command, relevant environment, UTC boundaries, exit status, stdout, stderr and GNU time -v report. Reproduce every job-table column. Sample worker affinity, page placement, library mappings, CPU use, throttling, swaps and OOM counters during the run.
- [ ] Preserve raw files, failed attempts and retries separately. Publish a run index, machine record, job table, derived CSVs, numerical report, provenance map and SHA-256 inventory alongside the logs. Keep large binaries outside Git and redact credentials. Adapt the [verifier](bench/xeon2026/verify.py) to ISAAC paths and observations, retaining grid and integrity checks. Report actual failures even if they differ from December. Commit the archive and validation output and send Riley the revision.

### Build the benchmarks

The [pinned benchmark](https://github.com/BallisticLA/RandLAPACK/tree/b6be9f949eec3a97c8976f704a04980fd88aa3a7/benchmark) uses the installed RandLAPACK headers.
Run these commands from the benchmark repository root. Use Python 3.9 or later and a fresh installation so the executable and checkout agree. Load GCC, oneMKL and CMake 3.24 or newer before running the [installer](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/docs/INSTALL_SCRIPT.md).

```bash
rl="$PWD/../RandLAPACK-abrik-paper"
project="$PWD/../RandNLA-abrik-paper"
git clone https://github.com/BallisticLA/RandLAPACK.git "$rl"
git -C "$rl" switch --detach b6be9f949eec3a97c8976f704a04980fd88aa3a7
git -C "$rl" submodule update --init RandBLAS
(cd "$rl" && bash install.sh --project-dir="$project" --blas=mkl --no-gpu --no-extras -j 8)
bin="$project/build/benchmark-build"
python3 bench/matvecs.py build "$rl" "$bin"
ABRIK_SPEED_BIN="$bin/ABRIK_speed_counted" python3 -B bench/test_matvecs.py
```

For the December archive, see the [original plan and commands](https://github.com/BallisticLA/ABRIK_benchmark/blob/19ea550004c52dcb9e50400c92e4b0d45e2478e6/TODO-Max.md#earlier-plan-superseded).
