"""Tailor shaped, four-panel arming sleeves from actual M4 resting circumferences (cm -> SI)."""
from base import *
import zipfile,math
import numpy as np
sys.path.insert(0,str(next((lab/'apps/GarmentCode-d449629').glob('GarmentCode-*'))))
os.environ['PATH']=str(Path(sys.path[0])/'pygarment/pattern/cairo_dlls')+os.pathsep+os.environ['PATH']
import pygarment as pg
from pygarment.pattern.core import BasicPattern
from scipy.spatial.transform import Rotation
dest=work/'SleeveR1/Pattern'
dest.mkdir(parents=True,exist_ok=True)
(dest.parent/'Logs').mkdir(exist_ok=True)
form=read(work/'SleeveR1/measure.json')
# Use the production application's file schema. All garments, fabrics and the cutting form are authored below.
target=prod/'SourceAssets/Monsters/DrownedNun/Garment_R2/Pattern/Abbey.fcraft'
fc=json.loads(zipfile.ZipFile(target).read('project.json'))
fc.update(state=None,mesh_signature=None,avatar_path=(dest/'Form.obj').as_posix(),quasistatic=False)
template=fc['template'];template.update(name='Armour | fitted linings R1',panels=[],seams=[],fabrics=[])
fc['simulation'].update(iterations=24,damping=9.,friction=.42)
fc['simulation']['contact']['radius']=.0015
garment=BasicPattern();garment.name='ArmourLining'
panels=garment.pattern['panels'];seams=garment.pattern['stitches']
ids={};meta={};avatar_v=[];avatar_t=[]
for i,(label,d) in enumerate(form.items()):
    weight,stretch,bend=d['gsm']*.001,d['stretch'],d['bend']
    template['fabrics'].append(dict(id=label,name=label,properties=dict(warp=stretch,weft=stretch*.91,shear=58.,compression_ratio=.12,compression_transition=.005,bend_warp=bend,bend_weft=bend*.73,density=weight,thickness=.0011)))
    h=np.array(d['drop'])*.01
    radius=np.array(d['outer'])*.01
    # Each sewing form follows the donor sleeve taper with room for the lining.
    offset=i*.36
    n=48
    for j,(y,r) in enumerate(zip(h,radius)):
        for t in range(n):
            phi=t*2*np.pi/n
            a=len(avatar_v)
            avatar_v.append((offset+(r-.0055)*np.cos(phi),1-y,(r-.0055)*np.sin(phi)))
            if j:
                b=a+1 if t<n-1 else a+1-n
                avatar_t.extend([[a-n,b-n,b],[a-n,b,a]])
    count=len(h)
    for j in range(4):
        nm=label+'_'+str(j+1)
        width=radius*np.pi*.5*d['ease']
        points=[[float(x*sg*50),float(-y*100)] for sg in [-1,1] for x,y in (list(zip(width,h)) if sg==-1 else list(zip(width,h))[::-1])]
        unit=pg.Panel(nm)
        unit.edges=pg.EdgeSeqFactory.from_verts(*points,loop=True)
        unit.translation=np.array([j*18.,100.-i*70.,0.]);unit.rotation=Rotation.identity()
        panels.update(unit.assembly().pattern['panels'])
        ids[nm]='panel_'+str(len(ids)+1)
        p=np.array(panels[nm]['vertices'])[::-1]*[.01,-.01];p-=p.min(axis=0)
        x,z=j*.3,-i*.9
        w0,h0=p.max(axis=0)
        meta[nm]=dict(label=label,number=j,offset=[x,z],w=width.tolist(),h=h.tolist(),axis=offset)
        template['panels'].append(dict(id=ids[nm],name=nm,pattern=dict(width=w0,height=h0,nx=1,ny=1),
            polygon=dict(points=p.tolist(),edges=['edge_'+str(k+1)for k in range(len(p))],subdivisions=0,meshing=dict(target_edge_m=.011,anisotropy=1.,axis_degrees=0.,min_angle_degrees=23.,max_vertices=5000)),
            fabric=label,grain_degrees=90.,placement=dict(translation=[x,z,.36],rotation_degrees=[0.,0.,0.]),layout_2d=[x,-z],pins=[]))
        for k in range(count-1):
            seams.append([dict(panel=nm,edge=2*count-2-k),dict(panel=label+'_'+str((j+1)%4+1),edge=k)])
def endpoint(q):
    nm=q['panel'];n=len(panels[nm]['vertices'])
    return dict(panel=ids[nm],side='top',edge='edge_'+str((n-2-q['edge'])%n+1),range=[0.,1.])
for i,(a,b) in enumerate(seams):
    template['seams'].append(dict(id='seam_'+str(i+1),a=endpoint(a),b=endpoint(b),reverse_b=True,notches=[],stiffness=150000.,allow_ease=True))
garment.serialize(str(dest),to_subfolder=False)
with (dest/'Form.obj').open('w') as f:
    for v in avatar_v:f.write('v %.8f %.8f %.8f\n'%v)
    for t in avatar_t:f.write('f %d %d %d\n'%tuple(s+1 for s in t))
save(dest/'Paper.json',fc)
save(dest/'Coord.json',meta)
save(dest/'MeshOps.json',[dict(tool='save_project',name='CuttingBoard')])
print(len(panels),'GarmentCode panels',len(seams),'seams')
