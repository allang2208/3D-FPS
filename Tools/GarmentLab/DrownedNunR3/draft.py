"""Parametric nun habit. GarmentCode units are centimetres, XY panels, Y up."""
from pathlib import Path
import os,sys,json,math
root=Path(os.environ['GARMENTLAB'])
gc=next((root/'apps/GarmentCode-d449629').glob('GarmentCode-*'))
sys.path.insert(0,str(gc))
os.environ['PATH']=str(gc/'pygarment/pattern/cairo_dlls')+os.pathsep+os.environ['PATH']
import pygarment as pg
import numpy as np
from scipy.spatial.transform import Rotation
from pygarment.pattern.core import BasicPattern
out=Path(sys.argv[1]); dest=out/'Pattern'
fit=json.loads((Path(os.environ['DN_SOURCE'])/'Author/fit.json').read_text('utf8'))
scale=fit['scale']; C=73.6; H=fit['hip_cm']/scale+18.5
hem=264
garment=BasicPattern();garment.name='Abbey'
panels=garment.pattern['panels'];seams=garment.pattern['stitches']
def panel(name,points,pos,angle=0):
    item=pg.Panel(name)
    item.edges=pg.EdgeSeqFactory.from_verts(*[[round(x*scale,4),round(y*scale,4)] for x,y in points],loop=True)
    # Keep the named seam IDs in original winding even for the rear panels.
    item.translation=np.array(pos,dtype=float)*scale
    item.rotation=Rotation.from_euler('Y',angle,degrees=True)
    panels.update(item.assembly().pattern['panels'])
def seam(a,i,b,j):
    seams.append([dict(panel=a,edge=i),dict(panel=b,edge=j)])

import zipfile
prev=Path(os.environ["DN_R2"])
fcraft=json.loads(zipfile.ZipFile(prev/'Pattern/Abbey.fcraft').read('project.json'))
# Output is re-meshed by FashionCraft from the new GarmentCode specification.
g=np.load(out/'Author/Arrangement.npz')
segments=dict(Gown=8,Surcoat=8,SleeveL=4,SleeveR=4,CuffL=2,CuffR=2,Bodice=8,Veil=4,Cape=4,Sash=1,Neck=1,Yoke=2,Brow=1,Cap=6)
meta={}
for key,n in segments.items():
    closed=key not in ['Cape','Veil']
    G=g[key]
    if closed:G=np.concatenate((G,G[:,:1]),axis=1)
    knots=np.array([0,.13,.26,.47,.76,1.])
    if key in ('Neck','Sash','Brow','Cap','Yoke'):knots=np.array([0.,.4,1.])
    if key.startswith('Sleeve'):knots=np.array([0.,.23,.46,.59,.77,.89,1.])
    if key in ('Cape','Veil'): knots=np.array([0.,.14,.27,.44,.69,.84,1.])
    # Section lengths in the arrangement mesh determine paper ease.
    cum=np.r_[0,np.cumsum(np.mean(np.linalg.norm(np.diff(G,axis=0),axis=-1),axis=1))]
    height=np.interp(knots,np.linspace(0,1,len(G)),cum)
    if key=='Gown':height*=1.236/height[-1]
    if key=='Bodice':height=np.array([0.,.118,.180,.260,.381,.480])
    if key=='Surcoat':height*=.867/height[-1]
    if key=='Veil':height*=1.052/height[-1]
    if key=='Cape':height*=.549/height[-1]
    if key.startswith('Sleeve'):height*=.762/height[-1]
    for j in range(n):
        pname=key+'_'+str(j+1)
        start=round(j*(G.shape[1]-1)/n);end=round((j+1)*(G.shape[1]-1)/n)
        pguid=G[:,start:end+1]
        width=np.interp(knots,np.linspace(0,1,len(G)),np.linalg.norm(np.diff(pguid,axis=1),axis=-1).sum(1))
        extra=1.03
        if key in ['Gown','Surcoat']:
            width=np.interp(knots,[0,.13,.26,.47,.76,1.],[.754,1.068,1.247,1.55,1.996,2.66] if key=='Gown' else [.789,1.112,1.29,1.56,1.894,2.25])/n
        if key.startswith('Sleeve'):
            width=np.array([.234,.46,.447,.514,.608,.71,.75])/n
        if key=='Veil':width=np.array([.287,.588,.64,.973,1.138,1.125,1.032])/n
        if key=='Cape':width=np.array([.753,.856,.925,1.073,1.11,1.088,1.05])/n
        if key=='Bodice':
            # The oblique upper chest paths are longer on either side of the clavicles.
            a0=np.linspace(-math.pi+2*math.pi*j/n,-math.pi+2*math.pi*(j+1)/n,34)
            rx=np.array([.108,.192,.221,.191,.154,.139])
            ry=np.array([.091,.119,.137,.155,.119,.108])
            width=np.hypot(rx[:,None]*np.diff(np.sin(a0)),ry[:,None]*np.diff(np.cos(a0))).sum(1)*.988
        if key=='Cap':width=np.array([.086,.096,.101])
        elif key=='Yoke':width=np.array([.478,.526,.574])
        elif key in ('Brow','Neck','Sash'):width[:]=np.mean(width)
        elif key=='Bodice':
            # Cut on equal arc lengths. All eight shoulder seams use the same
            # allowance over the high-slope transition from neckline to acromion.
            width=np.array([.705,1.093,1.237,1.176,.967,.790])/n
        elif key.startswith('Cuff'):width=np.array([.379,.354,.326,.302,.254,.237])/n
        elif key in ('Gown','Surcoat'):
            width[:3]=np.array([.790,1.136,1.31] if key=='Gown' else [.953,1.263,1.385])/n
        width=np.maximum(.032,width)*extra
        # Prevent a zero-area dart at the pole. Neck, seam and sleeve hems remain real edges.
        points=[[float(x*50*sg),float(-y*100)] for sg in [-1,1] for x,y in (list(zip(width,height)) if sg==-1 else list(zip(width,height))[::-1])]
        idx=len(meta)
        panel(pname,points,(idx*120,180,20))
        meta[pname]=dict(key=key,idx=j,n=n,knots=knots.tolist(),length=height.tolist(),w=width.tolist(),start=start/(G.shape[1]-1),end=end/(G.shape[1]-1))
        if closed or j<n-1:
            for k in range(len(knots)-1):
                seam(pname,2*len(knots)-2-k,key+'_'+str((j+1)%n+1),k)
