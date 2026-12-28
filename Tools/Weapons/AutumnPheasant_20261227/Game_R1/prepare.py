from base import *
import cv2, numpy as np,io,shutil
from PIL import Image
import soundfile as sf
from scipy.signal import resample_poly
sys.path.insert(0,str(PROJ/'Tools/GModMotion'))
import inventory
# The production icon is a supersampled transparency render, with the same crop as other 4x2 long guns.
with Image.open(WORK/'icon_master.png') as im:
    rgba=im.convert('RGBA')
    rgba=rgba.crop(rgba.getbbox())
    icon=Image.new('RGBA',(640,320))
    h=round(582*rgba.height/rgba.width)
    icon.paste(rgba.resize((582,h),Image.Resampling.LANCZOS),(29,(320-h)//2))
    icon.save(SOURCE/'ue_725.png')
for kind in ('Chase','Walnut','Bluing'):
    for ch in ['BaseColor','NormalDX','ORM']+(['Height16'] if kind=='Chase' else []):
        old=R6/'Textures'/kind/f'AP_{kind}_{ch}_4K.png'
        dst=SOURCE/f'T_725_{kind}_{ch}.png'
        if ch=='Height16':
            h8=(cv2.imread(str(old),-1).astype('f')/257).round().astype('u1')
            cv2.imwrite(str(dst),cv2.merge([h8,h8,h8]))
        else:shutil.copyfile(old,dst)
archives=[]
for n in [3582884045,3529121373,2459720887]:
    p=Path(os.getenv("FPS_GMOD_WORKSHOP","E:/SteamLibrary/steamapps/workshop/content/4000"))/str(n)/"gmpublisher.gma"
    with p.open('rb') as f:_,entries,start=inventory.index(f)
    archives.append((p,entries,start))
def audio(key):
    for p,entries,start in archives:
        if key in entries:
            off,size,_=entries[key]
            with p.open("rb") as f:f.seek(start+off);b=f.read(size)
            a,hz=sf.read(io.BytesIO(b),dtype='float32',always_2d=True)
            if hz!=48000:a=resample_poly(a,48000,hz,axis=0)
            a=a.mean(axis=1)
            return a/max(.001,float(np.max(abs(a))))
    raise KeyError(key)
items={t['id']:t for t in read(MOTION/'Timeline.json')}
sounds={};clips={}
def store(label,data):
    fname='S_725_'+label
    sf.write(SOURCE/'Audio'/(fname+'.wav'),data*.86,48000,subtype='PCM_16')
    sounds[label]=fname
for ev in read(MOTION/'Foley.json')['used']:
    k=ev['clip'];tag=ev['alias'];file=ev['path']
    if tag.startswith('weap_charlie725_fire'):continue
    # One bounded mechanical layer per take. Stopping a take also stops its remaining events.
    if k not in clips:clips[k]=np.zeros(items[k]['length']*800,'f')
    start=ev['at']-800*(items[k]['start']-1)
    a=audio(file);size=min(len(a),len(clips[k])-start)
    if size>0:clips[k][start:start+size]+=a[:size]*(.12 if 'Viewmodel' in tag else .38)
for k,v in clips.items():
    v[-480:]*=np.linspace(1.,0,480);store(k,np.tanh(v))
for i in range(1,5):
    wave=audio('sound/fritz/weapons/charlie725/fire/weap_iw9_charlie725_fire_plr_swt_0%d.ogg'%i)
    store(f'shot_{i}',wave)
write(SOURCE/'sounds.json',sounds)
print('assets prepared',len(sounds))
