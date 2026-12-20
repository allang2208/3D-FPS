"""Collect the production animation, actual weapon host mesh and required rig packages."""
from pathlib import Path
weapons={
 'm4a1':('M4HK416Replica/SK_M4_FoldingSights_HK416','M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_'),
 'hk416':('HK416/Reworked20260930/SK_HK416_Manny','M4A1_MW19_R8/HK416/Animations/A_HK416_MW19_'),
 'qbz191':('QBZ191/RearGrip20260913/SK_QBZ191_Manny','M4A1_MW19_R8/QBZ191/Animations/A_QBZ191_MW19_'),
 'akm':('AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative','AKMIntegration/SourceMatched/A_AKM_'),
 'a762':('A762/Integrated20260920/SK_A762_Manny','A762/Integrated20260920/Animations/A_A762_'),
 'm16a2':('M16A2/Gameplay20260919/SK_M16_Manny','M16A2/Gameplay20260919/Animations/A_M16_'),
 'ash12':('ASH12/Surface20260919/SK_ASH12_Surface','ASH12/Integrated20260917/Animations/A_ASH12_'),
 'pkm_lowpoly':('PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular','PKMLowpoly20260922/Animations/A_PKM_'),
 'm249':('M249/SK_M249_V7','M249/Animations/A_M249_'),
 'lmg201':('LMG201/Cover10/SK_LMG201_Cover10','LMG201/BeltFeed08/Animations/A_LMG201_'),
 'super90':('Super90/Cransh20261006/SK_Super90_V7','Super90/Cransh20261006/Animations/A_Super90_'),
 'm870':('M870/Tactical20261015/SK_M870_V7','M870/Tactical20261015/Animations/A_M870_'),
 'saiga12k':('Saiga12K/Detail20261018/SK_Saiga12K_Manny','Saiga12K/AKM_R1/Animations/A_S12K_AKM_'),
 'svd':('SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock','SVDDragunov20260922/Complete20260923/Animations/A_SVD_'),
 'svch':('SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights','SVDDragunov20260922/Complete20260923/Animations/A_SVD_'),
 'm24':('M24/MotionMagazine20261027/SK_M24_MotionV9','M24/MotionMagazine20261027/Animations/A_M24_')
}

import hashlib, json, re, shutil
tool=Path(__file__).resolve().parent
project=tool.parents[1]
job=project/'Work'/tool.name
stage=Path('F:/FPSGAMEData/ArtProduction')/tool.name/'Stage/Content'
content=project/'Content'
job.mkdir(parents=True,exist_ok=True)
models={}; stack=[]; packages={}
for tag,(mesh,prefix) in weapons.items():
    def path(name):
        f=Path('Weapons')/name
        stack.append(f)
        return '/Game/'+f.as_posix()
    model={'host':path(mesh),'clips':{}}
    for key in ('idle','aim','aim_idle','fire','fire_ads','aim_fire','fire_last'):
        base='M24/Hold20261027/Animations/A_M24_' if tag=='m24' and key in ('aim','idle') else prefix
        if (content/'Weapons'/(base+key+'.uasset')).is_file():
            model['clips'][key]=path(base+key)
    models['ue_'+tag]=model
while stack:
    path=stack.pop()
    rel=path.with_suffix('.uasset')
    f=content/rel
    if rel.as_posix() in packages or not f.is_file():continue
    raw=f.read_bytes()
    packages[rel.as_posix()]=hashlib.sha256(raw).hexdigest()
    for ext in ['.uasset','.ubulk','.uexp','.uptnl']:
        src=f.with_suffix(ext)
        if not src.is_file():continue
        dst=stage/rel.with_suffix(ext)
        dst.parent.mkdir(exist_ok=True,parents=True)
        if not dst.exists():shutil.copy2(src,dst)
    for link in set(re.findall(rb'/Game/[a-zA-Z0-9_/-]+',raw)):
        stem=link.decode()[6:]
        if 'skeleton' in stem.lower() or stem.rsplit('/',1)[-1].startswith(('SKEL_','SK_','IK_','RTG_')):
            stack.append(Path(stem))
(job/'inputs.json').write_text(json.dumps(dict(models=models,packages=packages),indent=2),encoding='utf-8')
print(len(models),'weapons',len(packages),'packages copied')
