"""Build, run and plot the paper's fixed-budget comparisons. See TODO-Max.md."""
import argparse
import csv
import json
import math
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from table3 import RL, check_source, require, sha, xeon_environment

PATCH = Path(__file__).resolve().with_name("actual_matvecs.patch")
TARGET = "ABRIK_speed_comparisons"
MARKER = "# Matvec accounting: solver-v1"
COLUMNS = "run method b_sz total_matvecs actual_matvecs err elapsed_us k_res status".split()
BLOCKS = [4, 8, 16, 32]
# File, order, last nominal checkpoint. For the clustered example see Table 2.
CASES = {
    "mat1": ("ABRIK_test_mat1.bin", 10000, 4096),
    "mat6": ("ABRIK_test_mat6.bin", 10000, 4096),
    "curlcurl2": ("CurlCurl_2.mtx", 806529, 4096),
    "curlcurl4": ("CurlCurl_4.mtx", 2380515, 4096),
    "clustered": ("ABRIK_test_wishart_10k.bin", 10000, 20000),
}


def build(source, bin_dir):
    """Build a separate executable using the benchmark's existing CMake configuration."""
    source, bin_dir = source.resolve(), bin_dir.resolve()
    check_source(source)
    config = (bin_dir / "CMakeCache.txt").read_text().splitlines()
    homes = [Path(line.split("=", 1)[1]).resolve() for line in config
             if line.startswith("CMAKE_HOME_DIRECTORY:INTERNAL=")]
    require(homes == [source / "benchmark"],
            f"Use the benchmark build configured from {source}/benchmark")
    apply = ["git", "-C", str(source), "apply"]
    subprocess.run([*apply, str(PATCH)], check=True)
    try:
        subprocess.run(["cmake", "--build", str(bin_dir), "--target", TARGET], check=True)
        binary = bin_dir / "ABRIK_speed_counted"
        # Move the patched target out of the regular build. CMake will recreate
        # the original next time, after the source file has been restored.
        target = bin_dir / TARGET
        require(MARKER.encode() in target.read_bytes(), "Missing solver-v1 marker in executable")
        target.replace(binary)
        print(binary)
    finally:
        subprocess.run([*apply, "--reverse", str(PATCH)], check=True)


def read(path):
    """Reject historical files, including those with incomplete 'actual' counts."""
    lines = path.read_text().splitlines()
    require(MARKER in lines, f"{path}: missing solver-v1 marker. Rebuild and rerun.")
    reader = csv.DictReader((s for s in lines if not s.startswith("#")), skipinitialspace=True)
    require(reader.fieldnames == COLUMNS, f"{path}: unexpected columns")
    rows = {}
    for r in reader:
        require(None not in r and None not in r.values(), f"{path}: malformed row")
        run, block, budget, actual, rank, us = (int(r[key]) for key in
            ("run", "b_sz", "total_matvecs", "actual_matvecs", "k_res", "elapsed_us"))
        method, err = r["method"], float(r["err"])
        key = (method, block, budget, run)
        require(key not in rows, f"{path}: duplicate {key}")
        require(run >= 0 and us >= 0 and rank >= 0 and err >= 0, f"{path}: invalid {key}")
        if method == "GESDD":
            require(key == ("GESDD", 0, 0, 0) and actual == 0, f"{path}: invalid reference")
        else:
            require(budget > 0 and actual > 0, f"{path}: missing count for {key}")
            if method == "ABRIK":
                require(block > 0 and block <= actual <= budget + block and
                        r["status"] in {"budget", "norm_converged", "rank_deficient", "saturated"},
                        f"{path}: invalid BK count or status for {key}")
            elif method == "Spectra":
                require(block == 0 and actual > rank and (actual - rank) % 2 == 0,
                        f"{path}: invalid Gram and recovery count for {key}")
            else:
                require(method == "RSVD" and block > 0, f"{path}: unknown method or block")
        rows[key] = (actual, err, us, rank, r["status"])
    require({k[0] for k in rows} >= {"ABRIK", "Spectra", "RSVD"}, f"{path}: incomplete comparison")
    return rows


