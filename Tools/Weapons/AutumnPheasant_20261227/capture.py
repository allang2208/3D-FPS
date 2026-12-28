"""Capture the actual Blender window from an isolated, disposable process."""
import bpy,sys,json,traceback
from pathlib import Path
from mathutils import Vector
out=Path(bpy.data.filepath).parent.parent/'Review'
steps=iter(['setup','overview','detail','view','exit'])
def tick():
    try:
        w=bpy.context.window_manager.windows[0]
        sc=w.screen;area=max([a for a in sc.areas if a.type=='VIEW_3D'],key=lambda a:a.width)
        sp=area.spaces.active;region=next(r for r in area.regions if r.type=='WINDOW')
        with bpy.context.temp_override(window=w,screen=sc,area=area,region=region):
            s=next(steps)
            if s=='setup':
                sp.overlay.show_overlays=False
                sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO'
                sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH'
                sp.shading.show_specular_highlight=True
                sp.show_region_ui=False;sp.clip_start=.0001
                v=sp.region_3d;v.view_rotation=Vector((-.24,-1,.20)).to_track_quat('Z','Y')
                v.view_location=(0,0,.017);v.view_perspective='ORTHO'
                v.view_distance=.77
                area.tag_redraw();return 4.
            if s=='overview':
                bpy.ops.screen.screenshot(filepath=str(out/'Blender_Workspace.png'))
                sp.shading.color_type='SINGLE';sp.shading.single_color=(.54,.52,.46)
                sp.shading.light='MATCAP';sp.shading.studio_light='basic_side.exr'
                v=sp.region_3d;v.view_location=(.115,-.013,.041);v.view_distance=.128
                v.view_rotation=Vector((-.39,-1,.28)).to_track_quat('Z','Y')
                area.tag_redraw();return 2.
            if s=='detail':
                bpy.ops.screen.screenshot(filepath=str(out/'Blender_Relief.png'))
                sp.shading.type='MATERIAL';sp.shading.studio_light='studio.exr'
                sp.shading.studiolight_background_alpha=0
                v=sp.region_3d;v.view_distance=.77;v.view_location=(0,0,.019)
                v.view_rotation=Vector((-.18,-1,.29)).to_track_quat('Z','Y')
                area.tag_redraw();return 9.
            if s=='view':bpy.ops.screen.screenshot(filepath=str(out/'Blender_PBR.png'));return .5
            if s=='exit':
                bpy.ops.wm.quit_blender();return None
    except Exception:
        (out/'CaptureError.txt').write_text(traceback.format_exc(),encoding='utf8')
        bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(tick,first_interval=2.)
