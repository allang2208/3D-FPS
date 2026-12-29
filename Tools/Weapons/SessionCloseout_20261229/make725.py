import bpy,bmesh,sys,json,math,numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
base=Path(__file__).resolve().parents[3]
work=base/'Work/WeaponSessionCloseout_20261229'
art=(base/'Content').resolve().parent/'ArtProduction/SourceAssets/Weapons'
root=art/'AutumnPheasant_20261227'
sd=art/'SecondaryShield_20261227/Model_R2'
read=lambda p:json.loads(p.read_text('utf8'))
r=read(root/'Fittings_R1/Fittings.json')
origin=Vector(read(root/'R6/Rig.json')['points'][r['joint']])
scale=r['art_scale']
M=Matrix.Diagonal((-scale,-scale,scale,1))@Matrix.Translation(-origin)
bpy.ops.wm.open_mainfile(filepath=str(root/'Fittings_R1/AP725_Fittings.blend'),load_ui=False)
def parts(k):return [o for o in bpy.data.collections['AP7 | '+k].objects if o.type=='MESH']
hardware=parts("Collar")+[o for o in parts('BL01') if 'saddle' in o.name]
with bpy.data.libraries.load(str(sd/'SD01_Master.blend'),link=False) as (data,req):
    req.objects=[k for k in data.objects if k.startswith('SM_SD01_Local_LOD')]
devices=sorted(req.objects,key=lambda x:x.name)
sys.path.insert(0,str(base/'Tools/Weapons/AutumnPheasant_20261227/Game_R2'))
from refine import repair
from mathutils.bvhtree import BVHTree
bands=[0,1536,2048,2560,3328,3712,4096]
# Use the lower bearing on the 725. Discard the M4 rail and use only the housing slot.
dst=art/'SecondaryShield_20261227/Game_725'
dst.mkdir(exist_ok=True)
def select(o):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
def new(name,me):
    o=bpy.data.objects.new(name,me);bpy.context.scene.collection.objects.link(o);return o
def merge(obs):
    select(obs[0])
    for o in obs:o.select_set(True)
    bpy.ops.object.join()
    return obs[0]
def bv(o):
    return BVHTree.FromPolygons([v.co for v in o.data.vertices],[f.vertices[:] for f in o.data.polygons])
steel=bpy.data.materials.new('AP7_InlaidSteel')
copies=[]
for o in hardware:
    me=o.data.copy();uv=me.uv_layers.active
    for f in me.polygons:
        band=int(me.materials[f.material_index].name.split('/')[1].strip().split(' ')[0])-1
        for i in f.loop_indices:
            a,b=uv.data[i].uv
            uv.data[i].uv=(a*.24+.752 if 'saddle' in o.name else a*.74+.008,(bands[band]+8+b*(bands[band+1]-bands[band]-16))/4096)
    me.materials.clear();me.materials.append(steel)
    for f in me.polygons:f.material_index=0
    for l in list(me.uv_layers)[1:]:me.uv_layers.remove(l)
    me.uv_layers.active.name='UVMap'
    me.transform(M@o.matrix_world);me.update()
    copies.append(new('725 hardware',me))
seat=merge(copies);seat.data=repair(seat.data)
seat.name='725 | Collar and indexed saddle'
z=21.4+6.95/scale+.20
body=M@Matrix.Translation((-.269,0.,z*.001))@Matrix.Rotation(math.pi,4,'X')@Matrix.Scale(1./scale,4)
def point(x):return list((body@Vector((x*.001,0,.02072)))*Vector((100,-100,100)))
stats=dict(sockets=dict(Emitter=point(-39.31),AimGuide=point(-69.31)),lods=[])
for j,dev in enumerate(devices):
    me=dev.data.copy()
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index!=0],context='FACES')
    bm.to_mesh(me);bm.free()
    while len(me.materials)>1:me.materials.pop(index=1)
    for l in list(me.uv_layers)[1:]:me.uv_layers.remove(l)
    me.uv_layers.active.name='UVMap'
    me.transform(body);me.update()
    h=new('725 | SD-01',me)
    c=new('725 | shoe',seat.data.copy())
    select(c)
    reduce=c.modifiers.new('CNC detail','DECIMATE');reduce.ratio=[.46,.23,.095,.035][j]
    reduce.use_collapse_triangulate=True
    bpy.ops.object.modifier_apply(modifier=reduce.name)
    # Short inlaid steel adapter into the recessed SD housing, inset at
    # both ends of the existing 40 mm shoe. Do not scale the electronics.
    bpy.ops.mesh.primitive_cube_add(size=1)
    pad=bpy.context.object
    pad.scale=(.035,.017,.0038)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    bevel=pad.modifiers.new('Bevel','BEVEL');bevel.width=.00052;bevel.segments=2 if j<2 else 1
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    pad.data.materials.append(steel)
    uv=pad.data.uv_layers.active;uv.name='UVMap'
    for v in uv.data:v.uv=(.80+v.uv.x*.12,.912+v.uv.y*.070)
    pad.data.transform(M@Matrix.Translation((-.267,0,.02025)))
    pad.data=repair(pad.data)
    collar_contact=len(bv(c).overlap(bv(pad)))
    c=merge([c,pad])
    c.data=repair(c.data)
    name='SM_725_SD01'+('_LOD'+str(j) if j else '')
    h.data.calc_loop_triangles();c.data.calc_loop_triangles()
    tree=bv(c)
    gaps=np.array([tree.find_nearest(v.co)[3] for v in h.data.vertices])*1000
    print('distance mm',gaps.min(),(gaps<1).sum(),np.array([v.co[:] for v in h.data.vertices])[gaps.argmin()]*1000)
    marks=dict(pad_to_shoe=collar_contact,gap_mm=round(float(gaps.min()),4),name=name,case=len(h.data.loop_triangles),clamp=len(c.data.loop_triangles),seam=len(bv(h).overlap(bv(c))))
    if marks['seam']==0 or not collar_contact:raise RuntimeError('Floating clamp '+str(marks))
    result=merge([h,c]);result.name=name;result.data=repair(result.data)
    result.data.name=name
    markers=stats['sockets']
    select(result)
    bpy.ops.export_scene.fbx(filepath=str(dst/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP',use_tspace=True)
    marks.update(slots=[m.name for m in result.data.materials]);stats['lods'].append(marks)
    result.hide_set(j!=0);result.hide_render=j!=0
seat.hide_set(True);seat.hide_render=True
keep=[o for o in bpy.context.scene.objects if o.name.startswith('SM_725_SD01') or o==seat]
bpy.context.preferences.filepaths.save_version=0
scene=bpy.data.scenes.new('SD-01 | 725')
for o in keep:
    scene.collection.objects.link(o)
    o.hide_viewport=o.name!='SM_725_SD01'
bpy.data.libraries.write(str(dst/'SD01_725.blend'),{scene},path_remap='ABSOLUTE',compress=True)
print(stats)
(dst/'fit.json').write_text(json.dumps(stats,indent=2))
