"""Input plates for the three attack takes, using the saved R5 skinned character."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

out=Path(sys.argv[sys.argv.index('--')+1])
out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import render_gaits as studio
studio.set_action('Idle')
studio.camera(fixed=True)
studio.studio()
scene=studio.scene
scene.render.resolution_x=1920
scene.render.resolution_y=1080
scene.render.resolution_percentage=100
scene.cycles.samples=28
scene.view_settings.exposure=-.65
cam=scene.camera
# In Blender this rig faces -Y. Vary only the staging so both paws or the
# horizontal takeoff/landing corridor remain visible throughout each take.
for file,axis,span,cx,cy in [
        ('01_TripleClaw',(-.92,-1.,.235),442,39,98),
        ('02_DoubleSweep',(-.32,-1.,.133),565,17,130),
        ('03_SprintPounce',(-1.,-.168,.125),901,260,99)]:
    direction=Vector(axis).normalized()
    q=(-direction).to_track_quat('-Z','Y')
    cam.rotation_euler=q.to_euler()
    cam.location=q@Vector((cx,cy,1350.))
    cam.data.ortho_scale=span
    scene.render.filepath=str(out/(file+'.png'))
    bpy.ops.render.render(write_still=True)
