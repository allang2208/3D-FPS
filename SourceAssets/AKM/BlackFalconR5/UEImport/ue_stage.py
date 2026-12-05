"""Black Falcon R5: save the exterior and R5 finishes in a private host, then read back the render mesh.

Same flow as R4/UEImport/ue_stage.py; only the revision folder and instance names change.
"""
import json
import os
from pathlib import Path
import unreal as ue

HERE = Path(__file__).resolve().parent
AKM = HERE.parents[1]
RUN = Path(os.environ["BF_RUN"])
BODY = Path(os.environ["BF_SOURCE"])
REV = "R5"
plan = json.loads((RUN / "inputs.json").read_text(encoding="utf8"))
bindings = dict(plan["base_bindings"])
folder = f"/Game/Weapons/AKMBlackFalcon/{REV}/Surface"
dest, name = plan["asset"].rsplit("/", 1)
graph = ue.MaterialEditingLibrary
library = ue.EditorAssetLibrary


def helpers(path, boundary):
    scope = {"__file__": str(path)}
    source = path.read_text(encoding="utf-8-sig").split(boundary)[0]
    exec(compile(source, str(path), "exec"), scope)
    return scope


def record(file, value):
    (RUN / file).write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


def authored_binding(key):
    return folder + "/MI_" + key + "_" + REV


for slot in plan["finish"]:
    target = authored_binding(slot)
    bindings[slot] = target + "." + target.rsplit("/", 1)[1]

if os.environ["BF_PHASE"] == "import":
    lib = helpers(AKM / "BlackFalconR1/UEImport/save_assets.py", 'if os.environ["BF_PHASE"]')
    lib["PACKAGE"] = dest
    library.make_directory(folder)
    for slot, files in plan["finish"].items():
        mat = library.duplicate_asset(plan["base_bindings"]["BF_Coat"].split(".")[0], authored_binding(slot))
        if not mat:
            raise RuntimeError("Cannot create " + authored_binding(slot))
        for role in ("BaseColor", "NormalGL", "ORM"):
            path = Path(files[role])
            tex = lib["import_asset"](path, folder, path.stem, ue.TextureFactory())
            tex.set_editor_property("srgb", role == "BaseColor")
            tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_WEAPON)
            if role == "ORM":
                tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
            elif role == "NormalGL":
                tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
                tex.set_editor_property("flip_green_channel", True)
            lib["save"](tex)
            graph.set_material_instance_texture_parameter_value(mat, role, tex)
        graph.update_material_instance(mat)
        lib["save"](mat)
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    materials = {s: {"material": binding} for s, binding in bindings.items()}
    result = lib["import_mesh"](BODY / (name + ".fbx"), plan["import_scale"], materials)
    mesh = ue.load_asset(plan["asset"])
    sm_sub = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)
    lod_spec = ((1.0, 1.0), (0.45, 0.35), (0.18, 0.14), (0.08, 0.05))
    opts = ue.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    opts.reduction_settings = [
        ue.StaticMeshReductionSettings(percent_triangles=r, screen_size=s)
        for r, s in lod_spec
    ]
    sm_sub.set_lods(mesh, opts)
    # Preserve exact authored LOD0 normals/tangents/UV precision after LOD generation.
    lod0_cfg = sm_sub.get_lod_build_settings(mesh, 0)
    lod0_cfg.set_editor_property("use_full_precision_u_vs", True)
    lod0_cfg.set_editor_property("use_high_precision_tangent_basis", True)
    lod0_cfg.set_editor_property("recompute_normals", False)
    lod0_cfg.set_editor_property("recompute_tangents", False)
    sm_sub.set_lod_build_settings(mesh, 0, lod0_cfg)
    sm_sub.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    lib["save"](mesh)
    result["lod_count"] = int(mesh.get_num_lods())
    result["lod_triangles"] = [int(mesh.get_num_triangles(i)) for i in range(mesh.get_num_lods())]
    result["lod_screen_sizes"] = [s for _, s in lod_spec]
    record("imported.json", result)
else:
    lib = helpers(AKM / "BlackFalconR2/Body/ue_body.py", 'phase=os.environ["BF_BODY_PHASE"]')
    lib["OUT"] = RUN
    result = lib["geometry"](REV, plan["asset"])
    actual = {s["name"]: s["binding"] for s in result["slots"]}
    if actual != bindings:
        raise RuntimeError("Reloaded material overrides disagree with the input mesh: " + str(actual))
    maps = {}
    for slot in plan["finish"]:
        mat = ue.load_asset(bindings[slot])
        maps[slot] = {}
        for role in ("BaseColor", "NormalGL", "ORM"):
            texture = graph.get_material_instance_texture_parameter_value(mat, role)
            props = dict(texture=texture.get_path_name(), srgb=bool(texture.get_editor_property("srgb")),
                         compression=str(texture.get_editor_property("compression_settings")),
                         green_flip=bool(texture.get_editor_property("flip_green_channel")))
            if props["srgb"] != (role == "BaseColor"):
                raise ValueError((slot, role, props))
            if role == "NormalGL" and not (props["green_flip"] and "TC_NORMALMAP" in props["compression"]):
                raise ValueError((slot, role, props))
            maps[slot][role] = props
    result["maps"] = maps
    result["master_connections"] = lib["graph_bindings"]()
    reloaded = ue.load_asset(plan["asset"])
    lod_count = int(reloaded.get_num_lods())
    lod_tris = [int(reloaded.get_num_triangles(i)) for i in range(lod_count)]
    if lod_count != 4 or not (lod_tris[0] > lod_tris[1] > lod_tris[2] > lod_tris[3] > 0):
        raise RuntimeError(f"Invalid distance LOD chain on {plan['asset']}: count={lod_count} tris={lod_tris}")
    result["lod_count"] = lod_count
    result["lod_triangles"] = lod_tris
    record("render-lod.json", result)
