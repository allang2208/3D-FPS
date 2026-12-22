"""mm. Closed eight-sided font, carved stone archivolts, iris appliques and a scarf repair."""
from pathlib import Path
import os,json,math
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
from math import pi,cos,sin
W=Path(os.environ['DN_WORK'])
H=328.
notches=np.deg2rad([-36.,12.,61.])
profile=np.array([(0.15,0),(48,0),(77,0),(85,1),(89,4),(89,11),(88,15),(85,18),(83,19),(83,22),(78,24),(76,27),
 (70,30),(63,36),(56,44),(50,55),(45,69),(42,86),(41,101),(41,111),(44,114),(47,116),(48,120),
 (47,124),(43,126),(43,130),(46,133),(52,135),(57,141),(64,148),(75,154),(89,160),(103,168),(115,178),
 (125,190),(135,204),(142,216),(148,232),(153,253),(156,281),(157,293),(159,295),(162,297),(162,300),
 (160,302),(165,305),(168,309),(168,323),(166,327),(163,328),(151,328),(148,326),(147,322),
 (146,308),(143,300),(141,279),(138,257),(134,239),(129,222),(122,206),(110,192),(96,181),
 (81,172),(64,165),(47,161),(24,158),(.15,158)],float)
def width(z):return np.interp(z,profile[2:50,1],profile[2:50,0])
def folded(t):return (t+pi/8)%(pi/4)-pi/8
def radius(t,a):
    d=np.abs(folded(t));d-=np.maximum(d-.343,0)**2*5.02
    return a/np.cos(d)
def horizontal(t,a,z):
    r=radius(t,a)
    return np.stack([r*np.sin(t),-r*np.cos(t),np.broadcast_to(z,np.shape(r))],axis=-1)
def chip(t):
    v=np.abs(t[...,None]-notches)
    return np.max(14.*np.exp(-np.power(v/.065,3)),axis=-1)
