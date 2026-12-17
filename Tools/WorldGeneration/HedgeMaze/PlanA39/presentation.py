scene.render.engine='CYCLES'
cp=bpy.context.preferences.addons['cycles'].preferences
cp.compute_device_type='OPTIX';cp.get_devices()
for dev in cp.devices:dev.use=dev.type=='OPTIX'
scene.cycles.device='GPU' if any(d.use for d in cp.devices) else 'CPU'
scene.render.use_persistent_data=True
scene.cycles.max_bounces=9
scene.cycles.transmission_bounces=7
scene.cycles.transparent_max_bounces=9
scene.cycles.glossy_bounces=4
scene.cycles.volume_bounces=1
scene.cycles.adaptive_threshold=.016
scene.cycles.sample_clamp_indirect=6.
scene.cycles.use_denoising=True
scene.cycles.caustics_refractive=False
scene.view_settings.exposure=.03
scene.view_settings.look='AgX - Medium High Contrast'
# Increase separation of wet sky glints and the shaded steps.
for obj in lighting.objects:
    if obj.name.startswith('Silver key'):
        obj.location=(-6.24,9.5,10.4)
        obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()
        obj.data.energy=3.06
    if obj.name.startswith('Sky reflected'):obj.data.energy=48.
# A narrow glint grazes the carved reveals. The existing court sky and hearth practicals stay in use.
light('T3 | Cloud break','AREA',(1.97,3.72,7.1),(0,0,-.3),634,(.73,.87,1.),3.6,2.2)
light('T3 | Soft stone bounce','AREA',(-3.94,-3.4,2.52),(0,0,.72),153,(1.,.873,.68),3.7,2.)
light('T3 | Rake','AREA',(-1.02,2.73,3.56),(0,0,.2),86,(.869,.937,1.),.55,2.9)
# A little cool rake on the fern tips so the raised bed reads against the clipped wall.
for x in (-6.,4.4):
    light('T3 | West fern tips','AREA',(x,7.35,3.1),(x,11.1,.6),161,(.85,.936,1.),4.6,1.87)
light('T3 | Spillway edge','AREA',(-2.15,-3.32,1.12),(-.58,0,.56),57,(.918,.866,.806),1.47,.65)
for obj in lighting.objects:
    # The hedge and clouds should provide reflections, not rectangular light cards.
    if obj.type=='LIGHT' and obj.data.type=='AREA':
        obj.visible_glossy=False
        obj.data.specular_factor=0.
cams=[
(camera('01 | Courtyard',(-9.38,-6.48,2.52),(-.46,.03,1.35),22.5),'01_Court',2240,1344,48),
(camera('02 | Square stair',(-9.4,-6.64,10.8),(-.47,-.29,-.77),27.),'02_Square',2048,1536,40),
(camera('03 | Rose and spring',(-4.37,-2.08,1.79),(-.25,.05,.255),41.),'03_Font',2048,1360,56),
(camera('04 | Edge of pool',(-6.26,-4.9,1.82),(-.67,.14,.51),27.),'04_Waterside',2240,1344,52),
(camera('05 | Plan',(.0,-.001,34.),(0,0,0),38.,27.45),'05_Plan',1664,1664,28),
(camera('06 | From the west gate',(-10.47,.26,1.76),(0,0,.97),23.),'06_Gate',2240,1260,44)]
scene.camera=cams[0][0]
scene.render.resolution_x=2240;scene.render.resolution_y=1344;scene.cycles.samples=48
scene.render.filepath='//T3_Court.png'
used_files.update({'Garden':str(donor),'Spectrum':str(spectrum),'Wave phase (s)':clock,'A32':'Tools/WorldGeneration/HedgeMaze/PlanA32/water.py'})
if mode=='final':
    save(src/'HM39_T3_SunkenSpring.blend')
elif mode=='model':
    # A small independent working master with no background, for future edits or export.
    master=bpy.data.scenes.new('T3 • Stone and spring')
    master.unit_settings.system='METRIC'
    for coll in [hero,bed,inlay,water,flora]:master.collection.children.link(coll)
    for o in list(bed.objects):
        if 'V6 chipped' in o.name:bed.objects.unlink(o)
    # Leave a usable view and lighting when the isolated asset is opened.
    master.world=scene.world
    master.render.engine='CYCLES'
    master.collection.objects.link(cams[1][0]);master.camera=cams[1][0]
    master.collection.objects.link(cams[2][0])
    for o in lighting.objects:
        if o.type=='LIGHT' and (o.name.startswith('T3 | ') or o.data.type=='SUN'):
            master.collection.objects.link(o)
    master.render.resolution_x=2048;master.render.resolution_y=1536
    master.view_settings.look=scene.view_settings.look
    bpy.ops.file.pack_all()
    bpy.data.libraries.write(str(src/'HM39_Spring.blend'),{master},fake_user=True,compress=True)
if mode!='model':
    for idx in ([int(s) for s in args[1].split(',')] if len(args)>1 else range(1,len(cams)+1)):
        c,label,w,h,samples=cams[idx-1]
        if mode=='draft':w//=2;h//=2;samples=12;label='Work_'+label
        shot(c,label,w,h,samples)
