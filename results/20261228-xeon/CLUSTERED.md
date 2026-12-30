# Clustered spectrum at the largest checkpoint

**All 391 scheduled rows are present. Three of the five full-width RSVD calls failed.** The failures affect one RSVD point on one matrix. The block-size-16 ABRIK rows and the full-vector GESDD reference used in Table 2 are complete.

## What the two exit codes mean

The [native run](../paper-speed/clustered/run.log) reached its completion footer and wrote [the full grid](../paper-speed/clustered/20261229_061402_ABRIK_speed_comparisons.csv). The [original Python checker](../../bench/matvecs.py) then [rejected the first failed row](logs/speed-clustered.err). Because it checks before finalizing the [manifest](../paper-speed/clustered/manifest.json), that manifest has the starting environment and no closing time or CSV hash. The [wrapper record](logs/speed-clustered.json) gives the end time. Both `measure.exit` and the initial dependent gate `extension.exit` record 1.

The [separate audit](review/clustered.json) supplies hashes and checks the grid, footer, rejection, reported product counts, assessed ranks and termination reasons. It re-executes the original checker and requires the same rejection. Its [implementation](../../bench/xeon2026/record/cluster_review.py) permits only the specific failed-call signature in the last RSVD group. The [continuation](../../bench/xeon2026/record/continuation.sh) then reproduced the failures before starting the additional jobs. All of these records are separate from the original CSV.

## RSVD

The nominal budget of 20,000 requests rank 10,000. The run numbers are zero-based sketch seeds.

| Seed | Products | Assessed triplets | Residual | Time (s) | Result |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 39,984 | 0 | — | 18.040323 | Failed |
| 1 | 40,000 | 10 | 1.707100393e−14 | 113.638773 | Returned |
| 2 | 39,984 | 0 | — | 18.363147 | Failed |
| 3 | 39,984 | 0 | — | 18.153028 | Failed |
| 4 | 40,000 | 10 | 1.678966823e−14 | 114.472547 | Returned |

The benchmark encodes failure as `inf` in the residual field. A failed time measures time to failure. There is **no five-run residual or successful time comparison** for this point. Any summary labeled `runs=2, failed_runs=3` describes only the two successful calls. Leave this point out of comparisons requiring all five. The last complete RSVD checkpoint has nominal budget 16,384 and 32,768 measured products. Its median residual is 0.0572473.

### Diagnosis

The [diagnostic](../../bench/xeon2026/record/rsvd-diagnostic.cc) made separate calls on precisely the three affected seeds with the same matrix, solver chain, tolerance, block size and worker settings. Each [replay](review/diagnostic/replay.csv) reproduced 39,984 products, a returned QB width of 9,984, status 6 (`QBSubroutineFailure`) and no output triplets. Every call set `RF_chol_fail=1` and `QB_chol_fail=0`. In these replays, Cholesky factorization of the range finder’s block Gram matrix failed. The two flags resolve which of two paths returned status 6.

The product counts localize the failure. The first 312 blocks of 32 columns were accepted. Each column accounts for two power passes, one application for the range finder and one for the corresponding block of the QB coefficient matrix. The final 16 columns went through the first three applications. Thus `4 × 9,984 + 3 × 16 = 39,984`. A width of 9,984 is internal progress. The solver returned before constructing singular triplets.

The [measured spectrum](additional/spectrum-clustered/values.csv) ends at approximately 0.01414 and 1.50e−18. The model’s last singular value is zero. This near rank deficiency is consistent with sensitivity in the final block. The replay identifies the failing operation but does not establish a unique cause for the difference between seeds. No solver settings, failed observations or timings were replaced.

The [pinned RandLAPACK revision](https://github.com/BallisticLA/RandLAPACK/tree/b6be9f949eec3a97c8976f704a04980fd88aa3a7) identifies the following operations. Line numbers refer to the unpatched library headers.

| File under `RandLAPACK/` | Lines | Evidence |
| --- | --- | --- |
| [`comps/rl_orth.hh`](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/RandLAPACK/comps/rl_orth.hh#L69-L85) | 69–85 | `CholQRQ` forms the Gram matrix and sets the failure flag on a failed `potrf`. |
| [`comps/rl_rf.hh`](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/RandLAPACK/comps/rl_rf.hh#L164-L176) | 164–176 | Range finder applies the operator to the sketch, then orthogonalizes. |
| [`comps/rl_qb.hh`](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/RandLAPACK/comps/rl_qb.hh#L351-L393) | 351–393 | QB shortens the last block and returns the accepted width on a subroutine failure. |
| [`drivers/rl_rsvd.hh`](https://github.com/BallisticLA/RandLAPACK/blob/b6be9f949eec3a97c8976f704a04980fd88aa3a7/RandLAPACK/drivers/rl_rsvd.hh#L232-L250) | 232–250 | A failed QB call exits before the output factors are built. |

## ABRIK

All 20 final ABRIK rows assess ten triplets with residuals below 1e−10. The [17 terminal statuses](derived/speed-stops.csv) occur at the final requested checkpoint, so no subsequent observation is missing. The other three reached the requested budget. The factorization’s Frobenius norm test and available basis dimensions govern the terminal statuses. The ten-triplet residual is evaluated separately.

| Block size | `saturated` | `norm_converged` | `budget` | Observed product counts |
| ---: | ---: | ---: | ---: | --- |
| 4 | 4 | 1 | 0 | 20,000 and 20,004 |
| 8 | 4 | 1 | 0 | 20,000 and 20,008 |
| 16 | 2 | 3 | 0 | 20,000 and 20,016 |
| 32 | 0 | 2 | 3 | 20,016 |

At block sizes 4, 8 and 16, the norm test sometimes ends the run one block before the full nominal allowance plus the initial sketch. At block size 32, 10,000 leaves a remainder of 16. BK can narrow a block at the boundary. All five runs used 20,016 products, 16 fewer than a full-width count of 20,032. The [diagnostic list](checks/clustered-diagnostics.json) singles out the three cases labeled `budget` because they reach the requested iteration count with a short block. The other two are already included in the terminal-status list.

See `comps/rl_bk.hh` lines 974–1001, 1184–1215 and 1255–1323 for narrowing, saturation and the order of the stopping tests. See `drivers/rl_abrik.hh` lines 688–693 and 731–746 for the distinction between the requested checkpoint and the completed iterations. Retain measured counts on the work axis and use the nominal checkpoint for the corresponding timing comparison.
