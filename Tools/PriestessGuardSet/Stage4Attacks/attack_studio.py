"""Editor-only timeline for viewing authored clips. The NLA uses action references."""
import bpy,json
from mathutils import Vector
NAMES={'Thrust':'突刺','Sweep':'横扫','Chop':'下劈','ChargeThrust':'冲刺突刺',
       'IdleToWalk':'起步','Walk':'跟进','WalkToRun':'加速'}
CUES={'Release':'发力','ContactStart':'接触开始','Contact':'主接触','ContactEnd':'接触结束',
      'Recover':'收招','CanInterrupt':'可衔接','LeadPlant':'前脚落地','Brake':'制动',
      'LeftPlant':'左落脚','RightPlant':'右落脚'}
CUES.update(Overhead='双手举过头顶',Bottom='劈落',Slide='前手导杆',OpenGuide='左手松指',Advance='向前推进',
            WakeOn='刃光起',FirstEnd='第一圈结束',SecondStart='第二圈开始',SecondContact='第二次接触',
            Transfer='换脚蓄力',SecondPeak='第二圈峰值',WakeOff='停止拖尾',Guard='回到警戒',
            Load='蓄力',PeakSpeed='刃尖速度峰值',RearPlant='后脚落地',
            Detach='左手离杆',SingleHand='右手单持',StopTravel='冲程结束',ReachBack='左手回接',
            Regrip='左手接杆',GripClosed='握紧')
def mark(scene,route):
    scene['strike']=route['strike']
    scene['contact_frame']=route['markers']['Contact']
    scene['root_travel_cm']=route['distance_cm']
    for k,f in route['markers'].items():
        scene.timeline_markers.new(CUES.get(k,k),frame=int(f))
def travel(folder,tag):
    return json.loads((folder/'Attacks'/(tag+'_path.json')).read_bytes())['trajectory_y_cm']
def move(obj,values,factor):
    origin=obj.location.copy()
    for f,y in enumerate(values):
        obj.location=origin-Vector((0,y*factor,0))
        obj.keyframe_insert('location',index=1,frame=f,group='Travel')
    obj.location=origin
def reel(main,hero,stage,lod,configure,work,folder,state):
    seq=bpy.data.scenes.new('00 四式连播 · Halberd')
    seq.collection.children.link(stage)
    arm=hero.copy()
    arm.name='SK_Jason_HalberdSequence'
    arm.animation_data_clear()
    seq.collection.objects.link(arm)
    # Move the character only in this presentation during the in-place locomotion
    # lead-in. The charge itself has an authored root track and receives no double motion.
    basis=hero.parent.copy()
    basis.name='LeadInTravel'
    seq.collection.objects.link(basis);arm.parent=basis
    for src in lod.objects:
        ob=src.copy();seq.collection.objects.link(ob)
        if ob.parent==hero:ob.parent=arm
        for mod in ob.modifiers:
            if mod.type=='ARMATURE':mod.object=arm
    configure(seq,True)
    cam=main.camera.copy();cam.data=main.camera.data.copy()
    cam.animation_data_clear()
    seq.collection.objects.link(cam);seq.camera=cam
    target=Vector((.0,-.31,1.04))
    view=Vector((-.68,-.78,.32)).normalized()
    cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler()
    cam.location=target+view*6.5;cam.data.ortho_scale=3.52
    if 'grip_policy' in state:
        cam.location+=Vector((0.,-.06,.17))
        cam.data.ortho_scale=3.96
    track=arm.animation_data_create().nla_tracks.new();track.name='Halberd · 60 Hz'
    platform=[0.];follow=[0.]
    f=0
    plan=[('Thrust',10),('Sweep',12),('Chop',14)]
    wind_at=None
    if 'Whirlwind' in state['attacks']:
        seq.name='00 五式连播 · Halberd'
        plan.append(('Whirlwind',18))
    plan.extend([('IdleToWalk',0),('Walk',0),('WalkToRun',0),('ChargeThrust',42)])
    for name,pause in plan:
        if name=='Whirlwind':
            wind_at=f
            NAMES[name]='大旋风'
            seq.timeline_markers.new('第二圈 · 大旋风',frame=f+state['attacks'][name]['markers']['SecondContact'])
        act=bpy.data.actions['PG_'+name];n=state['frames'][name]
        strip=track.strips.new(name,f,act);strip.action_slot=act.slots[0]
        strip.action_frame_start=0;strip.action_frame_end=n
        strip.frame_start=f;strip.frame_end=f+n
        strip.extrapolation='HOLD_FORWARD'
        seq.timeline_markers.new(NAMES[name],frame=f)
        if name in state['attacks']:
            seq.timeline_markers.new('主接触 · '+NAMES[name],frame=f+state['attacks'][name]['markers']['Contact'])
        y=platform[-1];base=follow[-1]
        path=state['cumulative_travel_cm'].get(name,[0.]*(n+1))
        native=travel(folder,name) if name in state.get('root_motion',['ChargeThrust']) else path
        platform.extend([y+v for v in path[1:]])
        follow.extend([base+v for v in native[1:]])
        platform.extend([platform[-1]]*pause);follow.extend([follow[-1]]*pause)
        # Preserve the completed stride when an in-place clip replaces a
        # travelling action. The shot and the effect are both in launch space.
        if name=='Whirlwind' and name in state.get('root_motion',[]):
            platform[-1]+=native[-1]
        f+=n+pause
    move(basis,platform,.01)
    move(cam,follow,.01)
    seq.frame_start=0;seq.frame_end=f
    seq.render.filepath=str(work/'UserRenders/AttackReel/####')
    seq.view_layers[0].update()
    seq.view_layers[0].objects.active=arm
    arm.select_set(True,view_layer=seq.view_layers[0])
    seq.frame_set(0)
    return wind_at

