#!/usr/bin/env python3
"""On the server in ~/campaign during this particular process only. Read-only observation."""
from pathlib import Path
import datetime,os,time
proc=Path('/proc/1110238')
assert proc.joinpath('comm').read_text().strip().startswith('ABRIK_speed')
csv,=Path("record/results/paper-speed/clustered").glob("*.csv")
clock=os.sysconf('SC_CLK_TCK')
print('PID', proc.name,'Clock ticks per process second:',clock)
print(csv)
def ticks(path):
 s=path.read_text().rsplit(')',1)[1].split()
 return int(s[11])+int(s[12])
def read():
 now=time.monotonic()
 print(datetime.datetime.now(datetime.timezone.utc).isoformat(),'latest completed row', csv.read_text().splitlines()[-1])
 usage=ticks(proc/'stat')
 task={}
 for f in (proc/'task').glob('*/stat'):
  try:task[f.parent.name]=ticks(f)
  except (FileNotFoundError,ProcessLookupError):pass
 return now,usage,task
a,u,t=read()
time.sleep(20)
b,v,z=read()
print('seconds real, process CPU, average cores:',b-a,(v-u)/clock,(v-u)/clock/(b-a))
print('worker counts at start and end including main thread:',len(t),len(z))
delta=sorted([(x,(z[x]-t[x])/clock) for x in t.keys()&z.keys() if z[x]>t[x]],key=lambda v:-v[1])
print('CPU seconds of active persistent threads:',delta)
