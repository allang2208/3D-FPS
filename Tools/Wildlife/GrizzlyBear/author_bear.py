"""Blender 5.1 background authoring. Preserve earlier releases in separate directories."""
from pathlib import Path
import json
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

ROOT = Path(sys.argv[sys.argv.index('--')+1])
RUN_ONLY = '--run-only' in sys.argv
REACTIONS = '--reactions' in sys.argv
POUNCE = '--pounce' in sys.argv
CLAWS = '--claws' in sys.argv
V2 = '--plantigrade' in sys.argv
ORIGINAL = Path(sys.argv[sys.argv.index('--plantigrade')+1]) if V2 else ROOT
VERSION = 'R2' if V2 else 'R1'
for sub in (('Master','Exports') if RUN_ONLY or REACTIONS or POUNCE or CLAWS else ('Master','Textures','Exports','Rig')):
    (ROOT/sub).mkdir(exist_ok=True)
RIG = np.load(ROOT/'Rig/BearMotion.npz',allow_pickle=False)
NAMES = list(map(str, RIG['names']))
NAMES[40] = 'Body'
PARENT = RIG['parent']
BIND = RIG['bind']
AXIS = Matrix(((1,0,0),(0,0,-1),(0,1,0)))
C = np.asarray(AXIS)
JOINT_POS = BIND[:,:3,3] @ C.T * 100
SAMPLES = RIG['pos'] @ C.T * 100
TREE = kdtree.KDTree(len(SAMPLES))
for i,v in enumerate(SAMPLES):
    TREE.insert(v,i)
TREE.balance()


def select(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:
        ob.hide_set(False)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def load_model():
    # Only link the source mesh data, never execute scripts or handlers from the downloaded file.
    source = ORIGINAL/'Original/grizzly-bear/grizzly-bear.blend'
    with bpy.data.libraries.load(str(source),link=False) as (src,dst):
        dst.objects = src.objects
    obj = max((ob for ob in dst.objects if ob and ob.type == 'MESH'),key=lambda x:len(x.data.polygons))
    obj.animation_data_clear()
    obj.constraints.clear()
    world = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.modifiers.clear()
    obj.vertex_groups.clear()
    obj.name = 'GrizzlyBear_Master'
    bpy.context.collection.objects.link(obj)
    mesh = obj.data
    mesh.transform(world)
    # Both Grab3D editions represent the same bind shape. Orient the detailed mesh
    # against the rig geometry before transferring skin weights (no mirroring).
    verts = np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get('co',verts.ravel())
    mid = (SAMPLES.max(0)+SAMPLES.min(0))*.5
    options = []
    for up in (Matrix.Identity(3),AXIS,AXIS.transposed()):
        for k in range(4):
            rotation = np.asarray(Matrix.Rotation(k*np.pi/2,3,'Z') @ up)
            pts = verts @ rotation.T
            scale = np.ptp(SAMPLES,axis=0)/np.ptp(pts,axis=0)
            pts = (pts-(pts.max(0)+pts.min(0))*.5)*scale+mid
            score = sum(min(20,TREE.find(v)[2]) for v in pts[::179])
            options.append((score,rotation,scale))
    _,rot,scale = min(options,key=lambda x:x[0])
    v = verts @ rot.T
    v = (v-(v.max(0)+v.min(0))*.5)*scale+mid
    mesh.vertices.foreach_set('co',v.astype('f').ravel())
    mesh.update()
    select(obj)
    if mesh.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.0008)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),dtype=bool))
    mesh.update()
    print('High detail input',obj.name,len(mesh.vertices),len(mesh.polygons),[m.name for m in mesh.materials],flush=True)
    return obj


