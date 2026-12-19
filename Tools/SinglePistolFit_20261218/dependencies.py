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
    pending=[]
    for folder in ('PistolFamily/R3/M1911/Single','PistolFamily/R3/M1911/Left','NightjarN9/R5/Single','PitViper2011/Integrated20261002/Single','PistolFamily/R3/PitViper2011/Single','PistolFamily/R3/PitViper2011/Left'):
        base=live/'Weapons'/folder
        pending+=list(base.glob('*.uasset'))
        if 'Integrated' not in folder:pending+=list((base/'Animations').glob('*.uasset'))
    known=set();original={}
    while pending:
        f=pending.pop()
        if f in known or not f.is_file():continue
        known.add(f);p=f.relative_to(live)
        mirror(f,stage/p)
        if p.stem.startswith(('SK_','A_')):original[p.as_posix()]=digest(f);mirror(f,lab/'Before/Content'/p)
        for ext in ('.uexp','.ubulk'):
            if f.with_suffix(ext).exists():mirror(f.with_suffix(ext),stage/p.with_suffix(ext))
        for ref in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+',f.read_bytes())):
            k=ref.decode()[6:]
            if '/Animations/' not in k and not k.startswith('Maps/') and '/Audio/' not in k:pending.append(live/(k+'.uasset'))
    (job/'inputs.json').write_text(json.dumps(original,indent=2))
    print('isolated',len(known))
if __name__=='__main__':prepare()
