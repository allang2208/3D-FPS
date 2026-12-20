import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from read_source import *
from mathutils import Matrix,Vector
D=np.diag([-1.,1.,1.])
def into(T):
    M=np.eye(4);M[:3,:3]=D@T[:3,:3]@D;M[:3,3]=D@T[:3,3]*.001
    return Matrix(M.tolist())
def setup(n):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='MILLIMETERS'
    scene['variant']=n
    scene['study']='Static fitting only / WPN_root / left hand, glove and forearm. Grip key 0 = original mesh, 1 = fitting.'
    scene['authoring']='ResonancePose_20261220/FourFinger_R2'
    bpy.context.preferences.filepaths.save_version=0
def linkgroup(s):
    c=bpy.data.collections.new(s);bpy.context.scene.collection.children.link(c);return c
def geometry(coll,name,p,t,color,flip=True):
    m=bpy.data.meshes.new(name)
    F=t[:,::-1] if flip else t
    m.from_pydata((p@D*.001).tolist(),[],F.tolist());m.update()
    ob=bpy.data.objects.new(name,m);coll.objects.link(ob);ob.color=(*color,1.)
    mat=bpy.data.materials.new(name+' • study');mat.diffuse_color=(*color,1.);mat.roughness=.54;ob.data.materials.append(mat)
    return ob
def actual(n,fbx,variant):
    four=variant=='FourFinger_R2'
    prefix=n if four else n+'_three'
    setup(n)
    bpy.context.scene['version']=variant
    # The donor FBX is never saved over. Preserve face order, source material slots and UVs.
    ob=read(fbx)[0];me=ob.data
    world=ob.matrix_world.copy();native=np.array([(world@x.co)[:] for x in me.vertices])*1000.
    mapping=np.load(source/(n+'_native.npz'))
    if abs(native-mapping['original']).max()>.001:raise ValueError('Donor has changed')
    M=mapping['transform'];tr=mapping['translation']
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active=ob
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    me.transform(world);ob.parent=None;ob.matrix_world=Matrix.Identity(4)
    # Store the grip in the fit frame. A reversible shape key keeps the original surface editable.
    g0=(native@M+tr)@D*.001
    g1=((native+mapping['offset' if four else 'offset3'])@M+tr)@D*.001
    me.vertices.foreach_set('co',np.ascontiguousarray(g0,'f').ravel());me.update()
    ob.name='01 • Resonance Gen 2  /  original UVs'
    ob.color=(.88,.424,.124,1)
    ob.shape_key_add(name='Original')
    K=ob.shape_key_add(name=('Four finger relief' if four else 'Three finger relief'))
    K.data.foreach_set('co',np.ascontiguousarray(g1,'f').ravel());K.value=1.
    ob['shape_key_note']='Original attachment crown locked. The shape key changes only the grip opening and adjoining web.'
    ob['donor']=str(fbx.relative_to(root)).replace(chr(92),'/')
    ob['editable_fit']=True
    for i,mat in enumerate(me.materials):
        if mat:mat.diffuse_color=(.22,.13,.06,1.) if i else (.85,.41,.105,1.)
    hand=linkgroup('02 • Hand and controls')
    rigdata=bpy.data.armatures.new('V9 • Support')
    rig=bpy.data.objects.new('Left arm  /  27 joints',rigdata)
    hand.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    rigdata.display_type='STICK';rig.show_in_front=True
    data=np.load(w/f'{prefix}_arm_skin.npz')
    bones=data['names'].tolist();parents=data['parent'];rest=data['rest'];target=data['target']
    bpy.ops.object.mode_set(mode='EDIT')
    arm=[]
    for i,label in enumerate(bones):
        b=rigdata.edit_bones.new(label)
        c=into(rest[i]);b.head=c.translation
        children=[j for j,p in enumerate(parents) if p==i]
        main={'clavicle_l':'upperarm_l','upperarm_l':'lowerarm_l','lowerarm_l':'hand_l','hand_l':'middle_01_l'}.get(label)
        if main:b.tail=into(rest[bones.index(main)]).translation
        elif children:b.tail=into(rest[children[0]]).translation
        elif i>=7:b.tail=b.head+(b.head-arm[parents[i]].head).normalized()*.018
        else:b.tail=b.head+(into(rest[7 if i>=4 else 4]).translation-b.head).normalized()*.025
        if b.length<.0001:b.tail=b.head+Vector((0.,.01,0.))
        if parents[i]>=0:b.parent=arm[parents[i]]
        b.align_roll(c.to_3x3().col[2]);b.use_connect=False;arm.append(b)
    bpy.ops.object.mode_set(mode='OBJECT')
    bind=[rigdata.bones[k].matrix_local.copy() for k in bones]
    matrices=[into(target[i])@into(rest[i]).inverted()@bind[i] for i in range(len(bones))]
    for i,k in enumerate(bones):
        pb=rig.pose.bones[k];j=parents[i]
        b0=bind[j].inverted()@bind[i] if j>=0 else bind[i]
        b1=matrices[j].inverted()@matrices[i] if j>=0 else matrices[i]
        pb.matrix_basis=b0.inverted()@b1
    rig.select_set(False)
    for k in ('skin','gloves'):
        info=np.load(w/f'{prefix}_arm_{k}.npz')
        obj=geometry(hand,('Glove • fitted' if k=='gloves' else 'Arm • bare skin'),info['v'],info['f'],(.125,.58,.51) if k=='gloves' else (.52,.36,.27))
        obj.data.polygons.foreach_set('use_smooth',np.ones(len(obj.data.polygons),bool))
        weights=info['weight']
        for i,label in enumerate(bones):
            vg=obj.vertex_groups.new(name=label)
            for v in np.flatnonzero(weights[:,i]>.000001):vg.add([int(v)],float(weights[v,i]),'REPLACE')
        am=obj.modifiers.new('Left arm • LBS','ARMATURE');am.object=rig;am.use_deform_preserve_volume=False
        bpy.context.view_layer.update()
        evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        pts=np.empty((len(info['v']),3),'f');evaluated.vertices.foreach_get('co',pts.ravel())
        gap=np.linalg.norm(pts@D*1000-info['posed'],axis=1)
        if gap.max()>.02:raise ValueError('Rig does not reproduce target: '+str(gap.max()))
        print('POSE',n,k,gap.max(),flush=True)
        if k=='gloves':obj.hide_set(True);obj.hide_render=True
    ref=linkgroup('03 • Receiver contact guide only')
    d=work/n;center=(g0.max(0)+g0.min(0))*.5
    vv,tt=trim(*raw(d/'body.bin'),center@D*1000-[102,210,95],center@D*1000+[102,240,130])
    receiver=geometry(ref,'Grip area • no export',vv,tt,(.195,.25,.32));receiver.hide_select=True
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active
            a.clip_start=.0004;a.clip_end=50;a.shading.color_type='OBJECT';a.overlay.show_overlays=False
            a.region_3d.view_distance=.244;a.region_3d.view_location=Vector(center)+Vector((-.034,-.026,-.015))
            a.region_3d.view_rotation=Vector((-.58,.89,.39)).to_track_quat('-Z','Y')
            a.region_3d.view_perspective='ORTHO'
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(source/(n+'_'+variant+'.blend')),compress=True,relative_remap=True)
for name,path in zip(NAMES,fbxpaths):
    for v in ['FourFinger_R2','ThreeFinger_Wrist_R2']:actual(name,path,v)
