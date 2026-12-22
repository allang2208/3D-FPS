import bpy,os,sys,math,json,numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
w=Path(os.environ['DN_WORK']);a=w/'Author';e=w/'Export'
scene=bpy.context.scene;rig=bpy.data.objects['DN_Rig_R6']
prefs=bpy.context.preferences.filepaths;prefs.save_version=0
if hasattr(prefs,'file_preview_type'):prefs.file_preview_type='NONE'
def focus(ob):
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
def basic(mat,folder,pack=True):
    nt=mat.node_tree;nt.animation_data_clear();nt.nodes.clear()
    def node(typ,x,y):
        n=nt.nodes.new(typ);n.location=(x,y);return n
    def tex(tag,y):
        n=node('ShaderNodeTexImage',-837,y)
        im=bpy.data.images.load(str(folder/(tag+'.png')),check_existing=False)
        if tag!='BaseColor':im.colorspace_settings.name='Non-Color'
        if pack:
            im.pack();im.filepath_raw='//../Maps/'+tag+'.png'
        n.image=im;n.label=tag;return n
    l=nt.links.new;bs=node('ShaderNodeBsdfPrincipled',64,310)
    l(bs.outputs[0],node('ShaderNodeOutputMaterial',461,300).inputs[0])
    color=tex('BaseColor',340);l(color.outputs[0],bs.inputs['Base Color'])
    n=node('ShaderNodeNormalMap',-434,-49)
    l(tex('NormalGL',-48).outputs[0],n.inputs['Color']);l(n.outputs[0],bs.inputs['Normal'])
    orm=node('ShaderNodeSeparateColor',-450,-375)
    l(tex('ORM',-387).outputs[0],orm.inputs[0])
    l(orm.outputs[1],bs.inputs['Roughness']);l(orm.outputs[2],bs.inputs['Metallic'])
    g=node('ShaderNodeGroup',-126,-511);g.node_tree=bpy.data.node_groups['glTF Material Output']
    l(orm.outputs[0],g.inputs['Occlusion'])
    nt.nodes.active=color

profile=json.loads((a/'Attacks.json').read_text(encoding='utf8'))
table=profile['motion_table']
def activate(n,t=1):
    anim=rig.animation_data
    action=bpy.data.actions['A_DrownedNun_'+n]
    if anim.action!=action:anim.action=action
    scene.frame_start=1;scene.frame_end=table[n]['length'];scene.frame_set(t)
def setrot(k,M,f,prev):
    pb=rig.pose.bones[k];pb.rotation_mode='QUATERNION'
    q=Matrix(M.tolist()).to_quaternion()
    if k in prev and prev[k].dot(q)<0:q.negate()
    prev[k]=q.copy();pb.rotation_quaternion=q
    pb.keyframe_insert(data_path='rotation_quaternion',frame=f+1,group=k)
def setloc(k,v,f):
    pb=rig.pose.bones[k]
    pb.location=rig.data.bones[k].matrix_local.to_3x3().inverted()@Vector(v)*.001
    pb.keyframe_insert(data_path='location',frame=f+1,group=k)
def smooth(t):
    u=min(1.,max(0.,t));return u*u*(3.-2.*u)

def control(idblock,channel,expr):
    drv=idblock.driver_add(channel).driver
    v=drv.variables.new();v.name='clip';v.type='SINGLE_PROP'
    v.targets[0].id=rig;v.targets[0].data_path='["DN_Water"]'
    drv.expression=expr
def build():
    scene.name='Drowned Nun | R9 | Chalice rites'
    scene['description']='60 Hz. Drive, Crescent and Votive. Previous six actions retained.'
    rig['purpose']='R9 | T3 | shared chalice, opposing palms, physical drape and water.'
    rig['DN_Water']=0.
    for n in ['Idle','Move','Hit','Stun','Push','Death']:
        rig.animation_data.action=bpy.data.actions['A_DrownedNun_'+n]
        rig['DN_Water']=0.;rig.keyframe_insert(data_path='["DN_Water"]',frame=1)
    for ob in bpy.data.collections['06 | Overflow / author only'].objects:
        if ob.type=='CURVE':
            control(ob,'hide_render','clip>0.5');control(ob,'hide_viewport','clip>0.5')
    for index,(label,settings) in enumerate(table.items()):
        clip=np.load(a/(label+'.npz'));names=clip['names'].tolist();body=clip['body'];cup=clip['cup'];off=clip['offset']
        action=bpy.data.actions.new('A_DrownedNun_'+label);action.use_fake_user=True
        action['loop']=False;action['fps']=60;action['root_motion']=False;action['ContactFrames']=json.dumps(settings['contacts'])
        for stamp,title in settings['stages']:action.pose_markers.new(title).frame=stamp+1
        rig.animation_data.action=action;prior={}
        rig['DN_Water']=float(index+1);rig.keyframe_insert(data_path='["DN_Water"]',frame=1)
        water=clip['water'];planes=clip['water_R']
        for f in range(len(body)):
            for k,M in zip(names,body[f]):setrot(k,M,f,prior)
            setloc('pelvis',off[f],f);setloc('chalice',cup[f,:,3],f);setrot('chalice',cup[f,:,:3],f,prior)
            depth,scale,amp=water[f]
            setrot('spring',planes[f],f,prior);setloc('spring',np.array([0.,0.,-depth]),f)
            pb=rig.pose.bones['spring'];pb.scale=(scale,scale,1.+min(.65,amp))
            pb.keyframe_insert(data_path='scale',frame=f+1,group='spring')
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points:key.interpolation='LINEAR'
        print(label,'authored',len(body),flush=True)
    readme=bpy.data.texts.new('R9 | 三式')
    readme.write('选择 DN_Rig_R6，在动作编辑器切换 A_DrownedNun_Drive（1–96）、Crescent（1–144）与 Votive（1–240）。R9 横扫弧线 176°，涌泉九处相连，最远中心 7 米。动作标记记录起手、发力和回收。杯内液面随 spring 骨运动。第 07 集合为三招的外部水效，切换动作时同步显示。')
    activate('Votive');focus(rig);bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(w/'Native.blend'),compress=True,relative_remap=False)
    for k in ['00_Body','01_Fall','02_Habit','03_Mantle']:
        basic(bpy.data.materials['DN5_'+k],Path(os.environ['DN_MASTER'])/'Maps'/k,False)
    bpy.ops.wm.save_as_mainfile(filepath=str(w/'Game.blend'),compress=True,relative_remap=False)
if __name__=='__main__':build()
