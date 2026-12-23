"""Blender-only R5 mesh contacts and editable NLA presentation."""
import bpy,math
import numpy as np
from mathutils import Vector
def prepare_all(old,pg,shop):
    def prepare(lod,group):
        old(lod,group)
        obj=next(o for o in group.objects if o.name.startswith('SK_PG_Gauntlets_Jason'))
        data=shop.read(pg.OUT/'Authored'/('Gauntlets'+(f'_LOD{lod}' if lod else '')+'.json.gz'))
        pts=(np.asarray(data['positions'])/pg.CS).astype('f')
        obj.data.vertices.foreach_set('co',pts.ravel())
        obj.data.update()
        normal=np.asarray(data['normals'])[:,::-1]*np.sign(pg.CS)
        obj.data.normals_split_custom_set(normal.reshape(-1,3).tolist())
        obj['registration']='R5 opposed hand contact fit'
    return prepare

def presentation(main,hero,stage,lod,configure,folder,frames):
    for label,plan in [('00 连播 · Review', [('Idle',1),('IdleToWalk',1),('Walk',2),('WalkToRun',1),
        ('Run',3),('RunToWalk',1),('Walk',1),('WalkToIdle',1),('Hit',1),('StunIn',1),('Stun',1),
        ('StunOut',1),('Knockdown',1),('GetUp',1),('Idle',1)]),
        ('08 死亡 · Death',[('Knockdown',1)])]:
        scene=bpy.data.scenes.new(label)
        scene.collection.children.link(stage)
        if hero.parent:scene.collection.objects.link(hero.parent)
        arm=hero.copy();arm.name='SK_Jason_'+label.split()[-1]
        scene.collection.objects.link(arm)
        arm.animation_data_clear()
        for src in lod.objects:
            obj=src.copy()
            if obj.parent==hero:obj.parent=arm
            for mod in obj.modifiers:
                if mod.type=='ARMATURE':mod.object=arm
            scene.collection.objects.link(obj)
        death=label.startswith('08')
        if death:
            orig=next(s for s in bpy.data.scenes if s.name.endswith('· Knockdown'))
            scene.collection.objects.link(orig.camera);scene.camera=orig.camera
        else:
            cam=main.camera.copy();cam.data=main.camera.data.copy()
            scene.collection.objects.link(cam);scene.camera=cam
            back=Vector((.55,-.81,.31)).normalized()
            cam.rotation_euler=(-back).to_track_quat('-Z','Y').to_euler()
            cam.location=Vector((0.,.25,.87))+7.*back
            cam.data.ortho_scale=2.92
        configure(scene,True)
        track=arm.animation_data_create().nla_tracks.new()
        track.name='Guard 60Hz'
        f=0
        for tag,count in plan:
            act=bpy.data.actions['PG_'+tag]
            strip=track.strips.new(tag,f,act)
            strip.action_slot=act.slots[0]
            strip.action_frame_start=0
            strip.action_frame_end=frames[tag]
            strip.repeat=count
            strip.frame_start=f;strip.frame_end=f+frames[tag]*count
            strip.extrapolation='HOLD_FORWARD'
            scene.timeline_markers.new(tag,frame=f)
            f+=frames[tag]*count
        if death:
            scene.timeline_markers.new('Hold last pose',frame=f)
            f+=90
        scene.frame_start=0;scene.frame_end=f
        scene.render.filepath=str(folder/'UserRenders'/('Death' if death else 'Review')/'####')
        vl=scene.view_layers[0];vl.update();vl.objects.active=arm
        arm.select_set(True,view_layer=vl);scene.frame_set(0)
        print('R5',label,f,flush=True)
    for sc in bpy.data.scenes:
        if sc.name[3:].split(' · ')[-1] in ('IdleToWalk','WalkToIdle','WalkToRun','RunToWalk','StunIn','StunOut','HitToStun','StunToDown'):
            sc.name=f'{int(sc.name[:2])+1:02d}'+sc.name[2:]
