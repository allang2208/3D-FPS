from rig import *
from scipy.signal import resample_poly
import soundfile as sf
from math import gcd
def pcm(rel):
    a,h=sf.read(str(project/'SourceAssets'/rel),always_2d=True)
    if a.shape[1]==1:a=np.repeat(a,2,1)
    return resample_poly(a,48000//gcd(h,48000),h//gcd(h,48000),axis=0)
def create():
    swing=pcm('QuickCombatSwingAudio20260918/S_QuickCombatSwing.wav')
    thud=resample_poly(pcm('WeaponHitAudio20260916/S_MeleeHit_Quick.wav'),10,9,axis=0)
    out=[]
    for c in json.loads((studio/'Timeline.json').read_text(encoding='utf8')):
        sound=np.zeros((c['end']*400,2))
        def add(frame,x,gain,pan=0.):
            start=round(frame*400);n=min(len(x),len(sound)-start)
            sound[start:start+n]+=x[:n]*gain*np.array([1-pan,1+pan])
        for frame,side,k in c['events']:
            s=1 if side=='r' else -1
            key=c['guns'][0 if s==1 else 1]
            # Original project hit-confirm pair, one shared stereo track, one impulse per swing.
            hit=frame+.18*120
            add(hit,swing,.80);add(hit,thud,.9,s*.08)
            # Subtle R2 residual passing sound and a dry grip stop timed to 0.675 s.
            roll=resample_poly(swing,2,3,axis=0)
            add(frame+59,roll,.155,s*.17)
            tap=sf.read(str(media[key]/'Audio'/('S_'+('N9' if key=='N' else 'DE50')+'_MagSeat.wav')),always_2d=True)[0]
            add(frame+81,tap,.20 if key=='N' else .24,s*.2)
        sound=.92*np.tanh(sound*1.17)
        sound[-1920:]*=np.linspace(1,0,1920)[:,None]
        out.append(sound)
        sf.write(studio/c['name']/'Sound.wav',sound,48000,subtype='PCM_24')
    sf.write(job/'Mix.wav',np.vstack(out),48000,subtype='PCM_24')
if __name__=='__main__':create()
