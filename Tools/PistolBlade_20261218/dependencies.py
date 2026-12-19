from pathlib import Path
import re,shutil,hashlib,json
tool=Path(__file__).resolve().parent;root=tool.parents[1];job=root/'Work'/tool.name
lab=Path('F:/FPSGAMEData/ArtProduction')/tool.name
stage=lab/'Stage'/'Content';live=root/'Content'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def mirror(p,target):
    if target.exists():return
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
before=lab/'Before/Content'
host='Weapons/PitViper2011/'
paths={'single':host+'Integrated20261002/Single/SK_PitViper2011_Manny',
       'v5':host+'PairSprintV5_20261218/SK_Dual_PitViper2011_r',
       'mixed':host+'Mixed20261218/SK_Dual_PitViper2011_l',
       **{s:host+'Integrated20261002/Dual/'+s+'/SK_Dual_PitViper2011_'+s for s in ['l','r']}}
def prepare():
    maps=json.loads((job.parent/'ViperSlideRear_20261218/ue_import.json').read_text())['bindings']
    inputs={};old={};pending=[live/(host+'V2_20261218/Materials/M_PV2_Surface.uasset')]
    for side,rel in paths.items():
        f=rel+'.uasset'
        mirror(live/f,before/f);old[f]=digest(before/f)
        reference=paths['l'] if side=='mixed' else paths['r'] if side=='v5' else rel
        skeleton=reference+'_Skeleton'
        bindings=maps['/Game/'+reference]
        inputs[side]=dict(target='/Game/'+rel,sk='/Game/'+skeleton,materials=bindings)
        pending.append(live/(skeleton+'.uasset'))
        for value in bindings.values():pending.append(live/(value.split('.')[0][6:]+'.uasset'))
    known={live/(k+'.uasset') for k in paths.values()}
    while pending:
        f=pending.pop()
        if f in known or not f.is_file():continue
        known.add(f);p=f.relative_to(live)
        mirror(f,stage/p)

        for ext in ('.uexp','.ubulk'):
            if f.with_suffix(ext).exists():mirror(f.with_suffix(ext),stage/p.with_suffix(ext))
        for ref in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+',f.read_bytes())):
            k=ref.decode()[6:]
            if '/Animations/' not in k and not k.startswith('Maps/') and '/Audio/' not in k:pending.append(live/(k+'.uasset'))
    (job/'inputs.json').write_text(json.dumps(dict(rigs=inputs,original=old),indent=2))
    print('Original mesh backups',len(old),flush=True)
if __name__=='__main__':prepare()
