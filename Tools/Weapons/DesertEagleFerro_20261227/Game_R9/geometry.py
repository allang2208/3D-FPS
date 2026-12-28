"""Offline mesh intersections. Fixed equipment from the R2 fit scene, optimized F meshes and FBX."""
from pathlib import Path
import bpy,sys,os,shutil,json,numpy as np
from collections import Counter
here=Path(__file__).resolve().parent
r2=here.parent/'Game_R2'
sys.path.insert(0,str(r2))
import env
original=env.out
out=original.parent/here.name
final=out.parent/'Game_R6/F'
def execute(name,source=None,**deps):
    f=r2/name
    if source is None:source=f.read_text(encoding='utf-8-sig')
    exec(compile(source,str(f),'exec'),dict(__name__='__main__',__file__=str(f),**deps))
if 'sweep' in sys.argv:
    env.out=out
    for name in ('sweep_runtime.py','retained.py'):execute(name)
else:
    a=env.attach(True)
    byname={o.name:o for o in a.objects}
    originals=json.loads((final/'reduction.json').read_text('utf8'))
    names=[r['name']for r in originals if r['new']!=r['old']]
    if set(names)-set(byname):raise ValueError(sorted(set(names)-set(byname))[:10])
    with bpy.data.libraries.load(str(final/'DE50_Ferro_MKIV.blend'),link=False) as (src,dst):
        dst.objects=names[:]
    for name,new in zip(names,dst.objects):
        old=byname[name]
        old.data=new.data
        for modifier in list(old.modifiers):
            if modifier.type=='WEIGHTED_NORMAL':old.modifiers.remove(modifier)
    setmode=a.setmode
    def fit(optic=None,tactical=None,muzzle=None):
        for obj in a.objects:
            if obj.data.shape_keys:
                key=obj.data.shape_keys.key_blocks[1]
                key.value=1.0 if {'Seat_Optic':optic,'Seat_Muzzle':muzzle,'Seat_Tactical':tactical}[key.name] else 0.0
        setmode(optic,tactical,muzzle)
    a.setmode=fit
    fit('hx10')
    print('OPTIMIZED',len(names),'out of',len(a.objects),flush=True)
    env.out=out
    src=(r2/'contacts.py').read_text(encoding='utf-8-sig').replace('a=attach(True)','')
    execute('contacts.py',src,a=a)
    for key in ('hx10','rd01','fl01','bl01','rl01','ext'):
        shutil.copy2(original/(key+'.npz'),out/(key+'.npz'))
    src=(r2/'parts.py').read_text(encoding='utf8')
    src=src[src.index("for hand in ['r','l','solo']:"):].replace("path=out/'FBX_Published'","path=final/'FBX_Published'")
    execute('parts.py',src,bpy=bpy,np=np,Counter=Counter,out=out,final=final)
