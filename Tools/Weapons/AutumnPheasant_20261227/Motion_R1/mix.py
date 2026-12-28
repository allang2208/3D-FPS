"""Cut the local mechanical sound events on the same frame clock, no music."""
from decode import *
from scipy.signal import resample_poly
import soundfile as sf
import io,collections
R=48000
timeline=json.loads((FINAL/'Timeline.json').read_text(encoding='utf8'))
used=set(name.lower() for item in timeline for frame,name in item['sounds'])
lookup={};archives={};pick=collections.Counter()
for gma in (GMA_MAIN,GMA_SHARED,GMA_MWBASE):
    _,entries,base=gma_index(gma)
    for k in entries:
        if k.startswith('sound/'): archives.setdefault(k,(gma,entries,base))
        if not k.startswith("lua/") or 'sounds/' not in k or not k.endswith('.lua'):continue
        lua=read_member(gma,entries,base,k).decode('utf8','replace')
        for block in re.findall(r'sound\.Add\s*\(\s*\{(.*?)\}\s*\)',lua,re.S):
            match=re.search(r'name\s*=\s*"([^"]+)"',block)
            if not match:continue
            tag=match[1].lower()
            if tag not in used:continue
            paths=['sound/'+s.lower().lstrip('^*#') for s in re.findall(r'"([^"]+\.(?:wav|ogg|mp3))"',block,re.I)]
            if paths:lookup[tag]=paths
mix=np.zeros((timeline[-1]['end']*800,2),'f')
log=[];missing=set()
for item in timeline:
    events=item['sounds']
    for f,nm in events:
        tag=nm.lower()
        choices=[s for s in lookup.get(tag,[]) if s in archives]
        if not choices:missing.add(tag);continue
        file=choices[pick[tag]%len(choices)];pick[tag]+=1
        buf=read_member(*archives[file],file)
        wave,sr=sf.read(io.BytesIO(buf),dtype='float32',always_2d=True)
        if len(wave)==0:continue
        if sr!=R:wave=resample_poly(wave,R,sr,axis=0)
        if wave.shape[1]==1:wave=np.repeat(wave,2,axis=1)
        wave=wave[:,:2]
        peak=np.max(np.abs(wave))
        if peak<1.e-5:continue
        isshot=tag=='weap_charlie725_fire_plr_shot'
        loud=(.70 if item['id']=='double' else .57) if isshot else .21
        if tag.startswith('viewmodel.'):loud=.075
        if 'eject' in tag:loud=.105
        if 'melee' in tag:loud=.30
        if item['id']=='inspect':loud*=.88
        # The first activation is timed to the source ejection event, the second is slightly staggered.
        offset=(pick[tag]%2)*214 if 'eject' in tag else 0
        at=(item['start']-1+f)*800+offset
        size=min(len(mix)-at,len(wave))
        if size<=0:continue
        src=wave[:size]*(loud/peak)
        tail=min(680,size)
        src[-tail:]*=np.linspace(1,0,tail)[:,None]
        mix[at:at+size]+=src
        log.append(dict(frame=item['start']+f,clip=item['id'],alias=nm,path=file,at=at))
mix=np.tanh(mix*1.16)*.93
sf.write(FINAL/'Motion.wav',mix,R,subtype='PCM_24')
(FINAL/'Foley.json').write_text(json.dumps(dict(used=log,missing=sorted(missing)),indent=2))
print(len(log),len(used),sorted(missing),np.abs(mix).max(),len(mix)/R)
