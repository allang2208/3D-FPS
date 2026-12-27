"""Target only the precise world sleeve and side flagged by the three-level sweep."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import os
# Isolated package namespace for the final reviewed normal-only corrections.
os.environ['PG_REVIEW_PASS']='NormalsR3'
import refine_seams
sys.modules.pop('author',None)
os.environ['PG_REVIEW_PASS']='InsetR4'
from author import *
from drape import cloth
slots={'steel_chainmail':'SC_Gambeson','heavy_tactical':'H1_PS_Jersey','blue_mage':'SleeveLining','archmage':'Lining','observatory_scholar':'OS_IndigoWool'}
def run():
    latest=read(batch/'ReviewR3/inventory.json')
    inspected=read(review/'ReviewR2/junctions.json')
    count=0
    for sex,tab in inspected.items():
        for name,entry in tab.items():
            sides=set(k[-1] for l in entry.values()for k,d in l.items() if k.startswith(('elbow','wrist')) and d['missed'])
            if not sides:continue
            ref=latest['wear'][sex][name]['shirt']
            parent=before['wear'][sex][name]['shirt']
            sig=latest['assets'][key(ref)]['sha256']
            if sha(disk(ref))!=sig:raise RuntimeError('stale mesh '+ref)
            pkg='SK_Ease_'+name+'_'+sex
            folder=dest+'/World'
            count+=1
            if completed(folder+'/'+pkg,sig):continue
            src=load(ref);prior=cloth(src)
            mesh=A.duplicate_asset(pkg,folder,src)
            if not mesh:raise RuntimeError('copy '+ref)
            added=u.GuardPoseLibrary.reinforce_sleeve(mesh,slots[name],'l'in sides,'r'in sides)
            if added<=0 or mesh.skeleton!=src.skeleton or prior!=cloth(mesh):raise RuntimeError((ref,added,prior,cloth(mesh)))
            persist(mesh,sig,source=ref,original=parent,change='world',reason=['sleeve_ease'],sides=sorted(sides),triangles=added,cloth=prior)
            gc.collect();u.GuardPoseLibrary.free_batch()
    if count!=8:raise RuntimeError(count)
    save(root/'complete.json',dict(wear=count))
run()
