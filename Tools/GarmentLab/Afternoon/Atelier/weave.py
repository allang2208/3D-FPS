"""Bake cut-specific nap, dart relief and edge yarn from the draped high surfaces."""
from pathlib import Path
import sys,os,json
import numpy as np
from scipy.ndimage import gaussian_filter,map_coordinates
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loom import a,root,g,charts,swatches,basis,unit,mm,output
extras={'Shawl':(16,16,2016,770),'Turn_l':(16,818,960,490),'Turn_r':(1020,818,1008,490)}
patches={'Patch':(16,1344,645,689),'Pocket':(693,1344,650,689),'Welt':(1375,1344,654,689)}
low=np.load(a/'tailored.npz');high=np.load(a/'high.npz')
matnames={k:v['mat'] for f in (root/'Pattern/forms.json',root/'Overlays/Pattern/forms.json') for k,v in json.loads(f.read_bytes()).items()}
def smooth(t):
    x=np.clip(t,0,1);return x*x*(3-2*x)
def bell(x):return np.exp(-x*x)
def hashnoise(shape,generator,step=1,stretch=1):
    x,y=shape
    if step==1 and stretch==1:return generator.standard_normal((x,y)).astype('f')
    points=generator.standard_normal((max(3,int(x/step)),max(3,int(y/step/stretch)))).astype('f')
    return map_coordinates(points,np.meshgrid(np.arange(x)/step,np.arange(y)/step/stretch,indexing='ij'),mode='grid-wrap',order=3)
def put(dst,xywh,z):
    x,y,w,h=xywh
    dst[y-10:y+h+10,x-10:x+w+10]=np.pad(np.clip(z,0,255).astype('B'),((10,10),(10,10),(0,0)),mode='edge')
