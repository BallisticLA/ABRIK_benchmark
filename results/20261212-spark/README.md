# CurlCurl_3 on the DGX Spark, December 12, 2026

These four CSVs support the original version of Table 3. Keep the Xeon measurements in a separate directory.
The files match the benchmark output after stripping trailing whitespace.

```bash
python3 bench/table3.py summarize results/20261212-spark
```

We used the CPU on a DGX Spark running Ubuntu 24.04, GCC 13.3.0
(`-O3 -DNDEBUG -std=c++20 -fopenmp -mcpu=native`), NVPL BLAS 0.5.0.1
and NVPL LAPACK 0.3.2 (ILP64, GNU OpenMP). We built RandLAPACK at
`b6be9f949eec3a97c8976f704a04980fd88aa3a7` with RandBLAS at `c8882c51`,
BLAS++ at `f84bc922`, LAPACK++ at `09c3a15b` and Random123 v1.14.0.

The [matrix](https://sparse.tamu.edu/MM/Bodendiek/CurlCurl_3.tar.gz) has SHA-256
`8e8ec93b7748e4cfb5843355b34cd3a0ca69d5f8b50b920ad6fd9a75302c858a` after extraction.
The executable had SHA-256
`902635f509835b1749ee94ecfd821622cf412caddb574fef4b2d4513a7d9d157`.

We ran the cases serially on the ten performance cores. Each invocation uses Philox4x32 seeds 0 through 4.

```bash
export RANDLAPACK_GIT_COMMIT=b6be9f949eec3a97c8976f704a04980fd88aa3a7
export OMP_NUM_THREADS=10 OMP_PROC_BIND=close OMP_MAX_ACTIVE_LEVELS=1
export OMP_PLACES='{5},{6},{7},{8},{9},{15},{16},{17},{18},{19}'
for pair in 5:1.25 5:2 10:2 10:1.25; do
    growth=${pair#*:}
    if [ "$growth" = 2 ]; then cap=512; else cap=400; fi
    taskset -c 5-9,15-19 ./ABRIK_adaptive_hard double . CurlCurl_3.mtx 10 "-${pair%:*}" 16 512 "$cap" 5 1 4 1 "$growth"
done
```

The step of 512 leaves one independent 16-iteration call per seed before the adaptive call.
The harness uses the cap to set the number of retries. With a growth factor of 1.25 and a cap of 400,
rounding up at each retry gives 475 iterations at the last check.

Only the adaptive rows enter the table. Their times include all checks inside the driver.
The benchmark recomputes the residual after stopping the timer. The CSV counts four matvecs
per Krylov iteration. The table adds four for the initial sketch and twenty for each check.
