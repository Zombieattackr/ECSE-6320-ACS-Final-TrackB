"""Serialized two-tier memory model. All internal times are integer ps."""
from collections import Counter, OrderedDict
from dataclasses import dataclass, asdict
from heapq import heapify, heappush, heappop
from math import ceil
from hashlib import sha256
import numpy as np

POLICIES = "static immediate threshold cost oracle_lru oracle_min tpp burst adaptive ideal".split()

@dataclass(frozen=True)
class Config:
    requests: int = 1_000_000
    seed: int = 1
    base_pages: int = 65536
    page_bytes: int = 4096
    capacity: float = .25
    local_ns: float = 114
    remote_ns: float = 271
    bandwidth: float = 16
    fixed_ns: float = 1000
    workload: str = "hot"
    hot_fraction: float = .1
    hot_probability: float = .9
    phase_length: int = 0
    overlap: float = 0
    stride_bytes: int = 4096
    skew: float = 1.1
    burst_length: int = 12
    background: int = 64
    window: int = 100000
    horizon: int = 100000
    threshold: int = 8
    short: int = 1000
    minimum: int = 3
    factor: float = 5
    epoch: int = 10000
    lifetime: int = 10

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name == 'workload':
                continue
            if not np.isfinite(value) or value < 0 or (
                    type(self).__annotations__[name] is int and type(value) is not int):
                raise ValueError(name)
        if min(self.requests,self.base_pages,self.local_ns,self.remote_ns,self.bandwidth,
               self.window,self.horizon,self.threshold,self.short,self.minimum,self.epoch,
               self.lifetime,self.burst_length,self.stride_bytes,self.page_bytes) <= 0:
            raise ValueError("sizes, intervals, latency and bandwidth must be positive")
        if (self.page_bytes % 4096 or self.base_pages % (self.page_bytes//4096)
                or self.stride_bytes % 64 or self.remote_ns < self.local_ns):
            raise ValueError("invalid granularity, stride or latency order")
        if max(self.capacity,self.hot_probability,self.overlap)>1 or not 0<self.hot_fraction<1:
            raise ValueError("invalid fraction")
        if self.workload not in ('uniform','hot','sequential','zipf','bursty','reuse'):
            raise ValueError(self.workload)

    @property
    def pages(self):
        return self.base_pages // (self.page_bytes//4096)

    @property
    def slots(self):
        return int(self.pages*self.capacity)

def generate(c):
    rng = np.random.default_rng([c.seed, 0])
    n, m = c.requests, c.base_pages
    if c.workload == 'uniform':
        return rng.integers(m,size=n)
    if c.workload == 'reuse':
        return np.zeros(n,dtype=np.int64)
    if c.workload == 'sequential':
        return (np.arange(n,dtype=np.int64)*c.stride_bytes//4096)%m
    if c.workload == 'zipf':
        weights = np.arange(1,m+1,dtype=float)**(-c.skew)
        return rng.choice(rng.permutation(m),n,p=weights/weights.sum())
    if c.workload == 'bursty':
        out = rng.integers(m,size=n)
        for start in range(0,n,c.burst_length+c.background):
            out[start:start+c.burst_length] = rng.integers(m)
        return out
    h = max(1,int(m*c.hot_fraction))
    keep = round(h*c.overlap)
    if h>=m or (0<c.phase_length<n and h-keep>m-h):
        raise ValueError("infeasible hot set or phase overlap")
    order = rng.permutation(m)
    out = np.empty(n,dtype=np.int64)
    step = c.phase_length or n
    for start in range(0,n,step):
        if start:
            old, cold = rng.permutation(order[:h]), rng.permutation(order[h:])
            order = np.concatenate((old[:keep],cold[:h-keep],old[keep:],cold[h-keep:]))
        size = min(step,n-start)
        hot = rng.random(size)<c.hot_probability
        out[start:start+size] = order[np.where(hot,rng.integers(h,size=size),
                                               rng.integers(h,m,size=size))]
    return out

def digest(ids):
    return sha256(np.asarray(ids,dtype='<i8').tobytes()).hexdigest()[:16]

def percentile(hist, p):
    rank = (sum(hist.values())*p+99)//100
    for t,count in sorted(hist.items()):
        rank -= count
        if rank<=0:
            return t/1000
    raise ValueError("empty histogram")

class Stats:
    def __init__(self):
        self.hist, self.service = Counter(), Counter()
        self.local = self.up = self.down = self.unused = self.repaid = self.censored = 0

    def row(self,c,copy):
        n = sum(self.hist.values())
        time = sum(t*k for t,k in self.hist.items())
        moves = self.up+self.down
        assert time == sum(t*k for t,k in self.service.items()) + moves*copy
        r = dict(accesses=n,local=self.local,remote=n-self.local,local_fraction=self.local/n,
                 remote_fraction=1-self.local/n,promotions=self.up,demotions=self.down,
                 migrations=moves,traffic_bytes=moves*c.page_bytes,migration_ns=moves*copy/1000,
                 overhead_pct=100*moves*copy/time,time_ns=time/1000,throughput=n*1e12/time,
                 mean_ns=time/1000/n,max_ns=max(self.hist)/1000,unused=self.unused,
                 repaid=self.repaid,censored=self.censored,
                 repayment_fraction=self.repaid/self.up if self.up else '',
                 unused_fraction=self.unused/self.up if self.up else '')
        for prefix,h in [('',self.hist),('service_',self.service)]:
            for p in (50,90,95,99):
                r[f'{prefix}p{p}_ns'] = percentile(h,p)
        return r

def run(c, policy, base=None, initial=None, events=None):
    if policy not in POLICIES or (policy=='burst' and c.short>=c.window):
        raise ValueError("unknown policy or invalid burst window")
    base = generate(c) if base is None else np.asarray(base)
    if (base.shape!=(c.requests,) or base.dtype.kind not in 'iu' or
            base.min()<0 or base.max()>=c.base_pages):
        raise ValueError("bad trace")
    trace = (base//(c.page_bytes//4096)).tolist()
    if initial is None:
        initial = np.random.default_rng([c.seed,1]).permutation(c.pages)[:c.slots].tolist()
    initial = list(initial)
    local = OrderedDict.fromkeys(initial)
    if len(local)!=len(initial) or len(local)>c.slots or any(p<0 or p>=c.pages for p in local):
        raise ValueError("bad placement")
    lo,hi = round(c.local_ns*1000),round(c.remote_ns*1000)
    gap = hi-lo
    copy = round(1000*(c.fixed_ns+c.page_bytes/c.bandwidth))
    w,H = c.window,c.horizon
    counts,short = [0]*c.pages,[0]*c.pages
    active = 0
    epochs = {}
    episodes = {}
    phases = []
    oracle = policy.startswith('oracle')
    best = policy=='oracle_min'
    history = policy in ('cost','threshold','adaptive','burst')
    future = [0]*c.pages
    if oracle:
        for p in trace[:H]:
            future[p]+=1
    heap = []
    def rebuild():
        heap[:] = [(future[p],p) for p in local]
        heapify(heap)
    if best:
        rebuild()

    def finish(page, censored):
        if page in episodes:
            origin,hits = episodes.pop(page)
            origin.unused += hits==0
            origin.repaid += hits*gap>=copy
            origin.censored += censored

    period = c.phase_length if c.workload=='hot' and c.phase_length else len(trace)
    for i,p in enumerate(trace):
        if i%period==0:
            s = Stats()
            phases.append(s)
        if oracle:
            future[p]-=1
            if best and p in local:
                heappush(heap,(future[p],p))
            if i+H<len(trace):
                q = trace[i+H]
                future[q]+=1
                if best and q in local:
                    heappush(heap,(future[q],q))
            if best and len(heap)>4*len(local)+64:
                rebuild()
        hit = p in local or policy=='ideal'
        if history:
            if i>=w:
                q = trace[i-w]
                counts[q]-=1
                active -= counts[q]==0 and q in local
            active += counts[p]==0 and hit
            counts[p]+=1
        if policy=='burst':
            short[p]+=1
            if i>=c.short:
                short[trace[i-c.short]]-=1
        service = lo if hit else hi
        cost = service
        promote = False
        victim = None
        if hit:
            s.local+=1
            if policy!='ideal':
                local.move_to_end(p)
            if p in episodes:
                episodes[p][1]+=1
        elif c.slots and policy!='static':
            if len(local)==c.slots:
                if best:
                    while heap[0][1] not in local or future[heap[0][1]]!=heap[0][0]:
                        heappop(heap)
                    victim = heap[0][1]
                else:
                    victim = next(iter(local))
            charge = copy*(1+(victim is not None))
            if policy in ('threshold','immediate','burst'):
                promote = policy=='immediate' or counts[p]>=c.threshold
                if policy=='burst' and not promote and short[p]>=c.minimum:
                    prior = min(w,i+1)-c.short
                    promote = prior<=0 or short[p]*prior>c.factor*(counts[p]-short[p])*c.short
            elif policy=='adaptive':
                promote = counts[p]>=ceil(2+30*(active/c.slots)**3)
            elif policy=='tpp':
                now = i//c.epoch
                age = now-epochs.get(p,now-c.lifetime-1)
                if age>c.lifetime:
                    epochs[p]=now
                else:
                    promote = age>0
            elif oracle:
                promote = (future[p]-(future[victim] if victim is not None else 0))*gap>charge
            elif policy=='cost':
                diff = counts[p]-(counts[victim] if victim is not None else 0)
                promote = diff*gap*H>charge*w
            if promote:
                if victim is not None:
                    del local[victim]
                    finish(victim,False)
                    active -= counts[victim]>0
                    epochs.pop(victim,None)
                    s.down+=1
                local[p]=None
                active += counts[p]>0
                if best:
                    heappush(heap,(future[p],p))
                episodes[p]=[s,0]
                s.up+=1
                cost+=charge
        s.service[service]+=1
        s.hist[cost]+=1
        if events is not None:
            events.append(dict(index=i,page=p,local=hit,promote=promote,
                               evicted=victim if promote else None,latency_ns=cost/1000))
    for p in list(episodes):
        finish(p,True)
    total = Stats()
    for s in phases:
        total.hist.update(s.hist)
        total.service.update(s.service)
        for field in ('local','up','down','unused','repaid','censored'):
            setattr(total,field,getattr(total,field)+getattr(s,field))
    assert len(local)==len(initial)+total.up-total.down<=c.slots
    meta = dict(policy=policy,trace_id=digest(base),placement_id=digest(initial),
                slots=c.slots,copy_ns=copy/1000)
    return meta|total.row(c,copy), [dict(phase=j,**s.row(c,copy)) for j,s in enumerate(phases)]
