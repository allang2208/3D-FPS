from pathlib import Path
import bpy, json,sys,numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import studio as st
from studio import master,work,args,labels
def pbr(label):
    mat=bpy.data.materials.new('AP  /  '+label);mat.use_nodes=True
    tree=mat.node_tree;nodes=tree.nodes;link=tree.links.new
    pr=nodes.get('Principled BSDF');pr.location=(135,180)
    nodes.get('Material Output').location=(536,202)
    def sample(q,y):
        tex=nodes.new('ShaderNodeTexImage');tex.label=label+'   /   '+q
        tex.image=bpy.data.images.load(str(master/'Textures'/label/('AP_'+label+'_'+q+'_4K.png')))
        if q!='BaseColor':tex.image.colorspace_settings.name='Non-Color'
        tex.location=(-960,y)
        return tex
    bc=sample('BaseColor',625);orm=sample('ORM',205);norm=sample('NormalGL',-244);coat=sample('Coat',-690)
    split=nodes.new('ShaderNodeSeparateColor');split.location=(-541,120)
    link(orm.outputs['Color'],split.inputs['Color']);split.label='AO    |    Roughness    |    Metal'
    mult=nodes.new('ShaderNodeMixRGB');mult.blend_type='MULTIPLY';mult.inputs[0].default_value=.43
    mult.location=(-265,488);mult.label='Contact shadow'
    link(bc.outputs[0],mult.inputs[1]);link(split.outputs[0],mult.inputs[2]);link(mult.outputs[0],pr.inputs['Base Color'])
    link(split.outputs[1],pr.inputs['Roughness']);link(split.outputs[2],pr.inputs['Metallic'])
    normal=nodes.new('ShaderNodeNormalMap');normal.location=(-506,-289);normal.uv_map='UV0'
    normal.inputs['Strength'].default_value={'Walnut':.76,'Bluing':.55,'Chase':.51}[label]
    link(norm.outputs[0],normal.inputs['Color']);link(normal.outputs[0],pr.inputs['Normal'])
    link(coat.outputs[0],pr.inputs['Coat Weight'])
    pr.inputs['Coat Roughness'].default_value=.207 if label=='Walnut' else .16
    pr.inputs['Coat IOR'].default_value=1.47
    pr.inputs['IOR'].default_value=1.48
    nodes.active=bc
    mat.diffuse_color={'Walnut':(.26,.075,.02,1),'Bluing':(.035,.08,.15,1),'Chase':(.61,.50,.30,1)}[label]
    return mat
def rig_scene():
    scene=bpy.context.scene
    info=json.loads((master/'Rig.json').read_text())
    arm=bpy.data.armatures.new('AP • Motion sockets')
    rig=bpy.data.objects.new('AP • Motion rig',arm)
    scene.collection.children[0].objects.link(rig)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    points=info['points']
    for k,pt in points.items():
        b=arm.edit_bones.new(k);b.head=pt;b.tail=Vector(pt)+Vector((0,.011,0))
    parents={'tag_sling':'WPN_root','j_barrel':'tag_sling','tag_barrel_attach':'j_barrel',
      'tag_guard_attach':'tag_barrel_attach','tag_grip_attach':'tag_guard_attach',
      'j_ejectorbottom':'j_barrel','j_ejectortop':'j_barrel',
      'WPN_Trigger':'tag_sling','j_trigger':'WPN_Trigger','tag_trigger_hide':'j_trigger',
      'WPN_SOCKET_Muzzle':'tag_barrel_attach','MuzzleLower':'tag_barrel_attach','WPN_SOCKET_Eject':'j_ejectortop',
      'WPN_RearSight':'tag_barrel_attach','WPN_FrontSight':'tag_barrel_attach','AimGuide':'WPN_FrontSight',
      'j_ammo_01':'j_barrel','j_ammo_02':'j_barrel','WPN_Shell':'j_ammo_01'}
    for k in points:
        if k=='WPN_root':continue
        arm.edit_bones[k].parent=arm.edit_bones[parents.get(k,'tag_sling')]
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.display_type='STICK';rig.show_in_front=False
    for ob in list(scene.objects):
        if 'joint' not in ob:continue
        ob.parent=rig
        vg=ob.vertex_groups.new(name=ob['joint'])
        vg.add(list(range(len(ob.data.vertices))),1.,'REPLACE')
        m=ob.modifiers.new('Rigid bone follower','ARMATURE');m.object=rig
    rig["motion_profiles"]="MW22 Charlie725 / MW19 sh_725. See Rig.json."
    rig['WPN_hand_off']='M870 + Super90 • WPN_Trigger registration profiles in Rig.json'
    rig['source_scale']=info['art_scale']
    rig['registration']=json.dumps(info['hosts'])
    text=bpy.data.texts.new('AP_mount.py')
    text.write((Path(__file__).parent/'mount.py').read_text(encoding='utf8'))
    rig.select_set(False)
    return rig
def main():
    st.setup();scene=bpy.context.scene
    provisional='draft' in args
    if provisional:st.preview()
    for i,label in enumerate(labels):
        if provisional and not (master/'Textures'/label/('AP_'+label+'_NormalGL_4K.png')).is_file():continue
        mat=pbr(label)
        for ob in scene.objects:
            if ob.get('sheet',-1)==i:
                ob.data.materials.clear();ob.data.materials.append(mat)
    rig=rig_scene()
    st.camera('Hero',3840);st.devices();scene.cycles.samples=36
    if provisional:
        for v in args[1:]:st.render(v,1700,9,'PBR_')
        return
    from levels import build
    build(rig)
    for ob in bpy.data.images:
        if ob.source=='FILE' and ob.filepath and not ob.packed_file:
            ob.pack()
            ob.filepath='//Textures/'+Path(ob.filepath).parent.name+'/'+Path(ob.filepath).name
    scene.render.filepath='//AP_Hero.png'
    scene.render.image_settings.color_mode='RGB'
    bpy.ops.wm.save_as_mainfile(filepath=str(master/'AutumnPheasant.blend'),compress=True,relative_remap=False)
if __name__=='__main__':main()
