#!/usr/bin/env python3
"""One serial diagnosis of the failed full-width RSVD calls. Leaves the original record intact."""
import fcntl
import shlex
import subprocess
from pathlib import Path
import campaign as c
import cluster_review as review

tab=c.tab


def diagnose():
    rechecked=review.verify(c.RECORD)
    seeds=[str(r['run']) for r in rechecked['failures']]
    build=c.SETUP/'build'
    folder=c.RECORD/'review'/'diagnostic'
    folder.mkdir()
    source=c.RECORD/'scripts'/'rsvd-diagnostic.cc'
    exe=folder/'rsvd-diagnostic'
    flags={}
    for row in (build/'ABRIK_speed_comparisons.flags.make').read_text().splitlines():
        if row.startswith('CXX_'):
            key,value=row.split(' = ',1)
            flags[key]=shlex.split(value)
    link=shlex.split((build/'ABRIK_speed_comparisons.link.txt').read_text())
    libs=link[link.index('-o')+2:]
    compile=[link[0],*flags['CXX_DEFINES'],*flags['CXX_INCLUDES'],*flags['CXX_FLAGS'],
             str(source),'-o',str(exe),*libs]
    tab.require(libs[0].startswith('-Wl,-rpath,') and '-lmkl_gnu_thread' in libs,'link flags')
    with (folder/'build.log').open('x') as output:
        print(shlex.join(compile),file=output,flush=True)
        subprocess.run(compile,stdout=output,stderr=subprocess.STDOUT,check=True)
    matrix='ABRIK_test_wishart_10k.bin'
    digest=tab.sha(c.DATA/matrix)
    tab.require(digest=='813d9c834d312e7b2155bde3c3c276b08a5d25f39617679b2584062fbc7d603d','input')
    csv=folder/'replay.csv'
    cmd=['numactl','--interleave=all',str(exe),matrix,str(csv),*seeds]
    _,meta=tab.xeon_environment(exe)
    meta.update(purpose='Diagnostic only. Do not replace speed rows.',matrix=matrix,matrix_sha256=digest,
                compile=compile,source_sha256=tab.sha(source),command=cmd,seeds=list(map(int,seeds)))
    c.manifest(folder/'manifest.json',meta)
    c.execute('diagnostic-rsvd',cmd,c.DATA)
    h,rows=tab.read(csv)
    tab.require([r['run'] for r in rows]==seeds,'missing replay')
    meta.update(csv_sha256=tab.sha(csv),finished_utc=c.now())
    c.manifest(folder/'manifest.json',meta)
    print(csv.read_text(),flush=True)


if __name__=='__main__':
    with (c.ROOT/'exclusive.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        tab.check_source(c.RL)
        diagnose()
