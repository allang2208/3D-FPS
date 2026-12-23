"""Render original PG actions in Cycles or save a separate eight-scene viewing file."""
from pathlib import Path
import bpy, sys, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths_pg import ARMED, FRAMES, LOOPS, OUT, WORK

LABELS = dict(Idle='待机',Walk='移动',Run='奔跑',Hit='受击',Stun='眩晕',Knockdown='击倒',GetUp='起身',Death='死亡')
LABELS.update(IdleToWalk='起步',WalkToIdle='收步',WalkToRun='加速',RunToWalk='减速',StunIn='进入眩晕',StunOut='解除眩晕',HitToStun='受击接眩晕',StunToDown='眩晕接击倒')
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if '--attacks' in ARGS:
    import json
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage4Attacks'))
    import attack_studio
    LABELS.update(Thrust='突刺',Sweep='横扫',Chop='下劈',ChargeThrust='冲刺突刺')
    combat=json.loads((OUT/'States.json').read_bytes())
TEMP = WORK / ('ActionGIF_CPU' if 'cpu' in ARGS else 'ActionGIF')
STUDIO = OUT / ('PriestessGuard_ColabChoices.blend' if 'drafts' in ARGS else 'PriestessGuard_Studio.blend')
if '--attacks' in ARGS:STUDIO=OUT/'PriestessGuard_Attacks_Studio.blend'
if '--power-r2' in ARGS:STUDIO=OUT/'PriestessGuard_Attacks_R2_Studio.blend'
if '--motion-r3' in ARGS:STUDIO=OUT/'PriestessGuard_Attacks_R3_Studio.blend'
if '--front-r4' in ARGS:STUDIO=OUT/'PriestessGuard_Attacks_R4_Studio.blend'
if '--low-r5' in ARGS:STUDIO=OUT/'PriestessGuard_Attacks_R5_Studio.blend'
has_wind=any(k in ARGS for k in ('--wind-r6','--advance-r7','--shoulder-r8','--recover-r9'))
if has_wind:
    STUDIO=OUT/('PriestessGuard_Attacks_'+OUT.name[-2:]+'_Studio.blend')
    LABELS['Whirlwind']='大旋风'
if 'drafts' not in ARGS:
    bpy.ops.wm.open_mainfile(filepath=str(ARMED), load_ui=False)
bpy.context.preferences.filepaths.save_version = 0
main = bpy.context.scene
hero = bpy.data.objects['SK_Jason_Base']
lod = bpy.data.collections['Jason_LOD0']
hero.hide_set(False)
hero.hide_render = False
hero.data.pose_position = 'POSE'
bpy.ops.object.select_all(action='DESELECT')
for o in main.objects:
    if o != hero and o != hero.parent and o not in list(lod.objects):
        o.hide_render = o.hide_viewport = True
for o in lod.objects:
    o.hide_render = o.hide_viewport = False
lod.hide_render = lod.hide_viewport = False
stage = bpy.data.collections.new('Studio • 灯光与地面')
main.collection.children.link(stage)
world = bpy.data.worlds.new('Studio • Ambient')
world.use_nodes = True
bg = world.node_tree.nodes.get('Background')
bg.inputs[0].default_value = (.44,.54,.70,1)
bg.inputs[1].default_value = .38

def link(col, data, name):
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    return obj

