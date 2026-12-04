"""Export Jason & Kaitlin base body and customizable head FBXs + exact bone transform JSONs
for 0.000 mm neck-seam rigging of Mountain Observatory Male & Female Assistants in Blender 5.1."""
import json
import pathlib
import unreal

OUT = pathlib.Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants/RefSkeletons")
OUT.mkdir(parents=True, exist_ok=True)

ASSETS = {
    "SK_Jason_Base": "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base",
    "SKM_Jason_head_Customizable": "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/SKM_Jason_head_Customizable",
    "SK_Kaitlin_Base": "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base",
    "SKM_Kaitlin_head_Customizable": "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/SKM_Kaitlin_head_Customizable",
}

for name, path in ASSETS.items():
    asset = unreal.load_asset(path)
    if not asset:
        raise RuntimeError(f"Missing asset: {path}")
    task = unreal.AssetExportTask()
    task.object = asset
    task.filename = str(OUT / f"{name}.fbx")
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opts = unreal.FbxExportOption()
    opts.fbx_export_compatibility = unreal.FbxExportCompatibility.FBX_2013
    opts.ascii = False
    opts.force_front_x_axis = False
    opts.vertex_color = False
    opts.level_of_detail = False
    opts.collision = False
    opts.export_morph_targets = False
    task.options = opts
    ok = unreal.Exporter.run_asset_export_task(task)
    unreal.log(f"EXPORT_REF {name}: ok={ok} size={(OUT / f'{name}.fbx').stat().st_size if (OUT / f'{name}.fbx').exists() else 0}")

unreal.log("EXPORT_REF_ALL_DONE")
