"""Capture active reference variants that are outside the set lists, plus existing staged jobs."""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from carry import *
folder='Partial'
def inputs():
    pb,mo,_=read3('Before')
    refs={}
    def add(r):
        if not r or not disk(r).is_file():raise ValueError(r)
        refs[key(r)]=dict(ref=r,sha256=sha(disk(r)))
    for sex in rigs:
        m=rigged(mo,sex);p=rigged(pb,sex)
        g=copy.deepcopy(next(x for x in sets if x['id']=='ranger_field'))
        g['pieces'][1]='ue_field_sweater_charcoal'
        add(m['items'][g['pieces'][1]]['rig_meshes'][sex])
        add(outfit(m,p,sex,g)['shirt'])
    for ref,d in read(ac/'R1/saved.json').items():refs[key(ref)]=dict(ref=ref,sha256=d['sha256'])
    save(ac/folder/'inventory.json',dict(assets=refs))
inputs()
os.environ['PG_REVIEW_PASS']=folder
exec(compile((tools/'capture.py').read_text(encoding='utf-8-sig'),str(tools/'capture.py'),'exec'))