def light(name, p, target, rgb, power, w, h):
    data = bpy.data.lights.new(name, type='AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = w,h
    data.energy, data.color = power,rgb
    obj = link(stage,data,name)
    obj.location = p
    obj.rotation_euler = (Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()

light('Softbox • Key', (-2.55,-3.5,3.9), (0,0,1), (1,.83,.67), 420,2.6,3.1)
light('Softbox • Fill', (2.25,-2.4,2.15), (0,0,1), (.62,.83,1), 255,1.4,3.4)
light('Softbox • Edge', (1.4,2.6,3.4), (0,0,1.12), (.59,.82,1), 580,1.65,2.3)
light('Strip • Gold', (-2.3,1.7,2.5), (0,0,1), (1,.77,.52), 200,.46,2.4)
plane = bpy.data.meshes.new('Slate')
plane.from_pydata([(-70,-70,-.009),(70,-70,-.009),(70,70,-.009),(-70,70,-.009)],[],[(0,1,2,3)])
floor = bpy.data.materials.new('Slate')
floor.use_nodes = True
bs = floor.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value = (.078,.102,.14,1)
bs.inputs['Roughness'].default_value = .84
plane.materials.append(floor)
link(stage,plane,'Floor • 石板灰')
gpu = False
prefs = bpy.context.preferences.addons['cycles'].preferences
for backend in ['OPTIX','CUDA']:
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = (dev.type == backend)
        gpu = any(d.use for d in prefs.devices)
        if gpu: break
    except (TypeError,RuntimeError): pass
print('PG_STAGE',backend,gpu,flush=True)
if 'cpu' in ARGS:
    gpu = False

def set_action(sc,arm,key):
    act = bpy.data.actions['PG_'+key]
    ad = arm.animation_data_create()
    ad.action = act
    ad.action_slot = act.slots[0]
    sc.frame_start,sc.frame_end = 0, FRAMES[key]
    sc.frame_set(0)

def configure(sc,hires):
    sc.world = world
    sc.sync_mode = 'FRAME_DROP'
    r = sc.render
    r.engine = 'CYCLES'
    r.fps, r.fps_base = 60,1
    r.resolution_x = r.resolution_y = 1200 if hires else (512 if 'cpu' in ARGS else 640)
    r.resolution_percentage = 100
    r.use_persistent_data = True
    r.film_transparent = False
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.compression = 18
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    cy = sc.cycles
    cy.device = 'GPU' if gpu else 'CPU'
    cy.samples = 40 if hires else (4 if 'cpu' in ARGS else 7)
    if 'cpu' in ARGS:
        cy.denoiser = 'OPENIMAGEDENOISE'
        if hasattr(cy,'denoising_use_gpu'): cy.denoising_use_gpu = False
        r.threads_mode = 'FIXED'
        r.threads = 12
    cy.use_denoising = True
    if gpu and backend == 'OPTIX':
        cy.denoiser = 'OPTIX'
    cy.max_bounces = 4
    cy.diffuse_bounces = 1
    cy.glossy_bounces = 2
    cy.sample_clamp_indirect = 3.
    cy.use_animated_seed = False

def shot(key,sc):
    fall = key in ('Knockdown','Death','GetUp')
    angle,elev = {
        'Idle': (18,10), 'Walk': (-37,12), 'Run': (61,12),
        'Hit': (-26,12), 'Stun': (24,12),
        'Knockdown':(-55,22), 'GetUp':(-55,22), 'Death':(54,24)
        ,'Thrust':(65,14),'Sweep':(14,31),'Chop':(58,13),'ChargeThrust':(68,14)
    }.get(key.split('_')[0],(24,12))
    if '--power-r2' in ARGS:
        angle,elev={'Thrust':(62,12),'Sweep':(18,35),'Chop':(63,11),'ChargeThrust':(74,11)}[key]
    if '--motion-r3' in ARGS:
        angle,elev={'Thrust':(73,16),'Sweep':(11,32),'Chop':(67,14),'ChargeThrust':(98,14)}[key]
    if '--front-r4' in ARGS or '--low-r5' in ARGS or has_wind:
        angle,elev={'Thrust':(88,8),'Sweep':(11,32),'Chop':(66,12),'ChargeThrust':(92,10),'Whirlwind':(18,23)}[key]
    if hero.parent and hero.parent.name=='PG_UE_to_Blender':angle=-angle
    a,e = map(math.radians,(angle,elev))
    back = Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))
    q = (-back).to_track_quat('-Z','Y')
    rot = np.array(q.to_matrix())
    bounds = []
    # Project the actual animated silhouette, including the complete weapon, onto the image plane.
    for clip in (('Knockdown','GetUp') if key in ('Knockdown','GetUp') else (key,)):
        set_action(main,hero,clip)
        travel=attack_studio.travel(OUT,clip) if '--attacks' in ARGS and clip=='ChargeThrust' else None
        for f in sorted(set([*range(0,FRAMES[clip],2 if '--attacks' in ARGS else 6), FRAMES[clip]])):
            main.frame_set(f)
            deps = bpy.context.evaluated_depsgraph_get()
            for src in lod.objects:
                if src.type != 'MESH': continue
                obj = src.evaluated_get(deps)
                vs = obj.data.vertices
                p = np.empty(len(vs)*3,np.float32)
                vs.foreach_get('co',p)
                m = np.array(obj.matrix_world,dtype='f')
                if travel is not None:m[1,3]+=travel[f]*.008
                xy = p.reshape(-1,3) @ (m[:3,:3].T @ rot[:,:2]).astype('f') + m[:3,3] @ rot[:,:2]
                bounds.extend([xy.min(axis=0),xy.max(axis=0)])
    mn,mx = np.min(bounds,axis=0),np.max(bounds,axis=0)
    center = (mn+mx)*.5
    data = bpy.data.cameras.new('Camera '+key)
    data.type = 'ORTHO'
    data.ortho_scale = max((mx-mn).max() * 1.14,2.19 if not fall else 2.52)
    cam = link(sc.collection,data,'Camera '+key)
    cam.location = q @ Vector((float(center[0]),float(center[1]),7.))
    cam.rotation_euler = q.to_euler()
    sc.camera = cam
    if travel is not None:
        attack_studio.move(cam,travel,.008)
    print('PG_CAMERA',key,center,data.ortho_scale,flush=True)
    return cam

