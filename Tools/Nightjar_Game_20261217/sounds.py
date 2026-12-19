"""R5 source events. Interruptible mechanical cues and one-shot player reports."""
from recipe import *
from ingest import reader
import soundfile as sf,hashlib,io
from scipy.signal import resample_poly
from math import gcd
get,_=reader()
out=export/'Audio';out.mkdir(exist_ok=True)
def emit(k,w):
    sf.write(out/('S_N9_'+k+'.wav'),np.clip(w,-.99,.99),48000,subtype='PCM_16')
times={}
data=json.load(open(approved/'SoundEvents.json',encoding='utf8'))['clips']
for role,k in dict(Fire='fire',FireLast='fire_last',Equip='draw',EquipEmpty='draw_empty',Inspect='inspect',InspectEmpty='inspect_empty',Reload='reload',Empty='reload_empty').items():
    clip=data[k];mix,hz=sf.read(approved/'Audio'/(k+'.wav'),always_2d=True)
    emit(role,mix)
    if k.startswith('fire'):continue
    times[role]=[]
    for i,e in enumerate(clip['events']):
        src=get(e['file'])
        if hashlib.sha256(src).hexdigest()!=e['sha256']:raise ValueError(e['file'])
        x,h=sf.read(io.BytesIO(src),always_2d=True)
        if h!=48000:x=resample_poly(x,48000//gcd(h,48000),h//gcd(h,48000),axis=0)
        if x.shape[1]==1:x=np.tile(x,(1,2))
        x*=clip['gain']*e['gain']
        emit(role+str(i),x)
        times[role].append(e['seconds'])
        alias={('reload',1):'MagOut',('reload',5):'MagInsert',('reload',7):'MagSeat',('reload_empty',6):'ChargePull',('reload_empty',7):'ChargeRelease'}.get((k,i))
        if alias:emit(alias,x)
(export/'Cues.json').write_text(json.dumps(times,indent=2))
print({k:len(v) for k,v in times.items()})
