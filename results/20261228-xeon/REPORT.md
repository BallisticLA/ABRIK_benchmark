# Numerical results on the Xeon Platinum 8452Y

[Run index](README.md) · [Machine and build](MACHINE.md) · [Grids and definitions](GRIDS.md) · [Clustered RSVD failures](CLUSTERED.md)

The comparison tables give times in seconds. For speed comparisons the criterion is a **five-run median residual below 1e−10 over all ten leading triplets**. For each partial SVD method the reported speed is based on the minimum time among the five repetitions at that checkpoint. The residual and time can come from different repetitions. Median times are also reported where indicated.

## Figures 1–2 and Appendix B.2

The [three accuracy files](../paper-accuracy/) contain 3,840 records with 16 fields each. The [timestamped originals and manifest](20261228-222428-accuracy/) preserve the input names, output hashes and commands. Each file covers five runs of 256 triplets. The [per-index medians](derived/accuracy-medians.csv) and [summary by input](derived/accuracy-statistics.csv) give the following checks.

- On Matrix 1, 116 median two-sided residuals fall below 0.001. On Matrix 6, 24 do. Both the Rayleigh-quotient error measure and the singular-vector error stay within a factor of ten of the median residual at all 140 indices.
- For a concrete reading of “leading” in §2.3, the first ten CurlCurl_0 triplets have median two-sided residuals from 2.51e−15 to 3.81e−15 and vector errors from 1.89e−12 to 9.92e−12. Indices 6 and 7 exceed the old 6e−12 upper figure. The relative gaps to the next singular value range from 2.60e−5 to 2.24e−4.
- On CurlCurl_0 at triplet 120 the median one-sided residual is 2.4267e−15. The two-sided residual is 0.120879 and the vector error is 0.980882.
- **Three individual rows exceed the manuscript’s strict 2.4e−15 bound on `rq_gap`.** The [affected rows](derived/accuracy-gap-exceptions.csv) are Matrix 1, run 2, index 203 and CurlCurl_0, runs 1 and 2, indices 14 and 255 respectively. The maximum is 2.67150109886415e−15 at the last of these. All three values are below 2.7e−15.
- The signed quantity `rq_diff` is slightly negative in 120 rows. The largest magnitude among these is 5.35e−26. The [accuracy check](logs/accuracy-check.txt) validates the reported `sval_rq` using the absolute value in its defining formula. All original values and signs are preserved.

## Figure 3 and the clustered spectrum

[The spectrum checks](derived/spectra.csv) cover all 41,083 values from the four actual inputs. For the plot use the one-based `i,sigma` pairs in [Matrix 1](additional/spectrum-mat1/values.csv) and [Matrix 6](additional/spectrum-mat6/values.csv). The second file contains the measured spectrum of the original random draw. The first 256 singular values agree with the full-vector accuracy references to a maximum relative discrepancy below 2.3e−14 across these two inputs and [CurlCurl_0](additional/spectrum-curlcurl0/values.csv).

The [clustered spectrum](additional/spectrum-clustered/values.csv) gives a relative gap of 1.0500011e−7 between the tenth and eleventh singular values. Exactly 8,660 values exceed half the tenth. The largest absolute differences from the specified formulas for Matrix 1 and the clustered input are 6.67e−16 and 8.33e−15 respectively, rounded up. The exports used values-only DGESDD. Use the speed measurements for full-vector GESDD timing.

## Figures 4–6 and §4.2

[All five speed cases](../paper-speed/) use `solver-v1`. For the upper panels use [measured products](derived/speed-products.csv), keeping different counts at a checkpoint separate. For the lower panels use the [nominal checkpoint summaries](derived/speed-budgets.csv). The [verifier](../../bench/xeon2026/verify.py) checks both sets of points against the [benchmark plotter](../../bench/matvecs.py). The benchmark includes some early points with fewer than ten triplets. The [thresholds](derived/speed-thresholds.csv) and [individual first crossings](derived/speed-first-by-run.csv) enforce the ten-triplet requirement.

The [comparison of ABRIK with block size 4 and Spectra](derived/leading-ten.csv) gives the following first qualifying checkpoints. In each pair the ABRIK value comes first. The time ratio is Spectra divided by ABRIK.

| Input | Nominal budget for both | Products | Median residuals | Fastest times | Ratio | Median-time ratio |
| --- | ---: | --- | --- | --- | ---: | ---: |
| Matrix 1 | 128 | 132 / 116 | 2.09e−14 / 1.22e−14 | 0.686 / 8.420 | 12.27 | 5.06 |
| Matrix 6 | 512 | 516 / 416 | 7.03e−15 / 8.58e−15 | 3.953 / 32.278 | 8.16 | 4.65 |
| CurlCurl_2 | 512 | 516 / 516 | 6.57e−11 / 3.71e−13 | 12.194 / 16.544 | 1.36 | 1.28 |
| CurlCurl_4 | 1,024 | 1,028 / 1,022 | 9.67e−12 / 8.66e−11 | 72.854 / 121.135 | 1.66 | 1.56 |

