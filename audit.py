"""Validate campaign completeness, accounting, paired traces and diagnostic controls."""
from pathlib import Path
import csv
from collections import defaultdict
from xml.etree import ElementTree
from math import isclose
from study import cases,Config,POLICIES

root=Path('results/full')
def read(path):
    with path.open(encoding='utf8') as f:
        yield from csv.DictReader(f)

def audit():
    total=0
    for name in 'E2 E3 E4 E5 E6 E7 E8 horizon locality link'.split():
        path=root/name
        keys={}
        grouped=defaultdict(dict)
        for r in read(path/'raw.csv'):
            key=r['case'],r['seed'],r['policy']
            assert key not in keys
            keys[key]=r
            grouped[key[:2]][key[2]]=r
            n=int(r['accesses'])
            assert n==1000000==int(r['local'])+int(r['remote'])
            assert int(r['migrations'])==2*int(r['promotions'])==2*int(r['demotions'])
            assert int(r['traffic_bytes'])==int(r['migrations'])*int(r['page_bytes'])
            assert isclose(float(r['time_ns']),int(r['local'])*float(r['local_ns'])+
                    int(r['remote'])*float(r['remote_ns'])+int(r['migrations'])*float(r['copy_ns']))
            assert float(r['p50_ns'])<=float(r['p90_ns'])<=float(r['p95_ns'])<=float(r['p99_ns'])<=float(r['max_ns'])
        expected={'E3':['static','threshold','burst'],'horizon':['static','cost','oracle_lru','oracle_min']}.get(name,POLICIES)
        assert set(grouped)=={(label,str(seed)) for label,_,_ in cases(name,Config())
                              for seed in (range(101,106) if name=='E3' else range(1,6))}
        for g in grouped.values():
            assert set(g)==set(expected)
            assert len({(r['trace_id'],r['placement_id']) for r in g.values()})==1
            for r in g.values():
                assert isclose(float(r['speedup']),float(g['static']['time_ns'])/float(r['time_ns']))
        sums=defaultdict(float)
        for r in read(path/'phases.csv'):
            sums[r['case'],r['seed'],r['policy']]+=float(r['time_ns'])
        assert all(sums[k]==float(r['time_ns']) for k,r in keys.items())
        total+=len(keys)
    assert total==5655
    diag=list(read(root/'diagnostic.csv'))
    for path in [root/'E2/raw.csv',Path('results/pilot/raw.csv')]:
        for r in read(path):
            if r['case']=='stable' and r['policy'] in ('static','adaptive','oracle_lru','oracle_min'):
                d,=[x for x in diag if all(x[k]==r[k] for k in ['requests','policy','seed','horizon'])]
                assert all(r[k]==d[k] for k in ('trace_id','placement_id','time_ns','promotions','local'))
    for seed in ('1','2','3','4','5','91','92'):
        times={(r['policy'],r['horizon']):float(r['time_ns']) for r in diag if r['seed']==seed}
        assert times['oracle_min','200000']<times['adaptive','100000']<times['oracle_min','100000']
    for p in root.rglob('*.svg'):
        ElementTree.parse(p)
    print(total,'runs verified. Horizon reversal confirmed on all seven paired seeds.')
if __name__=='__main__':
    audit()
