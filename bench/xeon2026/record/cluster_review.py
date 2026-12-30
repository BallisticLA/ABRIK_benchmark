#!/usr/bin/env python3
"""Accept only the documented full-width RSVD exception, without changing the raw record."""
import json
import math
import sys
from collections import Counter
from pathlib import Path

POINT = ('RSVD', 32, 20000)
REPO = Path(__file__).resolve().parents[2]/'ABRIK_benchmark'
if (REPO/'bench').is_dir():
    sys.path.insert(0, str(REPO/'bench'))
import matvecs as mv
import table3 as tab

require=tab.require


def all_points(rows):
    expected={}
    for run in range(5):
        for method,block in [('ABRIK',b) for b in (4,8,16,32)]+[('Spectra',0),('RSVD',32)]:
            nominal=block if method=='ABRIK' else 4
            while True:
                expected[(method,block,nominal,run)]=True
                if nominal==20000:
                    break
                nominal=min(20000,nominal*2)
    expected['GESDD',0,0,0]=True
    require(len(rows)==391 and set(expected)==set(rows),'clustered grid')
    failures=[]
    for key,(count,err,us,rank,status) in sorted(rows.items()):
        method,b,p,seed=key
        require(us>0, f'nonpositive time {key}')
        if status=='failed':
            require(key[:3]==POINT and rank==0 and err==math.inf and count==39984,
                    f'Unexpected failure signature {key}: {rows[key]}')
            failures.append(dict(run=seed,nominal=p,actual=count,elapsed_us=us,k_res=rank,
                                 residual='inf',status=status))
            continue
        require(math.isfinite(err) and err>0 and 0<rank<=10, f'Bad value {key}')
        if p>=32 or method in ('Spectra','GESDD'):
            require(rank==10, f'Rank {key}')
        if method=='ABRIK':
            require(status=='budget' or p==20000 and status in ('saturated','norm_converged'),
                    f'Unexpected stop {key}')
            allowed = {p+b} if p!=20000 else ({20016} if b==32 else {20000,20000+b})
            require(count in allowed, f'BK count {key}')
        else:
            require(status=='done', f'Unexpected status {key}')
            if method=='RSVD':
                require(count==2*p, f'RSVD successful count {key}')
            if method=='Spectra':
                require(count>10 and (count-10)%2==0, f'Spectra recovery {key}')
    require(1<=len(failures)<=5, 'No full-width failures to review')
    return failures


def audit(record):
    folder=record/'results/paper-speed/clustered'
    raw,=folder.glob('*_ABRIK_speed_comparisons.csv')
    initial=json.loads((folder/'manifest.json').read_text())
    log=record/'logs'
    timefile=log/'speed-clustered.time'
    job=json.loads((log/'speed-clustered.json').read_text())
    require((log/'measure.exit').read_text().strip()=='1' and job['returncode']==1,
            'Unexpected wrapper exit')
    report=(log/'measure.log').read_text()
    require("Finished campaign. Failed stages: ['clustered']" in report and
            report.count(' exit 0 seconds ')==8 and report.count(' exit 1 seconds ')==1,
            'Unexpected failed stages')
    require(job['time_sha256']==tab.sha(timefile) and 'Exit status: 1' in timefile.read_text(),
            'Clustered wrapper timing')
    require(initial['case']=='clustered' and initial['source_commit']==tab.RL and
            initial['randblas_commit']==tab.RB and initial['script_sha256']==tab.sha(Path(mv.__file__)) and
            initial['patch_sha256']==tab.sha(mv.PATCH) and 'csv_sha256' not in initial and
            'finished_utc' not in initial,'Unexpected starting manifest')
    binary_log=(folder/'run.log').read_text()
    require('TOTAL BENCHMARK TIME:' in binary_log and binary_log.rstrip().endswith('/'+raw.name),
            'Incomplete native execution')
    data=mv.read(raw)
    failures=all_points(data)
    msg=f"inspect {(*POINT, failures[0]['run'])} (failed)"
    try:
        mv.check_case(raw,'clustered')
    except ValueError as exc:
        require(str(exc).endswith(msg), 'Different strict checker rejection: '+str(exc))
    else:
        raise ValueError('Expected original strict checker to flag failed solves')
    require(msg in (log/'speed-clustered.err').read_text(), 'Unexpected stderr')
    return dict(case='clustered',disposition='Completed grid with solver failures. Original strict checker rejected it.',
                runner_exit=job['returncode'],runner_finished_utc=job['finished_utc'],rows=len(data),
                statuses=dict(Counter(r[-1] for r in data.values())),failures=failures,
                csv=raw.name,csv_sha256=tab.sha(raw),initial_manifest_sha256=tab.sha(folder/'manifest.json'),
                native_log_sha256=tab.sha(folder/'run.log'),stderr_sha256=tab.sha(log/'speed-clustered.err'),
                review_script_sha256=tab.sha(Path(__file__)))


def verify(record):
    recorded=json.loads((record/'review/clustered.json').read_text())
    require(audit(record)==recorded,'Separate cluster audit and raw record differ')
    return recorded


if __name__=='__main__':
    action=sys.argv[1]
    record=Path(__file__).resolve().parents[1]
    if action=='record':
        review=audit(record)
        (record/'review').mkdir(exist_ok=True)
        with (record/'review/clustered.json').open('x') as stream:
            stream.write(json.dumps(review,indent=2)+chr(10))
    elif action=='verify':
        review=verify(record)
    else:
        raise ValueError('Use record or verify')
    print('Original strict rejection confirmed. Full grid:',review['rows'],'Exception seeds:',
          [r['run'] for r in review['failures']])
