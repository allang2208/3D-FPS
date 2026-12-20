from pathlib import Path
from mathutils import Matrix,Vector
import sys,bpy
W,S,O=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
bpy.ops.wm.open_mainfile(filepath=str(S/'FireLance_R24_Concept.blend'),load_ui=False,use_scripts=False)
sc=bpy.context.scene
cam=sc.camera;camera=cam.data
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for dev in prefs.devices:dev.use=dev.type=='OPTIX'
def camera_view(size,aim,look,wh):
    camera.ortho_scale=size;cam.location=Vector(aim)+Vector(look)*2
    cam.rotation_euler=(-Vector(look)).to_track_quat('-Z','Y').to_euler()
    if abs(look[2])>.99:
        sign=1. if look[2]>0 else -1.
        cam.rotation_euler=Matrix(((0,-sign,0),(1,0,0),(0,0,sign))).to_euler()
    sc.render.resolution_x,sc.render.resolution_y=wh
def image(label,size,aim,look,wh,n=24):
    camera_view(size,aim,look,wh)
    sc.render.filepath=str(O/(label+'.png'));sc.cycles.samples=n+5
    bpy.ops.render.render(write_still=True)
image('R24_B_Top',1.154,(0,-.174,.044),(.00001,0,1),(3024,300),18)
image('R24_B_Base',1.154,(0,-.174,.044),(.00001,0,-1),(3024,300),18)
