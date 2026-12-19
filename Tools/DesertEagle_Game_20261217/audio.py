"""Make interruptible cues rather than leaving the tail of an aborted reload playing."""
from recipe import *
from sound9 import read,sr,sf
ad=export/'Audio';ad.mkdir(exist_ok=True)
def sound(k,data):
    sf.write(ad/('S_DE50_'+k+'.wav'),np.clip(data,-.97,.97),sr,subtype='PCM_16')
timing={}
events=json.loads((source12/'SoundEvents.json').read_text(encoding='utf8'))['clips']
for key in ['fire','last','inspect','equip','reload','empty']:
    data,r=sf.read(source12/'Audio'/(key+'.wav'),always_2d=True)
    if r!=sr:raise ValueError(r)
    if key in ('fire','last'):
        # Trigger pre-roll belongs to the cut, not to the gameplay muzzle impulse.
        sound('FireLast' if key=='last' else 'Fire',data[round(events[key]['preroll']*sr):])
        continue
    sound(key.title(),data)
    timing[key]=[]
    for i,row in enumerate(events[key]['events']):
        pcm,hash=read(row['path'])
        if hash!=row['sha256']:raise ValueError(row['path'])
        if row.get('trim'):
            a,b=row['trim'];pcm=pcm[round(a*sr):round(b*sr)].copy()
            fade=np.sin(np.linspace(0,np.pi/2,round(.006*sr)))**2
            pcm[:len(fade)]*=fade[:,None];pcm[-len(fade):]*=fade[::-1,None]
        pcm=pcm*row.get('gain',1.)*.34
        cue=key.title()+str(i)
        sound(cue,pcm);timing[key].append([round(row['seconds'],6),cue])
        alias={('reload',2):'MagOut',('reload',3):'MagInsert',('reload',4):'MagSeat',('empty',5):'ChargePull',('empty',6):'ChargeRelease'}.get((key,i))
        if alias:sound(alias,pcm)
(export/'Cues.json').write_text(json.dumps(timing,indent=2))
