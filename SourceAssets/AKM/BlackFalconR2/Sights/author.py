"""Retain the original skinned AKM mesh and translate only the measured sight artwork."""
import array
import hashlib
import json
import os
from pathlib import Path
import unreal as ue


OUT=Path(os.environ["BF_IRON_WORK"])
data=json.loads((OUT/"author.json").read_text())
SOURCE=data["asset"].split(".",1)[0]
TARGET=data["target"]
G=ue.GeometryScript_AssetUtils
Q=ue.GeometryScript_MeshQueries
L=ue.GeometryScript_List


def attrs(sk):
    return [(str(m.material_slot_name),m.material_interface.get_path_name() if m.material_interface else None)
            for m in sk.materials]


def sockets_only(mesh):
    return [o for o in ue.ObjectIterator(ue.SkeletalMeshSocket) if o.get_outer()==mesh]


def save():
    src=ue.load_asset(SOURCE)
    mesh=ue.load_asset(TARGET) if ue.EditorAssetLibrary.does_asset_exist(TARGET) else ue.EditorAssetLibrary.duplicate_asset(SOURCE,TARGET)
    if not mesh:raise ValueError("Cannot duplicate native AKM")
    changes={tuple(map(int,k.split(","))):v for k,v in json.loads((OUT/"vertices.json").read_text()).items()}
    up=ue.Vector(*data["root_space_up"])
    subsystem=ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    lods=subsystem.get_lod_count(src)
    if lods!=1:raise ValueError("Unexpected source AKM LOD count "+str(lods))
    read=ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.SOURCE_MODEL)
    dm,status=G.copy_mesh_from_skeletal_mesh(src,ue.DynamicMesh(),ue.GeometryScriptCopyMeshFromAssetOptions(),read)
    if status!=ue.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError("No native source mesh")
    _,p,_=Q.get_all_vertex_positions(dm,False)
    positions=L.convert_vector_list_to_array(p)
    matched=set()
    total=0
    for i,pos in enumerate(positions):
        key=tuple(round(f*1000) for f in (pos.x,pos.y,pos.z))
        delta=changes.get(key)
        if delta is None:continue
        matched.add(key);total+=1
        ue.GeometryScript_MeshEdits.set_vertex_position(dm,i,pos+up*delta,True)
    if len(matched)<.99*len(changes):raise ValueError(f"Source/render position mismatch {len(matched)} of {len(changes)}")
    opts=ue.GeometryScriptCopyMeshToAssetOptions(replace_materials=False,enable_recompute_normals=False,
              enable_recompute_tangents=False,bone_hierarchy_mismatch_handling=ue.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    _,status=G.copy_mesh_to_skeletal_mesh(dm,mesh,opts,ue.GeometryScriptMeshWriteLOD())
    if status!=ue.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError("Cannot save translated mesh")
    # SETNOPEC is the stock editor's object-scoped reflected property importer.
    # Mesh-owned sockets avoid editing the Skeleton shared by all rifle appearances.
    existing=sockets_only(mesh)
    for name,point in data["sockets"].items():
        socket=ue.new_object(ue.SkeletalMeshSocket,outer=mesh,name=name)
        ue.SystemLibrary.execute_console_command(None,"SETNOPEC "+socket.get_path_name()+" SocketName "+name)
        socket.set_socket_parent(mesh,"WPN_root")
        socket.set_editor_property("relative_location",ue.Vector(*point))
        existing.append(socket)
    paths="("+",".join('"/Script/Engine.SkeletalMeshSocket\''+s.get_path_name()+'\'"' for s in existing)+")"
    ue.SystemLibrary.execute_console_command(None,"SETNOPEC "+mesh.get_path_name()+" Sockets "+paths)
    for name in data["sockets"]:
        if not mesh.find_socket(name):raise RuntimeError("Could not attach mesh socket "+name+"; "+paths)
    if src.skeleton!=mesh.skeleton or attrs(src)!=attrs(mesh):raise RuntimeError("Native bindings changed")
    if not ue.EditorAssetLibrary.save_loaded_asset(mesh,False):raise RuntimeError("Could not save derived mesh")
    (OUT/"saved.json").write_text(json.dumps({"target":mesh.get_path_name(),"skeleton":mesh.skeleton.get_path_name(),"material_slots":attrs(mesh),
                 "source_vertices":len(positions),"edited_vertices":total,"mapped_unique":len(matched),"source_unique":len(changes),"lods":lods},indent=2),encoding="utf8")


def readback():
    mesh=ue.load_asset(TARGET)
    src=ue.load_asset(SOURCE)
    lod=ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA)
    m,done=G.copy_mesh_from_skeletal_mesh(mesh,ue.DynamicMesh(),ue.GeometryScriptCopyMeshFromAssetOptions(),lod)
    if done!=ue.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError("No saved render LOD0")
    _,points,_=Q.get_all_vertex_positions(m,False)
    _,faces,_=Q.get_all_triangle_indices(m,False)
    points=L.convert_vector_list_to_array(points)
    faces=L.convert_triangle_list_to_array(faces)
    _,materials,valid=ue.GeometryScript_Materials.get_all_triangle_material_i_ds(m) if hasattr(ue.GeometryScript_Materials,"get_all_triangle_material_i_ds") else ue.GeometryScript_Materials.get_all_triangle_material_ids(m)
    if not valid:raise ValueError("The saved LOD has no material map")
    with (OUT/"derived.mat").open("wb") as file:array.array("i",L.convert_index_list_to_array(materials)).tofile(file)
    for name,typ,vals in (("derived.xyz","f",points),("derived.tri","i",faces)):
        with (OUT/name).open("wb") as f:array.array(typ,(n for p in vals for n in (p.x,p.y,p.z))).tofile(f)
    actual={}
    for key,expected in data["sockets"].items():
        s=mesh.find_socket(key)
        if not s or s.get_outer()!=mesh or str(s.bone_name)!="WPN_root":raise ValueError(key)
        p=s.relative_location
        actual[key]=[p.x,p.y,p.z]
        if max(abs(a-b) for a,b in zip(actual[key],expected))>.000001:raise ValueError("Anchor drift")
    if mesh.skeleton!=src.skeleton or attrs(src)!=attrs(mesh):raise RuntimeError("Reopened rig/slots mismatch")
    sb=ue.SkeletonModifier();db=ue.SkeletonModifier()
    sb.set_skeletal_mesh(src);db.set_skeletal_mesh(mesh)
    bones=sb.get_all_bone_names()
    if list(bones)!=list(db.get_all_bone_names()):raise RuntimeError("Bone sequence changed")
    for bone in bones:
        a=sb.get_bone_transform(bone,False);b=db.get_bone_transform(bone,False)
        for x,y,axes in [(a.translation,b.translation,"xyz"),(a.rotation,b.rotation,"xyzw"),(a.scale3d,b.scale3d,"xyz")]:
            if any(abs(getattr(x,t)-getattr(y,t))>1e-5 for t in axes):raise ValueError("Changed rest pose: "+str(bone))
    # GeometryScript's skeletal render-data reader exposes the visible streams
    # but does not copy skin-weight attributes. Read saved source LODs for them.
    source_lod=ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.SOURCE_MODEL)
    original,status=G.copy_mesh_from_skeletal_mesh(src,ue.DynamicMesh(),ue.GeometryScriptCopyMeshFromAssetOptions(),source_lod)
    if status!=ue.GeometryScriptOutcomePins.SUCCESS:raise ValueError("Source weights unavailable")
    derived,status=G.copy_mesh_from_skeletal_mesh(mesh,ue.DynamicMesh(),ue.GeometryScriptCopyMeshFromAssetOptions(),source_lod)
    if status!=ue.GeometryScriptOutcomePins.SUCCESS:raise ValueError("Derived weights unavailable")
    def weights(dm):
        h=hashlib.sha256()
        _,positions,_=Q.get_all_vertex_positions(dm,False)
        for vid in range(len(L.convert_vector_list_to_array(positions))):
            _,ws,valid=ue.GeometryScript_BoneWeights.get_vertex_bone_weights(dm,vid)
            if not valid:raise ValueError("Unweighted native vertex "+str(vid))
            pairs=sorted((int(w.bone_index),round(float(w.weight)*65535)) for w in ws)
            h.update(bytes([len(pairs)]))
            h.update(array.array("H",(v for pair in pairs for v in pair)).tobytes())
        return h.hexdigest()
    weight_hash=weights(original)
    if weight_hash!=weights(derived):raise ValueError("Skinning changed in the saved source LOD")
    optic=ue.load_asset("/Game/Weapons/PSO1Russian20260923/AKM/SM_PSO1_AKM")
    optical,success=G.copy_mesh_from_static_mesh(optic,ue.DynamicMesh(),ue.GeometryScriptCopyMeshFromAssetOptions(),lod)
    if success!=ue.GeometryScriptOutcomePins.SUCCESS:raise ValueError("Missing native AKM PSO artwork")
    _,ov,_=Q.get_all_vertex_positions(optical,False);_,ot,_=Q.get_all_triangle_indices(optical,False)
    for fn,code,vals in (("pso.xyz","f",L.convert_vector_list_to_array(ov)),("pso.tri","i",L.convert_triangle_list_to_array(ot))):
        with (OUT/fn).open("wb") as file:array.array(code,(c for p in vals for c in (p.x,p.y,p.z))).tofile(file)
    (OUT/"readback.json").write_text(json.dumps({"asset":mesh.get_path_name(),"skeleton":mesh.skeleton.get_path_name(),"materials":attrs(mesh),"stable_rest_bones":len(bones),
                "sockets":actual,"render_triangles":len(faces),"render_vertices":len(points),"skin_weights_sha256":weight_hash},indent=2),encoding="utf8")


if os.environ["BF_IRON_PHASE"]=="save":save()
else:readback()
