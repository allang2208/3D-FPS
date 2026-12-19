"""Independent body and sight seat. All geometry in the current V2 bind space, in mm."""
from pathlib import Path
import bpy,bmesh,math,json,numpy as np
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
v2=job.parent/'PitViperV2_20261218'
bpy.ops.wm.open_mainfile(filepath=str(v2/'Wrapped.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
source=json.loads((job/'shells.json').read_text())
parent=bpy.data.collections['PV2 | Upper']
slide=bpy.data.objects['PV2 / Slide and sights']
def select(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
def apply(o,mod):
    select(o);bpy.ops.object.modifier_apply(modifier=mod.name)
def shell(name,verts,faces,width,angle):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new('PV2 / '+name,me);parent.objects.link(o)
    bm=bmesh.new();bm.from_mesh(me)
    # Close only small boundary rings of each individual shell. The blade
    # notch, ejection port and hammer channel are modeled, walled features.
    if name in ('Housing','Sight'):
        rim=[e for e in bm.edges if e.is_boundary]
        if rim:bmesh.ops.holes_fill(bm,edges=rim,sides=5)
    if name.startswith('Sight heel'):
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.normal_update()
    # Only dissolve internal, coplanar triangle edges, with no boundary collapse.
    planar=[e for e in bm.edges if e.is_contiguous and e.calc_face_angle(2.)<math.radians(.05)]
    if planar:bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(.05),edges=planar,verts=[],use_dissolve_boundaries=False)
    bm.normal_update()
    if width:
        allowed={v:min([e.calc_length()*.29 for e in v.link_edges]+[width]) for v in bm.verts}
        edges=[]
        w=bm.edges.layers.float.new('bevel_weight_edge')
        for e in bm.edges:
            if not e.is_contiguous or e.calc_length()<.042:continue
            if e.calc_face_angle(0.)<math.radians(angle):continue
            # Bound the local cut by incident in-face edge lengths and altitude to adjacent features.
            value=min(allowed[v] for v in e.verts)/width
            p0=e.verts[0].co;direction=(e.verts[1].co-p0).normalized()
            for face in e.link_faces:
                for v in face.verts:
                    if v in e.verts:continue
                    d=v.co-p0;dist=(d-direction*d.dot(direction)).length
                    if dist>.0009 and -.05<d.dot(direction)<e.calc_length()+.05:
                        value=min(value,dist*.215/width)
            if value<.085:continue
            e[w]=value;edges.append(e)
    bm.to_mesh(o.data);bm.free();o.data.update()
    if width:
        mod=o.modifiers.new('Controlled radii','BEVEL')
        mod.limit_method='WEIGHT';mod.width=width;mod.segments=2;mod.use_clamp_overlap=False
        mod.miter_outer='MITER_SHARP';mod.loop_slide=False;mod.profile=.5
        apply(o,mod)

    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    # The source and the generated edge rails already carry their outward winding.
    bm.normal_update();bm.to_mesh(o.data);bm.free();o.data.update()
    return o
layers=[shell(k,source[k]['v'],source[k]['f'],w,32) for k,w in [('Housing',.155),('Sight',.115),('Crown',.07)]]
# Recessed ledges under the sight wings close the short daylight slits.
# No bridge across the moving hammer, and no surface in the sight picture.
profile=[(53.18,30.73),(55.68,30.73),(56.04,30.15),(56.19,30.15),
         (56.19,32.21),(53.69,32.21),(53.18,31.57)]
for sign in (-1,1):
    n=len(profile)
    v=[(sign*x,y,z) for x in (4.09,9.12) for y,z in profile]
    f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]+[(i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n)]
    layers.append(shell('Sight heel '+str(sign),v,f,.058,28))
# Concatenate without merging any vertices along the shared seat plane.
select(layers[0])
for o in layers[1:]:o.select_set(True)
bpy.ops.object.join()
slide.data=layers[0].data
bpy.data.objects.remove(layers[0],do_unlink=True)
me=slide.data;me.name='PV2 Slide / split seat'
me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool));me.set_sharp_from_angle(angle=math.radians(46))
w=slide.modifiers.new('Plane normals','WEIGHTED_NORMAL');w.keep_sharp=True;w.weight=50;apply(slide,w)
for o in parent.objects:
    while o.data.uv_layers:o.data.uv_layers.remove(o.data.uv_layers[-1])
    o.data.uv_layers.new(name='Surface')
bpy.ops.wm.save_as_mainfile(filepath=str(job/'Body.blend'),compress=True)
