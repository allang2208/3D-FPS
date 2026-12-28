"""Prepare only the approved B audition. Preserve the exact player-facing stereo take."""
from pathlib import Path
import os, json, shutil, hashlib
import soundfile as sf
import numpy as np
from scipy.signal import resample_poly

here=Path(__file__).resolve().parent
root=Path(os.getenv("FPS_ART_DATA","F:/FPSGAMEData"))
out=root/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
selected=out.parent/'Game_R7/Preview/B.wav'
masters=out/'Masters'
masters.mkdir(exist_ok=True,parents=True)
one=masters/'S_Ferro_HeavyHammer_1P.wav'
world=masters/'S_Ferro_HeavyHammer_3P.wav'
shutil.copy2(selected,one)
audio,hz=sf.read(one,always_2d=True)
mono=audio.mean(axis=1)
# Recover the energy lost in the fold-down, retaining headroom before distance attenuation.
gain=min(np.sqrt(np.sum(audio**2)/(2*np.sum(mono**2))),.80/np.max(np.abs(resample_poly(mono,4,1))))
sf.write(world,mono*gain,hz,subtype='PCM_24')
pkg='/Game/Weapons/DesertEagle/FerroMKIV_20261228/Audio'
spec={'sounds':[dict(wav_path=p.as_posix(),destination_path=pkg,asset_name=p.stem,
                     sound_class_from='/Game/Weapons/DesertEagle/R12/Audio/S_DE50_Fire.S_DE50_Fire',
                     volume=1.0,pitch=1.0,compression_type='PCM',compression_quality=100,
                     looping=False,loading_behavior='FORCE_INLINE')for p in (one,world)]}
(out/'import.json').write_text(json.dumps(spec,indent=2),encoding='utf8')
(out/'selection.json').write_text(json.dumps(dict(selection='B',title='重锤',source='Game_R7/Preview/B.wav',
     sha256=hashlib.sha256(selected.read_bytes()).hexdigest(),frames=len(audio),rate=hz,world_gain=gain,
     origin='OpenAI Sound / Game_R7 / B'),indent=2,ensure_ascii=False),encoding='utf8')
print('B',hz,len(audio),gain)
