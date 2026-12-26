"""Blender 5.1: editable world-space performance, eye and side camera tracks."""
import json
import bpy
from mathutils import Matrix
import numpy as np

import run
from blender_io import bind, curve


def action_for(obj,name):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    slot = action.slots.new("OBJECT",obj.name)
    layer = action.layers.new("Motion")
    bag = layer.strips.new(type="KEYFRAME").channelbags.new(slot)
    bind(obj,action)
    return bag


def channels(bag,path,values):
    for i,channel in enumerate(values.T):
        curve(bag,path,i,channel)


def quaternions(rotations):
    q = np.asarray([tuple(Matrix(r.tolist()).to_quaternion()) for r in rotations])
    q[1:] *= np.cumprod(np.where(np.sum(q[1:]*q[:-1],axis=1)<0,-1.,1.))[:,None]
    return q


def export_attack():
    """Single in-place action. Keep the bind guard outside the FBX time span."""
    from blender_io import save_fbx
    bpy.ops.wm.open_mainfile(filepath=str(run.rig.RIG))
    arm = bpy.data.objects["Armature"]
    scene = bpy.context.scene
    with np.load(run.STRIKE_TAKE) as take:
        q,loc = take["q"],take["loc"]
    scene.frame_start,scene.frame_end = 0,len(q)-1
    scene.render.fps,scene.render.fps_base = 60,1.
    bag = action_for(arm,run.STRIKE)
    for j,pb in enumerate(arm.pose.bones):
        pb.rotation_mode = "QUATERNION"
        channels(bag,pb.path_from_id("rotation_quaternion"),q[:,j])
        if j<2:
            channels(bag,pb.path_from_id("location"),loc if j else loc*0)
    for fc in bag.fcurves:
        fc.keyframe_points.insert(-1,float(fc.data_path.endswith("rotation_quaternion") and fc.array_index==0))
    scene.frame_set(-1)
    run.STRIKE_FBX.parent.mkdir(parents=True,exist_ok=True)
    save_fbx(arm,run.STRIKE_FBX)


def camera(sc,d,arm,lens,name):
    optics = bpy.data.cameras.new(name)
    optics.sensor_fit = "HORIZONTAL"
    optics.lens = optics.sensor_width/(2*np.tan(np.radians(d[lens+"_fov"]*.5)))
    optics.clip_start = 2.5
    optics.clip_end = 20000.
    cam = bpy.data.objects.new(name,optics)
    sc.collection.objects.link(cam)
    cam.parent = arm
    cam.rotation_mode = "QUATERNION"
    bag = action_for(cam,run.TAG+"_"+lens)
    channels(bag,"location",d[lens])
    channels(bag,"rotation_quaternion",quaternions(d[lens+"_cam"]))
    return cam


def write():
    bpy.ops.wm.open_mainfile(filepath=str(run.rig.RIG))
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    with np.load(run.TAKE) as take:
        d = dict(take)
    info = json.loads((run.RECEIPT.parent/"Closeout_V4_J_20261226/inputs/Motion_V4_A_motion.json").read_text(encoding="utf8"))
    arm = bpy.data.objects["Armature"]
    sc.render.fps = 60
    sc.render.fps_base = 1.
    sc.render.resolution_x,sc.render.resolution_y = 1920,1080
    sc.render.resolution_percentage = 100
    sc.frame_start,sc.frame_end = 0,len(d["q"])-2
    bag = action_for(arm,f"A_Belltail_{run.TAG}_Hunt_World")
    # Copy the placement onto the root in its rest basis. The children stay
    # local; the terminal sample is retained one key past the playback range.
    basis = np.array(arm.data.bones[0].matrix_local)
    rot = basis[:3,:3]
    root = d["world"][:,0]
    d["q"][:,0] = quaternions(rot.T@root[:,:,:3]@rot)
    delta = (root@basis[:,3]-basis[:3,3])@rot
    for j,pb in enumerate(arm.pose.bones):
        pb.rotation_mode = "QUATERNION"
        channels(bag,pb.path_from_id("rotation_quaternion"),d["q"][:,j])
        if j in (0,1):
            channels(bag,pb.path_from_id("location"),delta if j==0 else d["loc"])
    sc.timeline_markers.clear()
    for f,(_,label) in info["beats"].items():
        sc.timeline_markers.new(label,frame=int(f))
    for label,f in info["markers"].items():
        sc.timeline_markers.new(label,frame=f)
    camera(sc,d,arm,"eye",run.TAG+"_Player_92")
    sc.camera = camera(sc,d,arm,"side",run.TAG+"_Profile_40")
    aim = bpy.data.objects.new(run.TAG+"_Player_Floor",None)
    sc.collection.objects.link(aim)
    aim.parent = arm
    aim.empty_display_type = "CIRCLE"
    aim.empty_display_size = 42.
    aim.rotation_euler.x = np.pi*.5
    player = np.column_stack([d["player"],np.zeros(len(d["player"]))])
    channels(action_for(aim,run.TAG+"_Sidestep"),"location",player)
    arm.show_in_front = False
    sc.frame_set(0)
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            space = area.spaces.active
            space.clip_end = 20000
            space.region_3d.view_perspective = "CAMERA"
            space.overlay.show_bones = False
            space.shading.color_type = "TEXTURE"
    bpy.ops.wm.save_as_mainfile(filepath=str(run.BLEND),relative_remap=True)
