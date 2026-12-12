"""Paired experiment campaigns, CSV export and SVG charts."""
import argparse, csv, json
from dataclasses import asdict, replace
from pathlib import Path
from statistics import mean, stdev
from itertools import product
from xml.sax.saxutils import escape
from simulator import Config, POLICIES, generate, run

def cases(name,c):
    if name=='single':
        yield 'custom',c,None
    if name=='E1':
        for full in [False,True]:
            for hits in range(25):
                yield f'{"full" if full else "empty"}-{hits}',replace(c,requests=hits+1,
                    workload='reuse',base_pages=2,capacity=.5,page_bytes=4096),[1] if full else []
    if name in ('pilot','E2'):
        yield 'stable',replace(c,workload='hot',phase_length=0),None
        yield 'changing',replace(c,workload='hot',phase_length=50000),None
        yield 'uniform',replace(c,workload='uniform'),None
    if name=='E2':
        for kind in ('zipf','bursty','sequential'):
            yield kind,replace(c,workload=kind),None
        yield 'lines',replace(c,workload='sequential',stride_bytes=64),None
    grids = {
        'E3':dict(threshold=[1,2,4,8,16,32,64],window=[10000,50000,100000,250000,500000]),
        'E4':dict(capacity=[.05,.1,.25,.5,.75]),
        'E5':dict(remote_ns=[150,200,271,300,500,800]),
        'E6':dict(bandwidth=[2,4,8,16,32,64]),
        'E7':dict(page_bytes=[4096,16384,65536,2097152]),
        'E8':dict(phase_length=[0,1000,10000,50000,100000,250000,500000]),
        'locality':dict(hot_fraction=[.05,.1,.2,.3,.4,.5],hot_probability=[.6,.7,.8,.9,.95]),
        'horizon':dict(horizon=[50000,100000,200000,500000]),
        'link':dict(remote_ns=[150,200,271,500,800],bandwidth=[2,4,8,16,32,64])}
    if name=='E6':
        for v in (0,250,500,1000,2000,5000):
            yield f'fixed_ns={v}',replace(c,fixed_ns=v),None
    if name in grids:
        grid = grids[name]
        for values in product(*grid.values()):
            params = dict(zip(grid,values))
            yield ', '.join(f'{k}={v}' for k,v in params.items()),replace(c,**params),None

def save(path,rows):
    if not rows:
        return
    with path.open('w',newline='',encoding='utf8') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def chart(path,case,rows,cfg):
    height=152+34*len(rows)
    work=cfg['workload']
    if work=='hot':
        work=f"Hot set · {float(cfg['hot_probability']):.0%} on {float(cfg['hot_fraction']):.0%} · "+('stable' if cfg['phase_length']=='0' else 'phase '+cfg['phase_length'])
    elif work=='sequential':
        work+=' · stride '+cfg['stride_bytes']+' B'
    detail=f"{work} · {float(cfg['capacity']):.0%} local · {cfg['page_bytes']} B · {cfg['remote_ns']} ns remote"
    scale=425/max(1.1,max(r['mean_speedup'] for r in rows))
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="850" height="{height}">',
         '<rect width="100%" height="100%" fill="#f6f8fb"/>',
         '<g font-family="Segoe UI, sans-serif" fill="#132e48">',
         f'<text x="22" y="32" font-weight="bold" font-size="20">Policy speedup vs. static · {escape(case)}</text>',
         f'<text x="22" y="58">{escape(detail)}</text>',
         f'<text x="22" y="83">Arithmetic mean · {rows[0]["seeds"]} seed(s) · {cfg["requests"]} requests · {cfg.get("profile","original")} settings</text>']
    for j,r in enumerate(rows):
        y=112+j*34
        v=r['mean_speedup']
        color='#187765' if v>=1 else '#be542f'
        svg.extend([f'<text x="22" y="{y+16}">{r["policy"]}</text>',
                    f'<rect x="165" y="{y}" height="20" width="{scale*v}" fill="{color}"/>',
                    f'<text x="610" y="{y+16}">{v:.3f}×</text>'])
    svg.append(f'<path d="M{165+scale},104 V{height-40}" stroke="#142c46" stroke-dasharray="4 3"/>')
    svg.append(f'<text x="22" y="{height-12}" font-size="13">Dashed line = static (1×). Ideal assumes unlimited local memory.</text></g></svg>')
    path.write_text('\n'.join(svg),encoding='utf8')

