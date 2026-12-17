def initialize(samples=15):
    scene.render.engine='CYCLES'
    cp=bpy.context.preferences.addons['cycles'].preferences
    for tp in ['OPTIX','CUDA']:
        try:
            cp.compute_device_type=tp;cp.get_devices()
            if any(d.type==tp for d in cp.devices):
                for d in cp.devices:d.use=d.type==tp
                scene.cycles.device='GPU';break
        except Exception as e:print('Backend',e)
    scene.cycles.samples=samples
    scene.cycles.use_denoising=True
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.024
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=2;scene.cycles.glossy_bounces=3
    scene.cycles.transparent_max_bounces=8
    scene.cycles.sample_clamp_indirect=4.
    scene.cycles.volume_bounces=1
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Base Contrast'
    scene.view_settings.exposure=.06
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new('HM36 | blue grey bounce')
    scene.world.use_nodes=True
    scene.render.use_persistent_data=True
def light(name,kind,at,to,energy,tint,diam=1.,h=None):
    d=bpy.data.lights.new(name,kind)
    o=bpy.data.objects.new(name,d);lighting.objects.link(o)
    o.location=at;d.color=tint;d.energy=energy
    if kind=='AREA':
        d.shape='RECTANGLE' if h else 'DISK'
        d.size=diam
        if h:d.size_y=h
    if kind=='POINT':d.shadow_soft_size=diam
    if kind=='SUN':d.angle=radians(diam)
    if kind!='POINT':o.rotation_euler=(V(to)-V(at)).to_track_quat('-Z','Y').to_euler()
    return o
def camera(name,at,to,lens=41.,ortho=None):
    d=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,d);views.objects.link(o)
    o.location=at;o.rotation_euler=(V(to)-V(at)).to_track_quat('-Z','Y').to_euler()
    d.lens=lens;d.clip_start=.025;d.clip_end=380;d.sensor_fit='HORIZONTAL'
    if ortho:d.type='ORTHO';d.ortho_scale=ortho
    return o
def shot(cam,name,w,h,samples):
    scene.camera=cam;scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.cycles.samples=samples
    scene.render.filepath=str(rev/(name+'.png'))
    print('HM36 Rendering',name,flush=True)
    bpy.ops.render.render(write_still=True)
    print('HM36 Wrote',scene.render.filepath,flush=True)
def studio():
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.28,.34,.415,1);bg.inputs[1].default_value=.43
    setup('slate','Studio charcoal',(.045,.055,.068),.62)
    start()
    # One rolled studio sweep without a horizon seam.
    axis=V((.468,.884,0)).normalized();side=axis.cross(Z)
    profile=[(-26.,-.001),(5.8,-.001)]+[(5.8+4.0*sin(i*pi/64),3.999-4.0*cos(i*pi/64)) for i in range(1,33)]+[(9.8,28.)]
    last=None
    for d,z in profile:
        ring=row([axis*d+side*w+Z*z for w in (-36.,36.)])
        if last is not None:stitch(last,ring,'slate',True,False)
        last=ring
    emit('Contact sweep',0,staging)
    light('I  |  West softbox','AREA',(-4.2,-4.7,7.1),(0,0,2.2),1230,(1.,.841,.65),3.2,4.)
    light('II  |  Steel return','AREA',(4.3,-1.9,4.9),(0,0,2.5),690,(.59,.77,1.),3.9,5.)
    light('III  |  Crown','AREA',(1.3,4,6.2),(0,0,2.1),740,(.81,.88,1.),5.6,3.7)
    light('IV  |  Dial glint','AREA',(-3.5,1.2,3.5),(0,0,2.),198,(1.,.67,.37),.7,3.5)
    cam=camera('A  |  Full instrument',(-5.18,-8.92,4.24),(0,0,2.37),45)
    top=camera('B  |  Chapter scale',(-1.37,-4.05,4.62),(.40,-.97,2.71),59)
    plinth=camera('C  |  Carved base',(-3.29,-3.25,1.45),(-.4,-.75,1.06),55)
    for label,at in [('Front',(0,-16,2.75)),('Right',(16,0,2.75)),('Top',(0,0,18))]:
        camera(label+'  |  1:1',at,(0,0,2.75),42,7.25)
    return cam,top,plinth
def record():
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    data={}
    for obj in [*hero.objects,*bed.objects]:
        me=obj.evaluated_get(dg).data
        me.calc_loop_triangles()
        data[obj.name]=dict(triangles=len(me.loop_triangles),extent=list(obj.dimensions),slots=[m.name for m in me.materials])
    (batch/'geometry.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
    print('HM36 components',len(data),'triangles',sum(d['triangles'] for d in data.values()))
def save(path):
    bpy.context.preferences.filepaths.save_version=0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                region=area.spaces.active.region_3d
                region.view_perspective='CAMERA'
                region.view_camera_zoom=3.5
                area.spaces.active.overlay.show_overlays=False
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    (batch/(path.stem+'-sources.json')).write_text(json.dumps(used_files,indent=2,ensure_ascii=False),encoding='utf8')
def export():
    bpy.ops.object.select_all(action='DESELECT')
    for o in [*hero.objects,*bed.objects]:o.select_set(True)
    bpy.context.view_layer.objects.active=hero.objects[0]
    bpy.ops.export_scene.fbx(filepath=str(src/'HM36_ObsidianSundial.fbx'),use_selection=True,axis_forward='-Y',axis_up='Z',apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',use_mesh_modifiers=True,mesh_smooth_type='FACE',use_triangles=True,add_leaf_bones=False,bake_anim=False)
    bpy.ops.object.select_all(action='DESELECT')