def textures(obj):
    mat = obj.data.materials[0]
    mat.name = 'M_GrizzlyBear'
    nt = mat.node_tree
    maps = {}
    for node in nt.nodes:
        if node.type != 'TEX_IMAGE' or not node.image:
            continue
        img = node.image
        # Trace packed PBR channels through Normal Map and Separate Color nodes.
        stack, seen, sockets = [node],set(),set()
        while stack:
            n = stack.pop()
            if n in seen:
                continue
            seen.add(n)
            for output in n.outputs:
                for link in output.links:
                    if link.to_node.type == 'BSDF_PRINCIPLED':
                        sockets.add(link.to_socket.name)
                    else:
                        stack.append(link.to_node)
        print('PBR image',img.name,tuple(img.size),sorted(sockets),flush=True)
        if 'Base Color' in sockets:
            role = 'BC'
        elif 'Normal' in sockets:
            role = 'N'
        elif 'Roughness' in sockets:
            role = 'MR' if 'Metallic' in sockets else 'R'
        else:
            continue
        if not img.has_data:
            _ = img.pixels[0]
        dest = ROOT/'Textures'/('T_GrizzlyBear_'+role+'.png')
        # Decoded originals, no view transform and no procedural enlargement.
        raster = img.copy()
        raster.filepath_raw = str(dest)
        raster.file_format = 'PNG'
        raster.save()
        bpy.data.images.remove(raster)
        if not img.packed_file:
            img.pack()
        maps[role] = {'file':dest.name,'pixels':list(img.size)}
    return maps


def create_skeleton():
    data = bpy.data.armatures.new('SKEL_GrizzlyBear')
    arm = bpy.data.objects.new('Armature',data)
    bpy.context.collection.objects.link(arm)
    select(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    root = data.edit_bones.new('root')
    root.head,root.tail = (0,0,0),(0,-12,0)
    children = {i:[] for i in range(41)}
    for idx,p in enumerate(PARENT):
        if p>=0:
            children[p].append(idx)
    for i in reversed(range(41)):
        b = data.edit_bones.new(NAMES[i])
        p = PARENT[i]
        b.parent = root if p<0 else data.edit_bones[NAMES[p]]
        b.head = Vector(JOINT_POS[i])
        child = max(children[i],key=lambda x:np.linalg.norm(JOINT_POS[x]-JOINT_POS[i]),default=None)
        if i in (39,33,30):
            child = {39:36,33:32,30:27}[i]
        if child is not None:
            b.tail = Vector(JOINT_POS[child])
        else:
            b.tail = b.head+(b.head-b.parent.head).normalized()*4
    bpy.ops.object.mode_set(mode='OBJECT')
    data.display_type='OCTAHEDRAL'
    arm.show_in_front=False
    return arm


def skin(obj,arm):
    select(obj)
    joints, weights = RIG['joints'],RIG['weights']
    for name in NAMES:
        obj.vertex_groups.new(name=name)
    bone_ids = [[(int(j),float(w)) for j,w in zip(row,wr) if w>0] for row,wr in zip(joints,weights)]
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    deform = bm.verts.layers.deform.verify()
    for v in bm.verts:
        around = TREE.find_n(v.co,4)
        mix = {}
        for _,idx,d in around:
            for j,w in bone_ids[idx]:
                mix[j] = mix.get(j,0.)+w/(d*d+.0025)
        top = sorted(mix.items(),key=lambda x:-x[1])[:4]
        total = sum(w for j,w in top)
        for j,w in top:
            v[deform][j] = w/total
    bm.to_mesh(obj.data)
    bm.free()
    obj.parent=arm
    modifier=obj.modifiers.new('Bear skin','ARMATURE')
    modifier.object=arm
    obj.data.update()


def lod(source,level,budget):
    ob=source.copy()
    ob.data=source.data.copy()
    ob.name=f'SK_GrizzlyBear_LOD{level}'
    bpy.context.collection.objects.link(ob)
    select(ob)
    geo = ob.data
    # Spend proportionally more of the triangle budget on muzzle, eyes, ears and paws.
    vg=ob.vertex_groups.new(name='ReductionMask')
    points=np.empty((len(geo.vertices),3),'f')
    geo.vertices.foreach_get('co',points.ravel())
    fine = (points[:,1] < -80) | (points[:,2] < 16)
    vg.add(np.flatnonzero(~fine).tolist(),1.,'REPLACE')
    vg.add(np.flatnonzero(fine).tolist(),.22,'REPLACE')
    dec = ob.modifiers.new('Reduce','DECIMATE')
    dec.ratio = min(1.,budget/len(geo.polygons))
    dec.vertex_group = vg.name
    dec.vertex_group_factor = .65
    dec.use_collapse_triangulate=True
    bpy.ops.object.modifier_move_to_index(modifier=dec.name,index=0)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    ob.vertex_groups.remove(ob.vertex_groups['ReductionMask'])
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    return ob


def export_fbx(arm, mesh=None, clip=None):
    select(arm,*([mesh] if mesh else []))
    path = ROOT/'Exports'/((mesh.name if mesh else clip)+'.fbx')
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True,
        object_types={'MESH','ARMATURE'} if mesh else {'ARMATURE'},
        global_scale=1, axis_forward='-Y', axis_up='Z', apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE', mesh_smooth_type='FACE', use_tspace=True,
        add_leaf_bones=False, armature_nodetype='NULL', bake_anim=not bool(mesh),
        bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
        bake_anim_step=1., bake_anim_simplify_factor=0.0)


