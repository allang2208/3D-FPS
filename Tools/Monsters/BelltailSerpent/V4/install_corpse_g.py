"""Install a new independent corpse, then switch just the live mesh's death binding."""
import json
import os
from pathlib import Path

import unreal as ue


def install():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    root = Path(os.environ.get("FPSGAME_DATA", (project/"Content").resolve().parent))
    source = root/"ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/inputs/CorpseG"
    base = "/Game/Monsters/BelltailSerpent"
    folder = base + "/SoftCorpseG"
    lib = ue.EditorAssetLibrary
    if "-run=pythonscript" not in ue.SystemLibrary.get_command_line().lower():
        editor = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
        if editor and editor.is_in_play_in_editor():
            raise RuntimeError("PIE active; no changes made")
    for pkg in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages():
        if pkg.get_name().startswith(base+"/"):
            raise RuntimeError("Preserving unsaved package " + pkg.get_name())
    body = ue.load_asset(base+"/SK_BelltailSerpent")
    original = ue.load_asset(base+"/SoftCorpse/SK_Belltail_Corpse")
    saved = []

    def save(obj):
        if not lib.save_loaded_asset(obj, False):
            raise RuntimeError("Could not save " + obj.get_path_name())
        saved.append(obj.get_path_name())

    def duplicate(obj, name):
        path = folder + "/" + name
        return ue.load_asset(path) if lib.does_asset_exist(path) else lib.duplicate_asset(obj.get_path_name(), path)

    corpse = duplicate(body, "SK_Belltail_CorpseG")
    skeleton = duplicate(body.get_editor_property("skeleton"), "SKEL_Belltail_CorpseG")
    name = "DA_Belltail_CorpseG"
    if lib.does_asset_exist(folder+"/"+name):
        data = ue.load_asset(folder+"/"+name)
    else:
        factory = ue.DataAssetFactory()
        factory.set_editor_property("data_asset_class", ue.M14SoftBodyData)
        data = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, ue.M14SoftBodyData, factory)
    if data.get_editor_property("corpse_mesh") != corpse:
        sub = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem) or ue.new_object(ue.SkeletalMeshEditorSubsystem)
        lods = list(range(1, sub.get_lod_count(corpse)))
        if lods and not sub.remove_lods(corpse, lods):
            raise RuntimeError("Cannot drop live LODs")
        entries = list(corpse.get_editor_property("asset_user_data"))
        corpse.set_editor_property("asset_user_data", [e for e in entries if e and
                                   e.get_class().get_name() != "MonsterSoftCorpseBinding"])
        if not ue.M14SoftBodyData.build_corpse(corpse, skeleton, data, str(source/"cage.json"),
                                               str(source/"embedding.bin")):
            raise RuntimeError("Binding failed")
    # The rebuilt corpse is rebound on LOD0 only. Rebuild three non-Nanite
    # rendering LODs on the final cage so the frozen-corpse budget can throttle it.
    sub = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem) or ue.new_object(ue.SkeletalMeshEditorSubsystem)
    if sub.get_lod_count(corpse) == 1:
        recipe = next((getattr(ue.BelltailSerpentLord, key) for key in dir(ue.BelltailSerpentLord)
                       if key.replace("_", "").lower() == "configurecorpselods"), None)
        if recipe is None or not recipe(corpse) or not sub.regenerate_lod(corpse, 3, False, False):
            raise RuntimeError("Corpse LOD recipe or generation failed")
    elif sub.get_lod_count(corpse) != 3:
        raise RuntimeError("Unexpected corpse LOD count")
    data.set_editor_property("require_grounded_sleep", True)
    released = len(data.get_editor_property("unsupported_nodes"))
    if not data.get_editor_property("collapse_in_place") or not released:
        raise RuntimeError("No released joints")
    corpse.set_editor_property("materials", list(original.get_editor_property("materials")))
    for obj in (skeleton, corpse, data):
        save(obj)
    ue.M14SoftBodyData.bind_to_living_mesh(body, data)
    save(body)
    record = dict(saved=saved, released=released, require_grounded_sleep=True,
                  lod_verts=[int(sub.get_num_verts(corpse, i)) for i in range(sub.get_lod_count(corpse))],
                  runtime_tested=False)
    (source/"install.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print("BELLTAIL_G_BOUND", record)


install()
