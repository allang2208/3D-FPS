"""Recreate the shotgun fittings from declared production inputs in a new private tree.
From project root, run this file with -B -X utf8 and a new task name.
Effects are confined to Work/LongGunCloseout-20270101/SG/<name>.
"""
import argparse, ast, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[4]
FROOT = (PROJECT/'Content').resolve().parent
ART = 'FData/ArtProduction/SourceAssets/Weapons/'
TPS = 'Tools/Weapons/'
SRC = 'Source/FPSGAME/Weapons/'
LMG = TPS+'LMG201Upgrade_V3_20261221/'
CAD = TPS+'ShotgunMuzzles_20261226/'
CADOUT = ART+'ShotgunMuzzles_20261226/Model_R2/'
AP='AutumnPheasant_20261227/'
GRIP=AP+'Foregrips_R1/'
SHELL = 'SecondaryShield_20261227/'
GRIP_IN=ART+GRIP+'Source/'
MAKE725=TPS+'SessionCloseout_20261229/make725.py'
COMP=AP+'Competition_R1/'
GRIP_TOOLS=[TPS+GRIP+x+'.py' for x in ('apg','coordinates')]
GRIP_TOOLS += [TPS+COMP+x+'.py' for x in ('station','comp','retarget','models')]
DONORS=[ART+family+'_20261220/Model_R2/FBX_Fitted/'+sub+'Super90/SM_'+key+'_Super90_LOD0.fbx'
        for family,sub,key in [('ResonanceGrip','','HRX8M'),('VerticalGrips','vgr90s/','VGR90S'),
                              ('VerticalGrips','svf4k/','SVF4K'),('CantedGrip','','KAG45M'),('PrismHandstop','','PRX7H')]]
TOOLS725=GRIP_TOOLS+[TPS+AP+'Game_R2/refine.py',MAKE725]
INPUTS725=TOOLS725+DONORS+[GRIP_IN+'models.json',GRIP_IN+'source_poses.json',
        ART+'Super90_MW22_20261222/MannyRig/ue_super90_manny_probe.json',
        ART+AP+'Game_R1/Source/matrix.json',ART+AP+'Game_R1/Source/skeleton.json',
        ART+AP+'R6/AutumnPheasant.blend',ART+AP+'R6/Rig.json',ART+AP+'Fittings_R1/AP725_Fittings.blend',
        ART+AP+'Fittings_R1/Fittings.json',ART+SHELL+'Model_R2/SD01_Master.blend']
GOLD725=[GRIP_IN+'saved_ue.json',ART+SHELL+'Game_725/fit.json',ART+COMP+'saved.json',
         ART+COMP+'Source/poses_725.json',ART+COMP+'Source/grip_meshes.json']
HILO=CAD+'step1_build_shotgun_muzzles_hilo.py'
BAKE=CAD+'step2_bake_shotgun_muzzles_4k_pbr.py'
UV=LMG+'lmg201_v3_uv_packer.py'
MATERIALS=[HILO,BAKE,UV,LMG+'lmg201_v3_common.py',LMG+'lmg201_v3_mikk.py',TPS+'RedLaser_20261219/nest.py']
MESHES=['SM_CK12F_Choke','SM_BC12V_Birdcage','SM_SV12X_Suppressor','SM_SV12XLP_Suppressor','SM_DB12W_Duckbill']
GOLD=[CADOUT+x+'.json' for x in ('hilo_build_manifest','ue5_import_receipt','pbr_bake_manifest')]+[CADOUT+'Meshes/'+x+'.bin' for x in MESHES]
def src(s):
    p=Path(s)
    if p.is_absolute() or '..' in p.parts:
        raise ValueError(s)
    return FROOT/p.relative_to('FData') if p.parts[0]=='FData' else PROJECT/p

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read(p):
    return json.loads(p.read_text('utf-8-sig'))

def write(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def need(check,label):
    if not check:
        raise ValueError(label)

def stage(d, paths):
    files={}
    for s in dict.fromkeys(paths):
        p=src(s)
        q=d/s
        q.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,q)
        files[s]=sha(q)
        need(files[s]==sha(p),s)
    write(d/'source_sha256.json',files)

def adapt(p,changes):
    lines=p.read_text('utf8').splitlines(keepends=True)
    seen=[]
    for node in ast.parse(''.join(lines)).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1:
            key=getattr(node.targets[0],'id',None)
            if key in changes:
                need(node.end_lineno==node.lineno and key not in seen, key)
                lines[node.lineno-1]=key+'='+changes[key]+'\n'
                seen.append(key)
    need(set(seen)==set(changes),p)
    p.write_text(''.join(lines),encoding='utf8')

