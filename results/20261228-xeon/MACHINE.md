# Machine and build for the December 2026 Xeon measurements

One phoenixNAP Bare Metal Cloud `d3.m5.xlarge` in US Southwest 1 ran every measurement from December 28 at 21:52:43 through December 30 at 00:50:58 UTC. The [probe on this node](setup/hardware-probe.txt) identifies **two Intel Xeon Platinum 8452Y processors**. The Gold 6430 mentioned in the [original plan](../../TODO-Max.md) explains the CPU warning in the [runner output](logs/table3.err). Use the configuration below for the [December results](README.md).

## Processors, placement and memory

| Property | Observed configuration |
| --- | --- |
| Architecture | x86-64, Intel family 6, model 143, stepping 8. The probe records the complete instruction flags. |
| Physical cores | Two sockets with 32 active cores each, two hardware threads per core, 128 logical CPUs online and eligible |
| Caches | Per core, 48 KiB L1 data, 32 KiB L1 instruction and 2 MiB L2. Per socket, 67.5 MiB L3. |
| Frequency policy | 1.90 GHz base, 0.80–3.20 GHz reported range, Intel P-state active, turbo allowed, `powersave` governor and `balance_performance` preference |
| NUMA | Two Linux nodes. Node 0 has CPUs 0–31 and 64–95. Node 1 has CPUs 32–63 and 96–127. Local and remote distance entries are 10 and 21. |
| Installed memory | Sixteen 32 GB dual-rank DDR5 DIMMs, part `M321R4GA3BB6-CQKET`. One DIMM per channel, eight channels per socket, configured at 4,800 MT/s. |
| Memory visible to Linux | 528,013,348 KiB total, about 503.55 GiB. The two nodes report 257,662 and 257,975 MB in `numactl --hardware`. Swap capacity was 8 GiB. |
| Memory policy | `numactl --interleave=all`, 4 KiB base pages, transparent huge pages set to `madvise`, kernel NUMA balancing enabled |
| Bandwidth | 279.69 GB/s median over the last seven of ten recorded interleaved triad trials |

The [probe script](setup/probe.sh) records `lscpu`, memory topology, DIMM bank locators and clock settings. Each socket has two groups of four memory channels in the DIMM labels. Linux exposed two NUMA nodes in total. The triad uses three arrays of 2²⁷ doubles and counts 24 logical bytes per element. It discards one warm-up pass and reports all ten subsequent trials. The probe alone used `-march=native` for this bandwidth test.

The [environment](../../bench/xeon2026/record/environment.sh) set the following values for one benchmark process at a time.

```bash
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=64
export OMP_PLACES=cores OMP_PROC_BIND=spread
export OMP_DYNAMIC=FALSE MKL_DYNAMIC=FALSE OMP_MAX_ACTIVE_LEVELS=1
unset KMP_AFFINITY GOMP_CPU_AFFINITY MKL_DOMAIN_NUM_THREADS OMP_THREAD_LIMIT
```

The [placement test](../../bench/xeon2026/record/affinity.cc) observed 64 distinct physical cores, 32 on each socket, at [initial setup](setup/affinity.txt), [the additional measurements](setup/additional-affinity.txt) and [the longer runs](setup/recovery-affinity.txt). Each manifest records the parent process’s CPU mask and NUMA policy **before** launch. The command in that manifest sets interleaving for the child. The [pre-run check](setup/pre-run.txt) shows the effective policy.