def animate(arm, name, ground=None, suffix=''):
    scene=bpy.context.scene
    samples=RIG[name]
    scene.frame_start=0
    scene.frame_end=len(samples)-1
    scene.frame_set(0)
    clip='A_WL_GrizzlyBear_'+name[0].upper()+name[1:]+suffix
    act=bpy.data.actions.new(clip)
    act.use_fake_user=True
    arm.animation_data_create()
    arm.animation_data.action=act
    if ground is not None:
        pb=arm.pose.bones['root']
        basis=pb.bone.matrix_local.to_3x3().transposed() @ AXIS
        for frame,distance in enumerate(ground):
            pb.location=basis @ Vector((0.,0.,100.*float(distance)))
            pb.keyframe_insert('location',frame=frame,group='root')
    for i,bone_name in enumerate(NAMES):
        pb=arm.pose.bones[bone_name]
        pb.rotation_mode='QUATERNION'
        basis=pb.bone.matrix_local.to_3x3().transposed() @ AXIS
        offset=BIND[i,:3,3].astype(float)
        if PARENT[i] != -1:
            offset -= BIND[PARENT[i],:3,3]
        previous=None
        for frame,sample in enumerate(samples):
            mat=sample[i]
            q=(basis @ Matrix(mat[:3,:3].tolist()) @ basis.transposed()).to_quaternion()
            if previous and previous.dot(q)<0:
                q.negate()
            previous=q.copy()
            pb.rotation_quaternion=q
            pb.location=basis @ Vector((mat[:3,3]-offset)*100.)
            pb.keyframe_insert('rotation_quaternion',frame=frame,group=bone_name)
            pb.keyframe_insert('location',frame=frame,group=bone_name)
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fcurve in bag.fcurves:
                    for key in fcurve.keyframe_points:
                        key.interpolation='LINEAR'
    scene.frame_set(0)
    export_fbx(arm,clip=clip)
    print('Motion',clip,scene.frame_end,flush=True)
    return act


