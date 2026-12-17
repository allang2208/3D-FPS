"""Resolve the five existing Quixel sources and extract foreground contours and lighting-neutral palette inputs."""
from pathlib import Path
import cv2,numpy as np,os,json
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=root/"PlanA23"
out.mkdir(exist_ok=True,parents=True)
path=root.parent/"HillsForestPath"/"ForestLitter-R29"
original=json.loads((root/"PlanA19/scan.json").read_text())["Litter"]
atlas=json.loads((root/"PlanA19/sources.json").read_text())["leaf_litter"]
piles=[row for row in json.loads((path/"selection.json").read_text()) if row["role"]=="leaves"]
def load(p):return cv2.imdecode(np.fromfile(str(p),dtype="uint8"),cv2.IMREAD_UNCHANGED)
def metrics(a):
    v=a.astype("f")/255.
    lin=np.where(v<.04045,v/12.92,((v+.055)/1.055)**2.4)
    y=lin@np.array([.2126,.7152,.0722],np.float32)
    return dict(color=np.median(a,axis=0).tolist(),linear=np.percentile(y,[10,50,90]).tolist())
ref=load(out/"LeafBorder_Reference.png")[:,:,:3][:,:,::-1].astype(int)
areas={}
for tag,box in dict(bench=(43,779,179,807),left=(260,486,468,511),right=(1122,489,1290,514),corner=(1540,780,1638,856),flecks=(1523,571,1618,606)).items():
    x0,y0,x1,y1=box
    px=ref[y0:y1,x0:x1]
    r,g,b=px.transpose(2,0,1)
    visible=(r>g+3)&(g>b+3)&(r<g*1.72)&(r<175)&(b>9)&(r>b*1.19)
    areas[tag]=dict(rect=box,**metrics(px[visible]))
# Reference values are display-referred. Use their chromatic ratios, never their dark scene exposure, as albedo.
rgb=load(root/original["textures"]["BaseColor"])[:,:,:3][:,:,::-1]
op=load(root/original["textures"]["Opacity"])
op=op if op.ndim==2 else op[:,:,2]
mask=op>124
source=metrics(rgb[mask])
w,h=op.shape[1],op.shape[0]
n,ids,stats,c=cv2.connectedComponentsWithStats(mask.astype("uint8"))
blades=[]
for i,(x,y,dx,dy,area) in enumerate(stats):
    if i==0 or area<8500 or min(dx,dy)<76:continue
    leaf=(ids==i).astype("uint8")
    ds=cv2.distanceTransform(leaf,cv2.DIST_L2,5)
    cy,cx=np.unravel_index(ds.argmax(),ds.shape)
    pts=[]
    for a in np.arange(32)*np.pi/16:
        d=np.arange(0,max(dx,dy)+4,.5)
        u=np.rint(cx+np.sin(a)*d).astype(int).clip(0,w-1)
        v=np.rint(cy+np.cos(a)*d).astype(int).clip(0,h-1)
        cut=np.flatnonzero(ds[v,u]<2.15)
        k=max(1,(cut[0] if len(cut) else len(u))-1)
        pts.append([float(u[k]),float(v[k])])
    blades.append(dict(center=[float(cx),float(cy)],border=pts,span=float(max(dx,dy)),tone=metrics(rgb[ids==i])))
flat=load(path/"T_ShoulderLeafColor.png")
for i,item in enumerate(piles):
    yy,xx=divmod(i,2)
    q=flat[yy*1024:(yy+1)*1024,xx*1024:(xx+1)*1024]
    item.update(tile=i,profile=metrics(q[:,:,:3][:,:,::-1][q[:,:,3]>145]))
refs=dict(piles=piles,atlas=atlas,source=source,swatches=areas,size=[w,h],leaves=blades)
(out/"palette.json").write_text(json.dumps(refs,indent=2))
print("Color inputs",source,"Leaf silhouettes",len(blades))
print("R29 scan medians",[round(a["profile"]["linear"][1],4) for a in piles])
