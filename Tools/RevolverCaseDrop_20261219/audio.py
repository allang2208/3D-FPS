"""Prepare the local, non-looping brass impact banks. There is no ejection wave."""
from pathlib import Path
import os,sys,json,hashlib,io
import numpy as np,soundfile as sf
from scipy.signal import resample_poly
tool=Path(__file__).resolve().parent;project=tool.parents[1]
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
art=production/'SourceAssets/Weapons'/tool.name
work=project/'Work'/tool.name;batch=production/tool.name/'GameR4'
def build():
    sys.path.insert(0,str(project/'Tools/GModMotion'))
    import inventory
    dst=art/'Audio';dst.mkdir(parents=True,exist_ok=True)
    batch.mkdir(parents=True,exist_ok=True)
    path=Path(os.environ['FPS_GMOD_4000'])/'2459720887/gmpublisher.gma'
    record={}
    with path.open('rb') as f:
        title,entries,base=inventory.index(f)
        for model,folder,stem in [('DW715','9mm','9'),('RSH12','308','308')]:
            for mat in ('cement','metal','glass','wood_hard','wood_hollow','dirt','grass','carpet','mud','sand','water'):
                for i in range(1,5):
                    key=f'sound/viper/shared/casings/{folder}/blt_case_bounce_{stem}_{mat}_{i:02}.wav'
                    offset,size,_=entries[key];f.seek(base+offset);raw=f.read(size)
                    x,hz=sf.read(io.BytesIO(raw),dtype='float64',always_2d=True)
                    y=resample_poly(x.mean(1),48000,hz)
                    peak=float(np.max(abs(y)))
                    gain=min(2.0, .77/max(peak,1.e-5))
                    y*=gain
                    length=min(len(y)//5,340);y[-length:]*=np.linspace(1,0,length)
                    out=dst/f'S_{model}_{mat}_{i:02}.wav'
                    sf.write(out,y,48000,subtype='PCM_24')
                    record[out.name]=dict(workshop=2459720887,source=key,source_sha256=hashlib.sha256(raw).hexdigest(),rate=hz,seconds=len(y)/48000,gain=gain,sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    (dst/'source.json').write_text(json.dumps(record,indent=2))
    print('IMPACT WAV',len(record))
if __name__=='__main__':build()
