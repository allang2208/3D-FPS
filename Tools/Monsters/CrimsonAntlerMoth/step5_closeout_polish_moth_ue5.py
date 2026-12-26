import sys, unreal as u

ROOT = "/Game/Monsters/CrimsonAntlerMoth"
EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

reg = u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()

# 1. Clamp T_Moth_BaseColor to 2K (character standard: -8 MiB VRAM vs 4K) & save BEFORE loading SK!
t_base = u.load_asset(f"{ROOT}/Textures/T_Moth_BaseColor")
assert t_base is not None, "Missing T_Moth_BaseColor"
t_base.set_editor_property("max_texture_size", 2048)
t_base.set_editor_property("never_stream", False)
assert EAL.save_loaded_asset(t_base, False), "Failed saving T_Moth_BaseColor"
u.log(f"[MOTH-CLOSEOUT] Saved T_Moth_BaseColor max_texture_size={t_base.get_editor_property('max_texture_size')} never_stream={t_base.get_editor_property('never_stream')}")

# 2. Author & persist USkeletalMeshLODSettings DataAsset (DA_Moth_LOD) so UE 5.8 persists real non-zero ScreenSize on cold reload!
pol_path = f"{ROOT}/DA_Moth_LOD"
if EAL.does_asset_exist(pol_path):
    pol = u.load_asset(pol_path)
else:
    factory = u.DataAssetFactory()
    factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
    pol = TOOLS.create_asset("DA_Moth_LOD", ROOT, u.SkeletalMeshLODSettings, factory)
assert pol is not None, "Failed creating DA_Moth_LOD"

groups = []
for frac, screen in ((1.0, 1.0), (0.35, 0.35), (0.17, 0.14)):
    g = u.SkeletalMeshLODGroupSettings()
    red = g.get_editor_property("reduction_settings")
    for k, v in dict(
        base_lod=0,
        num_of_triangles_percentage=frac,
        num_of_vert_percentage=frac,
        max_bones_per_vertex=8,
        enforce_bone_boundaries=True,
        merge_coincident_vert_bones=False,
        welding_threshold=0.0,
        recalc_normals=False,
        lock_edges=True,
    ).items():
        try:
            red.set_editor_property(k, v)
        except Exception:
            pass
    g.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
    g.set_editor_property("reduction_settings", red)
    groups.append(g)
pol.set_editor_property("lod_groups", groups)
assert EAL.save_loaded_asset(pol, False), "Failed saving DA_Moth_LOD"
u.log(f"[MOTH-CLOSEOUT] Saved {pol_path} with 3 LOD groups (1.00 / 0.35 / 0.14)")

# 3. Bind DA_Moth_LOD to SK_CrimsonAntlerMoth, regenerate 3 LODs with policy applied, re-bind material & author 17-body PhysicsAsset!
sk = u.load_asset(f"{ROOT}/SK_CrimsonAntlerMoth")
mi = u.load_asset(f"{ROOT}/Materials/MI_CrimsonAntlerMoth")
assert sk is not None and mi is not None, "Missing SK_CrimsonAntlerMoth or MI_CrimsonAntlerMoth"

sk.set_editor_property("lod_settings", pol)
assert SK_SUB.regenerate_lod(sk, 3, True, False), "regenerate_lod with DA_Moth_LOD failed!"
u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

slots = list(sk.get_editor_property("materials"))
for i, sl in enumerate(slots):
    sl.material_slot_name = u.Name("MI_CrimsonAntlerMoth")
    sl.material_interface = mi
    slots[i] = sl
sk.set_editor_property("materials", slots)

ok_phys = u.CrimsonAntlerMoth.prepare_moth_physics(sk)
assert ok_phys, "PrepareMothPhysics returned False!"

pa = sk.get_editor_property("physics_asset")
assert pa is not None, "PhysicsAsset missing on SK_CrimsonAntlerMoth"
assert EAL.save_loaded_asset(pa, False), "Failed saving SK_CrimsonAntlerMoth_PhysicsAsset"
assert EAL.save_loaded_asset(sk, False), "Failed saving SK_CrimsonAntlerMoth"

lod_verts = [int(SK_SUB.get_num_verts(sk, i)) for i in range(int(SK_SUB.get_lod_count(sk)))]
u.log(f"[MOTH-CLOSEOUT] Saved SK_CrimsonAntlerMoth (lods={len(lod_verts)} verts={lod_verts}) & PhysicsAsset cleanly!")
