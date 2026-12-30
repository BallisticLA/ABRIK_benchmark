"""Checks for the expanded scope. All summaries preserve the raw CSV conventions."""

import math
import re
from pathlib import Path
from statistics import median
from collections import defaultdict

import extra_cases as spec
import recovery
import table3 as tab

require = tab.require


def breakdown(label, header, rows):
    if label in recovery.CASES:
        b, p = recovery.CASES[label]
        matrix, budgets = spec.CC3, [p]
    else:
        _, matrix, params = spec.CASES[label]
        b = params[3]
        budgets = [2**j for j in range(1, 11) if b * (2**j) <= 4096]
        require(params[4:-2] == budgets and b * budgets[-1] == 4096, label + " cap")
    sparse = matrix == spec.CC3
    n = 1219574 if sparse else 10000
    repetitions = 6 if sparse else 9
    require(
        "# ABRIK QR: Householder" in header
        and f"# Input size: {n} x {n}" in header
        and f"# Block sizes: {b}," in header
        and "# Matmul counts: " + ", ".join(map(str, budgets)) + "," in header
        and "# Format: " + ("sparse" if sparse else "dense") in header
        and f"# Runs per configuration: {repetitions} (same sketch every run)" in header,
        label + " setup",
    )
    require(len(rows) == repetitions * len(budgets), label + " count")
    require(list(rows[0]) == ["b_sz", "num_matmuls", *spec.TIMERS], label + " schema")
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        p = int(row["num_matmuls"])
        require(
            len(row) == 15 and int(row["b_sz"]) == b and p == budgets[i // repetitions], label + " grid"
        )
        t = {k: int(row[k]) for k in spec.TIMERS}
        # main_loop_t overlaps the component timers. MATLAB leaves it out too.
        parts = [t[k] for k in spec.TIMERS if k not in ("total_t", "main_loop_t")]
        require(t["total_t"] > 0 and t["total_t"] == sum(parts), f"{label} component sum {i}")
        require(all(t[k] >= 0 for k in spec.TIMERS if k != "t_rest"), f"{label} negative duration {i}")
        if t["t_rest"] < 0:
            print(f"Review timing remainder {label} row {i} {t['t_rest']} us")
        groups[p].append(t)
    result = []
    for p, group in sorted(groups.items()):
        fastest = min(range(len(group)), key=lambda j: group[j]["total_t"])
        t = group[fastest]
        total = t["total_t"]
        rec = dict(
            matrix=matrix,
            b=b,
            iterations=p,
            nominal_budget=b * p,
            repeats=repetitions,
            fastest_run=fastest,
            fastest_seconds=total / 1e6,
            median_seconds=median(x["total_t"] for x in group) / 1e6,
            max_seconds=max(x["total_t"] for x in group) / 1e6,
        )
        rec["max_over_min"] = rec["max_seconds"] / rec["fastest_seconds"]
        for name, col in [
            ("allocation", "allocation_t"),
            ("svd_factors", "get_factors_t"),
            ("orgqr", "ungqr_t"),
            ("reorth", "reorth_t"),
            ("qr", "qr_t"),
            ("input_product", "gemm_A_t"),
            ("sketch", "sketching_t"),
        ]:
            rec[name + "_pct"] = 100 * t[col] / total
        rec["other_pct"] = 100 * sum(t[k] for k in ("norm_t", "s_cpy_t", "r_cpy_t", "t_rest")) / total
        require(abs(sum(v for k, v in rec.items() if k.endswith("_pct")) - 100) < 1.0e-10, "percentages")
        rec["qr_and_orgqr_pct"] = rec["orgqr_pct"] + rec["qr_pct"]
        rec["orthogonalization_pct"] = rec["qr_and_orgqr_pct"] + rec["reorth_pct"]
        result.append(rec)
    return result


def check_breakdown_log(log, rows, result_path, elapsed):
    """Each printed repeat should map to exactly one successful measurement."""
    lines = log.read_text().splitlines()
    expected = []
    repeats = defaultdict(int)
    for row in rows:
        b, p = row["b_sz"], row["num_matmuls"]
        expected.append(f"Block size {b}, num matmuls {p}. Run {repeats[b, p]}.")
        repeats[b, p] += 1
    require(
        [s for s in lines if s.startswith("Block size ")] == expected, "breakdown call sequence " + log.name
    )
    require(lines[-1] == "Results: " + str(result_path), "breakdown target " + log.name)
    (native,) = re.findall(r"^TOTAL BENCHMARK TIME: ([0-9.]+) seconds$", "\n".join(lines), re.M)
    require(
        sum(int(r["total_t"]) for r in rows) / 1e6 <= float(native) + 0.01 <= elapsed + 0.02,
        "breakdown timers vs elapsed time " + log.name,
    )


def panel_inputs(v, components):
    """One file per panel for the MATLAB reader, with no numerical edits."""
    panels = defaultdict(list)
    for row in components:
        panels[row["matrix"], row["b"]].append(row)
    folder = v.DERIVED / "figure-breakdowns"
    folder.mkdir(exist_ok=True)
    require(len(panels) == 6, "breakdown plot panels")
    for (matrix, b), group in panels.items():
        name = "cc3" if matrix == spec.CC3 else next(k for k, (m, n) in spec.DENSE.items() if m == matrix)
        sources = list(dict.fromkeys(row["source_csv"] for row in group))
        common, data = None, []
        for source in sources:
            lines = (v.RUN / source).read_text().splitlines(keepends=True)
            header = [s for s in lines if not s[:1].isdigit() and not s.startswith("# Matmul counts:")]
            if common is None:
                common = header
            require(common == header, "mismatched panel metadata " + source)
            data.extend(s for s in lines if s[:1].isdigit())
        counts = [r["iterations"] for r in group]
        require(counts == sorted(set(counts)), "panel ordering")
        meta = ["# Derived panel input. The following source rows are unchanged.\n"]
        meta.extend("# Source " + s + "\n" for s in sources)
        meta.append("# Matmul counts: " + ", ".join(map(str, counts)) + ",\n")
        path = folder / f"{name}-b{b}.csv"
        path.write_text("".join(common[:-1] + meta + common[-1:] + data))

        def measurements(file):
            return [s for s in file.read_bytes().splitlines(keepends=True) if s[:1].isdigit()]

        require(
            measurements(path) == [s for file in sources for s in measurements(v.RUN / file)],
            "derived panel changed a measured row " + name,
        )
        header, rows = tab.read(path)
        require(
            meta[-1].rstrip() in header and len(rows) == sum(r["repeats"] for r in group),
            "derived panel count " + name,
        )
        index = 0
        for r in group:
            sample = rows[index : index + r["repeats"]]
            require(
                all((int(x["b_sz"]), int(x["num_matmuls"])) == (b, r["iterations"]) for x in sample),
                "derived panel row order " + name,
            )
            best = min(range(len(sample)), key=lambda i: int(sample[i]["total_t"]))
            require(
                best == r["fastest_run"] and int(sample[best]["total_t"]) / 1e6 == r["fastest_seconds"],
                "derived panel fastest row " + name,
            )
            index += len(sample)
    print("Six breakdown panel files verified against the measured rows and fastest-run selections.")


def grid_audit(v, components):
    """Map each July configuration to one new file or an explicit omission."""
    july = {}
    hashes = v.hashes(v.CHECK / "july-breakdowns.sha256")
    require(len(hashes) == 6, "July reference files")
    for name, digest in hashes.items():
        path = v.OUT / name
        require(v.sha(path) == digest, "July reference hash " + name)
        headers, records = tab.read(path)
        (matrix,) = [
            Path(line.split(": ", 1)[1]).name for line in headers if line.startswith("# Input matrix:")
        ]
        for row in records:
            key = (matrix, int(row["b_sz"]), int(row["num_matmuls"]))
            prev, reps = july.get(key, (name, 0))
            require(prev == name, "multiple July files for the same configuration")
            july[key] = (name, reps + 1)
    actual = {(r["matrix"], r["b"], r["iterations"]): r for r in components}
    missing = {(spec.CC3, 32, 512), (spec.CC3, 32, 1024)}
    require(len(july) == 56 and sum(n for _, n in july.values()) == 384, "July grid totals")
    require(len(actual) == len(components) == 54 and set(actual) == set(july) - missing, "new grid vs July")
    mapping = []
    for key, (name, n) in sorted(july.items()):
        matrix, b, p = key
        r = actual.get(key)
        require(r is None or r["repeats"] == n, "different repeat count")
        mapping.append(
            dict(
                matrix=matrix,
                b=b,
                iterations=p,
                nominal_budget=b * p,
                july_file=name,
                july_repeats=n,
                current_repeats=n if r else 0,
                disposition="measured" if r else "outside selected grid",
                current_file=r["source_csv"] if r else "",
            )
        )
    v.save("breakdown-coverage.csv", mapping)
    print(
        "July grid checked. All 16 dense and 38 of 40 sparse configurations measured with matching repeat counts."
    )


def spectrum(label, header, rows, folder):
    case = label.split("-", 1)[1]
    _, n = spec.DENSE[case]
    require(
        "# Order: " + str(n) in header and "# Intel oneMKL DGESDD jobz=N, double, ILP64" in header,
        label + " algorithm",
    )
    require(
        len(rows) == n
        and all(list(r) == ["i", "sigma"] and int(r["i"]) == i for i, r in enumerate(rows, 1)),
        label + " coverage",
    )
    vals = [float(r["sigma"]) for r in rows]
    require(
        vals == sorted(vals, reverse=True) and all(0 <= v < math.inf for v in vals) and vals[0] > 0,
        label + " values",
    )
    (matrix2,) = [
        float(h.partition(": ")[2]) for h in header if h.startswith("# Input Frobenius norm squared:")
    ]
    norm_err = abs(math.fsum(v * v for v in vals) / matrix2 - 1.0)
    require(norm_err < 1e-12, label + " squared norm")
    discrepancy = None
    if case != "clustered":
        _, acc = tab.read(folder / "paper-accuracy" / (case + ".csv"))
        ref = {int(r["i"]): float(r["s_gesdd"]) for r in acc if int(r["run"]) == 0}
        require(set(ref) == set(range(1, 257)), "accuracy references")
        discrepancy = max(abs(vals[i - 1] / x - 1) for i, x in ref.items())
        require(discrepancy < 1.0e-10, label + " leading values vs accuracy")
    theory = None
    if case == "mat1":
        theory = max(abs(v - 1 / i) for i, v in enumerate(vals, 1))
    if case == "clustered":
        theory = max(abs(v - math.sqrt(1 - (i / n) ** 2)) for i, v in enumerate(vals, 1))
    return dict(
        case=case,
        n=n,
        first=vals[0],
        tenth=vals[9],
        eleventh=vals[10],
        last=vals[-1],
        relative_gap_at_ten=(vals[9] - vals[10]) / vals[9],
        above_half_tenth=sum(s > 0.5 * vals[9] for s in vals),
        rel_squared_norm_difference=norm_err,
        max_relative_delta_first_256=discrepancy,
        max_absolute_delta_from_formula=theory,
    )


def sweep(label, header, rows, run, repo):
    e = int(label.split("-")[1])
    tol = 10**-e
    require(
        f"# tol: {tol:g} (10^-{e})" in header
        and "# Input size: 1219574 x 1219574" in header
        and "# target_rank: 10" in header
        and "# block_sizes: 4," in header
        and "# iters_start: 16  iters_step: 16  iters_max: 1024" in header
        and "# adaptive_growth: 2" in header,
        label + " sweep metadata",
    )
    require(
        list(rows[0]) == "run mode b_sz krylov_iters matvecs triplets residual elapsed_us status".split(),
        label + " schema",
    )
    old_file = {5: "20260803_150649", 10: "20260803_153253"}[e] + "_ABRIK_adaptive_hard.csv"
    _, old = tab.read(repo / "results" / old_file)
    reference = dict(tab.load_case(p) for p in run.glob("*_ABRIK_adaptive_hard.csv"))[e, 2]
    require(
        all(
            None not in r
            and None not in r.values()
            and int(r["run"]) in range(5)
            and r["mode"] in ("adaptive", "sweep")
            and int(r["b_sz"]) == 4
            and int(r["matvecs"]) == 4 * int(r["krylov_iters"])
            and int(r["triplets"]) == 4 * ((int(r["krylov_iters"]) + 1) // 2)
            and int(r["triplets"]) >= 10
            and int(r["elapsed_us"]) > 0
            and 0 < float(r["residual"]) < math.inf
            and r["status"] in ("running", "converged")
            for r in rows
        ),
        label + " row values",
    )
    summary, seen = [], 0
    for seed in range(5):
        trace = [r for r in rows if int(r["run"]) == seed and r["mode"] == "sweep"]
        (control,) = [r for r in rows if int(r["run"]) == seed and r["mode"] == "adaptive"]
        idx = [int(r["krylov_iters"]) for r in trace]
        require(idx and idx == list(range(16, idx[-1] + 1, 16)) and idx[-1] <= 1024, label + " budgets")
        seen += len(trace) + 1
        require(
            all(r["status"] == "running" and float(r["residual"]) > tol for r in trace[:-1]),
            label + " prior residuals",
        )
        require(
            all(r["status"] == "converged" and float(r["residual"]) <= tol for r in (trace[-1], control)),
            label + " target",
        )
        require(
            math.isclose(float(trace[0]["residual"]), reference["sweep", seed][2], rel_tol=1e-6),
            label + " sketch match",
        )
        require(int(control["krylov_iters"]) in [16 * 2**j for j in range(7)], label + " control schedule")
        ref_it, ref_s, ref_r = reference["adaptive", seed]
        ctrl_s = int(control["elapsed_us"]) / 1e6
        hist = [
            int(r["krylov_iters"])
            for r in old
            if r["mode"] == "sweep" and int(r["run"]) == seed and float(r["residual"]) <= tol
        ]
        summary.append(
            dict(
                tolerance=tol,
                seed=seed,
                points=len(trace),
                iterations=idx[-1],
                prior_residual=float(trace[-2]["residual"]) if len(trace) > 1 else None,
                residual=float(trace[-1]["residual"]),
                nominal_budget=int(trace[-1]["matvecs"]),
                seconds_at_target=int(trace[-1]["elapsed_us"]) / 1e6,
                independent_seconds=sum(int(r["elapsed_us"]) for r in trace) / 1e6,
                august_iterations=min(hist),
                control_iters=int(control["krylov_iters"]),
                table3_growth2_iters=ref_it,
                control_seconds=ctrl_s,
                table3_growth2_seconds=ref_s,
                control_time_change_pct=100 * (ctrl_s / ref_s - 1),
                control_residual=float(control["residual"]),
                table3_growth2_residual=ref_r,
            )
        )
    require(seen == len(rows), label + " row count")
    return summary


def timing_diagnostic(v, jobs):
    """Validate an optional, segregated replay for observing CPU variation."""
    diag = v.RUN / "review/dense-timing"
    meta = v.load(diag / "manifest.json")
    before = v.RUN / "additional/breakdown-mat1"
    initial = v.load(before / "manifest.json")
    require(meta["initial_manifest_sha256"] == v.sha(before / "manifest.json"), "diagnostic reference")
    require(
        meta["files"] == {p.name: v.sha(p) for p in diag.iterdir() if p.name != "manifest.json"},
        "diagnostic file inventory",
    )
    require(
        all(
            meta[k] == initial[k]
            for k in ("binary_sha256", "matrix_sha256", "thread_settings", "source_commit")
        ),
        "timing diagnostic setup",
    )
    args = list(initial["command"])
    args[4] = "$CAMPAIGN/record/review/dense-timing"
    args[8] = "6"
    del args[16:18]
    require(
        meta["command"] == args
        and meta["returncode"] == 0
        and "Exit status: 0" in (diag / "time.txt").read_text()
        and not (diag / "stderr.log").read_text().strip(),
        "timing replay command and exit",
    )
    require(
        v.datetime.fromisoformat(jobs[-1]["finished_utc"])
        <= v.datetime.fromisoformat(meta["started_utc"])
        < v.datetime.fromisoformat(meta["finished_utc"]),
        "timing replay overlap",
    )
    _, base = tab.read(before / initial["csv"])
    headers, rows = tab.read(diag / meta["csv"])
    require(
        len(rows) == meta["rows"] == 54
        and "# Input matrix: " + initial["matrix"] in headers
        and "# RANDLAPACK_GIT_COMMIT=" + initial["source_commit"] in headers,
        "timing replay coverage",
    )
    for a, b in zip(rows, base):
        require(
            list(a) == list(b) and a["b_sz"] == b["b_sz"] and a["num_matmuls"] == b["num_matmuls"],
            "timing replay grid",
        )
        require(
            int(a["total_t"]) == sum(int(a[k]) for k in spec.TIMERS if k not in ("total_t", "main_loop_t"))
            and int(a["total_t"]) > 0,
            "timing replay sums",
        )
    _, samples = tab.read(diag / "samples.csv")
    require(samples and len(set(s["pid"] for s in samples)) == 1, "CPU sample PID")
    for k in (
        "seconds",
        "user_ticks",
        "system_ticks",
        "completed_rows",
        "host_tasks_created",
        "host_context_switches",
    ):
        seq = [float(r[k]) for r in samples]
        require(sorted(seq) == seq, "nonmonotone timing samples " + k)
    groups = []
    for i in range(0, 54, 9):
        group = dict(
            iterations=int(rows[i]["num_matmuls"]), nominal_budget=int(rows[i]["num_matmuls"]) * 16
        )
        for key, series in [("original", base), ("diagnostic", rows)]:
            times = [int(x["total_t"]) / 1e6 for x in series[i : i + 9]]
            for name, fn in [("min", min), ("median", median), ("max", max)]:
                group[key + "_" + name + "_s"] = fn(times)
        subset = [s for s in samples if i <= int(s["completed_rows"]) < i + 9]
        group["samples"] = len(subset)
        # The first interval includes file loading. The endpoints are sampled, not synchronized.
        if len(subset) >= 2:

            def delta(k):
                return float(subset[-1][k]) - float(subset[0][k])

            wall = delta("seconds")
            group["sampled_seconds"] = wall
            for k in ("user", "system"):
                group["mean_" + k + "_cores"] = delta(k + "_ticks") / meta["clock_ticks_per_second"] / wall
            for k in ("host_tasks_created", "host_context_switches"):
                group[k + "_per_s"] = delta(k) / wall
            group["min_threads"] = min(int(s["threads_now"]) for s in subset)
            group["max_threads"] = max(int(s["threads_now"]) for s in subset)
        groups.append(group)
    v.save("diagnostic-timing.csv", groups, list(dict.fromkeys(k for g in groups for k in g)))
    print("Separate timing diagnostic verified. These 54 calls do not enter the breakdown summary.")


def review(v):
    for phase, label in (("continuation", "extension"), ("recovery", "recovery")):
        require(
            (v.LOG / (phase + ".exit")).read_text().strip() == "0"
            and f"Finished {label}. Failed stages: []" in (v.LOG / (phase + ".log")).read_text(),
            phase + " exit",
        )
    require(
        "DGESDD values-only test passed" in (v.SETUP / "build/spectrum-build.txt").read_text(),
        "exporter self-test",
    )
    jobs, components, spectra, fixed = [], [], [], []
    for label in [*spec.CASES, *recovery.CASES]:
        late = label in recovery.CASES
        group = "recovered" if late else "additional"
        folder = v.RUN / group
        launcher = "recovery.py" if late else "extension.py"
        if late:
            exe, matrix = spec.BREAK, spec.CC3
        else:
            exe, matrix, _ = spec.CASES[label]
        case = folder / label
        jobs.append(v.job(label))
        meta = v.load(case / "manifest.json")
        v.check_manifest(meta, exe)
        path = v.one(case, "*.csv")
        job = v.load(v.LOG / (label + ".json"))
        require(
            meta["case"] == label and meta["matrix"] == matrix and meta["csv"] == path.name, label + " name"
        )
        require(
            meta["matrix_sha256"] == v.hashes(v.SETUP / "inputs.sha256")[matrix]
            and meta["csv_sha256"] == v.sha(path)
            and meta["time_sha256"] == job["time_sha256"],
            label + " digests",
        )
        require(
            meta["script_sha256"] == v.sha(v.SCRIPTS / launcher)
            and meta["spec_sha256"] == v.sha(v.SCRIPTS / "extra_cases.py"),
            label + " sources",
        )
        args = meta["command"]
        destination = Path("$CAMPAIGN/record/results") / group / label
        arguments = recovery.arguments if late else spec.arguments
        require(
            args == job["command"]
            and args[:2] == ["numactl", "--interleave=all"]
            and Path(args[2]).name == exe
            and args[3:] == arguments(label, destination),
            label + " command",
        )
        if late:
            b, p = recovery.CASES[label]
            require(
                (meta["b"], meta["iterations"], meta["nominal"], meta["repeats"]) == (b, p, b * p, 6),
                label + " requested size",
            )
            before, after = meta["memory_before"], meta["memory_after"]
            require(
                before["MemAvailable_KiB"] > meta["principal_kib"]
                and before["oom_kill"] == after["oom_kill"],
                label + " memory",
            )
            if any(before[k] != after[k] for k in ("pswpin", "pswpout")):
                print("Review swap activity", label, before, after)
        require(not (v.LOG / (label + ".err")).read_text().strip(), label + " stderr")
        header, rows = tab.read(path)
        require(len(rows) == meta["rows"] and "# Input matrix: " + matrix in header, label + " CSV")
        if exe != spec.SPECTRUM:
            require(
                "# RANDLAPACK_GIT_COMMIT=" + tab.RL in header and "# Precision: double" in header,
                label + " source",
            )
        if exe == spec.BREAK:
            part = breakdown(label, header, rows)
            check_breakdown_log(v.LOG / (label + ".out"), rows, destination / path.name, job["seconds"])
            for rec in part:
                rec["source_csv"] = str(path.relative_to(v.RUN))
            components.extend(part)
        elif exe == spec.SPECTRUM:
            spectra.append(spectrum(label, header, rows, v.OUT))
        elif exe == spec.SWEEP:
            fixed.extend(sweep(label, header, rows, v.RUN, v.REPO))
        print(f"{label} verified {len(rows)} rows")
    components.sort(key=lambda r: (r["matrix"], r["b"], r["iterations"]))
    for name, rows in [("breakdowns", components), ("spectra", spectra), ("sweep-stops", fixed)]:
        if rows:
            v.save(name + ".csv", rows)
    require(
        len(jobs) == 16 and len(components) == 54 and sum(r["repeats"] for r in components) == 372,
        "extension timing coverage",
    )
    require(
        len(spectra) == 4 and sum(r["n"] for r in spectra) == 41083 and len(fixed) == 10,
        "spectrum and sweep coverage",
    )
    shared = []
    for label in ("sweep-5", "sweep-10"):
        _, data = tab.read(v.one(v.RUN / "additional" / label, "*.csv"))
        shared.append(
            {(int(r["run"]), int(r["krylov_iters"])): r["residual"] for r in data if r["mode"] == "sweep"}
        )
    require(shared[0].items() <= shared[1].items(), "different residuals at shared independent budgets")
    require(len(shared[0]) == 97 and len(shared[1]) == 132, "fixed-budget coverage")
    require(
        all(
            r["iterations"] == r["august_iterations"] and r["control_iters"] == r["table3_growth2_iters"]
            for r in fixed
        ),
        "fixed and adaptive stops",
    )
    print(len(shared[0]), "shared fixed-budget residuals agree at the recorded precision.")
    print(
        "Fixed-budget points:",
        sum(r["points"] for r in fixed),
        "August stopping differences:",
        sum(r["iterations"] != r["august_iterations"] for r in fixed),
    )
    print(
        "Adaptive control stopping differences:",
        sum(r["control_iters"] != r["table3_growth2_iters"] for r in fixed),
    )
    for group, cases in [("additional", spec.CASES), ("recovered", recovery.CASES)]:
        require(
            {p.name for p in (v.RUN / group).iterdir() if p.is_dir()} == set(cases), group + " directories"
        )
    grid_audit(v, components)
    panel_inputs(v, components)
    print("Extension verified. 372 breakdown rows, 41,083 singular values, 10 tolerance-seed pairs.")
    timing_diagnostic(v, jobs)
    return jobs
