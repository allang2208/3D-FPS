"""G18 X13 + MW19 skeletal variants, detached from production packages and balance tables.
Only the project gun geometry changes. Keep the hands, ammunition, skeleton and secondary magazine route.
"""
from pathlib import Path
import sys,bpy,bmesh,json,numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).parent))
from paths import out,LIB,WORK,DEST
output=out('Exchange/Rigs')
host=DEST/'Reference/MW19'
names=json.loads((WORK/'modules.json').read_text())
recipes={}
def begin(tag):
    if tag.startswith('MW19') and (host/'hosts.json').is_file() and tag in json.loads((host/'hosts.json').read_text()):
        src=host/(tag+'.fbx')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(src),use_custom_normals=True,ignore_leaf_bones=False,use_anim=False)
        arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
        ref=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda ob:len(ob.data.vertices))
        slots=json.loads((host/'hosts.json').read_text())[tag]['materials']
        for i,name in enumerate(slots):
            ref.data.materials[i].name=name
        # Retain body morphs and the original cartridge mesh. Keep magazine slot names distinct.
        bodyids=[i for i,s in enumerate(slots)if 'Manny' not in s and 'Bullet' not in s and 'Round' not in s]
        bpy.ops.object.select_all(action='DESELECT');ref.select_set(True)
        bpy.context.view_layer.objects.active=ref
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.select_all(action='DESELECT')
        bm=bmesh.from_edit_mesh(ref.data)
        for f in bm.faces:f.select=f.material_index in bodyids
        bmesh.update_edit_mesh(ref.data)
        bpy.ops.mesh.delete(type='FACE');bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_loose();bpy.ops.mesh.delete(type='VERT');bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.material_slot_remove_unused()
        par=arm.parent
        if par:
            mat,mt=arm.matrix_world.copy(),ref.matrix_world.copy()
            root=par.name
            arm.parent=None;arm.matrix_world=mat;ref.matrix_world=mt
            bpy.data.objects.remove(par,do_unlink=True)
            arm.name=root
        return arm,[ref],src
    if tag in ('Single','Left'):
        src=LIB/'PistolFixes_20261225/Masters'/('G18_Game_R3_'+tag+'.blend')
    else:src=LIB/'G18X13_Hands_R2_20261218'/('G18_V9_R2_'+tag[-1]+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
    sc=bpy.context.scene
    arm=next(o for o in sc.objects if o.type=='ARMATURE')
    arm.animation_data_clear()
    for p in arm.pose.bones:p.matrix_basis=Matrix.Identity(4)
    sc.frame_set(0)
    if tag.startswith('MW19'):
        from mw19 import open_hand
        open_hand(arm,tag[-1])
    for key in ['G18_G18','G18_G18_mag','G18_Reserve']:
        bpy.data.objects.remove(bpy.data.objects[key],do_unlink=True)
    return arm,[o for o in sc.objects if o.type=='MESH'],src

def place(tag):
    arm,remaining,src=begin(tag)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.view_layer.update()
    def joint(n):return arm.matrix_world@arm.data.bones['WPN_'+n].head_local
    origin=joint('root');tip=joint('SOCKET_Muzzle')
    x=(joint('Barrel')-tip).normalized()
    z=(tip-origin-x*(tip-origin).dot(x)).normalized()
    y=z.cross(x).normalized()
    W=Matrix((x,y,z)).transposed().to_4x4()
    W.translation=origin
    # Construct the binding in each skeleton's own reference frame, never a world transform from a different hand.
    with bpy.data.libraries.load(str(WORK/'bindings.blend'),link=False) as (db,dd):dd.objects=list(names)
    extras=list(dd.objects)
    magazine=next(o for o in extras if o['module']=='12_Magazine')
    spare=magazine.copy();spare.data=magazine.data.copy()
    spare.name='P18_Reserve';spare['bone']='X13_MagazineB'
    extras.append(spare)
    matmap={};links=[]
    for ob in extras:
        bpy.context.scene.collection.objects.link(ob)
        bone=ob['bone']
        arm.data.bones[bone]
        ob.data.transform(W)
        ob.parent=arm
        ob.matrix_parent_inverse=arm.matrix_world.inverted()
        ob.matrix_basis=Matrix.Identity(4)
        # The receiver, overlays, optional modules and the magazine pair can be hidden independently.
        slot={'06_Reflex':'M_P18_Optic','10_GripInsets':'M_P18_Grip','13_Sensor':'M_P18_Sensor',
              '12_Magazine':'M_G18_ReserveMagazine' if ob==spare else 'M_G18_Magazine'}.get(ob['module'],'M_P18_Body')
        if 'Glass' in ob.name:slot='M_P18_Glass'
        if slot not in matmap:
            old=bpy.data.materials.get(slot)
            if old:old.name='Source_'+slot
            material=ob.data.materials[0].copy();material.name=slot
            matmap[slot]=material
        ob.data.materials[0]=matmap[slot]
        ob.vertex_groups.clear()
        ob.vertex_groups.new(name=bone).add(list(range(len(ob.data.vertices))),1.,'REPLACE')
        ob.modifiers.new('G18','ARMATURE').object=arm
        links.append([ob.name,bone,slot])
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for ob in remaining+extras+[arm]:ob.select_set(True)
    bpy.context.view_layer.objects.active=arm
    stem='SK_G18_Pulse18_'+tag
    bpy.ops.export_scene.fbx(filepath=str(output/(stem+'.fbx')),axis_forward='-Y',axis_up='Z',add_leaf_bones=False,
        use_selection=True,mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False,
        object_types={'MESH','ARMATURE'},bake_anim=False)
    if tag=='Single':
        # Store the original idle channel mapping so the reserved mag is parked in this file.
        idle=bpy.data.actions['A_G18_idle']
        ad=arm.animation_data_create();ad.action=idle;ad.action_slot=idle.slots[0]
        bpy.context.scene.frame_set(0)
        bpy.ops.wm.save_as_mainfile(filepath=str(DEST/'P18_X13.blend'),compress=True)
    recipes[tag]=dict(source=str(src.relative_to(LIB)),export=stem+'.fbx',modules=links,open_hand_source='PistolFamily_20261217 / raw' if tag.startswith('MW19') and src.suffix=='.blend' else None)
    print(stem,'exported from',src,flush=True)
tags=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for t in tags or ('Single','Left','Dual_r','Dual_l','MW19_r','MW19_l'):
    place(t)
    (output/(t+'.json')).write_text(json.dumps(recipes[t],indent=2))
