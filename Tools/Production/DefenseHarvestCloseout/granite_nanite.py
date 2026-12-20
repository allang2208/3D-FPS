"""Four surface granite meshes only. Preserve collision, material slots and source LODs."""
import unreal as u, os,json,hashlib,shutil
from pathlib import Path
root=Path(os.environ["FPS_CLOSEOUT"]).resolve()
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert project == root/'Host'
ed=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
names=[f"/Game/WorldGeneration/TemperateHills/OreRocks/SM_LS_Rock_0{i}A_Stone" for i in range(4)]
baseline={r["asset"]:r for r in json.loads((root/'meshes.json').read_text(encoding='utf8'))}
write=os.environ['FPS_REPORT']=='author'
assets=[]
for name in names:
    before=baseline[name]
    rel=name[6:]+'.uasset'
    f=project/'Content'/rel
    mesh=u.load_asset(name)
    if not isinstance(mesh,u.StaticMesh):raise ValueError(name)
    ns=mesh.get_editor_property("nanite_settings")
    if write:
        origin=root/'Before'/rel
        origin.parent.mkdir(parents=True,exist_ok=True)
        if not origin.exists():shutil.copy2(f,origin)
        assert all("OPAQUE" in m["blend"] for m in before["materials"])
        ns.enabled=True
        ns.explicit_tangents=True
        ns.keep_percent_triangles=1.0
        ns.generate_fallback=u.NaniteGenerateFallback.ENABLED
        ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles=1.
        mesh.set_editor_property("nanite_settings",ns)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh,False):raise RuntimeError("save "+name)
    box=mesh.get_bounding_box()
    lods=ed.get_lod_count(mesh)
    data=dict(asset=name,nanite=ns.enabled,explicit_tangents=ns.explicit_tangents,keep=ns.keep_percent_triangles,
        fallback=ns.fallback_percent_triangles, fallback_mode=str(ns.generate_fallback),
        convex=ed.get_convex_collision_count(mesh),min_z=round(box.min.z,3),lods=lods,
        size_cm=[round(z,2) for z in (box.max-box.min).to_tuple()],triangles=[mesh.get_num_triangles(i) for i in range(lods)],
        material=mesh.get_material(0).get_path_name(),sha256=hashlib.sha256(f.read_bytes()).hexdigest(),bytes=f.stat().st_size)
    assert data["nanite"] and data["explicit_tangents"] and data["keep"]==1. and data["fallback"]==1.
    assert data["convex"]==before["convex"] and data["material"]==before['materials'][0]['material']
    assert data["size_cm"]==before["size_cm"] and data["min_z"]==before["min_z"] and lods==4
    assets.append(data)
    u.log("CLOSEOUT "+str(data))
(root/(os.environ['FPS_REPORT']+'.json')).write_text(json.dumps(assets,ensure_ascii=False,indent=2),encoding="utf8")
