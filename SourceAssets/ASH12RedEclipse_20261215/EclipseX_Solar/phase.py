"""Bake a seam-free polar vector from the original 4K corona chart, independent of the long-magazine UV."""
from surface import map_tri, W, cv2, np, N
source=W.parent/'ASH12EclipseX_20261215_R3'
f=np.load(source/'B_Corona.npz')
uv=np.load(source/'B_Corona_UV.npz')
tri=[];pos=[];ids=[]
for i in range(len(f['names'])):
    a=str(i);ti=f[a+'tri']
    tri.append(uv[a][ti]*[N,-N]+[0,N]);pos.append(f[a+'xyz'][ti]);ids.append(f[a+'mid'])
m,p,face=map_tri(np.concatenate(tri),np.concatenate(pos),np.concatenate(ids))
x=p[:,:,0]+174/1.55
z=p[:,:,2]+165/1.75
radius=np.maximum(np.hypot(x,z),.0001)
d=np.zeros((N,N,3),np.uint8)
d[:,:,2]=np.rint(127.5+127.5*x/radius)
d[:,:,1]=np.rint(127.5+127.5*z/radius)
d[:,:,0]=np.clip(np.minimum(radius-21,52-radius),0,1)*255
labels=cv2.distanceTransformWithLabels((m==0).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)[1]
idx=np.where(m>0);lb=labels[m==0]-1
d[m==0]=d[idx[0][lb],idx[1][lb]]
if not cv2.imwrite(str(W/'Package/Textures/T_EX_SolarPhase.png'),d,[cv2.IMWRITE_PNG_COMPRESSION,5]):raise IOError('phase')
