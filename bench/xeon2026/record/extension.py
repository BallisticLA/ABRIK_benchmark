#!/usr/bin/env python3
"""Second, serial part of the ABRIK campaign, on the same host after measure.exit."""
import fcntl
import math
import os
from pathlib import Path
import subprocess
import sys
import traceback

import campaign as base
import extra_cases as spec

tab = base.tab
ROOT = base.OUT / 'additional'


def check_written(label, file):
    exe, matrix, params = spec.CASES[label]
    headers, rows = tab.read(file)
    tab.require('# Input matrix: '+matrix in headers, label+' input')
    if exe == spec.SPECTRUM:
        values = [float(r['sigma']) for r in rows]
        tab.require(len(values)==params[0] and all(0<=s<math.inf for s in values) and
                    values==sorted(values,reverse=True), 'spectrum')
    else:
        tab.require('# RANDLAPACK_GIT_COMMIT='+tab.RL in headers, label+' pin')
        if exe == spec.BREAK:
            reps, _, n, b = params[:4]
            grid = [(b, i) for i in params[4:4+n] for _ in range(reps)]
            tab.require([(int(r['b_sz']), int(r['num_matmuls'])) for r in rows]==grid, label+' grid')
            tab.require(all(int(r['total_t'])>0 and len(r)==15 for r in rows), label+' times')
        else:
            for seed in range(5):
                trace = [r for r in rows if int(r['run'])==seed and r['mode']=='sweep']
                steps = [int(r['krylov_iters']) for r in trace]
                tab.require(steps and steps==list(range(16,steps[-1]+1,16)), label+' sweep')
                tab.require(trace[-1]['status']=='converged', label+' tolerance')
            tab.require(sum(r['mode']=='adaptive' for r in rows)==5 and
                        all(0<float(r['residual'])<math.inf and r['status'] in ('running','converged')
                            for r in rows), label+' status')
    return len(rows)


def run_case(label):
    binary, matrix, _ = spec.CASES[label]
    exe = base.BIN / binary
    dir = ROOT/label
    dir.mkdir()
    _, meta = tab.xeon_environment(exe)
    cmd = ['numactl','--interleave=all',str(exe),*spec.arguments(label,dir)]
    meta.update(case=label, matrix=matrix, matrix_sha256=tab.sha(base.DATA/matrix),
                script_sha256=tab.sha(Path(__file__)), spec_sha256=tab.sha(Path(spec.__file__)),
                command=cmd)
    base.manifest(dir/'manifest.json', meta)
    job = base.execute(label, cmd, cwd=base.DATA)
    csv = base.one(dir,'*.csv')
    count = check_written(label, csv)
    meta.update(finished_utc=base.now(),csv=csv.name,csv_sha256=tab.sha(csv),
                time_sha256=job['time_sha256'], rows=count)
    base.manifest(dir/'manifest.json', meta)
    base.log(label, count, 'rows verified')


def main():
    with (base.ROOT/'exclusive.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        tab.check_source(base.RL)
        if (base.LOG/'measure.exit').read_text().strip()!='0':
            import cluster_review
            cluster_review.verify(base.RECORD)
        tab.require(all(os.environ.get(k)==v for k,v in tab.THREADS.items()), 'thread setup')
        tab.require(os.getenv('RANDLAPACK_GIT_COMMIT')==tab.RL, 'commit')
        for name, folder in [('inputs',base.DATA), ('binaries',base.BIN), ('additional-binaries',base.BIN),
                             ('benchmark',base.REPO), ('randlapack',base.RL)]:
            subprocess.run(['sha256sum','-c',base.SETUP/(name+'.sha256')],cwd=folder,check=True)
        selected = sys.argv[1:] or list(spec.CASES)
        tab.require(set(selected)<=set(spec.CASES) and len(selected)==len(set(selected)), 'unknown/duplicate case')
        ROOT.mkdir(exist_ok=True)
        tab.require(not any((ROOT/label).exists() for label in selected), 'output already exists')
        failures = []
        for label in selected:
            try:
                run_case(label)
            except Exception:
                base.log('FAILED',label)
                traceback.print_exc()
                failures.append(label)
        base.log('Finished extension. Failed stages:',failures)
        return int(bool(failures))


if __name__=='__main__':
    sys.exit(main())
