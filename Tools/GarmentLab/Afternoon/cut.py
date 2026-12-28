"""GarmentCode panels with named stitching, warp direction and FashionCraft sew boards."""
from pathlib import Path
import os,sys,json,zipfile,math
import numpy as np
root=Path(os.environ['GARMENTLAB']);dest=Path(os.environ['DN_WORK'])/'Pattern'
lib=next((root/'apps/GarmentCode-d449629').glob('GarmentCode-*'))
sys.path.insert(0,str(lib))
os.environ['PATH']=str(lib/'pygarment/pattern/cairo_dlls')+os.pathsep+os.environ['PATH']
import pygarment as pg
from pygarment.pattern.core import BasicPattern
from scipy.spatial.transform import Rotation
def save(name,d): (dest/name).write_text(json.dumps(d,ensure_ascii=False),'utf8')
schema=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'SourceAssets/Monsters/DrownedNun/Garment_R2/Pattern/Abbey.fcraft'
with zipfile.ZipFile(schema) as f:fc=json.loads(f.read('project.json'))
fc.update(state=None,mesh_signature=None,avatar_path=(dest/'Form.obj').as_posix(),quasistatic=False)
template=fc['template'];template.update(name='Afternoon | The folded boat',panels=[],seams=[],fabrics=[])
fc['simulation'].update(iterations=22,damping=9.,friction=.43)
fc['simulation']['contact']['radius']=.00145
spec={'Twill':(.24,380,2.1e-5),'Linen':(.32,540,2.6e-5),'Wool':(.44,435,5.8e-5),'Scarf':(.27,268,2.e-5),'Breeches':(.285,430,2.1e-5)}
for mat,(gsm,st,bend) in spec.items():
    template['fabrics'].append(dict(id=mat,name=mat,properties=dict(warp=st,weft=st*.92,shear=50.,compression_ratio=.13,compression_transition=.005,bend_warp=bend,bend_weft=bend*.84,density=gsm,thickness=.0012)))
save('fabric.json',spec)
paper=BasicPattern();paper.name='Afternoon'
pat=paper.pattern['panels'];pairs=paper.pattern['stitches']
ids={};meta={};forms=json.loads((dest/'forms.json').read_bytes());V=[];T=[]
for i,(name,p) in enumerate(forms.items()):
    y=np.array(p['drop'])*.01;r=np.array(p['outer'])*.01
    # The paper length includes the shoulder slope. A mandrel needs the
    # axial projection, otherwise that slope is paid for twice on sewing.
    vertical=np.r_[0,np.cumsum(np.abs(np.diff(np.array(p['stations'])[:,0]))*.01)]
    count=len(y);panels=p['panels'];axis=i*.92
    width=r*math.tau*(1.-p['gap'])*p['ease']/panels
    # Extend the lower end of the support so unpinned hem corners don't tuck into its open mouth.
    for row,(h,rad) in enumerate(zip(np.r_[vertical,vertical[-1]+.036],np.r_[r,r[-1]])):
        for n in range(48):
            phi=n*math.tau/48; idx=len(V); nxt=idx+1 if n<47 else idx-47
            V.append([axis+(rad-.0055)*math.cos(phi),1.5-h,(rad-.0055)*math.sin(phi)])
            if row:T.extend([[idx-48,nxt-48,nxt],[idx-48,nxt,idx]])
    for j in range(panels):
        key=f'{name}_{j}'
        poly=[[float(x*sign*50),float(-v*100)]for sign in (-1,1) for x,v in (list(zip(width,y)) if sign<0 else list(zip(width,y))[::-1])]
        panel=pg.Panel(key);panel.edges=pg.EdgeSeqFactory.from_verts(*poly,loop=True)
        panel.translation=np.array([j*45.,150.-i*140.,0.]);panel.rotation=Rotation.identity()
        pat.update(panel.assembly().pattern['panels'])
        ids[key]=f'panel_{len(ids)+1}'
        a=np.array(pat[key]['vertices'])[::-1]*[.01,-.01];a-=a.min(axis=0)
        x,z=j*.47,-i*1.55
        meta[key]=dict(name=name,piece=i,axis=axis,h=y.tolist(),vertical=vertical.tolist(),w=width.tolist(),r=r.tolist(),offset=[x,z],number=j,panels=panels,gap=p['gap'])
        w0,h0=a.max(0)
        template['panels'].append(dict(id=ids[key],name=key,pattern=dict(width=w0,height=h0,nx=1,ny=1),polygon=dict(points=a.tolist(),edges=['edge_'+str(k+1) for k in range(len(a))],subdivisions=0,meshing=dict(target_edge_m=.017,anisotropy=1.,axis_degrees=0.,min_angle_degrees=22.,max_vertices=4700)),fabric=p['mat'],grain_degrees=90.,placement=dict(translation=[x,z,.43],rotation_degrees=[0.,0.,0.]),layout_2d=[x,-z],pins=[]))
        if j+1==panels and p['gap']>0:continue
        for part in range(count-1):
            pairs.append([dict(panel=key,edge=2*count-2-part),dict(panel=name+'_'+str((j+1)%panels),edge=part)])
def end(q):
    nm=q['panel'];n=len(pat[nm]['vertices'])
    return dict(panel=ids[nm],side='top',edge='edge_'+str((n-2-q['edge'])%n+1),range=[0.,1.])
for i,(a,b) in enumerate(pairs):
    template['seams'].append(dict(id='seam_'+str(i+1),a=end(a),b=end(b),reverse_b=True,notches=[],stiffness=150000.,allow_ease=True))
paper.serialize(str(dest),to_subfolder=False)
with (dest/'Form.obj').open('w') as f:
    for v in V:f.write('v %.8f %.8f %.8f\n'%tuple(v))
    for t in T:f.write('f %d %d %d\n'%tuple(k+1 for k in t))
save('Paper.json',fc);save('Coord.json',meta);save('MeshOps.json',[dict(tool='save_project',name='CuttingBoard')])
print(len(pat),'panels',len(pairs),'seams')
