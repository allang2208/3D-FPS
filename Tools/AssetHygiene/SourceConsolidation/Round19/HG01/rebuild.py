"""python rebuild.py <source weapons root> <new output directory> <blender executable>"""
import hashlib, json, shutil, subprocess, sys, os
from pathlib import Path
source, dest, blender = [Path(x).resolve() for x in sys.argv[1:]]
src=dest/'input'
dest.mkdir(parents=True, exist_ok=False)
src.mkdir()
de=source/'M1911DeadeyeBounty_20261227/RefExport'
sb=source/'M1911SplitBolt_20261227/MagRoundsUpgrade_20261228'
refs=[de/(i+'.fbx') for i in ['SK_N9_Manny','SK_N9_Left','SK_Dual_N9_l','SK_Dual_N9_r','SK_Dual_N9_MW19_l','SK_Dual_N9_MW19_r']]
parts={'split':[sb/'M1911_SB2_Retopo_TightRounds_Master.blend']+refs,'deadeye':[source/'M1911DeadeyeOpt_20261228/M1911_DE_OptMaster.blend',source/'M1911MagAndWindow_20261227/M1911_AlignedMags_Master.blend']+refs,'magazines':[sb/'M1911_PolymerMags_TightRounds.blend']}
manifest={}
for name, paths in parts.items():
    manifest[name]={}
    for p in paths:
        if not (src/p.name).exists():shutil.copyfile(p,src/p.name)
        manifest[name][p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
(src/'inputs.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
env=dict(os.environ,TEMP=str(dest),TMP=str(dest),BLENDER_USER_RESOURCES=str(dest/'settings'),PYTHONDONTWRITEBYTECODE='1')
for branch in parts:
    with (dest/(branch+'.log')).open('xb') as log:
        ret=subprocess.run([blender,'-b','-t','3','--factory-startup','--disable-autoexec','--offline-mode','--python-exit-code','1','-P',Path(__file__).resolve().with_name('hg_inputs.py'),'--',src,dest/branch,branch],cwd=dest,env=env,stdout=log,stderr=subprocess.STDOUT)
        print(branch,ret.returncode,flush=True)
        ret.check_returncode()
subprocess.run([sys.executable,Path(__file__).with_name("compare.py"),source,dest],check=True)
