import sys,os,json,numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent));sys.dont_write_bytecode=True
from pose_data import *
art=Path('F:/FPSGAMEData/ArtProduction/ResonancePose_20261220')
base=art/'FourFinger_R2'
batch=art/'Game_R2'
stage=batch/'Stage'
tmp=work/'Game_R2'
wp=work/'FourFinger_R2'
donor=work/'ThreeFinger_R1'
old=work
def row(k):return (work/k/'done.txt').read_text('utf-8').splitlines()
def shape(f):
    with f.open('rb') as h:
        m,t=np.fromfile(h,'i',2);v=np.fromfile(h,'f',m*3).reshape(-1,3).astype('d')
        F=np.fromfile(h,'i',t).reshape(-1,3)
        return v,F,np.fromfile(h,'i')
def info():return json.loads((batch/'plan.json').read_text('utf8'))
def save(p,v):p.write_text(json.dumps(v,indent=1,ensure_ascii=False),encoding='utf8')
