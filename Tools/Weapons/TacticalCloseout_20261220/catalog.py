from pathlib import Path
import json,hashlib,re,shutil
home=Path(__file__).resolve().parent
root=home.parents[2]
A=Path('F:/FPSGAMEData/ArtProduction');B=A/home.name
C=root/'Content';stage=B/'Stage';W=root/'Work'/home.name
def save(p,s):p.write_text(json.dumps(s,ensure_ascii=False,indent=1),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
receipts={'RL':'RedLaser_20261219/Game_R4','BL':'BlessedLaser_20261219/Game_R3','FL':'Flashlight_20261220/Game_R3','M4':'M4EnergyAccelerator_20261213/Game_R6','HK':'HK416TacticalSeat_20261219/Contact_R1','191':'QBZ191TacticalSeat_20261219/Contact_R1','762':'A762TacticalSeat_20261219/Contact_R1','R3':'RailLock_20261219/Direct_R3','ASH':'ASH12DirectFit_20261219/Game_R3','Grip':'ResonancePose_20261220/Game_R2','M16':'M16DirectFit_20261220/Game_R3','Retired':'RailLock_20261219/Wrap_R2'}
def rel(path):
    s=path.replace(chr(92),'/').removeprefix('/Game/').removeprefix('F:/FPSGAMEData/Content/')
    s=s.split('.')[0]
    if not re.fullmatch('Weapons/[A-Za-z0-9_/-]+',s):raise RuntimeError(path)
    return s+'.uasset'
def targets():
    out={}
    for tag,folder in receipts.items():
        d=read(A/folder/'published.json')
        batch=d.get('files') or d.get('packages') or d.get('assets')
        for f in batch:
            if isinstance(f,str):v=f
            else:v=next(f[x] for x in ['asset','package','path','rel'] if x in f)
            out[rel(v)]=tag
        if tag=='M4':out[rel(d['asset'])]=tag
    for p in (C/'Weapons/QBZ191/TacticalSeat20261219').rglob('*.uasset'):out[p.relative_to(C).as_posix()]='191'
    for k,x in read(A/'ResonancePose_20261220/Game_R2/routes.json').items():
        if k.startswith(('ash12_','hk416_','a762_','m4a1_','qbz191_','m16a2_')):
            out.setdefault(rel(x['mesh']),'Host')
    return out
def stage_inputs():
    from collections import Counter
    out=targets();missing=[]
    print('By source',Counter(out.values()),flush=True)
    queue=list(out);receipt={}
    (stage/'Config').mkdir(parents=True,exist_ok=True)
    (stage/'InspectSeats.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':p,'Enabled':True} for p in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
    (stage/'Config/DefaultEngine.ini').write_text('[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n')
    total=0
    while queue:
        r=queue.pop()
        if r in receipt:continue
        s=C/r
        if not s.is_file():
            if r in out:missing.append(r)
            continue
        if len(receipt)>2200:raise RuntimeError('Unexpected graph')
        d=stage/'Content'/r
        d.parent.mkdir(parents=True,exist_ok=True)
        if not d.exists():shutil.copy2(s,d)
        if r in out and sha(s)!=sha(d):raise RuntimeError(r+' has changed')
        receipt[r]=sha(d);total+=d.stat().st_size
        with s.open('rb') as h:data=h.read(300000)
        for q in set(re.findall(rb'/Game/([a-zA-Z0-9_/-]+)',data)):
            if q.startswith(b'/'):continue
            dep=q.decode()+'.uasset'
            if dep in out or Path(dep).name.startswith(('SM_','SK_','A_','NS_','BP_','LS_','DA_Anim')):continue
            queue.append(dep)
    save(B/'catalog.json',out);save(B/'seed.json',receipt);save(B/'missing.json',missing)
    print('Seeded',len(receipt),'MiB',round(total/1048576),'missing',len(missing),missing[:2])
if __name__=='__main__':stage_inputs()
