"""Save the canonical exterior in a private project, then read the saved render mesh."""
import json
import os
from pathlib import Path
import unreal as ue

HERE = Path(__file__).resolve().parent
AKM = HERE.parents[1]
RUN = Path(os.environ["BF_RUN"])
BODY = Path(os.environ["BF_SOURCE"])
plan = json.loads((RUN / "inputs.json").read_text(encoding="utf8"))
bindings = dict(plan["base_bindings"])
folder = "/Game/Weapons/AKMBlackFalcon/R4/Surface"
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
    return folder + "/MI_" + key + "_R4"


for slot in plan["finish"]:
    target = authored_binding(slot)
    bindings[slot] = target + "." + target.rsplit("/", 1)[1]

if os.environ["BF_PHASE"] == "import":
    lib = helpers(AKM / "BlackFalconR1/UEImport/save_assets.py", 'if os.environ["BF_PHASE"]')
    lib["PACKAGE"] = dest
    if plan["finish"]:
        library.make_directory(folder)
    for slot, files in plan["finish"].items():
        mat = library.duplicate_asset(plan["base_bindings"]["BF_Coat"], authored_binding(slot))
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
    record("imported.json", result)
else:
    lib = helpers(AKM / "BlackFalconR2/Body/ue_body.py", 'phase=os.environ["BF_BODY_PHASE"]')
    lib["OUT"] = RUN
    result = lib["geometry"]("R4", plan["asset"])
    actual = {s["name"]: s["binding"] for s in result["slots"]}
    if actual != bindings:
        raise RuntimeError("Reloaded material overrides disagree with the input mesh: " + str(actual))
    maps = {}
    for slot, binding in bindings.items():
        mat = ue.load_asset(binding)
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
    record("render-lod.json", result)
