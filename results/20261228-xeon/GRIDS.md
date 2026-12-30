# Breakdown grids, spectra and fixed budgets

These measurements followed the speed runs on the [same server](MACHINE.md). After the [clustered case](CLUSTERED.md), the [continuation](../../bench/xeon2026/record/continuation.sh) checked the grid and repeated the three failed calls separately. The [driver](../../bench/xeon2026/record/extension.py) then ran the twelve cases in [the case list](../../bench/xeon2026/record/extra_cases.py). Each case has a raw CSV and a manifest in [additional/](additional/). Four longer breakdowns followed in [recovered/](recovered/). The [logs](logs/) contain the exact commands, timings, standard output and standard error.

## Timing components for Figures 7 and 8

The archived build of `ABRIK_runtime_breakdown` uses a fixed sketch and Householder QR. Iterations double from two through the maximum in each row, including the four added configurations. Each configuration is an independent ABRIK call, including the final extraction. All rows remain in the archive.

| Input | Block size | Maximum iterations | Configurations | Repeats | Rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matrix 1 | 16 | 256 | 8 | 9 | 72 |
| Matrix 6 | 16 | 256 | 8 | 9 | 72 |
| CurlCurl_3 | 4 | 1024 | 10 | 6 | 60 |
| CurlCurl_3 | 8 | 1024 | 10 | 6 | 60 |
| CurlCurl_3 | 16 | 1024 | 10 | 6 | 60 |
| CurlCurl_3 | 32 | 256 | 8 | 6 | 48 |

The first expansion kept the July dense grid and every sparse point at or below 4,096 nominal products. The [second expansion](../../bench/xeon2026/record/recovery.py) adds the following four points after both independent sweeps. Each has a separate directory in `recovered/`. All ten breakdown jobs use the same installed executable, thread settings and fixed-sketch convention. The added configurations start in fresh processes. Every configuration consists of six calls on CurlCurl_3 or nine on a dense input.

| Block size | Iterations added | Nominal products | Extra rows |
| ---: | ---: | ---: | ---: |
| 8 | 1024 | 8192 | 6 |
| 16 | 512 | 8192 | 6 |
| 32 | 256 | 8192 | 6 |
| 16 | 1024 | 16384 | 6 |

This selection restores all 1,024-iteration cases for block sizes 4, 8 and 16. Block sizes 8, 16 and 32 all reach 8,192 nominal products. Block size 4 already reaches the July limit of 1,024 iterations at 4,096 products. The §5 comparison at 4,096 is available for every block size.

The two omitted configurations both use block size 32. The 512-iteration case has a comparable memory requirement to the added 1,024-iteration case at size 16. The choice of four additions favors completing three historical series. The 1,024-iteration case at size 32 exceeds physical memory on this machine. For even iteration count `p`, block size `b` and order `n = 1,219,574`, two full-width bases and both output factors require about `8 n (2bp + b)` bytes on their own. This is 148.95–149.16 GiB for the three 8,192-product points, 297.89 GiB for the added 16,384-product point and 595.79 GiB for the omitted 32,768-product point. Linux reported 503 GiB. The memory estimates exclude bands, compressed factors, input and workspace. The job logs give actual peak RSS.

Select the entire row with the shortest positive `total_t` per block size and iteration count, breaking ties by file order. The derived `fastest_run` is the zero-based repeat index within that configuration. The 13 timing fields are in microseconds. Exclude the overlapping `main_loop_t` aggregate. Group `r_cpy_t`, `s_cpy_t`, `norm_t` and `t_rest` as Other. Add `reorth_t`, `qr_t` and `ungqr_t` for orthogonalization. The dense product and sparse product times both occupy `gemm_A_t`. These conventions match [the MATLAB reader](../../plotting/abrik_runtime_breakdown.m). The breakdown axis is nominal, excluding the initial sketch product. The new BK implementation may shift the distribution of work relative to July.

The [pinned BK source](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/RandLAPACK/comps/rl_bk.hh#L652-L763) explains two details of these timers. In `RandLAPACK/comps/rl_bk.hh`, lines 652–697, the second projection acts on the retained columns. Its refactorization timer includes the triangular update to the band. Lines 712–763 count the initial operator product in the input product timer. Thus the percentages include work that the nominal horizontal axis omits. The CSV records the requested limit on iterations. It gives no separate count of the iterations actually completed by BK.

## One input per breakdown panel

The [MATLAB reader](../../plotting/abrik_runtime_breakdown.m) accepts one file at a time. The final verifier assembles the six panel inputs below in `derived/figure-breakdowns/`. For block sizes 8, 16 and 32 each panel combines separate processes. The verifier checks that the metadata agree apart from the list of budgets, copies the original measurements in increasing budget order and lists the source files in the header. It then checks every numerical row byte for byte and verifies the fastest repeat selected for each bar. The [six CSVs](derived/figure-breakdowns/) can be passed directly to the reader. The original measurements are in [additional](additional/) and [recovered](recovered/).

| Panel | File | Rows |
| --- | --- | ---: |
| Matrix 1 | `mat1-b16.csv` | 72 |
| Matrix 6 | `mat6-b16.csv` | 72 |
| CurlCurl_3, block size 4 | `cc3-b4.csv` | 60 |
| CurlCurl_3, block size 8 | `cc3-b8.csv` | 60 |
| CurlCurl_3, block size 16 | `cc3-b16.csv` | 60 |
| CurlCurl_3, block size 32 | `cc3-b32.csv` | 48 |

## Exact input files for the spectrum plot

[The exporter](../../bench/xeon2026/record/spectrum.cc) reads the original row-major doubles, calls oneMKL DGESDD with `jobz=N`, and records the entire descending list with 17 significant digits. It checks the squared Frobenius norm, performs a known-answer test on a nonsymmetric matrix before the first run and saves its build command and linkage. The four exports cover the three dense test problems and the densified CurlCurl_0 reference. The two lists for Figure 3 let a later plot use the actual draw. The [spectrum checks](derived/spectra.csv) compare the first 256 values against the GESDD accuracy references wherever available. The values-only runtime must stay separate from the full-vector GESDD references in Table 2.

## Independent stopping points for §4.3

For each tolerance, the unmodified `ABRIK_adaptive_hard` program takes five matched sketches, block size 4, rank 10 and independent calls at 16, 32, 48, … iterations through convergence, with 1,024 as the maximum. Each new point starts from scratch. Use only the `sweep` rows for the first fixed budget meeting the tolerance. The CSV’s `matvecs` column excludes the initial sketch and the residual check. The other five rows per tolerance are adaptive controls with growth factor 2. Keep those controls out of Table 3, whose 20 measurements already form a matched comparison.

The [Table 3 summarizer](../../bench/table3.py) reads the historical August sweeps. Its [output](summary.txt) is preserved here. The [Xeon sweep summary](derived/sweep-stops.csv) reports the fresh measurements. The [verifier](../../bench/xeon2026/extensions.py) checks that the sketches start with the same residuals as the Table 3 runs and stop at the same sampled budgets as in August.
