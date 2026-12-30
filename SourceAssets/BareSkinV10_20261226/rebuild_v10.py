"""Offline reconstruction from a single V10 package. Never publishes to Content or runs UE."""
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
DATA = ROOT/'Foundation'
RIGS = DATA/'Profiles'
SOURCE_FILES = (
    'sculpt.py','joint.py','hand_basis.py','hand_correctives.py','meshio10.py',
    'flex_solve.py','paths10.py','derive.py','verify.py','bindings_replay.py',
    'pack_source.py','export_ready.py','finish.py','knuckle.py','study.py',
    'native.py','check_native.py','apply_blender_keys.py','arm_fingerprint.py',
)


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def write(path, data):
    with path.open('x',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write('\n')


def copy(src, dst):
    check(src.resolve(strict=True)==src and src.is_relative_to(ROOT),str(src))
    dst.parent.mkdir(exist_ok=True,parents=True)
    with src.open('rb') as f, dst.open('xb') as g:
        shutil.copyfileobj(f,g,4*1024**2)
    check(digest(src)==digest(dst),str(dst))


def corrections(dest, include_packages):
    index=load(DATA/'Corrections/installed.json')
    rose=load(DATA/'Corrections/Rose.json')
    check(index['tag']=='Topology11-R12','Expected R12 correction data')
    table={x['file']:x['sha256'] for x in index['by_asset'] if x.get('file')}
    check(len(table)==183 and table[rose['file']]==rose['after'],'Missing updated Rose bank')
    layout=load(RIGS/'layout.json')
    check({v['key']:v['path'] for v in index['by_asset']}=={k:v['pk'] for k,v in layout.items()},'Mismatched weapon mapping')
    for name,expected in table.items():
        src=DATA/'Corrections/Tables'/name
        check(src.name==name and digest(src)==expected,'Bank '+name)
        if include_packages:
            copy(src,dest/'Delivery/Content/ColdSteelData/FirstPersonArms/V10'/name)
    if include_packages:
        for f in (DATA/'MaterialProfile').rglob('*.uasset'):
            copy(f,dest/'Delivery/Content'/f.relative_to(DATA/'MaterialProfile'))
    return {'banks':len(table),'corrected_rose':rose['file'],'native_without_table':sum(not x.get('file') for x in index['by_asset'])}


def isolate(trial):
    # Enforce the file boundary in the offline authoring interpreter.
    # Blender is a separate process and receives only the fresh native inputs.
    def guard(event,args):
        if event!='open' or not isinstance(args[0],(str,bytes)):
            return
        path=Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(trial):
            return
        if path.is_relative_to(RIGS) and not any(k in str(args[1]) for k in ('w','+','a','x')):
            return
        if path.drive.lower() in ('d:','f:','y:') and not path.is_relative_to(Path(sys.base_prefix).resolve()):
            raise RuntimeError('Outside replay workspace: '+str(path))
    sys.addaudithook(guard)


def run_cpu(trial, keep):
    root=trial/'SourceAssets'/ROOT.name
    os.chdir(root)
    sys.path.insert(0,str(root))
    os.environ['FPS_HAND_V10_REPLAY']='1'
    os.environ['FPS_HAND_V10_KEEP']='1' if keep else '0'
    os.environ['FPS_HAND_V10_PROFILES']=str(RIGS)
    isolate(trial)
    for script in ('sculpt','joint','bindings_replay','pack_source','export_ready','finish','knuckle'):
        runpy.run_path(str(root/(script+'.py')),run_name='__main__')


def launch(argv, log, folder):
    flags=subprocess.CREATE_NO_WINDOW|subprocess.IDLE_PRIORITY_CLASS if os.name=='nt' else 0
    with log.open('xb') as out:
        result=subprocess.run(argv,cwd=folder,stdout=out,stderr=subprocess.STDOUT,creationflags=flags)
    check(result.returncode==0, 'See '+str(log))


def build(opts):
    check(re.fullmatch(r'[a-zA-Z0-9_-]{1,56}',opts.name),'Use a short new work folder name')
    parent=ROOT.parents[1]/'Work'
    trial=parent/opts.name
    check(trial.resolve()==trial and not trial.exists(),'A new unlinked Work directory is required')
    check(opts.blender.is_file(),'Blender 5.1 required')
    trial.mkdir(parents=True)
    staged=trial/'SourceAssets'/ROOT.name
    work=trial/'Work'/ROOT.name
    work.mkdir(parents=True)
    write(work/'replay.json',{'offline':True,'profiles':192})
    inventory=load(DATA/'inventory.json')
    for key,h in inventory['files'].items():
        f=ROOT/key
        check(f.resolve()==f and f.is_relative_to(ROOT) and digest(f)==h,'Unexpected source revision '+key)
    for name in SOURCE_FILES:
        copy(ROOT/name,staged/name)
    for name in ('surface.npz','surface_mask.png','rig.json','Armature.json','Armature.blend','expected.json'):
        copy(DATA/name,staged/'Foundation'/name)
    for f in RIGS.rglob('*'):
        if f.is_file() and f.relative_to(RIGS).parts[0] not in ('export','check'):
            copy(f,work/f.relative_to(RIGS))
    for name in ('T_BareSkinV10_Colour.png','T_BareSkinV10_Masks.png'):
        copy(ROOT/'Textures'/name,work/'Bake'/name)
    copy(DATA/'normal_gl16.png',work/'Bake/normal_gl16.png')
    correction=corrections(trial,opts.include_packages)
    launch([sys.executable,'-B','-I',str(Path(__file__).resolve()),'--cpu',str(trial)]+
           (['--keep-patches'] if opts.keep_patches else []),trial/'cpu.log',trial)
    derived=load(work/'binding_readback.json')
    check(len(derived)==192 and all(t['match'] for t in derived.values()),'Binding reconstruction')
    products=load(DATA/'products.json')
    for name,h in products.items():
        check(digest(staged/name)==h,'Product mismatch '+name)
    cmd=[str(opts.blender.resolve()),'-b','--factory-startup','--disable-autoexec','-t','1','--python-exit-code','1']
    for stage in ('study','native','check_native','arm_fingerprint'):
        command=cmd+['--python',str(staged/(stage+'.py'))]
        if stage=='arm_fingerprint':
            command+=['--',str(staged/'Master/M4_BareArmsV10.blend'),str(trial/'native.json')]
        launch(command,trial/(stage+'.log'),trial)
    actual=load(trial/'native.json');expected=load(DATA/'native_reference.json')
    check(actual==expected,'Native differences: '+str([k for k in expected if actual.get(k)!=expected[k]]))
    result=dict(version='V10',bindings=len(derived),swap=sum(t['kind']=='swap' for t in derived.values()),
                glove_boundaries=sum(t['glove'] for t in derived.values()),products=products,
                vertices=actual['vertices'],triangles=actual['triangles'],bones=len(actual['bones']),
                skin_groups=len(actual['groups']),uv_sets=len(actual['uv']),correctives=len(actual['keys'])-1,
                corrections=correction,native_match=True,profile_inputs=len(inventory['files']),
                assets_published=False,elapsed_s=round(time.monotonic()-start,2))
    write(trial/'result.json',result)
    print(trial/'result.json',flush=True)


if __name__=='__main__':
    start=time.monotonic()
    if not __debug__:
        raise RuntimeError('Do not disable reconstruction assertions')
    if os.name=='nt':
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMBA_NUM_THREADS'):
        os.environ[key]='1'
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name',default='Hands_'+time.strftime('%Y%m%d_%H%M%S'))
    parser.add_argument('--blender',type=Path,default=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
    parser.add_argument('--keep-patches',action='store_true',help='Keep all derived binary inputs instead of four core files')
    parser.add_argument('--include-packages',action='store_true',help='Copy skin resources and banks into isolated Delivery, never live Content')
    parser.add_argument('--cpu',type=Path,help=argparse.SUPPRESS)
    options=parser.parse_args()
    if options.cpu:
        workspace=options.cpu.resolve(strict=True)
        check(workspace.parent==ROOT.parents[1]/'Work' and (workspace/'Work'/ROOT.name/'replay.json').is_file(),'Invalid replay')
        run_cpu(workspace,options.keep_patches)
    else:
        build(options)
