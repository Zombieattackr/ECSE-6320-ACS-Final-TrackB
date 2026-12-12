"""Draw the six interaction sweeps from paired measurements."""
from analyze_interactions import analyze, spec
from html import escape
from math import log2
from xml.etree import ElementTree as ET
from pathlib import Path
fig=Path("results/interactions/figures")
fig.mkdir(exist_ok=True,parents=True)
def txt(x,y,t,size=16,anchor='start',color='#183750',weight=400):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(str(t))}</text>'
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
            edge='stroke="#122b43" stroke-width="2.5"' if (mark=='row' and v==max(vals)) or (mark=='column' and v==max(z[j] for _,z in rows)) else ''
            parts.append(f'<rect x="{x}" y="{y}" width="{dx-5}" height="43" rx="4" fill="{fill}" {edge}/>')
            parts.append(txt(x+dx/2-2,y+28,f'{v:.3f}×',16,'middle','white' if strength>.68 else '#142e40',600))
    parts+=[txt(26,height-33,'Geometric mean of paired speedups vs. static   ·   5 seeds   ·   1M requests per run   ·   green > 1×, rust < 1×',15),
            txt(26,height-12,f'Outline = best unrounded speedup in each {mark}, including ties. Values shown to three decimals.' if mark else 'Each cell uses the same trace and initial placement as its static baseline.',13,color='#43576a'),'</g></svg>']
    svg=''.join(parts);ET.fromstring(svg)
    (fig/(file+'.svg')).write_text(svg,encoding='utf8')


data=analyze()
labels={'90-10':'90% on 10%','80-20':'80% on 20%','stable':'Stable hot set · 90% on 10%',
        'changing':'Changing · 90% on 10% · 50K phases','uniform':'Uniform random','zipf':'Zipf · exponent 1.1',
        'bursty':'Bursty · 12 repeats + 64 random','sequential':'Page scan · 4 KiB stride','lines':'Line scan · 64 B stride'}
policies={'cost':'Cost-aware','oracle_min':'Oracle-Min','oracle_lru':'Oracle-LRU','threshold':'Fixed count','adaptive':'Adaptive'}
def label(field,v):
    if field in ['window','horizon','phase_length']:
        return 'Stable' if not v else '1M' if v==1000000 else f'{v//1000}K'
    if field in ['capacity','hot_fraction']:return f'{v:.0%}'
    if field=='page_bytes':return '2 MiB' if v==2097152 else f'{v//1024} KiB'
    return f'{v:,}'
titles=['History length and phase duration','Prediction horizon and phase duration','Capacity and hot-set size',
        'Page size and access threshold','Remote latency and access threshold','Bandwidth and fixed overhead']
details={
'history':('History in requests →  ·  fixed threshold 16 hits  ·  zero overlap between adjacent phases','Phase length ↓','25% local · 4 KiB · 114 / 271 ns · 16 GB/s · 1,000 ns fixed per direction','row'),
'forecast':('Horizon in requests →  ·  zero adjacent overlap','Phase length ↓','25% local · 4 KiB · 114 / 271 ns · 16 GB/s · 1,000 ns fixed per direction','row'),
'capacity':('Local capacity →  ·  90% of accesses target the hot set  ·  adaptive history 500K','Hot page share ↓','4 KiB · 114 / 271 ns · 16 GB/s · 1,000 ns fixed per direction',False),
'pages':('Migration size →  ·  history 100K requests  ·  byte footprint and base-page sequence held fixed','Threshold (hits) ↓','25% local · 114 / 271 ns · 16 GB/s · 1,000 ns fixed per direction','column'),
'latency':('Remote latency in ns →  ·  history 100K requests  ·  local latency 114 ns','Threshold (hits) ↓','25% local · 4 KiB · 16 GB/s · 1,000 ns fixed per direction','column'),
'copy':('Effective copy bandwidth in GB/s →  ·  cost-aware history and prediction horizon 100K','Fixed cost (ns) ↓','25% local · 4 KiB · 114 / 271 ns · full exchange pays two fixed charges',False)}

for i,(name,(x,xs,y,ys,ps,work)) in enumerate(spec.items()):
    for w in work:
        for p in ps:
            context,axis,note,mark=details[name]
            if name=='forecast':
                context+=' · '+{'cost':'100K history, LRU victim','oracle_min':'exact future, least future use','oracle_lru':'exact future, LRU victim'}[p]
            desc=labels[w] if name!='capacity' else ('Stable hot set' if w=='stable' else 'Changing every 50K')
            title=policies[p]+' on '+desc
            rows=[(label(y,b),[data[name,w,p,a,b]['speedup'] for a in xs]) for b in ys]
            plot(f'{name}-{w}-{p}',f'{i+1:02}   /   {titles[i]}',title,context,axis,[label(x,a) for a in xs],rows,note,mark=mark)
