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

profile=json.loads((a/'Reactions.json').read_text())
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
def build():
    rig['KnockdownImmune']=True;rig['KnockbackImmune']=False
    rig['knockdown_response']=profile['routes']['Knockdown'];rig['forced_launch_response']=profile['routes']['ForcedLaunch']
    scene.name='Drowned Nun | R7 | Fall of the offering'
    scene['description']='Idle and Move from R6. Hit, Stun, Push and Death at 60 fps. Push is in place for the ground sweep.'
    rig['purpose']='R7 | Lord | Hit / explicit Stun / grounded Push / Death. No live knockdown, get-up or airborne branch.'
    spring=rig.pose.bones['spring'];spring.lock_location=(False,False,False)
    for name in ['Idle','Move']:
        activate0=bpy.data.actions['A_DrownedNun_'+name];rig.animation_data.action=activate0
        spring.scale=(1.,1.,1.);spring.location=(0,0,0)
        for prop in ('scale','location'):spring.keyframe_insert(data_path=prop,frame=1,group='spring')
    for label,settings in table.items():
        clip=np.load(a/(label+'.npz'));names=clip['names'].tolist();body=clip['body'];cup=clip['cup'];off=clip['offset']
        action=bpy.data.actions.new('A_DrownedNun_'+label);action.use_fake_user=True
        action['loop']=settings['loop'];action['fps']=60;action['root_motion']=False
        rig.animation_data.action=action;prior={}
        for f in range(len(body)):
            for k,M in zip(names,body[f]):setrot(k,M,f,prior)
            setloc('pelvis',off[f],f);setloc('chalice',cup[f,:,3],f);setrot('chalice',cup[f,:,:3],f,prior)
            r=cup[f,:,:3];tilt=math.acos(max(-1.,min(1.,r[2,2])))
            water=smooth((f-37)/17) if label=='Death' else 0.
            # Project the liquid plane toward level. Drain the reservoir during release.
            v=Vector(r[2].tolist());qq=Vector((0,0,1)).rotation_difference(v)
            rot=Matrix.Identity(3).to_quaternion().slerp(qq,min(1.,.108/max(.001,tilt))*(1-water))
            surge=math.sin(f*math.tau/24)*.005
            setrot('spring',np.array(rot.to_matrix()@Matrix.Rotation(surge,3,'Y')),f,prior)
            setloc('spring',np.array([0.,0.,-min(13.,tilt*94.)-107.*water]),f)
            spring.scale=(max(.0003,1.-water),)*3
            spring.keyframe_insert(data_path='scale',frame=f+1,group='spring')
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points:key.interpolation='LINEAR'
        print(label,'authored',len(body),flush=True)
    # Leave the editable R6 overflow in the master. Valve closes with the reservoir on death.
    for ob in bpy.data.collections['06 | Overflow / author only'].objects:
        if ob.type!='CURVE':continue
        drv=ob.data.driver_add('bevel_depth').driver
        var=drv.variables.new();var.name='fill';var.type='SINGLE_PROP'
        var.targets[0].id=rig;var.targets[0].data_path='pose.bones["spring"].scale[0]'
        drv.expression='0.0021*max(0,fill-0.001)'
    for text in bpy.data.texts:
        if text.name.startswith('R6 |'):
            text.name='R7 | 操作说明'
            body=text.as_string()
            text.clear();text.write('受击 Hit 60帧，眩晕 Stun 192帧，地面击退 Push 84帧，死亡 Death 216帧。动作编辑器选择相应动作，按片长调整结束帧。\\n'.replace('\\n','\n')+
                '击退位移交给角色碰撞胶囊。死亡第 39/60 秒松手，杯子与液面独立。审片特效不进游戏轨。\n'+body)
    sys.path.insert(0,str(Path(__file__).parent))
    import drape
    drape.install()
    activate('Stun')
    focus(rig);bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(a/'DrownedNun_R7.blend'),compress=True,relative_remap=False)
    for k in ['00_Body','01_Fall','02_Habit','03_Mantle']:
        basic(bpy.data.materials['DN5_'+k],Path(os.environ['DN_MASTER'])/'Maps'/k,False)
    bpy.data.collections['06 | Overflow / author only'].hide_render=True
    bpy.data.collections['06 | Overflow / author only'].hide_viewport=True
    bpy.ops.wm.save_as_mainfile(filepath=str(w/'Stage.blend'),compress=True,relative_remap=False)
if __name__=='__main__':build()
