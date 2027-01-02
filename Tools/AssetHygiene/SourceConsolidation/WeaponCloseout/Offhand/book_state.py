"""Read the isolated V3 take, including bind, interpolation and book attachment."""
import bpy,hashlib,json,numpy as np
from pathlib import Path
d=Path.cwd()
q=d/'SourceAssets/SpellbookEvildeer20261009/GripPhotoV3/Spellbook_PhotoGripV3.blend'
bpy.ops.wm.open_mainfile(filepath=str(q),load_ui=False,use_scripts=False)
assert not bpy.data.libraries and not bpy.data.sounds
def digest(records):return hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()
def describe(action):
    curves=[]
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    curves.append((c.data_path,c.array_index,[(list(k.co),k.interpolation,list(k.handle_left),list(k.handle_right))for k in c.keyframe_points]))
    return dict(range=list(action.frame_range),count=len(curves),keys=sum(len(t[2])for t in curves),controls=digest(curves))
def mat(x):return list(map(list,x))
arm=bpy.data.objects['Spellbook_PhotoGripV3_V7_LeftArm']
bones=[(b.name,b.parent.name if b.parent else None,mat(b.matrix_local))for b in arm.data.bones]
anchor=arm.data.bones['book_spine_grip_l']
assert anchor.parent.name=='hand_l'
obs={}
for ob in bpy.context.scene.objects:
    if ob.type!='MESH':continue
    me=ob.data
    coords=np.empty(len(me.vertices)*3,dtype='f4');me.vertices.foreach_get('co',coords)
    corner=np.empty(len(me.loops),dtype='i4');me.loops.foreach_get('vertex_index',corner)
    uv=np.empty(len(me.loops)*2,dtype='f4')
    h=hashlib.sha256(coords.tobytes()+corner.tobytes())
    for layer in me.uv_layers:layer.data.foreach_get('uv',uv);h.update(uv.tobytes())
    obs[ob.name]=dict(v=len(me.vertices),t=len(me.polygons),uv=len(me.uv_layers),sha=h.hexdigest(),
        weights=digest([[(g.group,g.weight)for g in v.groups]for v in me.vertices]),
        constraints=[(c.type,c.target.name,c.subtarget) for c in ob.constraints if c.type in ('COPY_LOCATION','COPY_ROTATION')])
images=[]
for image in bpy.data.images:
    if image.source!='FILE'or not image.filepath:continue
    if image.packed_file:h=hashlib.sha256(image.packed_file.data).hexdigest()
    else:
        p=Path(bpy.path.abspath(image.filepath)).resolve()
        if not p.is_relative_to(d):raise ValueError(image.filepath)
        h=hashlib.sha256(p.read_bytes()).hexdigest()
    images.append((image.name,image.colorspace_settings.name,h))
out=dict(bones=len(bones),bind=digest(bones),anchor=mat(anchor.matrix_local),objects=obs,images=sorted(images),fps=bpy.context.scene.render.fps,actions={a.name:describe(a)for a in bpy.data.actions})
with (d/'book-state.json').open('x',encoding='utf8') as f:json.dump(out,f,indent=1)
