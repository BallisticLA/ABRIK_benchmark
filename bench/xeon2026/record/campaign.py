#!/usr/bin/env python3
"""Run the ABRIK handoff in sequence. Fresh output directories only."""
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

ROOT = Path.home() / "campaign"
RECORD = ROOT / "record"
SETUP = RECORD / "setup"
LOG = RECORD / "logs"
OUT = RECORD / "results"
REPO = ROOT / "ABRIK_benchmark"
RL = ROOT / "RandLAPACK-abrik-paper"
BIN = ROOT / "RandNLA-abrik-paper/build/benchmark-build"
DATA = ROOT / "data"
sys.path.insert(0, str(REPO / "bench"))
import table3 as tab
import matvecs as mv
import check_accuracy as acc


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def log(*args):
    print(now(), *args, flush=True)


def one(folder, pattern):
    (path,) = folder.glob(pattern)
    return path


def manifest(path, payload):
    temp = path.with_suffix(".pending")
    temp.write_text(json.dumps(payload, indent=2) + "\n")
    temp.replace(path)


def execute(label, command, cwd=REPO):
    """Keep separate stdout, stderr and GNU time -v for every case."""
    command = list(map(str, command))
    timing = LOG / (label + ".time")
    job = LOG / (label + ".json")
    tab.require(not any(LOG.glob(label + ".*")), f"Existing logs for {label}")
    details = dict(started_utc=now(), command=command, cwd=str(cwd),
                   thread_settings=tab.THREADS, source_commit=tab.RL,
                   numa_policy="numactl --interleave=all")
    manifest(job, details)
    log("Starting", label)
    start = time.monotonic()
    with (LOG / (label + ".out")).open("x") as out, (LOG / (label + ".err")).open("x") as err:
        p = subprocess.run(["/usr/bin/time", "-v", "-o", timing, *command],
                           cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
    details.update(finished_utc=now(), seconds=time.monotonic()-start,
                   returncode=p.returncode, time_sha256=tab.sha(timing))
    manifest(job, details)
    log("Completed", label, "exit", p.returncode, "seconds", round(details["seconds"], 1))
    p.check_returncode()
    return details


def preflight():
    tab.require(os.environ["RANDLAPACK_GIT_COMMIT"] == tab.RL, "RandLAPACK ID")
    tab.check_source(RL)
    tab.require(tab.output("git", "-C", REPO, "rev-parse", "HEAD") ==
                "0f15c18851e9e0142316352216b459beb864ee22", "benchmark revision")
    tab.require(not tab.output("git", "-C", REPO, "status", "--porcelain", "-uno"), "benchmark changes")
    for key, value in tab.THREADS.items():
        tab.require(os.getenv(key) == value, key)
    for file, folder in (("inputs", DATA), ("binaries", BIN), ("benchmark", REPO),
                         ("randlapack", RL)):
        subprocess.run(["sha256sum", "-c", SETUP / (file+".sha256")], cwd=folder, check=True)
    subprocess.run(["numactl", "--interleave=all", ROOT / "affinity"], check=True)
    tab.require(not any(OUT.iterdir()), "A fresh record/results is required")
    tab.require(shutil.disk_usage(ROOT).free > 4*2**30, "disk space")
    log("Preflight passed")


def adaptive():
    dest = OUT / "table3"
    execute("table3", ["python3", "-B", "bench/table3.py", "run", RL,
                       BIN / "ABRIK_adaptive_hard", DATA / tab.MATRIX, dest])
    tex, notes = tab.summarize(dest)
    tab.require(tex == (dest / "table3.tex").read_text(), "table3.tex")
    tab.require(notes == (dest / "summary.txt").read_text(), "summary.txt")
    print(tex, notes, flush=True)


def accuracy():
    exe = BIN / "ABRIK_accuracy_analysis"
    _, base = tab.xeon_environment(exe)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    raw = OUT / (stamp + "-accuracy")
    raw.mkdir()
    dest = OUT / "paper-accuracy"
    dest.mkdir()
    base.update(cases={}, raw_directory=raw.name)
    path = raw / "manifest.json"
    manifest(path, base)
    for case, suffix, n in (("mat1", "mat1", 10000), ("mat6", "mat6", 10000),
                            ("curlcurl0", "cc0_dense", 11083)):
        matrix = DATA / ("ABRIK_test_" + suffix + ".bin")
        files = set(raw.glob("*.csv"))
        info = execute("accuracy-" + case, ["numactl", "--interleave=all", exe, "double",
                                            raw, matrix.name, n, n, 16, 32, 5], cwd=DATA)
        (fresh,) = set(raw.glob("*.csv")) - files
        target = dest / (case + ".csv")
        shutil.copy2(fresh, target)
        info.update(matrix=matrix.name, matrix_sha256=tab.sha(matrix),
                    raw_csv=fresh.name, csv=target.name, csv_sha256=tab.sha(fresh))
        base["cases"][case] = info
        manifest(path, base)
        tab.require(tab.sha(target) == info["csv_sha256"], case + " copy")
        headers, rows = tab.read(target)
        tab.require(len(rows) == 1280 and "# Input matrix: " + matrix.name in headers, case)
        tab.require("# RANDLAPACK_GIT_COMMIT=" + tab.RL in headers, case + " pin")
        tab.require(sum(", triplets: 256, status: 0" in h for h in headers)==5, case + " runs")
        acc.analyze(target, n)
    base.update(finished_utc=now())
    manifest(path, base)
    with (LOG / "accuracy-check.txt").open("x") as stream:
        subprocess.run(["python3", "-B", "bench/check_accuracy.py", dest], cwd=REPO,
                       check=True, stdout=stream, stderr=subprocess.STDOUT)
    log("Accuracy verified")


def speed(case):
    dest = OUT / "paper-speed"
    execute("speed-" + case, ["python3", "-B", "bench/matvecs.py", "run",
                              BIN / "ABRIK_speed_counted", DATA, dest, case])
    csv = one(dest / case, "*_ABRIK_speed_comparisons.csv")
    mv.check_case(csv, case)
    meta = json.loads((dest / case / "manifest.json").read_text())
    tab.require(meta["csv_sha256"] == tab.sha(csv), case + " digest")
    log(case, len(mv.read(csv)), "speed rows verified")


def main():
    with (ROOT / "exclusive.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        preflight()
        failures = []
        for name in ("adaptive", "accuracy", "mat1", "mat6", "curlcurl2", "curlcurl4", "clustered"):
            try:
                if name == "adaptive":
                    adaptive()
                elif name == "accuracy":
                    accuracy()
                else:
                    speed(name)
            except Exception:
                log("FAILED", name)
                traceback.print_exc()
                failures.append(name)
        log("Finished campaign. Failed stages:", failures)
        return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