def author():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    scene.render.fps=60
    scene.render.fps_base=1
    master=load_model()
    tex=textures(master)
    arm=create_skeleton()
    skin(master,arm)
    if V2:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        import bear_skin
        bear_skin.apply(master.data,BIND)
    log={'model':'Grab3D Grizzly Bear','source':'https://grab3d.com/models/animals/grizzly-bear/',
         'textures':tex,'source_bones':41,'armature_bones':len(arm.data.bones),
         'master_triangles':len(master.data.polygons),'fps':60,'lods':[]}
    meshes=[]
    prev=master
    for level,limit in enumerate((72000,31500,11000)):
        mesh=lod(prev,level,limit)
        if V2:
            # Edge collapses can leak calf weights into the pads. Recompute
            # distal weights from this LOD's positions instead of averaging.
            bear_skin.apply(mesh.data,BIND,distal_only=True)
        export_fbx(arm,mesh=mesh)
        row={'name':mesh.name,'triangles':sum(len(p.vertices)-2 for p in mesh.data.polygons),
             'vertices':len(mesh.data.vertices)}
        print('LOD',row,flush=True)
        log['lods'].append(row)
        meshes.append(mesh)
        prev=mesh
    for ob in meshes:
        ob.hide_set(True)
        ob.hide_render=True
    acts={k:animate(arm,k) for k in ('idle','run','walk')}
    log['cycles']={k:len(RIG[k])-1 for k in acts}
    arm.animation_data.action=acts['walk']
    arm.animation_data.action_slot=acts['walk'].slots[0]
    arm['Origin']='Grab3D / Grizzly Bear. Meshy-assisted. Keep the rig and clips with this character.'
    arm['Motion']='60 fps. Idle 0-119, Walk 0-59, Run 0-35. Extra closing key in each action.'
    scene.frame_end=log['cycles']['walk']-1
    scene.frame_set(0)
    select(arm)
    arm.hide_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.shading.type='SOLID'
                space.shading.color_type='TEXTURE'
                space.overlay.show_floor=False
                space.region_3d.view_location=(0,0,73)
                space.region_3d.view_distance=397
                space.region_3d.view_rotation=Vector((-1,1,-.25)).to_track_quat('-Z','Y')
    # Leave rig selectable in the outliner and the Action editor.
    arm.hide_set(False)
    arm.data.display_type='STICK'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.overlay.show_overlays=False
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Master'/f'SK_GrizzlyBear_{VERSION}.blend'),compress=True)
    (ROOT/'authoring.json').write_text(json.dumps(log,indent=2),encoding='utf-8')
    print('Bear authored',log,flush=True)


def replace_run():
    # The R2 master stays intact on disk. Only the copy loaded by this process is edited.
    source=Path(bpy.data.filepath)
    output=ROOT/'Master/SK_GrizzlyBear_R3.blend'
    if source.name!='SK_GrizzlyBear_R2.blend' or output.exists():
        raise RuntimeError('Run matching requires the saved R2 master and a new R3 destination')
    bpy.context.preferences.filepaths.save_version=0
    arm=bpy.data.objects['Armature']
    bpy.data.actions.remove(bpy.data.actions['A_WL_GrizzlyBear_Run'],do_unlink=True)
    action=animate(arm,'run')
    arm.animation_data.action=action
    arm.animation_data.action_slot=action.slots[0]
    arm['Run source']='R1 gallop, original axial transforms and matched paw tracks on R2 skin'
    scene=bpy.context.scene
    scene.frame_end=len(RIG['run'])-2
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)


def add_reactions():
    source=Path(bpy.data.filepath)
    profile=json.loads((ROOT/'authoring.json').read_text(encoding='utf-8'))
    release=profile['version']
    if release not in ('R4','R5'):
        raise ValueError('Expected a grizzly reaction batch')
    output=ROOT/'Master'/f'SK_GrizzlyBear_{release}.blend'
    if source.name!='SK_GrizzlyBear_R3.blend' or output.exists():
        raise RuntimeError('Expected R3 input and an unused master path')
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.render.fps=60
    scene.render.fps_base=1.
    arm=bpy.data.objects['Armature']
    clips=json.loads((ROOT/'Rig/clips.json').read_text(encoding='utf-8'))
    for key in clips:
        if bpy.data.actions.get('A_WL_GrizzlyBear_'+key):
            raise RuntimeError('Action already exists: '+key)
    for key,info in clips.items():
        act=animate(arm,key)
        act['Take']=info['take']
        if info['source_s']:
            act['Input seconds']=list(info['source_s'])
        act['Process']=profile.get('process','MoCapAnything V2 plus silhouette, contact and joint fitting')
    act=bpy.data.actions['A_WL_GrizzlyBear_Knockdown']
    arm.animation_data.action=act
    arm.animation_data.action_slot=act.slots[0]
    scene.frame_end=clips['Knockdown']['intervals']
    scene.frame_set(0)
    arm['Reactions']=f'{release} / {len(clips)} reactions and transitions, 60 fps. Original R3 locomotion retained.'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)


