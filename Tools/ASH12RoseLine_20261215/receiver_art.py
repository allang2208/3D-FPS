"""Production workbench icon pass. Catalog art is generated separately by the UE commandlet."""
from pathlib import Path
import sys,importlib.util
root=Path(__file__).resolve().parents[2]
out=root/'Work/ASH12RoseLine_UE_20261215'
if '--frame' in sys.argv:
    # Use the project's standard legendary plate builder on the Cycles output.
    source=root/'Tools/HK416HeavyHydraulic_20261214/step4_render_gunsmith_icon.py'
    spec=importlib.util.spec_from_file_location('plate',source)
    plate=importlib.util.module_from_spec(spec);spec.loader.exec_module(plate)
    plate.REV=out/'Icons'
    plate.REV.mkdir(exist_ok=True,parents=True)
    plate.RAW_OUT=out/'Receiver.png'
    plate.ICON_NAME='ue_ash12_receiver_ash12_roseline_system.png'
    plate.ICON_BASE=out/'Receiver'
    plate.ICON_FRAMED=plate.ICON_BASE/'FramedFirearms'
    plate.ICON_FRAMED.mkdir(parents=True,exist_ok=True)
    plate.compose_medallion()
else:
    import bpy
    from mathutils import Vector
    src=Path(sys.argv[sys.argv.index('--')+1])
    bpy.ops.wm.open_mainfile(filepath=str(src/'ASH12_RoseLine_R3.blend'),load_ui=False)
    sc=bpy.context.scene
    for o in sc.objects:
        if o.name.startswith(('Slate','09 ','10 ','11 ','01 ','02 ')) or (o.type=='FONT' and (o.location.x>.35 or o.data.body.startswith('RL '))):o.hide_render=True
    sc.render.film_transparent=True
    sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.file_format='PNG'
    sc.render.resolution_x=1600;sc.render.resolution_y=860;sc.render.resolution_percentage=100
    sc.cycles.samples=26;sc.render.filepath=str(out/'Receiver.png')
    c=sc.camera;focus=Vector((.028,0,-.113))
    c.location=focus+Vector((.37,1,.16)).normalized()*2
    c.rotation_euler=(focus-c.location).to_track_quat('-Z','Y').to_euler()
    c.data.type='ORTHO';c.data.ortho_scale=.828
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX';pref.get_devices()
    for d in pref.devices:d.use=d.type=='OPTIX'
    sc.cycles.device='CPU';sc.cycles.denoiser='OPENIMAGEDENOISE'
    bpy.ops.render.render(write_still=True)
