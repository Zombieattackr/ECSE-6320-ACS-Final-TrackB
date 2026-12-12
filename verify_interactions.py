"""Match all repeated baseline settings with the prior expanded campaign."""
from analyze_interactions import read,OUT,spec,defaults
from pathlib import Path
from collections import Counter
previous=Path('results/expanded')
fields='trace_id placement_id time_ns local promotions traffic_bytes p99_ns'.split()
def outcome(r):return tuple(r[f] for f in fields)
matched=Counter()
for name in spec:
    old={'history':'E8','forecast':'E8','capacity':'E4','pages':'E7','latency':'E5','copy':'E6'}[name]
    keys={'E8':['phase_length'],'E4':['capacity'],'E7':['page_bytes'],'E5':['remote_ns'],'E6':['bandwidth','fixed_ns']}[old]
    def key(r):return tuple(r[k] for k in ['work','policy','seed']+keys)
    db={key(r):outcome(r) for r in read(previous/(old+'.csv'))}
    for r in read(OUT/(name+'.csv')):
        if r['policy']=='static' or key(r) not in db: continue
        if name=='capacity' and float(r['hot_fraction'])!=.1:continue
        if any(float(r[k])!=v for k,v in defaults[r['policy']].items()):continue
        assert outcome(r)==db[key(r)],(name,key(r))
        matched[name]+=1
    assert matched[name]>0
print(sum(matched.values()),'matched prior runs',matched)
