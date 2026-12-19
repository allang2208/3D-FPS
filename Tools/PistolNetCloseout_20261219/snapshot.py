"""Make an immutable snapshot of the production inputs and a private UE asset host."""
from pathlib import Path
import shutil,hashlib,json,re,os
tool=Path(__file__).resolve().parent
root=tool.parents[1]
job=root/'Work'/tool.name
art=Path('F:/FPSGAMEData/ArtProduction')/tool.name
stage=art/'Stage/Content'
live=root/'Content'
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def copy(f,d):
    d.parent.mkdir(exist_ok=True,parents=True)
    with f.open('rb') as a,d.open('xb') as b:shutil.copyfileobj(a,b,1024*1024)
def main():
    job.mkdir(parents=True,exist_ok=True)
    weapons=live/'Weapons'
    selected=[]
    for family in ('PistolFamily/R3','DesertEagle','PitViper2011','G18','M1911','NightjarN9/R5/Assembly','TacticalSuppressor20260913/M1911','DroppedMagazines_20261218'):
        for f in (weapons/family).rglob('*.uasset'):
            if not f.stem.startswith(('SK_','SM_')) or f.stem.endswith(('_Skeleton','_PhysicsAsset')):continue
            if family.startswith('Dropped') and f.stem[11:] not in ['m1911','pit_viper2011','g18','desert_eagle']:continue
            if f.stem.startswith('SK_'):
                if family=='M1911' or (family=='G18' and 'X13_R2_20261218' not in f.parts):continue
                if family=='DesertEagle' and 'R12' in f.parts:continue
            selected.append(f)
    for stem in ['G18','PitViper2011']:
        for side in ('l','r'):
            selected.append(weapons/'DualPistolMagazineDrop20261022'/f'SM_{stem}_Magazine_{side}.uasset')
    config=json.loads((live/'ColdSteelData/modular_outfits.json').read_text(encoding='utf-8-sig'))
    wear=set()
    for c in [config,config['body_variants']['kaitlin']]:
        for k in ['ue_heavy_tactical_gloves','ue_heavy_tactical_vest']:
            for field in ['rig_meshes','owner_body_meshes']:
                for sub,val in c['items'][k].get(field,{}).items():
                    if k.endswith('gloves') or sub in ('Jason','Kaitlin','M1911','M1911_l','M1911_r'):
                        wear.add(live/(val.split('.')[0][6:]+'.uasset'))
    selected.extend(sorted(wear))
    motion=sorted((weapons/'PistolFamily/R3/Melee_20261219').rglob('A_*.uasset'))
    pending=list(selected)+motion
    inputs={};textures=set();seen=set();missing=set()
    while pending:
        f=pending.pop()
        if f in seen:continue
        seen.add(f)
        if not f.exists():missing.add(f.relative_to(live).as_posix());continue
        rel=f.relative_to(live)
        dest=stage/rel
        if not dest.exists():copy(f,dest)
        if f in selected:inputs[rel.as_posix()]=sha(dest)
        for ext in ('.ubulk','.uexp','.uptnl'):
            other=f.with_suffix(ext)
            if other.exists() and not dest.with_suffix(ext).exists():copy(other,dest.with_suffix(ext))
        if f.name.startswith(('T_','TX_')):
            textures.add(rel.as_posix());continue
        if f.stat().st_size>100*1024**2:continue
        for pkg in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+',f.read_bytes())):
            s=pkg.decode('ascii')[6:]
            if s.startswith(('Maps/','Developers/')) or any(x in s for x in ('/Animations/','/Audio/')):continue
            pending.append(live/(s+'.uasset'))
    (job/'inputs.json').write_text(json.dumps(dict(meshes=inputs,motion=[p.relative_to(live).as_posix() for p in motion],textures=sorted(textures),missing=sorted(missing)),indent=2))
    print(len(inputs),len(textures),len(seen),len(missing))
if __name__=='__main__':main()
