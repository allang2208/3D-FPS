"""Deterministic 48 kHz version of the approved C shriek with a lower, pulsing chest voice."""
import sys, json, argparse, hashlib
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import compose_belltail_r1 as base

def build(data):
    base.prepare(data)
    f=base.f
    N=f.N
    folder=data/'ArtProduction/SourceAssets/Monsters/BelltailSerpent'
    prev=folder/'Audio/AudioR2_20261229'
    src=prev/'FinalMasters/SW_BT_Shriek.wav'
    f.FILES['C_R2']=(src,src.relative_to(data).as_posix(),dict(previous=(prev/'provenance.json').relative_to(data).as_posix(),
                       role='User selected C_Shriek, D ground and B articulation, underlying source terms retained'))
    out=folder/'ResonantRoarR1_20261229'/'Audio'
    out.mkdir(parents=True,exist_ok=True)
    target=out/'SW_BT_ResonantRoar.wav'
    rate=48
    seconds=111/rate
    start=34/rate
    beats=[34,44,57,67]
    clock=np.arange(N(seconds))/48000.
    def normalize(x,gain):
        return x*f.db(gain)/max(f.active(x),1.e-7)
    # Keep all the armour anticipation, then give space to the animal resonance.
    original=f.read('C_R2',0,2.)
    old=signal.resample_poly(original,5,4)
    mix=normalize(f.tone(old,90,13900),-1.0)*np.interp(clock,[0,start-.05,start+.06,1.56,1.86,seconds],[1.,1.,.44,.45,.78,.82])
    p=f.Part(seconds,0)
    p.layer('rumble',.085,-10,.70,.29,.48,61,735,.113,.115)
    p.layer('growl',.185,-10.8,1.01,.95,.48,112,1310,.132,.088,True)
    p.layer('snarl',start-.041,0,.90,1.706,1.30,93,5300,.051,.292)
    p.layer('growl',start-.059,-2.2,1.19,.071,1.73,52,1454,.049,.235)
    p.layer('rumble',start+.026,-6.8,.827,1.87,1.18,50,534,.059,.346)
    p.layer('jet',start-.025,-11.0,1.12,.37,1.19,218,5280,.057,.23)
    pulse=np.zeros_like(clock)
    for j,fr in enumerate(beats):
        dt=clock-fr/rate
        pulse+=np.exp(-.5*((dt-.035)/[.063,.073,.058,.082][j])**2)*[1.,.83,.64,1.05][j]
    # Let the throat stay open while the jaw turns, no four copied yells.
    body=p.x*(.665+.42*pulse)
    mix+=body
    for delay,g in [(.026,-18),(.063,-21),(.098,-24),(.148,-25)]:
        f.add(mix,delay,f.tone(body,126,3280),f.db(g))
    air=f.Part(seconds,0)
    for j,fr in enumerate(beats):
        air.layer('S_Shield_Shockwave_01',fr/rate-.022,[-6,-9,-10,-7][j],[.92,1.06,1.19,.82][j],.009,.25,72,1600,.019,.124)
    mix+=air.x
    clean=f.envelope(f.tone(mix,47,16200),.001,.125)
    y=f.match(3.4*np.tanh(clean/(3.4*f.active(clean))),-17.55)
    sf.write(target,y,48000,subtype='PCM_24')
    record=dict(batch=out.parent.name,role='SonicShriek',format='mono PCM24 48000 Hz',seed=None,
                synthesis='Local recorded layers + approved R2, no new voice model',frames=111,effective_fps=rate,
                releases=beats,voices=p.edits,air=air.edits,sources=f.SOURCES,recipe=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                sha256=hashlib.sha256(target.read_bytes()).hexdigest(),metrics=f.detail(y))
    spec=dict(sounds=[dict(asset_name=target.stem,wav_path=target.as_posix(),
        destination_path='/Game/Monsters/BelltailSerpent/Shriek/RoarR1',looping=False,compression_type='PCM',
        loading_behavior='FORCE_INLINE',source_provenance=out.parent.name+'/Audio/provenance.json')])
    for name,doc in [('provenance',record),('import_spec',spec)]:
        (out/(name+'.json')).write_text(json.dumps(doc,ensure_ascii=False,indent=2,default=float),encoding='utf8')
    print(target,seconds,beats)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--data-root',type=Path,required=True)
    build(ap.parse_args().data_root.resolve())