Snapshots from [dense accuracy](checks/accuracy-mat1-runtime.txt), [CurlCurl_4](checks/speed-curlcurl4-runtime.txt), [the clustered matrix](checks/speed-clustered-later-runtime.txt) and [the largest breakdown](checks/recovered-b16-p1024-runtime.txt) show distinct core placements, resident pages on both sockets and the numerical libraries loaded during execution. Configuring 64 workers does not imply continuous use of all cores. The [Spectra sample](checks/spectra-clustered-cpu-1024.txt) accumulated about one CPU second per second of wall time. See [timing variation](REPORT.md#timing-variation).

## Toolchain and libraries

| Component | Recorded version or revision |
| --- | --- |
| Operating system | Ubuntu 24.04.5 LTS, Linux 6.8.0-139-generic, glibc 2.39 |
| Build tools | GCC, G++ and GFortran 13.4.0, CMake 3.31.8, GNU binutils 2.42, Python 3.12.3 |
| Numerical library | Intel oneMKL 2025.3.0, build 20251007, ILP64 interface, GNU threading layer and `libgomp` |
| [ABRIK_benchmark](https://github.com/BallisticLA/ABRIK_benchmark/tree/0f15c18851e9e0142316352216b459beb864ee22) | `0f15c18851e9e0142316352216b459beb864ee22` |
| [RandLAPACK](https://github.com/BallisticLA/RandLAPACK/tree/b6be9f949eec3a97c8976f704a04980fd88aa3a7) | `b6be9f949eec3a97c8976f704a04980fd88aa3a7` |
| [RandBLAS](https://github.com/BallisticLA/RandBLAS/tree/c8882c51c6c11e3e2c0c82a311d1de6cc08cb195) | `c8882c51c6c11e3e2c0c82a311d1de6cc08cb195` |
| [BLAS++](https://github.com/BallisticLA/blaspp/tree/2628ac538fee95417429c846f09f1017c764a2a8) | `2628ac538fee95417429c846f09f1017c764a2a8` |
| [LAPACK++](https://github.com/BallisticLA/lapackpp/tree/047cb8c999866f3b8558de7d5ea2165e108835b5) | `047cb8c999866f3b8558de7d5ea2165e108835b5` |
| Other dependencies | Random123 v1.14.0. [Archive URLs and SHA-256 digests](setup/benchmark-deps.txt) pin Eigen, Spectra and fast_matrix_market. |

The [system packages](setup/packages.txt) include Ubuntu’s default compilers. The measurements used the [separately built GCC 13.4.0](../../bench/xeon2026/record/compiler.sh) and Kitware’s CMake distribution. The [version record](setup/versions.txt) gives the paths, configuration and library search order. The [toolchain](setup/toolchain-downloads.sha256), [Python wheels](setup/wheels.sha256), [installed packages](setup/wheels.txt), [source commits and tree IDs](setup/commits.txt) and [dependency commits](setup/build/dependency-commits.txt) identify those inputs.

The [build script](../../bench/xeon2026/record/build.sh) used a fresh install with `bash install.sh --project-dir="$project" --blas=mkl --no-gpu --no-extras -j 8`. The [installer log](setup/install.log), [CMake cache](setup/build/CMakeCache.txt) and [compiler and linker records](setup/build/) document the resulting build. The four CMake benchmark targets used `-O3 -DNDEBUG -std=gnu++20 -g -fopenmp`. They link to `libmkl_gf_ilp64`, `libmkl_gnu_thread` and `libmkl_core`. The [ILP64 test](setup/build/conftest.txt) passed. The [values-only spectrum exporter](../../bench/xeon2026/record/spectrum.cc) has its own [build and self-test](setup/build/spectrum-build.txt).

The [counting patch](../../bench/actual_matvecs.patch) was applied to the speed benchmark, compiled into `ABRIK_speed_counted` and reversed before timing. The [counted driver tests](setup/test-matvecs.txt) and [paper tests](setup/test-paper.txt) ran on the server. The [benchmark files](setup/benchmark.sha256), [original library sources](setup/randlapack.sha256), [installed headers](setup/build/installed-headers.sha256), [matching source headers](setup/build/matching-headers.sha256), [initial executables](setup/binaries.sha256), [additional executables](setup/additional-binaries.sha256) and [shared libraries](setup/libraries.sha256) have separate digests. The [RSVD diagnostic manifest](review/diagnostic/manifest.json) includes its compilation command and executable digest.

## Resource use

The [job table](derived/jobs.csv) gives UTC boundaries, elapsed seconds, user and system CPU seconds, peak resident memory, page faults, swaps, context switches and exit status. Job time includes I/O, checks and wrapper overhead. Use the individual benchmark CSVs for algorithm timings. The [GNU time reports](logs/) give peak RSS in KiB. The largest recorded peak was **300.28 GiB** for CurlCurl_3 at block size 16 and 1,024 iterations. The CurlCurl_4 speed case peaked at **220.00 GiB**.

The [mid-run](checks/host-health-midrun.txt) and [final](checks/host-health-finish.txt) samples recorded zero core and package throttle counts, zero swap-ins and swap-outs, and zero out-of-memory kills. The [system counters](checks/cpu-history.csv) cover intervals of roughly ten minutes. They can span job boundaries. Per-operation clock frequencies were not measured.
