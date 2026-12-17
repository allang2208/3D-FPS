"""Six standard and two narrow interlocking hedge panels. Geometry coordinates in m, shoot dimensions in cm."""
import bmesh,bpy,numpy as np,json,os,math
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA49'
folder=src/'Meshes';folder.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
kit={}
def emit(part,p,t,uv,ids):
    name='SM_HM_A49_'+part
    me=bpy.data.meshes.new(name)
    me.vertices.add(len(p));me.vertices.foreach_set('co',np.asarray(p,dtype='f').ravel())
    me.loops.add(t.size);me.loops.foreach_set('vertex_index',np.asarray(t,dtype='i').ravel())
    me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=np.bool_));me.update(calc_edges=True)
    tags=ids if np.ndim(ids)==2 else np.stack((np.repeat(ids,3),np.zeros(t.size)),1)
    for key,arr in [('UVMap',uv),('Organ',tags)]:
        me.uv_layers.new(name=key).data.foreach_set('uv',np.asarray(arr,dtype='f').ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    if not part.startswith(('Spray','Crown')):
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for e in bm.edges:
            if len(e.link_faces)==2:e.smooth=e.calc_face_angle(0.)<.86
        bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    if '_L' not in part:pieces.append(ob)
    me.materials.append(bpy.data.materials.new('Spring_'+part))
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
        use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    if '_L' not in part:kit[asset_key]=dict(name=name,triangles=len(t),lods=[])
    else:kit[asset_key]['lods'].append(dict(file=name+'.fbx',triangles=len(t)))
    print('HM49 exported',part,len(t),flush=True)


pieces=[]

from math import sin,cos,pi,sqrt
Z0=-.055
Z1=9.60
# End stations are exact and never displaced by leaf noise. Construct in UE
# local metres, then reverse Y in FBX space for the asymmetric corner.
def begin():
    global V,T,indices
    V=[];T=[];indices={}
def idx(point):
    k=tuple(round(float(x),6) for x in point)
    if k not in indices:
        indices[k]=len(V);V.append(point)
    return indices[k]
def patch(rows):
    last=None
    for ps in rows:
        row=[idx(p) for p in ps]
        if last:
            for a,b,c,d in zip(last,last[1:],row[1:],row):
                for tri in [(a,b,c),(a,c,d)]:
                    if len(set(tri))==3:T.append(tri)
        last=row

def finish(part,key):
    global asset_key
    asset_key=key
    p=np.array(V)
    tri=np.array(T,dtype='i')
    xyz=p[tri]
    # Pin both sides at a joint. The geometric shell itself never varies in depth.
    x,y,z=p.T
    pin=np.clip(np.minimum(z,Z1-z)/.28,0.,1.)
    pin*=np.clip((half*.01-abs(y))/.22,0.,1.)*np.clip(-x/.11,0.,1.)
    ids=np.stack([pin[tri.ravel()],np.zeros(tri.size)],axis=1)
    # Local coordinates in the packed coverage map. Match the reversal of V on FBX import.
    uv=np.stack([(variant+.5+y/(.02*half))/8.,z/9.60],axis=1)[tri.ravel()]
    p[:,1]*=-1.
    emit(part,p,tri,uv,ids)

def band(part,key,path,h0,h1,levels):
    begin()
    def ring(z,side):return [(q[side][0],q[side][1],z) for q in path]
    for j in (0,1):
        patch([ring(z,j) for z in np.linspace(h0,h1,levels+1)])
        patch([ring((h0,h1)[j],side) for side in (0,1)])
    for i in (0,-1):
        patch([[(x,y,z) for x,y in path[i]] for z in np.linspace(h0,h1,levels+1)])
    finish(part,key)


# The unscaled wall and its leaf spray share one axis, one extent and one
# atlas column. Pack a 2k x 1k RGB map rather than eight texture sets.
columns=[];details=[]
code=compile((here/'growth.py').read_text(encoding='utf8'),str(here/'growth.py'),'exec')
for variant in range(8):
    narrow=variant>=6
    half=56. if narrow else 160.
    h=half*.01
    band('Body'+str(variant),'wall49_body_'+str(variant),[((-.157,y),(.104,y)) for y in np.linspace(-h,h,7 if narrow else 17)],0.,9.60,48)
    exec(code,globals())
atlas=np.concatenate(columns,axis=1)
(src/'T_HM_A49_Cover.tga').write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,atlas.shape[1],atlas.shape[0],24,32)+atlas.tobytes())
(src/'botany.json').write_text(json.dumps(details,indent=2))
bpy.ops.object.select_all(action='DESELECT')
for ob in list(scene.objects):
    if ob not in pieces:ob.hide_set(True);ob.hide_render=True
    else:ob.location.y=-3.35*int(ob.name[-1])
bpy.ops.wm.save_as_mainfile(filepath=str(src/'HM49_Gardens.blend'),compress=True)
(src/'kit.json').write_text(json.dumps(kit,indent=2),encoding='utf8')
