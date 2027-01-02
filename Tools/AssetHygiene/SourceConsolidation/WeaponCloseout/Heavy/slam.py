"""Supply ONLY V4's dependency set, generate two FBX streams and compare a reopened .blend."""
import sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from host import *
S='SourceAssets/SteelWarhammer20261014/'
LIB='SourceAssets/ProductionMasters_20261228/'
IDX=LIB+'Editions/HammerCollection_20261229.json'
V4=S+'HeavySlamV4/'
BASESCENE=S+'RhythmClearanceV2/Warhammer_Clearance_Editable.blend'
SCENE=V4+'Warhammer_HeavySlam_Editable.blend'
FBX='Tools/AssetHygiene/SourceConsolidation/LongGunCloseout/SVDReload/motion_file.py'
sys.path.insert(0,str(actual(FBX).parent))
from motion_file import fbx
def deps(name,plan):
    n=name.removeprefix('SourceAssets/')
    entry=plan['sources'][n]
    q='SourceAssets/'+entry['recipe']
    need(sha(actual(name))==entry['sha256'] and sha(actual(q))==entry['recipe_sha256'],n)
    z=json.loads(zlib.decompress(actual(q).read_bytes()))
    need(z['scene']==n and z['editable']==entry['sha256'],n)
    refs={q:q,name:name}
    for _,p,*_ in z['images']:
        f='SourceAssets/'+p
        need(sha(actual(f))==Path(p).stem,p)
        refs[f]=f
    for n in entry['dependencies']:
        doc=plan['shared'][n];s='SourceAssets/'+doc['source']
        need(sha(actual(s))==doc['sha256'],s)
        refs['SourceAssets/'+n]=s
    return refs
def one(d,refs):
    pins={dst:copy(d,n,dst) for dst,n in refs.items()}
    pins['slam_blender.py']=copy(d,TOOL+'slam_blender.py','slam_blender.py')
    dump(d/'staged.json',pins)
    return pins
def derive(plan):
    x=deps(BASESCENE,plan)
    for n in (V4+'author_heavy.py',S+'SprintDragV1/author_sprint.py','SourceAssets/PickaxeSightline20260919/motion.json','SourceAssets/PickaxeSightline20260919/author_attack.py','SourceAssets/AxeTwoHandAttack20260919/V5/authoring.json'):x[n]=n
    return x
def compare(root):
    d=root/'build';ref=root/'reference'
    a=load(d/'reopen.json')['results'];b=load(ref/'reference.json')['results']
    need(a==b,('V4 action mismatch',[k for k in a if a[k]!=b[k]]))
    # A serialization-only difference in a near-zero axis component is accepted
    # only if all three binary32 components are identical at Blender precision.
    import struct
    x=load(d/(V4+'authored.json'));y=load(actual(V4+'authored.json'))
    aa=x.pop('head_striking_axis');bb=y.pop('head_striking_axis')
    need(x==y and struct.pack('<3f',*aa)==struct.pack('<3f',*bb),'authored parameters')
    clips={}
    for name in a['actions']:
        n=V4+'Export/'+name+'.fbx'
        new=fbx(d/n);old=fbx(actual(n))
        need(new==old,(name,new,old))
        clips[name]=new
    paths=load(d/'staged.json');reads=load(d/'solve.json')
    need(not reads['denied']and all(sha(d/n)==h for n,h in paths.items()),'staged data')
    receipt=dict(approved_scene=sha(actual(SCENE)),source=BASESCENE,actions=a['actions'],bones=len(a['bones']),links=a['links'],fps=a['fps'],clips=clips,reads=reads['reads'],input_keys=sorted(paths))
    receipt.update(striking_axis_max_delta=max(abs(p-q)for p,q in zip(aa,bb)),striking_axis_float32_equal=True)
    dump(root/'verified.json',receipt)
    print('V4 verified',receipt['actions'],clips,flush=True)
def perform(root):
    plan=load(actual(IDX))
    d=root/'build';d.mkdir()
    one(d,derive(plan))
    blender(d,'slam_blender.py','solve')
    blender(d,'slam_blender.py','reopen')
    ref=root/'reference';ref.mkdir()
    one(ref,deps(SCENE,plan))
    blender(ref,'slam_blender.py','reference')
    compare(root)
if __name__=='__main__':perform(new(sys.argv[1]))
