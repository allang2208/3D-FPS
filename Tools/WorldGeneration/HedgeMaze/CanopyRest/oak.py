"""Offline authoring of curved oak leaf templates, cutout alpha, mapped albedo and vein atlas."""
import sys,json,math,numpy as np,cv2
from PIL import Image
from pathlib import Path
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.spatial.distance import cdist
src,work=map(Path,sys.argv[1:3])
maps=src/'Maps'
def srgb(a):
    return np.clip((1.055*np.maximum(a,.0004)**(1/2.4)-.055)*255+.5,0,255).astype('uint8')
def lin(a):
    q=a.astype('f')/255
    return np.where(q<.04045,q/12.92,((q+.055)/1.055)**2.4)
def lum(a):
    return a@np.array([.2126,.7152,.0722],dtype='f')
def write(name,im):
    Image.fromarray(im).save(maps/('T_CR_'+name+'.png'))
# A53 derives its Spray from A49. T5 R5 uses the same donor atlas + hue/exposure.
sample=np.load(work/'T5.npy')
atlas=np.asarray(Image.open(src.parent/'V10_DenseVineAndCampWood/Textures/T_HM_V10_HangingIvy_BO.png'))
h,w=atlas.shape[:2]
scan=lin(atlas[((1-sample[:,1])*(h-1)).astype(int),(sample[:,0]*(w-1)).astype(int),:3])
tint,op=sample[:,2:3],sample[:,3:4]
chlo=np.array([.95,1.26,1.08])+tint*np.array([.89,.42,-.015])
a=np.clip((op-.55)/.39,0,1)
colors=(scan*chlo+[.0043,.0084,.0055])*(.74+.66*op)*(1+a*a*(3-2*a)*.56*np.array([.19,.1,-.16]))
target=np.median(colors,0)
qlevels=np.percentile(lum(colors),[10,50,90])
print('A53 / T5 dry, median sRGB, linear luma P10/50/90',srgb(target),qlevels)
info=dict(target=target.tolist(),luma=qlevels.tolist(),hue=np.percentile(tint,[10,50,90]).tolist(),openness=np.percentile(op,[10,50,90]).tolist())
# Rasterise the actual English Oak polygon boundaries in their own UV layout.
N=2048
uvmask=np.zeros((N,N),np.uint8)
donors=[]
for file in sorted(work.glob('*Branches*.npz')):
    with np.load(file) as dump:m=dict(dump)
    use=m['mat']==0
    uv=m['uv'][use];tris=m['t'][use]
    for poly in (uv*(N-1)).round().astype('int32'):cv2.fillConvexPoly(uvmask,poly,1)
    donors.append((file.stem,m['p'],m['ids'][tris[:,0]],tris,uv))
n,L,stats,_=cv2.connectedComponentsWithStats(uvmask)
oak=np.asarray(Image.open(src/'Oak/T_English_Oak_01_Foliage_CA.tga'))
norm=np.asarray(Image.open(src/'Oak/T_English_Oak_01_Foliage_NT.tga'))
rgb=lin(cv2.resize(oak[:,:,:3],(N,N),interpolation=cv2.INTER_AREA))
nt=cv2.resize(norm,(N,N),interpolation=cv2.INTER_AREA)
valid=np.flipud(uvmask).copy().astype(bool)
# Match dry A53 luminance distribution using leaf-specific detail and reserve contrast for differing open/shaded branches.
val=np.maximum(lum(rgb),.0003)
lo,mid,hi=np.percentile(np.log(val[valid]),[10,50,90])
gray=np.log(val)-mid
level=np.where(gray<0,gray/max(.06,mid-lo),gray/max(.06,hi-mid))
gain=np.exp(np.clip(level,-1.7,1.8)*np.where(level<0,.28,.5))
ratios=rgb/val[...,None]
balance=np.median(ratios[valid],axis=0)
mapped=target*gain[...,None]*np.clip(1+.21*(ratios/np.maximum(balance,.06)-1),.68,1.32)
bo=srgb(mapped)
# Fill border texels for clean mips without expanding the blade silhouette.
_,indices=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
for image in (bo,nt):
    image[~valid]=image[valid][indices[~valid]-1]
