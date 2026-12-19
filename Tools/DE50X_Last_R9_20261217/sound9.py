"""Read only the supplied GMA, use its 5004 sound markers and SWEP primary/trigger events."""
from setup9 import *
from scan8 import *
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
from io import BytesIO
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from math import gcd
b=get('models/zeron/v_decho.mdl')
I=lambda p:struct.unpack_from('<i',b,p)[0]
H=lambda p:struct.unpack_from('<H',b,p)[0]
F=lambda p:struct.unpack_from('<f',b,p)[0]
name=lambda p:b[p:b.index(b'\0',p)].decode('ascii','replace')
sections={name(q+I(q+4)):q for q in [I(192)+k*212 for k in range(I(188))]}
labels={'equip':'draw_first','idle':'idle','inspect':'inspect','reload':'reload','fire':'fire','empty':'reload_empty','last':'fire_last'}
root=work/'Project';aud=root/'Audio';aud.mkdir(exist_ok=True)
raw=get('lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_decho_plr.all.lua').decode('utf8','replace').replace('\r','')
reg={}
for block in re.findall(r'sound.Add\(\s*\{(.*?)\}\s*\)',re.sub(r'--[^\n]*','',raw),flags=re.S):
    k=re.search(r'name\s*=\s*"([^"]+)"',block)
    paths=re.findall(r'"[\^*]?(zeron/decho/[^"\n]+\.ogg)"',block)
    if k and paths:reg[k[1]]='sound/'+paths[0]
def cues(key):
    q=sections[labels[key]]
    src=I(184)+100*H(q+I(q+60))
    count=I(src+16)
    fps={'fire':50,'last':60}.get(key,30)
    length=(count-1)/fps if key!='idle' else 770/30
    events=[];skipped=[]
    for j in range(I(q+24)):
        p=q+I(q+28)+80*j
        if I(p+4)!=5004:continue
        event=name(p+12).split(' ')[0]
        frame=round(F(p)*(count-1),3)
        row=(event,frame/fps,'MDL 5004')
        if event in reg and reg[event] in items:events.append(row)
        else:skipped.append(row)
    if key in ('last','fire'):
        press=re.search(r'Time\s*=\s*([0-9.]+)',script('shared').split('SWEP.Trigger = {')[1])[1]
        track=np.load(work/key/'trigger.npz')['track']
        # Single preview press. Release follows the first recovery crossing in the source trigger track.
        release=np.where((track[:-1]>.5)&(track[1:]<=.5))[0][0]+1
        events+=[('decho_mwii_trigger',-float(press),'SWEP Trigger.Time'),('decho_mwii_fire',0.,'SWEP Primary.Sound'),('decho_mwii_trigger_rel',float(release)/180,'j_trigger return / preview')]
    return dict(name=key,source=labels[key],duration=length,external=skipped,events=[dict(cue=n,seconds=t,event=src,path=reg[n]) for n,t,src in events])
sr=48000
def read(path):
    raw=get(path)
    a,rate=sf.read(BytesIO(raw),always_2d=True,dtype='float32')
    a=np.repeat(a,2,axis=1) if a.shape[1]==1 else a
    div=gcd(sr,rate);a=resample_poly(a,sr//div,rate//div,axis=0)
    return a,hashlib.sha256(raw).hexdigest()
def write(path,data):
    sf.write(path,data,sr,subtype='PCM_24')
def mix(row,ratio=1,pre=0):
    pack=[];end=round(sr*(row['duration']*ratio+pre))
    for e in row['events']:
        data,digest=read(e['path'])
        e['sha256']=digest
        if e['cue']=='decho_last_fire':
            data=resample_poly(data,100,85,axis=0)
            e['pitch']=85
        pos=round((e['seconds']*ratio+pre)*sr)
        vol=1. if row['name'] not in ('fire','last') or e['cue']=='decho_mwii_fire' else .40
        end=max(end,pos+len(data))
        pack.append((data*vol,pos))
    y=np.zeros((end,2),np.float32)
    for data,i in pack:
        y[max(i,0):i+len(data)]+=data[max(-i,0):]
    peak=abs(y).max()
    gain=min(1.,(.72 if row['name'] in ('fire','last') else .47)/max(.01,float(peak)))
    return y*gain
if __name__=='__main__':
    results={}
    for key in labels:
        row=cues(key);results[key]=row
        preroll=.05 if key in ('fire','last') else 0
        row['preroll']=preroll
        print(key,len(row['events']),len(row['external']),row['external'][:1])
        if not row['events']:continue
        y=mix(row,1,preroll);write(aud/(key+'.wav'),y)
        print('  ',len(y)/sr,abs(y).max(),[e['cue'].replace('p25_pi_decho_','') for e in row['events']])
    report=dict(archive=arc.as_posix(),title=title,files=len([k for k in items if k.startswith('sound/zeron/decho/') and k.endswith('.ogg')]),sample_rate=sr,clips=results)
    (root/'SoundEvents.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
