"""Replace only the R4 fitting armature. Preserve topology, UVs, normals and cloth masks."""
import bpy,os,json,math,numpy as np
from mathutils import Vector
from pathlib import Path
w=Path(os.environ['DN_WORK']);a=w/'Author'
prefs=bpy.context.preferences.filepaths
prefs.save_version=0
if hasattr(prefs,'file_preview_type'):prefs.file_preview_type='NONE'
info=json.loads((a/'Skeleton.json').read_text())
sk=np.load(a/'Skin.npz')
scene=bpy.context.scene
scene.name='Drowned Nun | R5'
scene['description']='Drowned Nun | R5. Z up, -Y forward. FK + additive hand controls. Physics surfaces are authoring data.'
rig=bpy.data.objects['DN_FittingRig']
data=rig.data
rig.name='DN_Rig_R5';data.name='SKEL_DrownedNun_R5'
rig['purpose']='Drowned Nun. FK body + hand properties, linear skin, author-only additive controls.'
rig.users_collection[0].name='01 | R5 character'
rig.show_in_front=True
rig['Skinning']='Linear | 4'
rig['Weathering']=1.
for prop,desc in [('Wetness','Dry to saturated'),('Weathering','R4 patina to additional silt, salt and oxidation')]:
    rig.id_properties_ui(prop).update(min=0.,max=1.,soft_min=0.,soft_max=1.,description=desc)
proxies=bpy.data.collections['04 | Physics cages - exclude from GLB'];proxies.hide_viewport=False
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
old=[b.name for b in data.bones]
bpy.ops.object.mode_set(mode='EDIT')
for b in list(data.edit_bones):data.edit_bones.remove(b)
for name,item in info['bones'].items():
    eb=data.edit_bones.new(name)
    eb.head=Vector(item['head'])*.001;eb.tail=Vector(item['tail'])*.001
    if item['parent']:
        eb.parent=data.edit_bones[item['parent']]
        if (eb.head-eb.parent.tail).length<1.e-6 and item['group'] not in ('Volume','Drape','Accessories'):
            eb.use_connect=True
    eb.align_roll(Vector(item['axis']))
    eb.use_deform=name!='root' and item['group']!='Sockets'
# Author-only hidden channels. Additive constraints let animators still key every joint directly.
keys=['thumb','index','middle','ring','pinky','fan','oppose']
controls={}
for sign,side in [(1,'_l'),(-1,'_r')]:
    for i,k in enumerate(keys):
        n='CTRL_'+k+side;eb=data.edit_bones.new(n)
        eb.head=(sign*(.46+.016*i),0,.945);eb.tail=eb.head+Vector((0,0,.017))
        eb.parent=data.edit_bones['root'];eb.use_deform=False
        controls[n]=(k,'hand'+side)
bpy.ops.object.mode_set(mode='OBJECT')
for col in list(data.collections):data.collections.remove(col)
group={}
for b in data.bones:
    label='Automation' if b.name in controls else info['bones'][b.name]['group']
    if label not in group:group[label]=data.collections.new(label)
    group[label].assign(b)
    b.color.palette=('THEME04' if label.endswith(' L') else 'THEME03' if label.endswith(' R') else
        'THEME09' if label=='Drape' else 'THEME05' if label in ('Accessories','Sockets') else 'THEME01' if label=='Volume' else 'DEFAULT')
    if label!='Sockets' and b.name not in ('root','pelvis'):rig.pose.bones[b.name].lock_location=(True,)*3
for k in ('Volume','Automation'):group[k].is_visible=False
data.display_type='STICK';data.show_names=False
def driver(dst,axis,source,key,factor):
    dst.rotation_mode='XYZ'
    dr=dst.driver_add('rotation_euler',axis).driver
    dr.type='SCRIPTED';var=dr.variables.new();var.name='value';var.type='SINGLE_PROP'
    var.targets[0].id=rig;var.targets[0].data_path=source.path_from_id()+'["'+key+'"]'
    dr.expression='value*'+str(factor)