def distance_scene(configure,work,state):
    # The fifth scene shares the action and character with the tracked shot.
    # An orthographic metre scale makes total travel and weapon extension distinct.
    src=next(s for s in bpy.data.scenes if s.name.endswith('· ChargeThrust'))
    scene=bpy.data.scenes.new('05 冲刺全程 · Fixed')
    for collection in src.collection.children:scene.collection.children.link(collection)
    for ob in src.collection.objects:
        if ob.type!='CAMERA':scene.collection.objects.link(ob)
    configure(scene,True)
    scene.render.resolution_x=2400;scene.render.resolution_y=960
    cam=src.camera.copy();cam.data=src.camera.data.copy()
    cam.animation_data_clear()
    cam.name='Fixed · Jason side'
    scene.collection.objects.link(cam);scene.camera=cam
    eye=Vector((-1,0,.14)).normalized()
    long='plate_drivers' in state
    cam.location=Vector((0,-3.82 if long else -3.44,.86))+8.*eye
    cam.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=10.32 if long else 9.25
    mat=bpy.data.materials.new('Charge · brass inlay')
    mat.diffuse_color=(.36,.22,.075,1)
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.36,.22,.075,1)
    shader.inputs['Roughness'].default_value=.45
    travel_m=state['attacks']['ChargeThrust']['distance_cm']/100.
    polys=[];points=[]
    for y in [i/2 for i in range(18 if long else 16)]+[travel_m]:
        x0=-.76
        x1=.54 if y in (0.,travel_m) else (-.45 if y==int(y) else -.61)
        width=.013 if y in (0.,travel_m) else .006
        polys.append([len(points)+i for i in range(4)])
        points.extend([(x0,-y-width,-.006),(x1,-y-width,-.006),(x1,-y+width,-.006),(x0,-y+width,-.006)])
    me=bpy.data.meshes.new('Half metre markings')
    me.from_pydata(points,[],polys);me.materials.append(mat);me.update()
    scene.collection.objects.link(bpy.data.objects.new('Ground • 50 cm',me))
    scene.frame_start=0;scene.frame_end=state['frames']['ChargeThrust']
    mark(scene,state['attacks']['ChargeThrust'])
    scene.render.filepath=str(work/'UserRenders/ChargeSide/####')
    scene.frame_set(0)
