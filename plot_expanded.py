"""Audit the expanded campaign and generate summary CSVs and standalone heatmaps."""
from pathlib import Path
from statistics import geometric_mean as gm,stdev
from collections import defaultdict
from html import escape
from math import isclose, log2
from xml.etree import ElementTree as ET
import csv,json

root=Path('results/expanded')
fig=root/'figures'
fig.mkdir(exist_ok=True)
profile=json.loads(Path('configs/policies.json').read_text())
work={'stable':'Stable hot set · 90% on 10%','changing':'Changing hot set · 90% on 10% · 50K phases',
      'uniform':'Uniform random','zipf':'Zipf · exponent 1.1','bursty':'Bursty · 12 repeats + 64 random',
      'sequential':'Sequential · 4 KiB stride','lines':'Line scan · 64 B stride'}
names=dict(threshold='Fixed count',burst='Burst-aware',cost='Cost-aware',adaptive='Adaptive',
           tpp='TPP-inspired',oracle_min='Oracle-Min',oracle_lru='Oracle-LRU',immediate='Immediate')
params=dict(threshold='16 hits / 100K',burst='16 / 100K + 3 / 1K, factor 5',cost='100K history and horizon',
            adaptive='500K history',tpp='1K epoch, lifetime 2',oracle_min='1M lookahead',
            oracle_lru='1M lookahead',immediate='every miss')
def read(n):
    with (root/(n+'.csv')).open() as f:return list(csv.DictReader(f))
