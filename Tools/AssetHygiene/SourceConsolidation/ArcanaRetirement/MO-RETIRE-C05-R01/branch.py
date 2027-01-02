"""Rebuild the three V03 airborne FBXs and editable scene from RigV01.
No archive access. Approved outputs are not accessible to the Blender author subprocess."""
from pathlib import Path
import hashlib,ast,os,sys,subprocess,shutil,json,zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fbx import compare,need,sha
ROOT=HERE.parents[4]
BASE=ROOT/'SourceAssets'
LIB=BASE/'ProductionMasters_20261228/Editions/SlagFurnaceHeQueCollection_20261231.json'
KEY='MO-RETIRE-C05-R01'
M='HeQueBoss20261014'
SEED=M+'/RigV01/Authoring/HeQue_refined_rig_motion_v01.blend'
TARGET=M+'/CombatV03/Authoring/HeQue_JumpSlam_v03.blend'
SCRIPTS='Tools/HeQue'
BIN=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def dump(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(d,f,ensure_ascii=False,sort_keys=True,indent=1)
def load(p):return json.loads(p.read_bytes())
def take(q,src,dst,h=None):
    need(src.is_file()and src.resolve()==src and src.is_relative_to(ROOT) and not src.is_relative_to(ROOT/'Work'),src)
    v=sha(src)
    need(h is None or v==h,src)
    need(dst.resolve()==dst and dst.is_relative_to(ROOT/'Work')and not dst.exists(),dst)
    dst.parent.mkdir(exist_ok=True,parents=True)
    with src.open('rb')as f,dst.open('xb')as out:shutil.copyfileobj(f,out,1<<20)
    need(v==sha(dst),src);q[src.as_posix()]=v
def scene(root,q,index,rel):
    spec=index['sources'][rel];src=BASE/rel
    take(q,src,root/'SourceAssets'/rel,spec['sha256'])
    p=spec['recipe']
    take(q,BASE/p,root/'SourceAssets'/p,spec['recipe_sha256'])
    meta=json.loads(zlib.decompress((root/'SourceAssets'/p).read_bytes()))
    need(meta['editable']==spec['sha256'] and meta['scene']==rel,src)
    for name,p,raw,size in meta['images']:
        dst=root/'SourceAssets'/p
        take(q,BASE/p,dst,Path(p).stem)
        need(dst.stat().st_size==size,name)
    need(not spec['dependencies'],rel)
    return spec
def script(script_rev):
    marker="PROJECT=Path('D:/FPS3D/FPSGAME')"
    sides="sides=json.loads((BASE/'Records/authoring.json').read_text('utf8'))['sides']"
    load="bpy.ops.wm.open_mainfile(filepath=str(BASE/'Authoring/HeQue_refined_rig_motion_v01.blend'))"
    for v in (marker,sides,load):need(script_rev.count(v)==1,v)
    src=script_rev.replace(marker,'PROJECT=Path.cwd()').replace(load,load[:-1]+',load_ui=False,use_scripts=False)')
    # The obsolete Records JSON is not a dependency. Reuse the original declaration and
    # complete the three calculated rest positions from the approved skeleton.
    source="""tree=ast.parse((PROJECT/'Tools/HeQue/author_rig_motion.py').read_text('utf8'))
decl,=[v.value for v in tree.body if isinstance(v,ast.Assign) and len(v.targets)==1 and isinstance(v.targets[0],ast.Name) and v.targets[0].id=='sides']
assert isinstance(decl,ast.Dict) and all(isinstance(x,ast.Call) and x.func.id=='dict' and not x.args for x in decl.values)
sides={ast.literal_eval(k):{u.arg:ast.literal_eval(u.value)for u in x.keywords}for k,x in zip(decl.keys,decl.values)}
for s in sides.values():
    for field,name in (('hip','upper'),('knee','lower'),('ankle','foot')):s[field]=list(heads[s[name]])
(ROOT/'Records/rig-sides.json').write_text(json.dumps(sides,indent=2),encoding='utf8')
"""
    return src.replace(sides,source)
def produce(base,label,mode,ref=None):
    temp=base/'Private';temp.mkdir()
    env=dict(os.environ,HOME=str(temp),USERPROFILE=str(temp),APPDATA=str(temp),TEMP=str(temp),TMP=str(temp),PYTHONUTF8='1',
             PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLENDER_USER_EXTENSIONS=str(temp/'extensions'),BLENDER_USER_RESOURCES=str(temp/'profile'))
    cmd=[str(BIN),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','60','-P',str(base/'guard.py'),'--',label,mode]
    if ref:cmd.append('SourceAssets/'+ref)
    log=base/(label+'.log')
    with log.open('xb')as f:
        result=subprocess.run(cmd,cwd=base,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    need(not result.returncode,log.read_text(encoding='utf8',errors='replace')[-1600:])
    return load(base/(label+'.json'))
def main(dest):
    need(dest.is_absolute()and dest.is_relative_to(ROOT/'Work')and dest.resolve()==dest and not dest.exists()and Path.cwd().resolve()==ROOT,dest)
    work=dest/KEY;work.mkdir(parents=True)
    q={};index=load(LIB);h=sha(LIB)
    seed=scene(work,q,index,SEED)
    take(q,HERE/'guard.py',work/'guard.py')
    for name in ('author_rig_motion.py','author_side_crush.py','author_jump_slam_v03.py'):
        take(q,ROOT/SCRIPTS/name,work/SCRIPTS/name)
    code=script((work/SCRIPTS/'author_jump_slam_v03.py').read_text(encoding='utf-8-sig'))
    with (work/SCRIPTS/'offline.py').open('x',encoding='utf8')as f:f.write(code)
    data=produce(work,'Authored','offline.py')
    need((work/'SourceAssets'/TARGET).is_file(),TARGET)
    print('V03 recreated',len(data['bones']),len(data['actions']),flush=True)
    sample=dest/'Approved'
    approved=scene(sample,q,index,TARGET)
    take(q,HERE/'guard.py',sample/'guard.py')
    prev=produce(sample,'Reopened','inspect',TARGET)
    if data!=prev:
        for field,record in prev.items():
            if record!=data[field]:
                print('Different',field,[(i,record.get(i),data[field].get(i))for i in record.keys()|data[field].keys()if record.get(i)!=data[field].get(i)][:1]if isinstance(record,dict)else record,flush=True)
        raise ValueError('Source drift')
    target=work/'SourceAssets'/M/'CombatV03'
    report=load(target/'Records/authoring.json')
    need(report['fps']==data['fps']==120 and report['preserved_fx']=='JumpSlamV02',report)
    need([c['role']for c in report['clips']]==['Air','Dive','Recover'],report)
    answers={};timeline={}
    for action in report['clips']:
        name=action['name'];short=M+'/CombatV03/Export/'+name+'.fbx';ref=BASE/short
        f=compare(target/'Export'/(name+'.fbx'),ref)
        need(f['objects_matched']and not f['delta'] and f['arrays_source']==f['arrays_generated'],(name,f['delta']))
        answers[short]=f;q[ref.as_posix()]=sha(ref)
        timeline[name]=data['actions'][name]
        need(timeline[name]['frames']==[1,round(action['duration']*120)+1],name)
        print(name,timeline[name]['frames'],f['arrays'],f['key_samples'],flush=True)
    q[(HERE/'fbx.py').as_posix()]=sha(HERE/'fbx.py')
    need(all(sha(Path(p))==t for p,t in q.items())and h==sha(LIB),'drift')
    dump(work/'inputs.json',q)
    dump(work/'catalog.json',dict(index=LIB.as_posix(),index_sha=h,seeds={SEED:seed},approval={TARGET:approved}))
    dump(work/'result.json',dict(id=KEY,stage='CombatV03',seed=[SEED],approved=TARGET,scene_equal=True,all_arrays_equal=True,
            fbx=answers,timeline=timeline,report=report,author_inputs=[SCRIPTS+'/'+n for n in ('author_rig_motion.py','author_side_crush.py','author_jump_slam_v03.py')],
            sides=load(target/'Records/rig-sides.json'),scene=data,retained='V02 charge, V02 ground effects and audio. No UE assets changed.',runtime=False))
    print('Delivered',KEY,sha(work/'result.json'),flush=True)
if __name__=='__main__':
    need(sys.argv[2:]==[KEY],sys.argv)
    main(Path(sys.argv[1]))
