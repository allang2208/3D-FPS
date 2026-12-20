"""Headless UE 5.8 import for the 「幽灵蔷薇 (`ghostRose`)」 soil mound.

  Meshes/SM_HM_GRS_SoilMound: Non-Nanite polar height-map mound (LOD0 + Blender LOD1/LOD2), approved hedge-maze nursery
  soil material M_HM_A24_Nursery (world-space wet mud / loam / humus, vertex color R=mound G=edge moss B=furrow AO,
  +0 new textures), real-triangle walkable collision (CTF_USE_COMPLEX_AS_SIMPLE) like the nursery beds.
"""
import json
from pathlib import Path

import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-GhostRose")
MAN = json.loads((PROD / "soil_mound_manifest_v1.json").read_text(encoding="utf-8"))
DST = "/Game/Dungeons/HedgeMaze/GhostRose/Meshes"
NAME = "SM_HM_GRS_SoilMound"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
EAL = u.EditorAssetLibrary
ATS = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

mat = u.load_asset(MAN["material"])
assert mat, f"approved soil material missing: {MAN['material']}"

o = u.FbxImportUI()
o.import_mesh = True
o.import_textures = False
o.import_materials = False
o.import_as_skeletal = False
o.automated_import_should_detect_type = False
o.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
d = o.static_mesh_import_data
d.combine_meshes = True
d.auto_generate_collision = False
d.remove_degenerates = False
d.build_nanite = False
d.generate_lightmap_u_vs = True
d.convert_scene = True
d.convert_scene_unit = False
d.import_uniform_scale = 100.0
d.vertex_color_import_option = u.VertexColorImportOption.REPLACE
d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
d.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

pkg = f"{DST}/{NAME}"
# Re-import in place (no delete) so a live editor keeps references valid.
t = u.AssetImportTask()
t.filename = MAN["fbx"]
t.destination_path = DST
t.destination_name = NAME
t.replace_existing = True
t.automated = True
t.save = False
t.options = o
ATS.import_asset_tasks([t])
sm = u.load_asset(pkg)
assert sm, "soil mound import failed"
for i, f in enumerate(MAN["lod_fbx"], start=1):
    assert SM_SUB.import_lod(sm, i, f) >= 0, f"LOD{i} import failed"
for i in range(len(sm.get_editor_property("static_materials"))):
    sm.set_material(i, mat)
SM_SUB.remove_collisions(sm)
body = sm.get_editor_property("body_setup")
body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
sm.set_editor_property("body_setup", body)
sm.modify()
try:
    sm.post_edit_change()
except Exception:
    pass
EAL.save_loaded_asset(sm, False)
b = sm.get_bounds()
size = [round(float(b.box_extent.x * 2), 1), round(float(b.box_extent.y * 2), 1), round(float(b.box_extent.z * 2), 1)]
tris = [int(sm.get_num_triangles(i)) for i in range(int(sm.get_num_lods()))]
receipt = {"status": "PASS", "asset": pkg, "nanite": False, "lod_tris": tris, "size_cm": size, "material": MAN["material"],
           "collision": "CTF_USE_COMPLEX_AS_SIMPLE"}
(PROD / "soil_mound_ue5_receipt_v1.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"[SOIL] {receipt}")
print("GHOST_ROSE_SOIL_UE5_IMPORT_PASS")
