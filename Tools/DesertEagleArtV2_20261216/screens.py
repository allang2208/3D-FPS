"""Run in a single temporary Blender UI instance of this file, never attach to another session."""
import bpy,sys,traceback,time
from pathlib import Path
from mathutils import Quaternion,Vector
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
view=out/'Review'
C=bpy.context
s=C.scene
assert Path(bpy.data.filepath).resolve()==(out/'Art/DE50X_V2.blend').resolve()
win=C.window_manager.windows[0]
a=next(ar for ar in win.screen.areas if ar.type=='VIEW_3D')
sp=a.spaces.active
rg=next(r for r in a.regions if r.type=='WINDOW')
rv=sp.region_3d
phase=0
def stage():
    global phase
    try:
        with C.temp_override(window=win,screen=win.screen,area=a,region=rg):
            if phase==0:
                C.preferences.view.show_statusbar_stats=True
                rv.view_location=Vector((.02,0,.032));rv.view_rotation=s.camera.rotation_euler.to_quaternion()
                rv.view_perspective='ORTHO';rv.view_distance=max(1.51,1.03*rg.width/rg.height)*sp.lens/36
                sp.overlay.show_overlays=False;sp.show_gizmo=True
                sp.shading.type='RENDERED';sp.shading.use_scene_world_render=True
                sp.shading.use_scene_lights_render=True
                s.cycles.preview_samples=52;s.cycles.use_preview_denoising=True
                a.tag_redraw()
                phase=1
                return 32.
            if phase==1:
                bpy.ops.screen.screenshot(filepath=str(view/'Blender_Viewport.png'))
                sp.shading.type='SOLID';sp.shading.color_type='SINGLE';sp.shading.single_color=(.44,.49,.55)
                sp.shading.show_cavity=True;sp.shading.light='STUDIO';sp.shading.studio_light='paint.sl'
                sp.overlay.show_overlays=True;sp.overlay.show_cursor=False;sp.overlay.show_floor=False;sp.overlay.show_ortho_grid=False;sp.overlay.show_extras=False
                sp.overlay.show_stats=True;sp.overlay.show_text=True;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
                sp.overlay.show_wireframes=True;sp.overlay.wireframe_threshold=1.;sp.overlay.wireframe_opacity=.41
                rv.view_rotation=Quaternion((1,0,0),1.57079632679);rv.view_location=(0,0,0)
                rv.view_distance=max(1.47,.94*rg.width/rg.height)*sp.lens/36
                a.tag_redraw()
                phase=2
                return 4.
            if phase==2:
                bpy.ops.screen.screenshot(filepath=str(view/'Blender_Wire.png'))
                phase=3
                return 1.
        bpy.ops.wm.quit_blender()
    except Exception:
        traceback.print_exc()
        bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(stage,first_interval=2.)
