"""Capture real Blender 5.1 window with the packed R4 file in its own process."""
from pathlib import Path
import bpy,traceback
from mathutils import Vector
out=Path(bpy.data.filepath).parent.parent/'Review'
stages=iter(['layout','texture','full','macro','end'])
def tick():
    try:
        window=bpy.context.window_manager.windows[0]
        screen=window.screen
        area=max([a for a in screen.areas if a.type=='VIEW_3D'],key=lambda a:a.width)
        sp=area.spaces.active
        region=next(r for r in area.regions if r.type=='WINDOW')
        v=sp.region_3d
        with bpy.context.temp_override(window=window,screen=screen,area=area,region=region):
            key=next(stages)
            def snap(name):bpy.ops.screen.screenshot(filepath=str(out/('Blender_'+name+'.png')))
            if key=='layout':
                sp.overlay.show_overlays=False;sp.show_region_ui=False;sp.clip_start=.0001
                sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO'
                sp.shading.show_cavity=False;sp.shading.show_specular_highlight=False
                v.view_rotation=Vector((-.23,-1,.22)).to_track_quat('Z','Y')
                v.view_location=(0,0,.017);v.view_perspective='ORTHO';v.view_distance=.748
                area.tag_redraw();return 4.
            if key=='texture':
                snap('Workspace')
                sp.shading.type='MATERIAL'
                sp.shading.studio_light='courtyard.exr'
                sp.shading.studiolight_background_alpha=0
                sp.shading.studiolight_intensity=1.12
                area.tag_redraw();return 15.
            if key=='full':
                snap('PBR')
                v.view_distance=.096
                v.view_location=(.109,-.0188,.0427)
                v.view_rotation=Vector((-.20,-1,.13)).to_track_quat('Z','Y')
                area.tag_redraw();return 6.
            if key=='macro':snap('Relief');return .5
            bpy.ops.wm.quit_blender()
    except Exception:
        (out/'CaptureError.txt').write_text(traceback.format_exc(),encoding='utf8')
        bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(tick,first_interval=2.)
