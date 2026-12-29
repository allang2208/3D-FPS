"""Bind R5 exterior to the current seven production rigs, retaining their own arm keys."""
from pathlib import Path
import bpy, bmesh, json, math, re, sys, time
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
import game_atlas
import numpy as np
from io_scene_fbx import export_fbx_bin as fbx

# Same contract as DesertEagleFerro/Game_R2. The FBX blend-shape pose is mesh-only
# and can disagree with the skin pose in UE Interchange. Write one cluster frame,
# solving the offset from the actual double-precision link instead of an inverted float.
base_pose=fbx.fbx_data_bindpose_element
base_array=fbx.elem_data_single_float64_array
bind={}
def cluster_pose(*args,**kwargs):
    if len(args)==4:return
    matrices=base_pose(*args,**kwargs)
    elements=args[0].elems
    if elements[-1].id!=b'Pose':raise RuntimeError('Unexpected FBX bind layout')
    elements.pop()
    bind['object']=np.array(matrices[0],dtype=np.float64)
    return matrices
def cluster_array(owner,key,data,*args,**kwargs):
    if key==b'Transform' and 'object' in bind:
        bind['cluster']=owner
        return
    if key==b'TransformLink' and bind.get('cluster') is owner:
        link=np.asarray(data,dtype=np.float64).reshape(4,4).T
        relative=np.linalg.solve(link,bind['object'])
        base_array(owner,b'Transform',relative.T.flatten().tolist())
        del bind['cluster']
    return base_array(owner,key,data,*args,**kwargs)
fbx.fbx_data_bindpose_element=cluster_pose
fbx.elem_data_single_float64_array=cluster_array
base=Path(sys.argv[sys.argv.index('--')+1])
visible_rear='--rear-visibility' in sys.argv
repair=visible_rear or '--slide-repair' in sys.argv
rebuild=repair or '--retopo' in sys.argv
if rebuild:
    import retopo_r1
    production=base/('SlideRepair_R1' if repair else 'Retopo_R1')
    if visible_rear:production=base/'SlideRepair_R2'
    elif repair and '--finish' in sys.argv:production=production/'Finish'
    out=production/'Rigs'
else:out=base/('SkinBind' if '--stage-frame' in sys.argv else 'Rigs')
out.mkdir(parents=True,exist_ok=True)
rigs=json.loads((base/'Hosts/rigs.json').read_text())
parts=json.loads((base.parents[1]/'PitViperV2_20261218/layout.json').read_text())['parts']
art=base.parent/'Model_R5/Model/PitViper2011_VenomBite_R5.blend'
bpy.ops.wm.open_mainfile(filepath=str(art),load_ui=False)
palette=game_atlas.bake(base) if not rebuild and '--stage-frame' not in sys.argv else {k:i for i,k in enumerate(sorted(json.loads((base/'art.json').read_text())['mats']))}
fit={};source_counts=json.loads((base/'Rigs/parts.json').read_text()) if rebuild else {}
# These three pieces are already carried by the live mesh on WPN_root. Transfer
# R5 shading, never paste a second backstrap over the production surface.
reuse=('PV2 / Chassis','PV2 / Grip frame','PV2 / Grip safety')
def reference(key):
    ob=bpy.data.objects[key]
    me=ob.data
    tree=BVHTree.FromPolygons([ob.matrix_world@v.co for v in me.vertices],[tuple(f.vertices) for f in me.polygons])
    return tree,[me.materials[f.material_index].name for f in me.polygons]
frame,grip,backstrap=[reference(k) for k in reuse]
def style(center,polymer):
    layers=[grip] if polymer else [frame,backstrap]
    choices=[]
    for tree,names in layers:
        _,_,index,distance=tree.find_nearest(center)
        choices.append((distance,names[index]))
    return min(choices)[1]
print('VB05 PBR',len(palette),flush=True)
slots=['M_VB05_Body','M_PitViper2011_FactoryCompensator','M_PitViper2011_Magazine_stell','M_VB05_FactoryGrip']
def assign(key):
    if key in parts:
        bone=parts[key]['bone']
        return bone,2 if bone=='WPN_SOCKET_Magazine' else int(key.endswith('Factory compensator'))
    if key.startswith(('R5 • Terminal','R5 / Satin glint','VB / R5 / End stripes')):return 'WPN_Barrel',1
    if key.startswith('SM_PitViper'):return 'WPN_root',3
    if key.startswith(('VB / Fibre','VB / Thin shoe','VB / Housing','VB / Window','VB / Jade fibre','VB / Light falloff','VB / End key','VB / Dark core','VB / Micro ridges','VB / Satin track','VB / Top inlay')):return 'WPN_Barrel',0
    if key.startswith(('VB / Stud','VB / Diamond','VB / Button','Diamond catch')):return 'WPN_MagRelease',0
    if key.startswith(('VB / Bow','VB / Polished looping','VB / Satin separation','Grip accent')):return 'WPN_Trigger',0
    if key.startswith(('VB / Rear','VB / Fender','VB / Wing','VB / Top satin','VB / Thumb','VB / Pivot sleeve','VB / Concentric','VB / Pin','VB / Lacquer','Concentric pivot')):return 'WPN_Safety',0
    if key.startswith(('R4 / Satin paddle','VB / Pivot stain','VB / Reverse medallion','VB / Index deboss')):return 'WPN_SlideRelease',0
    if key.startswith(('VB / R5 / Register','VB / R5 / Gauge','VB / Index stud','VB / Satin incision','Satin heel','Rakers','Etching / PIT')):return 'WPN_root',0
    return 'WPN_Slide',0

