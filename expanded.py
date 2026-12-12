"""Balanced tuning and held-out sweeps. Original Milestone C config stays frozen."""
from campaign import config, cases, fast, placement, digest, generate, save, POLICIES, check
from dataclasses import replace, asdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import geometric_mean,mean,stdev
from itertools import product
from collections import defaultdict
import json,csv,sys

OUT=Path('results/expanded')
PROFILE=Path('configs/policies.json')
WORK=dict((k,c) for k,c,_ in cases('E2',config))
WINDOW=[10000,50000,100000,250000,500000]
THRESH=[1,2,4,8,16,32,64]
HORIZON=[50000,100000,200000,500000,1000000]
def grid(**kwargs):
    return [dict(zip(kwargs,vs)) for vs in product(*kwargs.values())]
TUNE={'threshold':grid(threshold=THRESH,window=WINDOW),
      'burst':grid(threshold=THRESH,window=WINDOW),
      'cost':grid(window=WINDOW,horizon=HORIZON),
      'adaptive':grid(window=WINDOW),
      'tpp':grid(epoch=[1000,5000,10000,25000,50000],lifetime=[2,5,10,20]),
      'oracle_min':grid(horizon=HORIZON),'oracle_lru':grid(horizon=HORIZON)}
def key(params):
    return ','.join(f'{k}={v}' for k,v in params.items()) or 'default'

def batch(job):
    suite,work,c,seed,options=job
    c=replace(c,seed=seed)
    base=generate(c);init=placement(c)
    trace=digest(base);placement_id=digest(init)
    rows=[]
    for p,params,label in [('static',{},'baseline')]+options:
        cfg=replace(c,**params)
        r,_=fast(cfg,p,base,init,cfg.requests)
        if p=='static': baseline=r['time_ns']
        rows.append(dict(suite=suite,work=work,setting=label,policy=p,**asdict(cfg),
            slots=cfg.slots,trace_id=trace,placement_id=placement_id,**r,speedup=baseline/r['time_ns']))
    return rows

def execute(name,jobs):
    with ThreadPoolExecutor(8) as pool:
        rows=[r for group in pool.map(batch,jobs) for r in group]
    save(OUT/(name+'.csv'),rows)
    print(name,len(rows),flush=True)
    return rows

def tune():
    opts=[(p,d,key(d)) for p,ds in TUNE.items() for d in ds]
    rows=execute('tuning',[('tuning',w,c,s,opts) for w,c in WORK.items() for s in range(101,106)])
    scores=defaultdict(list)
    for r in rows:
        scores[r['policy'],r['setting'],r['work']].append(r['speedup'])
    result=[];profile={}
    for p,params in TUNE.items():
        for d in params:
            stats={w:geometric_mean(scores[p,key(d),w]) for w in WORK}
            result.append(dict(policy=p,setting=key(d),score=geometric_mean(stats.values()),**stats))
        winner=max(result[-len(params):],key=lambda a:a['score'])
        profile[p]=next(d for d in params if key(d)==winner['setting'])
    save(OUT/'scores.csv',result)
    PROFILE.write_text(json.dumps(profile,indent=2)+'\n')
    print(profile,flush=True)

def specialists():
    with (OUT/'scores.csv').open() as f:
        scores=list(csv.DictReader(f))
    jobs=[]
    for w,c in WORK.items():
        options=[]
        for p,params in TUNE.items():
            best=max((r for r in scores if r['policy']==p),key=lambda r:float(r[w]))
            d=next(d for d in params if key(d)==best['setting'])
            options.append((p,d,key(d)))
        jobs.extend(('specialist',w,c,s,options) for s in range(201,206))
    execute('specialist',jobs)

def evaluate():
    specialists()
    profile=json.loads(PROFILE.read_text())
    opts=[(p,profile.get(p,{}),'tuned') for p in POLICIES if p!='static']
    seeds=range(201,206)
    execute('paired',[('paired',w,c,s,opts+[(p,{},'original') for p in TUNE])
                      for w,c in WORK.items() for s in seeds])
    for name in ['E4','E5','E6','E7','E8','locality','link']:
        jobs=[]
        for w,c in WORK.items():
            if name=='E8':
                if w not in ('stable','changing'): continue
                c=replace(c,hot_fraction=.1 if w=='stable' else .2,hot_probability=.9 if w=='stable' else .8)
                w='90-10' if w=='stable' else '80-20'
            if name=='locality' and w not in ('stable','changing'): continue
            for label,cfg,_ in cases(name,c):
                for s in seeds:
                    jobs.append((label,w,cfg,s,opts))
        execute(name,jobs)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    check()
    if 'evaluate' not in sys.argv: tune()
    if 'tune' not in sys.argv: evaluate()
