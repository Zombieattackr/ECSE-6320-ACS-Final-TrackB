"""Check matched traces, model timing, complete grids and overlaps with the earlier study."""
from interactions import spec,OUT,jobs,seeds,defaults,save
from collections import defaultdict
from statistics import geometric_mean as gm,mean,stdev
from math import isclose
from pathlib import Path
import csv

def read(f):
    with f.open() as stream:yield from csv.DictReader(stream)
def analyze():
    groups=defaultdict(list)
    raw=0
    for name,(x,xs,y,ys,policies,work) in spec.items():
        data=list(read(OUT/(name+'.csv')))
        raw+=len(data)
        assert len(data)==sum(len(opts)+1 for _,_,_,_,opts in jobs(name))
        refs={}
        for r in data:
            w,p,seed=r['work'],r['policy'],int(r['seed'])
            key=(r['suite'],w,seed)
            assert int(r['accesses'])==int(r['local'])+int(r['remote'])==1000000
            assert int(r['migrations'])==2*int(r['promotions'])==2*int(r['demotions'])
            assert int(r['traffic_bytes'])==int(r['page_bytes'])*int(r['migrations'])
            assert isclose(float(r['time_ns']),114*int(r['local'])+int(r['remote_ns'])*int(r['remote'])+
                int(r['migrations'])*(float(r['fixed_ns'])+int(r['page_bytes'])/float(r['bandwidth'])))
            if p=='static':
                assert key not in refs and int(r['migrations'])==0
                refs[key]=r
                continue
            ref=refs[key]
            assert all(r[k]==ref[k] for k in ['trace_id','placement_id','slots','page_bytes','remote_ns','fixed_ns','bandwidth'])
            assert isclose(float(r['speedup']),float(ref['time_ns'])/float(r['time_ns']))
            assert all(float(r[k])==v for k,v in defaults[p].items() if k not in (x,y))
            groups[name,w,p,float(r[x]),float(r[y])].append(r)
        assert all(sorted(int(r['seed']) for r in groups[name,w,p,a,b])==list(seeds)
            for w in work for p in policies for a in xs for b in ys)
    summary={}
    for (name,w,p,a,b),rs in groups.items():
        x,_,y,*_=spec[name]
        vals=[float(r['speedup']) for r in rs]
        s=dict(experiment=name,work=w,policy=p,x=x,x_value=a,y=y,y_value=b,
               speedup=gm(vals),sd=stdev(vals),low=min(vals),high=max(vals),
               wins=sum(v>1 for v in vals))
        for k in ('time_ns','local_fraction','promotions','traffic_bytes','overhead_pct','p95_ns','p99_ns','unused','repaid'):
            s[k]=mean(float(r[k]) for r in rs)
        summary[name,w,p,a,b]=s
    save(OUT/'summary.csv',list(summary.values()))
    print(raw,'runs;',len(summary),'paired cells')
    return summary
if __name__=='__main__':
    summary=analyze()
    for name,(x,xs,y,ys,ps,work) in spec.items():
        for w in work:
            for p in ps:
                rows=[[summary[name,w,p,a,b]['speedup'] for a in xs] for b in ys]
                if (w in ['90-10','stable'] and name not in ['pages','latency']) or (name=='copy' and w=='changing'):
                    print(name,w,p)
                    for b,row in zip(ys,rows):print(b,*[round(v,3) for v in row])
                if name in ['pages','latency'] and w in ['stable','zipf','lines','changing']:
                    print(name,w,[(ys[col.index(max(col))],round(max(col),4)) for col in map(list,zip(*rows))])