V=[];F=[];N=[];UV=[];M=[];weights=defaultdict(list);recipe={}
deps=bpy.context.evaluated_depsgraph_get()
for o in list(bpy.context.scene.objects):
    if o.type not in ('CURVE','MESH'):continue
    key=re.sub(r'\.\d+$','',o.name)
    if key in reuse or key=='Continuous black micrograin':continue
    bone,slot=assign(o.name if o.name in parts else key)
    if o.type=='CURVE':
        o.data.bevel_resolution=0
        o.data.resolution_u=2
    if rebuild and retopo_r1.prepare(o,key):continue
    if key.startswith(('Bubble','Rim glint','Decorative collar','R5 • Terminal','VB / ','SM_PitViper','Satin heel','Rakers','Etching /')) and o.type=='MESH':
        mod=o.modifiers.new('Game silhouette','DECIMATE')
        mod.ratio=(.11 if key.startswith(('Bubble','Rim glint')) else .21 if key.startswith(('Decorative collar','VB / Wing grooves','VB / R5 / Gauge')) else .36 if key.startswith(('R5 • Terminal','SM_PitViper','VB /','Satin heel')) else .44)
        mod.use_collapse_triangulate=True
        if key.startswith('SM_PitViper'):mod.ratio=.65
        if key.startswith('Etching /'):mod.ratio=.23
        if key.startswith('VB / R5 /'):mod.ratio=.52
    if key.startswith(('Bubble','Rim glint')) and o.type=='MESH':mod.ratio=.055
# Resolve the modifier graph once, before copying any evaluated vertex buffers.
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
for o in list(bpy.context.scene.objects):
    if o.type not in ('CURVE','MESH'):continue
    key=re.sub(r'\.\d+$','',o.name)
    if key in reuse or key=='Continuous black micrograin':continue
    bone,slot=assign(o.name if o.name in parts else key)
    deps=bpy.context.evaluated_depsgraph_get()
    ev=o.evaluated_get(deps)
    me=bpy.data.meshes.new_from_object(ev,depsgraph=deps)
    if not me.polygons:continue
    me.transform(o.matrix_world);me.update()
    if repair and o.name=='PV2 / Slide and sights':
        # Use the same rigid slide bone and atlas as the previous production version.
        # Copy the unaffected corners exactly. Do not run simplification over the repair.
        with np.load(production/'repair.npz') as fixed:
            verts,tris,shading,styles=(fixed[k] for k in ('v','t','n','mat'))
        start=len(V)
        V.extend(tuple(p) for p in verts.tolist())
        weights[bone].extend(range(start,len(V)))
        for t,ns,idx in zip(tris.tolist(),shading.tolist(),styles.tolist()):
            a,b,c=[Vector(V[start+i]) for i in t]
            normal=(b-a).cross(c-a).normalized()
            material=me.materials[idx].name
            F.append(tuple(start+i for i in t));M.append(slot)
            for vi,vec in zip(t,ns):
                N.append(tuple(vec))
                UV.append(game_atlas.uv(material,V[start+vi],normal,palette))
        recipe[o.name]=[bone,slots[slot],len(tris)]
        fit[o.name]=dict(before=17644 if visible_rear else len(me.loop_triangles),after=len(tris),
                         method='one-sided housing and sight heels' if visible_rear else 'rear seat, matched boundaries')
        continue
    if rebuild:
        if o.matrix_world.to_3x3().determinant()<0:me.flip_normals()
        stage=fit.setdefault(o.name,dict(before=source_counts[o.name][2]))
        me=retopo_r1.refit(me,key,stage)
        stage['after']=len(me.loop_triangles)
    start=len(V)
    V.extend(tuple(v.co) for v in me.vertices)
    weights[bone].extend(range(start,len(V)))
    normals=me.corner_normals
    for t in me.loop_triangles:
        f=me.polygons[t.polygon_index]
        material='Micrograin' if slot==3 else me.materials[f.material_index].name
        F.append(tuple(start+v for v in t.vertices))
        M.append(slot)
        for li,vi in zip(t.loops,t.vertices):
            N.append(tuple(normals[li].vector))
            UV.append(game_atlas.uv(material,V[start+vi],f.normal,palette))
    recipe[o.name]=[bone,slots[slot],len(me.loop_triangles)]
if rebuild:
    (out/'fit.json').write_text(json.dumps(fit,indent=1))
print('VB05 R5 shell',len(V),len(F),flush=True)
(out/'parts.json').write_text(json.dumps(recipe,indent=1))
if '--parts-only' in sys.argv:
    print('VB05 geometry pass complete',flush=True)
    sys.exit(0)