def summarize(folder):
    with (folder/'raw.csv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f))
    summary=[]
    for index,case in enumerate(dict.fromkeys(r['case'] for r in rows)):
        subset=[r for r in rows if r['case']==case]
        group=[]
        for p in dict.fromkeys(r['policy'] for r in subset):
            sample=[r for r in subset if r['policy']==p]
            result=dict(case=case,policy=p,seeds=len(sample))
            for field in ('speedup','time_ns','local_fraction','migrations','traffic_bytes','p95_ns','p99_ns','overhead_pct'):
                values=[float(r[field]) for r in sample]
                result['mean_'+field]=mean(values)
                result['sd_'+field]=stdev(values) if len(values)>1 else ''
            group.append(result)
        summary.extend(group)
        chart(folder/f'{index:02}.svg',case,group,subset[0])
    save(folder/'summary.csv',summary)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('suite',choices=['single','pilot','replot','locality','link','horizon']+[f'E{i}' for i in range(1,9)])
    parser.add_argument('--config',type=Path)
    parser.add_argument('--profile',choices=['original','tuned'])
    parser.add_argument('--out',type=Path)
    parser.add_argument('--requests',type=int)
    parser.add_argument('--seeds',type=int,nargs='+')
    parser.add_argument('--policies',choices=POLICIES,nargs='+')
    parser.add_argument('--events',action='store_true')
    args=parser.parse_args()
    folder=args.out or Path('results')/args.suite
    if args.suite=='replot':
        summarize(folder)
        raise SystemExit
    config=Config(**json.loads((args.config or Path('configs/default.json')).read_text(encoding='utf-8-sig')))
    profile=args.profile or ('original' if args.config else 'tuned')
    settings=json.loads(Path('configs/policies.json').read_text()) if profile=='tuned' else {}
    swept={'E3':{'window','threshold'},'horizon':{'horizon'}}.get(args.suite,set())
    if args.requests is not None or args.suite=='pilot':
        config=replace(config,requests=args.requests if args.requests is not None else 200000)
    seeds=args.seeds or {'E1':[1],'single':[config.seed],'pilot':[91,92],'E3':[101,102,103,104,105]}.get(args.suite,[1,2,3,4,5])
    if len(set(seeds))!=len(seeds):
        parser.error('seeds must be unique')
    selected=args.policies or {'E1':['immediate'],'E3':['threshold','burst'],
          'horizon':['cost','oracle_lru','oracle_min']}.get(args.suite,POLICIES)
    policies=list(dict.fromkeys(['static']+selected))
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/'raw.csv').exists():
        parser.error('results already exist, choose a new --out directory')
    raw,phases=[],[]
    for index,(label,c,initial) in enumerate(cases(args.suite,config)):
        for seed in seeds:
            cfg=replace(c,seed=seed)
            base=generate(cfg)
            print(label,seed,flush=True)
            for policy in policies:
                log=[] if args.events else None
                effective=replace(cfg,**{k:v for k,v in settings.get(policy,{}).items() if k not in swept})
                result,parts=run(effective,policy,base,initial,log)
                if policy=='static':
                    baseline=result
                assert (result['trace_id'],result['placement_id'])==(baseline['trace_id'],baseline['placement_id'])
                prefix=dict(case=label,profile=profile,**asdict(effective))
                raw.append(prefix|result|dict(speedup=baseline['time_ns']/result['time_ns']))
                phases.extend(dict(case=label,seed=seed,policy=policy,**part) for part in parts)
                if log:
                    save(folder/f'events-{index}-{seed}-{policy}.csv',log)
        save(folder/'raw.csv',raw)
        save(folder/'phases.csv',phases)
    summarize(folder)
