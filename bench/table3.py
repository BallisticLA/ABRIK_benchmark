"""Run or summarize the paper's CurlCurl_3 adaptive experiment (Python 3.8+)."""
import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RL = "b6be9f949eec3a97c8976f704a04980fd88aa3a7"
RB = "c8882c51c6c11e3e2c0c82a311d1de6cc08cb195"
MATRIX = "CurlCurl_3.mtx"
MATRIX_SHA = "8e8ec93b7748e4cfb5843355b34cd3a0ca69d5f8b50b920ad6fd9a75302c858a"
# Same order as on the Spark. The cap sets the retry count, not the last check.
CASES = [(5, 1.25), (5, 2), (10, 2), (10, 1.25)]
CAP = {2: 512, 1.25: 400}
SEEDS = range(5)
THREADS = dict(OMP_NUM_THREADS="64", MKL_NUM_THREADS="64", OMP_PLACES="cores",
               OMP_PROC_BIND="spread", OMP_DYNAMIC="FALSE", MKL_DYNAMIC="FALSE",
               OMP_MAX_ACTIVE_LEVELS="1")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def command(exe, exponent, growth, destination="."):
    # The large sweep step leaves one short independent run per sketch.
    return ["numactl", "--interleave=all", str(exe), "double", str(destination), MATRIX,
            "10", f"-{exponent}", "16", "512", str(CAP[growth]), "5", "1",
            "4", "1", str(growth)]


def schedule(growth):
    checks = [16]
    for _ in range(math.ceil(math.log(CAP[growth] / 16) / math.log(growth))):
        checks.append(math.ceil(growth * checks[-1]))
    return checks


def read(path):
    lines = path.read_text().splitlines()
    return ([s.rstrip() for s in lines if s.startswith("#")],
            list(csv.DictReader((s for s in lines if not s.startswith("#")),
                                skipinitialspace=True)))


