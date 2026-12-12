"""Six factorial follow-ups. Reuse static only for identical workload and hardware."""
from expanded import WORK, WINDOW, HORIZON, THRESH, PROFILE, batch, config, save, check
from pathlib import Path
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json

OUT=Path('results/interactions')
defaults=json.loads(PROFILE.read_text())
phase=[1000,10000,50000,100000,250000,500000,0]
sizes=[.05,.1,.2,.25,.4,.5]
shape={'90-10':config,'80-20':replace(config,hot_fraction=.2,hot_probability=.8)}
# x field, x values, y field, y values, policies, workload configurations
spec={
 'history':('window',WINDOW,'phase_length',phase,['threshold'],shape),
 'forecast':('horizon',HORIZON,'phase_length',phase,['cost','oracle_lru','oracle_min'],shape),
 'capacity':('capacity',[.05,.1,.2,.25,.4,.5,.75],'hot_fraction',sizes,['adaptive'],
             {k:WORK[k] for k in ('stable','changing')}),
 'pages':('page_bytes',[4096,16384,65536,2097152],'threshold',THRESH+[256,1024,4096,16384],['threshold'],WORK),
 'latency':('remote_ns',[150,200,271,300,500,800],'threshold',THRESH,['threshold'],WORK),
 'copy':('bandwidth',[2,4,8,16,32,64],'fixed_ns',[0,250,500,1000,2000,5000],['cost'],WORK)}
seeds=range(201,206)
def jobs(name):
    x,xs,y,ys,policies,work=spec[name]
    for w,c in work.items():
        groups={}
        for a,b in product(xs,ys):
            variables={x:a,y:b}
            base=replace(c,**{k:v for k,v in variables.items() if k not in ('threshold','window','horizon')})
            for p in policies:
                groups.setdefault(base,[]).append((p,defaults[p]|variables,f'{x}={a},{y}={b}'))
        for index,(base,options) in enumerate(groups.items()):
            for seed in seeds:
                yield f'{name}-{index}',w,base,seed,options
if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    check()
    with ThreadPoolExecutor(8) as pool:
        for name in spec:
            rows=[r for group in pool.map(batch,jobs(name)) for r in group]
            save(OUT/(name+'.csv'),rows)
            print(name,len(rows),flush=True)
