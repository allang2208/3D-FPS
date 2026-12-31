"""Read the saved ruined hunting lodge grid in centimetres."""
from pathlib import Path
import numpy as np,math,csv
home=Path(__file__).resolve().parents[2] / "Work" / "HunterLodgeQuest_20261231"
file=home/'Survey'/'HunterLodge'
x0,y0,w,h,step,draws,tris,missing=map(int,file.with_suffix('.csv').read_text('utf-8-sig').split(','))
ox,oy=0,0
xmin,ymin=x0-ox,y0-oy
raw=file.with_suffix('.bin').read_bytes()
z=np.frombuffer(raw,'<f4',w*h).reshape(h,w)
mask=np.frombuffer(raw,'u1',offset=w*h*4).reshape(h,w).copy()
mask[[0,-1],:]=255
mask[:,[0,-1]]=255
def ix(x):return np.rint((x-xmin)/10).astype('i')
def jy(y):return np.rint((y-ymin)/10).astype('i')
def ground(x,y):return z[jy(y),ix(x)]
def distances():
    cols=np.arange(w)
    ahead=cols-np.maximum.accumulate(np.where(mask,cols,-1000),axis=1)
    back=np.minimum.accumulate(np.where(mask,cols,10000)[:,::-1],axis=1)[:,::-1]-cols
    d=np.minimum(ahead,back).astype('i')**2
    best=d.copy()
    for off in range(1,61):
        np.minimum(best[off:],d[:-off]+off**2,out=best[off:])
        np.minimum(best[:-off],d[off:]+off**2,out=best[:-off])
    return np.sqrt(np.minimum(best,60**2))*10-7.08
D=distances()
def margin(x,y):return D[jy(y),ix(x)]
def lane(x,y,yaw):
    t=np.arange(0,1201,10)
    a=np.deg2rad(yaw)
    fx,fy=np.cos(a),np.sin(a)
    xs=x+fx*t;ys=y+fy*t
    levels=ground(xs,ys)
    clear=margin(xs,ys)
    return round(float(clear.min()-7.08),1), round(float(np.abs(levels-levels[0]).max()),1),round(float(np.abs(levels[8:]-levels[:-8]).max()),1)

flight=np.fromfile(file.with_suffix('.flight'),'<u8').reshape(h,w)
# Keep the full visible layer for spawn checks. Do not mistake foliage or a high
# lintel for a wall when sampling the flight corridor.
all_mask=mask.copy()
mask[:]=((flight & ((1<<24)-1))!=0).astype('u1')|(all_mask&28)
low=distances()
mask[:]=all_mask
def passage(x,y):
    return low[jy(y),ix(x)]
def terrain(x,y):
    gx=(x-xmin)/10;gy=(y-ymin)/10
    i=np.floor(gx).astype('i');j=np.floor(gy).astype('i')
    a=gx-i;b=gy-j
    return (1-b)*((1-a)*z[j,i]+a*z[j,i+1])+b*((1-a)*z[j+1,i]+a*z[j+1,i+1])
def onpad(x,y):
    a=abs(x-23650)-520;b=abs(y-10150)-680
    return np.hypot(np.maximum(0,a),np.maximum(0,b))+np.minimum(np.maximum(a,b),0)<=440
def open_spots(x0,y0,r,rad=99):
    x,y=np.meshgrid(np.arange(x0-r,x0+r+1,10),np.arange(y0-r,y0+r+1,10))
    height=ground(x,y)
    dd=np.hypot(x-x0,y-y0)
    grade=np.maximum.reduce([np.abs(ground(x+dx,y+dy)-height) for dx in (-70,0,70) for dy in (-70,0,70)])
    score=np.minimum(margin(x,y),270)+.2*np.minimum(passage(x,y),345)-dd*.32-grade*3.
    score[(grade>16)|(dd>r)|(margin(x,y)<rad)]=-9999
    out=[]
    for k in range(5):
        j,i=np.unravel_index(score.argmax(),score.shape)
        if score[j,i]<-1000:break
        a,b=x[j,i],y[j,i]
        out.append((int(a),int(b),int(height[j,i]),round(margin(a,b)),round(float(grade[j,i]),1)))
        score[np.hypot(x-a,y-b)<160]=-9999
    print('candidate',x0,y0,out)
def routes():
    X,Y=np.meshgrid(np.arange(22960,23751,10),np.arange(9380,10801,10))
    ok=onpad(X,Y)&(margin(X,Y)>123)
    X=X[ok];Y=Y[ok]
    out=[]
    print('possible takeoffs',len(X))
    if not X.size:return
    for yaw in range(90,265):
        a=math.radians(yaw);fx,fy=math.cos(a),math.sin(a)
        r=passage(X,Y)
        levels=ground(X,Y)
        dz=np.zeros(X.size)
        m=margin(X,Y)
        for d in range(20,1201,20):
            xx,yy=X+d*fx,Y+d*fy
            r=np.minimum(r,passage(xx,yy))
            dz=np.maximum(dz,np.abs(ground(xx,yy)-levels))
        target=passage(X+1125*fx,Y+1125*fy)
        score=r+.45*np.minimum(210,m)+.28*np.minimum(200,target)-.55*dz-.08*np.hypot(X-23170,Y-10250)
        score[dz>132]=-10000
        for _ in range(3):
            i=score.argmax()
            if score[i]<-100:break
            out.append((int(score[i]),int(X[i]),int(Y[i]),yaw,round(float(m[i])),round(float(r[i])),round(float(target[i])),round(float(dz[i]))))
            score[np.hypot(X-X[i],Y-Y[i])<140]=-10000
    best=[]
    for row in sorted(out,reverse=True):
        if all(math.hypot(row[1]-k[1],row[2]-k[2])>110 or abs(k[3]-row[3])>12 for k in best):
            print(row);best.append(row)
            if len(best)>=10:break

if __name__=='__main__':
    print('source',draws,tris,missing)
    for spot in [(20370,8370,400),(22330,11030,430),(23540,10500,410),(23470,9770,355),(23130,10230,350)]:open_spots(*spot)
    routes()