def check_case(path, case):
    name, n, cap = CASES[case]
    dense = name.endswith(".bin")
    header = path.read_text().splitlines()
    for field in (f"RANDLAPACK_GIT_COMMIT={RL}", "Precision: double", f"Input matrix: {name}",
                  f"Input size: {n} x {n}", "Target rank: 10", f"Budget (total matvecs): {cap}",
                  "ABRIK QR: Householder", "Format: " + ("dense" if dense else "sparse")):
        require("# " + field in header, f"{path}: expected {field}")
    rows = read(path)
    for run in range(5):
        for method, b in [("Spectra", 0), ("RSVD", 32)] + [("ABRIK", b) for b in BLOCKS]:
            budget = b if method == "ABRIK" else BLOCKS[0]
            while True:
                key = (method, b, budget, run)
                require(key in rows, f"{path}: missing {key}")
                actual, err, us, rank, status = rows.pop(key)
                if method == "ABRIK" and status != "budget":
                    print(f"BK stopped at {key} ({status}, {actual} products, {rank} assessed)")
                    break
                require(status == ("budget" if method == "ABRIK" else "done")
                        and 0 < err < math.inf and rank > 0, f"{path}: inspect {key} ({status})")
                if budget == cap:
                    break
                budget = min(2 * budget, cap)
    if dense:
        ref = rows.pop(("GESDD", 0, 0, 0), None)
        require(ref and ref[-1] == "done", f"{path}: missing or failed GESDD")
    require(not rows, f"{path}: unexpected rows {list(rows)[:2]}")


def run(exe, data, root, cases):
    exe, data, root = exe.resolve(), data.resolve(), root.resolve()
    require(MARKER.encode() in exe.read_bytes(), "Use the patched executable from the build step")
    env, base = xeon_environment(exe)
    for case in cases:
        name, _, budget = CASES[case]
        folder = root / case
        require(not folder.exists(), f"Choose a fresh directory for {folder}")
        digest = sha(data / name)
        folder.mkdir(parents=True)
        cmd = ["numactl", "--interleave=all", str(exe), "double", str(folder), name,
               "10", "1" if name.endswith(".bin") else "0", str(budget), "5", str(len(BLOCKS)),
               *map(str, BLOCKS), "1", "0"]
        info = dict(base, case=case, started_utc=datetime.now(timezone.utc).isoformat(),
                    matrix_sha256=digest, command=cmd, patch_sha256=sha(PATCH),
                    script_sha256=sha(Path(__file__)))
        manifest = folder / "manifest.json"
        manifest.write_text(json.dumps(info, indent=2) + "\n")
        print(f"Running {case} in {folder}", flush=True)
        with (folder / "run.log").open("w") as log:
            subprocess.run(cmd, cwd=data, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        path, = folder.glob(f"*_{TARGET}.csv")
        check_case(path, case)
        info.update(csv_sha256=sha(path), finished_utc=datetime.now(timezone.utc).isoformat())
        manifest.write_text(json.dumps(info, indent=2) + "\n")


def curves(rows):
    # Keep separate observations at different measured costs. The time panel
    # retains the original minimum time and median residual per checkpoint.
    work, time = defaultdict(list), defaultdict(list)
    for (method, b, budget, run), (count, err, us, rank, status) in rows.items():
        if method == "GESDD" or status == "failed" or rank < 1 or not 0 < err < math.inf:
            continue
        work[method, b, budget, count].append(err)
        time[method, b, budget].append((us, err))
    top, bottom = defaultdict(list), defaultdict(list)
    for (method, b, budget, count), errors in sorted(work.items()):
        top[method, b].append((count, -math.log10(median(errors))))
    for (method, b, budget), values in sorted(time.items()):
        us = min(x for x, _ in values)
        if us:
            bottom[method, b].append((us / 1e6, -math.log10(median(y for _, y in values))))
    return top, bottom


def plot(path, dest):
    rows = read(path)
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    fig, axes = plt.subplots(2, 1, sharey=True, figsize=(9, 6.5), layout="constrained")
    for ax, series, label in zip(axes, curves(rows), ("Matrix-vector products", "Time (s)")):
        for (method, b), points in series.items():
            name = f"ABRIK b={b}" if method == "ABRIK" else method
            ax.plot(*zip(*points), marker={"Spectra": "*", "RSVD": "v"}.get(method, "o"),
                    label=name, linewidth=1.2, markersize=5)
        ax.set(xscale="log", xlabel=label, ylabel="Digits of accuracy")
        ax.grid(alpha=0.22)
    axes[0].legend(ncol=3, fontsize=9)
    fig.savefig(dest, dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build_cmd = sub.add_parser("build")
    build_cmd.add_argument("source", type=Path)
    build_cmd.add_argument("bin_dir", type=Path)
    launch = sub.add_parser("run")
    launch.add_argument("exe", type=Path)
    launch.add_argument("data", type=Path)
    launch.add_argument("root", type=Path)
    launch.add_argument("cases", nargs="+", choices=CASES)
    draw = sub.add_parser("plot")
    draw.add_argument("csv", type=Path)
    draw.add_argument("figure", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        build(args.source, args.bin_dir)
    elif args.action == "run":
        run(args.exe, args.data, args.root, args.cases)
    else:
        plot(args.csv, args.figure)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