def load_case(path):
    headers, rows = read(path)

    def field(name):
        values = [h.split()[2] for h in headers if h.startswith(f"# {name}: ") and len(h.split()) >= 3]
        require(len(values) == 1, f"{path}: expected one {name} header")
        return values[0]

    tol, growth = float(field("tol")), float(field("adaptive_growth"))
    exponent = {1e-5: 5, 1e-10: 10}.get(tol)
    require((exponent, growth) in CASES, f"{path}: unexpected tolerance or growth")
    for h in [f"# RANDLAPACK_GIT_COMMIT={RL}", "# Precision: double",
              f"# Input matrix: {MATRIX}", "# Input size: 1219574 x 1219574",
              "# Format: sparse", "# target_rank: 10", "# sub_ratio: 1",
              "# block_sizes: 4,", f"# iters_start: 16  iters_step: 512  iters_max: {CAP[growth]}"]:
        require(headers.count(h) == 1, f"{path}: expected {h}")
    require(int(field("num_runs")) == 5 and any("assessed_rank = target_rank" in s for s in headers),
            f"{path}: expected five runs with explicit assessed rank")
    fields = "run mode b_sz krylov_iters matvecs triplets residual elapsed_us status".split()
    require(rows and list(rows[0]) == fields, f"{path}: missing or unexpected columns")
    data = {}
    for r in rows:
        require(None not in r and None not in r.values(), f"{path}: malformed row")
        seed, mode = int(r["run"]), r["mode"]
        p, elapsed, err = int(r["krylov_iters"]), int(r["elapsed_us"]), float(r["residual"])
        here = f"{path}, seed {seed}, {mode}"
        require((mode, seed) not in data and mode in ("adaptive", "sweep") and seed in SEEDS,
                f"{here}: duplicate or unexpected row")
        require(int(r["b_sz"]) == 4 and int(r["matvecs"]) == 4 * p
                and int(r["triplets"]) == 4 * ((p + 1) // 2), f"{here}: check width or rank loss")
        require(elapsed > 0 and math.isfinite(err) and err >= 0, f"{here}: invalid time or residual")
        if mode == "adaptive":
            require(r["status"] == "converged" and err <= tol and p in schedule(growth),
                    f"{here}: inspect status={r['status']}, iterations={p}, r={err}")
        else:
            require(p == 16 and r["status"] == "running" and err > tol,
                    f"{here}: unexpected starting sweep")
        data[mode, seed] = p, elapsed / 1e6, err
    require(len(data) == 10, f"{path}: incomplete file")
    return (exponent, growth), data


def fixed_sweep(exponent):
    stamp = {5: "150649", 10: "153253"}[exponent]
    path = ROOT / "results" / f"20260803_{stamp}_ABRIK_adaptive_hard.csv"
    _, rows = read(path)
    starts, stops = {}, []
    for seed in SEEDS:
        sweep = [r for r in rows if r["mode"] == "sweep" and int(r["run"]) == seed]
        tol = 10.0**-exponent
        require(sweep and all(int(r["krylov_iters"]) == 16 * i and int(r["triplets"]) >= 10
                              and int(r["b_sz"]) == 4 for i, r in enumerate(sweep, 1))
                and all(float(r["residual"]) > tol for r in sweep[:-1])
                and 0 <= float(sweep[-1]["residual"]) <= tol, f"{path}: invalid sweep {seed}")
        starts[seed] = float(sweep[0]["residual"])
        stops.append(int(sweep[-1]["krylov_iters"]))
    return starts, stops


def summarize(folder):
    paths = sorted(folder.glob("*_ABRIK_adaptive_hard.csv"))
    require(len(paths) == 4, f"{folder}: expected exactly four adaptive CSVs")
    manifest = folder / "manifest.json"
    if manifest.exists():
        record = json.loads(manifest.read_text())
        require(record.get("csv_sha256") == {p.name: sha(p) for p in paths},
                "Incomplete run or CSVs differ from the manifest")
    cases = {}
    for path in paths:
        key, data = load_case(path)
        require(key not in cases, f"{path}: duplicate parameter pair")
        cases[key] = data
    rows, notes = [], []
    for exponent in (5, 10):
        starts, stops = fixed_sweep(exponent)
        notes.append(f"1e-{exponent}  August sweep stops for seeds 0-4: {stops}")
        if rows:
            rows.append(r"    \hline")
        for growth in (2, 1.25):
            data = cases[exponent, growth]
            groups = defaultdict(list)
            for seed in SEEDS:
                if not math.isclose(starts[seed], data["sweep", seed][2], rel_tol=1e-5):
                    notes.append(f"WARNING: compare initial sketch for growth {growth}, seed {seed} with August")
                groups[data["adaptive", seed][0]].append(seed)
            for p, seeds in sorted(groups.items()):
                checks = schedule(growth).index(p) + 1
                products = 4 * (p + 1) + 20 * checks
                times = [data["adaptive", s][1] for s in seeds]
                residual = median(data["adaptive", s][2] for s in seeds)
                mantissa, power = f"{residual:.1e}".split("e")
                error = rf"{mantissa}\times10^{{{int(power)}}}" if residual else "0"
                fields = [f"10^{{-{exponent}}}", growth, len(seeds), p, checks, products, error]
                rows.append("    " + " & ".join(f"${v}$" for v in fields)
                            + rf" & ${min(times):.1f}$--${max(times):.1f}$ \\")
                notes.append(f"  growth {growth}, iteration {p}: seeds {seeds}")
        savings = [100 * (1 - cases[exponent, 1.25]["adaptive", s][1] /
                        cases[exponent, 2]["adaptive", s][1]) for s in SEEDS]
        notes.append("  Percent time saved with 1.25 by seed: " + ", ".join(f"{s:.2f}" for s in savings))
    return "\n".join(rows) + "\n", "\n".join(notes) + "\n"


def output(*args):
    return subprocess.check_output(args, text=True, env=dict(os.environ, LC_ALL="C")).strip()


def check_source(source):
    for repo, pin in [(source, RL), (source / "RandBLAS", RB)]:
        require(output("git", "-C", repo, "rev-parse", "HEAD") == pin, f"Expected {repo} at {pin}")
        require(not output("git", "-C", repo, "status", "--porcelain", "-uno"),
                f"Tracked changes in {repo}")


def xeon_environment(exe):
    require(hasattr(os, "sched_getaffinity"), "Launch the experiment on the Linux compute node")
    cpus = os.sched_getaffinity(0)
    topology = output("lscpu", "-p=CPU,CORE,SOCKET")
    cores = {(s, c) for cpu, c, s in csv.reader(l for l in topology.splitlines() if not l.startswith("#"))
             if int(cpu) in cpus}
    require(len(cores) >= 64 and len({s for s, c in cores}) == 2,
            "Expected access to 64 physical cores across two sockets. Check Slurm binding.")
    env = dict(os.environ, **THREADS, RANDLAPACK_GIT_COMMIT=RL)
    for name in ("KMP_AFFINITY", "GOMP_CPU_AFFINITY", "MKL_DOMAIN_NUM_THREADS", "OMP_THREAD_LIMIT"):
        env.pop(name, None)
    info = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": RL, "randblas_commit": RB, "binary_sha256": sha(exe),
        "job_id": os.getenv("SLURM_JOB_ID"), "allowed_cpus": sorted(cpus),
        "cpu": output("lscpu").splitlines(), "numa_before_launch": output("numactl", "--show").splitlines(),
        "compiler_on_path": output("g++", "--version").splitlines()[0],
        "libraries": output("ldd", exe).splitlines(), "thread_settings": THREADS,
    }
    if not any("6430" in line for line in info["cpu"]):
        print("WARNING: verify the CPU against Table 1 before quoting these times.", file=sys.stderr)
    return env, info


def run(source, exe, matrix, folder):
    source, exe, matrix = source.resolve(), exe.resolve(), matrix.absolute()
    require(not folder.exists(), f"Choose a new output directory. {folder} already exists.")
    require(exe.is_file() and os.access(exe, os.X_OK), f"Missing executable {exe}")
    check_source(source)
    require(matrix.name == MATRIX and sha(matrix) == MATRIX_SHA, "Check CurlCurl_3.mtx and its SHA-256")
    env, info = xeon_environment(exe)
    commands = [command(exe, *case, destination=folder.resolve()) for case in CASES]
    info.update(matrix_sha256=MATRIX_SHA, script_sha256=sha(Path(__file__)), commands=commands)
    folder.mkdir(parents=True)
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps(info, indent=2) + "\n")
    hashes = {}
    for (exponent, growth), cmd in zip(CASES, commands):
        print(" ".join(cmd), flush=True)
        # Run from the input directory so the CSV records only the matrix basename.
        log = folder / f"tol-{exponent}-growth-{growth}.log"
        with log.open("w") as stream:
            subprocess.run(cmd, env=env, cwd=matrix.parent, stdout=stream,
                           stderr=subprocess.STDOUT, check=True)
        new = [p for p in folder.glob("*_ABRIK_adaptive_hard.csv") if p.name not in hashes]
        require(len(new) == 1 and load_case(new[0])[0] == (exponent, growth),
                f"Unexpected output for {exponent}, {growth}. Check {log}")
        hashes[new[0].name] = sha(new[0])
    info.update(csv_sha256=hashes, finished_utc=datetime.now(timezone.utc).isoformat())
    manifest.write_text(json.dumps(info, indent=2) + "\n")
    tex, notes = summarize(folder)
    (folder / "table3.tex").write_text(tex)
    (folder / "summary.txt").write_text(notes)
    print(tex + notes, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("plan", help="show the benchmark arguments without running anything")
    check = sub.add_parser("summarize", help="check four CSVs and print LaTeX rows and paired savings")
    check.add_argument("folder", type=Path)
    launch = sub.add_parser("run", help="run on the two-socket Xeon system")
    for arg in ("source", "executable", "matrix", "folder"):
        launch.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.action == "plan":
        print("export " + " ".join(f"{k}={v}" for k, v in THREADS.items()))
        print(f"export RANDLAPACK_GIT_COMMIT={RL}")
        for case in CASES:
            print(" ".join(command("ABRIK_adaptive_hard", *case)))
    elif args.action == "summarize":
        print("".join(summarize(args.folder)), end="")
    else:
        run(args.source, args.executable, args.matrix, args.folder)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, OSError, KeyError, csv.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"Table 3: {exc}")
