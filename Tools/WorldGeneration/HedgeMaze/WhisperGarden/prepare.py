"""Prepare the Oracle textures, socket trim palette and original rotational foley."""
import ast, json,sys
from pathlib import Path
import cv2,numpy as np,trimesh,soundfile as sf
from scipy import signal
from PIL import Image
root=Path(sys.argv[1])
src=next(root.glob("*.glb"))
# Import the numerical garden colour transforms without its asset download entry point.
tree=ast.parse((Path(__file__).parents[1]/'acquire_and_calibrate_v3_assets.py').read_text(encoding='utf8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('rgb_to_hsv','hsv_to_rgb','calibrate_color')],type_ignores=[]),'garden','exec'))
def save(name,x):
    Image.fromarray(np.asarray(np.clip(x,0,255),dtype=np.uint8)).save(root/(name+'.png'))
def oracle():
    m=next(iter(trimesh.load(src,process=False).geometry.values()))
    mat=m.visual.material
    # Map the cast sleeve and the damp foot from physical elevations to the supplied UV layout.
    h=(m.triangles_center[:,1]-m.bounds[0,1])*360/np.ptp(m.vertices[:,1])
    uv=(m.visual.uv*[4096,-4096]+[0,4096]).astype('i')
    masks=np.zeros((4096,4096,2),np.uint8)
    for tri,cm in zip(m.faces,h):
        if cm<104:
            cv2.fillConvexPoly(masks,uv[tri],(255 if 54<cm<101.7 else 0,int(max(0.,1-cm/34)*255)))
    masks=cv2.GaussianBlur(cv2.dilate(masks,np.ones((5,5),np.uint8)),(5,5),1.)
    rgb=np.array(mat.baseColorTexture)[:,:,:3].copy()
    orm=np.array(mat.metallicRoughnessTexture)[:,:,:3].copy()
    n=np.array(mat.normalTexture)[:,:,:3].copy()
    n[:,:,1]=255-n[:,:,1]
    save('T_WG_Oracle_N',n)
    # One global reference level per material, work in strips for 4K.
    ref=rgb[::4,::4].astype('f')/255
    norm=ref@np.array([.299,.587,.114])
    sleeve=masks[::4,::4,0]>127
    for k,(lum,sat,tint,contrast) in enumerate([(.374,.68,(.94,.98,1.02),1.20),(.35,.87,(1,.985,.95),1.12)]):
        target=lum/max(.03,norm[sleeve==bool(k)].mean())
        for y in range(0,4096,128):
            sl=slice(y,y+128)
            sel=(masks[sl,:,0]>127)==bool(k)
            a=rgb[sl][sel].astype('f')/255
            if not len(a): continue
            shade=masks[sl,:,1][sel].astype('f')[:,None]/255
            a=np.clip((a*target-lum)*contrast+lum,.01,.86)
            hue,sat0,val=rgb_to_hsv(a[:,None,:])
            a=hsv_to_rgb(hue,np.clip(sat0*sat,0,.52),val)[:,0,:]*tint
            a*=1-shade*np.array([.41,.34,.43])
            rgb[sl][sel]=np.clip(a*255,2,223)
            block=orm[sl][sel].astype('f')
            block[:,0]=255-55*shade[:,0]
            if k:
                block[:,1]=np.clip(block[:,1]*.84+11,79,164)
                block[:,2]=np.clip(92+a[:,0]*232-(a[:,1]-a[:,0])*238,65,223)
            else:
                block[:,1]=np.clip(block[:,1]*.8+49-43*shade[:,0],100,214)
                block[:,2]=np.minimum(block[:,2],16)
            orm[sl][sel]=block
    save('T_WG_Oracle_D',rgb)
    save('T_WG_Oracle_ORM',orm)
oracle()
rng=np.random.default_rng(81509)
# Four stone/metal strips for the bedding joints, fieldstone, leaf inlay, and bronze.
rows=[]
for k,col in enumerate([(41,42,37),(80,80,75),(157,150,129),(136,91,53)]):
    def field(nx,ny):
        return cv2.resize(rng.standard_normal((ny,nx)),(1024,256),interpolation=cv2.INTER_CUBIC)
    coarse=field(12,5)*.49+field(35,10)*.26+field(75,20)*.16
    fine=field(260,70)*.27+field(1024,256)*.18
    holes=np.clip((-fine-.55)*2,0,1)
    v=coarse+fine
    color=(1+.18*v-.45*holes[...,None].reshape(v.shape))[...,None]*np.array(col)
    if k==3:
        patina=np.clip((v-.36)*1.3,0,.82)[...,None]
        color=color*(1-patina)+np.array([45,88,74])*patina
    z=coarse*.7+fine*.32-.44*holes
    dy,dx=np.gradient(z)
    normal=np.dstack((-dx,-dy,np.ones_like(z)))
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    rows.append((color,(normal*.5+.5)*255,np.dstack((np.clip(235+coarse*13-holes*70,84,255),[202,169,145,104][k]+fine*38+holes*60,np.full_like(z,176 if k==3 else 0)))))
for i,k in enumerate(('D','N','ORM')):save('T_WG_Bed_'+k,np.vstack([q[i] for q in rows]))
# One 90-degree turn in 2.8 seconds, very short stone settling tail.
rng=np.random.default_rng(18073)
fs=48000
t=np.arange(int(3.38*fs))/fs
u=np.clip(t/2.8,0,1)
speed=4*u*(1-u)
position=u*u*(3-2*u)
def unit(x):return x/(np.std(x)+1e-8)
def band(lo,hi):
    return unit(signal.sosfilt(signal.butter(3,[lo,hi],fs=fs,btype='bandpass',output='sos'),rng.standard_normal(len(t))))
def resonance(x,f,decay):
    return unit(signal.lfilter([1], [1,-2*np.exp(-1/(fs*decay))*np.cos(2*np.pi*f/fs),np.exp(-2/(fs*decay))],x))
# Uneven slip across joint seams excites several dull stone resonances.
flutter=1+.12*band(2,8)+.054*band(10,25)
load=speed**.48*flutter
grit=np.zeros_like(t)
hits=rng.random(len(t))<(.004*speed)
grit[hits]=rng.standard_normal(hits.sum())**3
for p in [.045,.176,.267,.44,.625,.783,.94]:
    load+=.46*np.exp(-((position-p)/.011)**2)
for at,g in [(0.062,1.1),(.131,.29),(2.716,1.17),(2.825,.38)]:
    load+=g*np.exp(-np.maximum(0,t-at)*24)*(t>=at)
exc=band(33,430)*load
x=.33*exc+.36*resonance(exc,57,.031)+.22*resonance(exc,94,.019)+.12*resonance(exc,143,.015)
x+=.22*band(240,770)*load+.081*band(760,2400)*load+.042*band(2650,6700)*speed
x+=.075*resonance(grit,583,.006)+.036*resonance(grit,1393,.003)
for delay,g in [(.039,.115),(.063,.095),(.153,.062)]:
    i=int(delay*fs);x[i:]+=g*x[:-i]
x=np.tanh(x*.53)*np.clip(t/.014,0,1)*np.clip((t[-1]-t)/.14,0,1)
sf.write(root/'SW_WG_StoneTurn.wav',x*.835/max(abs(x)),fs,subtype='PCM_24')
(root/'provenance.json').write_text(json.dumps(dict(model=src.name,audio='Original procedural granular friction and modal stone synthesis, no samples or ML model',seed=18073,rate=fs,turn_seconds=2.8),indent=2))