The first qualifying **nominal** budgets agree for all four pairs. The measured product counts agree only on CurlCurl_2. On that matrix, four of the five ABRIK residuals met the target. All other cells in this comparison had five hits. ABRIK’s counts include the initial sketch and Spectra’s include vector recovery. Spectra’s historical timer ends before that recovery. The solver counts exclude residual evaluations.

Several statements in the current paper depend on timings from the earlier system.

- Only Matrix 1 clears a factor of ten by the fastest-time convention. In both dense cases the fastest block-size-four time is much shorter than its median, 1.670 s on Matrix 1 and 6.945 s on Matrix 6. Run 1 is fastest in both. The median-time ratios in the last column show the sensitivity.
- Moving from 4 to 16 columns lowers the iteration counts on both dense matrices. The block-size-16 minima are **longer** on this run, while their medians are shorter. On Matrix 6 the earliest Spectra point in time is at 1.982 s, before all four ABRIK threshold points. On Matrix 1 all four ABRIK threshold times precede the earliest Spectra point of 1.959 s.
- On both sparse matrices ABRIK with block size four reaches the target fastest. On CurlCurl_4 at budget 1,024 the block-size-eight minimum is 69.212 s and the median residual is 1.60e−6. At 2,048 they become 162.121 s and 8.56e−15.
- At nominal budget 4,096 RSVD uses 8,192 measured products and has median residuals of 1.98e−5, 0.336, 1.145 and 1.524 in the order of the table. None of the four RSVD series meets the target. For its separate full-width behavior on the clustered matrix see [the investigation](CLUSTERED.md).

## Table 2

[ABRIK with block size 16 and the single full-vector reference for each input](derived/table2.csv) use the same dense files as the other measurements.

| Input | Nominal budget | Measured products | Max. columns | Median residual | Hits | ABRIK (s) | GESDD (s) |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Matrix 1 | 256 | 272 | 128 | 4.17e−14 | 5/5 | 1.269 | 110.958 |
| Matrix 6 | 1,024 | 1,040 | 512 | 7.29e−15 | 5/5 | 6.048 | 111.798 |
| Clustered | 16,384 | 16,400 | 8,192 | 7.53e−5 | 0/5 | 167.025 | 93.545 |
| Clustered | 20,000 | 20,000 or 20,016 | 10,000 | 1.68e−14 | 5/5 | 294.803 | 93.545 |

All five runs first met the target at the same checkpoint on each matrix. On the clustered input even the preceding checkpoint took more time than the full SVD. At the last checkpoint, the fastest block-size-16 run used 20,016 products. The two rows share one GESDD observation. [The BK stops](derived/speed-stops.csv) explain the varying counts.

## Table 3 and §4.3

The [four Table 3 commands](manifest.json) each produced five adaptive measurements, giving ten [same-seed comparisons](derived/table3-pairs.csv). The [generated table rows](table3.tex) and [stock summary](summary.txt) are reproducible with the [Table 3 summarizer](../../bench/table3.py). Time saved is computed for each sketch as `100 × (1 − time(1.25) / time(2))`. Stopping iterations, number of checks and product counts match the December Spark run.

| Tolerance | Iterations with growth 2 | Iterations with growth 1.25 | Xeon savings | Xeon median | Spark median |
| --- | ---: | --- | ---: | ---: | ---: |
| 1e−5 | 512 | 304 for three seeds, 380 for two | 26.87–45.46% | 44.67% | 51.00% |
| 1e−10 | 512 | 475 for all five | 0.59–0.91% | 0.73% | 3.03% |

At the tighter tolerance all five paired times were lower with more frequent checks. Saving 37 Krylov iterations avoided 148 products. Ten additional checks cost 200 products, so the total rose from 2,172 to 2,224. The sub-one-percent time differences warrant caution. Each pairing was timed once.

The [fresh independent scans](derived/sweep-stops.csv) comprise 97 fixed-budget calls at [1e−5](additional/sweep-5/) and 132 at [1e−10](additional/sweep-10/), each starting from scratch. The first qualifying sampled **iteration** counts agree with August on every sketch. The residuals at all 97 shared points agree at the precision printed by the program.

| Tolerance | Seed 0 | Seed 1 | Seed 2 | Seed 3 | Seed 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1e−5 | 304 | 304 | 320 | 320 | 304 |
| 1e−10 | 416 | 416 | 432 | 432 | 416 |

The program also emitted one doubling control per seed and tolerance. All ten controls agree with the corresponding Table 3 iterations and residuals. At 1e−10 their timing changes relative to the first doubling runs range from −0.40% to +0.72%, comparable to the observed savings. These controls stay separate from Table 3. The stock summary names the August reference by design. Use the fresh scans above for the single-machine comparison.

## Figures 7–8

The [initial breakdowns](additional/) and [four restored configurations](recovered/) contain 144 dense and 228 sparse calls. The [six panel inputs](derived/figure-breakdowns/) collect all repetitions, with the source of each file listed in its header. [The 54 summaries](derived/breakdowns.csv) use the complete row from the fastest repetition at each configuration. Each configuration uses a fixed sketch. See [the exact grids and timing definitions](GRIDS.md).

