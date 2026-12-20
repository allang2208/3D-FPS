"""Build a motion-specific, event-aligned foley mix. No Fire/Reflection layers."""
from paths715 import *
import numpy as np,re,math,io,json,sys,hashlib
import soundfile as sf
from scipy.signal import resample_poly
from ingest import arc,index,script
root=assets/'Audio';root.mkdir(exist_ok=True,parents=True)
plan=json.loads((job/'Timeline.json').read_text())
base=Path(os.environ.get('FPS_GMOD_BASE',arc.parents[1]/'2459720887'/'gmpublisher.gma'))
def archive(p):
    with p.open('rb') as f:title,files,start=index(f)
    def data(name):
        offset,size,_=files[name.lower()]
        with p.open('rb') as stream:
            stream.seek(start+offset);return stream.read(size)
    return data,files
aliases={}
for path,key in [(arc,'weapon_iw9_pi_swhiskey_plr.all.lua'),(base,'mw_sounds_foley.lua')]:
    get,entries=archive(path)
    module='lua/weapons/mg_base/modules/sounds/'+key
    text=script(get(module))
    for row in re.split(r'\bsound\.Add\s*\(',text)[1:]:
        n=re.search(r'\bname\s*=\s*"([^"]+)"',row)
        if not n:continue
        variants=re.findall(r'"([^"]+\.(?:ogg|wav|mp3))"',row,re.I)
        gain=re.search(r'\bvolume\s*=\s*([\d.]+)',row)
        aliases[n[1].lower()]=(module,variants,float(gain[1]) if gain else 1.,get,path.parent.name,entries)
rate=48000
events=[];unresolved=[]
def render(clip,ordinal):
    key=clip['key'];seq=clip['sequence']
    triggers=[(cycle*clip['duration'],alias,'MDL 5004') for cycle,ev,alias in clip['events'] if ev==5004]
    if seq=='fire_pre':triggers.insert(0,(0.,'swhiskey_trig','SWEP.Trigger.PressedSound'))
    # No double playback of old 357/Small callbacks on top of the embedded 5004 events.
    buf=np.zeros((round((clip['duration']+.33)*rate),2))
    rows=[]
    for time,alias,binding in triggers:
        if alias.lower() not in aliases:
            unresolved.append([key,alias]);continue
        module,variants,gain,get,origin,entries=aliases[alias.lower()]
        available=[k for k in variants if ('sound/'+k).lower() in entries]
        num=int(key[-2:])-1 if seq.startswith('melee_') else ordinal
        if not available:unresolved.append([key,alias]);continue
        member='sound/'+available[num%len(available)]
        raw=get(member);audio,hz=sf.read(io.BytesIO(raw),always_2d=True)
        if audio.shape[1]==1:audio=np.repeat(audio,2,axis=1)
        if hz!=rate:
            d=math.gcd(rate,hz);audio=resample_poly(audio,rate//d,hz//d,axis=0)
        onset=np.flatnonzero(np.max(abs(audio),axis=1)>.001)
        start=round(time*rate);count=min(len(audio),len(buf)-start)
        balance=.28 if alias.startswith('Viewmodel.') else .84
        buf[start:start+count]+=audio[:count]*gain*balance
        rows.append(dict(alias=alias,binding=binding,time_s=time,archive=origin,module=module,member=member,sha256=hashlib.sha256(raw).hexdigest(),available=available,volume=gain,mix=balance,original_hz=hz,leading_s=onset[0].item()/rate if len(onset) else None,trim_start=0.,tail_cut_s=(len(audio)-count)/rate))
    peak=float(abs(buf).max());level=min(1.,.92/max(peak,.00001))
    buf[-480:]*=np.linspace(1,0,480)[:,None]
    sf.write(root/(key+'.wav'),buf*level,rate,subtype='PCM_24')
    return dict(take=key,level=level,events=rows,lua_reference_only=clip['lua'])
for i,c in enumerate(plan['clips']):events.append(render(c,i))
(root/'Events.json').write_text(json.dumps(dict(rate=rate,events=events,missing=unresolved,rule='Original viewmodel 5004 layers plus SWEP trigger only. Alternate Lua aliases retained in metadata.'),indent=2))
print('WAV',len(events),'unresolved source cues',unresolved,flush=True)
