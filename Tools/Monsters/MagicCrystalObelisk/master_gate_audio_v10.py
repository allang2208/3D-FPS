"""Cut and master the supplied obelisk recording. Only the held tone repeats."""
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
import soundfile as sf
from scipy import signal, ndimage

project=Path(__file__).resolve().parents[3]
user=project.parent/"资产/音效/怪物音效/方尖碑/激光.mp3"
art=(project/"Content").resolve().parent/"ArtProduction"
batch="GateAudioV10_20261212"
source=art/"SourceAssets/Monsters/MagicCrystalObelisk"/batch
masters=source/"Masters"
output=art/"MagicCrystalObelisk"/batch
for p in (source/"Candidates",masters,output):p.mkdir(parents=True,exist_ok=True)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

original=source/"Candidates"/user.name
if not original.exists():
    shutil.copy2(user,original)
elif user.exists() and digest(user)!=digest(original):
    raise RuntimeError("The source changed. Keep this batch and use a new one.")
raw,sr=sf.read(original,dtype="float64",always_2d=True)
x=raw.mean(axis=1)
if sr!=48000:x=signal.resample_poly(x,48000,sr)
rate=48000
x=signal.sosfiltfilt(signal.butter(3,45,btype="highpass",fs=rate,output="sos"),x)
def sample(t):return round(t*rate)
def db(v):return 10**(v/20.)
def ramp(n):return np.sin(np.linspace(0,np.pi*.5,n))**2
def part(t0,t1,a,b):
    y=x[sample(t0):sample(t1)].copy()
    y[:sample(a)]*=ramp(sample(a))
    y[-sample(b):]*=ramp(sample(b))[::-1]
    return y

# Search the original sustain for correlated joins. Each 800 ms hop advances
# through a different part of the recording. The last join returns to the first
# grain with the same equal-power fade used on every internal boundary.
hop=sample(.80)
over=sample(.54)
t=np.linspace(0,np.pi*.5,over)
fadein=np.sin(t)
fadeout=np.cos(t)
starts=[sample(a)+np.arange(-55,56)*12 for a in (.31,.455,.27,.398,.358)]
weights=np.sqrt(fadein*fadeout)
def window(k,offset):
    w=x[starts[k][:,None]+offset+np.arange(over)[None,:]]*weights
    w=w[:,::6]
    return w/np.maximum(1.e-12,np.linalg.norm(w,axis=1,keepdims=True))
cost=[window(k,hop)@window((k+1)%5,0).T for k in range(5)]
score=np.full(len(starts[0]),-1.e6)
score[55]=0.
back=[]
for k in range(4):
    cumulative=score[:,None]+cost[k]
    back.append(cumulative.argmax(axis=0))
    score=cumulative.max(axis=0)
indices=[int(np.argmax(score+cost[4][:,55]))]
for step in reversed(back):indices.insert(0,int(step[indices[0]]))
samples=[int(a[b]) for a,b in zip(starts,indices)]
grains=[x[s:s+hop+over] for s in samples]
held=[]
for i,y in enumerate(grains):
    mixed=grains[i-1][hop:]*fadeout+y[:over]*fadein
    held.extend((mixed,y[over:hop]))
loop=np.concatenate(held)
# Circular smoothing corrects small gain swells without putting a fade or
# silence at the loop boundary. Keep the native modulation and pitch.
power=ndimage.uniform_filter1d(loop*loop,sample(.112),mode="wrap")
power=ndimage.uniform_filter1d(power,sample(.063),mode="wrap")
loop*=np.clip(np.sqrt(np.mean(power)/np.maximum(1e-9,power)),.81,1.22)
attack=part(.061,.519,.009,.214)
release=part(1.625,len(x)/rate,.108,.068)
gain=db(-18.5)/np.sqrt(np.mean(loop*loop))
target="/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10"
report={"source":str(user),"copy":str(original),"source_type":"user-supplied MP3","sha256":digest(original),
        "rate":rate,"format":"PCM_24","channels":1,"sustainStarts":samples,"overlapSamples":over,
        "hopSamples":hop,"highpassHz":45,"masters":{}}
sounds=[]
for key,a,extra in [("Attack",attack,1.),("Loop",loop,1.),("Tail",release,.94)]:
    path=masters/("SW_MCO_Laser"+key+".wav")
    # Only attenuate if the original transients require more headroom.
    g=min(gain*extra,db(-2.)/max(1e-10,float(abs(a).max())))
    sf.write(path,a*g,rate,subtype="PCM_24",format="WAV")
    report["masters"][key]={"path":str(path),"samples":len(a),"gain":g,"sha256":digest(path)}
    sounds.append(dict(wav_path=str(path),destination_path=target,asset_name=path.stem,looping=key=="Loop",
                       loading_behavior="FORCE_INLINE",compression_type="PCM",
                       sound_class_from="/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse",
                       source_provenance="User recording | "+str(original)+" | "+report["sha256"]))
    print("MCO_MASTER",key,len(a)/rate,path)
(source/"provenance.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
(output/"import_spec.json").write_text(json.dumps({"sounds":sounds},ensure_ascii=False,indent=2),encoding="utf-8")
