"""Offline verification of the December 2026 Xeon measurements.

Run python3 -B bench/xeon2026/verify.py from a checkout of this archive.
Only the Python 3.9+ standard library is required. No benchmark is launched.
"""

from collections import Counter, defaultdict
from contextlib import redirect_stdout
import csv
from datetime import datetime
import io
import json
import math
from pathlib import Path
import re
import shutil
from statistics import median
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

# Import the existing benchmark readers and the exact case definitions
# recorded for the run. The launchers are never executed.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent / "record"))

import table3 as tab
import matvecs as mv
import check_accuracy as ac
import extensions
import cluster_review

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DECEMBER_PATCH = HERE / "record/actual_matvecs.patch"
OUT = REPO / "results"
RUN = OUT / "20261228-xeon"
LOG = RUN / "logs"
SETUP = RUN / "setup"
CHECK = RUN / "checks"
SCRIPTS = HERE / "record"

# All regenerated outputs are placed in a temporary directory by main().
DERIVED: Path

require = tab.require
sha = tab.sha
BENCH = "0f15c18851e9e0142316352216b459beb864ee22"
TARGET = 1.0e-10
CASES = list(mv.CASES)
THREADS = dict(
    OMP_NUM_THREADS="64",
    MKL_NUM_THREADS="64",
    OMP_PLACES="cores",
    OMP_PROC_BIND="spread",
    OMP_DYNAMIC="FALSE",
    MKL_DYNAMIC="FALSE",
    OMP_MAX_ACTIVE_LEVELS="1",
)
SPEED_METHODS = [("ABRIK", b) for b in (4, 8, 16, 32)] + [("Spectra", 0), ("RSVD", 32)]


def load(p):
    return json.loads(p.read_text())


def hashes(p):
    items = [s.split(maxsplit=1) for s in p.read_text().splitlines() if s]
    result = {name: h for h, name in items}
    require(
        len(result) == len(items) and all(re.fullmatch("[0-9a-f]{64}", h) for h in result.values()),
        f"Invalid or duplicate entry in {p}",
    )
    return result


def one(base, pattern):
    files = sorted(base.glob(pattern))
    require(len(files) == 1, f"Expected one {pattern} under {base}, saw {len(files)}")
    return files[0]


