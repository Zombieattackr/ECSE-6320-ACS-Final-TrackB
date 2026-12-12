"""Draw the full-campaign figures from audited CSV files."""
from audit import root,read,audit
from statistics import mean
from html import escape
audit()
out=root/'figures'
out.mkdir(exist_ok=True)
def svg(title,subtitle,w,h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">',
            '<rect width="100%" height="100%" fill="white"/>',
            '<g font-family="Segoe UI, Arial, sans-serif" fill="#16344a">',
            f'<text x="22" y="32" font-size="22" font-weight="700">{title}</text>',
            f'<text x="22" y="57" font-size="14">{subtitle}</text>']
def finish(name,g):
    s=''.join(g)+'</g></svg>'
    (out/(name+'.svg')).write_text(s,encoding='utf8')
    return s
def label(x,y,s,align='middle',size=14,color='#16344a'):
    return f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" fill="{color}">{escape(str(s))}</text>'
def matrix(name,title,columns,rows,subtitle='Mean paired speedup · green beats static, rust trails static · darker colors indicate larger differences'):
    w=1040; dx=(w-216)/len(columns)
    g=svg(title,subtitle,w,114+37*len(rows))
    for j,col in enumerate(columns):
        g.append(label(196+(j+.5)*dx,91,col))
    for i,(row,values) in enumerate(rows):
        y=103+37*i
        g.append(label(22,y+22,row,'start'))
        for j,v in enumerate(values):
            x=196+j*dx
            a=min(.95,.09+abs(1-v)*1.25)
            color='#007762' if v>1 else '#ac401e'
            if abs(v-1)<.0005: color='#8599a5'
            g.append(f'<rect x="{x}" y="{y}" width="{dx-3}" height="34" rx="3" fill="{color}" opacity="{a}"/>')
            g.append(label(x+dx/2,y+22,f'{v:.3f}',color='white' if a>.63 else '#102f43'))
    return finish(name,g)

diag=list(read(root/'diagnostic.csv'))
def value(n,p,h):
    return mean(float(r['speedup']) for r in diag if int(r['requests'])==n and r['policy']==p and int(r['horizon'])==h)
g=svg('A longer lookahead changes which policy wins','Stable locality · one million requests · five paired seeds · mean speedup over static',1040,395)
for y in [1,1.2,1.4,1.6]:
    py=346-(y-1)*350
    g+= [f'<path d="M80 {py}H935" stroke="#d7e1e7"/>',label(68,py+5,f'{y:.1f}×','end')]
for i,x in enumerate([50000,100000,200000,500000,1000000]):
    g.append(label(110+i*197,371,f'{x//1000}K'))
g.append(label(970,371,'lookahead','end',12))
for j,(p,col,legend) in enumerate([('adaptive','#b95124','Adaptive (fixed)'),('oracle_min','#007762','Oracle-Min'),('oracle_lru','#3858a4','Oracle-LRU')]):
    vals=[value(1000000,p,100000 if not j else h) for h in [50000,100000,200000,500000,1000000]]
    pts=[(110+i*197,346-(v-1)*350) for i,v in enumerate(vals)]
    coords=' '.join(f'{x},{y}' for x,y in pts)
    dash='stroke-dasharray="7 5"' if not j else ''
    g+=[label(90+j*250,86,legend,'start',15,col),f'<polyline points="{coords}" fill="none" stroke="{col}" stroke-width="3" {dash}/>']
    for i,(x,y) in enumerate(pts):
        g.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{col}"/>')
        if j==1 or (j==2 and i>0) or (not j and i==0):
            g.append(label(x,y+(-12 if j!=2 else 20),f'{vals[i]:.3f}×',color=col))
finish('horizon',g)
names={'static':'Static','immediate':'Immediate','threshold':'Threshold 8','cost':'Cost-aware','oracle_lru':'Oracle-LRU','oracle_min':'Oracle-Min','tpp':'TPP-inspired','burst':'Burst-aware','adaptive':'Adaptive','ideal':'Ideal all-local'}
def table(suite,cols,title,select=None,filter_by=''):
    a=[r for r in read(root/suite/'summary.csv') if r['case'].startswith(filter_by)]
    policies=select or names
    rows=[(names[p],[float(r['mean_speedup']) for r in a if r['policy']==p]) for p in policies]
    assert all(len(v)==len(cols) for _,v in rows)
    return matrix(suite+filter_by,title,cols,rows)
def grid(suite,p,title,labels,cols):
    a=[float(r['mean_speedup']) for r in read(root/suite/'summary.csv') if r['policy']==p]
    n=len(cols)
    return matrix(suite+p,title,cols,[(s,a[i*n:(i+1)*n]) for i,s in enumerate(labels)])

sel=['immediate','threshold','cost','oracle_min','adaptive']
table('E2',['Stable','Changing','Uniform','Zipf','Bursts','Page scan','Line scan'],'Workload comparison')
table('E8',['Stable','1K','10K','50K','100K','250K','500K'],'Requests between hot-set changes',sel)
table('E4',['5%','10%','25%','50%','75%'],'Local capacity as a fraction of the footprint',sel)
table('E5',['150','200','271','300','500','800'],'Remote latency in ns',sel)
table('E6',['2','4','8','16','32','64'],'Effective copy bandwidth in GB/s',sel,'bandwidth')
table('E6',['0','250','500','1000','2000','5000'],'Fixed overhead per direction in ns',sel,'fixed')
table('E7',['4 KiB','16 KiB','64 KiB','2 MiB'],'Migration granularity on a fixed base trace',sel)
grid('E3','threshold','Threshold tuning · columns show the history length',[f'Threshold {x}' for x in [1,2,4,8,16,32,64]],['10K','50K','100K','250K','500K'])
grid('locality','adaptive','Adaptive · hot-set size by fraction of requests to hot pages',[f'{x}% of pages' for x in [5,10,20,30,40,50]],['60%','70%','80%','90%','95%'])
grid('link','immediate','Immediate · remote latency by migration bandwidth',[f'{x} ns' for x in [150,200,271,500,800]],[f'{x} GB/s' for x in [2,4,8,16,32,64]])
