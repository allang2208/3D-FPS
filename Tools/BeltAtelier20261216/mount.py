"""Dress each existing fit without solving the original binding or fit again."""
import json, struct, gc, os
from pathlib import Path
import unreal as u
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
R=Path('F:/FPSGAMEData/ArtProduction/BeltAtelier20261216')
dest='/Game/Characters/ModularOutfit20260924/BeltAtelier20261216'
E,A=u.EditorAssetLibrary,u.AssetToolsHelpers.get_asset_tools()
G,B,V,L=u.GeometryScript_AssetUtils,u.GeometryScript_BoneWeights,u.GeometryScript_VertexColors,u.GeometryScript_List
jobs=json.loads((R/'sources.json').read_text())
materials=json.loads((R/'finishes.json').read_text())
report=R/'mounted.json'
done=json.loads(report.read_text()) if report.exists() else {}
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError(path)
    return a
def store(asset):
    if not asset or not asset.get_path_name().startswith(dest+'/'):raise RuntimeError('Outside belt tree')
    if not E.save_loaded_asset(asset,False):raise RuntimeError(asset.get_path_name())
def add(dm,folder,sk):
    d=list(struct.iter_unpack('<9f',(folder/'detail.vert').read_bytes()))
    f=list(struct.iter_unpack('<4i',(folder/'detail.tri').read_bytes()))
    base,tri=dm.get_vertex_count(),dm.get_triangle_count()
    weights={}
    if sk:
        for k in {int(v[-1]) for v in d}:
            _,bindings,ok=B.get_vertex_bone_weights(dm,k)
            if not ok or not bindings:raise RuntimeError('Missing attachment at '+str(k))
            weights[k]=bindings
    buf=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*v[:3]) for v in d],normals=[u.Vector(*v[3:6]) for v in d],
        uv0=[u.Vector2D(*v[6:8]) for v in d],triangles=[u.IntVector(*face[:3]) for face in f])
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf,0,True)
    if dm.get_vertex_count()!=base+len(d) or dm.get_triangle_count()!=tri+len(f):raise RuntimeError('Incomplete relief '+str(folder))
    if sk:
        for i,v in enumerate(d):B.set_vertex_bone_weights(dm,base+i,weights[int(v[-1])])
    for i,face in enumerate(f):u.GeometryScript_Materials.set_triangle_material_id(dm,tri+i,face[3],True)
    return len(d)
lookup=[u.LinearColor(0.,g/255.,b/255.,1.) for g in range(256) for b in range(256)]
def dress(dm,folder,sk,swing,lod):
    count=dm.get_vertex_count()
    if swing:
        _,col,ok,_=V.get_mesh_per_vertex_colors(dm,False)
        if not ok:raise RuntimeError('Missing suspension data '+str(folder))
        original=L.convert_color_list_to_array(col)
    fp=folder/(str(lod)+'.gb')
    if not fp.exists() and not sk and lod:
        colors=[lookup[65280]]*count
    else:
        gb=fp.read_bytes()
        if len(gb)!=count*2:raise RuntimeError('Source geometry changed: '+str(fp))
        colors=[lookup[i[0]] for i in struct.iter_unpack('>H',gb)]
        if swing:
            for i,c in enumerate(original):
                if c.r>0:colors[i]=u.LinearColor(c.r,gb[i*2]/255.,gb[i*2+1]/255.,1.)
    if not lod:
        added=add(dm,folder,sk)
        colors.extend([u.LinearColor(1. if swing else 0.,1.,.14,1.)]*added)
    V.set_mesh_per_vertex_colors(dm,L.convert_array_to_color_list(colors))
def make(stem,row):
    src=load(row['path'])
    sk=row['body']!='pickup'
    family=row['family']
    folder=dest+'/'+family+'/'+row['body']
    E.make_directory(folder)
    path=folder+'/'+stem
    obj=load(path) if E.does_asset_exist(path) else A.duplicate_asset(stem,folder,src)
    if not obj:raise RuntimeError('Cannot duplicate '+path)
    slots=list(row['slots'])
    refs=dict(zip(slots,row['materials']))
    extra={'Melee':'Accent_Copper','Tactical':'Accent_Ochre'}.get(family)
    if extra:slots.append(extra)
    mats=[load(materials.get(key) or refs[key]) for key in slots]
    read=G.copy_mesh_from_skeletal_mesh if sk else G.copy_mesh_from_static_mesh
    write=G.copy_mesh_to_skeletal_mesh if sk else G.copy_mesh_to_static_mesh
    options=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=slots,
        enable_recompute_normals=False,enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    tris=[]
    for lod in range(3):
        mode=u.GeometryScriptMeshReadLOD(lod_index=lod)
        if not sk and lod:mode=u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=lod)
        dm,status=read(src,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),mode)
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Source '+stem+' '+str(lod))
        dress(dm,R/'Relief'/stem,sk,sk and family=='Quiver',lod)
        tris.append(dm.get_triangle_count())
        _,status=write(dm,obj,options,u.GeometryScriptMeshWriteLOD(lod_index=lod))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Write '+stem+' '+str(lod))
        del dm
    E.set_metadata_tag(obj,'EquipmentDefinition',row['item'])
    E.set_metadata_tag(obj,'BeltAtelierSource',row['path'])
    E.set_metadata_tag(obj,'BeltAtelierRevision','R1')
    if sk:
        # Complete asynchronous builds before saving the derived section keys.
        for lod in range(3):
            built,status=G.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=lod))
            if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Building '+stem)
            del built
    store(obj)
    return dict(path=obj.get_path_name(),triangles=tris,slots=slots)
def order(k):return (not k.startswith('SM_'),not k.endswith('_default'),k)
for idx,k in enumerate(sorted(jobs,key=order)):
    if k in done:continue
    done[k]=make(k,jobs[k])
    tmp=report.with_suffix('.tmp')
    tmp.write_text(json.dumps(done,indent=2))
    os.replace(tmp,report)
    u.log(f'ATELIER MOUNT {idx+1}/{len(jobs)} {k}')
    if idx%3==2:gc.collect();u.SystemLibrary.collect_garbage()
u.log('ATELIER MOUNTED '+str(len(done)))
