"""Prepare the R2 take list, the factory 715 skeleton and separate GMod contact sounds."""
from pathlib import Path
import json,hashlib,io,shutil,os,sys,re
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
tool=Path(__file__).resolve().parent
project=tool.parents[2];work=project/'Work'/tool.parent.name/tool.name
production=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
art=production/'SourceAssets/Weapons'/tool.parent.name
src=art/'R2';batch=production/tool.parent.name/tool.name;stage=batch/'Stage/Content'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    sys.path.insert(0,str(project/'Tools/GModMotion'))
    import inventory
    work.mkdir(exist_ok=True,parents=True)
    dst=art/tool.name/'Audio';dst.mkdir(exist_ok=True,parents=True)
    gma=Path(os.environ['FPS_GMOD_PISTOLS'])
    with gma.open('rb') as f:meta,items,base=inventory.index(f)
    def get(k):
        offset,size,_=items[k]
        with gma.open('rb') as f:f.seek(base+offset);return f.read(size)
    cue='p26_pi_swhiskey_reload_1_bulletin'
    sounds={'SingleSeat':('reloads/'+cue,.468,.748),'Hammer':('fire/weap_swhiskey_fcg_prefire_plr_01',0,.3),
        'FirstRaise':('reloads/p26_pi_swhiskey_raise_first_rattle',0,1.24),
        'FirstClose':('reloads/p26_pi_swhiskey_raise_first_cyinderclose',0,.75),
        'Draw':('reloads/p26_pi_swhiskey_raise_rattle',0,.7),'Holster':('reloads/p26_pi_swhiskey_drop_rattle',0,.35)}
    rows={}
    for key,(name,start,stop) in sounds.items():
        member='sound/zeron/swhiskey/'+name+'.ogg'
        b=get(member)
        v,h=sf.read(io.BytesIO(b),dtype='float64',always_2d=True)
        y=v[round(h*start):round(h*stop)]
        # Keep the sharp one-round contact and natural ring. Discard the earlier handling hits.
        y=resample_poly(y,48000,h,axis=0)
        n=min(48,len(y)//4);y[:n]*=np.linspace(0,1,n)[:,None]
        n=min(600,len(y)//4);y[-n:]*=np.linspace(1,0,n)[:,None]
        gain=min(1.,.89/max(.0001,float(abs(y).max())))
        target=dst/('S_DW715_'+key+'.wav')
        sf.write(target,y*gain,48000,subtype='PCM_24')
        rows[key]=dict(file=target.name,source=member,source_sha256=hashlib.sha256(b).hexdigest(),cut_s=[start,min(stop,len(v)/h)],gain=gain,sha256=digest(target))
    info=dict(workshop=3529260905,model='models/zeron/v_swhiskey.mdl',lua='lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_swhiskey_plr.all.lua',event_5004=cue,seat='reload_1 -> bullet in, final attack .473 s; ~5 ms after cut',clips=rows)
    (dst/'source.json').write_text(json.dumps(info,indent=2))
    plan=json.loads((src/'Timeline.json').read_text())
    names=np.load(src/'Calibration/Contact.npz')['names'].tolist()
    weights={r['action']:np.load(src/'Actions'/(r['key']+'.npz'))['weights'].tolist() for r in plan['clips']}
    (work/'curves.json').write_text(json.dumps(dict(names=names,weights=weights,fps=plan['fps'])))
    content=project/'Content'
    queue=[content/(n+'.uasset') for n in ['Weapons/M4InfimaRigV4/BC_M4Viewmodel','Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny','Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton']]
    seen=set()
    while queue:
        p=queue.pop()
        if p in seen or not p.is_file():continue
        seen.add(p)
        to=stage/p.relative_to(content);to.parent.mkdir(exist_ok=True,parents=True)
        for suffix in ('.uasset','.uexp','.ubulk'):
            if p.with_suffix(suffix).exists() and not to.with_suffix(suffix).exists():shutil.copy2(p.with_suffix(suffix),to.with_suffix(suffix))
        for n in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+',p.read_bytes())):
            name=n.decode()[6:]
            if name.startswith(('Weapons/DanWesson715/','Weapons/M4InfimaRigV4/')) and '/Animations/' not in name and '/Audio/' not in name and '/Attachments/' not in name:
                queue.append(content/(name+'.uasset'))
    print('stage',len(seen),'clips',len(weights),'sounds',len(rows))
if __name__=='__main__':main()
