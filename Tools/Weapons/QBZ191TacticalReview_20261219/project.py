from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
import sys,cv2,numpy as np,numba
from common import *
@numba.njit()
def paint(P,F,C,D,rgb):
    H,W=D.shape
    for i in range(len(F)):
        p,q,r=P[F[i,0]],P[F[i,1]],P[F[i,2]]
        a,b,c=q-p;d,e,g=r-p;det=a*e-b*d
        if abs(det)<1.e-8:continue
        x,y,z=p
        for j in range(max(0,int(min(y,q[1],r[1]))),min(H,int(max(y,q[1],r[1]))+1)):
            for k in range(max(0,int(min(x,q[0],r[0]))),min(W,int(max(x,q[0],r[0]))+1)):
                u=((k-x)*e-(j-y)*d)/det;v=((j-y)*a-(k-x)*b)/det
                if min(u,v,1-u-v)<0:continue
                t=z+c*u+g*v
                if t>D[j,k]:
                    D[j,k]=t
                    for h in range(3):rgb[j,k,h]=C[i,h]
def vec(x):return x/np.maximum(1.e-9,np.linalg.norm(x,axis=-1,keepdims=True))


def project(draw,width,height,scale,centre,eye,up,ss=2):
    H=height*ss;W=width*ss
    D=np.full((H,W),-900.,'f');img=np.zeros((H,W,3),'f')
    c=vec(np.array(eye,dtype='d'));r=vec(np.cross(up,c));u=np.cross(c,r)
    for p,f,col in draw:
        V=(p-centre)@np.stack((r,-u,c),axis=1)*[scale*ss,scale*ss,1]+[W*.5,H*.5,0]
        bb=V[f];f=f[(bb[:,:,0].max(1)>0)&(bb[:,:,0].min(1)<W)&(bb[:,:,1].max(1)>0)&(bb[:,:,1].min(1)<H)]
        norm=vec(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]))
        norm*=np.sign(norm@c)[:,None]
        lam=np.maximum(0,norm@vec(.61*c+.72*u-.45*r))[:,None];glow=np.maximum(0,norm@vec(.65*c-.53*u+.2*r))[:,None]
        spec=np.maximum(0,norm@vec(c+.38*u-.25*r))[:,None]**24
        if callable(col):col=col(p[f].mean(1))
        rgb=np.array(col)*(.44+.63*lam+.15*glow)+47*spec
        paint(V,f,rgb,D,img)
    valid=D>-900
    steep=cv2.GaussianBlur(np.where(valid,D,0.),(0,0),ss*6.)
    img*=np.exp(-np.maximum(0,steep-D)*.046)[:,:,None]
    img[~valid]=[25,34,45]
    return Image.fromarray(np.clip(img,0,255).astype('uint8')).resize((width,height),Image.Resampling.LANCZOS)
if __name__=='__main__':
    out,w,base=map(Path,sys.argv[1:4])
    fig=Image.new('RGB',(1500,1060),(3,6,10))
    for i in range(3):
        v,f=raw(source(base,i,1)/'receiver.bin')
        v[:,1]*=-1
        p,t=raw(source(base,i,1)/'angled_foregrip1.bin');p[:,1]*=-1
        for j in [0,1]:
            draw=[(v,f,[149,166,183]),(p,t,[117,89,56])] if j==0 else [(v,f,[149,166,183])]
            fig.paste(project(draw,740,344,2.04,[0,312,58],([1,-.18,.22] if j==0 else [.18,-.06,-1]),([0,0,1] if j==0 else [1,0,0])),(j*750,i*354))
    fig.save(w/'shapes.png')
