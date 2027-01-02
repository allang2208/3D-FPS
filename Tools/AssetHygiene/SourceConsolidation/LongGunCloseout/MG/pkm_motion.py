"""Build R9 reloads from the two source takes, then solve the inspection from take 55.
Run in the staging root only. The approved outputs aren't in the staging root.
"""
from pathlib import Path
import os, sys, json, ast
root = Path.cwd()
weapons = root/'FData/ArtProduction/SourceAssets/Weapons'
os.environ['FPS_ART_WEAPONS'] = str(weapons)
p = weapons/'PKM_MW19_GMod_20261220'
r = root/'Tools/PKM_MW19_Game_20261220'
r9 = r/'ReloadClean_R9_20261229'
inspect = r/'InspectReturn_R1_20261229'
sys.path[:0] = [str(r9),str(inspect)]
reads = set()
def trace(event,args):
    if event != 'open' or not isinstance(args[0],(str,bytes)):
        return
    path=Path(os.fsdecode(args[0])).resolve()
    if path.is_relative_to(root):
        if path.is_file():
            reads.add(path.relative_to(root).as_posix())
    elif not any(path.is_relative_to(Path(v).resolve()) for v in (sys.prefix,sys.base_prefix)):
        raise PermissionError(str(path))
sys.addaudithook(trace)
from transfer import make,keys,parents,names,np,R,times
out=p/'ReloadClean_R9_20261229'
out.mkdir(exist_ok=False)
for role in keys:
    g=make(role)
    # Same world to local conversion as the R9 author, without the preview skin cache.
    step=np.linalg.inv(g[:,np.maximum(0,parents)])@g
    step[:,0]=g[:,0]
    sc=np.linalg.norm(step[...,:3,:3],axis=2)
    q=R.from_matrix((step[...,:3,:3]/sc[...,None,:]).reshape(-1,3,3)).as_quat().reshape(*step.shape[:2],4)
    q[1:]*=np.cumprod(np.where(np.sum(q[1:]*q[:-1],axis=2)<0,-1.,1.),axis=0)[:,:,None]
    np.savez_compressed(out/(role+'_local.npz'),names=names,keys=np.concatenate((step[...,:3,3],q,sc),axis=-1).astype('f'),seconds=times)
# Use only the pose helpers from capture.py. No staging, screenshot or skin sources.
import types
from source_rig import idx
capture=types.ModuleType('capture')
capture.__dict__.update(vars(sys.modules['source_rig']))
capture.__dict__.update(directory=inspect,work=p/inspect.name/'Inputs',palm=idx('middle_01_l'))
tree=ast.parse((inspect/'capture.py').read_text(encoding='utf8'))
tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('read','pose','rotations','local')]
exec(compile(tree,'capture.py','exec'),capture.__dict__)
sys.modules['capture']=capture
from author import solve,left
v=solve()
v.astype('<f4').tofile(root/'return.bin')
(root/'motion.json').write_text(json.dumps(dict(tracks=[names[i] for i in left],samples=len(v),read=sorted(reads)),indent=2))
