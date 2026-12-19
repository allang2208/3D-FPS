"""Rebuild only the empty branch. Timing means transient at physical contact, not file start."""
from common11 import *
from sound9 import read,write,sr,reg,cues,mix
import soundfile as sf
from pathlib import Path
audio=root11/'Audio'
project=root11/'Project'
def clip_b(ratio):
    events=cues('empty')
    keep=[];y=np.zeros((round(sr*events['duration']*ratio),2),'f')
    for event in events['events']:
        k=event['cue'];src=k;offset=None;gain=1.;trim=None
        if k.endswith('_pivot'):continue
        if k.endswith('_magin'):offset=187
        if k.endswith('_slideback'):
            # Take only the isolated initial metallic detent. Suppress the later lock and return.
            src='p25_pi_decho_inspect_empty_slidelock'
            trim=(.024,.112);offset=CLICK;gain=.62
        if k.endswith('_slideclose'):
            offset=CLOSE;gain=1.02
        if k.endswith('_end'):offset=280;gain=.84
        data,sha=read(reg[src])
        start=0
        if trim:
            start=round(trim[0]*sr);data=data[start:round(trim[1]*sr)].copy()
            fade=np.sin(np.linspace(0,np.pi/2,round(.006*sr)))**2
            data[:len(fade)]*=fade[:,None];data[-len(fade):]*=fade[::-1,None]
        peak=int(abs(data).max(1).argmax())
        when=round(sr*event['seconds']*ratio) if offset is None else round(sr*ratio*offset/180)-peak
        end=min(len(y),when+len(data))
        y[when:end]+=data[:end-when]*gain
        keep.append(dict(cue=src,path=reg[src],sha256=sha,seconds=when/sr,peak_seconds=(when+peak)/sr,
                    event_sample=offset,trim=trim,gain=gain,event='MDL 5004' if offset is None else 'V9 release B'))
    events['source']='reload_empty P0 + R11 Release B'
    events['events']=keep;events['preroll']=0.
    y*=min(1.,.50/abs(y).max())
    return y,events
if __name__=='__main__':
    info=json.loads((w10/'Project/SoundEvents.json').read_text(encoding='utf8'))
    for r in (1,3):
        raw=mix(cues('empty'),r)
        pcm,meta=clip_b(r)
        write(audio/('Compare_%d.wav'%r),pcm)
        # Optional headphones version. It isolates the two performances.
        stereo=np.column_stack([raw.mean(1),pcm.mean(1)])
        write(audio/('Channels_%d.wav'%r),stereo)
        if r==1:
            write(project/'Audio/empty.wav',pcm)
            info['clips']['empty']=meta
            (project/'SoundEvents.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
        print('mix',r,[(e['cue'].split('_')[-1],round(e['peak_seconds'],4)) for e in meta['events']])
