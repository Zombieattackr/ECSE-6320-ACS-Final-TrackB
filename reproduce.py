"""Build and reproduce in an independent snapshot, leaving prior results untouched."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke', action='store_true', help='build, test and run a tiny trial only')
    args = parser.parse_args()
    if sys.version_info < (3,11) or sys.maxsize < 2**32:
        sys.exit('Use 64-bit Python 3.11 or newer.')
    compiler = shutil.which(os.environ.get('CXX','g++'))
    if not compiler:
        sys.exit('Install g++ first. See README for Windows and Linux prerequisites.')
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    dest = ROOT/'reproductions'/f"{sys.platform}-{'smoke' if args.smoke else 'full'}-{stamp}"
    dest.mkdir(parents=True)
    print('Run directory:',dest,flush=True)
    sources = ('analyze_interactions.py', 'audit.py', 'build_gallery.py', 'campaign.py', 'compare_runs.py',
               'diagnose.py', 'expanded.py', 'interactions.py', 'plot_expanded.py',
               'plot_full.py', 'plot_interactions.py', 'reproduce.py', 'simulator.py',
               'study.py', 'test_simulator.py', 'verify_interactions.py',
               'replay.cpp', 'requirements.txt')
    for name in sources:
        shutil.copyfile(ROOT/name, dest/name)
    shutil.copytree(ROOT/'configs',dest/'configs')
    env = os.environ.copy()
    env.pop('PYTHONOPTIMIZE',None)
    env.update(PYTHONUTF8='1',PYTHONUNBUFFERED='1',OPENBLAS_NUM_THREADS='1')
    log = dest/'run.log'
    def execute(*cmd):
        with log.open('a',encoding='utf8') as stream:
            print('>',*cmd,file=stream,flush=True)
            print('>',*cmd,flush=True)
            with subprocess.Popen(cmd,cwd=dest,env=env,stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace') as proc:
                for line in proc.stdout:
                    print(line,end='',file=stream,flush=True)
                    print(line,end='',flush=True)
            if proc.returncode:
                sys.exit(f'Step failed ({proc.returncode}). See {log}')
    python = sys.executable
    version = (dest/'requirements.txt').read_text().strip().split('==')[1]
    def installed(exe):
        return subprocess.call([exe,'-c',f'import numpy; assert numpy.__version__=={version!r}'],
                               env=env,cwd=dest,stderr=subprocess.DEVNULL)==0
    if not installed(python):
        folder=ROOT/f'.env-{sys.platform}-{sys.version_info.major}.{sys.version_info.minor}'
        python=folder/('Scripts/python.exe' if WINDOWS else 'bin/python')
        if not python.exists():
            execute(sys.executable,'-m','venv',folder)
        if not installed(python):
            execute(python,'-m','pip','install','--only-binary=:all:','-r','requirements.txt')
    def py(*args):
        execute(python,*args)
    py('-c','import sys,numpy;print(sys.version,numpy.__version__,sys.platform)')
    execute(compiler,'--version')
    flags=['-static','-o','replay.dll'] if WINDOWS else ['-fPIC','-o','replay.so']
    execute(compiler,'-std=c++17','-O3','-shared',*flags,'replay.cpp')
    py('-m','unittest','-v')
    if args.smoke:
        py('-c','from campaign import check;check()')
        py('study.py','single','--requests','10000')
    else:
        for suite in ('E1','pilot'):
            py('study.py',suite,'--profile','original')
        for script in ['campaign','diagnose','plot_full','audit','expanded','plot_expanded',
                       'interactions','plot_interactions','verify_interactions']:
            py(script+'.py')
        if json.loads((dest/'configs/policies.json').read_text())!=json.loads((ROOT/'configs/policies.json').read_text()):
            print('Warning: selected policy defaults differ from the supplied profile.')
    charts=list((dest/'results').rglob('*.svg'))
    for path in charts:
        ElementTree.parse(path)
    csv_count = len(list((dest/'results').rglob('*.csv')))
    expected = (3, 1) if args.smoke else (59, 388)
    if (csv_count, len(charts)) != expected:
        sys.exit(f'Output verification failed: found {csv_count} CSVs and {len(charts)} SVGs, expected {expected}')
    py('build_gallery.py')
    message=f'PASS | {csv_count} CSVs and {len(charts)} SVGs verified | {dest/"gallery.html"}'
    with log.open('a',encoding='utf8') as stream:
        print(message,file=stream)
    print(message)

if __name__=='__main__':
    main()
