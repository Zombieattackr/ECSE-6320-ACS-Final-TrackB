from campaign import *
def diagnostic(job):
    n,seed=job
    c=replace(config,requests=n,seed=seed)
    base=generate(c)
    init=placement(c)
    rows=[];blocks=[]
    for p in ['static','adaptive','oracle_lru','oracle_min']:
        for h in sorted({50000,100000,200000,500000,n}) if p.startswith('oracle') else [100000]:
            if h>n: continue
            d=replace(c,horizon=h)
            row,parts=fast(d,p,base,init,50000)
            if p=='static': baseline=row['time_ns']
            key=dict(requests=n,seed=seed,policy=p,horizon=h,trace_id=digest(base),placement_id=digest(init))
            rows.append(key|row|dict(speedup=baseline/row['time_ns']))
            blocks.extend(key|part for part in parts)
    return rows,blocks
if __name__=='__main__':
    rows=[];blocks=[]
    with ThreadPoolExecutor(7) as pool:
        for r,b in pool.map(diagnostic,[(200000,91),(200000,92)]+[(1000000,i) for i in range(1,6)]):
            rows.extend(r);blocks.extend(b)
    save(root/'diagnostic.csv',rows)
    save(root/'blocks.csv',blocks)
    for n in [200000,1000000]:
        for p,h in dict.fromkeys((r['policy'],r['horizon']) for r in rows if r['requests']==n):
            s=[r for r in rows if (r['requests'],r['policy'],r['horizon'])==(n,p,h)]
            print(n,p,h,*[round(mean(r[k] for r in s),4) for k in ['speedup','local_fraction','promotions','time_ns']])
