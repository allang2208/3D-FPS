from pathlib import Path
import os,sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'R5'))
from base import *
sys.stdout.reconfigure(encoding='utf-8')
from PIL import Image, ImageDraw, ImageFont
import cv2, numba
if 'repair' in sys.argv:WORK=WORK/'Final'
N=4096
cv2.setNumThreads(6)
@numba.njit
def atlas(a):
    ids=np.full((N,N),-1,dtype=np.int16)
    xyz=np.zeros((N,N,3),dtype=np.float32)
    overlap=np.zeros(1000,dtype=np.int32)
    for tri in a:
        A,B,C=tri
        u,v=A[0],A[1]
        x,y=B[0]-u,B[1]-v
        h,k=C[0]-u,C[1]-v
        den=x*k-y*h
        if abs(den)<.0000001:continue
        for j in range(max(0,int(min(v,B[1],C[1]))),min(N,int(max(v,B[1],C[1]))+1)):
            for i in range(max(0,int(min(u,B[0],C[0]))),min(N,int(max(u,B[0],C[0]))+1)):
                p=i+.5-u;q=j+.5-v
                a1=(p*k-h*q)/den;a2=(x*q-p*y)/den
                if min(a1,a2,1-a1-a2)<-1e-12:continue
                ind=int(A[5]);t=N-1-j
                if ids[t,i]>=0 and min(a1,a2,1-a1-a2)>.0001:overlap[ind]+=1
                ids[t,i]=ind
                for l in range(3):xyz[t,i,l]=A[l+2]+a1*(B[l+2]-A[l+2])+a2*(C[l+2]-A[l+2])
    return ids,xyz,overlap

WORK=OUT.parent/'Model_R6/Work/Final'
TEX=OUT.parent/here.name/'Textures'
geo=np.load(WORK/'geo0.npy')
mi=np.load(WORK/'mat0.npy')
geo[mi==3,:,5]=998
ids,xyz,_=atlas(geo.astype(np.float64))
ix=ids==998
x,y,z=xyz[ix].T
q=y*.954+z*.301+np.sign(y-48.)*.08*np.maximum(0.,14.-abs(x))**1.58
r=z*.954-y*.301
dx=(q/1.43+np.floor(r/1.24)*.5)%1.-.5
dy=(r/1.24)%1.-.5
dot=np.clip((.155-dx*dx-dy*dy)*9,0.,1.)
dot=dot*dot*(3-2*dot)
def read(k):return cv2.imread(str(TEX/('T_Ferro_Shell_'+k+'.png')),cv2.IMREAD_UNCHANGED)
def save(k,a):cv2.imwrite(str(TEX/('T_Ferro_Shell_QuickDot_'+k+'.png')),a)
bc=read('BC');orm=read('ORM');norm=read('N_DX')
bc[ix]=np.clip(bc[ix]*.44+np.array([12.,10.,9.])+dot[:,None]*15,0,255)
orm[ix,1]=160-dot*27
ht=np.zeros_like(ids,dtype=np.float32)
ht[ix]=dot*.56
a=cv2.Sobel(ht,cv2.CV_32F,1,0,ksize=3)[ix]*-.39
b=cv2.Sobel(ht,cv2.CV_32F,0,1,ksize=3)[ix]*-.39
nz=127.49/np.sqrt(1+a*a+b*b)
norm[ix]=np.stack([128+nz,128+b*nz,128+a*nz],axis=-1)
save('N_DX',norm);save('BC',bc);save('ORM',orm)
