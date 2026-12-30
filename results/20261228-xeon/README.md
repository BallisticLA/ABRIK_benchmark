# ABRIK on two Xeon Platinum 8452Y processors, December 28–30, 2026

All 25 measurement jobs ran serially on [one 64-core machine](MACHINE.md) with 512 GB of installed DDR5 memory. The [numerical report](REPORT.md) maps the results to the figures and tables. The [job table](derived/jobs.csv) gives the execution order, elapsed times, peak memory and exit codes. Times in the job table are UTC.

| Paper item | Measurements | Derived data |
| --- | --- | --- |
| Figures 1–2, Appendix B.2 | [Accuracy files](../paper-accuracy/) and [timestamped originals](20261228-222428-accuracy/) | [Per-triplet medians](derived/accuracy-medians.csv), [summary](derived/accuracy-statistics.csv), [three exceptions to the 2.4e−15 bound](derived/accuracy-gap-exceptions.csv) |
| Figure 3 | [Matrix 1](additional/spectrum-mat1/values.csv) and [Matrix 6](additional/spectrum-mat6/values.csv) including its actual random draw | [Checks for all four spectra](derived/spectra.csv), including the [clustered matrix](additional/spectrum-clustered/values.csv) and [CurlCurl_0](additional/spectrum-curlcurl0/values.csv) |
| Figures 4–6, §4.2 | [Speed data with measured product counts](../paper-speed/) | [Product axis](derived/speed-products.csv), [time axis](derived/speed-budgets.csv), [leading ten triplets](derived/leading-ten.csv) |
| Table 2 | [Matrix 1](../paper-speed/mat1/), [Matrix 6](../paper-speed/mat6/), [clustered](../paper-speed/clustered/) | [ABRIK and full SVD times](derived/table2.csv), [stopping conditions](derived/speed-stops.csv) |
| Table 3 | Four adaptive CSVs in this directory, listed in [manifest.json](manifest.json) | [LaTeX rows](table3.tex), [summary](summary.txt), [matched comparisons with the DGX Spark](derived/table3-pairs.csv) |
| §4.3 | Independent fixed budgets at [1e−5](additional/sweep-5/) and [1e−10](additional/sweep-10/) on CurlCurl_3 | [Ten stopping points and control runs](derived/sweep-stops.csv) |
| Figures 7–8 | [Original grid up to 4,096 nominal products](additional/) and [four longer cases](recovered/) | [Six panel inputs](derived/figure-breakdowns/), [fastest repetitions](derived/breakdowns.csv), [coverage against July](derived/breakdown-coverage.csv) |

## Reading the records

The speed files contain **1,593 scheduled rows, including three failed RSVD calls**. The clustered run reached its final checkpoint. The strict checker rejected the file before completing its manifest. The [audit](review/clustered.json) records the closing time and digest. A [separate replay](CLUSTERED.md) reproduced the three failures and identified the failed Cholesky QR step. Exclude the final clustered RSVD point from comparisons that require five successful runs. All ABRIK and GESDD entries needed for Table 2 are present.

The [breakdown grid](GRIDS.md) covers 54 of the 56 historical configurations. The two omitted configurations have block size 32 and iteration limits of 512 and 1,024. The largest measured case used 300.28 GiB. The [timing diagnostic](review/dense-timing/) and [RSVD replay](review/diagnostic/) are separate from the measurements used for figures and tables.

[run_all.m](../../run_all.m) finds the December accuracy and speed CSVs automatically. Its breakdown and adaptive sections still read July and August files. For the new panels, pass each [joined CSV](derived/figure-breakdowns/) to [abrik_runtime_breakdown](../../plotting/abrik_runtime_breakdown.m) with the block size in its filename. The spectrum exports are one-based `i,sigma` pairs. The Table 3 summarizer also refers to August by design. Use [the independent Xeon sweeps](derived/sweep-stops.csv) to compare stopping points on this machine.

## Verify the archive