def make():
    out=[]; names=[]
    def sheet(label,p,kind,closed=False,rev=False):
        q,r=p.shape[:2]
        ii=np.arange(q-1)[:,None]*r+np.arange(r if closed else r-1)
        jj=ii+1
        if closed:jj=(ii//r)*r+jj%r
        face=np.stack([ii,jj,jj+r,ii+r],-1).reshape(-1,4)
        if rev:face=face[:,::-1]
        def dist(a,axis):return np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=axis),axis=-1).mean(1-axis))]
        u=dist(np.concatenate((p,p[:,:1]),axis=1) if closed else p,1); v=dist(p,0)
        U,V=np.meshgrid(u,v);g=np.stack([U/u[-1],V/v[-1]],axis=-1)
        st=np.stack([g[:-1,:-1],g[:-1,1:],g[1:,1:],g[1:,:-1]],axis=2).reshape(-1,4,2)
        if rev:st=st[:,::-1]
        out.append((p.reshape(-1,3),face,st,kind,(u[-1],v[-1])))
        names.append(label)
    t=np.linspace(-pi,pi,192,endpoint=False)
    ring=[]
    for i,(a,z) in enumerate(profile):
        r=np.full_like(t,a);h=np.full_like(t,z)
        h-=chip(t)*np.clip((z-302)/23,0,1)
        grain=.29*np.sin(t*24+z*.23)+.23*np.cos(t*77+z*.18)+.20*np.sin(t*15-.02*z)
        r+=(grain+np.sin(8*t)*.27)*min(1,a/21)
        if 11<=i<=27:r+=np.cos(t*24)*1.72*np.sin((i-11)*pi/16)**2
        if 27<=i<=39:r+=np.cos(t*24)*1.35*np.sin((i-27)*pi/12)**2
        if 38<=i<=51:
            defect=np.exp(-((t-.52-(z-315)*.003)/.092)**2)*np.clip((z-288)/40,0,1)
            h-=5.8*defect
            r-=3.7*defect
        if 2<i<49:
            r-=(np.maximum(np.sin(t*23+z*.18)*np.sin(137*t-z*.28)-.51,0)**1.5)*5.3
        ring.append(horizontal(t,r,h))
    sheet('Font / basin and foot',np.array(ring),0,True)
    # Frontage in each octant. Cubic rails follow the sloping walls in real space.
    def xyz(k,x,z,d):
        a=k*pi/4
        return np.stack([x*np.cos(a)+(width(z)+d)*np.sin(a),x*np.sin(a)-(width(z)+d)*np.cos(a),z],-1)
    def rail(k,code,pts,r,depth,count,kind=1,sides=6):
        knots=np.asarray(pts,float)
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(knots,axis=0),axis=1))]
        q=np.linspace(0,d[-1],count);x,z=CubicSpline(d,knots)(q).T
        f=np.linspace(0,1,count)
        vx,vz=np.gradient(x),np.gradient(z);b=np.hypot(vx,vz)
        vx/=b;vz/=b
        phi=np.arange(sides)*2*pi/sides
        rr=np.broadcast_to(r if np.ndim(r)==0 else np.interp(f,np.linspace(0,1,len(r)),r),x.shape)
        rr=rr.copy();rr[[0,-1]]=.10
        u=rr[:,None]*np.cos(phi);h=rr[:,None]*np.sin(phi)
        p=xyz(k,x[:,None]-vz[:,None]*u,z[:,None]+vx[:,None]*u,h+depth)
        sheet(code,p,kind,True)
    def leaf(k,root,tip,mid,wide,dep,h,kind,n=11):
        # Sculpt a ridge down the centre and curl both sides back into the carving.
        q=np.linspace(0,1,n)[:,None]; a=np.array(root);b=np.array(tip);c=np.array(mid)
        path=(1-q)**2*a+2*(1-q)*q*c+q*q*b;dx,dz=np.gradient(path,axis=0).T;m=np.hypot(dx,dz)
        u=np.linspace(-1,1,7)[None,:]; bow=(np.maximum(np.sin(pi*q),0)**.74)
        f=wide*bow*u
        y=dep+(h*(1.-abs(u)**1.18)+1.24*np.sin(5*u+q*4))*bow
        y-=3.6*abs(u)**5+3.*(1.-bow)
        p=xyz(k,path[:,0,None]-dz[:,None]/m[:,None]*f,path[:,1,None]+dx[:,None]/m[:,None]*f,y)
        sheet('Iris / petal',p,kind,False,True)
    for k in range(8):
        for s in [-1,1]:
            rail(k,'Arch / outer',[(43*s,190),(51*s,215),(54*s,250),(45*s,269),(27*s,282),(0,293)],
                 [1,3.6,4.25,4.6,4.,3.85],1.35,16)
            rail(k,'Arch / bead',[(38*s,192),(45*s,217),(47*s,247),(39*s,266),(23*s,277),(0,287)],2.0,1.9,15)
            rail(k,'Cusp',[(47*s,224),(36*s,241),(40*s,252),(29*s,258),(26*s,267),(16*s,280)],
                 [0,2,2.9,2,1],1.3,10)
            rail(k,'Buttress',[(48*s,181),(55*s,220),(60*s,259),(62*s,296)],[.2,2.4,3.8,3.3],1.3,9)
            leaf(k,(0,155),(26*s,204),(4*s,191),6,1.3,4.8,1,9)
        if k%2==0:
            rail(k,'Iris / stalk',[(0,157),(-1.3,193),(1,224),(0,245)],[.25,3,3.45,2.2],2.3,10)
            for s in [-1,1]:
                leaf(k,(0,222),(35*s,228),(24*s,257),8.3,3.1,8.7,2)
                leaf(k,(1*s,230),(15*s,262),(24*s,243),5.4,3.0,7.2,2,9)
                leaf(k,(3*s,225),(34*s,216),(32*s,239),6.,3.9,6.8,2,10)
                rail(k,'Anther',[(s*2,230),(s*13,236),(s*23,233),(s*28,228)],1.56,10.,9,3,5)
            leaf(k,(0,227),(0,274),(-2,251),9.,4.2,11.1,2,13)
            rail(k,'Iris / rib',[(0,229),(-.7,243),(-1,252),(0,268)],[.1,1.3,1.1,.1],13.,8,3,5)
        else:
            for s in [-1,1]:
                rail(k,'Lancet',[(s*23,181),(s*26,227),(s*21,243),(0,266)],[.1,3.,2.6,1.9],1.2,12)
                leaf(k,(0,194),(s*17,238),(s*3,222),5,1.,5.,1,8)
    # Forged saddle over the damaged right-hand lip, and irregular branching gold seams.
    t0=np.linspace(.432,.624,15);rows=[]
    for a,z,offset,f in [(157,275,-.049,.03),(160,285,-.049,.31),(161,294,-.038,.57),(165,298,-.023,.8),
                  (168,306,-.01,.92),(169,313,0,1.),(170,325,.013,.98),(165,328,.017,.97),
                  (151,328,.017,.92),(146,323,.017,.90),(145,312,.009,.66),(145,302,.0,.1)]:
        tt=.528+(t0-.528)*f+offset
        wgt=np.exp(-((tt-.52-(z-315)*.003)/.092)**2)*np.clip((z-288)/40,0,1)
        rows.append(horizontal(tt,a-2.*wgt, z-4.5*wgt+np.sin(tt*70)*.65))
    sheet('Forged rim repair',np.array(rows),3)
    for k in [1,5]:
        rail(k,'Gold / split',[(-50,286),(-55,273),(-50,264),(-55,249),(-52,229)],[2.9,1.6,2.1,.7,.1],2.,17,3,5)
        rail(k,'Gold / spur',[(-51,264),(-42,261),(-38,251),(-34,249)],[1.5,.96,.1],3.9,9,3,5)
    # Separate island per relief strip. Pack by measured arc lengths.
    sizes=[u[-1] for u in out]
    def pack(scale):
        rect={0:(0,0,4096,2340,False)};x=0;y=2340;line=0
        for j in sorted(range(1,len(out)),key=lambda i:-min(sizes[i])):
            du,dv=sizes[j];a,b=[max(24,round(t*scale)+14) for t in [max(du,dv),min(du,dv)]]
            if x+a>4096:x=0;y+=line;line=0
            rect[j]=(x,y,a,b,dv>du);x+=a;line=max(line,b)
        return rect,y+line
    s=6.
    while True:
        rect,used=pack(s)
        if used<=4096:break
        s-=.035
    pp=[];tt=[];ff=[];idx=[];nb=0
    for j,(p,f,uv,kind,_) in enumerate(out):
        x,y,a,b,rot=rect[j]
        if rot:uv=np.stack([uv[...,1],1.-uv[...,0]],-1)
        st=(uv*[a-15,b-15]+[x+7.5,4096-y-b+7.5])/4096
        pp.append(p);tt.append(st);ff.append(f+nb);idx.extend([kind]*len(p));nb+=len(p)
    np.savez(W/'Author/Carving.npz',v=np.vstack(pp).astype('f'),q=np.vstack(ff),uv=np.vstack(tt).astype('f'),material=np.array(idx),names=names,rect=np.array([rect[i] for i in range(len(rect))]))
    info=dict(height_mm=H,aperture_across_flats_mm=294,stream_angles_deg=np.rad2deg(notches).tolist(),
        carvings=len(out),triangles=2*len(np.vstack(ff)),coordinates='mm Z up / -Y front',layout='4096, exclusive islands, 7.5 pixel gutter per side',density_trim=s)
    (W/'Author/Font.json').write_text(json.dumps(info,indent=2));print(info)
if __name__=='__main__':make()
