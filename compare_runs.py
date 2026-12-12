"""Compare two completed reproduction directories, including data from every campaign."""
from pathlib import Path
import csv
import hashlib
from itertools import zip_longest
import sys
from math import isclose

def compare(left,right):
    def files(d):
        return {p.relative_to(d) for p in (d/'results').rglob('*.csv')}
    paths=files(left)
    if not paths or paths!=files(right):
        raise SystemExit(f'Different or missing CSV sets: {paths ^ files(right)}')
    exact=0
    for path in sorted(paths):
        a,b=left/path,right/path
        if hashlib.sha256(a.read_bytes()).digest()==hashlib.sha256(b.read_bytes()).digest():
            exact+=1
            continue
        with a.open(encoding='utf8',newline='') as f,b.open(encoding='utf8',newline='') as g:
            for i,(u,v) in enumerate(zip_longest(csv.reader(f),csv.reader(g)),1):
                if u is None or v is None or len(u)!=len(v):
                    raise SystemExit(f'{path}, row {i}: different shapes')
                for j,(x,y) in enumerate(zip(u,v),1):
                    if x==y:
                        continue
                    try:
                        if not (x.isdigit() and y.isdigit()) and isclose(float(x),float(y),rel_tol=1e-12,abs_tol=1e-14):
                            continue
                    except ValueError:
                        pass
                    raise SystemExit(f'{path}, row {i}, column {j}: {x!r} != {y!r}')
    print(f'PASS: {len(paths)} matching CSVs, {exact} byte-identical. Float tolerance 1e-12 relative, 1e-14 absolute.')

if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit('Usage: python compare_runs.py FIRST_RUN_DIRECTORY SECOND_RUN_DIRECTORY')
    compare(Path(sys.argv[1]),Path(sys.argv[2]))
