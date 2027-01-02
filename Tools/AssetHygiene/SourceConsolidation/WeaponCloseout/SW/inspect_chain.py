"""Rebuild the current V82 -> R6b branches from the two WristLocked author inputs."""
from pathlib import Path
import os,sys,shutil,subprocess,json,zlib,hashlib,re,argparse
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/WeaponCloseout-20270101-0252/SW'
LIB=Path('SourceAssets/ProductionMasters_20261228')
INDEX=LIB/'Editions/RuneSwordCollection_20261230.json'
SRC=Path('SourceAssets/RuneSword20260913')
V82=SRC/'InspectFollowThroughV82'
V85=SRC/'InspectReverseV85'
WRIST=Path('SourceAssets/RuneSwordWristLocked20260920')
BARE=Path('SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/RuneSword_BareArmsV7.blend')
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
T=HERE.parent.parent
FBX=T/'LongGunCloseout/SVDReload/motion_file.py'
sys.path.insert(0,str(FBX.parent))
from motion_file import fbx
def need(ok,msg):
    if not ok:raise ValueError(str(msg))
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def dump(p,v):
    with p.open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,indent=1)
def pct(p):return p.relative_to(ROOT).as_posix()
def sources():
    index=read(ROOT/INDEX)
    src=[BARE,WRIST/'wrist_locked_solver.py',SRC/'InspectGripArcV46/inspect_arm_roll.py',SRC/'InspectForwardSpinV54/spin_design.py',
         V82/'author_inspect_v82.py',V82/'visible_bare.py',V85/'visible_bare.py',V85/'extract_v82_poses.py',V85/'author_inspect_r6.py',V85/'keys_v85.json',
         pct(HERE/'isolated_inspect.py'),pct(FBX)]
    src.extend(p.relative_to(ROOT) for p in sorted((ROOT/V85).glob('v85_*.py')))
    basket={Path(n).as_posix():Path(n).as_posix()for n in src}
    for branch in ('Standard','LongGrip'):
        p=WRIST/branch/'Sword_Idle_WristLockedV4.blend'
        record=index['sources'][p.relative_to('SourceAssets').as_posix()]
        recipe=ROOT/'SourceAssets'/record['recipe']
        need(sha(recipe)==record['recipe_sha256']and sha(ROOT/p)==record['sha256'],p)
        basket[p.as_posix()]=p.as_posix()
        basket[pct(recipe)]=pct(recipe)
        for _,im,_,_ in json.loads(zlib.decompress(recipe.read_bytes()))['images']:
            path='SourceAssets/'+im
            need(sha(ROOT/path)==Path(im).stem,path)
            basket[path]=path
        for n in record['dependencies']:
            data=index['shared'][n]
            src='SourceAssets/'+data['source']
            need(sha(ROOT/src)==data['sha256'],src)
            basket['SourceAssets/'+n]=src
    return basket
def branch_info(phase,long):
    selected=V82 if phase=='V82' else V85
    name=('AzureRunesword_InspectFollowThroughV82'if phase=='V82' else 'AzureRunesword_InspectHybridR6')+('_LongGrip'if long else'')+'.blend'
    return (selected/name,selected/('Export'+phase)/('LongGrip'if long else'')/'A_RuneSword_Inspect.fbx',selected/('authoring_'+phase.lower()+('_long_grip'if long else'')+'.json'))
