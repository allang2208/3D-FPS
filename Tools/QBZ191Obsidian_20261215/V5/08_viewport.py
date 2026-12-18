import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parents[1]
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name/'V5'
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V5'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V5'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

# Blender's own screen capture, in a dedicated process, never touch an existing window.
import time,traceback
assert Path(bpy.data.filepath).resolve()==(art/'Blend'/'QBZ191_Obsidian_V5.blend').resolve()
def screen():
 win=bpy.context.window_manager.windows[0]
 area=max([a for a in win.screen.areas if a.type=='VIEW_3D'],key=lambda a:a.width*a.height)
 reg=next(a for a in area.regions if a.type=='WINDOW')
 return win,area,reg,area.spaces.active
state=[0]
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
sc.cycles.preview_samples=20
sc.cycles.use_preview_denoising=True
sc.cycles.preview_denoising_start_sample=4

def run():
 try:
  win,area,reg,v=screen()
  with bpy.context.temp_override(window=win,area=area,region=reg):
   step=state[0];state[0]+=1
   if step in (0,2,4,6,8,10):
    view=v.region_3d
    key=['04   /   Hero','02   /   R','19   /   Weave study','18   /   Side study','20   /   Resin and brushed metal','21   /   Satin highlight'][step//2]
    camera=bpy.data.objects[key]
    v.lens=50
    view.view_rotation=camera.rotation_euler.to_quaternion();view.view_perspective='ORTHO'
    view.view_distance=[.623,.64,.186,.275,.157,.178][step//2]
    view.view_location=camera.location-camera.rotation_euler.to_quaternion()@Vector((0,0,1.4))
    v.show_region_toolbar=False
    v.shading.type='RENDERED';v.shading.use_scene_lights_render=True;v.shading.use_scene_world_render=True
    v.shading.use_scene_lights=True;v.shading.use_scene_world=True
    v.shading.studiolight_rotate_z=1.28;v.shading.studiolight_intensity=2.0;v.shading.studiolight_background_alpha=0.0
    v.overlay.show_overlays=False;v.show_gizmo=False;v.clip_start=.001
    area.tag_redraw()
    print('READY',key,win.width,win.height,flush=True)
    return 16 if step==0 else 7
   if step in (1,3,5,7,9,11):
    p=review/['Blender-Hero.png','Blender-Side.png','Blender-Detail.png','Blender-Palm.png','Blender-Resin.png','Blender-Inlay.png'][step//2]
    bpy.ops.screen.screenshot(filepath=str(p))
    print('SCREEN',p,flush=True)
    return .7
   bpy.ops.wm.quit_blender()
 except Exception:
  traceback.print_exc()
  bpy.ops.wm.quit_blender()
 return None
bpy.app.timers.register(run,first_interval=1.5)
