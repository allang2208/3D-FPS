"""Create an independent content root using only existing dependencies and a frozen before-set."""
from pathlib import Path
import hashlib,json,shutil,re
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
art=Path('F:/FPSGAMEData/ArtProduction');work=art/tool.name
stage=work/'Stage'/'Content';live=project/'Content';before=work/'Before'/'Content'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def copy_once(a,b):
    b.parent.mkdir(exist_ok=True,parents=True)
    if not b.exists():shutil.copy2(a,b)
    elif digest(a)!=digest(b):raise FileExistsError(b)
def inputs():
    original=json.loads((art/'PitViper/SurfaceRecovery20261121/readback.json').read_text(encoding='utf-8-sig'))['meshes']
    manifest=json.loads((job/'Export/manifest.json').read_text())
    names=[x['mesh'] for x in manifest['models'].values()]+list(json.loads((job/'Export/Grips/overlays.json').read_text()))
    bind={k.split('.')[0]:v for k,v in original.items() if k.split('.')[-1] in names}
    if len(bind)!=5:raise ValueError(names)
    pending=['/Game/Weapons/WeaponSurface/Master/M_WeaponSurface'];known=set(bind)
    old={}
    for key,row in bind.items():
        rel=key[6:]+'.uasset'
        copy_once(live/rel,before/rel)
        old[rel]=digest(before/rel)
        if '/SK_' in key:pending.append(key+'_Skeleton')
        for slot,v in row.items():
            if '/SM_' in key or 'Manny' in slot or 'tritium' in slot:pending.append(v.split('.')[0])
    while pending:
        key=pending.pop()
        if key in known:continue
        known.add(key)
        p=Path(key[6:]+'.uasset')
        if not (live/p).is_file():continue
        copy_once(live/p,stage/p)
        for suffix in ('.ubulk','.uexp','.uptnl'):
            path=p.with_suffix(suffix)
            if (live/path).exists():copy_once(live/path,stage/path)
        for ref in set(re.findall(rb'/Game/[-A-Za-z_0-9/]+',(live/p).read_bytes())):
            s=ref.decode('ascii')
            if '/Animations/' not in s and not s.startswith('/Game/Maps/'):pending.append(s)
    (job/'inputs.json').write_text(json.dumps(dict(bindings=bind,original=old),indent=2))
    print('PV2 / dependencies staged. Frozen before-set:',len(old))
if __name__=='__main__':inputs()
