"""Author a shared detail mask on the delivered parchment UVs. glTF axes: Y up, Z front."""
from pathlib import Path
import json, struct, sys
import numpy as np
import cv2

project = Path(__file__).resolve().parents[3]
src = project/'SourceAssets/MagicScroll5080_20260911/Delivery/magic_scroll.glb'
dest = Path(sys.argv[1])
dest.mkdir(parents=True,exist_ok=True)
raw=src.read_bytes()
size=struct.unpack_from('<I',raw,12)[0]
gltf=json.loads(raw[20:20+size])
binary=memoryview(raw)[28+size:]
def stream(index,width):
    a=gltf['accessors'][index]
    v=gltf['bufferViews'][a['bufferView']]
    start=v.get('byteOffset',0)+a.get('byteOffset',0)
    dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
    stride=v.get('byteStride',np.dtype(dtype).itemsize*width)
    return np.ndarray((a['count'],width),dtype,buffer=binary,offset=start,
                      strides=(stride,np.dtype(dtype).itemsize))
prim=gltf['meshes'][0]['primitives'][0]
xyz=stream(prim['attributes']['POSITION'],3)*100
N=2048
uv=stream(prim['attributes']['TEXCOORD_0'],2)*N-.5
faces=stream(prim['indices'],1).reshape(-1,3)
field=np.zeros((N,N,3),np.float32)
used=np.zeros((N,N),np.uint8)
for ids in faces:
    p,q,r=uv[ids]
    x0,y0=np.maximum(np.ceil(uv[ids].min(axis=0)).astype(int),0)
    x1,y1=np.minimum(np.floor(uv[ids].max(axis=0)).astype(int),N-1)
    if x0>x1 or y0>y1:continue
    a,b=q-p,r-p
    det=a[0]*b[1]-a[1]*b[0]
    if abs(det)<1.e-6:continue
    xs=np.arange(x0,x1+1,dtype='f')[None,:]-p[0]
    ys=np.arange(y0,y1+1,dtype='f')[:,None]-p[1]
    u=(b[1]*xs-b[0]*ys)/det
    v=(a[0]*ys-a[1]*xs)/det
    iy,ix=np.nonzero((u>=0)&(v>=0)&(u+v<=1))
    A,B,C=xyz[ids]
    field[iy+y0,ix+x0]=A+u[iy,ix,None]*(B-A)+v[iy,ix,None]*(C-A)
    used[iy+y0,ix+x0]=1

# Distances in cm. Compose a workshop drawing in dark ink on the roll's outer leaf.
x,h,z=field[used>0].T
y=h-18.1
theta=np.arctan2(y,x)
rad=np.hypot(x,y)
def line(d,width=.03):
    return np.clip((width+.026-abs(d))/.052,0,1)
def segment(x0,y0,x1,y1,w):
    dx,dy=x1-x0,y1-y0
    t=np.clip(((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy),0,1)
    return line(np.hypot(x-x0-t*dx,y-y0-t*dy),w)
tooth=np.remainder(theta+np.pi/12,np.pi/6)-np.pi/12
gear=np.maximum(1.29-rad,np.minimum(1.57-rad*np.cos(tooth),.162-abs(rad*np.sin(tooth))))
teeth=np.clip((np.minimum(gear,rad-1.05)+.02)*25,0,1)
# The centre compass is a solid graphic with a small negative-space pivot.
pivot=np.hypot(x,y-.54)
compass=np.maximum.reduce([segment(0,.53,.568,-.61,.104),segment(0,.53,-.568,-.61,.104),
                           segment(-.61,-.193,.61,-.193,.054),line(pivot-.185,.091)])
compass*=np.clip((pivot-.077)*35,0,1)
guides=np.maximum.reduce([line(rad-1.81,.016),line(rad-1.692,.022)*(np.cos(theta*36)>.28),
                         segment(-2.14,0,2.14,0,.016),segment(0,-2.12,0,2.12,.016)])
guides*=rad>1.14
stencil=np.maximum.reduce([teeth,compass,guides*.82])*(z>.86)
# Three rows of stranded braid. A secondary winding follows both knotted ends.
ang=np.arctan2(x,z)
rows=(h-12.8)*1.75
twist=ang*55+np.sin(rows*np.pi*2)*1.46
strand=np.cos(twist)*np.cos(np.pi*rows*2)
knot=np.sin(29*x+23*h)*np.cos(21*h-26*x)
detail=.70+.105*strand+.075*np.sin(twist*2)+.095*np.cos(2*np.pi*rows)
detail=np.where(((h<12.03)|(abs(x)<.47))&(z>1.9),.70+.17*knot,detail)
# Pad island edges for mip filtering, leaving unrelated UV islands intact.
atlas=np.zeros((N,N,3),np.uint8)
atlas[used>0]=np.clip(np.stack((stencil,detail,0*x),axis=1)*255,0,255)
for i in range(7):
    more=cv2.dilate(used,np.ones((3,3),np.uint8))
    ring=more>used
    atlas[ring]=cv2.dilate(atlas,np.ones((3,3),np.uint8))[ring]
    used=more
output=dest/'T_Scroll_Detail.png'
if not cv2.imwrite(str(output),np.ascontiguousarray(atlas[:,:,::-1])):
    raise OSError(output)
print(output)
