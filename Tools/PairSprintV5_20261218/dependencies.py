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
def prepare():
    job.mkdir(exist_ok=True,parents=True)
    paths=['Weapons/M4InfimaRigV4/BC_M4Viewmodel','Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l']
    for side in ['r','l']:
        paths.extend(['Weapons/PistolFamily/R3/'+tag+'/'+side+'/SK_Dual_'+stem+'_'+side for tag,stem in [('M1911','N9'),('DesertEagle','DE50')]])
        paths.append('Weapons/PitViper2011/Integrated20261002/Dual/'+side+'/SK_Dual_PitViper2011_'+side)
    pending=[live/(path+'.uasset') for path in paths]
    known=set();original={}
    while pending:
        f=pending.pop()
        if f in known or not f.is_file():continue
        known.add(f);p=f.relative_to(live)
        mirror(f,stage/p)
        if p.stem.startswith(('SK_','A_')):original[p.as_posix()]=digest(f)
        for ext in ('.uexp','.ubulk'):
            if f.with_suffix(ext).exists():mirror(f.with_suffix(ext),stage/p.with_suffix(ext))
        for ref in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+',f.read_bytes())):
            k=ref.decode()[6:]
            if '/Animations/' not in k and not k.startswith('Maps/') and '/Audio/' not in k:pending.append(live/(k+'.uasset'))
    (job/'inputs.json').write_text(json.dumps(original,indent=2))
    print('isolated',len(known))
if __name__=='__main__':prepare()
