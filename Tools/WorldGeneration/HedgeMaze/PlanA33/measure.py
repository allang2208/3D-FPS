"""Estimate pre-lighting material distributions. Use source mip 0, area sampling, no post effects."""
import os, json
from pathlib import Path
import numpy as np
from PIL import Image
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33")
refs=json.loads((batch/"references.json").read_text())
s=np.load(base/"PlanA33/samples.npz")
rng=np.random.default_rng(9915)
W=np.array([.2126,.7152,.0722])
Y=lambda a: a@W
sat=lambda x:np.clip(x,0,1)
def smooth(a,b,x):
    u=sat((x-a)/(b-a))
    return u*u*(3-2*u)
def tex(k,uv):
    t=refs["textures"][k]
    with Image.open(batch/"Inputs"/t["file"]) as im:
        x,y=uv[:,:2].T%1.
        a=np.asarray(im)[(y*im.height).astype(int)%im.height,(x*im.width).astype(int)%im.width].astype(float)/255.
    if t['srgb']:a[:,:3]=np.where(a[:,:3]<.04045,a[:,:3]/12.92,((a[:,:3]+.055)/1.055)**2.4)
    return a
def srgb(l):
    return np.where(l<.0031308,l*12.92,1.055*np.maximum(0,l)**(1/2.4)-.055)
report={}
def row(name,col,r):
    y=Y(col)
    rgb=srgb(col)
    v=rgb.max(axis=1)
    s=1-rgb.min(axis=1)/np.maximum(v,.00001)
    v10,v50,v90,v95=np.percentile(y,[10,50,90,95])
    vals=[v10,v50,v90,v95,v90/v10,np.median(s),np.percentile(v,98),np.median(r)]
    report[name]=dict(zip(('Y10','Y50','Y90','Y95','P90/P10','S50','V98','R50'),np.round(vals,4).tolist()))
    ramp=[]
    for q1 in (.10,.25,.50,.75,.90):
        middle=np.quantile(y,q1)
        sel=np.argpartition(np.abs(y-middle),min(200,len(y)-1))[:200]
        ramp.append("#%02x%02x%02x"%tuple(np.round(sat(np.median(rgb[sel],axis=0))*255).astype(int)))
    report[name]["ramp"]=ramp
    print('%-20s'%name,' '.join('%.3f'%n for n in vals))
print('                     Y10   Y50   Y90   Y95   P90/10 S50  V98   R50')
uv=rng.random((128000,2))
# Reference is a wall mid-plane, neutral macro factor, no corner dirt or edge rub.
for key,d in refs['town'].items():
    b=tex(d['B'],uv)[:,:3]
    l=b@np.array([.3,.59,.11])
    co=(b+(l[:,None]-b)*d["Desaturate"])*d['StyleTint']*[.96,.95,.91]*(1-.36*d["Dampness"])
    ro=tex(d["ARH"],uv)[:,1]*d["RoughnessMul"]+d["RoughnessBias"]
    row(key,co,np.clip(ro+d["Dampness"]*(np.minimum(.30,ro)-ro),.22,.98))
row('ChimneyStone',tex('T_StoneSurface_00A_BaseColor',uv)[:,:3]*[.66,.56,.45],np.clip(tex('T_StoneSurface_00A_RHAOM',uv)[:,0]*.92+.1,.38,.94))
def masonry(col,wet=0):
    y=np.maximum(.0001,Y(col))
    exposed=smooth(.011,.085,y)[:,None]
    mineral=np.array([1.06,1.,.94])+np.array([.1,0,-.16])*exposed
    hue=(.34*y[:,None]+.66*col)*mineral
    val=.0115+.841*y/(1.+3.35*y)
    return hue*(val/Y(hue))[:,None]*(1.-.255*wet)
for k in ['crypt','wall','cover']:
    d=refs['maze']['Sarcophagus' if k=='crypt' else 'GateWall']
    col=tex(d['BaseColorTex'],s[k])[:,:3]
    spec=tex(d['ORMTex'],s[k])[:,1]
    row(k,col*d['Tint']*d['AlbedoMult'],d['RoughnessMin']+spec*(d['RoughnessMax']-d['RoughnessMin']))
    row(k+'33',masonry(col*[1.18,1.,.835]*d['AlbedoMult']),.41+.49*spec)
