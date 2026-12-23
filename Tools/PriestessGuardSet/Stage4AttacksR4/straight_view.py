"""Fixed orthographic views on the forward target axis. Share actions with the main takes."""
import bpy
from mathutils import Vector
def front(configure,work,combat,mark):
    for i,(tag,label) in enumerate([('Thrust','突刺'),('Chop','下劈'),('ChargeThrust','冲刺突刺')],6):
        src=next(s for s in bpy.data.scenes if s.name.endswith('· '+tag))
        sc=bpy.data.scenes.new(f'{i:02d} 正面 · {label}')
        for col in src.collection.children:sc.collection.children.link(col)
        for ob in src.collection.objects:
            if ob.type!='CAMERA':sc.collection.objects.link(ob)
        configure(sc,True)
        cam=src.camera.copy()
        cam.data=src.camera.data.copy()
        cam.animation_data_clear()
        cam.name='Front • '+tag
        cam.data.type='ORTHO'
        cam.data.ortho_scale=2.94 if tag=='Chop' else 2.29
        cam.location=(0.,-14.,1.34 if tag=='Chop' else 1.03)
        cam.rotation_euler=Vector((0.,1.,0.)).to_track_quat('-Z','Y').to_euler()
        sc.collection.objects.link(cam)
        sc.camera=cam
        sc.frame_start=0;sc.frame_end=combat['frames'][tag]
        sc.render.filepath=str(work/'UserRenders'/('Front_'+tag)/'####')
        mark(sc,combat['attacks'][tag])
        sc.frame_set(0)
