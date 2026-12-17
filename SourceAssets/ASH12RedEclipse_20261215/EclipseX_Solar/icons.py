from pathlib import Path
import sys,importlib.util
root=Path(__file__).resolve().parents[3]
out=root/'Work/ASH12EclipseX_Solar_20261215'
icons=out/'Icons'
icons.mkdir(exist_ok=True)
for long in (False,True):
    name='ue_ash12_magazine_ash12_eclipse_'+('long_' if long else '')+'magazine.png'
    raw=out/name
    if '--frame' in sys.argv:
        src=root/'Tools/HK416HeavyHydraulic_20261214/step4_render_gunsmith_icon.py'
        spec=importlib.util.spec_from_file_location('plate',src)
        plate=importlib.util.module_from_spec(spec);spec.loader.exec_module(plate)
        plate.REV=out
        plate.RAW_OUT=raw
        plate.ICON_NAME=name
        plate.ICON_BASE=icons
        plate.ICON_FRAMED=icons/'FramedFirearms'
        plate.ICON_FRAMED.mkdir(exist_ok=True)
        plate.TPL_LEGENDARY=root/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m4a1_magazine_m4a1_energy_accel_ext_magazine.png'
        plate.compose_medallion()
        continue
    import bpy
    from mathutils import Vector
    path=out/'Package/EclipseX_Long.blend' if long else Path(sys.argv[sys.argv.index('--')+1])/'ASH12_EclipseX.blend'
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    sc=bpy.context.scene
    ob=sc.objects['SM_ASH12_EclipseX_Long' if long else '09  Cell']
    for o in sc.objects:
        if o.type in ('MESH','CURVE','FONT'):o.hide_render=o!=ob
    sc.render.film_transparent=True
    sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.file_format='PNG'
    sc.render.resolution_x=1254;sc.render.resolution_y=1254;sc.render.resolution_percentage=100
    sc.cycles.samples=20;sc.render.filepath=str(raw)
    focus=ob.matrix_world@(sum([Vector(v) for v in ob.bound_box],Vector())/8)
    c=sc.camera;c.location=focus+Vector((.39,1,.13)).normalized()*2
    c.rotation_euler=(focus-c.location).to_track_quat('-Z','Y').to_euler()
    c.data.type='ORTHO';c.data.ortho_scale=1.18*ob.dimensions.length
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX';pref.get_devices()
    for d in pref.devices:d.use=d.type=='OPTIX'
    sc.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
    bpy.ops.render.render(write_still=True)