def bind_host(key,record):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(base/'Hosts'/(key+'.fbx')),use_anim=False)
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    ref=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    host=ref.data
    root=ref.matrix_world.inverted()@arm.matrix_world@arm.data.bones['WPN_root'].matrix_local@Matrix.Scale(.001,4)
    inv=root.inverted()
    bm=bmesh.new();bm.from_mesh(host)
    group=bm.verts.layers.deform.active
    root_idx=ref.vertex_groups['WPN_root'].index
    # Retain the fixed, weighted frame underneath the new artwork, and the original rigged hands.
    def keep(f):
        return f.material_index in (0,1,2,12) or (f.material_index==9 and all(v[group].get(root_idx,0)>.99 for v in f.verts))
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if not keep(f)],context='FACES')
    shapes=list(bm.verts.layers.shape.values())
    uvs=bm.loops.layers.uv.verify()
    touched=set()
    for f in bm.faces:
        if f.material_index<3:continue
        for v in f.verts:
            if v in touched:continue
            touched.add(v)
            p=inv@v.co
            if p.y<-85.5:
                # Match the R2 stretch and the R5 carrier translation on the graphic field only.
                p.y-=222.02*.061*min(1.,(-p.y-85.5)/26)
                if p.y<-104:p.y-=241.78*.048
                dv=root@p-v.co
                v.co+=dv
                for layer in shapes:v[layer]+=dv
    bm.normal_update()
    for f in bm.faces:
        if f.material_index<3:continue
        n=inv.to_3x3()@f.normal
        c=inv@f.calc_center_median()
        name=style(c,f.material_index==12)
        if f.material_index==9 and abs(n.normalized().x)>.978 and abs(c.x)>11.84:
            coords=[inv@v.co for v in f.verts]
            if min(p.y for p in coords)<-30 and max(p.y for p in coords)>-60 and min(p.z for p in coords)<12.26 and max(p.z for p in coords)>5.68:
                name='R4 / engraving_left' if c.x>0 else 'R4 / engraving_right'
        f.material_index=3
        for loop in f.loops:loop[uvs].uv=game_atlas.uv(name,inv@loop.vert.co,n,palette)
    bm.to_mesh(host);bm.free();host.update()
    for i in range(len(host.materials)-1,3,-1):host.materials.pop(index=i)
    mats=[bpy.data.materials.new(s) for s in slots]
    host.materials[3]=mats[0]
    for mat in mats[1:]:host.materials.append(mat)
    cloth=[entry['slot'] for entry in record['materials'][:3]]
    for i,name in enumerate(cloth):host.materials[i].name=name
    shell=bpy.data.meshes.new('VB05')
    shell.from_pydata(V,[],F,shade_flat=False)
    for m in mats:shell.materials.append(m)
    shell.polygons.foreach_set('material_index',M)
    shell.transform(root)
    shell.update()
    layer=shell.uv_layers.new(name=host.uv_layers.active.name)
    layer.data.foreach_set('uv',[x for pair in UV for x in pair])
    normalmat=root.to_quaternion()
    shell.normals_split_custom_set([normalmat@Vector(n) for n in N])
    mesh=bpy.data.objects.new('VB05',shell)
    bpy.context.scene.collection.objects.link(mesh);mesh.matrix_world=ref.matrix_world.copy()
    for bone,verts in weights.items():
        if bone not in arm.data.bones:raise ValueError(key+' '+bone)
        mesh.vertex_groups.new(name=bone).add(verts,1.,'REPLACE')
    bpy.ops.object.select_all(action='DESELECT')
    ref.select_set(True);mesh.select_set(True);bpy.context.view_layer.objects.active=ref
    bpy.ops.object.join()
    parent=arm.parent
    name=parent.name if parent else arm.name.split('.')[0]
    mw,rmw=arm.matrix_world.copy(),ref.matrix_world.copy()
    if parent:
        arm.parent=None;arm.matrix_world=mw;ref.matrix_world=rmw
        bpy.data.objects.remove(parent,do_unlink=True)
    ref.name=name+'_Mesh';arm.name=name;arm.data.name=name+'_Rig'
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True);ref.select_set(True);bpy.context.view_layer.objects.active=arm
    dest=out/('SK_VB05_'+key+'.fbx')
    if rebuild and key=='single':
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(out/('VB05_Repaired_Single.blend' if repair else 'VB05_Retopo_Single.blend')),compress=True)
    bind.clear()
    bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={'ARMATURE','MESH'},use_mesh_modifiers=False,mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,use_tspace=True,axis_forward='-Y',axis_up='Z',path_mode='STRIP')
    print('VB05',key,len(host.loop_triangles),len(host.shape_keys.key_blocks)-1,[m.name for m in host.materials],flush=True)
    return dict(source=record['ue_path'],skeleton=record['skeleton'],target='/Game/Weapons/PitViper2011/VenomBite_R5/'+dest.stem,slots=cloth+slots,source_keys=len(record['morphs']),triangles=len(host.loop_triangles))
manifest={key:bind_host(key,rec) for key,rec in rigs.items()}
(out/'hosts.json').write_text(json.dumps(manifest,indent=2))
