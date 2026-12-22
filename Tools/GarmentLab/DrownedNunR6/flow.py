"""Editable secondary streams. Rim markers stay on chalice, jet curves retain world gravity."""
from pathlib import Path
from mathutils import Vector,Matrix
import bpy,os,math
from math import sin,cos,pi
w=Path(os.environ['DN_WORK']);rig=bpy.data.objects['DN_Rig_R5']
sc=bpy.context.scene;sc.frame_set(1)
prefs=bpy.context.preferences.filepaths;prefs.save_version=0
if hasattr(prefs,'file_preview_type'):prefs.file_preview_type='NONE'
c=bpy.data.collections.new('06 | Overflow / author only');sc.collection.children.link(c)
mat=bpy.data.materials.new('M_DN_Overflow');mat.use_nodes=True
bs=mat.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.518,.665,.67,1)
bs.inputs['Transmission Weight'].default_value=.68;bs.inputs['Roughness'].default_value=.078
bs.inputs['IOR'].default_value=1.333;bs.inputs['Metallic'].default_value=.23
for j,theta in enumerate([math.radians(q) for q in (-36.,12.,61.)]):
    marker=bpy.data.objects.new('Spillway %d'%(j+1),None);c.objects.link(marker)
    marker.parent=rig;marker.parent_type='BONE';marker.parent_bone='chalice'
    marker.empty_display_size=.008;marker.empty_display_type='PLAIN_AXES'
    r=.159/cos((theta+pi/8)%(pi/4)-pi/8)
    marker.location=(r*sin(theta),-r*cos(theta)-.125,.3175)
    data=bpy.data.curves.new('Silk stream '+str(j+1),'CURVE');data.dimensions='3D';data.resolution_u=1
    data.bevel_depth=.0021;data.bevel_resolution=2
    poly=data.splines.new('POLY');poly.points.add(104)
    ob=bpy.data.objects.new(data.name,data);c.objects.link(ob);data.materials.append(mat)
    copy=ob.constraints.new('COPY_LOCATION');copy.target=marker
    for i,p in enumerate(poly.points):
        t=i/104.;tm=.55*t
        reach=(.071*(1-math.exp(-tm*47)) if j==0 else .039*(1-math.exp(-tm*29)))+.061*tm
        for k in range(0,61,3):
            wave=sin(2*pi*(k/60.*4.-tm*4)+j*2.31)
            p.co=(sin(theta)*reach+t*(.0026*wave+.003*sin(34*tm-2*pi*k/12+j)),
                  -cos(theta)*reach+t*.0021*sin(14*tm-2*pi*k/15+j),-4.905*tm*tm,1.)
            p.radius=(2.1*math.exp(-t*13)+.54+.29*wave+.65*sin(4.*wave+tm*61)**6)*(1.-.23*t)
            p.keyframe_insert('co',frame=k+1);p.keyframe_insert('radius',frame=k+1)
    for layer in data.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    fc.modifiers.new(type='CYCLES')
                    for key in fc.keyframe_points:key.interpolation='LINEAR'
sc.frame_set(1)
rig.name='DN_Rig_R6'
sc['description']='R6. Idle frames 1-240, Move 1-120. Action Editor. Alternate FK finger controls additive.'
for item in bpy.data.texts:
    if item.name.startswith('R5 |'):
        item.name='R6 | 操作说明'
        old=item.as_string().replace('DN_Rig_R5','DN_Rig_R6').replace('未创建水盆、动作、UE 资产或运行时物理。','尚未接入 UE。')
        item.clear();item.write('石杯 R6 · 动作编辑器选择 A_DrownedNun_Idle（1–240）或 A_DrownedNun_Move（1–120）。\\n'.replace('\\n','\n')+
        '骨骼 chalice 负责杯体，spring 负责液面，06 集合为可关闭的溢水曲线。切换动作时一并调整播放范围。\n'+old)
bpy.ops.wm.save_as_mainfile(filepath=str(w/'Author/DrownedNun_R6.blend'),compress=True,relative_remap=False)
