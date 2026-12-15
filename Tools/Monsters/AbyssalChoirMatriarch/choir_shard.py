"""Isolate a swept single sapphire spline from the project's baked crystal prop."""
from pathlib import Path
import os,bpy,bmesh,json,math,hashlib
from mathutils import Vector as V
root=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
donor=root.parents[1]/'BlueCrystalOreSpider/Exports/Props/SM_BlueCrystalSpider_Shard.fbx'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.01
bpy.ops.import_scene.fbx(filepath=str(donor),use_custom_normals=True)
ob=next(o for o in sc.objects if o.type=='MESH')
names=[m.name for m in ob.data.materials]
print('CHOIR_SOURCE',names,flush=True)
idx=next(i for i,n in enumerate(names) if 'bluecrystal' in n.lower())
bm=bmesh.new();bm.from_mesh(ob.data)
bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index!=idx],context='FACES')
# FBX can split the bevel seams at hard normals. Weld coincident positions
# while keeping the original UV corners, vertex masks and baked channels.
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
pending=set(bm.verts)
parts=[]
while pending:
    seed=pending.pop()
    stack=[seed];part=[seed]
    while stack:
        v=stack.pop()
        for edge in v.link_edges:
            other=edge.other_vert(v)
            if other in pending:
                pending.remove(other);part.append(other);stack.append(other)
    parts.append(part)
primary=max(parts,key=lambda p:max(v.co.z for v in p)-min(v.co.z for v in p))
bmesh.ops.delete(bm,geom=[v for p in parts if p is not primary for v in p],context='VERTS')
z0=min(v.co.z for v in bm.verts)
z1=max(v.co.z for v in bm.verts)
# The source prism is tipped 0.05/0.02 off vertical. Align the tip to
# forward, taper the root and keep the long-axis centre on the flight ray.
def center(points):return sum((v.co for v in points),V())/len(points)
bottom=center([v for v in bm.verts if v.co.z<z0+.15*(z1-z0)])
top=center([v for v in bm.verts if v.co.z>z1-.09*(z1-z0)])
align=(top-bottom).rotation_difference(V((0,0,1)))
for v in bm.verts:v.co=align@(v.co-bottom)
z0=min(v.co.z for v in bm.verts)
z1=max(v.co.z for v in bm.verts)
r=max(math.hypot(v.co.x,v.co.y) for v in bm.verts)
for v in bm.verts:
    t=(v.co.z-z0)/(z1-z0)
    width=(.38+.62*min(1.,t/.33))*7.5/r
    v.co=V((v.co.x*width,v.co.y*width*.82,(t-.5)*44))
for f in bm.faces:f.material_index=0
border=[e for e in bm.edges if e.is_boundary]
if border:bmesh.ops.holes_fill(bm,edges=border,sides=0)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bmesh.ops.triangulate(bm,faces=list(bm.faces))
for f in bm.faces:f.material_index=0
crystal=ob.data.materials[idx]
fresh=bpy.data.meshes.new('ChoirSapphire')
bm.to_mesh(fresh);bm.free()
fresh.materials.append(crystal)
ob.data=fresh
ob.name='SM_Choir_Shard'
ob.matrix_world.identity()
ob.location=(0,0,0);ob.rotation_euler=(0,0,0);ob.scale=(1,1,1)
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
bpy.context.view_layer.objects.active=ob
bpy.ops.export_scene.fbx(filepath=str(root/'FBX'/'SM_Choir_Shard.fbx'),object_types={'MESH'},use_selection=True,apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,colors_type='SRGB',bake_anim=False)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/'Choir_Shard.blend'))
recipe=dict(donor=str(donor),sha256=hashlib.sha256(donor.read_bytes()).hexdigest(),slots=names,parts=len(parts),triangles=len(fresh.polygons),uv=len(fresh.uv_layers),color=len(fresh.color_attributes))
(batch/'shard.json').write_text(json.dumps(recipe,indent=2),encoding='utf8')
print('CHOIR_SHARD',recipe,flush=True)