# Sew the eight waistband segments into the lower rim of the bodice.
for j in range(8):seam('Bodice_'+str(j+1),5,'Gown_'+str(j+1),11)
garment.name='CloisterR3'
garment.serialize(str(dest),to_subfolder=False)
template=fcraft['template'];template['name']='Cloister / drowned nun / 03'
template['panels']=[];template['seams']=[]
fcraft['avatar_path']=(dest/'Form.obj').as_posix()
fcraft['quasistatic']=False
fcraft['simulation']['iterations']=21
fcraft['simulation']['damping']=10.0
fcraft['simulation']['friction']=.39
fcraft['simulation']['contact']['radius']=.00155
for key,weight,bend in [('veil-fine',.128,3.5e-5),('wet-flax',.36,9e-5),('fitted-twill',.267,.000119)]:
    template['fabrics'].append(dict(id=key,name=key,properties=dict(warp=530.,weft=485.,shear=58.,compression_ratio=.13,compression_transition=.005,bend_warp=bend,bend_weft=bend*.7,density=weight,thickness=.0011)))
ids={}
for i,(name,d) in enumerate(panels.items()):
    p=np.array(d['vertices'])[::-1,:]*[.01,-.01];p-=p.min(0);w0,h0=p.max(0)
    ids[name]='panel_'+str(i+1)
    x=(i%10)*1.65;z=-(i//10)*1.85
    piece=meta[name];piece['offset']=[x,z];piece['id']=ids[name]
    label=piece['key']
    fabric='veil-fine' if label in ['Veil','Cape','Brow','Cap'] else 'wet-flax' if label in ['Gown','Surcoat'] or label.startswith('Sleeve') else 'fitted-twill'
    template['panels'].append(dict(id=ids[name],name=name,pattern=dict(width=w0,height=h0,nx=1,ny=1),
        polygon=dict(points=p.tolist(),edges=['edge_'+str(k+1) for k in range(len(p))],subdivisions=0,meshing=dict(target_edge_m=.032 if label not in ['Brow','Neck','Sash','Cap'] else .021,anisotropy=1.,axis_degrees=0.,min_angle_degrees=23.,max_vertices=20000)),
        fabric=fabric,grain_degrees=90.,placement=dict(translation=[x,z,.55],rotation_degrees=[0.,0.,0.]),layout_2d=[x,-z],pins=[]))
def stitch_end(s):
    pname=s['panel']
    count=len(panels[pname]['vertices'])
    return dict(panel=ids[pname],side='top',edge='edge_'+str((count-2-s['edge'])%count+1),range=[0.,1.])
for j,(a,b) in enumerate(seams):
    template['seams'].append(dict(id='seam_'+str(j+1),a=stitch_end(a),b=stitch_end(b),reverse_b=True,notches=[],stiffness=135000.,allow_ease=True))
(dest/'Paper.json').write_text(json.dumps(fcraft))
(dest/'Coord.json').write_text(json.dumps(meta,indent=2))
(dest/'MeshOps.json').write_text(json.dumps([dict(tool='save_project',name='CuttingBoard')]))
print('GC -> FC',len(panels),len(seams))
