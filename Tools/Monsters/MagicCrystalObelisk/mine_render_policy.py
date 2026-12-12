"""Rendering policy for the two keepsakes and the F6 obelisk. Reused during reimports."""
from pathlib import Path
import json,shutil
import unreal as u

root="/Game/Monsters/MineZombies/MagicCrystalObelisk"
book="/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LostSpellbook_Book"
shock=root+"/ShockRingV7/Materials/M_MCO_ShockSapphire"
gate=root+"/GateVeilV9/Meshes/SM_MCO_GateVeil"
lib=u.EditorAssetLibrary
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
project=Path(__file__).resolve().parents[3]
out=(project/"Content").resolve().parent/"ArtProduction/MagicCrystalObelisk/MineCloseout_20261212"
changes=[]

def record(obj):
    key=obj.get_path_name().split(".")[0]
    if not (key.startswith(root+"/") or key==book):raise RuntimeError(key)
    if not lib.save_loaded_asset(obj,False):raise RuntimeError("save "+key)
    changes.append(key)
    u.log("MINE_SAVED "+key)

def enable_usage(m):
    if not isinstance(m,u.Material) or not m.get_path_name().startswith(root+"/"):
        raise RuntimeError("Unowned material "+str(m))
    if m.get_editor_property("blend_mode") not in [u.BlendMode.BLEND_OPAQUE,u.BlendMode.BLEND_MASKED]:
        raise RuntimeError("Incompatible blend "+m.get_name())
    if not m.get_editor_property("used_with_nanite"):
        m.set_editor_property("used_with_nanite",True)
        u.MaterialEditingLibrary.recompile_material(m)
        record(m)

def rigid(mesh):
    if mesh.get_name() not in ("SM_MCO_Foot","SM_MCO_Body"):raise RuntimeError(mesh.get_name())
    for entry in mesh.static_materials:enable_usage(entry.material_interface)
    if lib.does_asset_exist(shock):enable_usage(lib.load_asset(shock))
    n=mesh.get_editor_property("nanite_settings").copy()
    n.enabled=True
    n.explicit_tangents=True
    n.generate_fallback=u.NaniteGenerateFallback.ENABLED
    n.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
    # Non-walkable, no mesh collision. Retain the existing hand-authored lower LODs.
    # Keep LOD0 above LOD1 on non-Nanite platforms; preserve the window seam.
    n.fallback_percent_triangles=1.0 if mesh.get_name()=="SM_MCO_Body" else .64
    mesh.set_editor_property("nanite_settings",n)
    if not u.PlazaInstanceTools.build_nanite_data(mesh): raise RuntimeError("No valid Nanite data: "+mesh.get_name())
    u.log("MINE_NANITE_BUILT "+mesh.get_name())
    record(mesh)

def reduce_detail(mesh):
    if mesh.get_name()=="SM_MCO_GateVeil":
        levels=((1.,1.),(.58,.17),(.30,.072))
    elif mesh.get_name()=="SM_DungeonEvent_LostSpellbook_Book":
        levels=((1.,1.),(.60,.088),(.28,.035))
    else:raise RuntimeError(mesh.get_name())
    settings=u.StaticMeshReductionOptions()
    settings.auto_compute_lod_screen_size=False
    settings.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=r,screen_size=s) for r,s in levels]
    sm.set_lods(mesh,settings)
    if sm.get_lod_count(mesh)!=3:raise RuntimeError(mesh.get_name())
    sm.remove_collisions(mesh)
    record(mesh)

def apply():
    out.mkdir(parents=True,exist_ok=True)
    obj=[lib.load_asset(root+"/CombatV5/Meshes/SM_MCO_"+n) for n in ("Foot","Body")]
    others=[lib.load_asset(p) for p in [gate,book]]
    materials=[s.material_interface for o in obj for s in o.static_materials]+[lib.load_asset(shock)]
    for asset in obj+others+materials:
        key=asset.get_path_name().split(".")[0]
        if not(key.startswith(root+"/") or key==book):raise RuntimeError(key)
        filename=key[6:]+".uasset"
        dst=out/"PreChange"/filename
        if not dst.exists():
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(project/"Content"/filename,dst)
    for o in obj:rigid(o)
    for o in others:
        if sm.get_lod_count(o)<3:reduce_detail(o)
    path=out/"policy.json"
    old=json.loads(path.read_text(encoding="utf8")) if path.exists() else []
    path.write_text(json.dumps(sorted(set(old+changes)),indent=2),encoding="utf-8")
if __name__=="__main__":apply()
