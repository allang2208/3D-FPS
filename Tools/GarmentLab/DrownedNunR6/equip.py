"""Put the stone, water, rig and both native animation actions in the R5 character."""
import bpy,os,sys,math,json,numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
w=Path(os.environ['DN_WORK']);a=w/'Author';e=w/'Export'
scene=bpy.context.scene;rig=bpy.data.objects['DN_Rig_R5']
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
def activate(n,t=1):
    rig.animation_data.action=bpy.data.actions['A_DrownedNun_'+n]
    scene.frame_start=1;scene.frame_end=240 if n=='Idle' else 120;scene.frame_set(t)
if __name__=='__main__':
    scene.name='Drowned Nun | The offering';scene.render.fps=60;scene.render.fps_base=1
    if rig.animation_data:
        for fc in list(rig.animation_data.drivers):
            if 'CTRL_' not in fc.data_path:rig.animation_data.drivers.remove(fc)
    for pb in rig.pose.bones:
        for c in list(pb.constraints):
            if not c.name.startswith('Hand |'):pb.constraints.remove(c)
        pb.matrix_basis=Matrix.Identity(4)
    focus(rig);bpy.ops.object.mode_set(mode='EDIT')
    for name,length in [('chalice',.125),('spring',.078)]:
        eb=rig.data.edit_bones.new(name);z=0. if name=='chalice' else .318
        eb.head=(0.,0.,z);eb.tail=(0.,length,z);eb.align_roll(Vector((0,0,1)))
        eb.parent=rig.data.edit_bones['root' if name=='chalice' else 'chalice']
    bpy.ops.object.mode_set(mode='OBJECT')
    for n in ['spring','chalice']:
        rig.data.collections['Accessories'].assign(rig.data.bones[n])
        rig.data.bones[n].color.palette='THEME05'
    col=bpy.data.collections.new('05 | Saint spring');scene.collection.children.link(col)
    def build(n,v,f,m,bone,st=None):
        me=bpy.data.meshes.new(n);ob=bpy.data.objects.new(n,me);col.objects.link(ob)
        me.from_pydata((v*.001).tolist(),[],f.tolist());me.update()
        me.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
        if st is not None:me.uv_layers.new(name='Atlas').data.foreach_set('uv',np.ascontiguousarray(st,dtype='f').ravel())
        me.materials.append(m);ob.parent=rig
        ob.vertex_groups.new(name=bone).add(list(range(len(v))),1.,'REPLACE')
        mod=ob.modifiers.new('Rigid | '+bone,'ARMATURE');mod.object=rig
        return ob
    d=np.load(a/'Carving.npz')
    stone=bpy.data.materials.new('M_DN_Limestone');stone.use_nodes=True
    basic(stone,w/'Maps')
    ob=build('DN6_IrisChalice',d['v'],d['q'],stone,'chalice',d['uv'])
    m=bpy.data.materials.new('M_DN_Spring');m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(.036,.166,.158,1);b.inputs['Roughness'].default_value=.115
    b.inputs['Metallic'].default_value=.23;b.inputs['IOR'].default_value=1.333
    b.inputs['Transmission Weight'].default_value=.42
    b.inputs['Coat Weight'].default_value=.48
    b.inputs['Emission Color'].default_value=(.032,.306,.272,1.);b.inputs['Emission Strength'].default_value=.13
    t=np.linspace(-math.pi,math.pi,144,endpoint=False)[None,:];r=np.linspace(.002,1,18)[:,None]
    channels=np.maximum.reduce([np.exp(-((t-ang)/.051)**4) for ang in np.deg2rad([-36.,12.,61.])])
    rr=(r*148.+channels*r**6*17.)/np.cos((t+math.pi/8)%(math.pi/4)-math.pi/8)
    z=317.7+.48*np.sin(rr*.41+.7*np.cos(6*t))+.38*np.sin(t*4+rr*.085)+1.27*r**17
    pos=np.stack([rr*np.sin(t),-rr*np.cos(t),z],-1).reshape(-1,3)
    i=np.arange(17*144);j=i//144*144+(i+1)%144
    face=np.stack([i,i+144,j+144,j],-1)
    water=build('DN6_Spring',pos,face,m,'spring',pos[face,:2]/345.+.5)
    focus(rig);rig.animation_data_create()
    for n in ['Idle','Move']:
        clip=np.load(a/(n+'.npz'));names=clip['names'].tolist();body=clip['body'];cup=clip['cup'];off=clip['offset']
        action=bpy.data.actions.new('A_DrownedNun_'+n);action.use_fake_user=True
        rig.animation_data.action=action
        count=len(body);prev={}
        def rot(k,M):
            pb=rig.pose.bones[k];pb.rotation_mode='QUATERNION'
            q=Matrix(M.tolist()).to_quaternion()
            if k in prev and prev[k].dot(q)<0.:q.negate()
            prev[k]=q.copy();pb.rotation_quaternion=q
            pb.keyframe_insert(data_path='rotation_quaternion',frame=f+1,group=k)
        def loc(k,v):
            pb=rig.pose.bones[k]
            pb.location=rig.data.bones[k].matrix_local.to_3x3().inverted()@Vector(v)*.001
            pb.keyframe_insert(data_path='location',frame=f+1,group=k)
        for f in range(count+1):
            j=f%count
            for k,M in zip(names,body[j]):rot(k,M)
            loc('pelvis',off[j]);loc('chalice',cup[j,:,3]);rot('chalice',cup[j,:,:3])
            # Free surface tends toward world level but retains heading.
            t=j/count*math.tau
            spin=Matrix(cup[j,:,:3].tolist()).to_euler('XYZ').z
            m0=Matrix.Rotation(spin,3,'Z')@Matrix.Rotation(.005*math.sin(t*2-.4),3,'X')
            rot('spring',cup[j,:,:3].T@np.array(m0))
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points:key.interpolation='LINEAR'
        print(n,count,flush=True)
    activate('Idle')
    rig['purpose']='R6 | Baked support, individual FK + additive finger controls. Grasp in chalice coordinates.'
    rig.show_in_front=False
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.overlay.show_overlays=False
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(a/'DN_Chalice_R6.blend'),compress=True,relative_remap=False)
    for k in ['00_Body','01_Fall','02_Habit','03_Mantle']:
        basic(bpy.data.materials['DN5_'+k],Path(os.environ['DN_MASTER'])/'Maps'/k,False)
    bpy.ops.wm.save_as_mainfile(filepath=str(w/'Stage.blend'),compress=True,relative_remap=False)