def render(key):
    configure(main,False)
    cam = shot(key,main)
    set_action(main,hero,key)
    folder = TEMP / (key+'_AngleB' if key == 'Walk' else key)
    folder.mkdir(parents=True,exist_ok=True)
    main.render.filepath = str(folder/'####')
    main.frame_step = 4 if 'cpu' in ARGS else 3
    main.frame_end = FRAMES[key]-int(key in LOOPS)
    main.render.use_overwrite = 'resume' not in ARGS
    bpy.ops.render.render(animation=True,scene=main.name)
    if key not in LOOPS and FRAMES[key]%main.frame_step:
        main.frame_set(FRAMES[key])
        main.render.filepath = str(folder/f'{FRAMES[key]:04d}.png')
        bpy.ops.render.render(write_still=True,scene=main.name)
    bpy.data.objects.remove(cam,do_unlink=True)
    print('PG_RENDERED',key,flush=True)

def studio():
    order=combat['attacks'] if '--attacks' in ARGS else FRAMES
    for i,key in enumerate(order,1):
        if i==1:
            sc,arm = main,hero
        else:
            sc = bpy.data.scenes.new(key)
            sc.collection.children.link(stage)
            if hero.parent and hero.parent.name=='PG_UE_to_Blender':
                sc.collection.objects.link(hero.parent)
            col = bpy.data.collections.new('Jason • '+key)
            sc.collection.children.link(col)
            arm = hero.copy()
            arm.name = 'SK_Jason_Base • '+key
            col.objects.link(arm)
            arm.animation_data_clear()
            for src in lod.objects:
                part = src.copy()
                col.objects.link(part)
                if part.parent == hero: part.parent = arm
                for mod in part.modifiers:
                    if mod.type == 'ARMATURE': mod.object = arm
        scene_number={'Idle':2,'Stun':8}[key] if '--selected-elbows' in ARGS else i
        if key=='Whirlwind':scene_number=9
        sc.name = f'{scene_number:02d} {LABELS[key.split("_")[0]]} · {key}'
        configure(sc,True)
        shot(key,sc)
        set_action(sc,arm,key)
        if '--attacks' in ARGS:attack_studio.mark(sc,combat['attacks'][key])
        sc.render.filepath = str(WORK / 'UserRenders' / key / (key+'_####'))
        vl = sc.view_layers[0]
        vl.update()
        vl.objects.active = arm
        arm.select_set(True,view_layer=vl)
    set_action(main,hero,next(iter(order)))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.overlay.show_overlays = False
                sp.region_3d.view_perspective = 'CAMERA'
                sp.region_3d.view_camera_zoom = -6
                sp.shading.type = 'MATERIAL'
                sp.shading.use_scene_world = True
                sp.shading.use_scene_lights = True
    if '--states-r5' in ARGS or '--sprint-r6' in ARGS or '--jason-r7' in ARGS:
        import release_tools
        release_tools.presentation(main,hero,stage,lod,configure,WORK,FRAMES)
    if '--attacks' in ARGS:
        wind_at=attack_studio.reel(main,hero,stage,lod,configure,WORK,OUT,combat)
    if '--power-r2' in ARGS or '--motion-r3' in ARGS or '--front-r4' in ARGS or '--low-r5' in ARGS or has_wind:
        attack_studio.distance_scene(configure,WORK,combat)
    if '--front-r4' in ARGS or '--low-r5' in ARGS or has_wind:
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage4AttacksR4'))
        import straight_view
        straight_view.front(configure,WORK,combat,attack_studio.mark)
    if has_wind:
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage4AttacksR6'))
        import studio_fx
        studio_fx.install(OUT,WORK,wind_at)
    if '--shoulder-r8' in ARGS or '--recover-r9' in ARGS:
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage4AttacksR8'))
        import shoulder_camera
        shoulder_camera.add(OUT,WORK,configure)
    if '--recover-r9' in ARGS:
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Stage4AttacksR9'))
        import recover_camera
        recover_camera.add(WORK,configure)
    bpy.ops.wm.save_as_mainfile(filepath=str(STUDIO),compress=True,relative_remap=True)
    print('PG_SAVED',STUDIO,flush=True)

if 'studio' in ARGS:
    studio()
else:
    for name in FRAMES:
        if not any(k in ARGS for k in FRAMES) or name in ARGS:
            render(name)
