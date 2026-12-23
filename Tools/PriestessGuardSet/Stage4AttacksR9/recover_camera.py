"""A separate recovery shot shares the real PG_Chop action."""
import bpy
from mathutils import Vector
def add(work,configure):
    shot=next(s for s in bpy.data.scenes if s.name.endswith('· Chop'))
    scene=bpy.data.scenes.new('14 下劈 · 收招双肩')
    scene.use_fake_user=True
    for c in shot.collection.children:scene.collection.children.link(c)
    for ob in shot.collection.objects:
        if ob.type!='CAMERA':scene.collection.objects.link(ob)
    configure(scene,True)
    scene.frame_start=40;scene.frame_end=shot.frame_end
    scene.render.resolution_x=1536;scene.render.resolution_y=1200
    for mk in shot.timeline_markers:
        if mk.frame>=40:scene.timeline_markers.new(mk.name,frame=mk.frame)
    cam=shot.camera.copy();cam.data=shot.camera.data.copy()
    cam.animation_data_clear()
    cam.name='Chop • shoulder return'
    scene.collection.objects.link(cam);scene.camera=cam
    cam.data.ortho_scale=1.69
    eye=Vector((-.42,-1.,.17)).normalized()
    cam.location=Vector((-.08,-.34,1.20))+eye*6.
    cam.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(work/'UserRenders/ChopRecovery/####')
    scene.frame_set(58)
