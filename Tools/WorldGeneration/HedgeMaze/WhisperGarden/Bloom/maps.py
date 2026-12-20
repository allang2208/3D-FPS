"""Rose/foxglove 2x2 atlas. U: across, V: root to tip. All four are real geometry."""
import cv2,numpy as np,trimesh,os,sys,json
from pathlib import Path
p=Path(os.environ['WG_SOURCE'])
rng=np.random.default_rng(3761)
def write(name,a):
    cv2.imwrite(str(p/(name+'.png')),np.uint8(np.clip(a*255,0,255))[...,::-1])
def tex(k,kind):
    return cv2.imread(str(next((p/'Fab'/k).glob('*_'+kind+'.jpg'))))[...,::-1].astype('f')/255
n=1024
y,x=(np.mgrid[:n,:n].astype('f')+.5)/n
u=(x-.5)*2
def scan(k,kind,a,b):
    return cv2.remap(tex(k,kind),(a*4).astype('f'),(b*4).astype('f'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
def field(w,h):
    return cv2.resize(rng.standard_normal((h,w)).astype('f'),(n,n),interpolation=cv2.INTER_CUBIC)
def sat(a):return np.clip(a,0,1)
colors=[];normals=[];rough=[]
def tile(c,h,r,sx,sy):
    dy,dx=np.gradient(h)
    normal=np.dstack((-dx*sx,-dy*sy,np.ones_like(x)))
    normal/=np.maximum(1e-6,np.linalg.norm(normal,axis=2,keepdims=True))
    colors.append(c);normals.append(normal*.5+.5)
    rough.append(np.stack([sat(.82+.16*y+.05*h),sat(r),sat(y)],axis=2))
def mix(a,b,f):
    return np.asarray(a)+(np.asarray(b)-a)*f[...,None]
# Leaf from large left leaflet; reparameterise down midrib, restore serrated edge in mesh.
v=(x-.5)*np.sin(np.pi*y)**.72
a=104-91*y-24*v;b=267+32*y-45*v
leaf=scan('RosePlant','BaseColor',a,b)
veins=scan('RosePlant','Displacement',a,b)[:,:,0]
low=scan('RosePlant','Roughness',a,b)[:,:,0]
grain=field(520,420)*.027
vein=np.exp(-(u/.024)**2)+.38*np.exp(-(np.sin(22*y-4.2*abs(u))/.14)**2)
c=(leaf*np.array([.49,.69,.60])+[.035,.049,.022])*(.77+.27*y+.15*vein+grain)[...,None]
tile(c,veins+.2*vein+grain,.28+low*.53,4,3)
# White petal microfolds sampled from the free pale petal set.
a=165+(x-.5)*(7+11*y);b=325-20*y
pale=scan('RoseFlowers','BaseColor',a,b)
h=scan('RoseFlowers','Bump',a,b)[:,:,0]
pore=scan('RoseFlowers','Roughness',a,b)[:,:,0]
flutes=.05*np.sin(21*u+2*y+field(11,4))+.028*field(76,12)
sm=sat(pale.mean(axis=2))
c=mix([.73,.492,.185],[.995,.976,.89],1-np.exp(-y*6))
c*=np.clip(.72+.29*sm+.16*flutes+.13*grain,.73,1.04)[...,None]
tile(c,.4*h+flutes+.22*grain,.27+.5*pore,10,8)
# Ivory foxglove throats, wine-coloured flecks arranged inside the lower lip.
dots=sat((field(47,21)-1.36)*5)*sat((y-.26)*8)*sat((.91-y)*13)*sat(1.6-abs(u)*3.7)
c=mix([.52,.54,.23],[.985,.942,.791],sat(y*2.2+.16*sm))
c=mix(c,[.48,.196,.164],dots*.92)
tile(c*(.92+.07*sm+.19*flutes)[...,None],h*.34+flutes-.05*dots,.34+.43*pore,6,6)
# Green canes, sepals and buds.
canes=field(113,8)*.074+field(18,7)*.12+grain
c=mix([.18,.142,.071],[.38,.48,.172],y)*(.86+canes)[...,None]
tile(c,canes,.61+canes*.33,3,3)
for a,k in [(colors,'D'),(normals,'N'),(rough,'ORM')]:
    write('T_WG3_Flora_'+k,np.vstack([np.hstack(a[:2]),np.hstack(a[2:])]))
# Bake an isolated mouth mask in the supplied stele UVs.
model=next(iter(trimesh.load(next((p.parent/'WhisperGardenR1').glob('*.glb')),process=False).geometry.values()))
xyz=model.triangles_center*(360/np.ptp(model.vertices[:,1]))
xyz[:,1]-=model.bounds[0,1]*360/np.ptp(model.vertices[:,1])
xyz[:,2]+=11.52
uv=(model.visual.uv*[2048,-2048]+[0,2048]).astype('i')
mask=np.zeros((2048,2048),np.uint8)
for tri,(X,Z,D) in zip(model.faces,xyz):
    if abs(X)>18 or abs(Z-201.7)>10 or D<55: continue
    bright=np.exp(-(X/9.3)**4-((Z-201.5)/2.55)**4)*sat((66.5-D)/2.6)
    cv2.fillConvexPoly(mask,uv[tri],int(255*bright))
mask=cv2.GaussianBlur(cv2.dilate(mask,np.ones((3,3),np.uint8)),(7,7),1.15)
cv2.imwrite(str(p/'T_WG3_Whisper.png'),cv2.cvtColor(mask,cv2.COLOR_GRAY2BGR))
# A looping, seamless two-channel flow field for the soft breath ribbons.
def f(k):
    a=rng.standard_normal((k,k)).astype('f')
    return cv2.remap(a,x*k,y*k,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
def fbm():return sat(.50+f(6)*.156+f(13)*.09+f(29)*.044+f(57)*.028+f(109)*.016)
write('T_WG3_Flow',cv2.resize(np.dstack([fbm(),fbm(),fbm()]),(512,512),interpolation=cv2.INTER_AREA))
# T5 uses the breath visuals only. Stone-turn audio is supplied by the stele.
(p/'provenance.json').write_text(json.dumps(dict(seed=3761,source=['Fab/RosePlant/source.json','Fab/RoseFlowers/source.json'],authoring='Blender procedural geometry, project stele UV mask'),indent=2))
