"""Isolated interactive Blender window for the two explicitly requested UI captures. No edits to any running session."""
import bpy,sys,time,traceback
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parents[3]/'Work/ASH12EclipseX_20261215_R3'
R=D/'Gallery'
sc=bpy.context.scene
pref=bpy.context.preferences
pref.view.show_splash=False
pref.filepaths.use_auto_save_temporary_files=False
pref.filepaths.save_version=0
prefs=pref.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
prefs.get_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU' if any(d.use for d in prefs.devices) else 'CPU'
sc.cycles.preview_samples=14
sc.cycles.use_preview_denoising=True
screen=bpy.context.window.screen
area=max((a for a in screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height)
sp=area.spaces.active
r=sp.region_3d
win=bpy.context.window
def frame(direction,at,dist):
 r.view_rotation=Vector(direction).to_track_quat('-Z','Y')
 r.view_location=Vector(at)
 r.view_distance=dist
 r.view_perspective='ORTHO'
 sp.clip_start=.002;sp.clip_end=250
 area.tag_redraw()
def snap(name):
 with bpy.context.temp_override(window=win,area=area):
  print('CAPTURE',name,bpy.ops.screen.screenshot(filepath=str(R/(name+'.png'))),flush=True)
def go():
 try:
  if go.i==0:
   sc.objects['Slate • shadow'].hide_set(False)
   sp.overlay.show_overlays=False;sp.shading.type='RENDERED'
   sp.shading.use_scene_lights_render=True;sp.shading.use_scene_world_render=True
   frame((-.38,-1,-.235),(.069,0,-.143),.728)
   go.i+=1;return 13
  if go.i==1:
   snap('Blender_01_Studio')
   frame((-.10,-1,-.105),(-.026,.028,-.091),.322)
   go.i+=1;return 8
  if go.i==2:
   snap('Blender_02_Core')
   frame((.36,-1,-.085),(-.022,.007,-.208),.343)
   go.i+=1;return 8
  if go.i==3:
   snap('Blender_03_Lower')
   frame((-.41,-1,-.168),(.146,.006,-.188),.249)
   go.i+=1;return 7
  if go.i==4:
   snap('Blender_04_Palm')
   frame((-.19,-1,-1.32),(-.079,.002,-.062),.378)
   go.i+=1;return 8
  if go.i==5:
   snap('Blender_05_Crown')
   sp.shading.type='SOLID';sp.shading.color_type='SINGLE';sp.shading.single_color=(.48,.54,.58)
   sp.overlay.show_overlays=True;sp.overlay.show_wireframes=True;sp.overlay.wireframe_threshold=1.;sp.overlay.wireframe_opacity=.34;sp.overlay.show_floor=False;sp.overlay.show_cursor=False;sp.overlay.show_extras=False
   sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False;sp.overlay.show_stats=True
   bpy.ops.object.select_all(action='DESELECT')
   for o in sc.objects:
    if o.type in ('CAMERA','LIGHT') or 'Slate •' in o.name:o.hide_set(True)
   frame((-.47,-1,-.36),(.071,0,-.153),.74)
   go.i+=1;return 3.0
  if go.i==6:snap('Blender_06_Wire')
 except Exception:traceback.print_exc()
 bpy.ops.wm.quit_blender()
 return None
go.i=0
bpy.app.timers.register(go,first_interval=2.)
