"""Read the saved Site A V6.1 persistent mine grid in centimetres."""
from pathlib import Path
import numpy as np,math,csv
home=Path(__file__).resolve().parents[2] / "Work" / "SulfurMineQuest_20261231"
file=home/'Survey'/'SulfurMine'
x0,y0,w,h,step,draws,tris,missing=map(int,file.with_suffix('.csv').read_text('utf-8-sig').split(','))
ox,oy=-30700,22700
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
def propose():
    print('source',draws,tris,missing,xmin,ymin,'blocked %',round((mask>0).mean()*100,1))
    m=mask[jy(-2600):jy(3200),ix(-3400):ix(3000)]
    for j in range(0,m.shape[0],10):
        print(str(j*10-2600).rjust(6),''.join(' .,:+@'[math.ceil(5*np.mean(m[j:j+10,i:i+7]>0))] for i in range(0,m.shape[1],7)))
    X,Y=np.meshgrid(np.arange(-2190,301,30),np.arange(-1950,1201,30))
    out=[]
    for yaw in range(0,360,5):
        a=math.radians(yaw)
        dx,dy=math.cos(a),math.sin(a)
        r=margin(X,Y)
        level=ground(X,Y)
        top=level.copy();bottom=level.copy()
        for i in range(30,1201,30):
            xx,yy=X+dx*i,Y+dy*i
            r=np.minimum(r,margin(xx,yy))
            zh=ground(xx,yy)
            top=np.maximum(top,zh);bottom=np.minimum(bottom,zh)
        score=r+.2*np.minimum(margin(X,Y),400)-(top-bottom)*1.6+dy*35-dx*12-.055*np.hypot(X+650,Y+750)
        for k in range(4):
            j,i=np.unravel_index(score.argmax(),score.shape)
            x=X[j,i];y=Y[j,i]
            if r[j,i]>=160:out.append((round(float(score[j,i])),int(x),int(y),yaw,round(margin(x,y)),lane(x,y,yaw)))
            score[np.hypot(X-x,Y-y)<370]=-9999
    chosen=[]
    for v in sorted(out,reverse=True):
        if all(math.hypot(v[1]-a[1],v[2]-a[2])>290 for a in chosen):
            print(v)
            chosen.append(v)
            if len(chosen)>11:break
if __name__=='__main__': propose()
