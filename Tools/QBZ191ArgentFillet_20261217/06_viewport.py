import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name
art=Path("F:/FPSGAMEData/ArtProduction")/name
review=Path("F:/FPSGAMEData/ArtReviews")/name
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

# Blender's own screen capture, in a dedicated process, never touch an existing window.
import time,traceback
assert Path(bpy.data.filepath).resolve()==(art/'Blend'/'QBZ191_Argent_R3_1.blend').resolve()
def screen():
 win=bpy.context.window_manager.windows[0]
 area=max([a for a in win.screen.areas if a.type=='VIEW_3D'],key=lambda a:a.width*a.height)
 reg=next(a for a in area.regions if a.type=='WINDOW')
 return win,area,reg,area.spaces.active
state=[0]
if '--' in sys.argv:
 factors=sys.argv[sys.argv.index('--')+1:]
else:factors=[]
scalefactor=float(factors[0]) if factors else 1.
# Dedicated process only. No preferences or scene changes are saved.
bpy.context.preferences.view.show_tooltips=False
bpy.context.preferences.use_preferences_save=False
sc=bpy.context.scene
for c in bpy.data.collections:
 if c.name.startswith('STUDIO'):c.hide_viewport=False
pref=bpy.context.preferences.addons['cycles'].preferences
pref.compute_device_type='OPTIX';pref.get_devices()
for dev in pref.devices:dev.use=dev.type=='OPTIX'
sc.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
sc.cycles.preview_samples=16
sc.cycles.use_preview_denoising=True
sc.cycles.preview_denoising_start_sample=4

if 'closeups' in factors:state[0]=12
def run():
 try:
  win,area,reg,v=screen()
  with bpy.context.temp_override(window=win,area=area,region=reg):
   step=state[0];state[0]+=1
   if step in (0,2,4,6,8,10,12,14):
    view=v.region_3d
    key=['04 • Three quarter','01 • Port','02 • Reverse','03 • Deck','05 • Segments','16 • Hero close','13 • Prow L','17 • Lower arc'][step//2]
    camera=bpy.data.objects[key]
    v.lens=50
    view.view_rotation=camera.rotation_euler.to_quaternion();view.view_perspective='ORTHO'
    view.view_distance=scalefactor*[.635,.657,.657,.65,.292,.126,.157,.126][step//2]
    view.view_location=camera.location-camera.rotation_euler.to_quaternion()@Vector((0,0,1.45))
    v.show_region_toolbar=False;v.show_region_ui=False
    v.shading.type='RENDERED';v.shading.use_scene_lights_render=True;v.shading.use_scene_world_render=True
    v.shading.use_scene_lights=True;v.shading.use_scene_world=True
    v.shading.studiolight_rotate_z=1.28;v.shading.studiolight_intensity=2.0;v.shading.studiolight_background_alpha=0.0
    v.overlay.show_overlays=False;v.show_gizmo=False;v.clip_start=.001
    area.tag_redraw()
    print('READY',key,win.width,win.height,flush=True)
    return 15 if step in (0,12) else (10 if step==14 else 6)
   if step in (1,3,5,7,9,11,13,15):
    p=review/'Viewport'/['Blender-Hero.png','Blender-Side.png','Blender-Reverse.png','Blender-Deck.png','Blender-Armour.png','Blender-Focus.png','Blender-ProwL.png','Blender-Under.png'][step//2]
    bpy.ops.screen.screenshot(filepath=str(p))
    print('SCREEN',p,flush=True)
    return .7
   bpy.ops.wm.quit_blender()
 except Exception:
  traceback.print_exc()
  bpy.ops.wm.quit_blender()
 return None
bpy.app.timers.register(run,first_interval=1.5)