# Pavilion masonry only
st=s['stone'];st=st[st[:,2]<.1]
a=tex('T_HM_A32_Pavilion_D',st)
rough=tex('T_HM_A32_Pavilion_MR',st)[:,1]
row('Stone32',np.maximum(.011,(.074+(a-.074)*1.075)*[.974,1.,1.016]),rough+.052)
row('Stone33',masonry(a),np.clip(rough*1.13+.161,.29,.94))
# Candle bodies only (neutral normal-map pore, excluding flames, pool, wick and tray)
wt=s['wax'];wt=wt[(wt[:,2]>=3)&(wt[:,2]<5)]
vx,vy,tag,h=wt.T
grain=np.sin(vx*54.97+vy*65.4)*np.sin(-vx*78.3+vy*58.1)
wax=np.array([.365,.225,.101])+np.array([.295,.269,.183])*(.41+.42*(tag%1.)+.064*grain[:,None].ravel())[:,None]
wax*=((.79+.21*smooth(0,.32,h))*(1.-.11*smooth(.68,.995,h)))[:,None]
row('Beeswax32',wax,.53-.126*(tag>=4)+.024*grain)
row('Beeswax33',(.178*Y(wax)[:,None]+.822*wax)*.535,.603-.136*(tag>=4)+.024*grain)
# Actual leaf & bank parameters. One repeatable instance variation per kit.
q=s['leaf']
mr=np.repeat(rng.random(16),len(q)//16)
for bank in (False,True):
    selection=((q[:,2]>1.5)|(q[:,4]>1.5))==bank
    leaf=q[selection]
    rand=mr[selection]
    _,_,c,age,w,t=leaf.T
    key='Bank' if bank else 'Blade'
    if bank:
        ch=tex('T_HM_A27_BankCH',leaf); nra=tex('T_HM_A27_BankNRA',leaf)
    else:
        bc=tex('T_HM_A23_BladeColor',leaf)
        lum=np.maximum(.001,Y(bc))
        ratio=lum/.108556
        detail=np.clip(2*ratio/(1+ratio),.34,1.69)
        scan=tex('T_HM_A23_BladeR',leaf)[:,0]
    for day,rain,mode in [(1.,0.,'Day'),(0.,0.,'Dusk'),(1.,1.,'Rain')]:
        if bank:
            peak=sat(c-2.)
            wet=sat(.23+rain*.75-.14*peak)
            crev=nra[:,3]*(.69+.31*smooth(.05,.63,ch[:,3]))
            shelter=smooth(.04,.72,t)
            contact=(.67+.28*smooth(0,.27,peak))*(1.-.19*age)
            tint=.87*ch[:,:3]+.13*Y(ch[:,:3])[:,None]*[1.04,.95,.88]
            basecol=tint*(contact*(.64+.29*crev)*(1.-.28*wet)*(.52+.42*shelter)*(.94+.14*sat(w-2.)))[:,None]
            rough=np.clip(nra[:,2]+.07-.21*wet,.44,.93)
        else:
            shade=smooth(.08,.97,t)
            wet=sat(.17*(1.-c)+rain*.81+.11*age)
            warm=sat(.95*w+.035+.085*(rand-.5)+.14*(.53-age)+.052*(c-.42))[:,None]
            tone=(1.-warm)**2*[.054,.029,.016]+2*warm*(1-warm)*[.139,.07,.032]+warm**2*[.212,.142,.07]
            stain=np.clip(bc/lum[:,None],.37,1.65)
            tone=.815*tone+.185*Y(tone)[:,None]*[1.03,.97,.94]
            basecol=tone*(.725+.275*stain)*(detail*(1.07-.19*age)*(.245+.705*shade)*(.87+.15*c)*(1.-.27*wet))[:,None]
            rough=np.clip(.685-.23*wet+.38*(scan-.5)+.089*age,.405,.92)
        center=.739-.18*rain
        y=np.maximum(.0001,Y(basecol))
        hue=(y[:,None]+(basecol-y[:,None])*(.818+.037*day))*[1.016,.987+.009*day,.983]
        target=.0305+.096*smooth(.016,.078,y*(1.+.27*rain))+.21*y
        target-=day*(1.-.35*rain)*(.124+.126*smooth(.064,.155,target))*np.maximum(0,target-.0305)
        row(key+'30'+mode,hue*(target/np.maximum(.0001,Y(hue)))[:,None],np.clip(center+1.72*(rough-center),.385,.905))
        hue=(y[:,None]+(basecol-y[:,None])*(.687+.036*day-.04*bank))*[1.009,1.,.983]
        t1=y*(1+.20*rain)
        mid=.064*smooth(.009,.070,t1)+.0285*t1/(t1+.054)
        dusk=1+(1-day)*(.058+.103*smooth(.048,.091,mid))
        val=.0305+mid*dusk*(.717 if bank else 1.)*(1-.105*rain)
        val-=np.minimum(.003+.004*bank,mid*.41)*(1.-smooth(.019,.047,mid))
        row(key+'33'+mode,hue*(val/np.maximum(.0001,Y(hue)))[:,None],np.clip(center+1.60*(rough-center)+.035*(1-rain),.395,.913))
(batch/'estimates.json').write_text(json.dumps(report,indent=2))