def bake_panel(key,w,h,number):
    p=low[key].astype('f');hp=high[key].astype('f')
    if key!='Coat':
        p=np.column_stack((p,p[:,:1]));hp=np.column_stack((hp,hp[:,:1]))
    u,v,n=basis(p);hu,hv,hn=basis(hp)
    arc=np.linalg.norm(np.diff(p,axis=1),axis=2).sum(1).mean()
    if os.environ.get('AFTERNOON_NACRE')=='1':
        # Follow the actual stations on each panel. Keep full yarn repeats around closed cuts.
        cross=np.c_[np.zeros(len(p)),np.cumsum(np.linalg.norm(np.diff(p,axis=1),axis=2),axis=1)]
        knots=np.mean(cross/cross[:,-1:],axis=0)
    run=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=2).mean(1))]
    mat=mm(matnames[key]);section=np.empty((h,w,9),'B')
    rng=np.random.default_rng(1745+number)
    # Linen slubs, soot at the lower hem, sun bleach at the outer fold only.
    grain=hashnoise((h,w),rng);streak=hashnoise((h,w),rng,20,.13)
    stain=hashnoise((h,w),rng,41,.83);marble=hashnoise((h,w),rng,5)
    for start in range(0,h,96):
        end=min(h,start+96);sub=slice(start,end)
        yy,xx=np.meshgrid(np.arange(start,end,dtype='f')/(h-1),np.arange(w,dtype='f')/(w-1),indexing='ij')
        def sample(q):
            uv=[yy*(q.shape[0]-1),xx*(q.shape[1]-1)]
            return np.stack([map_coordinates(s,uv,order=1,mode='nearest')for s in q.transpose(2,0,1)],-1)
        d=np.interp(yy*(len(run)-1),np.arange(len(run)),run);width=xx*arc
        f=grain[sub];t=streak[sub];s=stain[sub];m=marble[sub]
        wool=key in ('Mantle','Shawl');linen=key.startswith(('Sleeve','Turn')) or key=='Coat'
        pitch=45 if wool else 51 if linen else 53
        if os.environ.get('AFTERNOON_NACRE')=='1':
            scale=np.interp(xx,np.linspace(0,1,len(knots)),knots)
            pitch=53 if wool else 62
            arc=round(arc*pitch/1024)*1024/pitch if key!='Coat' else arc
            width=scale*arc
            if key in ('Shawl','Mantle'):
                along=np.vstack([np.zeros(p.shape[1]),np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=-1),axis=0)])
                d=map_coordinates(along,[yy*(len(p)-1),xx*(p.shape[1]-1)],order=1)
        tex=mat[((d+.023*s+.005*f)*pitch).astype(int)%1024,((width+.028*m+.012*s)*pitch).astype(int)%1024].astype('f')
        # Reconstruct matching tangents at identical cut coordinates.
        ts=unit((tex[:,:,3:6]/127.5-1)*[1.58,1.58,1.])
        world=unit(sample(hu)*ts[:,:,0,None]+sample(hv)*ts[:,:,1,None]+sample(hn)*ts[:,:,2,None])
        tangent=unit(np.stack([np.sum(world*sample(q),-1)for q in (u,v,n)],-1))
        end_dist=run[-1]-d
        fold=np.minimum(d,end_dist);side=np.minimum(xx,1-xx)*arc
        if os.environ.get('AFTERNOON_NACRE')=='1':
            side=np.minimum(width,arc-width)
            if key in ('Shawl','Mantle'):
                end_dist=np.interp(xx,np.linspace(0,1,p.shape[1]),along[-1])-d
                fold=np.minimum(d,end_dist)
        if key=='Coat':fold=np.minimum(fold,side)
        stitches=2 if not wool else 1
        fuzz=np.clip(.36+.08*m+.28*f+.13*s,0,1)
        edge=bell(fold/(.33+.31*fuzz))
        second=bell((fold-1.26)/.14)
        stitch_row=bell((fold-.68)/.082)+.84*bell((fold-1.11)/.075)*(stitches==2)
        thread=stitch_row*(np.mod(np.where(side<1.27,d,width)+.034*m,.48)<.292)
        channel=bell((fold-.717)/.178)+.82*second
        # Needle holes flank a twin line in the cloth, without a painted shadow.
        hem=bell(end_dist/(3.4+1.2*fuzz))
        transfer=.055*f+.048*t+.046*s+.025*m
        warp=(np.sin(2*np.pi*width*3.4+.51*s)*.045+.042*np.sin(2*np.pi*d*3.4+.33*t))
        value=1+transfer+warp-.115*channel-.06*hem
        if wool:
            value+=.076*f+.049*m+.11*bell((fold-.52)/.29)-.25*bell((fold-1.53)/.62)
            value*=.80+.20*smooth(yy/.42)
        if linen:
            value+=.055*t-.093*smooth((yy-.80)/.20)*np.maximum(.28,.85+.35*s)
            if key=='Coat':
                value-=.143*bell((side-2.0)/.21)
                value-=.087*bell((side-4.6)/.28)
        if key=='Tunic':
            value-=.15*bell((fold-1.5)/.24)
        if key.startswith('Leg'): value+=.06*np.cos(d*1.3+.27*width+1.5*s)
        color=tex[:,:,:3]*value[:,:,None]
        edge_dye=[129,118,102] if wool else [203,166,117]
        color+=edge[:,:,None]*fuzz[:,:,None]*(np.array(edge_dye)-color)*.64
        yarn=np.array([147,129,103] if wool else [148,113,79] if linen else [139,119,93])
        color+=(yarn-color)*np.minimum(1.,.94*thread)[:,:,None]
        # Dust works into the hems, never into the paper, scales or brass.
        color[:,:,:2]*=(1.-.04*hem[:,:,None]);color[:,:,2]*=(1.-.135*hem)
        tex[:,:,:3]=color
        height=.27*thread-.16*channel+.09*edge+.068*t+.043*f
        dy,dx=np.gradient(height)
        tangent[:,:,0]-=dx;tangent[:,:,1]-=dy
        tex[:,:,3:6]=127.5+127.5*unit(tangent)
        tex[:,:,6]=np.clip(243.+7*f-21*channel-26*second-12*s,150,255)
        tex[:,:,7]=np.clip(tex[:,:,7]-11+15*t+5*f-24*thread,121,248)
        section[sub]=np.clip(tex,0,255).astype('B')
    return section