def add_pounce():
    target=ROOT/'Master/SK_GrizzlyBear_R6.blend'
    if Path(bpy.data.filepath).name!='SK_GrizzlyBear_R5.blend' or target.exists():
        raise RuntimeError('Pounce requires the R5 master and a fresh R6 destination')
    profile=json.loads((ROOT/'authoring.json').read_text(encoding='utf-8'))
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.render.fps=60
    scene.render.fps_base=1.
    arm=bpy.data.objects['Armature']
    travel=RIG['travel_m']
    for suffix,movement in (('',np.zeros_like(travel)),('_RM',travel)):
        action=animate(arm,'AttackPounce',movement,suffix)
        action['Take']=profile['take']
        action['Process']=profile['process']
        action['Source seconds']=profile['source_s']
        action['Forward metres']=float(movement[-1])
        action['Contact seconds']=profile['contact_seconds']
        for name,frame in profile['events'].items():
            action.pose_markers.new(name).frame=frame
    arm.animation_data.action=action
    arm.animation_data.action_slot=action.slots[0]
    scene.frame_set(0)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                view=area.spaces.active.region_3d
                view.view_location=(0,-float(travel[-1])*50,82)
                view.view_distance=960
                view.view_rotation=Vector((1,-.18,-.17)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


def add_claws():
    target=ROOT/'Master/SK_GrizzlyBear_R6Claws.blend'
    profile=json.loads((ROOT/'authoring.json').read_text(encoding='utf-8'))
    if (Path(bpy.data.filepath).name!='SK_GrizzlyBear_R6.blend' or target.exists()
            or profile['version']!='R6-Claws'):
        raise RuntimeError('Use the R6 LandingLock master and a new Claws directory')
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.render.fps=60
    scene.render.fps_base=1.
    arm=bpy.data.objects['Armature']
    for role,info in profile['actions'].items():
        dist=RIG[role+'_m']
        variants=[('',np.zeros_like(dist))]
        if info['root_variant']:
            variants.append(('_RM',dist))
        for suffix,travel in variants:
            action=animate(arm,role,travel,suffix)
            action['Take']=info['take']
            action['Process']=profile['process']
            action['Forward metres']=float(travel[-1])
            action['Contact frames']=[v for hit in info['contacts'] for v in hit['frames']]
            for i,hit in enumerate(info['contacts'],1):
                for tag,frame in zip(('Begin','Impact','Release'),hit['frames']):
                    action.pose_markers.new(f"{i}_{hit['paw']}_{tag}").frame=frame
    act=bpy.data.actions['A_WL_GrizzlyBear_AttackTripleClaw']
    arm.animation_data.action=act
    arm.animation_data.action_slot=act.slots[0]
    scene.frame_end=profile['actions']['AttackTripleClaw']['frames']-1
    scene.frame_set(0)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                view=area.spaces.active.region_3d
                view.view_location=(0,-15,112)
                view.view_distance=555
                view.view_rotation=Vector((.26,1,-.117)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


if CLAWS:
    add_claws()
elif POUNCE:
    add_pounce()
elif REACTIONS:
    add_reactions()
elif RUN_ONLY:
    replace_run()
else:
    author()
