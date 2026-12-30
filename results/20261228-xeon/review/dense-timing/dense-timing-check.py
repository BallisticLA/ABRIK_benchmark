#!/usr/bin/env python3
"""Replay the beginning of one fixed-sketch breakdown as a timing diagnostic.

Linux only, launched manually after the full experimental queue has stopped.
The purpose is to observe per-process user and kernel CPU consumption. Samples
near each CSV flush are approximate, particularly for the shortest calls. Keep
this diagnostic separate from the nine repeats used for the paper.
"""
import csv
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

root = Path.home()/'campaign'
rec = root/'record'
logs = rec/'logs'
old = rec/'results/additional/breakdown-mat1'
out = rec/'review/dense-timing'
exe_name = 'ABRIK_runtime_breakdown'
matrix = 'ABRIK_test_mat1.bin'
iters = (2,4,8,16,32,64)


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(2**20), b''):
            h.update(b)
    return h.hexdigest()


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def task_counters():
    # Whole host. No per-user information is collected.
    keys = ('processes', 'ctxt')
    counts = {}
    with Path('/proc/stat').open() as f:
        for line in f:
            if line.startswith(keys):
                key, n = line.split()
                counts[key] = int(n)
                if len(counts)==2:
                    return [counts[k] for k in keys]
    raise RuntimeError('Missing task counters')


def observe(timer, writer, start):
    child = Path('/proc')/str(timer.pid)/'task'/str(timer.pid)/'children'
    pid, csv_file = None, None
    while timer.poll() is None:
        try:
            if pid is None:
                children = child.read_text().split()
                if not children:
                    time.sleep(.005)
                    continue
                require(len(children)==1, 'expected one child of GNU time')
                pid = int(children[0])
            proc = Path('/proc')/str(pid)
            if csv_file is None:
                csv_file = next(out.glob('*_ABRIK_runtime_breakdown.csv'),None)
            done = 0
            if csv_file is not None:
                done = sum(s[:1].isdigit() for s in csv_file.read_text().splitlines())
            before = time.monotonic()
            # Fields 14, 15, 20 and 24, counting from field 3 (state).
            vals = (proc/'stat').read_text().rsplit(')',1)[1].split()
            created, switched = task_counters()
            after = time.monotonic()
            writer.writerow([f'{before-start:.6f}',f'{after-before:.6f}',done,pid,
                             vals[11],vals[12],vals[17],vals[21],created,switched])
        except (FileNotFoundError, ProcessLookupError):
            break
        time.sleep(.050)


def run():
    require(os.uname().nodename=='xeon-node','unexpected host')
    require(subprocess.run(['pgrep','-x','ABRIK_.*|export_spectrum|rsvd-diagnostic'],
                           stdout=subprocess.DEVNULL).returncode==1, 'benchmark is active')
    require((logs/'continuation.exit').read_text().strip()=='0', 'queue unfinished')
    require((logs/'recovery.exit').read_text().strip()=='0', 'longer traces unfinished')
    require('Finished extension. Failed stages: []' in (logs/'continuation.log').read_text(), 'queue log')
    require(not (rec/'build-artifacts').exists(), 'finished archiving')
    original = json.loads((old/'manifest.json').read_text())
    cmd = original['command'][:6]+['9','1',str(len(iters)),'16',*map(str,iters),'1','0']
    require(cmd[:2]==['numactl','--interleave=all'] and Path(cmd[2]).name==exe_name and
            cmd[3:6]==['double',str(old),matrix], 'original command')
    require(original['command'][6:]==['9','1','8','16','2','4','8','16','32','64','128','256','1','0'],
            'expected original breakdown grid')
    cmd[4] = str(out)
    env = {k:os.environ.get(k) for k in original['thread_settings']}
    require(env==original['thread_settings'] and os.environ['RANDLAPACK_GIT_COMMIT']==original['source_commit'],
            'different environment')
    require(digest(Path(cmd[2]))==original['binary_sha256'] and
            digest(root/'data'/matrix)==original['matrix_sha256'], 'different build or input')
    out.mkdir()
    shutil.copyfile(__file__,out/'dense-timing-check.py')
    meta = dict(purpose='Independent timing diagnostic. Excluded from figures and paper summaries.',
                command=cmd, cwd=str(root/'data'), binary_sha256=original['binary_sha256'],
                matrix_sha256=original['matrix_sha256'], thread_settings=env, started_utc=utc(),
                clock_ticks_per_second=os.sysconf('SC_CLK_TCK'), page_bytes=os.sysconf('SC_PAGE_SIZE'),
                source_commit=original['source_commit'], initial_manifest_sha256=digest(old/'manifest.json'))
    path = out/'manifest.json'
    path.write_text(json.dumps(meta,indent=2)+'\n')
    start = time.monotonic()
    with (out/'stdout.log').open('x') as stdout, (out/'stderr.log').open('x') as stderr, \
            (out/'samples.csv').open('x',newline='') as samples:
        writer = csv.writer(samples,lineterminator='\n')
        writer.writerow(['seconds','read_duration_s','completed_rows','pid','user_ticks','system_ticks',
                         'threads_now','rss_pages','host_tasks_created','host_context_switches'])
        with subprocess.Popen(['/usr/bin/time','-v','-o',out/'time.txt',*cmd],
                              cwd=root/'data',stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr) as timer:
            observe(timer,writer,start)
        rc = timer.returncode
    meta.update(seconds=time.monotonic()-start,finished_utc=utc(),returncode=rc)
    require(rc==0 and not (out/'stderr.log').read_text().strip(), 'diagnostic command failed')
    result, = out.glob('*_ABRIK_runtime_breakdown.csv')
    rows = [s for s in result.read_text().splitlines() if s[:1].isdigit()]
    require(len(rows)==54 and all(s.startswith(f'16, {iters[i//9]}, ') for i,s in enumerate(rows)),
            'timing diagnostic grid')
    meta.update(csv=result.name,rows=len(rows),files={p.name:digest(p) for p in sorted(out.iterdir()) if p!=path})
    path.write_text(json.dumps(meta,indent=2)+'\n')
    print('Diagnostic only:',len(rows),'calls in',round(meta['seconds'],2),'s, exit',rc)


if __name__=='__main__':
    with (root/'exclusive.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run()