At block size 16 on the two dense inputs, products with the input account for 19.82–53.50% of the selected times and orthogonalization for 23.91–64.72%. The July percentages come from an earlier BK implementation. [The comparison with July](derived/breakdown-coverage.csv) covers all 16 dense and 38 of the 40 sparse configurations. The four additions restore 1,024 iterations at sizes 8 and 16, 512 iterations at size 16 and 256 iterations at size 32. Only the two points at size 32 with 512 or 1,024 iterations remain outside the selected grid.

At the common nominal budget of 4,096 on CurlCurl_3, the percentages are shares of the fastest complete run. “QR and ORGQR” combines factorization and formation of the explicit orthogonal factor. The total orthogonalization column also includes both projections.

| Block size | Time (s) | Projections | QR and ORGQR | All orthogonalization | Input products |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 265.931 | 66.56% | 10.84% | 77.39% | 18.31% |
| 8 | 187.792 | 48.99% | 25.29% | 74.28% | 19.82% |
| 16 | 192.980 | 29.16% | 50.37% | 79.53% | 14.77% |
| 32 | 286.925 | 11.64% | 76.29% | 87.93% | 8.23% |

The split between projections and QR still reverses as the block size grows. The manuscript’s 84–89% range for all orthogonalization changes to 74.28–87.93%. At block size 4, eliminating the measured QR and ORGQR time would save at most 10.84% if all other costs stayed the same. On this revision the QR timer also covers the triangular update after the second projection. The sum of rounded components can differ from the rounded total.

All four longer configurations used six repeats. Within each group the slowest call took less than 0.2% longer than the fastest. The time for projections grew as a fraction of the total at every step in each of the four sparse series, including the restored points.

| Block size | Iteration limit | Nominal budget | Fastest (s) | Median (s) | Projections | All orthogonalization | Peak RSS (GiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 1,024 | 8,192 | 615.557 | 615.881 | 66.91% | 82.30% | 150.07 |
| 16 | 512 | 8,192 | 506.498 | 506.999 | 43.82% | 82.16% | 150.09 |
| 32 | 256 | 8,192 | 652.436 | 652.800 | 20.58% | 87.70% | 150.23 |
| 16 | 1,024 | 16,384 | 1,506.596 | 1,507.819 | 58.28% | 84.02% | 300.28 |

At budget 4,096, block size 8 had the shortest time. At 8,192 the shortest of the three measured times came from block size 16. At that block size doubling the budget from 8,192 to 16,384 nearly tripled elapsed time. The fastest run spent 222 s on projections at the smaller budget and 878 s at the larger one. The [largest job](checks/recovered-b16-p1024-runtime.txt) used 64 distinct processor sets and spread pages across both sockets. No swapping or out-of-memory kills were recorded.

## Timing variation

For Matrix 1 at 32 iterations and block size 16, the [nine repetitions](additional/breakdown-mat1/) with the same sketch ranged from 0.614 to 2.695 s. The first was the fastest. The QR component alone changed from 0.037 to about 1.02 s. At 256 iterations on [Matrix 6](additional/breakdown-mat6/) the first three calls took 12.45–12.69 s and the remaining six took 7.46–7.78 s. Use these cases with care when attributing component costs to the spectrum. No observations were trimmed.

[Host counters](checks/host-health-midrun.txt) showed zero CPU throttling counts, swap-ins, swap-outs and out-of-memory kills after the dense jobs. The [final check](checks/host-health-finish.txt) found the same zero counts. The [GNU time logs](logs/) show 34.6 million voluntary context switches during the Matrix 1 breakdown compared with 1.16 million during Matrix 6. The [system activity history](checks/cpu-history.csv) is aggregated over approximately ten minutes and can mix stages. The interval ending 14:40:22 UTC recorded about 1,729 new tasks per second during dense measurements. These observations do not establish a single cause.

A [20-second sample](checks/spectra-clustered-cpu-1024.txt) during clustered Spectra consumed 20.01 CPU seconds. Just one of 64 threads accumulated appreciable CPU time in this sample. Sixty-four threads were configured for each job. Sustained use of all 64 cores throughout a solver should not be inferred from that setting.

A separate [54-call replay](review/dense-timing/) reproduced the timing variation on Matrix 1 after all 25 measurement jobs had stopped. It used the original executable and repeated the first six iteration limits, 2 through 64, with nine calls per limit. At 32 iterations the fastest and slowest calls took 0.712 and 2.769 s, a factor of 3.89. The QR timer grew from 0.043 to 1.012 s between those two calls.

The [sampled counters](derived/diagnostic-timing.csv) indicate that the process consumed about 40 CPU seconds per second of elapsed time at 16 iterations and 17 at 32 iterations. Over the same intervals the host’s context switches rose from about 64,000/s to 201,000/s. These measurements group samples by completed CSV rows, so the boundaries are approximate. The replay supports reporting timing variability alongside minima. It does not isolate a cause. Its rows are excluded from the measurements above.
