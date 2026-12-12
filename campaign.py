"""Run the fixed full study grids with the accelerated, cross-checked replay kernel."""
from study import *
from simulator import Stats,digest
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import ctypes as ct

import sys
library=Path(__file__).with_name('replay.dll' if sys.platform=='win32' else 'replay.so')
dll=ct.CDLL(str(library.resolve()))
dll.replay.argtypes=[ct.c_void_p]*4
dll.replay.restype=None
root=Path('results/full')
config=Config(**json.loads(Path('configs/default.json').read_text()))
assert POLICIES=='static immediate threshold cost oracle_lru oracle_min tpp burst adaptive ideal'.split()

def fast(c,p,base,init,period):
    t=np.ascontiguousarray(base//(c.page_bytes//4096),dtype=np.int32)
    assert len(t)==c.requests and min(t.shape)>0 and t.min()>=0 and t.max()<c.pages
    assert len(init)==c.slots and init.dtype==np.int32 and init.flags.c_contiguous
    lo,hi=round(c.local_ns*1000),round(c.remote_ns*1000)
    copy=round(1000*(c.fixed_ns+c.page_bytes/c.bandwidth))
    assert int(c.factor)==c.factor
    params=np.array([len(t),c.pages,c.slots,POLICIES.index(p),c.window,c.horizon,c.short,
                     period,hi-lo,copy,c.threshold,c.epoch,c.lifetime,c.minimum,c.factor],dtype=np.int64)
    mat=np.zeros(((len(t)+period-1)//period,5),dtype=np.int64)
    dll.replay(t.ctypes.data,init.ctypes.data,params.ctypes.data,mat.ctypes.data)
    def row(vec,n):
        s=Stats()
        s.local,s.up,s.unused,s.repaid,s.censored=map(int,vec)
        s.down=s.up
        for latency,count in [(lo,s.local),(hi,n-s.local-s.up),(hi+2*copy,s.up)]:
            if count: s.hist[latency]+=count
        s.service[lo]+=s.local
        s.service[hi]+=n-s.local
        assert 0<=s.local<=n-s.up and 0<=s.repaid<=s.up
        return s.row(c,copy)
    return row(mat.sum(axis=0),len(t)),[dict(phase=j,**row(v,min(period,len(t)-j*period))) for j,v in enumerate(mat)]

def placement(c):
    return np.random.default_rng([c.seed,1]).permutation(c.pages)[:c.slots].astype(np.int32)

def check():
    for kind in ['hot','uniform','bursty','zipf','sequential']:
        c=replace(config,base_pages=512,requests=15003,phase_length=3000,workload=kind,
                  horizon=1100,window=1200,short=60,epoch=100,bandwidth=32,fixed_ns=100)
        base=generate(c)
        for p in POLICIES:
            r,ph=fast(c,p,base,placement(c),3000 if kind=='hot' else c.requests)
            ref,parts=run(c,p,base)
            assert all(ref[k]==v for k,v in r.items()) and ph==parts,(p,kind)
    print('50 cross-checks passed',flush=True)

def task(job):
    label,c,seed,policies=job
    c=replace(c,seed=seed)
    base=generate(c)
    init=placement(c)
    period=c.phase_length if c.workload=='hot' and c.phase_length else c.requests
    prefix=dict(case=label,**asdict(c),trace_id=digest(base),placement_id=digest(init),
                slots=c.slots,copy_ns=round(1000*(c.fixed_ns+c.page_bytes/c.bandwidth))/1000)
    rows,phases=[],[]
    for p in policies:
        row,parts=fast(c,p,base,init,period)
        if p=='static': baseline=row['time_ns']
        rows.append(prefix|dict(policy=p,speedup=baseline/row['time_ns'])|row)
        phases.extend(dict(case=label,seed=seed,policy=p,**part) for part in parts)
    return rows,phases

def suite(name,pool):
    policies={'E3':['static','threshold','burst'],'horizon':['static','cost','oracle_lru','oracle_min']}.get(name,POLICIES)
    seeds=range(101,106) if name=='E3' else range(1,6)
    jobs=[(label,c,seed,policies) for label,c,_ in cases(name,config) for seed in seeds]
    folder=root/name
    folder.mkdir(parents=True,exist_ok=True)
    rows,phases=[],[]
    for r,ph in pool.map(task,jobs):
        rows.extend(r);phases.extend(ph)
    save(folder/'raw.csv',rows)
    save(folder/'phases.csv',phases)
    summarize(folder)
    print(name,len(rows),flush=True)

if __name__=='__main__':
    check()
    with ThreadPoolExecutor(8) as pool:
        for suite_name in 'E2 horizon E3 E4 E5 E6 E7 E8 locality link'.split():
            suite(suite_name,pool)