Run these commands from the repository root with Python 3.9 or later. They require only the standard library and the files in this repository.

```bash
python3 -B bench/xeon2026/verify.py
python3 -B bench/table3.py summarize results/20261228-xeon
python3 -B bench/check_accuracy.py results/paper-accuracy
```

The [verifier](../../bench/xeon2026/verify.py) checks [SHA256SUMS](SHA256SUMS), the machine and build records, input identities in the manifests, job ordering, grids, failure records and benchmark logs. It runs the original strict checker, requires the documented rejection, and regenerates all 24 derived CSVs in a temporary directory for a byte comparison. The two shorter commands reproduce individual benchmark summaries. The checksums alone can also be checked with `shasum -a 256 -c results/20261228-xeon/SHA256SUMS`.

## Inputs and reproduction

The [input list](setup/input-sizes.txt) gives the dimensions and stored entry counts. The [digests](setup/inputs.sha256) cover the seven experimental inputs and the sparse source of the dense CurlCurl_0 matrix. The three original 10,000 × 10,000 binaries were supplied for this run. Their [checksums](../dense-inputs.sha256) identify the uncompressed copies used here. No independent checksums from the original compute cluster were available. The dense test matrices were not regenerated.

The four Matrix Market files come from the SuiteSparse Matrix Collection, group Bodendiek, matrices CurlCurl_0, CurlCurl_2, CurlCurl_3 and CurlCurl_4. The [transfer digests](setup/archives.sha256) identify the original compressed files. To reconstruct the dense CurlCurl_0 file from [its symmetric source](https://sparse.tamu.edu/MM/Bodendiek/CurlCurl_0.tar.gz), expand both triangles and store the dimensions as two little-endian signed 64-bit integers followed by row-major little-endian doubles. The original preparation script specifies SciPy 1.14.1 and NumPy 2.1.3. The following equivalent conversion writes one block of rows at a time.

```python
import struct
from scipy.io import mmread

a = mmread("CurlCurl_0.mtx").tocsr()
assert a.shape == (11083, 11083) and (a != a.T).nnz == 0
with open("ABRIK_test_cc0_dense.bin", "xb") as out:
    out.write(struct.pack("<qq", *a.shape))
    for i in range(0, a.shape[0], 256):
        a[i:i+256].toarray().astype("<f8", copy=False).tofile(out)
```

With the original input files, run `python3 -B bench/xeon2026/check_inputs.py /path/to/data`. It accepts the three order-10,000 binaries or their single-member ZIPs and checks every entry of the densified CurlCurl_0 against the sparse source. See the [input verification record](checks/originals.txt).

To repeat the measurements, start with the [pinned build](MACHINE.md), [benchmark commands](../../TODO-Max.md) and [additional grids](GRIDS.md). Use separate, fresh output directories. The [scripts from the run](../../bench/xeon2026/record/) document the original Linux workspace, prerequisite checks and execution order. They assume the original directory layout and phase completion files. The [per-job records](logs/) give the exact argument vectors, environment, UTC times, standard output, standard error and GNU time reports. Empty error streams are preserved.

## Archive conventions

The [provenance index](provenance.csv) maps repository paths to the original relative filenames, SHA-256 digests and any edits made for publication. All raw and diagnostic CSVs are byte-identical to the run. The three short accuracy filenames are copies of the timestamped CSVs. In derived files only source paths changed. They resolve relative to this directory.

In commands and logs, `$CAMPAIGN` denotes the working directory on the compute node and `xeon-node` stands for its hostname. The prefix `$CAMPAIGN/record/results/table3/` corresponds to this directory. The `paper-speed/` and `paper-accuracy/` directories are one level up. Hash fields referring to edited metadata were updated to match the published files. The original hashes are retained in the provenance index. A vendor header was reduced to its version and build date, and some setup logs have terminal formatting removed. The archive records hashes for the input matrices, executables and installed libraries. Those large files stay outside Git.
