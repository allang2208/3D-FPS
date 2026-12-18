"""V12 Blender authoring. Use the V11 driver and only edit the side housing islands."""
from pathlib import Path
import json, math, bpy, bmesh
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[2]
base=Path('F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214')
batch=base/'V12_Steam_20261215'
for d in ('Blend','Exports'): (batch/d).mkdir(exist_ok=True,parents=True)
src=base/'V11_Axial_20261215/Blend/HK416_HeavyHydraulic_V11_Axial.blend'
edit=batch/'Blend/HK416_HeavyHydraulic_V12_Steam.blend'
fbx=batch/'Exports/SK_HK416_HeavyHydraulic_Manny.fbx'
bpy.ops.wm.open_mainfile(filepath=str(src))
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.frame_set(1)
doc=json.loads((root/'SourceAssets/HK416Reworked20260930/authoring.json').read_text(encoding='utf-8'))
m=Matrix(doc['root_matrix'])@Matrix.Translation(Matrix(doc['source_to_weapon_root']).translation)@Matrix.Rotation(math.pi,4,'Z')@Matrix.Scale(.001,4)
inv=m.inverted()
housing=bpy.data.objects['HH_HydraulicHousing']
housing.shape_key_clear()
me=housing.data
bm=bmesh.new()
bm.from_mesh(me)
colors=bm.loops.layers.color['Color']
def groups():
    todo=set(bm.verts)
    while todo:
        v=todo.pop()
        found=[v]
        for v in found:
            for e in v.link_edges:
                other=e.other_vert(v)
                if other in todo:
                    found.append(other)
                    todo.remove(other)
        yield found
def copy_island(vs):
    g=list(vs)+list({e for v in vs for e in v.link_edges})+list({p for v in vs for p in v.link_faces})
    return [x for x in bmesh.ops.duplicate(bm,geom=g)['geom'] if isinstance(x,bmesh.types.BMVert)]
def cylinder(vs,a,b,lo,hi,scale,s,z,lock=False):
    for v in vs:
        p=inv@v.co
        p.x=s*25.4+(p.x-s*25.4)*scale
        p.z=z+(p.z-z)*scale
        p.y=lo+(p.y-a)*(hi-lo)/(b-a)
        v.co=m@p
        if lock:
            for l in v.link_loops:
                c=l[colors]
                l[colors]=(c[0],c[1],0.,.75)
for vs in list(groups()):
    pts=[inv@v.co for v in vs]
    (x0,x1),(a,b),(z0,z1)=[(min(q),max(q)) for q in zip(*pts)]
    s=-1 if x0+x1<0 else 1
    z=94.5 if z0+z1>159 else 64.5
    def span(l,r):return abs(a-l)<.03 and abs(b-r)<.03
    if span(78,95):
        # End the outer cap on the front face of the rear pad instead of inside the frame.
        cylinder(copy_island(vs),a,b,80.75,83.10,.91,s,z)
        cylinder(vs,a,b,82.84,95.0,.87,s,z)
    elif 83<a<86 and 87<b<90 and abs((z0+z1)/2-z)<.15 and min(abs(x0),abs(x1))>29:
        for v,p in zip(vs,pts):
            p.x-=s*.76
            p.y+=1.8
            v.co=m@p
    elif span(101,129):
        # Rigid knurl ends before the closest point of the moving chrome lip.
        cylinder(vs,a,b,101.,109.95,.96,s,z,True)
    elif span(94.6,98):
        # Stationary dark neck under the sliding brass and its raised seal.
        cylinder(copy_island(vs),a,b,109.65,131.25,.764,s,z)
        cylinder(copy_island(vs),a,b,109.65,110.95,1.015,s,z)
    elif span(80.28,92.92) or span(79.1,104.9) or span(82.55,101.45):
        # Seat the stack of stepped back plates flush and clear the rear frame's vertical trim.
        for v,p in zip(vs,pts):
            p.y=81.05+(p.y-79.1)*.88
            if span(80.28,92.92): p.z=79.5+(p.z-79.5)*.958
            v.co=m@p
    elif a>106 and b<192 and z0>66.9 and z1<92.1:
        # Single remap of the entire raised inset, including the six indicator faces.
        # Each edge stops below the two swept envelopes, even at peak displacement.
        for v,p in zip(vs,pts):
            p.z=79.5+(p.z-79.5)*.714
            v.co=m@p
bm.normal_update()
bm.to_mesh(me)
bm.free()
me.update()
me.color_attributes.active_color=me.color_attributes['Color']
housing['UE_Motion']='V12 rear knurl and neck fixed. Front rings and brass use V10 travel, all rows use V11 clock.'
# Save the editable form with the original V11 clock on both meshes. Export bind only.
housing.shape_key_add(name='Basis',from_mix=False)
key=housing.shape_key_add(name='HH Fore-Aft',from_mix=False)
ratios={0:1.,1:.39,2:.06,4:-.075,6:0.,8:.40}
delta=m.to_3x3()@Vector((0.,-42.5,0.))
colors=me.color_attributes['Color'].data
for face in me.polygons:
    if 'Pistons' not in me.materials[face.material_index].name: continue
    mult=ratios[round(colors[face.loop_start].color[3]*8)]
    for i in face.vertices: key.data[i].co=me.vertices[i].co+mult*delta
drv=key.driver_add('value').driver
drv.type='SCRIPTED'
v=drv.variables.new()
v.name='stroke'
v.type='SINGLE_PROP'
v.targets[0].id=bpy.data.objects['HH Axial Driver']
v.targets[0].data_path='["HH_Travel"]'
drv.expression='stroke'
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(edit),relative_remap=True)
for ob in (housing,bpy.data.objects['HH_HydraulicPistons']): ob.shape_key_clear()
keep=json.loads((base/'V9_Surface_20261215/idle_build_receipt.json').read_text(encoding='utf-8'))['exported']
bpy.ops.object.select_all(action='DESELECT')
arm=bpy.data.objects['SK_M4_Infima']
for name in keep+[arm.name]:
    ob=bpy.data.objects[name]
    ob.hide_viewport=False
    ob.hide_set(False)
    ob.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'ARMATURE','MESH'},
    add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',colors_type='SRGB',use_tspace=False)
(batch/'authoring_receipt.json').write_text(json.dumps(dict(source=str(src),model=str(edit),donor=str(fbx)),indent=2),encoding='utf-8')
print('HH12_SAVED',edit,flush=True)