nt[:,:,1]=255-nt[:,:,1]
# Repack the nine different blades. A bounding rectangle in the vendor atlas can overlap two neighbours.
cells={};P=2048;D=1024;B=np.zeros((D,P,4),dtype='uint8');K=np.zeros((D,P,3),dtype='uint8')
for lab in range(1,n):
    x0,y0,w,h,area=stats[lab]
    if area<10000:continue
    gx,gy=len(cells)%3,len(cells)//3
    destx,desty=gx*682+10,gy*341+10
    rect=np.s_[desty:desty+321,destx:destx+662]
    region=np.s_[N-y0-h:N-y0,x0:x0+w]
    mask=np.flipud(L)[region]==lab
    a=cv2.resize(mask.astype('uint8')*255,(662,321),interpolation=cv2.INTER_LINEAR)
    # Distance propagation avoids black colour fringes in coverage mips.
    _,di=cv2.distanceTransformWithLabels((~mask).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    B[rect][:,:,:3]=cv2.resize(bo[region][mask][di-1],(662,321))
    K[rect]=cv2.resize(nt[region][mask][di-1],(662,321))
    B[rect][:,:,3]=cv2.GaussianBlur(a,(3,3),.55)
    cells[lab]=(destx,desty,x0,y0,w,h)
write('Oak_BC',B)
write('Oak_NT',K)
# Remesh each leaf around its actual midrib. Preserve all donor leaf positions, orientations, original sizes and bends.
templates=[]
for name,p,ids,tri,uv in donors:
    if name.endswith(('_A','_B')):continue
    q=(uv.mean(1)*(N-1)).round().astype(int)
    labels=L[q[:,1],q[:,0]]
    entries=[]
    for i in np.unique(ids):
        selected=ids==i
        label=np.bincount(labels[selected]).argmax()
        xx,yy,ww,hh,area=stats[label]
        if not label or area<12000 or np.ptp(p[tri[selected]].reshape(-1,3),axis=0).max()<.021:continue
        c=uv[selected].reshape(-1,2);x=p[tri[selected]].reshape(-1,3)
        # x on texture goes from free tip to stalk. Limit to original island (avoid neighbouring submeshes).
        xmin,ymin=c.min(0);xmax,ymax=c.max(0)
        u=(c[:,0]-xmin)/(xmax-xmin);v=(c[:,1]-ymin)/(ymax-ymin)
        def design(u,v):
            return np.column_stack((u,v,np.ones_like(u),u*(1-u),v*(1-v),u*v))
        coeff=np.linalg.lstsq(design(u,v),x,rcond=None)[0]
        U=np.array([-.009,-.009,-.009,1.009,1.009,1.009]);V=np.array([-.014,.5,1.014,-.014,.5,1.014])
        uv6=np.column_stack((xmin+(xmax-xmin)*U,ymin+(ymax-ymin)*V))
        dx,dy,x0,y0,w,h=cells[label]
        uv6[:,0]=(dx+(uv6[:,0]*(N-1)-x0)*662/(w-1))/P
        uv6[:,1]=1-(dy+(1-(uv6[:,1]*(N-1)-y0)/(h-1))*321)/D
        pos=design(U,V)@coeff
        # Avoid overfitting highly curved scans at the corners.
        ref=design(np.array([.5]),np.array([.5]))@coeff
        mid=ref[0]-(pos[1]+pos[4])*.5
        pos+=mid*.5
        if np.ptp(pos,axis=0).max()>.22:continue
        # In these three UV islands the stem is at the left edge. Keep orientation in 3D and swap the anchor end.
        if int(label) in (3,6,7):
            pos=pos[::-1];uv6=uv6[::-1]
        entries.append([pos.tolist(),uv6.tolist(),int(label)])
    if not entries:continue
    # Construct one sparse, rooted twig per scanned sprig. Collapse adjacent insertion points into a single node.
    pts=[np.zeros(3)]
    for e in entries:
        a=np.array(e[0][4])
        ind=int(np.linalg.norm(np.array(pts)-a,axis=1).argmin())
        if np.linalg.norm(pts[ind]-a)>.021:
            ind=len(pts);pts.append(a)
        e.append(ind)
    pts=np.array(pts);tree=minimum_spanning_tree(cdist(pts,pts)).tocoo()
    templates.append(dict(name=name,leaves=entries,anchors=pts.tolist(),edges=np.stack([tree.row,tree.col],1).tolist()))
    print('tapered twig',name,len(entries),len(pts))
info['templates']=templates
(src/'Oak/leaf_templates.json').write_text(json.dumps(info,separators=(',',':')))
