"""Use the clip's MDL event cycles and the selected local player bank."""
from library import *
from ingest import reader,script
from io import BytesIO
from scipy.signal import resample_poly
from math import gcd
import soundfile as sf,re
get,indexed=reader();sr=48000
sound=out/'Audio';sound.mkdir(exist_ok=True)
bank='lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_mike2011_plr.all.lua'
script_src=script(get(bank));reg={}
for block in re.findall(r'sound.Add\(\s*\{(.*?)\}\s*\)',script_src,flags=re.S):
    k=re.search(r'name\s*=\s*"([^"]+)"',block)
    paths=re.findall(r'"[\^*]?(fritz/weapons/mike2011/[^"\n]+\.ogg)"',block,re.I)
    if k and paths:reg[k[1]]='sound/'+paths[0].lower()
@lru_cache(450)
def load(k):
    raw=get(k);data,hz=sf.read(BytesIO(raw),dtype='float32',always_2d=True)
    if hz!=sr:
        a=gcd(sr,hz);data=resample_poly(data,sr//a,hz//a,axis=0)
    if data.shape[1]==1:data=np.repeat(data,2,1)
    return data,hashlib.sha256(raw).hexdigest()
def produce(r):
    name=r['name'];seq=seqs[r['source']];length=r['duration']
    events=[];shared=[];skip=[]
    def add(k,time,kind,gain=1.):
        key=k.replace('pp55_','p55_')
        f=reg.get(key)
        if not f:
            if key.startswith('MW_') or key.startswith('Viewmodel.'):shared.append(k)
            else:skip.append(k)
            return
        if f not in indexed:
            alt='sound/fritz/weapons/mike2011/'+key+'.ogg'
            if alt not in indexed:skip.append(f);return
            f=alt
        _,sha=load(f);events.append(dict(name=k,seconds=round(time,6),source=kind,file=f,sha256=sha,gain=gain))
    for phase,kind,k in seq['events']:
        if kind==5004:add(k.split(' ')[0],phase*length,'MDL 5004',.84)
    if r['source'].startswith('fire'):
        add('weap_mike2011_fire_plr_fcg',0,'Trigger press',.32)
        add('weap_mike2011_fire_plr_shot'+('_ads' if name.endswith('_ads') else ''),.02,'SWEP Primary')
        x=track(r['input'])[1][:,idsrc['j_trigger']]
        a=Rotation.from_matrix(mats(x)@mats(x)[0].T).magnitude()
        peak=a.argmax();fall=np.flatnonzero(a[peak:]<.5*a.max())
        if len(fall):add('weap_mike2011_fcg_disconnector_plr',(peak+fall[0])/r['src_rate'],'Recovered trigger',.27)
    pcm=np.zeros((int((length+2.5)*sr),2),'f')
    for event in events:
        y,_=load(event['file']);start=round(event['seconds']*sr)
        n=min(len(y),len(pcm)-start)
        pcm[start:start+n]+=y[:n]*event['gain']
    peak=np.max(abs(pcm))
    gain=min(.93,(.83 if name.startswith('fire') else .5)/max(.01,peak))
    pcm*=gain
    n=max(round(length*sr),int(np.max(np.flatnonzero(np.max(abs(pcm),axis=1)>1e-5),initial=0))+1500)
    sf.write(str(sound/(name+'.wav')),pcm[:n],sr,subtype='PCM_24')
    return dict(events=events,shared=sorted(set(shared)),unresolved=sorted(set(skip)),gain=gain)
if __name__=='__main__':
    rows=json.loads((out/'Library.json').read_text(encoding='utf8'))['library']
    results={r['name']:produce(r) for r in rows}
    (out/'SoundEvents.json').write_text(json.dumps(dict(source=bank,clips=results),indent=2,default=float))
    print('local events',sum(len(r['events']) for r in results.values()),'resolved files',load.cache_info())
    print('missing',sorted(set(k for r in results.values() for k in r['unresolved']))[:20])
