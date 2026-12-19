from pathlib import Path
import bpy
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
bpy.ops.wm.open_mainfile(filepath=str(out/'Project'/'DE50X_V9_Standard_R8.blend'))
sc=bpy.context.scene
sc.render.use_sequencer=False
print('Embedded audio',[(s.name,bool(s.packed_file)) for s in bpy.data.sounds])
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU';sc.cycles.samples=32
sc.cycles.use_denoising=True;sc.cycles.denoiser='OPTIX'
sc.cycles.max_bounces=3;sc.render.use_persistent_data=True
sc.camera.data.dof.use_dof=False
sc.render.image_settings.file_format='PNG'
sc.camera.data.lens=13.5
for i in [5384,5445,5494,6165,6174]:
    sc.frame_set(i)
    sc.render.filepath=str(out/'Review'/('Blender_%04d.png'%i))
    bpy.ops.render.render(write_still=True)
