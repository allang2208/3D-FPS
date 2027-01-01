"""One-time promotion of the fitted 88–154 cm profile on the two dedicated motion materials."""
import json
import os
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
out=Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))/"RootseerLord/V10Motion_20261230"
mel=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
old="smoothstep(44.0, 100.0,"
new="smoothstep(88.0, 154.0,"
targets=[]
for suffix in ("WaistFollow","HangingFollow"):
    m=lib.load_asset("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_"+suffix)
    top=mel.get_material_property_input_node(m,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    nodes=[top] if isinstance(top,u.MaterialExpressionCustom) else list(mel.get_inputs_for_material_expression(m,top))
    candidates=[n for n in nodes if isinstance(n,u.MaterialExpressionCustom) and
                any(token in n.get_editor_property("code") for token in (old,new))]
    if len(candidates)!=1:
        raise RuntimeError("Unknown profile on "+suffix)
    targets.append((m,candidates[0]))
saved=[]
for m,n in targets:
    source=n.get_editor_property("code")
    if old in source:
        n.set_editor_property("code",source.replace(old,new))
        mel.recompile_material(m)
        if not lib.save_loaded_asset(m,False): raise RuntimeError(m.get_path_name())
        saved.append(m.get_path_name())
if hasattr(u.ForestVillageRegion,"flush_all_shader_compilation"):
    u.ForestVillageRegion.flush_all_shader_compilation()
(out/"profile.json").write_text(json.dumps(dict(batch=os.environ["FPSGAME_QUEUE_BATCH"],
    saved=saved,profile_cm=[88,154]),indent=2),encoding="utf8")
