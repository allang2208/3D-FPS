"""Create or re-open a limited set of isolated contact packages, freeing editor references in between."""
from pathlib import Path
import sys,os,gc
import unreal as u
folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder))
from start27 import *
filter_=os.environ['WARD_FILTER']
mode=os.environ['PG_REVIEW_PASS']
for batch_name in filter_.split(','):
    assert batch_name in ('Contact27_CarrierEdge','Contact27_GuardEdge','Contact27_WebFinal','Contact27_Waist02','Contact27_PadFinal')
    if mode=='Construct27':file='pad_store.py' if batch_name=='Contact27_PadFinal' else 'make27.py'
    elif mode=='Inspect27':file='reload27.py'
    else:raise ValueError(mode)
    os.environ['WARD_FILTER']='all'
    os.environ['PG_REVIEW_PASS']=batch_name
    (art/batch_name).mkdir(exist_ok=True,parents=True)
    (ac/batch_name).mkdir(exist_ok=True,parents=True)
    u.log('CARRY_HOST '+batch_name+' '+mode)
    p=folder/file
    env={'__file__':str(p),'__name__':'__main__'}
    exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),env)
    env.clear();gc.collect();u.GuardPoseLibrary.free_batch()
