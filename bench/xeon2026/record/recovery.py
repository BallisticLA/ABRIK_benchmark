#!/usr/bin/env python3
"""The four additional CurlCurl_3 timing configurations requested on Dec 29."""
from pathlib import Path
import os

import extra_cases as spec

# Measure each of the three 8192 points before the 16384 point.
POINTS = ((8, 1024), (16, 512), (32, 256), (16, 1024))
CASES = {f'recovered-cc3-b{b}-p{p}': (b,p) for b,p in POINTS}


def arguments(label, folder):
    b,p = CASES[label]
    return ['double', str(folder), spec.CC3, '6', '1', '1', str(b), str(p), '1', '0']


def memory():
    values = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, value = line.split(':',1)
        if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree','Committed_AS'):
            values[key+'_KiB']=int(value.split()[0])
    for line in Path('/proc/vmstat').read_text().splitlines():
        key,value = line.split()
        if key in ('pswpin','pswpout','oom_kill'):
            values[key]=int(value)
    return values


def main():
    import fcntl
    import subprocess
    import traceback
    import campaign as base
    import cluster_review

    tab = base.tab
    dest = base.OUT/'recovered'
    binary = base.BIN/spec.BREAK
    with (base.ROOT/'exclusive.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        tab.require((base.LOG/'continuation.exit').read_text().strip()=='0' and
                    'Finished extension. Failed stages: []' in (base.LOG/'continuation.log').read_text(),
                    'original extension not complete')
        cluster_review.verify(base.RECORD)
        tab.require(not dest.exists() and not (base.RECORD/'build-artifacts').exists(), 'existing outputs')
        tab.require(os.getenv('RANDLAPACK_GIT_COMMIT')==tab.RL and
                    all(os.environ.get(k)==v for k,v in tab.THREADS.items()),'thread or source environment')
        tab.check_source(base.RL)
        for name,folder in [('benchmark',base.REPO),('randlapack',base.RL),('binaries',base.BIN),
                            ('additional-binaries',base.BIN),('libraries',base.ROOT)]:
            subprocess.run(['sha256sum','--quiet','-c',base.SETUP/(name+'.sha256')],cwd=folder,check=True)
        tab.require(tab.sha(base.DATA/spec.CC3)==tab.MATRIX_SHA, 'CurlCurl_3 input')
        dest.mkdir()
        failed = []
        for label,(b,p) in CASES.items():
            try:
                folder = dest/label
                folder.mkdir()
                _,meta = tab.xeon_environment(binary)
                args = ['numactl','--interleave=all',str(binary),*arguments(label,folder)]
                before=memory()
                # A full-width even trace has two bases and two tall outputs.
                principal_kib = (2*b*p+b)*1219574*8//1024
                tab.require(before['MemAvailable_KiB']>principal_kib+64*2**20, 'insufficient available memory')
                meta.update(case=label, b=b, iterations=p, nominal=b*p, repeats=6, matrix=spec.CC3,
                            matrix_sha256=tab.MATRIX_SHA, script_sha256=tab.sha(Path(__file__)),
                            spec_sha256=tab.sha(Path(spec.__file__)), command=args,
                            memory_before=before,principal_kib=principal_kib)
                base.manifest(folder/'manifest.json',meta)
                job=base.execute(label,args,cwd=base.DATA)
                after=memory()
                path=base.one(folder,'*.csv')
                header,rows=tab.read(path)
                tab.require('# RANDLAPACK_GIT_COMMIT='+tab.RL in header and '# Input matrix: '+spec.CC3 in header
                            and '# ABRIK QR: Householder' in header, label+' header')
                tab.require(len(rows)==6 and list(rows[0])==['b_sz','num_matmuls',*spec.TIMERS], label+' rows')
                for r in rows:
                    tab.require(int(r['b_sz'])==b and int(r['num_matmuls'])==p and int(r['total_t'])>0
                                and int(r['total_t'])==sum(int(r[k]) for k in spec.TIMERS
                                    if k not in ('total_t','main_loop_t')),label+' component times')
                meta.update(finished_utc=base.now(),csv=path.name,csv_sha256=tab.sha(path),
                            time_sha256=job['time_sha256'],rows=len(rows),memory_after=after)
                base.manifest(folder/'manifest.json',meta)
                base.log(label,len(rows),'rows verified')
                base.log(label,'memory after',after)
            except Exception:
                failed.append(label)
                base.log('FAILED',label)
                traceback.print_exc()
        base.log('Finished recovery. Failed stages:',failed)
        return int(bool(failed))


if __name__=='__main__':
    raise SystemExit(main())