def run(d,name,command):
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('BLENDER_','PYTHON','FPS_'))}
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
               FPS_ART_WEAPONS=str(d/ART),TEMP=str(d),TMP=str(d),BLENDER_USER_CONFIG=str(d/'bl-config'))
    log=d/(name+'.log')
    with log.open('xb') as f:
        proc=subprocess.run(list(map(str,command)),cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:
        print(log.read_text('utf8',errors='replace')[-1100:],flush=True)
        raise RuntimeError(name)
    print(name,'done',flush=True)

def bl(d,name,p,*args):
    run(d,name,[BLENDER,'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2',
                '--python-exit-code','7','-P',d/p,'--',*args])

def muzzle(d):
    stage(d,MATERIALS)
    # Rebase only the author scripts in the private staging tree.
    adapt(d/HILO,dict(LMG_TOOLS='Path('+repr(str(d/LMG))+')',WORK_ROOT="Path('out')",PROD_ROOT="Path('editor')"))
    adapt(d/UV,dict(RL_DIR='Path('+repr(str(d/TPS/'RedLaser_20261219'))+')'))
    # No 4K texture rebake or icon work. Keep just the approved mesh writer.
    t=ast.parse((d/BAKE).read_text('utf8'))
    nodes=[n for n in t.body if (isinstance(n,ast.FunctionDef) and n.name=='export_ue_bin') or
           (isinstance(n,ast.Assign) and getattr(n.targets[0],'id',None)=='MESH_CONFIGS')]
    need(len(nodes)==2,'bin writer')
    writer='import json,numpy as np\nfrom pathlib import Path\n'+ '\n'.join(map(ast.unparse,nodes))
    (d/'unpack.py').write_text(
        'import sys,json,shutil\nfrom pathlib import Path\nsys.path.insert(0,'+repr(str(d/LMG))+')\n'
        'from lmg201_v3_uv_packer import unwrap_and_pack_npz\n'
        'for tag in json.loads(Path("out/hilo_build_manifest.json").read_text()):\n'
        '    w=Path("out")/tag\n'
        '    shutil.copyfile(w/"low_meta.json",w/"low.json")\n'
        '    unwrap_and_pack_npz(w,tag+"_Hero",gap=7,use_nest=True)\n',encoding='utf8')
    bl(d,'author',HILO)
    run(d,'uv',[sys.executable,'-I','-B',d/'unpack.py'])
    model=read(d/'out/hilo_build_manifest.json')
    for tag in model:
        bl(d,'normals-'+tag,LMG+'lmg201_v3_mikk.py',d/'out'/tag)
    (d/'bin.py').write_text(writer+'\n'+'''
for tag,m in json.loads(Path("out/hilo_build_manifest.json").read_text()).items():
    cfg=MESH_CONFIGS[tag]
    export_ue_bin(tag,cfg,Path('out')/tag,[Path('bin')/(cfg['sm_name']+'.bin')],
                  {"Muzzle":m["muzzle_socket_cm"],"AimGuide":m["aim_guide_socket_cm"]})
''',encoding='utf8')
    run(d,'serialize',[sys.executable,'-I','-B',d/'bin.py'])
    # Reference files enter only the comparison process, never the author process.
    expected=read(src(GOLD[0]))
    ue=read(src(GOLD[1]))['meshes']
    report={}
    for tag,r in model.items():
        need({k:v for k,v in r.items() if k!='seconds'}=={k:v for k,v in expected[tag].items() if k!='seconds'},tag)
        name=ue[tag]['ue_path'].split('/')[-1]+'.bin'
        built=d/'bin'/name
        gold=src(CADOUT+'Meshes/'+name)
        ref=sha(gold)
        digest=sha(built)
        report[tag]=dict(mesh=name,approved=ref,rebuilt=digest,identical=ref==digest,
                         high=r['high']['tris'],low=r['low']['tris'],sockets=ue[tag]['sockets'])
    write(d/'compared.json',report)
    need(len(report)==5 and all(v['identical'] for v in report.values()),'CAD exports changed')

def pheasant(d):
    stage(d,INPUTS725)
    need(sorted(ART+x for x in read(d/GRIP_IN/'models.json').values())==sorted(DONORS),'725 donor blend changed')
    out=d/'Work'/COMP/'Source'
    adapt(d/MAKE725,{'art':'base/'+repr(ART)})
    run(d,'retarget',[sys.executable,'-B','-s',d/TPS/COMP/'retarget.py'])
    bl(d,'forend',TPS+COMP+'models.py')
    bl(d,'shield',MAKE725)
    fit=read(d/ART/SHELL/'Game_725/fit.json')
    need(fit==read(src(GOLD725[1])),'725 clamp')
    saved=read(src(GOLD725[0]))
    poses=read(out/'poses_725.json')
    grips=read(out/'grip_meshes.json')
    skeleton=read(d/ART/AP/'Game_R1/Source/skeleton.json')['all_bones']
    need(poses.keys()==saved['poses'].keys() and grips.keys()==saved['meshes'].keys(),'725 families')
    for k,row in grips.items():
        need(saved['meshes'][k].endswith('.'+row['asset']) and (out/'Meshes'/(row['asset']+'.fbx')).is_file(),k)
    need(all(set(r['pose'])==set(skeleton) for r in poses.values()),'pose coverage')
    write(d/'compared.json',dict(armatures=len(poses),bones=len(skeleton),meshes=grips,shield=fit,
                                pose_sha256=sha(out/'poses_725.json')))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--part',choices=['muzzle','725','all'],default='all')
    p.add_argument('--blender',type=Path,default=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
    a=p.parse_args()
    BLENDER=a.blender.resolve(strict=True)
    need(re.fullmatch(r'[A-Za-z0-9_-]{1,72}',a.name),'new working name required')
    base=PROJECT/'Work/LongGunCloseout-20270101/SG'/a.name
    need(base.resolve()==base,base)
    base.mkdir(parents=True)
    if a.part in ('muzzle','all'):
        muzzle(base/'muzzle')
    if a.part in ('725','all'):
        pheasant(base/'725')