def save(name, rows, fields=None):
    if fields is None:
        fields = list(rows[0])
    with (DERIVED / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def inventory():
    published = hashes(RUN / "SHA256SUMS")
    for name, digest in published.items():
        path = REPO / name
        require(
            path.resolve().is_relative_to(REPO) and sha(path) == digest,
            f"Published file differs from SHA256SUMS: {name}",
        )
    with (RUN / "provenance.csv").open(newline="") as stream:
        sources = list(csv.DictReader(stream))
    require(
        len(sources)
        == len({r["repository_path"] for r in sources})
        == len({r["source_path"] for r in sources}),
        "duplicate provenance record",
    )
    raw = []
    for item in sources:
        original = item["source_path"]
        name = item["repository_path"]
        require(
            name in published and re.fullmatch("[0-9a-f]{64}", item["source_sha256"]),
            f"Unlisted file or malformed original digest: {name}",
        )
        verbatim = published[name] == item["source_sha256"]
        require(verbatim == (item["edits"] == "none"), f"Provenance mismatch for {name}")
        if original.startswith(("remote/results/", "remote/review/")) and original.endswith(".csv"):
            require(verbatim, f"Changed measurement: {name}")
            raw.append(name)
    require(len(raw) == 34, "measurement and diagnostic CSV count")
    require(
        set(published)
        == {item["repository_path"] for item in sources} | {"results/20261228-xeon/provenance.csv"},
        "incomplete provenance or file manifest",
    )
    print(f"Checked {len(published)} published files and {len(raw)} original CSV digests.")


def setup():
    expected = hashes(SETUP / "inputs.sha256")
    require(len(expected) == 8 and expected["CurlCurl_3.mtx"] == tab.MATRIX_SHA, "matrix identity")
    require(
        (SETUP / "input-check.txt").read_text().splitlines() == [k + ": OK" for k in expected],
        "record of input verification",
    )
    require(
        hashes(OUT / "dense-inputs.sha256")
        == {k: v for k, v in expected.items() if k.endswith(".bin") and "cc0" not in k},
        "original dense files",
    )
    # Compare the tools that define the numerical results. Test files and the
    # historical handoff listed in the build record can evolve independently.
    tools = hashes(SETUP / "benchmark.sha256")
    for name in (
        "bench/check_accuracy.py",
        "bench/matvecs.py",
        "bench/table3.py",
    ):
        require(sha(REPO / name) == tools[name], f"Benchmark tool differs from the run: {name}")
    require(sha(DECEMBER_PATCH) == tools["bench/actual_matvecs.patch"], "December speed patch")
    commits = (SETUP / "commits.txt").read_text().splitlines()
    require(commits[1::3] == [BENCH, tab.RL, tab.RB], "revisions")
    for f in ("affinity.txt", "additional-affinity.txt", "recovery-affinity.txt"):
        affinity = (SETUP / f).read_text()
        pairs = re.findall(r"package (\d+) core (\d+)", affinity)
        require(
            len(pairs) == len(set(pairs)) == 64 and Counter(p for p, c in pairs) == {"0": 32, "1": 32},
            f"{f} physical cores",
        )
        require(
            "2025.3" in affinity and "MKL max threads 64, OMP max threads 64, OMP places 64" in affinity,
            f"{f} MKL version or thread configuration",
        )
    programs = {
        "ABRIK_speed_counted",
        "ABRIK_adaptive_hard",
        "ABRIK_accuracy_analysis",
        "ABRIK_runtime_breakdown",
        "export_spectrum",
    }
    require(set(BINARIES) == programs, "five executable digests")
    for program in programs:
        links = (SETUP / "build" / (program + ".ldd")).read_text()
        require(
            all(k in links for k in ["libgomp", "libmkl_gnu_thread", "libmkl_core", "ilp64"])
            and "not found" not in links,
            program + " linkage",
        )
    for name in ("speed_comparisons", "adaptive_hard", "accuracy_analysis", "runtime_breakdown"):
        flags = (SETUP / "build" / ("ABRIK_" + name + ".flags.make")).read_text()
        require(
            all(
                x in flags
                for x in ("-O3 -DNDEBUG -std=gnu++20 -g -fopenmp", "RandLAPACK-install", "gcc-13.4.0")
            ),
            name + " flags",
        )
    installed = hashes(SETUP / "build/installed-headers.sha256")
    matching = hashes(SETUP / "build/matching-headers.sha256")
    require(
        len(installed) == 90
        and "RandLAPACK/drivers/rl_abrik.hh" in matching
        and all(installed["include/" + k] == h for k, h in matching.items()),
        "installed header digests",
    )
    hardware = (SETUP / "hardware-probe.txt").read_text()
    # The two four-channel groups on each package are DIMM bank
    # locators. Linux exposed two NUMA nodes in total.
    banks = re.findall(r"Bank Locator: P(\d+)_Node(\d+)_Channel(\d+)_Dimm0", hardware)
    require(
        set(banks) == {(p, n, c) for p in "01" for n in "01" for c in "0123"}
        and hardware.count("Size: 32 GB") == 16
        and "available: 2 nodes" in hardware,
        "memory placement",
    )
    for when in ("midrun", "finish"):
        health = (CHECK / f"host-health-{when}.txt").read_text().splitlines()
        require(all(f"{k} 0" in health for k in ("pswpin", "pswpout", "oom_kill")), "host memory counters")
    require("8452Y" in hardware and hardware.count("Configured Memory Speed: 4800 MT/s") == 16, "node")
    triad = [float(x) for x in re.findall(r"triad \d+: ([\d.]+) GB/s", hardware)]
    require(len(triad) == 10 and median(triad[3:]) == 279.69, "triad")
    for f in ("test-matvecs.txt", "test-paper.txt"):
        tests = (SETUP / f).read_text()
        require(tests.rstrip().endswith("OK") and "skipped=" not in tests, f)
    print("Checked machine, thread placement, tool revisions and build records.")


BINARIES = {**hashes(SETUP / "binaries.sha256"), **hashes(SETUP / "additional-binaries.sha256")}


def check_manifest(m, binary, *, reviewed_finish=None):
    require(m["source_commit"] == tab.RL and m["randblas_commit"] == tab.RB, binary + " versions")
    if binary != "rsvd-diagnostic":
        require(m["binary_sha256"] == BINARIES[binary], binary + " digest")
    require(
        m["thread_settings"] == THREADS and sorted(m["allowed_cpus"]) == list(range(128)), binary + " CPUs"
    )
    require("13.4.0" in m["compiler_on_path"] and "8452Y" in " ".join(m["cpu"]), binary + " environment")
    require("libmkl_gnu_thread" in " ".join(m["libraries"]), binary + " threading")
    finish = reviewed_finish or m["finished_utc"]
    require(datetime.fromisoformat(m["started_utc"]) < datetime.fromisoformat(finish), binary + " times")


def job(name, reviewed_rejection=False):
    j = load(LOG / (name + ".json"))
    if reviewed_rejection:
        require(name == "speed-clustered", "only the clustered checker can have a reviewed rejection")
    expected_rc = 1 if reviewed_rejection else 0
    require(
        j["source_commit"] == tab.RL and j["numa_policy"] == "numactl --interleave=all",
        name + " source or placement",
    )
    require(
        j["returncode"] == expected_rc and j["seconds"] > 0 and j["thread_settings"] == THREADS,
        name + " exit",
    )
    stats = LOG / (name + ".time")
    require(j["time_sha256"] == sha(stats), name + " time digest")
    s = stats.read_text()
    require("Exit status: " + str(expected_rc) in s and "Elapsed (wall clock)" in s, name + " GNU time")
    rss = int(re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", s)[1])
    require(rss > 0, name + " RSS")
    totals = dict(line.strip().split(": ", 1) for line in s.splitlines() if ": " in line)
    extra = {
        k: int(totals[label])
        for k, label in [
            ("swaps", "Swaps"),
            ("major_faults", "Major (requiring I/O) page faults"),
            ("voluntary_switches", "Voluntary context switches"),
            ("involuntary_switches", "Involuntary context switches"),
        ]
    }
    extra["user_seconds"] = float(totals["User time (seconds)"])
    extra["system_seconds"] = float(totals["System time (seconds)"])
    extra["mean_cpu_cores"] = round((extra["user_seconds"] + extra["system_seconds"]) / j["seconds"], 3)
    utc_secs = (
        datetime.fromisoformat(j["finished_utc"]) - datetime.fromisoformat(j["started_utc"])
    ).total_seconds()
    require(abs(utc_secs - j["seconds"]) < 1, name + " monotonic and UTC clocks disagree")
    extras = [
        x
        for x in (LOG / (name + ".err")).read_text().splitlines()
        if x.strip() and x != "WARNING: verify the CPU against Table 1 before quoting these times."
    ]
    require(bool(extras) == reviewed_rejection and len(extras) <= 1, name + " unexpected stderr")
    return dict(
        stage=name,
        returncode=j["returncode"],
        started_utc=j["started_utc"],
        finished_utc=j["finished_utc"],
        seconds=round(j["seconds"], 3),
        max_rss_kib=rss,
        max_rss_gib=round(rss / 2**20, 4),
        **extra,
    )


def adaptive():
    j = job("table3")
    path = RUN
    m = load(path / "manifest.json")
    check_manifest(m, "ABRIK_adaptive_hard")
    require(
        m["matrix_sha256"] == tab.MATRIX_SHA and m["script_sha256"] == sha(REPO / "bench/table3.py"),
        "adaptive input or runner digest",
    )
    exe = load(LOG / "table3.json")["command"][-3]
    require(
        Path(exe).name == "ABRIK_adaptive_hard"
        and m["commands"]
        == [tab.command(exe, *case, destination="$CAMPAIGN/record/results/table3") for case in tab.CASES],
        "Table 3 command list",
    )
    tex, notes = tab.summarize(path)
    require(
        tex == (path / "table3.tex").read_text() and notes == (path / "summary.txt").read_text(),
        "independently generated Table 3 differs",
    )
    print("Table 3 rows and summary match.")
    spark_path = REPO / "results/20261212-spark"
    series = {}
    for machine, folder in [("Xeon", path), ("Spark", spark_path)]:
        data = dict(tab.load_case(f) for f in folder.glob("*_ABRIK_adaptive_hard.csv"))
        require(set(data) == set(tab.CASES), "incomplete matched pairs")
        for seed in range(5):
            initial = [v["sweep", seed][2] for v in data.values()]
            require(all(math.isclose(r, initial[0], rel_tol=1.0e-6) for r in initial), "starting sketches")
        series[machine] = data
    comparisons = []
    for e in [5, 10]:
        for seed in range(5):
            row = dict(tolerance=10**-e, seed=seed)
            for machine in ("Xeon", "Spark"):
                d = series[machine]
                for g in [2, 1.25]:
                    p, sec, residual = d[e, g]["adaptive", seed]
                    checks = 1 + tab.schedule(g).index(p)
                    cols = dict(
                        iters=p,
                        checks=checks,
                        total_products=4 * (p + 1) + 20 * checks,
                        residual=residual,
                        seconds=sec,
                        initial_residual=d[e, g]["sweep", seed][2],
                    )
                    row.update({f"{machine}_{g}_{k}": v for k, v in cols.items()})
                row[machine + "_saving_pct"] = 100 * (
                    1 - d[e, 1.25]["adaptive", seed][1] / d[e, 2]["adaptive", seed][1]
                )
            comparisons.append(row)
        for machine in ("Xeon", "Spark"):
            savings = [r[machine + "_saving_pct"] for r in comparisons if r["tolerance"] == 10**-e]
            print(
                f"1e-{e}, {machine}: paired saving {min(savings):.3f}% to {max(savings):.3f}%, "
                f"median {median(savings):.3f}%"
            )
    require(len(comparisons) == 10, "ten paired comparisons")
    save("table3-pairs.csv", comparisons)
    return [j]


def accuracy():
    raw = one(RUN, "[0-9]*-accuracy")
    m = load(raw / "manifest.json")
    check_manifest(m, "ABRIK_accuracy_analysis")
    names = {
        "mat1": "ABRIK_test_mat1.bin",
        "mat6": "ABRIK_test_mat6.bin",
        "curlcurl0": "ABRIK_test_cc0_dense.bin",
    }
    dest = OUT / "paper-accuracy"
    require(set(m["cases"]) == set(names) and len(list(raw.glob("*.csv"))) == 3, "accuracy cases")
    require(len(list(dest.glob("*.csv"))) == 3, "accuracy copies")
    stream = io.StringIO()
    with redirect_stdout(stream):
        ac.check(dest)
    text = stream.getvalue()
    require("WARNING" not in text, "accuracy warnings")
    print("Accuracy checker completed.")
    stats, medians, all_gaps, exceptions, jobs = [], [], [], [], []
    for case, matrix in names.items():
        jobs.append(job("accuracy-" + case))
        size = 11083 if case == "curlcurl0" else 10000
        info = m["cases"][case]
        file = dest / (case + ".csv")
        record = load(LOG / ("accuracy-" + case + ".json"))
        require(all(info.get(k) == v for k, v in record.items()), case + " manifest versus job record")
        cmd = record["command"]
        require(
            cmd[:2] == ["numactl", "--interleave=all"]
            and Path(cmd[2]).name == "ABRIK_accuracy_analysis"
            and cmd[3] == "double"
            and Path(cmd[4]).name == raw.name
            and cmd[5:] == [matrix, str(size), str(size), "16", "32", "5"],
            case + " accuracy command",
        )
        require(
            info["matrix"] == matrix and info["matrix_sha256"] == hashes(SETUP / "inputs.sha256")[matrix],
            case + " matrix",
        )
        require(info["csv_sha256"] == sha(file) == sha(raw / info["raw_csv"]), case + " file digest")
        headers, rows = tab.read(file)
        require(
            "# Input matrix: " + matrix in headers and "# RANDLAPACK_GIT_COMMIT=" + tab.RL in headers,
            case + " input/commit",
        )
        require(sum(", triplets: 256, status: 0" in s for s in headers) == 5, case + " status")
        require(len(rows) == 1280 and all(len(r) == 16 for r in rows), case + " shape")
        with redirect_stdout(io.StringIO()):
            med = ac.analyze(file, size)
        refs = defaultdict(set)
        for r in rows:
            i, seed = int(r["i"]), int(r["run"])
            refs[i].add(r["s_gesdd"])
            for alg in ["abrik", "gesdd"]:
                sigma = float(r["s_" + alg])
                two = float(r["res_err_" + alg])
                require(
                    math.isclose(float(r["res_sw_" + alg]), two * sigma, rel_tol=1.0e-12),
                    f"{case} absolute residual {seed} {i}",
                )
                require(float(r["res_1s_" + alg]) <= (1 + 1.0e-12) * two, f"{case} one-sided bound")
            require(
                math.isclose(
                    float(r["sval_diff"]),
                    abs(float(r["s_abrik"]) - float(r["s_gesdd"])) / float(r["s_gesdd"]),
                    rel_tol=1.0e-12,
                ),
                f"{case} singular value error",
            )
            all_gaps.append((float(r["rq_gap"]), case, seed, i))
            if float(r["rq_gap"]) >= 2.4e-15:
                exceptions.append(dict(case=case, **r))
        require(all(len(z) == 1 for z in refs.values()), case + " GESDD reference agreement")
        for i, r in enumerate(med, 1):
            medians.append(dict(case=case, i=i, **r))
        peak = max((float(r["rq_gap"]), int(r["run"]), int(r["i"])) for r in rows)
        signed = [float(r["rq_diff"]) for r in rows]
        item = dict(
            case=case,
            count=len(rows),
            max_rq_gap=peak[0],
            gap_run=peak[1],
            gap_index=peak[2],
            negative_rq_diff=sum(d < 0 for d in signed),
            min_rq_diff=min(signed),
            rows_ge_2p4e_minus15=sum(float(r["rq_gap"]) >= 2.4e-15 for r in rows),
        )
        subset = [(i, r) for i, r in enumerate(med, 1) if r["res_err_abrik"] < 1.0e-3]
        item["median_residual_lt_1e_minus3"] = len(subset)
        for metric in ["sval_rq", "svec_diff"]:
            ratios = [(i, r[metric] / r["res_err_abrik"]) for i, r in subset]
            item[metric + "_outside_10x"] = " ".join(str(i) for i, z in ratios if z < 0.1 or z > 10)
            item[metric + "_ratio_min"] = min((z for i, z in ratios), default=None)
            item[metric + "_ratio_max"] = max((z for i, z in ratios), default=None)
        stats.append(item)
    require(len(all_gaps) == 3840 and len(exceptions) == 3, "accuracy row count or appendix exceptions")
    print("Maximum rq_gap, case, run, triplet:", max(all_gaps))
    print("Rows outside the strict Appendix B.2 bound:", len(exceptions))
    save(
        "accuracy-gap-exceptions.csv",
        sorted(exceptions, key=lambda r: (r["case"], int(r["run"]), int(r["i"]))),
        ["case", *rows[0]],
    )
    save("accuracy-statistics.csv", stats)
    save("accuracy-medians.csv", medians)
    return jobs


def verify_speed_log(log, path, data):
    """Reconcile each speed CSV with its separately printed, lower-precision native log."""
    lines = log.read_text().splitlines()
    require(
        lines[-1].endswith("/" + path.name) and "TOTAL BENCHMARK TIME:" in lines[-2],
        "missing speed footer " + path.name,
    )
    group_pattern = re.compile(r"=== (ABRIK|Spectra|RSVD)(?: b=(\d+))? \(run (\d+)\) ===")
    row_pattern = re.compile(
        r"mv_req=(\d+)\s+mv_actual=(\d+)\s+(?:k_r=(\d+)\s+)?"
        r"err=(\S+)\s+t=(\d+) us(?:\s+\[(\w+)\])?"
    )
    method = None
    seen = set()
    for line in map(str.strip, lines):
        group = group_pattern.fullmatch(line)
        if group:
            method, block, seed = group.groups()
            block, seed = int(block or 0), int(seed)
            continue
        if line == "=== GESDD ===":
            method, block, seed = "GESDD", 0, 0
            continue
        if line.startswith("err="):
            require(method == "GESDD", "unexpected reference in " + path.name)
            err, us = re.fullmatch(r"err=(\S+)\s+t=(\d+) us", line).groups()
            budget, actual, k, status = 0, 0, None, None
        elif line.startswith("mv_req="):
            budget, actual, k, err, us, status = row_pattern.fullmatch(line).groups()
        else:
            continue
        key = method, block, int(budget), seed
        require(key in data and key not in seen, f"{path.name} unidentified or duplicate log row {key}")
        seen.add(key)
        count, residual, micros, rank, reason = data[key]
        require(
            count == int(actual)
            and micros == int(us)
            and math.isclose(float(err), residual, rel_tol=5.1e-7),
            f"{key} log count, time or residual",
        )
        if method == "ABRIK":
            require(status == reason, f"{key} BK reason")
        if method == "RSVD":
            require(int(k) == (9984 if reason == "failed" else int(budget) // 2), f"{key} achieved rank")
    require(seen == set(data), "incomplete speed log " + path.name)


def verify_curves(data, products, totals):
    """Match the benchmark plotter on both axes before selecting any ten-triplet thresholds."""
    top, bottom = mv.curves(data)
    for method, b in SPEED_METHODS:

        def subset(r):
            return r["method"] == method and r["b"] == b

        work = [(r["actual"], -math.log10(r["median_err"])) for r in products if subset(r)]
        timed = [(r["min_seconds"], -math.log10(r["median_err"])) for r in totals if subset(r)]
        require(work == top[method, b] and timed == bottom[method, b], f"{method} {b} plot data")


def verify_clustered():
    """Run the original independent audit in its recorded directory layout."""
    # The repository keeps paper-speed next to the dated archive.
    # Only the rejection audit needs the layout used on the compute node.
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(OUT / "paper-speed/clustered", root / "results/paper-speed/clustered")
        (root / "logs").mkdir()
        (root / "review").mkdir()
        for name in (
            "speed-clustered.json",
            "speed-clustered.time",
            "speed-clustered.err",
            "measure.exit",
            "measure.log",
        ):
            shutil.copyfile(LOG / name, root / "logs" / name)
        shutil.copyfile(RUN / "review/clustered.json", root / "review/clustered.json")
        # The archived audit reads the patch path from the live runner.
        with patch.object(mv, "PATCH", DECEMBER_PATCH):
            audit = cluster_review.verify(root)
    require([r["run"] for r in audit["failures"]] == [0, 2, 3], "unexpected RSVD failures")
    return audit


def speed(case, audit):
    folder = OUT / "paper-speed" / case
    j = job("speed-" + case, audit is not None)
    m = load(folder / "manifest.json")
    check_manifest(
        m, "ABRIK_speed_counted", reviewed_finish=audit["runner_finished_utc"] if audit else None
    )
    path = one(folder, "*_ABRIK_speed_comparisons.csv")
    matrix, order, cap = mv.CASES[case]
    require(
        m["case"] == case and m["matrix_sha256"] == hashes(SETUP / "inputs.sha256")[matrix], case + " input"
    )
    require(
        m["patch_sha256"] == sha(DECEMBER_PATCH) and m["script_sha256"] == sha(REPO / "bench/matvecs.py"),
        case + " patch or runner",
    )
    require((audit or m)["csv_sha256"] == sha(path), case + " raw file")
    require(
        m["command"][:2] == ["numactl", "--interleave=all"]
        and m["command"][5:]
        == [
            matrix,
            "10",
            str(int(matrix.endswith(".bin"))),
            str(cap),
            "5",
            "4",
            "4",
            "8",
            "16",
            "32",
            "1",
            "0",
        ],
        case + " command",
    )
    if not audit:
        mv.check_case(path, case)
    data = mv.read(path)
    verify_speed_log(folder / "run.log", path, data)
    totals, products, terminal, hits, by_run, special = [], [], [], [], [], []
    failures = []
    full_grid = 0
    for method, b in SPEED_METHODS:
        key = dict(case=case, method=method, b=b)
        start = b if method == "ABRIK" else 4
        expected = [start]
        while expected[-1] < cap:
            expected.append(min(2 * expected[-1], cap))
        full_grid += len(expected) * 5
        groups = defaultdict(list)
        for seed in range(5):
            sequence = sorted(
                (budget, *v)
                for (alg, block, budget, run), v in data.items()
                if (alg, block, run) == (method, b, seed)
            )
            require(
                sequence and [s[0] for s in sequence] == expected[: len(sequence)], (case, method, b, seed)
            )
            prev_cols, prev_us = 0, 0
            first = None
            for budget, count, err, us, rank, status in sequence:
                if status == "failed":
                    require(audit and (method, b, budget) == cluster_review.POINT, "unexpected failed call")
                    failures.append(
                        dict(
                            **key,
                            run=seed,
                            budget=budget,
                            actual=count,
                            err=err,
                            seconds=us / 1.0e6,
                            k_res=rank,
                            status=status,
                        )
                    )
                    continue
                require(
                    0 < err < math.inf and 1 <= rank <= 10 and us > 0,
                    f"{key} invalid value, {seed}, {budget}",
                )
                if method == "ABRIK":
                    require(
                        prev_cols <= count <= budget + b and prev_us <= us, f"{key} trace {seed}, {budget}"
                    )
                    prev_cols, prev_us = count, us
                    if status != "budget":
                        require(budget == sequence[-1][0], "ABRIK continued past a terminal checkpoint")
                        terminal.append(
                            dict(
                                **key,
                                run=seed,
                                budget=budget,
                                actual=count,
                                k_res=rank,
                                status=status,
                                err=err,
                                seconds=us / 1.0e6,
                                omitted=len(expected) - len(sequence),
                            )
                        )
                    if status == "budget" and count != budget + b:
                        special.append((method, b, seed, budget, count, "short block"))
                elif method == "RSVD":
                    if count != 4 * min(budget // 2, order):
                        special.append((method, b, seed, budget, count, "rank or width changed"))
                elif method == "Spectra":
                    require(rank == 10 and (count - 10) % 2 == 0 and count > 10, "Spectra Gram count")
                groups[budget].append((seed, count, err, us, rank, status))
                if first is None and rank == 10 and err < TARGET:
                    first = (budget, count, err, us / 1.0e6)
            budget, count, err, seconds = first if first else (None,) * 4
            by_run.append(
                dict(**key, run=seed, first_budget=budget, actual=count, residual=err, seconds=seconds)
            )
        hit = None
        for budget, vals in sorted(groups.items()):
            quick = min(vals, key=lambda v: v[3])
            counts = sorted(set(v[1] for v in vals))
            n_failed = sum((f["method"], f["b"], f["budget"]) == (method, b, budget) for f in failures)
            summary = dict(
                **key,
                budget=budget,
                runs=len(vals),
                failed_runs=n_failed,
                min_k_res=min(v[4] for v in vals),
                counts=" ".join(map(str, counts)),
                median_err=median(v[2] for v in vals),
                min_seconds=quick[3] / 1.0e6,
                fastest_run=quick[0],
                fastest_count=quick[1],
                fastest_err=quick[2],
                median_seconds=median(v[3] for v in vals) / 1.0e6,
                max_seconds=max(v[3] for v in vals) / 1.0e6,
                successes=sum(v[4] == 10 and v[2] < TARGET for v in vals),
            )
            totals.append(summary)
            for count in counts:
                grp = [v for v in vals if v[1] == count]
                products.append(
                    dict(
                        **key,
                        budget=budget,
                        actual=count,
                        runs=len(grp),
                        seeds=" ".join(str(v[0]) for v in grp),
                        min_k_res=min(v[4] for v in grp),
                        median_err=median(v[2] for v in grp),
                    )
                )
            # Require a genuine five-run median over all ten requested triplets.
            if (
                hit is None
                and summary["runs"] == 5
                and summary["min_k_res"] == 10
                and summary["median_err"] < TARGET
            ):
                hit = summary
        if hit is None:
            hit = {k: key.get(k) for k in totals[-1]}
        hits.append(hit)
        print(
            f"{case:10s} {method:7s} b={b:2d}, first budget {hit['budget']}, actual {hit['counts']}, "
            f"median {hit['median_err']}, fastest {hit['min_seconds']} s"
        )
    if matrix.endswith(".bin"):
        full_grid += 1
        count, err, us, rank, status = data["GESDD", 0, 0, 0]
        require(count == 0 and rank == 10 and 0 < err < math.inf and us > 0 and status == "done", "GESDD")
        print(f"  GESDD {us / 1.0e6:g} s, residual {err:g}")
        totals.append(
            dict(
                case=case,
                method="GESDD",
                b=0,
                budget=0,
                runs=1,
                failed_runs=0,
                min_k_res=rank,
                counts="0",
                median_err=err,
                min_seconds=us / 1.0e6,
                fastest_run=0,
                fastest_count=0,
                fastest_err=err,
                median_seconds=us / 1.0e6,
                max_seconds=us / 1.0e6,
                successes=int(err < TARGET),
            )
        )
    omitted = sum(r["omitted"] for r in terminal)
    require(len(data) + omitted == full_grid, case + " row accounting")
    require(
        sum(r["runs"] for r in totals) + len(failures) == len(data), case + " valid and failed row counts"
    )
    # At the full-width endpoint a block of 32 can narrow to 16.
    expected_short = [("ABRIK", 32, seed, 20000, 20016, "short block") for seed in (1, 2, 4)]
    require(special == (expected_short if audit else []), case + " unexpected product counts")
    verify_curves(data, products, totals)
    print(case, "all speed rows reconciled with native log and both benchmark plot series.")
    if audit:
        require([r["run"] for r in failures] == [r["run"] for r in audit["failures"]], "failed run IDs")
        save("speed-failures.csv", failures)
        print(
            "Strict checker rejection preserved. Failed calls excluded from residual and time summaries:",
            len(failures),
        )
    print(case, len(data), "speed rows,", omitted, "omissions after terminal checkpoints.")
    return j, totals, products, terminal, hits, by_run


def paper_checks(budgets, hits, by_run):
    """Record the two distinct comparisons used by the paper, retaining timing spread."""
    thresholds = {(r["case"], r["method"], r["b"]): r for r in hits}
    head_to_head = []
    for case in ("mat1", "mat6", "curlcurl2", "curlcurl4"):
        if (case, "ABRIK", 4) not in thresholds:
            continue
        a = thresholds[case, "ABRIK", 4]
        s = thresholds[case, "Spectra", 0]
        row = dict(case=case)
        for method, item in [("abrik4", a), ("spectra", s)]:
            for col in ("budget", "counts", "median_err", "successes", "min_seconds", "median_seconds"):
                row[method + "_" + col] = item[col]
        for label in ("min", "median"):
            k = label + "_seconds"
            row["spectra_over_abrik4_" + label] = s[k] / a[k] if s[k] and a[k] else None
        head_to_head.append(row)
    if head_to_head:
        save("leading-ten.csv", head_to_head)

    table = []
    for case in ("mat1", "mat6", "clustered"):
        if (case, "ABRIK", 16) not in thresholds:
            continue
        hit = thresholds[case, "ABRIK", 16]["budget"]
        (dense,) = [r for r in budgets if r["case"] == case and r["method"] == "GESDD"]
        grid = [r for r in budgets if r["case"] == case and r["method"] == "ABRIK" and r["b"] == 16]
        first = [
            r["first_budget"]
            for r in by_run
            if r["case"] == case and r["method"] == "ABRIK" and r["b"] == 16
        ]
        require(len(first) == 5, "Table 2 runs")
        if hit is None:
            print("Review Table 2, no qualifying budget for", case)
        for point in [r for r in grid if hit is None or r["budget"] <= hit][
            -(2 if case == "clustered" else 1) :
        ]:
            cap = point["budget"]
            require(cap % 32 == 0, "Table 2 requires even Krylov iterations")
            table.append(
                dict(
                    case=case,
                    b=16,
                    budget=cap,
                    actual=point["counts"],
                    max_columns=cap // 2,
                    median_err=point["median_err"],
                    successes=point["successes"],
                    first_success_here=first.count(cap),
                    min_seconds=point["min_seconds"],
                    median_seconds=point["median_seconds"],
                    gesdd_seconds=dense["min_seconds"],
                )
            )
    if table:
        save("table2.csv", table)


def replay(audit):
    diag = RUN / "review" / "diagnostic"
    m = load(diag / "manifest.json")
    check_manifest(m, "rsvd-diagnostic")
    require(
        m["source_sha256"] == sha(SCRIPTS / "rsvd-diagnostic.cc")
        and m["matrix_sha256"] == hashes(SETUP / "inputs.sha256")["ABRIK_test_wishart_10k.bin"]
        and m["csv_sha256"] == sha(diag / "replay.csv"),
        "diagnostic inputs",
    )
    require(m["command"] == load(LOG / "diagnostic-rsvd.json")["command"], "diagnostic command")
    _, rows = tab.read(diag / "replay.csv")
    original = audit["failures"]
    require([int(r["run"]) for r in rows] == m["seeds"] == [f["run"] for f in original], "diagnostic seeds")
    for r, f in zip(rows, original):
        require(int(r["requested_rank"]) == 10000, "diagnostic rank")
        require(
            int(r["products"]) == f["actual"]
            and int(r["solver_return"]) == 6
            and int(r["returned_k"]) == 9984
            and int(r["output_triplets_available"]) == 0
            and (int(r["RF_chol_fail"]), int(r["QB_chol_fail"])) == (1, 0),
            "diagnostic no longer reproduces the documented range-finder failure",
        )

    return job("diagnostic-rsvd")


def check_results():
    jobs = adaptive() + accuracy()
    all_rows = [[], [], [], [], []]
    audit = verify_clustered()
    for name in CASES:
        j, *groups = speed(name, audit if name == "clustered" else None)
        jobs.append(j)
        for collected, group in zip(all_rows, groups):
            collected.extend(group)
    for label, group in zip(["budgets", "products", "stops", "thresholds", "first-by-run"], all_rows):
        save("speed-" + label + ".csv", group)
    paper_checks(all_rows[0], all_rows[3], all_rows[4])
    jobs.append(replay(audit))
    jobs.extend(extensions.review(sys.modules[__name__]))
    for first, second in zip(jobs, jobs[1:]):
        require(
            datetime.fromisoformat(first["finished_utc"]) <= datetime.fromisoformat(second["started_utc"]),
            "overlapping jobs",
        )
    save("jobs.csv", jobs)
    require(len(jobs) == 26 and len(all_rows[3]) == 30 and len(all_rows[4]) == 150, "campaign coverage")
    require(
        len({j["stage"] for j in jobs}) == 26 and all(j["swaps"] == 0 for j in jobs), "job identity or swap"
    )
    print("Verified serial execution of 25 measurement jobs and the RSVD diagnostic.")
    print("Clustered RSVD failed on seeds 0, 2 and 3 at budget 20,000. Strict rejection confirmed.")


def main():
    global DERIVED
    inventory()
    setup()
    with TemporaryDirectory(prefix="xeon-check-") as tmp:
        DERIVED = Path(tmp)
        check_results()
        regenerated = sorted(p.relative_to(DERIVED) for p in DERIVED.rglob("*.csv"))
        archived = RUN / "derived"
        require(
            len(regenerated) == 24
            and regenerated == sorted(p.relative_to(archived) for p in archived.rglob("*.csv")),
            "set of derived CSVs",
        )
        for p in regenerated:
            require((DERIVED / p).read_bytes() == (archived / p).read_bytes(), f"Derived CSV differs: {p}")
    print("Regenerated all 24 derived CSVs byte for byte.")


if __name__ == "__main__":
    main()
