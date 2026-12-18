"""Bake a UV-space material mask from the approved 191 V5 mesh. No change to the base material."""
from pathlib import Path
import numpy as np,cv2
t=Path(__file__).resolve().parent;name=t.parent.name
root=t.parents[2];cache=root/'Work'/name/'V5'
out=root/'SourceAssets'/name/'Overheat';out.mkdir(exist_ok=True,parents=True)
data=np.load(cache/'bake1.npy',mmap_mode='r')
labels=np.load(cache/'frame1.npy',mmap_mode='r')
img=np.zeros((4096,4096,3),dtype='u1')
for i in range(0,4096,256):
 s=slice(i,i+256);p=data[s]
 x,y,z,_,_,_,material,ao,edge=p.transpose(2,0,1)
 # Segmentation follows the existing spiral display surface only, leaving the
 # carbon panels, screws, sight, shared hardware and frame in their original finish.
 hot=(labels[s,:,6]==12)&(material>0)
 r=np.hypot(z,y-342.32)
 u=np.clip((659.-x)/544,0,1)
 peak=np.clip((r-9.)/6.5,0,1)
 around=np.arctan2(y-342.32,z)
 streak=.48+.24*np.cos(around*5.-x*.044)+.17*np.sin(around*9.+x*.127)+.095*np.sin(x*.206+around*3.)
 mask=np.clip((25.-r)/6.,0,1)*hot
 strength=mask*(.69+.31*peak)*(.45+.55*ao)
 img[s,:,0]=np.rint(255*strength).astype('u1')
 img[s,:,1]=np.rint(255*u*mask).astype('u1')
 img[s,:,2]=np.rint(255*np.clip(streak+.05*edge,0,1)*mask).astype('u1')
empty=np.uint8(data[:,:,6]==0)
dist,which=cv2.distanceTransformWithLabels(empty,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
pad=(empty>0)&(dist<=10.)
ind=np.flatnonzero(empty.ravel()==0)[which[pad]-1]
img[pad]=img.reshape(-1,3)[ind]
if not cv2.imwrite(str(out/'T_QBZ191_HeatMask.png'),cv2.cvtColor(img,cv2.COLOR_RGB2BGR),[cv2.IMWRITE_PNG_COMPRESSION,4]):raise IOError('Heat atlas')
print('HEAT_MASK_SAVED',out,flush=True)
