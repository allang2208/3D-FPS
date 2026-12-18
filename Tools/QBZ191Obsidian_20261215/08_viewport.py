import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V3'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V3'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'

# Blender's own screen capture, in a dedicated process, never touch an existing window.
import time,traceback
assert Path(bpy.data.filepath).resolve()==(art/'Blend'/'QBZ191_Obsidian_V3.blend').resolve()
def screen():
 win=bpy.context.window_manager.windows[0]
 area=max([a for a in win.screen.areas if a.type=='VIEW_3D'],key=lambda a:a.width*a.height)
 reg=next(a for a in area.regions if a.type=='WINDOW')
 return win,area,reg,area.spaces.active
state=[0]
def run():
 try:
  win,area,reg,v=screen()
  with bpy.context.temp_override(window=win,area=area,region=reg):
   step=state[0];state[0]+=1
   if step in (0,2,4):
    view=v.region_3d
    key=['04   /   Hero','01   /   L','06   /   Split weave'][step//2]
    camera=bpy.data.objects[key]
    v.lens=50
    view.view_rotation=camera.rotation_euler.to_quaternion();view.view_perspective='ORTHO'
    view.view_distance=(.623 if step==0 else .64) if step<4 else .292
    view.view_location=camera.location-camera.rotation_euler.to_quaternion()@Vector((0,0,1.4))
    v.shading.type='MATERIAL'
    v.shading.use_scene_lights=False;v.shading.use_scene_world=False
    v.shading.studiolight_rotate_z=1.28;v.shading.studiolight_intensity=2.0;v.shading.studiolight_background_alpha=0.0
    v.overlay.show_overlays=False;v.show_gizmo=False;v.clip_start=.001
    area.tag_redraw()
    print('READY',key,win.width,win.height,flush=True)
    return 22 if step==0 else 5
   if step in (1,3,5):
    p=review/['Blender-Hero.png','Blender-Side.png','Blender-Detail.png'][step//2]
    bpy.ops.screen.screenshot(filepath=str(p))
    print('SCREEN',p,flush=True)
    return .7
   bpy.ops.wm.quit_blender()
 except Exception:
  traceback.print_exc()
  bpy.ops.wm.quit_blender()
 return None
bpy.app.timers.register(run,first_interval=1.5)