for n,(key,h) in controls.items():
    hand=rig.pose.bones[h];hand[key]=0.
    hand.id_properties_ui(key).update(min=-1. if key in ('fan','oppose') else 0.,max=1.,default=0.,
        description={'fan':'Finger spread / adduction','oppose':'Thumb opposition'}.get(key,key.title()+' curl | FK additive'))
    driver(rig.pose.bones[n],0 if key not in ('fan','oppose') else 2,hand,key,math.radians(100))
def add(n,ctrl,axis='X',amount=1.):
    c=rig.pose.bones[n].constraints.new('COPY_ROTATION')
    c.name='Hand | '+ctrl;c.target=rig;c.subtarget=ctrl;c.owner_space='LOCAL';c.target_space='LOCAL'
    c.mix_mode='AFTER';c.use_x=(axis=='X');c.use_y=False;c.use_z=(axis=='Z')
    c.invert_z=amount<0;c.influence=abs(amount)
for n,d in info['curl'].items():
    suffix=n[-2:];key=d['finger']
    add(n,'CTRL_'+key+suffix,amount=d['limit']*.01)
    if d['segment']==1:
        if key=='thumb':add(n,'CTRL_oppose'+suffix,'Z',-.45*d['side'])
        else:add(n,'CTRL_fan'+suffix,'Z',dict(index=.13,middle=.025,ring=-.057,pinky=-.16)[key]*d['side'])
        if key in ('ring','pinky'):add(key+'_metacarpal'+suffix,'CTRL_'+key+suffix,amount=.06 if key=='ring' else .12)
for n,d in info['twist'].items():
    dst=rig.pose.bones[n]
    if d['axis']=='Y':
        dst.rotation_mode='XYZ';dr=dst.driver_add('rotation_euler',1).driver
        dr.type='SCRIPTED';v=dr.variables.new();v.name='roll';v.type='TRANSFORMS'
        t=v.targets[0];t.id=rig;t.bone_target=d['source'];t.transform_type='ROT_Y';t.rotation_mode='SWING_TWIST_Y';t.transform_space='LOCAL_SPACE'
        dr.expression='roll*'+str(d['influence'])
    else:
        c=dst.constraints.new('COPY_ROTATION');c.target=rig;c.subtarget=d['source']
        c.name='Fold | '+d['source'];c.owner_space='LOCAL';c.target_space='LOCAL'
        c.mix_mode='BEFORE';c.influence=d['influence']
groups=sk['names'].tolist()
for rec in json.loads((w/'patterns.json').read_text()):
    name=rec['name'];obj=bpy.data.objects[name]
    for vg in list(obj.vertex_groups):
        if vg.name in old:obj.vertex_groups.remove(vg)
    ids=sk[name+'|bones'];values=sk[name+'|weights']
    refs={int(j):obj.vertex_groups.new(name=groups[j]) for j in np.unique(ids[values>0])}
    for i,(ii,vv) in enumerate(zip(ids.tolist(),values.tolist())):
        for j,val in zip(ii,vv):
            if val:refs[j].add([i],val,'REPLACE')
    for m in obj.modifiers:
        if m.type=='ARMATURE':
            m.object=rig;m.name='R5 | Linear skin';m.use_deform_preserve_volume=False
    if name=='DN4_DressedBody':obj.name='DN5_DressedBody';obj.data.name=obj.name
proxies.hide_viewport=True
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        view=area.spaces.active
        view.overlay.show_overlays=True;view.overlay.show_floor=False;view.overlay.show_axis_x=False;view.overlay.show_axis_y=False
        view.overlay.show_cursor=False;view.overlay.show_relationship_lines=False
        view.region_3d.view_distance=3.1
rig.select_set(True)
data.bones.active=data.bones['hand_l']
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(w/'Bound.blend'),compress=True,relative_remap=False)
