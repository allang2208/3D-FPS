"""Match pistol axes to GetViewmodelBaseRotation and use uncropped bounds for detached studio followers."""
from pathlib import Path
import os, sys,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from routes import *
r=here/'review.py'
exec(compile(r.read_text(encoding='utf8').split('# Warm all four')[0],str(r),'exec'))
selected=['DW715_l','DW715','DW715_r','M1911_l','M1911','M1911_r','Body','Bow','Traversal','Super90','FrostArms']
for v in ('Before','R2'):
    out=review/v
    log=read(out/'poses.json')
    manifest=read(out/'cameras.json')
    old=work2/'FirstStudio'/v
    old.mkdir(parents=True,exist_ok=True)
    for key in ('poses.json','cameras.json'):
        if not (old/key).exists():shutil.copy2(out/key,old/key)
    mo=read(batch/'Before/modular_outfits.json' if v=='Before' else batch/(v+'.json'))
    for rig in selected:
        for k in [rig+'_Eye',*[rig+'_'+s for s in sides(rig)]]:
            if (out/(k+'.png')).exists() and not (old/(k+'.png')).exists():shutil.copy2(out/(k+'.png'),old/(k+'.png'))
        arm_views(rig,paths[rig],rig,.15)
    # The full kit is captured again after material residency to remove cold shader artifacts, on both sides.
    world_set('Kaitlin')
    u.log('R2_ARM Reframe '+v+' done')
