import sys,cv2,numpy as np,numba
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from env import *
cv2.setNumThreads(4)
N=4096
tex=out/'Textures';tex.mkdir(exist_ok=True)
@numba.njit
def raster(tris):
    ids=np.full((N,N),-1,np.int16)
    xyz=np.zeros((N,N,3),np.float32)
    for t in tris:
        a,b,c=t;u,v=a[0]*N,a[1]*N
        x,y=b[0]*N-u,b[1]*N-v
        h,k=c[0]*N-u,c[1]*N-v
        det=x*k-y*h
        if abs(det)<1.e-8:continue
        for j in range(max(0,int(v+min(0.,y,k))),min(N,1+int(v+max(0.,y,k)))):
            for i in range(max(0,int(u+min(0.,x,h))),min(N,1+int(u+max(0.,x,h)))):
                s=i+.5-u;r=j+.5-v
                U=(s*k-r*h)/det;V=(x*r-y*s)/det
                if min(U,V,1.-U-V)<-1e-7:continue
                ids[j,i]=int(a[5])
                for z in range(3):xyz[j,i,z]=a[2+z]+U*(b[2+z]-a[2+z])+V*(c[2+z]-a[2+z])
    return ids,xyz
ids,xyz=raster(np.load(out/'saddle.npy'))
valid=ids>=0
print('uv',valid.mean(),flush=True)
_,labels=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
yy,xx=np.nonzero(valid);dst=np.where(~valid);src=labels[dst]-1;src=(yy[src],xx[src]);del yy,xx,labels
def pad(x):x[dst]=x[src];return x
pad(ids);pad(xyz)
rng=np.random.default_rng(13248)
noise=rng.standard_normal((N,N),dtype=np.float32)
flow=cv2.GaussianBlur(noise,(15,1),3)*1.63
rough=cv2.resize(rng.standard_normal((224,224),dtype=np.float32),(N,N),interpolation=cv2.INTER_CUBIC)
x,y,z=xyz.transpose(2,0,1)
bands=np.sin(z*160+x*.8+rough*.08)
glint=np.exp(-np.abs(abs(y)-17.1)*4.2)
tints=np.array([(47,50,55),(67,71,76),(87,90,94),(21,22,25),(152,153,152),(52,53,59),(198,197,181),(147,34,31)],np.float32)
def write(k,a):
    a=np.clip(a,0,255).astype('uint8')
    if a.ndim==3:a=cv2.cvtColor(a,cv2.COLOR_RGB2BGR)
    cv2.imwrite(str(tex/('T_HX10_DE_Saddle_'+k+'.png')),a,[cv2.IMWRITE_PNG_COMPRESSION,2])
bc=tints[ids]+(noise*1.74+flow*1.45+rough*1.06+bands*(1+2.4*(ids==2)))[:,:,None]
write('BC',bc);del bc
orm=np.empty((N,N,3),np.uint8)
orm[:,:,0]=np.clip(252.-24*(ids==3)-10*np.exp(-abs(z-1)*2)-6*glint,0,255)
orm[:,:,1]=np.clip(np.array([110,105,96,145,77,115,124,93],np.float32)[ids]+flow*5+noise*3+rough*5+bands*3,0,255)
orm[:,:,2]=np.array([199,209,232,148,242,170,55,65],np.uint8)[ids]
write('ORM',orm)
height=flow*.005+noise*.004+bands*.004
a=cv2.Sobel(height,cv2.CV_32F,1,0,ksize=3)*-.64
b=cv2.Sobel(height,cv2.CV_32F,0,1,ksize=3)*.64
n=127.49/np.sqrt(1+a*a+b*b)
write('N_GL',np.dstack((128+a*n,128+b*n,128+n)))
write('N_DX',np.dstack((128+a*n,127-b*n,128+n)))
for i,k in enumerate(['AO','Roughness','Metallic']):write(k,orm[:,:,i])
cv2.imwrite(str(tex/'T_HX10_DE_Saddle_Height.png'),np.clip(32768+height*54000,0,65535).astype('uint16'))
