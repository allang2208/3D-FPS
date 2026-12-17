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

# Actual leaf & bank parameters. One repeatable instance variation per kit.
rng.random((128000,2))  # Start at the V33 instance sequence.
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
        y0=np.maximum(.0001,Y(basecol))
        center=.739-.18*rain
        hue=(y0[:,None]+(basecol-y0[:,None])*(.687+.036*day-.04*bank))*[1.009,1.,.983]
        t1=y0*(1+.20*rain)
        mid=.064*smooth(.009,.070,t1)+.0285*t1/(t1+.054)
        dusk=1+(1-day)*(.058+.103*smooth(.048,.091,mid))
        val=.0305+mid*dusk*(.717 if bank else 1.)*(1-.105*rain)
        val-=np.minimum(.003+.004*bank,mid*.41)*(1.-smooth(.019,.047,mid))
        gr=np.clip(center+1.6*(rough-center)+.035*(1-rain),.395,.913)
        row(key+'33'+mode,hue*(val/np.maximum(.0001,Y(hue)))[:,None],gr)
        top=sat(.45*peak+.35*shelter+.20*crev if bank else .46*c+.54*shade)
        val=np.maximum(.027,val*((.635+.176*top) if bank else (.89+.195*top)))
        hue*=np.array([1.035,.948,.905])+top[:,None]*[0,.06,.036]
        row(key+'34'+mode,hue*(val/np.maximum(.0001,Y(hue)))[:,None],gr)
cur=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34")
d=json.loads((cur/'interior.json').read_text())
def shade(k):
    entry=d[k]
    b=np.array(entry['tint'])
    return Y(b+(b@np.array([.299,.587,.114])-b)*entry['params']['Desaturate'])
ratios={}
for a,b in [('TavernFurniture','TavernFrame'),('ShopPanel','ShopCabinet')]:
    ratios[a]=round(shade(a)/shade(b),4)
for mode in ['Day','Dusk','Rain']:
    for v in ('33','34'):
        ratios[v+mode]=round(report['Blade'+v+mode]['Y50']/report['Bank'+v+mode]['Y50'],4)
# Archived interior captures. Sample recognisable parts only, without repainting any image.
images=["F:/FPSGAMEData/ArtReviews/HillsVillageTavern/PolishV2_1F_20261201/01_1f_entry_wide.png","F:/FPSGAMEData/ArtReviews/HillsVillageTavern/PolishV2_1F_20261201/07_1f_south_entry_console_bench.png","F:/FPSGAMEData/ArtReviews/HillsVillageTavern/PolishV2_1F_20261201/08_1f_evening_candlelight_wide.png","F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R11_ClipZFightFix20261203/Shots/03_1f_counter_bookcase_lod1_check.png","F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R11_ClipZFightFix20261203/Shots/04_1f_credenza_jar_basket_ladder.png","F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R11_ClipZFightFix20261203/Shots/06_2f_execdesk_bottom_salon.png"]
pairs=[
    (0,'酒馆大厅','吧台面',[571,390,818,402],'柜门内框',[668,437,734,469]),
    (1,'酒馆门厅','入口柜面',[110,448,318,463],'下部踢脚',[111,594,319,611]),
    (4,'魔法商店','柜门面板',[924,379,1024,578],'立柱内框',[845,375,877,574])
]
spots=[]
for index,label,lit,a,shadow,b in pairs:
    im=np.asarray(Image.open(images[index]).convert('RGB'),dtype=float)/255.
    def spot(name,rect):
        x1,y1,x2,y2=rect
        colors=im[y1:y2,x1:x2,:]
        return dict(name=name,box=rect,code=int(round(255*np.median(Y(colors)))),
                    color='#%02x%02x%02x'%tuple(np.round(255*np.median(colors,axis=(0,1))).astype(int)))
    spots.append(dict(label=label,file=images[index],lit=spot(lit,a),shadow=spot(shadow,b)))
(cur/'layers.json').write_text(json.dumps(dict(report=report,ratios=ratios,spots=spots),indent=2,ensure_ascii=False),encoding='utf8')
print(ratios)
for item in spots:print(item['label'],item['lit']['code'],item['shadow']['code'])
for k in ['Blade33Day','Bank33Day','Blade34Day','Bank34Day']:print(k,report[k]['Y50'],report[k]['S50'])
