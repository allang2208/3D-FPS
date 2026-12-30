"""Transplant only rigid body modules; preserve the six UE arm donors' morphs and their native rest frames."""
from pathlib import Path
import sys,bpy,bmesh,json
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).parent))
from paths import out,WORK,DEST,donor
hosts=json.loads((donor/'LiveHands/donors.json').read_text())
names=json.loads((WORK/'parts.json').read_text())
receipt={}
for key,meta in hosts.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(donor/'LiveHands'/(key+'.fbx')),ignore_leaf_bones=False,
                            use_custom_normals=True,use_anim=False)
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    ref=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    def bone(n):return arm.matrix_world@arm.data.bones['WPN_'+n].matrix_local
    origin=bone('root').translation;tip=bone('SOCKET_Muzzle').translation
    x=(bone('Barrel').translation-tip).normalized()
    z=(tip-origin-x*(tip-origin).dot(x)).normalized();y=z.cross(x).normalized()
    W=Matrix((x,y,z)).transposed().to_4x4();W.translation=origin
    scale=(bone('FrontSight').translation-bone('RearSight').translation).length/.166
    W=W@Matrix.Scale(scale,4)
    def rootcoord(v):
        return list((bone('root').inverted()@(W@Vector(v)))*100*arm.matrix_world.to_scale().x)
    print('Source',key,arm.name,'scale',scale,'frame',W,'Bone frame',bone('root').inverted()@W,flush=True)
    for i,m in enumerate(ref.data.materials):m.name=meta['slots'][i]
    mat={m.name:m for m in ref.data.materials}
    src_idx=ref.vertex_groups.get('WPN_Bullet')
    cartridge={v.index for v in ref.data.vertices if src_idx and any(a.group==src_idx.index and a.weight>.5 for a in v.groups)}
    bpy.ops.object.select_all(action='DESELECT');ref.select_set(True);bpy.context.view_layer.objects.active=ref
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm=bmesh.from_edit_mesh(ref.data);bm.verts.index_update()
    for f in bm.faces:
        f.select=f.material_index in (0,1,2) and not all(v.index in cartridge for v in f.verts)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type='FACE');bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.mesh.select_loose();bpy.ops.mesh.delete(type='VERT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for label in ['M_P18_Body','M_P18_Sensor','M_P18_Grip']:
        mat[label]=bpy.data.materials.new(label);ref.data.materials.append(mat[label])
    with bpy.data.libraries.load(str(DEST/'P18_BodyModules.blend'),link=False) as (db,dd):dd.objects=list(names)
    bits=list(dd.objects)
    mag=next(o for o in bits if o['slot']=='M_G18_Magazine')
    spare=mag.copy();spare.data=mag.data.copy();spare['slot']='M_G18_ReserveMagazine';spare['bone']='X13_MagazineB'
    bits.append(spare)
    inv=ref.matrix_world.inverted()
    for ob in bits:
        bpy.context.scene.collection.objects.link(ob)
        ob.data.materials.clear();ob.data.materials.append(mat[ob['slot']])
        for poly in ob.data.polygons:poly.material_index=0
        ob.data.uv_layers[0].name=ref.data.uv_layers[0].name
        ob.data.transform(inv@W@ob.matrix_world);ob.matrix_world=ref.matrix_world.copy()
        vg=ob.vertex_groups.new(name=arm.data.bones[ob['bone']].name)
        vg.add(list(range(len(ob.data.vertices))),1.,'REPLACE')
        ob.select_set(True)
    ref.select_set(True);bpy.context.view_layer.objects.active=ref
    bpy.ops.object.join()
    wrapper=arm.parent
    if wrapper:
        a,b=arm.matrix_world.copy(),ref.matrix_world.copy()
        root=wrapper.name;arm.parent=None;arm.matrix_world=a;ref.matrix_world=b
        bpy.data.objects.remove(wrapper,do_unlink=True);arm.name=root;arm.data.name=root+'_Bones'
    stem='SK_G18_Pulse18_'+key
    ref.name=stem+'_Skin'
    bpy.ops.object.select_all(action='DESELECT');ref.select_set(True);arm.select_set(True)
    bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.fbx(filepath=str(out('Rigs')/(stem+'.fbx')),object_types={'MESH','ARMATURE'},
        use_selection=True,bake_anim=False,add_leaf_bones=False,axis_forward='-Y',axis_up='Z',
        use_mesh_modifiers=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
    receipt[key]=dict(asset=stem,source=meta['pkg'],materials=[m.name for m in ref.data.materials],
        scale=scale,frame=[list(v) for v in W],morphs=len(ref.data.shape_keys.key_blocks)-1 if ref.data.shape_keys else 0)
    (DEST/'rigs.json').write_text(json.dumps(receipt,indent=2))
