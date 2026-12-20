"""Prepare the user's local SWhiskey cylinder sounds and MW Base melee hits as separate one-shots."""
from pathlib import Path
import os,sys,json,io,hashlib
import numpy as np,soundfile as sf
from scipy.signal import resample_poly
tool=Path(__file__).resolve().parent;project=tool.parents[1]
production=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
art=production/'SourceAssets/Weapons'/tool.name
work=project/'Work'/tool.name;batch=production/tool.name/'GameR3'
def build():
    sys.path.insert(0,str(project/'Tools/GModMotion'))
    import inventory
    folder=art/'Audio';folder.mkdir(parents=True,exist_ok=True)
    batch.mkdir(parents=True,exist_ok=True)
    shop=Path(os.environ['FPS_GMOD_4000'])
    index={}
    def add(clip,pack,path,start,stop,db):
        archive=shop/str(pack)/'gmpublisher.gma'
        with archive.open('rb') as f:
            if pack not in index:index[pack]=inventory.index(f)[1:]
            files,base=index[pack];offset,size,_=files[path]
            f.seek(base+offset);b=f.read(size)
        y,h=sf.read(io.BytesIO(b),always_2d=True,dtype='float64')
        x=y[round(h*start):round(h*stop)]
        x=resample_poly(x,48000,h,axis=0);x-=x.mean(0)
        # Keep the leading attack of impacts. Taper only the cut boundaries.
        n=20 if start==0 else 80
        x[:n]*=np.sin(np.linspace(0,np.pi*.5,n))[:,None]**2
        n=min(500,len(x)//4);x[-n:]*=np.cos(np.linspace(0,np.pi*.5,n))[:,None]**2
        gain=(10.**(db/20))/np.max(abs(x));x*=gain
        out=folder/('S_Revolver_'+clip+'.wav')
        sf.write(out,x,48000,subtype='PCM_24')
        def sha(v):return hashlib.sha256(v).hexdigest()
        result[clip]=dict(package=pack,source=path,source_sha256=sha(b),cut_s=[start,min(len(y)/h,stop)],
                          file=out.name,sha256=sha(out.read_bytes()),gain=gain,peak_ms=round(abs(x).max(1).argmax()/48,2),
                          duration=round(len(x)/48000,6),channels=x.shape[1])
    result={}
    opening='sound/zeron/swhiskey/reloads/p26_pi_swhiskey_reload_2_cylinderopen.ogg'
    add('CylinderLatch',3529260905,opening,.035,.118,-4.5)
    add('CylinderOpen',3529260905,opening,.121,.538,-2.)
    # A single closing click. The old dual-hand path reused a charging handle.
    add('CylinderClose',3529260905,'sound/zeron/swhiskey/reloads/p26_pi_swhiskey_reload_1_cylinderclose.ogg',.013,.59,-3.)
    for i in range(1,4):
        add('Swing%d'%i,2459720887,'sound/viper/shared/melee/melee_attack_gun_med_plr_%02d.wav'%i,0.,.56,-3.)
        add('Hit%d'%i,2459720887,'sound/viper/shared/melee/melee_character_gun_med_steel_plr_%02d.wav'%i,0.,.51,-1.6)
    (folder/'source.json').write_text(json.dumps(result,indent=2))
    for k,s in result.items():print(k,s['duration'],s['peak_ms'])
if __name__=='__main__':build()