def run(name,blender):
    need(re.fullmatch('[a-zA-Z0-9_-]{1,45}',name),name)
    job=WORK/name;dst=job/'Fresh'
    need(not job.exists()and dst.resolve()==dst,dst);dst.mkdir(parents=True)
    basket=sources()
    controls={n:sha(ROOT/n)for n in set(basket.values())}
    doc=HERE/'B04.json'
    if doc.is_file():need(controls==read(doc)['controls'],'Input drift')
    dump(job/'inputs.json',controls)
    for target,source in basket.items():
        a=ROOT/source;b=dst/target
        need(a.resolve()==a and a.is_file()and b.resolve()==b,(a,b));b.parent.mkdir(exist_ok=True,parents=True)
        if a.name=='visible_bare.py':
            s=a.read_text(encoding='utf-8-sig')
            source_line="BARE = Path('D:/FPS3D/FPSGAME/SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/RuneSword_BareArmsV7.blend')"
            need(s.count(source_line)==1,source_line)
            s=s.replace(source_line,"BARE = Path.cwd() / '"+BARE.as_posix()+"'")
            b.write_text(s,encoding='utf8')
        elif a.name in ('author_inspect_v82.py','v85_setup.py','extract_v82_poses.py'):
            s=a.read_text(encoding='utf-8-sig')
            s,n=re.subn(r'bpy\.ops\.wm\.open_mainfile\(filepath=str\((SOURCE|src|SRC)\)\)',r'__import__("approved_io").open_checked(\1)',s)
            need(n==1,a)
            b.write_text(s,encoding='utf8')
        else:
            shutil.copyfile(a,b)
            need(sha(b)==controls[source],source)
    (dst/V85/'Work').mkdir()
    dump(job/'staged.json',{n:sha(dst/n) for n in basket})
    def call(script,tag,long):
        p=dst/script
        log=job/(tag+'.log');r=dst/(tag+'.json')
        args=[blender,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','14','-P',dst/pct(HERE/'isolated_inspect.py'),'--',p,r]
        if long:args.append('--long-grip')
        with log.open('xb')as f:
            code=subprocess.run(list(map(str,args)),cwd=dst,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
        lines=log.read_text(encoding='utf8',errors='replace')
        if code:raise RuntimeError(lines[-1500:])
        need(not re.search('Error:|Traceback|Missing library|not found|failed to read',lines,re.I),log)
        return read(r)
    results={}
    for grip in ('Standard','LongGrip'):
        long=grip=='LongGrip'
        for phase,script in [('V82',V82/'author_inspect_v82.py'),('V85',V85/'author_inspect_r6.py')]:
            tag=phase+'_'+grip
            blend,media,profile=branch_info(phase,long)
            before=call(script,tag,long)
            after=call(blend,tag+'_reopened',long)
            need(before['result']==after['result'],tag+' reopen')
            if phase=='V82':
                poses=call(V85/'extract_v82_poses.py',tag+'_poses',long)
                need(poses['result']==after['result'],tag+' pose extraction')
            generated=fbx(dst/media)
            approved=fbx(ROOT/media)
            meta=read(dst/profile);old=read(ROOT/profile)
            for x in [meta,old]:
                x.pop('idle_source',None)
            entry=dict(take=tag,report=after['result'],new=generated,approved=approved,same_fbx=generated==approved,
                       same_report=meta==old,report_difference=[n for n in meta if meta[n]!=old.get(n)])
            dump(job/(tag+'.compare.json'),entry)
            results[tag]=entry
            print(tag,entry['same_fbx'],entry['same_report'],entry['report_difference'][:8],flush=True)
    # The standard JSON in the old folder describes a 1.55 s trial. Its current
    # R6b .blend and FBX, the 139-frame receipt and the shipping cue clock agree.
    baseline=read(HERE/'B04.json')['baseline']
    receipt=read(ROOT/V85/'import_receipt_v85.json')
    cue=(ROOT/'Source/FPSGAME/Weapons/RuneSwordInspectFeel.h').read_text(encoding='utf-8-sig')
    for tag,v in results.items():
        need(v['same_fbx'] and v['approved']==baseline[tag]['fbx'] and v['report']==baseline[tag]['report'],tag)
        phase,grip=tag.split('_')
        if phase=='V85':
            path=branch_info(phase,grip=='LongGrip')[2]
            x=read(dst/path)
            record=next(a for a in receipt['assets']if a['variant']==grip)
            need(record['frames']==139 and x['spin_window_s']==[0.4,0.8224]and 'R6 hybrid' in x['revision'],tag)
            need(all(n+'=.'+str(round(x['cue_clip_s'][n.lower()]*1000))+'f' in cue for n in ('Whip','Land','Catch')),tag)
        if not v['same_report']:
            need(tag=='V85_Standard' and read(ROOT/path)['seconds']==1.55 and read(ROOT/path)['revision']=='InspectReverseV85',tag)
    need(all(sha(ROOT/n)==h for n,h in controls.items()),'input drift')
    dump(job/'reconstructed.json',results)
    need(results==read(doc)['reconstructed'],'Formal edition drift')
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('job');cli.add_argument('--blender',type=Path,default=BLENDER)
    a=cli.parse_args();run(a.job,a.blender)