def textiles():
    for i,(table,size,name) in enumerate([(charts,4096,'Cloth'),(extras,2048,'Trims')]):
        atlas=np.empty((size,size,9),'B');atlas[:]=[38,35,33,128,128,255,253,209,0]
        for j,(key,rect) in enumerate(table.items()):
            put(atlas,rect,bake_panel(key,*rect[2:],10*i+j));print('Projected',key,flush=True)
        if i:
            for j,(key,rect) in enumerate(patches.items()):
                w,h=rect[2:];rng=np.random.default_rng(j+47122)
                y,x=np.meshgrid(np.arange(h)/h,np.arange(w)/w,indexing='ij')
                m=hashnoise((h,w),rng,24);fine=hashnoise((h,w),rng)
                tex=mm('Linen')[(y*951).astype(int),(x*911).astype(int)].astype('f')
                r=np.minimum.reduce([x,y,1-x,1-y])
                seam=bell((r-.049)/.008)+bell((r-.078)/.005)
                stitch=(np.mod((x+y)*23.,1.)<.56)*seam
                dye=np.array([[.89,.86,.83],[.985,.947,.903],[.896,.881,.85]][j])
                tex[:,:,:3]*=(1+.063*m+.052*fine-.21*seam+.11*stitch-.13*bell(r/.019))[:,:,None]*dye
                tex[:,:,6]=245-30*seam;tex[:,:,7]=192+13*fine
                put(atlas,rect,tex)
        output(atlas,name)
def hardware():
    tex=np.empty((2048,2048,9),'B');rg=np.random.default_rng(37051)
    # Each swatch has its own working direction and finish. Leave the outer 6% as bleed.
    profile=[([61,38,27],147,0),([94,54,32],134,0),([185,127,60],92,231),([225,217,201],88,57),([24,32,54],192,0),([54,110,155],166,0),([193,162,118],164,0),([31,22,20],181,0)]
    for k,(base,rough,metal) in enumerate(profile):
        w=512;h=1024
        X,Y=np.meshgrid((np.arange(w)/w-.06)/.88,(np.arange(h)/h-.06)/.88)
        d=np.minimum.reduce([abs(X),abs(Y),abs(1-X),abs(1-Y)])
        f=hashnoise((h,w),rg);m=hashnoise((h,w),rg,24,.54);grain=hashnoise((h,w),rg,2)
        clouds=hashnoise((h,w),rg,64);t=hashnoise((h,w),rg,6)
        color=np.zeros((h,w,3),'f')+base;R=rough+4.8*f+6.*grain;M=metal+1.3*m
        H=.066*grain;A=249.+f
        if k in (0,1,7):
            scar=bell((.49*grain+t+.1*m)/.19)
            abrasion=np.clip(bell(d/.058)*(.72+.23*grain+.25*t)+smooth((m+clouds*.4-1.29)/1.53),0,1)
            edge=bell((d-.057)/.004)
            color+=(9*clouds+8*m+5*grain+4.8*f+4*t-6*scar)[:,:,None]*[1.,.84,.56]
            color+=abrasion[:,:,None]*[48,34,20];color-=edge[:,:,None]*[23,16,10]
            H+=.15*t-.12*scar-.115*edge+.04*f
            R+=9*t+12*m-19*abrasion
            A-=13*edge+8*scar
        elif k==2:
            tarnish=smooth((m-.31+clouds*.47)/1.46)
            lost=bell(d/.064)
            color+=(grain*7+f*6+t*4)[:,:,None]+lost[:,:,None]*[37.,44.,29.]-tarnish[:,:,None]*[76.,52.,16.]
            H+=.049*t+.045*f;R+=52*tarnish-27*lost;M-=67*tarnish
        elif k==3:
            # Shell nacre: opalescence and a narrow burnished gold rim, not flat white triangles.
            lines=bell((np.sin(76*Y+X*9.+m*.71+f*.06))/.135)
            wash=np.sin(10*X+1.7*m+Y*3.5)
            edge=bell((d-.044)/.017)
            color += (m*5+f*3+grain*3+lines*6)[:,:,None]+wash[:,:,None]*[7,2,-8]
            color+=(np.array([189,141,72])-color)*edge[:,:,None]
            H=.035*t+.022*lines+.13*edge
            R+=8*m+5*t;M+=edge*148
        elif k==6:
            pages=hashnoise((h,w),rg,1.28,120.)
            color+=(19*pages+3*f+7*m)[:,:,None];H=.26*pages;R+=21*pages
        elif k in (4,5):
            color+=(4*f+5*t+5*m)[:,:,None];H+=.09*np.sin(X*1024)
        y,x=k//4*1024,k%4*512
        dy,dx=np.gradient(H)
        tex[y:y+h,x:x+w]=np.clip(np.dstack([color,unit(np.stack([-dx,-dy,np.ones_like(dx)],-1))*127.5+127.5,A,R,M]),0,255).astype('B')
    output(tex,'Findings')
if __name__=='__main__':
    textiles();hardware()
    (a/'charts.json').write_text(json.dumps(dict(Cloth=charts,Trims={**extras,**patches},Findings=swatches),indent=2))
