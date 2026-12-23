"""Read the already-baked target positions and share the charge action."""
import bpy,json,math
from mathutils import Vector
def add(folder,work,configure):
    shot=next(s for s in bpy.data.scenes if s.name.endswith('· ChargeThrust'))
    scene=bpy.data.scenes.new('13 冲刺 · 右肩近景')
    scene.use_fake_user=True
    for col in shot.collection.children:scene.collection.children.link(col)
    for ob in shot.collection.objects:
        if ob.type!='CAMERA':scene.collection.objects.link(ob)
    configure(scene,True)
    scene.frame_start=shot.frame_start;scene.frame_end=shot.frame_end
    scene.render.resolution_x=1480;scene.render.resolution_y=1140
    for marker in shot.timeline_markers:scene.timeline_markers.new(marker.name,frame=marker.frame)
    camera=shot.camera.copy();camera.data=shot.camera.data.copy()
    camera.animation_data_clear()
    camera.name='Right pauldron • tracked'
    camera.data.ortho_scale=.96
    scene.collection.objects.link(camera);scene.camera=camera
    z=math.radians(10.)
    phi=math.radians(-77.)
    eye=Vector((math.sin(phi)*math.cos(z),-math.cos(phi)*math.cos(z),math.sin(z)))
    camera.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    keys=json.loads((folder/'Attacks/ChargeThrust_keys.json').read_bytes())['arms']['r']
    distance=json.loads((folder/'Attacks/ChargeThrust_path.json').read_bytes())['trajectory_y_cm']
    for f,y in enumerate(distance):
        p=Vector(keys['shoulder_xyz_cm'][f])*.46+Vector(keys['elbow_xyz_cm'][f])*.35+Vector(keys['wrist_xyz_cm'][f])*.19
        camera.location=Vector((p.x,-(p.y+y),p.z+4.))*.01+eye*6.
        camera.keyframe_insert('location',frame=f)
    scene.render.filepath=str(work/'UserRenders/Shoulder/####')
    scene.frame_set(43)
