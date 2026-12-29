"""Build SD-01 meshes in the existing BL slot frames. Station values are in millimetres."""
from pathlib import Path
from math import pi,cos,sin
import json, ast, math
import bpy, bmesh, numpy as np
from mathutils import Matrix,Vector
ROOT=Path(__file__).resolve().parents[2]
B=np.array([[0.,0.,1.],[1.,0.,0.],[0.,1.,0.]])
FLIP=np.array([1.,-1.,1.])
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))

def xform(g,R,t):
    return dict(p=g['p']@R.T+t,n=g['n']@R.T,f=g['f'],uv=g['uv'])

def read_cast(path):
    # Project stored normals and UVs use UE's Y and V conventions.
    with path.open('rb') as h:
        header=json.loads(h.readline())
        nf=header['triangles']
        v=np.fromfile(h,'<f4',header['vertices']*3).reshape(-1,3)*10*FLIP
        f=np.fromfile(h,'<i4',nf*3).reshape(-1,3)
        n=np.fromfile(h,'<f4',nf*9).reshape(-1,3,3)*FLIP
        uv=np.fromfile(h,'<f4',nf*6).reshape(-1,3,2)
        uv[:,:,1]=1.-uv[:,:,1]
    # Some legacy payloads have already changed handedness in the exporter.
    dots=(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])*n.mean(1)).sum(1)
    if np.median(dots)<0:
        f=f[:,::-1].copy();n=n[:,::-1].copy();uv=uv[:,::-1].copy()
    return dict(p=v,f=f,n=n,uv=uv)

def project(m,scale=1.,channel=None):
    """Map each exposed plane to a metal band on the same R3 seat trim sheet."""
    m.calc_loop_triangles()
    v=np.array([p.co[:] for p in m.vertices])*scale
    f=np.array([t.vertices[:] for t in m.loop_triangles],dtype='i')
    loops=np.array([t.loops[:] for t in m.loop_triangles],dtype='i')
    n=np.array([l.vector[:] for l in m.corner_normals])[loops]
    face=n.mean(axis=1)
    k=np.abs(face).argmax(axis=1)
    limits=np.maximum(1.e-6,np.ptp(v,axis=0))
    spot=((v-v.min(0))/limits)[f]
    indices=np.stack([(k+1)%3,(k+2)%3],axis=-1)
    uv=np.take_along_axis(spot,indices[:,None,:],axis=-1)
    uv[:,:,0]=.032+.936*uv[:,:,0]
    band=np.where(k==2,0,1) if channel is None else channel
    uv[:,:,1]=(band[:,None]+.055+.89*uv[:,:,1])/8.
    return dict(p=v,f=f,n=n,uv=uv)

def super90_clamp(metal):
    # Use only the authoring functions, with no writes to Super90's published source.
    f=ROOT/'Super90_TacticalClamp_20261223/build_super90_clamp_blender.py'
    mod=ast.parse(f.read_text(encoding='utf-8-sig'))
    mod.body=[n for n in mod.body if isinstance(n,ast.FunctionDef) or
      (isinstance(n,ast.Assign) and n.targets[0].id.startswith(('BARREL_','TUBE_','CLAMP_','RAIL_')))]
    ns=dict(globals())
    exec(compile(mod,str(f),'exec'),ns)
    out=[]
    for j in (0,1,2):
        ob=ns['build_clamp_object'](j,metal,metal)
        m=ob.data
        m.calc_loop_triangles()
        band=np.array([3 if t.material_index else 0 for t in m.loop_triangles])
        out.append(project(m,1000,band))
        bpy.data.objects.remove(ob,do_unlink=True)
        if not m.users:bpy.data.meshes.remove(m)
    return out

def read_interfaces(dst,metal):
    models=dst.parents[1]
    art=dst.parents[3]
    batch=art/'RailLock_20261219/Direct_R3'
    current=dst.parent/'Concept_R2'
    seats=load(current/'interfaces.json')
    bl=load(models/'BlessedLaser_20261219/Model_R2/BL01_manifest.json')['variants']
    placed=load(batch/'placements.json')
    akm=load(models/'AKMTacticalDirectR3_20261223/DirectR3/akm_3body_direct_r3_receipt.json')['reports']
    m16=art/'M16DirectFit_20261220/Game_R3/Source'
    s12=art/'S12KDirectFit_20261220/Game_R3/Source'
    jaw16=load(m16/'jaws.json')
    jaw12=load(s12/'mount_limits.json')
    super90=load(models/'Super90_TacticalClamp_20261223/super90_clamp_manifest.json')['devices']['BL01']
    # These eight custom lower contacts plus the Super90 shoe were extracted
    # unscaled from their fitted masters when creating the R2 concept.
    refs={k for k,d in seats.items() if 'reference' in d}
    with bpy.data.libraries.load(str(current/'SD01_Aegis_Concept_R2.blend'),link=False) as (available,wanted):
        labels=['Profiled interface | '+k for k in sorted(refs)]
        wanted.objects=labels.copy()
    custom={}
    for k,o in zip(sorted(refs),wanted.objects):
        custom[k]=project(o.data)
        old=o.data
        bpy.data.objects.remove(o,do_unlink=True)
        if not old.users:bpy.data.meshes.remove(old)
    # Native orientation: port is Blender -Y on the device, UE +Y on the gun.
    for k in sorted(seats,key=lambda q:(q!='M4_0_1',q)):
        if k=='S12K_short':
            for number,s in [(1,1.),(2,-1.)]:
                key='BL'+str(number)
                ofs=jaw12[key]['seat_adjust_mm']
                R=np.diag([s,1.,s])@B
                t=np.array([.8+(20.7+ofs)*s,-385.-5.2,44.])
                yield 'S12K_0_'+str(number),R,t,read_cast(s12/(key+'.bin')),None,'BL'+str(number)
            continue
        if k.startswith('M16_'):
            variant=k.split('_')[1]
            key=variant+'_BL'
            M=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
            offset=np.array([-.03821,445.,(63.2 if variant=='0' else 56.5)-.02])-M@np.array([22.937,312.4774,75.9994])
            t=((np.array(jaw16[key]['center'])-offset)@M)*FLIP
            yield k,B,t,read_cast(m16/(key+'.bin')),None,key
            continue
        if k=='Super90':
            z=super90['rail_z_used_m']*1000.
            R=np.array([[-1.,0.,0.],[0.,0.,-1.],[0.,-1.,0.]])
            t=R@np.array([5.75,0.,-23.43])+[35.,-22.5+z,81.5]
            yield k,R,t,xform(custom[k],R,t),super90_clamp(metal),'SM_BL01_SUPER90_1'
            continue
        if k in custom:
            T=np.array(bl[k]['frame_mm'])
            R=T[:3,:3]@np.diag([-1.,1.,-1.])
            t=T[:3,:3]@np.array([-42.43-5.75,0.,23.43])+T[:3,3]
            yield k,R,t,xform(custom[k],R,t),None,'SM_BL01_'+k
            continue
        code=k+'_BL'
        path=batch/'Source'/(code+'.bin') if code in placed else art/seats[k]['source']
        # SD-01 and the BL donor use the same upper bearing. The cast was
        # stored pre-contact while each placement records its display offset.
        datum=np.array([33.55,286.85,69.998])
        if k.startswith('ASH12'):
            datum=np.array(placed['M4_1_1_BL']['datum'])
        if k.startswith('AKM'):
            row=akm[k[4:]]['BL']
            datum=-np.array(row['pivot_mm'])+[row['dx_mm'],0.,0.]
        yield k,B,datum*FLIP,read_cast(path),None,'SM_Direct_'+code
