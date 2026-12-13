"""Recompute the measurements cited in Figures 1-2, Section 2.3 and Appendix B.2."""
import argparse
import csv
import math
from statistics import median
from pathlib import Path

from table3 import RL, read, require


def analyze(path, order):
    headers, rows = read(path)
    for h in ["# Precision: double", f"# Input size: {order} x {order}",
              "# b_sz: 16", "# num_matmuls: 32"]:
        require(h in headers, f"{path}: expected {h}")
    fields = ("run i res_err_abrik res_err_gesdd sval_diff svec_diff res_sw_abrik "
              "res_sw_gesdd res_1s_abrik res_1s_gesdd s_abrik s_gesdd sval_pyth "
              "rq_diff sval_rq rq_gap").split()
    require(rows and list(rows[0]) == fields, f"{path}: expected 16 columns including sval_rq")
    stamp = [h.split("=", 1)[1] for h in headers if h.startswith("# RANDLAPACK_GIT_COMMIT=")]
    if stamp != [RL]:
        print(f"WARNING: {path} reports {stamp}. Verify the build against {RL}.")
    input_name = next((h.split(": ", 1)[1] for h in headers if h.startswith("# Input matrix: ")), "")
    print(f"Check {path.name} against input {Path(input_name).name}")
    by_id = {}
    for row in rows:
        key = int(row["run"]), int(row["i"])
        require(key not in by_id and None not in row, f"{path}: duplicate or malformed row {key}")
        values = {k: float(row[k]) for k in fields[2:]}
        require(all(math.isfinite(x) and (x >= 0 or k == "rq_diff") for k, x in values.items()),
                f"{path}: invalid metric at {key}")
        require(values["s_gesdd"] > 0 and values["s_abrik"] > 0, f"{path}: nonpositive value at {key}")
        d = values["rq_diff"]
        require(math.isclose(values["sval_rq"], math.sqrt(abs(d * (2 - d))), rel_tol=1e-8,
                             abs_tol=1e-15) or abs(d - 2) < 1e-7,
                f"{path}: inconsistent sval_rq at {key}")
        by_id[key] = values
    require(set(by_id) == {(run, i) for run in range(5) for i in range(1, 257)},
            f"{path}: expected runs 0-4 and triplets 1-256")
    print(f"\n{path}  max rq_gap = {max(r['rq_gap'] for r in by_id.values()):.9g}")
    signed = [r["rq_diff"] for r in by_id.values()]
    print(f"rq_diff range {min(signed):.9g} to {max(signed):.9g}, "
          f"{sum(d < 0 or d > 2 for d in signed)} outside [0, 2]")
    return [{k: median(by_id[run, i][k] for run in range(5)) for k in fields[2:]}
            for i in range(1, 257)]


def check(folder):
    require((folder / "mat1.csv").read_bytes() != (folder / "mat6.csv").read_bytes(),
            "The two dense cases contain identical files")
    for name in ("mat1.csv", "mat6.csv"):
        data = analyze(folder / name, 10000)
        for metric in ("sval_rq", "svec_diff"):
            small = [(i, r[metric], r["res_err_abrik"]) for i, r in enumerate(data, 1)
                     if r["res_err_abrik"] < 1e-3]
            outside = [i for i, e, r in small if not r / 10 <= e <= 10 * r]
            print(f"{metric}: {len(small)} median residuals below 1e-3, "
                  f"indices outside a factor of ten: {outside}")
    data = analyze(folder / "curlcurl0.csv", 11083)
    print("CurlCurl_0: i, median one-sided residual, two-sided residual, "
          "vector error, relative gap to next reference value")
    for i in [1, 2, 3, 4, 5, 120]:
        row = data[i - 1]
        gap = (row["s_gesdd"] - data[i]["s_gesdd"]) / row["s_gesdd"]
        print(i, *(f"{row[k]:.8g}" for k in ("res_1s_abrik", "res_err_abrik", "svec_diff")),
              f"{gap:.8g}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    try:
        check(parser.parse_args().folder)
    except (ValueError, OSError, KeyError, TypeError, csv.Error) as exc:
        parser.exit(1, f"Accuracy check: {exc}\n")
