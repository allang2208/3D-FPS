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
    cfg=json.loads((live/'ColdSteelData/modular_outfits.json').read_text(encoding='utf-8-sig'))
    meshes={}
    def add(v):
        if v and v.startswith('/Game/'):meshes[v]=live/(v.split('.')[0][6:]+'.uasset')
    for body,c in [('Jason',cfg),('Kaitlin',cfg['body_variants']['kaitlin'])]:
        for k,p in c['profiles'].items():
            rig=p.get('rig_profile')
            if rig in ('Body',body):
                add(k)
                add(p.get('base'))
                add(p.get('native_bare_skin'))
            if rig in ('M1911','M1911_l','M1911_r','M4'):add(p.get('native_bare_skin'))
        for item in ('ue_heavy_tactical_gloves','ue_heavy_tactical_vest','ue_modern_tactical_gloves'):
            for sub in ('rig_meshes','owner_body_meshes'):
                for k,p in c['items'][item].get(sub,{}).items():
                    if k in ('M1911','M1911_l','M1911_r',body,'Body','M4'):add(p)
    selected=list(set(meshes.values()))
    pending=list(selected)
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
    (job/'inputs.json').write_text(json.dumps(dict(meshes=inputs,textures=sorted(textures),missing=sorted(missing)),indent=2))
    print(len(inputs),len(textures),len(seen),len(missing))
if __name__=='__main__':main()
