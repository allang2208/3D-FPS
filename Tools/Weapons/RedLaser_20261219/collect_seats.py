"""Collect the authored mount solids, sockets and original body landmarks. All interchange distances here are mm."""
from pathlib import Path
import bpy,sys,math,json,numpy as np,bmesh
from mathutils import Vector,Matrix
src,work=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
S=Path(__file__).resolve().parents[3]/'SourceAssets'
D=S/'DualTactical20261008'
out=work/'mounts';out.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def frame(e,a,up):
    x=(a-e).normalized(); y=Vector(up).cross(x).normalized(); z=x.cross(y)
    t=Matrix((x,y,z)).transposed().to_4x4();t.translation=e
    return t
def collect(k,path,up=None,xf=None,ss=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_custom_normals=False,use_anim=False)
    objs=list(bpy.context.scene.objects)
    sockets={o.name.split('SOCKET_')[-1].split('.')[0]:o.matrix_world.translation*1000 for o in objs if o.type=='EMPTY'}
    if ss:sockets={key:Vector((v[0],-v[1],v[2]))*10 for key,v in ss.items()}
    if k=='RSH12':sockets={key:Vector((v[0],-v[1],v[2]))*10 for key,v in read(S/'RSH12Tactical20261005/authoring.json')['parts']['laser']['sockets_cm'].items()}
    e=sockets['Emitter'];a=sockets['AimGuide']
    if xf is None:xf=frame(e,a,up).inverted()
    else:xf=Matrix(xf);xf.translation*=1000
    data={'file':path.relative_to(S).as_posix(),'frame':list(map(list,xf.inverted())),'sockets':{key:list(sockets[key]) for key in ('Emitter','AimGuide')},'pieces':[]}
    arr={}
    for o in objs:
        if o.type!='MESH':continue
        me=o.data;me.calc_loop_triangles()
        verts=np.array([tuple(xf@(o.matrix_world@v.co*1000)) for v in me.vertices])
        for i,m in enumerate(me.materials):
            faces=np.array([tuple(t.vertices) for t in me.loop_triangles if t.material_index==i],np.int32)
            if not faces.size:continue
            ids,inv=np.unique(faces.flatten(),return_inverse=True)
            n=len(data['pieces']);v=verts[ids]
            arr['p'+str(n)]=v;arr['f'+str(n)]=inv.reshape(-1,3)
            data['pieces'].append(m.name)
            print(k,i,m.name[:27],len(faces),*[x.round(2).tolist() for x in (v.min(0),v.max(0))],flush=True)
    (out/(k+'.json')).write_text(json.dumps(data))
    np.savez(out/(k+'.npz'),**arr)
for f in ('FitReview/Repaired','HK416NativeRailCorrection'):
    for key,row in read(D/f/'manifest.json').items():
        if '-laser-' not in key or key.startswith(('M16','Super90')):continue
        if key.startswith('HK416')!=f.startswith('HK'):continue
        side=int(key[-1])
        collect(key.replace('-laser-','_'),D/f/('Exports' if f.startswith('HK') else '')/(key+'.fbx'),(-1,0,0),row.get('canonical'),row['sockets'])
for family,rel in {
    'M24':'M24Tactical20261104/Exports/SM_laser.fbx',
    'M870':'M870TacticalFit20261017/Exports/SM_laser.fbx',
    'Super90':'Super90TacticalBottom20261012/Exports/SM_laser.fbx',
    'M1911':'M1911CompactFit20260913/laser/SM_TacticalDevice.fbx',
    'G18':'G18TacticalFit20260930/Exports/SM_G18_laser.fbx',
    'PitViper2011':'PitViper2011Attachments20261002/Exports/SM_PitViper2011_laser.fbx',
    'RSH12':'RSH12Tactical20261005/Exports/SM_RSH12_laser.fbx',
    'DanWesson715':'DanWesson715Attachments20260914/laser/SM_TacticalDevice.fbx',
}.items():
    collect(family,S/rel,{'M24':(-1,0,0),'RSH12':(0,1,0)}.get(family,(0,0,1)))



# Native HK416 rail shoe. Re-center the smaller, self-contained unit over the original clamp
# in gun space. Keep the established secondary-slot longitudinal stagger.
inv=read(S/'HK416Reworked20260930/source_inventory.json')
stock=next(row for row in inv['objects'] if row['name']=='mount_low')
with bpy.data.libraries.load(str(S/'HK416Reworked20260930/HK416_Original_Editable.blend'),link=False) as (a,b):
    b.objects=['mount_low']
shoe=b.objects[0]
xf=Matrix.Diagonal((4000,4000,4000,1))@Matrix(stock['matrix_world'])
points=np.array([tuple(xf@v.co) for v in shoe.data.vertices])
shoe.data.calc_loop_triangles()
tris=np.array([tuple(t.vertices) for t in shoe.data.loop_triangles])
for side in (1,2):
    key='HK416_'+str(side)
    info=read(out/(key+'.json'))
    r=read(D/'HK416NativeRailCorrection/manifest.json')['HK416-laser-'+str(side)]
    extr=Matrix(r['runtime_compensation']);extr.translation*=1000
    orig=extr.inverted()@Vector(info['sockets']['Emitter'])
    p=points.copy()
    if side==2:
        c=np.array(r['rail_center_gun_m'])*1000
        p[:,[0,2]]=2*c[[0,2]]-p[:,[0,2]]
        p[:,1]+=32
    sig=(1 if side==1 else -1)
    origin=Vector(((p[:,0]*sig).max()*sig+sig*26.51,orig.y,(p[:,2].max()+p[:,2].min())*.5))
    mat=frame(origin,origin+Vector((0,40,0)),(-sig,0,0))
    dest=extr@mat
    info['old_sockets']=info['sockets']
    info['sockets']={k:list(dest@Vector((d,0,0))) for k,d in [('Emitter',0),('AimGuide',40)]}
    info['frame']=list(map(list,dest));info['pieces']=['mount_low']
    info['bearing']='HK416Reworked20260930/HK416_Original_Editable.blend#mount_low'
    pp=np.array([tuple(mat.inverted()@Vector(v)) for v in p])
    print(key,'shoe',pp.min(0),pp.max(0),len(tris),flush=True)
    np.savez(out/(key+'.npz'),p0=pp,f0=tris)
    (out/(key+'.json')).write_text(json.dumps(info))
