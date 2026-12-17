from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29")
src=base/"PlanA29"
import numpy as np,cv2
def sample(path,uv):
    t=cv2.imdecode(np.fromfile(str(path),np.uint8),cv2.IMREAD_UNCHANGED)
    if t.ndim>2:t=t[:,:,[2,1,0,3] if t.shape[2]==4 else [2,1,0]]
    return t[(uv[:,1]*t.shape[0]).astype(int)%t.shape[0],(uv[:,0]*t.shape[1]).astype(int)%t.shape[1]]/255.
def L(c):return (c@np.array([.2126,.7152,.0722]))[:,None]
def sat(x):return np.clip(x,0.,1.)
def smooth(a,b,x):
    t=sat((x-a)/(b-a));return t*t*(3.-2.*t)
def mix(a,b,t):return np.asarray(a)*(1.-t)+np.asarray(b)*t
def stats(c,r):
    y=L(c)
    hsv=sat(c)**(1/2.2)
    v=hsv.max(axis=1)
    s=1.-hsv.min(axis=1)/np.maximum(.0001,v)
    return {k:round(float(a),5) for k,a in dict(samples=len(c),p50=np.median(y),p95=np.percentile(y,95),p98v=np.percentile(v,98),p50sat=np.median(s),maxsat=s.max(),dark_pct=100*(y<.03).mean(),r_span=r.max()-r.min(),r_p05=np.percentile(r,5),r_p95=np.percentile(r,95)).items()}
probe=np.load(src/"LeafSamples.npy")
isbank=(probe[:,2]>1.5)|(probe[:,4]>1.5)
blade=probe[~isbank];bed=probe[isbank]
maps=json.loads((base/"PlanA19/scan.json").read_text())["Litter"]["textures"]
pig=sample(base/maps["BaseColor"],blade)**2.2
rough=sample(base/maps["Roughness"],blade).reshape(len(blade),-1)[:,:1]
b=sample(base/"PlanA27/T_HM_A27_BankCH.png",bed)
surface=sample(base/"PlanA27/T_HM_A27_BankNRA.png",bed)
randoms=np.random.default_rng(7529).random((len(pig),1))
def reference(wet):
    peak=sat(bed[:,2:3]-2.)
    mw=sat(.23+wet*.75-.14*peak)
    crevice=surface[:,3:4]*mix(.69,1.,smooth(.05,.63,b[:,3:4]))
    shelter=smooth(.04,.72,bed[:,5:6])
    br=np.clip(surface[:,2:3]+.07-.21*mw,.44,.93)
    contact=mix(.67,.95,smooth(.0,.27,peak))*(1.-.19*bed[:,3:4])
    bc=b[:,:3]**2.2
    bc=mix(bc,L(bc)*[1.04,.95,.88],.13)*contact*mix(.64,.93,crevice)*mix(1.,.72,mw)*mix(.52,.94,shelter)*mix(.94,1.08,sat(bed[:,4:5]-2.))
    lum=np.maximum(.001,L(pig));ratio=lum/.108556
    detail=np.clip(2*ratio/(1+ratio),.34,1.69)
    canopy=sat(blade[:,2:3]);age=sat(blade[:,3:4]);shade=smooth(.08,.97,blade[:,5:6])
    damp=sat(.17*(1.-canopy)+wet*.81+.11*age)
    warm=sat(.95*blade[:,4:5]+.035+.085*(randoms-.5)+.14*(.53-age)+.052*(canopy-.42))
    umber=[.054,.029,.016];copper=[.139,.07,.032];ochre=[.212,.142,.07]
    tone=mix(mix(umber,copper,warm),mix(copper,ochre,warm),warm)
    tone=mix(tone,L(tone)*[1.03,.97,.94],.185)
    dry=tone*mix(1.,np.clip(pig/lum,.37,1.65),.275)*detail*mix(1.07,.88,age)*mix(.245,.95,shade)*mix(.87,1.02,canopy)
    c=dry*mix(1.,.73,damp)
    r=np.clip(.685-.23*damp+.38*(rough-.5)+.089*age,.405,.92)
    return (c,r),(bc,br)
def summary(data):
    (c,r),(bc,br)=data
    return dict(surface=stats(c,r),bank=stats(bc,br),together=stats(np.vstack((c,bc)),np.vstack((r,br))))

if __name__=="__main__":
    for state in [0.,1.]:print(state,summary(reference(state)))
