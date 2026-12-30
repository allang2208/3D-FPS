"""Render the saved R1 character at a shared scale, preserving the action timing.

Run in Blender background mode with the published .blend and -- <frame-root> <gif-root> <ffmpeg>.
No changes are written to the Blender project.
"""
import sys
from pathlib import Path
import subprocess

import bpy
from mathutils import Vector
import numpy as np

scene = bpy.context.scene
arm = bpy.data.objects["Armature"]
bear = bpy.data.objects["GrizzlyBear_Master"]
clips = {"Idle": 120, "Walk": 60, "Run": 36}
width, height = 960, 640


def set_action(name):
    action = bpy.data.actions["A_WL_GrizzlyBear_" + name]
    arm.animation_data.action = action
    arm.animation_data.action_slot = action.slots[0]
    scene.frame_start = 0
    scene.frame_end = clips[name]-1
    scene.frame_set(0)


def camera(fixed=False):
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.clip_end = 8000
    direction = Vector((-1., -.51, .191)).normalized()
    rot = (-direction).to_track_quat('-Z', 'Y')
    cam.rotation_euler = rot.to_euler()
    if fixed:
        # Original R1 union of all posed bounds, in cm. Keep identical framing
        # during rig iterations to make changes in the silhouette comparable.
        cam.location = rot @ Vector((5.759705,69.14858,950.))
        cam.data.ortho_scale = 295.2472229
        return
    # Size the shot once for the union of all poses, including fully extended paws.
    basis = np.asarray(rot.to_matrix(), dtype=np.float32)
    low, high = np.ones(2)*np.inf, np.ones(2)*-np.inf
    for name, frames in clips.items():
        set_action(name)
        for index in range(0,frames,2):
            scene.frame_set(index)
            obj = bear.evaluated_get(bpy.context.evaluated_depsgraph_get())
            xyz = np.empty((len(obj.data.vertices),3),dtype=np.float32)
            obj.data.vertices.foreach_get('co',xyz.ravel())
            projection = xyz @ basis[:,:2]
            low = np.minimum(low,projection.min(0))
            high = np.maximum(high,projection.max(0))
    center = (low+high)*.5
    cam.location = rot @ Vector((center[0],center[1]-1.5,950.))
    cam.data.ortho_scale = float(max((high-low)*[1.15,1.18*width/height]))
    print('Framing',low,high,cam.data.ortho_scale,flush=True)


def area(name, xyz, power, radius, rgb):
    lamp = bpy.data.lights.new(name,'AREA')
    lamp.shape='DISK'
    lamp.energy=power*10000
    lamp.size=radius
    lamp.color=rgb
    ob=bpy.data.objects.new(name,lamp)
    scene.collection.objects.link(ob)
    ob.location=xyz
    ob.rotation_euler=(Vector((0,0,75))-ob.location).to_track_quat('-Z','Y').to_euler()


def studio():
    world = bpy.data.worlds.new("Neutral studio")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs[0].default_value=(.45,.52,.62,1.)
    world.node_tree.nodes.get("Background").inputs[1].default_value=.55
    scene.world=world
    bpy.ops.mesh.primitive_plane_add(size=12000, location=(0,0,0))
    ground=bpy.context.object
    mat = bpy.data.materials.new("Slate floor")
    mat.use_nodes=True
    s = mat.node_tree.nodes.get("Principled BSDF")
    s.inputs["Base Color"].default_value=(.205,.25,.292,1.)
    s.inputs["Roughness"].default_value=.86
    ground.data.materials.append(mat)
    area('Large warm key',(-275,-325,410),735,310,(1.,.88,.73))
    area('Fill',(-235,215,230),285,325,(.72,.84,1.))
    area('Coat rim',(210,50,310),810,215,(1.,.93,.82))
    area('Muzzle',(35,-360,160),155,175,(1.,.96,.92))
    scene.render.engine='CYCLES'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX','CUDA'):
        try:
            prefs.compute_device_type=backend
            prefs.refresh_devices()
            gpus=[d for d in prefs.devices if d.type==backend]
            if gpus:
                for d in prefs.devices:
                    d.use=(d.type==backend)
                scene.cycles.device='GPU'
                print('Render device',backend,gpus[0].name,flush=True)
                break
        except TypeError:
            continue
    scene.cycles.samples=20
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=1
    scene.cycles.glossy_bounces=1
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.045
    scene.render.use_persistent_data=True
    scene.render.use_motion_blur=False
    scene.render.resolution_percentage=100
    scene.render.resolution_x=width
    scene.render.resolution_y=height
    scene.render.film_transparent=False
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.compression=12
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.28


def encode(name, directory, small=False):
    # A single palette for each loop avoids colour pumping on the static backdrop.
    path = dest / ('GrizzlyBear_'+name+('_600' if small else '')+'.gif')
    scale = 'scale=600:400:flags=lanczos,' if small else ''
    command=[str(ffmpeg),'-nostdin','-hide_banner','-loglevel','error','-y',
             '-framerate','30','-i',str(directory/'%03d.png'),
             '-filter_complex','[0:v]'+scale+'split[a][b];[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle',
             '-threads','4','-loop','0','-final_delay','3',str(path)]
    subprocess.run(command,check=True)
    print('GIF',name,path.stat().st_size,flush=True)


if __name__ == '__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    work, dest, ffmpeg=map(Path,args[:3])
    dest.mkdir(parents=True,exist_ok=True)
    camera(fixed='--fixed' in args)
    studio()
    for name,frames in clips.items():
        if '--run-only' in args and name!='Run':
            continue
        directory=work/name
        directory.mkdir(exist_ok=True,parents=True)
        set_action(name)
        for i in range(0,frames,2):
            scene.frame_set(i)
            scene.render.filepath=str(directory/f'{i//2:03d}.png')
            bpy.ops.render.render(write_still=True)
        encode(name,directory)
        encode(name,directory,small=True)
