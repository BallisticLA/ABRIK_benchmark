# ABRIK_benchmark

Benchmarking companion for [RandLAPACK](https://github.com/BallisticLA/RandLAPACK)'s ABRIK
driver (Adaptive Blocked Randomized Incremental Krylov SVD): speed comparisons, runtime
breakdowns, and accuracy analysis against Spectra SVD and RSVD, on dense and sparse inputs.
The results here back the figures of the ABRIK manuscript.

## Paper experiments

The [December 2026 Xeon archive](results/20261228-xeon/) contains the accuracy,
speed, adaptive and fixed-budget runs, the measured spectra and 54 of the 56
historical breakdown configurations. See the [machine and build record](results/20261228-xeon/MACHINE.md)
for the dual Xeon Platinum 8452Y configuration and the [numerical report](results/20261228-xeon/REPORT.md)
for results by figure and table. Three full-width RSVD calls on the clustered
matrix failed. The [failure report](results/20261228-xeon/CLUSTERED.md) preserves
the original rejection and a separate diagnostic replay.

Run `python3 -B bench/xeon2026/verify.py` to check the archive offline.
For Table 3, run `python3 bench/table3.py summarize results/20261228-xeon`
or use `results/20261212-spark` to recover the original Spark rows.
Both summaries use the August reference. The [fresh sweeps](results/20261228-xeon/derived/sweep-stops.csv)
give the fixed-budget comparison on the Xeon.

MATLAB's `run_all` reads [accuracy](results/paper-accuracy/) and
[measured speed](results/paper-speed/) from the Xeon run. It still selects the
historical breakdown and adaptive files. The [new panel inputs](results/20261228-xeon/derived/figure-breakdowns/)
use nominal budgets. See the [original instructions](TODO-Max.md) to build the
[instrumented benchmark](bench/actual_matvecs.patch). For new runs, choose
fresh destinations outside the archived directories.

## Earlier benchmark suite

1. **Benchmarks**: [`bench/run_benchmarks.sh`](bench/run_benchmarks.sh) drives the C++
   benchmark binaries built by RandLAPACK (`ABRIK_speed_comparisons`,
   `ABRIK_runtime_breakdown`, `ABRIK_accuracy_analysis`). It requires the
   `RANDNLA_PROJECT_DIR` environment variable set by RandLAPACK's `install.sh`, writes CSVs
   to `results/`, and supports `--quick`. Input matrices are read from `matrices/` (not in
   git; see `.gitignore` for provenance).
2. **Plots**: [`run_all.m`](run_all.m) (MATLAB) reads `results/` and exports 300-dpi PNGs
   to `figures/`. It uses the Rayleigh-quotient metric when
   `results/paper-accuracy/` is present. Otherwise it plots the older October data.
   Figure styling is centralized at the top of the script via `groot`
   defaults and cleaned up on exit.

## Repository layout

All BallisticLA benchmark repos share one layout convention (folder roles are fixed; file
names within folders may vary):

| Folder | Role |
|---|---|
| `bench/` | Benchmark-driving code (`run_benchmarks.sh`) |
| `plotting/` | Plotting functions and CSV parsing helpers |
| `results/` | Benchmark output CSVs (tracked: the paper record) |
| `figures/` | Exported figures (not tracked: regenerable via `run_all.m`) |
| `matrices/` | Large input matrices (not tracked; regenerable/downloadable) |
| `utils/` | `generators/` (matrix generation) and `prototypes/` (exploratory scripts) |
| `archive/YYYY-MM-DD-<reason>/` | Retired material (created on first use) |
| `run_all.m` | Plotting entry point |

**Data policy**: `results/` CSVs are tracked in git as the permanent record behind the
paper figures; `figures/` and `matrices/` are regenerable and stay out of git.