def save(n,a):
    with (root/(n+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(a[0]));w.writeheader();w.writerows(a)
groups=defaultdict(list)
summary=[];total=0
for n,expected in dict(tuning=4585,paired=595,specialist=280,E4=1750,E5=2100,E6=4200,E7=1400,E8=700,locality=3000,link=10500).items():
    data=read(n)
    assert len(data)==expected,(n,len(data))
    total+=len(data)
    bases={}
    for r in data:
        key=r['suite'],r['work'],r['seed']
        if r['policy']=='static':
            assert key not in bases
            bases[key]=r
        ref=bases[key]
        assert (r['trace_id'],r['placement_id'])==(ref['trace_id'],ref['placement_id'])
        assert int(r['local'])+int(r['remote'])==1000000
        assert isclose(float(r['speedup']),float(ref['time_ns'])/float(r['time_ns']))
        assert isclose(float(r['time_ns']),int(r['local'])*114+int(r['remote'])*float(r['remote_ns'])+
            int(r['migrations'])*(float(r['fixed_ns'])+int(r['page_bytes'])/float(r['bandwidth'])))
        if r['setting']=='tuned':
            assert all(int(r[k])==v for k,v in profile.get(r['policy'],{}).items())
        groups[n,r['work'],r['policy'],r['setting'],r['suite']].append(r)
for (n,w,p,k,case),rs in groups.items():
    start=101 if n=='tuning' else 201
    assert sorted(int(r['seed']) for r in rs)==list(range(start,start+5))
    vals=[float(r['speedup']) for r in rs]
    summary.append(dict(experiment=n,work=w,policy=p,setting=k,case=case,
                        geometric_speedup=gm(vals),sample_sd=stdev(vals),min_speedup=min(vals),max_speedup=max(vals)))
save('summary',summary)
print(total,'verified runs')
def value(n,w,p,k='tuned',case=None):
    rs=groups[n,w,p,k,case or n]
    assert len(rs)==5,(n,w,p,k,case)
    return gm(float(r['speedup']) for r in rs)
def txt(x,y,t,size=16,anchor='start',color='#183750',weight=400):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(str(t))}</text>'
figure_names=[]
def plot(file,section,title,context,axes,cols,rows,note='',tune=False,mark=False):
    width=1140;dx=890/len(cols);height=238+48*len(rows)
    desc=title+' — '+context
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><title>{escape(desc)}</title>',
        '<rect width="100%" height="100%" fill="#f8fafc"/><g font-family="Segoe UI,Arial,sans-serif">',
        txt(26,30,'PAGE MIGRATION    /    '+section.upper()+'    /    '+('SEEDS  101–105' if tune else 'EVALUATION  201–205'),14,color='#167065',weight=700),
        txt(26,68,title,min(26,1890//len(title)),weight=700),txt(26,96,context,min(17,1950//len(context))),txt(26,122,note or '25% local capacity   ·   4 KiB pages   ·   114 / 271 ns   ·   16 GB/s copies   ·   1,000 ns fixed cost per move',15,color='#43576a'),
        txt(26,159,axes,15,weight=600)]
    for j,c in enumerate(cols):parts.append(txt(222+dx*(j+.5),159,c,15,'middle',weight=600))
    top=max(max(v) for _,v in rows)
    for i,(row,vals) in enumerate(rows):
        assert len(vals)==len(cols)
        y=174+i*48
        parts.append(txt(26,y+28,row,16,weight=600))
        for j,v in enumerate(vals):
            x=222+dx*j
            strength=min(1,abs(log2(v))/.86)
            rgb=(10,103,91) if v>1 else (164,57,28)
            fill='#%02x%02x%02x'%tuple(round(238+(val-238)*strength) for val in rgb)
            edge='stroke="#122b43" stroke-width="2.5"' if mark and v==top else ''
            parts.append(f'<rect x="{x}" y="{y}" width="{dx-5}" height="43" rx="4" fill="{fill}" {edge}/>')
            parts.append(txt(x+dx/2-2,y+28,f'{v:.3f}×',16,'middle','white' if strength>.58 else '#142e40',600))
    parts+=[txt(26,height-33,'Geometric mean of paired speedups vs. static   ·   5 seeds   ·   1M requests per run   ·   green > 1×, rust < 1×',15),
            txt(26,height-12,'Outlined cells share the best unrounded score.' if mark else 'Each cell uses the same trace and initial placement as its static baseline.',13,color='#43576a'),'</g></svg>']
    svg=''.join(parts);ET.fromstring(svg)
    (fig/(file+'.svg')).write_text(svg,encoding='utf8')
    figure_names.append(file)
def compact(x):return f'{x//1000}K' if x<1000000 else '1M'
windows=[10000,50000,100000,250000,500000]
horizons=[50000,100000,200000,500000,1000000]
cols=['Stable','Changing','Uniform','Zipf','Bursty','Page scan','Line scan']
comparison=[]
for p in profile:
    for mode in ['original','tuned']:
        vals=[value('paired',w,p,mode) for w in work]
        comparison.append(dict(policy=p,setting=mode,balanced=gm(vals),**dict(zip(work,vals))))
save('comparison',comparison)
plot('defaults','Defaults','Original and tuned defaults across seven workloads','Columns show the geometric mean across equally weighted workloads. Both profiles use the same fresh seeds.','Policy',['Original','Tuned'],[(names[p],[r['balanced'] for r in comparison if r['policy']==p]) for p in profile])
plot('workloads','Defaults','Tuned policy speedup by workload','Stable and changing use 90% on 10% · changing switches every 50K · Zipf exponent 1.1 · page / line stride 4 KiB / 64 B','Policy',cols,[(names[p],[value('paired',w,p) for w in work]) for p in names])
winners=[]
for p in profile:
    for w in work:
        k,=[k for n,u,q,k,case in groups if n=='specialist' and u==w and q==p]
        winners.append(dict(work=w,policy=p,specialist=k,tuning=value('tuning',w,p,k),
                            heldout=value('specialist',w,p,k),balanced_default_heldout=value('paired',w,p)))
save('winners',winners)
for w in ['zipf']+[x for x in work if x!='zipf']:
    for p in ('threshold','burst'):
        plot(p+'-'+w,'Tuning',names[p]+' on '+work[w]+' · speedup vs. threshold and window',
             'Columns show history in requests. Rows show the promotion threshold in hits.'+(' Burst trigger fixed at 3 / 1K, factor 5.' if p=='burst' else ''),
             'Threshold ↓   Window →',list(map(compact,windows)),[(f'{t} hits',[value('tuning',w,p,f'threshold={t},window={v}') for v in windows]) for t in [1,2,4,8,16,32,64]],tune=True,mark=True)
    plot('cost-'+w,'Tuning','Cost-aware on '+work[w]+' · history vs. prediction horizon','Rows show observed requests. Columns show predicted requests. Victim selection uses LRU.',
         'History ↓   Horizon →',list(map(compact,horizons)),[(compact(v),[value('tuning',w,'cost',f'window={v},horizon={h}') for h in horizons]) for v in windows],tune=True,mark=True)
    plot('tpp-'+w,'Tuning','TPP-inspired on '+work[w]+' · epoch size vs. lifetime','Rows show requests per epoch. Columns show the number of epochs a page remains active.',
        'Epoch ↓   Lifetime →',['2','5','10','20'],[(compact(v),[value('tuning',w,'tpp',f'epoch={v},lifetime={h}') for h in [2,5,10,20]]) for v in [1000,5000,10000,25000,50000]],tune=True,mark=True)
for p in ['adaptive','oracle_min','oracle_lru']:
    field='window' if p=='adaptive' else 'horizon'
    sweep=windows if p=='adaptive' else horizons
    plot(p+'-sweep','Tuning',names[p]+' · workload vs. '+('history length' if p=='adaptive' else 'future lookahead'),
         'Columns show requests. Stable and changing use 90% on 10% with 50K requests per changing phase.',
         'Workload',list(map(compact,sweep)),[(label,[value('tuning',w,p,f'{field}={h}') for h in sweep]) for w,label in zip(work,cols)],tune=True)
for p in names:
    context=names[p]+' · '+params[p]+' · stable and changing use 90% on 10% · changing phase = 50K · Zipf exponent = 1.1'
    for n,k,vs,labels,caption,detail in [
        ('E4','capacity',[.05,.1,.25,.5,.75],['5%','10%','25%','50%','75%'],'local capacity','4 KiB · 114 / 271 ns · 16 GB/s · 1,000 ns fixed'),
        ('E5','remote_ns',[150,200,271,300,500,800],['150','200','271','300','500','800'],'remote latency (ns)','25% local · 4 KiB · 114 ns local · 16 GB/s · 1,000 ns fixed'),
        ('E6','fixed_ns',[0,250,500,1000,2000,5000],['0','250','500','1,000','2,000','5,000'],'fixed cost per move (ns)','25% local · 4 KiB · 114 / 271 ns · 16 GB/s'),
        ('E6','bandwidth',[2,4,8,16,32,64],['2','4','8','16','32','64'],'copy bandwidth (GB/s)','25% local · 4 KiB · 114 / 271 ns · 1,000 ns fixed'),
        ('E7','page_bytes',[4096,16384,65536,2097152],['4 KiB','16 KiB','64 KiB','2 MiB'],'migration page size','25% local · 114 / 271 ns · 16 GB/s · 1,000 ns fixed · unchanged base-page trace')]:
        plot(p+'-'+k,'Hardware',names[p]+' · workload vs. '+caption,context,'Workload',labels,
            [(label,[value(n,w,p,case=f'{k}={v}') for v in vs]) for w,label in zip(work,cols)],detail)
    plot(p+'-phase','Locality',names[p]+' · hot-set concentration vs. phase duration',
        params[p]+' · rows show access share on page share · columns show requests per phase · zero overlap',
        'Hot set',['Stable','1K','10K','50K','100K','250K','500K'],[(w.replace('-','% on ')+'%',[value('E8',w,p,case=f'phase_length={v}') for v in [0,1000,10000,50000,100000,250000,500000]]) for w in ('90-10','80-20')])
    for w in ('stable','changing'):
        plot(p+'-locality-'+w,'Locality',names[p]+' · hot-set size vs. access concentration',
             params[p]+' · '+('stable hot set' if w=='stable' else 'changing hot set every 50K requests')+' · columns show share of accesses to hot pages',
             'Hot page share',['60%','70%','80%','90%','95%'],[(f'{v:.0%}',[value('locality',w,p,case=f'hot_fraction={v}, hot_probability={q}') for q in [.6,.7,.8,.9,.95]]) for v in [.05,.1,.2,.3,.4,.5]])
    for w in work:
        plot(p+'-link-'+w,'Latency and bandwidth',names[p]+' on '+work[w]+' · latency vs. bandwidth',
             params[p]+' · rows show remote latency in ns · columns show effective copy bandwidth in GB/s',
             'Remote latency',['2','4','8','16','32','64'],[(f'{v} ns',[value('link',w,p,case=f'remote_ns={v}, bandwidth={b}') for b in [2,4,8,16,32,64]]) for v in [150,200,271,500,800]],
             '25% local capacity · 4 KiB pages · 114 ns local · 1,000 ns fixed cost per move')
print(len(figure_names),'SVGs')
